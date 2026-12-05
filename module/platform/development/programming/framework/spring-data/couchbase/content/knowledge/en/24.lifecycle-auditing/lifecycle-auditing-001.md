# Document Conversion, Reading, and Writing Phases in Spring Data Couchbase

When calling `repository.save(order)` or `repository.findById(id)`, Spring Data Couchbase does not simply send a Java object straight to Couchbase Server and receive that same object back. In between is a pipeline of **keyspace resolution**, **entity metadata processing**, **lifecycle hook invocation**, **data type conversion**, **KV or SQL++ operation execution**, and **Java object materialization** from the result.

Understanding these phases explains why `@CreatedDate` is updated before saving, why `@Version` holds the CAS value, why a field annotated with `@Transient` does not appear in JSON, and why a hook you expect might not run when a job uses the Couchbase Java SDK directly.

This lesson belongs to the **Lifecycle and Auditing** chapter of the `SPRING_DATA_COUCHBASE` module. Its scope focuses on the document lifecycle in the Spring Data access layer: document mapping, repositories, `CouchbaseTemplate`, SQL++ queries, auditing, CAS, TTL, and reactive variants.

## 1. Distinguishing the three representations in a lifecycle

A business entity typically passes through three representations:

| Representation | Example | Where it exists |
| --- | --- | --- |
| **Java Entity** | `OrderDocument` with `id`, `status`, `createdAt` | JVM memory, handled by the service or repository layer |
| **CouchbaseDocument / mapping representation** | Field/value structure created or read by `CouchbaseConverter` | Inside Spring Data Couchbase |
| **Document on Couchbase Server** | Key `order::1001` along with JSON content, CAS, and expiry | A collection belonging to a specific bucket/scope |

Entity example:

```java
OrderDocument order = new OrderDocument("order::1001", "NEW");
```

After mapping, the content may look equivalent to:

```json
{
  "_class": "example.shop.OrderDocument",
  "status": "NEW",
  "createdAt": "2026-11-25T03:00:00Z"
}
```

This JSON only **illustrates the shape**. The actual type key name, timestamp format, and field set depend on converter configuration and annotations. Couchbase's ID is usually the **document key**, and does not require a repeated `id` field in the JSON. CAS and expiry are document metadata and should not be treated as business JSON fields by default.

### Keyspace selection is independent of conversion

Suppose the document is stored at:

```text
shop.commerce.orders
```

Spring Data must know the exact bucket, scope, and collection to send the request. Only then does the converter map entity properties into document content. The same `OrderDocument` entity can be used on another collection, but **the converter does not automatically create collections or migrate old data**.

## 2. Overall diagrams: write path and read path

### 2.1. Write flow

```mermaid
flowchart TD
    A["Service: repository.save(entity)"] --> B["Resolve bucket / scope / collection"]
    B --> C["Determine new vs. existing entity; ID / version"]
    C --> D["BeforeConvertEvent / BeforeConvertCallback (including auditing)"]
    D --> E["Normalized entity / updated metadata"]
    E --> F["MappingCouchbaseConverter: Java -> CouchbaseDocument"]
    F --> G["BeforeSaveEvent and pre-write processing"]
    G --> H["SDK KV mutation: insert / replace / upsert"]
    H --> I{"Write succeeded?"}
    I -->|No| J["Exception: CAS conflict, timeout, permissions..."]
    I -->|Yes| K["New CAS / metadata, AfterSaveEvent if published"]
    K --> L["Return entity/result to service"]
```

The diagram is a **conceptual model**, not an exact trace for every API, version, or bulk operation case. In particular, application events and entity callbacks are two distinct mechanisms; they do not form a single synchronous event queue. Do not rely on the diagram to assume an asynchronous listener finishes before the mutation begins.

### 2.2. Read flow

```mermaid
flowchart TD
    A["Repository.findById / findByStatus / Template"] --> B["Resolve keyspace and access path"]
    B --> C{"KV by ID or SQL++?"}
    C -->|KV| D["Read key + body + metadata from collection"]
    C -->|SQL++| E["Execute query; receive rows/projection"]
    D --> F["CouchbaseConverter: content -> Java entity"]
    E --> F
    F --> G["Assign ID, CAS / version if sufficient data returned"]
    G --> H["AfterConvertCallback"]
    H --> I["Return Optional/List or Mono/Flux"]
```

For SQL++ returning a **projection/DTO** instead of a full entity, actual materialization and callbacks may differ. Do not assume a query selecting only two columns will go through the exact same pipeline as `findById(Entity.class)`.

## 3. Sample entity for observing the lifecycle

Below is the entity used in the examples. Important annotations:

- `@Document`: marks the type for Couchbase mapping.
- `@Id`: holds the document key.
- `@Field`: can rename the field when stored as JSON.
- `@Version`: binds optimistic locking to CAS.
- `@CreatedDate`, `@LastModifiedDate`: creation/modification timestamps when auditing is enabled.
- `@Transient`: field used for display in the JVM, not persisted as a regular data field.

```java
package example.shop;

import java.time.Instant;

import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Transient;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.repository.Collection;
import org.springframework.data.couchbase.repository.Scope;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    @Field("customer_id")
    private String customerId;

    private String status;

    @Version
    private long version;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant updatedAt;

    @Transient
    private String displayLabel;

    public OrderDocument() {
    }

    public OrderDocument(String id, String status) {
        this.id = id;
        this.status = status;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getCustomerId() { return customerId; }
    public void setCustomerId(String customerId) {
        this.customerId = customerId;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public long getVersion() { return version; }

    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }

    public String getDisplayLabel() { return displayLabel; }
    public void setDisplayLabel(String displayLabel) {
        this.displayLabel = displayLabel;
    }
}
```

Pay attention to the package of the two scope/collection annotations: `org.springframework.data.couchbase.repository.Scope` and `org.springframework.data.couchbase.repository.Collection`. Do not confuse this `@Scope` with Spring bean's `org.springframework.context.annotation.Scope`.

Repository:

```java
package example.shop;

import java.util.List;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderDocument> findByStatus(String status);
}
```

Assuming the configured bucket is `shop`, the repository will direct matching operations to `shop.commerce.orders`, unless overridden at a higher level on the repository/method or at runtime.

## 4. Write phase 1: service prepares data and chooses storage target

Example:

```java
OrderDocument order = new OrderDocument("order::1001", "NEW");
order.setCustomerId("customer::42");

OrderDocument saved = orderRepository.save(order);
```

Even before mapping begins, the application must be responsible for:

1. Authenticating and authorizing the caller; do not use lifecycle callbacks to replace authorization.
2. Validating business requirements, e.g., whether the customer has permission to create an order.
3. Constructing a valid ID or using a Spring Data/Couchbase ID generation strategy.
4. Selecting a repository or Template configured with the correct bucket/scope/collection.
5. Determining whether optimistic locking, TTL, durability, or transactions are needed.

These decisions belong to the business/infrastructure layer, not something `MappingCouchbaseConverter` can infer from JSON.

### Save is not always an insert

`save()` is the entity-saving API. Spring Data considers the entity's new/existing state and version mapping to choose the appropriate mutation for the API version. When you require **not overwriting an existing document**, an explicit insert operation is usually clearer:

```java
OrderDocument inserted = couchbaseTemplate
    .insertById(OrderDocument.class)
    .inScope("commerce")
    .inCollection("orders")
    .one(order);
```

If the key already exists, insert can fail. Conversely, upsert variants can replace the content of an existing document. Do not conflate insert, upsert, and replace semantics when designing lifecycle behavior and error handling.

## 5. Write phase 2: BeforeConvertCallback

In modern Spring Data Couchbase, `BeforeConvertCallback<T>` is an **EntityCallback** hook that runs when an entity is about to be converted for saving. Its signature is defined as:

```java
T onBeforeConvert(T entity, String collection);
```

It receives the entity and the **collection name**, and returns the potentially modified entity. If the entity is immutable, it can return a new copy instead of mutating in place.

### Example: normalizing status before writing

```java
package example.shop;

import java.util.Locale;

import org.springframework.core.annotation.Order;
import org.springframework.data.couchbase.core.mapping.event.BeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
@Order(100)
public class NormalizeOrderStatus
        implements BeforeConvertCallback<OrderDocument> {

    @Override
    public OrderDocument onBeforeConvert(
            OrderDocument entity, String collection) {

        String status = entity.getStatus();

        if (status == null || status.isBlank()) {
            throw new IllegalArgumentException("Order status is required");
        }

        entity.setStatus(
            status.trim().toUpperCase(Locale.ROOT)
        );

        return entity;
    }
}
```

When writing `new OrderDocument("order::1001", " confirmed ")`, the callback can turn `status` into `CONFIRMED` before the converter writes JSON.

**Appropriate uses:** deterministic normalization of internal data, setting required technical fields before conversion, or checking a basic invariant.

**Inappropriate uses:** sending emails, calling payment APIs, performing cross-collection writes, or executing non-idempotent side effects. Callbacks may be re-executed when the application retries; the main write may fail after the callback completes.

**Regarding ordering:** `@Order` or `Ordered` can determine the execution order of callbacks in the same phase. Auditing also uses a callback, so if a rule depends on when auditing updates fields, design the ordering explicitly and test with your current Spring Data version.

## 6. Write phase 3: auditing and deciding new vs. existing entity

Spring Data can automatically update metadata:

| Annotation | Meaning |
| --- | --- |
| `@CreatedDate` | Timestamp when the entity was created. |
| `@LastModifiedDate` | Timestamp when the entity was modified/saved. |
| `@CreatedBy` | Actor recorded as the creator. |
| `@LastModifiedBy` | Actor recorded as the last modifier. |
| `@Version` | Version/CAS used for optimistic locking and detecting new state in Couchbase. |

### 6.1. Enabling Couchbase auditing

```java
package example.shop;

import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.couchbase.repository.auditing.EnableCouchbaseAuditing;

@Configuration
@EnableCouchbaseAuditing
public class AuditConfiguration {

    // Illustration only: in production, obtain the actor from
    // the authenticated security context, do not hardcode "system-demo".
    @Bean
    AuditorAware<String> auditorAware() {
        return () -> Optional.of("system-demo");
    }
}
```

If you need to store the actor, add the fields:

```java
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.LastModifiedBy;

@CreatedBy
private String createdBy;

@LastModifiedBy
private String updatedBy;
```

In this example, the two fields must be added to the actual entity, along with getters if needed. `AuditorAware<String>` returns the exact `String` type matching the annotations.

**Couchbase-specific note:** Spring Data Couchbase documentation notes that the entity needs a `@Version` field to reliably distinguish newly created state during auditing. Otherwise, a creation may be interpreted as an update, corrupting creation auditing data.

For timestamps, `AuditorAware` is not strictly necessary if you only use `@CreatedDate` and `@LastModifiedDate`. If `@CreatedBy`/`@LastModifiedBy` are used, the actor source must be available in the appropriate context.

### 6.2. Creation does not always mean “no ID yet”

A new entity may already have a key assigned before saving. `@Version` makes Couchbase's new-state detection mechanism clearer. Do not write logic relying solely on `id == null` if the application assigns UUIDs or business keys upfront.

Auditing happens in the mapping lifecycle, which does not mean Couchbase Server inherently knows who is logged into the application. Using the Java SDK directly to upsert a JSON document **does not automatically trigger** Spring Data's Couchbase auditing callbacks.

### 6.3. Auditing does not replace a business audit log

`createdBy`/`updatedBy` and timestamps only indicate the most recent metadata. They **do not create a full history of every change**: for example, they do not automatically store old/new values, approval decisions, or the complete “order confirmed” event.

If you need a highly reliable audit trail, design a dedicated event/outbox or CDC mechanism. Do not publish critical business events solely from a pre-mutation callback and assume the mutation definitely succeeded.

## 7. Write phase 4: MappingCouchbaseConverter creates the storage representation

`MappingCouchbaseConverter` is the component that maps an object to a storable Couchbase structure and reads it back. It inspects entity metadata such as:

- `@Id`: document key.
- `@Field("customer_id")`: property `customerId` is represented by the JSON field name `customer_id`.
- `@Transient`: do not persist technical fields used only in the JVM.
- Supported types and custom converters.
- Type metadata, usually `_class`, depending on type mapper configuration.
- `@Version`: interacts with CAS when loading/saving through appropriate Spring Data APIs.

Example object:

```java
OrderDocument order = new OrderDocument("order::1001", "CONFIRMED");
order.setCustomerId("customer::42");
```

The corresponding JSON content might look like:

```json
{
  "_class": "example.shop.OrderDocument",
  "customer_id": "customer::42",
  "status": "CONFIRMED",
  "createdAt": "2026-11-25T03:00:00Z",
  "updatedAt": "2026-11-25T03:00:00Z"
}
```

The example does not assume `_class` always has the value above: the actual package, type alias, and custom converter can change it. The `@Version` value should not be manually forced into a JSON field like an update counter.

### Why are lifecycle callbacks different from custom converters?

| Mechanism | Scope | Example |
| --- | --- | --- |
| `BeforeConvertCallback<OrderDocument>` | Entity right before mapping for write | Normalize status, compute technical fields. |
| `AfterConvertCallback<OrderDocument>` | Entity after reading and materializing | Populate non-persisted display label. |
| `Converter<X, Y>` registered via `CouchbaseCustomConversions` | Convert representation for a type/value object | `PriorityCode` ⇄ `String`. |
| Mapping annotations | Field/property rules and metadata | `@Field`, `@Id`, `@Transient`. |
| `AbstractCouchbaseEventListener` | Receive application events matching lifecycle | Log before/after save, before/after delete. |

Callbacks are interception points on the **entity**, whereas custom converters serve to transform **data types**. You should not put side-effect logic in a custom converter because it can be called multiple times and is not a “save succeeded” step.

## 8. Custom conversions: transforming value objects on write and read

Suppose the domain has a value type:

```java
package example.shop;

public record PriorityCode(String value) {
    public PriorityCode {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Priority must not be blank");
        }
    }
}
```

To store `PriorityCode("HIGH")` as the string `"HIGH"`, register two symmetric converters:

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;
import org.springframework.data.convert.ReadingConverter;

@WritingConverter
public class PriorityCodeWriteConverter
        implements Converter<PriorityCode, String> {

    @Override
    public String convert(PriorityCode source) {
        return source.value();
    }
}

@ReadingConverter
public class PriorityCodeReadConverter
        implements Converter<String, PriorityCode> {

    @Override
    public PriorityCode convert(String source) {
        return new PriorityCode(source);
    }
}
```

Example of creating a custom conversions set:

```java
import java.util.List;

import org.springframework.data.couchbase.core.convert.CouchbaseCustomConversions;

CouchbaseCustomConversions conversions =
    new CouchbaseCustomConversions(List.of(
        new PriorityCodeWriteConverter(),
        new PriorityCodeReadConverter()
    ));
```

This snippet illustrates the configuration object. In a real project, you must **register** it with `MappingCouchbaseConverter` through the application's Spring Data/Couchbase configuration mechanism (such as a Bean configuration or `AbstractCouchbaseConfiguration`), and verify it does not unintentionally override default converters.

Using `@WritingConverter` and `@ReadingConverter` helps clarify direction when both sides of the conversion are types the engine can understand. Avoid registering overly broad global converters such as turning every `String` into an unrelated domain type.

**Required testing:** an entity with priority written through the repository must produce the expected JSON, and then reading it back via SDK/repository must accurately restore `PriorityCode`.

## 9. Mapping events: BeforeConvert, BeforeSave, AfterSave, and Delete

In addition to `EntityCallback`, Spring Data Couchbase publishes **application events** through Spring's event system.

Notable types:

| Event | Meaningful position |
| --- | --- |
| `BeforeConvertEvent` | When the entity is about to enter conversion for saving. |
| `BeforeSaveEvent` | After the document representation is created, before the save mutation. |
| `AfterSaveEvent` | After the save operation succeeds according to its lifecycle. |
| `BeforeDeleteEvent` | Before the corresponding delete operation. |
| `AfterDeleteEvent` | After the corresponding delete operation. |

Events can be received via `AbstractCouchbaseEventListener<E>`.

Logging example:

```java
package example.shop;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import org.springframework.data.couchbase.core.mapping.CouchbaseDocument;
import org.springframework.data.couchbase.core.mapping.event.AbstractCouchbaseEventListener;
import org.springframework.stereotype.Component;

@Component
public class OrderLifecycleLogger
        extends AbstractCouchbaseEventListener<OrderDocument> {

    private static final Logger log =
        LoggerFactory.getLogger(OrderLifecycleLogger.class);

    @Override
    public void onBeforeConvert(OrderDocument source) {
        log.debug("Before convert: {}", source.getId());
    }

    @Override
    public void onBeforeSave(
            OrderDocument source, CouchbaseDocument document) {
        log.debug("Before save: {}", source.getId());
    }

    @Override
    public void onAfterSave(
            OrderDocument source, CouchbaseDocument document) {
        log.debug("After save: {}", source.getId());
    }
}
```

**Important limitations:**

1. Application events rely on Spring's `ApplicationEventMulticaster`; if configured for asynchronous dispatch, listener execution order and timing are **not guaranteed** to behave like a synchronous callback.
2. Spring Data Commons recommends **EntityCallback** for operations that need to **modify entities with deterministic ordering**.
3. Do not treat `AfterSaveEvent` as a transaction hook guaranteeing an external event is delivered exactly once. Data persistence succeeding and sending an email/event to another system succeeding are two separate conditions.
4. Do not assume every direct Java SDK call, SQL++ UPDATE/DELETE statement, or bulk API publishes the full set of Spring Data events.
5. The event code snippet only logs a hypothetical ID; production code must avoid logging personal data or sensitive payload content.

### Are there BeforeSaveCallback and AfterSaveCallback in Couchbase?

Do not copy APIs from other Spring Data modules without checking the package. In current Spring Data Couchbase, the dedicated callbacks clearly listed in documentation/Javadoc are **`BeforeConvertCallback` and `AfterConvertCallback`**, along with their reactive counterparts. `BeforeSaveEvent` and `AfterSaveEvent` are **application events**, not automatically two `BeforeSaveCallback`/`AfterSaveCallback` interfaces in the Couchbase package.

This is a difference that easily causes compilation errors when porting examples from Spring Data MongoDB/JDBC to Couchbase.

## 10. Write phase 5: executing the mutation and handling CAS

Once the entity has been converted into a storage representation, Spring Data uses the SDK to send the operation to the target collection.

| Operation | Expectation |
| --- | --- |
| Insert | Create a new key, fail if it already exists. |
| Replace | Replace an existing document, optionally with a CAS condition. |
| Upsert | Create or replace a document according to the semantics of the API used. |
| Remove | Delete by requested key/condition. |

A document has **CAS** (*Compare-And-Swap*) metadata. Every mutation can change the CAS. When using a `@Version` entity and reading/writing through Spring Data, CAS is carried with the entity to support optimistic locking; **do not increment the `version` value like an application-managed counter**.

Update example:

```java
OrderDocument order = orderRepository
    .findById("order::1001")
    .orElseThrow();

order.setStatus("CONFIRMED");

// Save can verify the previously read version/CAS.
OrderDocument saved = orderRepository.save(order);
```

If another process updated the document and the CAS changed, the save may encounter an `OptimisticLockingFailureException` or a corresponding exception translated by Spring Data. The proper handling is to choose one of two policies:

- Report the conflict to the caller, asking the user to reload the state.
- Execute **load → reapply business command → save** with bounded, idempotent retries.

Do not simply catch the CAS error and blindly retry with the same old entity and stale version. Uncontrolled retries can cause infinite loops or overwrite business logic.

### Save succeeding does not mean business events were sent

A lifecycle hook may run before the mutation, yet the mutation fails due to CAS, permissions, timeout, or a missing resource. Therefore, do not generate invoices, deduct funds, or publish a “paid” message solely inside `BeforeConvertCallback`.

Even when the mutation succeeds, sending a message in `AfterSaveEvent` can still fail independently. For strong consistency requirements, design an appropriate outbox/transaction or CDC mechanism rather than relying solely on callbacks.

## 11. Read phase 1: KV by ID and SQL++ by property

### 11.1. KV read by key

```java
java.util.Optional<OrderDocument> order =
    orderRepository.findById("order::1001");
```

The KV path typically accesses a single document directly in the selected collection. It does not require a SQL++ secondary index when the ID is already known. The read can include CAS and metadata for the mapper to populate the `@Version` field.

If the document does not exist in the **selected collection**, an empty result does not prove the document does not exist in another collection.

### 11.2. Property-based read via SQL++

```java
java.util.List<OrderDocument> orders =
    orderRepository.findByStatus("CONFIRMED");
```

This finder is typically translated by Spring Data into SQL++ and requires an appropriate index or query path. Example query:

```sql
SELECT META(o).id AS id, o.status, o.customer_id
FROM `shop`.`commerce`.`orders` AS o
WHERE o.status = "CONFIRMED";
```

The statement above is only for illustrating SQL++; the repository will generate the query based on mapping, keyspace information, and required fields/aliases. When fetching a **full entity**, Spring Data may need metadata fields and a type discriminator to restore the right type, especially when a collection holds multiple document types.

Selecting 2 fields in SQL++ and forcing the result into a full entity can leave remaining fields `null`, omit CAS info, or fail to match the converter's expectations. If you only need a few fields, define an explicit DTO/projection.

### 11.3. Read-your-own-writes and index lag

A successful KV upsert may be visible to `findById` before a SQL++ query by `status` sees that document, depending on scan consistency and when the index updates.

That is **index synchronization lag**, and does not by itself prove `BeforeConvert` callback was skipped or mapping is wrong. When diagnosing:

1. Check the document via KV by ID in the right collection.
2. Inspect the written JSON and mapping metadata.
3. Check the Query Service indexes.
4. Check scan consistency; `REQUEST_PLUS` may suit read-after-write tests, though it increases latency.

## 12. Read phase 2: converter restores the entity

Upon receiving a document, `MappingCouchbaseConverter` reads fields according to metadata:

- Extract document key and map to the `@Id` property.
- Read `customer_id` into `customerId` per `@Field`.
- Restore Java types from JSON content.
- Apply custom reading converters if registered.
- Materialize the object via supported constructor/setter/field access.
- Populate version/CAS metadata when the access path supplies sufficient information.
- Handle type discriminator when the application needs to distinguish entity types.

Illustration:

```text
Couchbase:
  key = order::1001
  body.customer_id = customer::42
  body.status = CONFIRMED
  metadata.cas = 0x...

          |
          v
MappingCouchbaseConverter

          |
          v
OrderDocument:
  id = "order::1001"
  customerId = "customer::42"
  status = "CONFIRMED"
  version = corresponding CAS
```

When a document is created with the Java SDK directly without the metadata Spring Data expects, entity repository queries may return different results than raw SQL++. Issues usually involve type discriminators, field names, IDs, projections, and converters.

**Do not manually set `@Version` from a JSON value.** In Couchbase, version carries CAS semantics; it differs from a business version number like `schemaVersion`.

## 13. Read phase 3: AfterConvertCallback

The hook provided by Spring Data Couchbase:

```java
T onAfterConvert(
    T entity,
    CouchbaseDocument document,
    String collection
);
```

It runs after the converter materializes the entity from the document. Thus, it is a suitable place to compute **read-only** derived data that does not need to be persisted.

### Example: generating a display label

```java
package example.shop;

import org.springframework.core.annotation.Order;
import org.springframework.data.couchbase.core.mapping.CouchbaseDocument;
import org.springframework.data.couchbase.core.mapping.event.AfterConvertCallback;
import org.springframework.stereotype.Component;

@Component
@Order(100)
public class OrderDisplayLabelCallback
        implements AfterConvertCallback<OrderDocument> {

    @Override
    public OrderDocument onAfterConvert(
            OrderDocument entity,
            CouchbaseDocument document,
            String collection) {

        entity.setDisplayLabel(
            entity.getId() + " · " + entity.getStatus()
        );

        return entity;
    }
}
```

Because `displayLabel` is annotated with `@Transient`, the converter does not write this field to JSON on save. When reading the entity back with Spring Data via a path that supports callbacks, `displayLabel` can be recomputed.

**Do not use to persist changes:** the callback runs **after reading**; calling `entity.setDisplayLabel(...)` does not trigger a mutation in Couchbase. If you want to update the document on the server, perform a controlled write operation.

**Do not use for authorization:** masking a field after reading does not replace query/keyspace restriction policies before accessing the DB. Moreover, the callback receives the **collection name**, not the full user/tenant context required for authorization.

## 14. Reactive lifecycle: callbacks triggered inside publishers

In reactive applications, the mapping steps are similar but use `ReactiveCouchbaseRepository` or `ReactiveCouchbaseTemplate` and Reactor. The two corresponding callback interfaces are:

- `ReactiveBeforeConvertCallback<T>`
- `ReactiveAfterConvertCallback<T>`

They return `org.reactivestreams.Publisher<T>` rather than the entity directly. Synchronous and reactive callbacks are typically resolved based on the **type of API** in use, so do not assume registering a synchronous `BeforeConvertCallback<T>` will automatically apply to the reactive path.

Example:

```java
package example.shop;

import java.util.Locale;

import org.springframework.data.couchbase.core.mapping.event.ReactiveBeforeConvertCallback;
import org.springframework.stereotype.Component;

import reactor.core.publisher.Mono;

@Component
public class ReactiveOrderNormalize
        implements ReactiveBeforeConvertCallback<OrderDocument> {

    @Override
    public Mono<OrderDocument> onBeforeConvert(
            OrderDocument entity, String collection) {

        if (entity.getStatus() == null) {
            return Mono.error(
                new IllegalArgumentException("Status required")
            );
        }

        entity.setStatus(
            entity.getStatus().trim().toUpperCase(Locale.ROOT)
        );

        return Mono.just(entity);
    }
}
```

The example above uses `Mono` because `Mono<T>` implements `Publisher<T>`. Do not call `block()` inside a reactive flow callback to access another service; compose asynchronously when truly needed.

### ReactiveAfterConvertCallback

```java
import org.springframework.data.couchbase.core.mapping.CouchbaseDocument;
import org.springframework.data.couchbase.core.mapping.event.ReactiveAfterConvertCallback;
import reactor.core.publisher.Mono;

public class ReactiveOrderLabel
        implements ReactiveAfterConvertCallback<OrderDocument> {

    @Override
    public Mono<OrderDocument> onAfterConvert(
            OrderDocument entity,
            CouchbaseDocument document,
            String collection) {

        entity.setDisplayLabel(
            entity.getId() + " · " + entity.getStatus()
        );

        return Mono.just(entity);
    }
}
```

To let the framework detect the callback automatically, register the bean with `@Component` or `@Bean` in the Spring context. The class snippet above does not have `@Component`, so it will only be used once you **explicitly register the bean**.

### Subscription and when results are observed

```java
reactor.core.publisher.Mono<OrderDocument> saved =
    reactiveOrderRepository.save(order);
```

This snippet creates a publisher. Without a subscriber, do not assume the operation has completed or `ReactiveBeforeConvertCallback` has finished running. In integration tests, use `StepVerifier`:

```java
StepVerifier.create(
        reactiveOrderRepository.save(order)
    )
    .assertNext(savedEntity -> {
        assert "CONFIRMED".equals(savedEntity.getStatus());
    })
    .verifyComplete();
```

The Java `assert` example depends on JVM assertion flags being enabled; in real tests, use JUnit's `Assertions.assertEquals("CONFIRMED", ...)` so the condition is always checked.

### Auditing in reactive

Reactive auditing uses corresponding components such as `ReactiveAuditingEntityCallback` and a reactive actor source when needed. If the actor comes from Reactor context/security context, use a strategy suited for reactive Spring Security rather than assuming `ThreadLocal` will always hold the right principal across thread switches.

## 15. Cases that bypass the Spring Data lifecycle

This is a very common cause when developers add a callback and never see it run.

| Access path | Passes through Spring Data mapping/callbacks by default? |
| --- | --- |
| `CouchbaseRepository.save(entity)` | Yes, via the Spring Data pipeline for the corresponding API and version. |
| `CouchbaseTemplate.insertById/upsertById(entity)` | Yes, with Spring Data entity mapping. |
| `CouchbaseRepository.findById` | Yes, restores entity via converter. |
| Repository finder via SQL++ | Yes when results are materialized into entities; projections may differ. |
| `ReactiveCouchbaseRepository.save` | Yes via the reactive pipeline, with reactive callbacks. |
| `Cluster.bucket(...).scope(...).collection(...).upsert(id, JsonObject)` | **No**: direct Java SDK bypasses Spring Data entity callbacks/auditing. |
| SQL++ `UPDATE ... SET ...` executed via SDK Query Service | **Does not automatically pass through** Spring Data entity callbacks per updated document. |
| ETL jobs, import/export, XDCR | Do not automatically trigger Spring application callbacks. |
| Document auto-expires due to TTL | Not a Spring Data delete command; does not automatically emit corresponding delete events in the JVM. |

Do not build security or audit compliance mechanisms solely on the assumption that **every document mutation in Couchbase** will pass through a `@Component` listener.

If multiple applications write to the same collection, enforce schema conventions and validation outside a single service's lifecycle, or validate at the appropriate API/broker/pipeline layer.

## 16. Delete lifecycle differs from save lifecycle

Deleting by ID:

```java
orderRepository.deleteById("order::1001");
```

differs from saving. Do not expect `BeforeConvertCallback` to always run just because a delete command needs to remove a key; many delete paths do not require full entity conversion.

Couchbase has events:

- `BeforeDeleteEvent`
- `AfterDeleteEvent`

but which event fires for a **specific delete API** must be verified against your exact Spring Data version and access path. Do not copy save-hook logic over to delete without testing.

**Common mistake:** using `AfterDeleteEvent` to guarantee data deletion in an external system. If the event listener runs asynchronously or the external system fails, the Couchbase delete may already have completed. When synchronization across multiple systems is required, use an appropriate workflow/transaction/outbox or recovery mechanism.

## 17. Boundaries of TTL, durability, and transactions

### 17.1. TTL/expiry

Expiry is a document lifecycle policy on Couchbase Server. It can be set on write via API or collection/bucket configuration. `@CreatedDate` is a business auditing timestamp, **not equivalent** to expiry.

Two different questions:

- “When was the order created?” → `@CreatedDate` / business metadata.
- “When does the document auto-expire?” → Couchbase expiry/TTL.

Changing expiry does not automatically trigger `BeforeConvertCallback`; and when a document expires on the server, no save/delete lifecycle is initiated by Spring Data.

### 17.2. Durability

Couchbase lets you specify durability levels to wait for data acknowledgment across an appropriate number of nodes. Achieving a durability level does not equal a multi-document transaction, and does not guarantee side effects inside an event listener are also durable.

### 17.3. Transactions

Writing document A then B via two independent `save()` calls does not automatically create an atomic transaction. If transactions are required, the application must use the appropriate transaction API and consider how callbacks/events are invoked across attempts/retries. Non-idempotent side effects in callbacks are even riskier when transactions retry.

**Rule of thumb:** lifecycle hooks should not contain external non-DB operations that are only allowed to execute once, unless explicit idempotency/deduplication is designed.

## 18. Placing business logic in the right layer

Decision table:

| Requirement | Where should it go? | Why? |
| --- | --- | --- |
| Check whether a user has permission to update an order | Service/authorization layer | Needs principal, tenant, action; must be checked **before DB**. |
| Normalize status or auxiliary fields before writing an entity | `BeforeConvertCallback` if applied consistently | Deterministic hook before the entity is converted. |
| Convert value object ⇄ JSON primitive | Custom converter | Data representation concern, not business logic. |
| Automatically populate creator/modifier and timestamps | Auditing annotations and configuration | Avoids duplicating timestamp/actor logic across services. |
| Compute non-persisted display labels | `AfterConvertCallback` or DTO mapper | Happens only on read and does not modify DB. |
| Observe/debug lifecycle | Application event listener/logs/metrics | Should not replace the main save pipeline. |
| Send email/publish event after order is saved | Reliable workflow/outbox/event pipeline | Prevents failed or duplicated side effects on retries. |
| Control concurrent updates | `@Version`/CAS and retry policy | Detects stale writes. |
| Keep multiple documents consistent | Transaction or appropriate workflow | Callbacks do not create transactions. |

Do not “cram” everything into a `BeforeConvertCallback` just because it runs before writing. Doing so makes business boundaries hard to test, introduces hidden side effects, and can cause unexpected repeated execution.

## 19. Testing lifecycle with ordering and independent oracles

### 19.1. Unit testing a callback

Example directly testing normalization logic without needing Couchbase Server:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class NormalizeOrderStatusTest {

    @Test
    void normalizesBeforeWriting() {
        OrderDocument order =
            new OrderDocument("order::1001", " confirmed ");

        NormalizeOrderStatus callback = new NormalizeOrderStatus();
        OrderDocument result =
            callback.onBeforeConvert(order, "orders");

        assertEquals("CONFIRMED", result.getStatus());
    }
}
```

This test proves the callback's **Java logic**, but **does not prove Spring registered the bean or that the callback actually runs during save**.

### 19.2. Spring Data + Couchbase SDK integration test

An integration test can:

1. Start the Spring context, repository, and callbacks under test.
2. Create the test bucket/scope/collection.
3. Call `repository.save(new OrderDocument(id, " confirmed "))`.
4. Read directly with the Couchbase Java SDK from the exact collection.
5. Assert JSON field `status` is `CONFIRMED`, `customer_id` is mapped correctly, and `displayLabel` was not persisted.
6. Call `repository.findById(id)` and assert `displayLabel` was computed after conversion.
7. Assert `createdAt`/`updatedAt` are populated when auditing is enabled and `@Version` is managed properly.
8. Attempt a stale entity update to detect a CAS conflict.

Pseudo-assertion example:

```java
// SDK oracle: read JSON directly, avoid only saving and finding with the same API.
var raw = sdk.bucket("shop")
    .scope("commerce")
    .collection("orders")
    .get(id)
    .contentAsObject();

assertEquals("CONFIRMED", raw.getString("status"));
assertFalse(raw.containsKey("displayLabel"));
```

This check assumes the test already has `sdk` and `id`; `assertFalse` comes from JUnit. It illustrates separating mapping/persistence tests from read-callback tests.

### 19.3. Testing auditing without absolute time comparisons

`createdAt` and `updatedAt` depend on the clock used by auditing. Do not assert a fixed timestamp unless you injected a deterministic test `DateTimeProvider`/clock. Instead:

- Assert values are non-null.
- Or use a controlled clock in tests.
- Verify the creation timestamp is not arbitrarily overwritten on update.
- Verify the actor comes from `AuditorAware` with the expected user.
- Verify `@Version`/CAS changes across mutations and is not manually assigned.

### 19.4. Testing events carefully

If you want to measure callback ordering, use a test-only recorder bean to capture synchronous callbacks within the same operation. However, do not enforce an absolute order across all application events and callbacks if the event multicaster configuration permits async execution.

For after-save notification tests, clearly distinguish:

- “Spring Data published the lifecycle event.”
- “The listener received the event.”
- “The external message was sent successfully.”

These three events are not equivalent.

## 20. Common errors and how to diagnose them

| Symptom | Possible explanation | How to check |
| --- | --- | --- |
| `BeforeConvertCallback` does not run when writing with the Java SDK. | SDK bypasses the Spring Data converter. | Inspect the actual access path; move necessary logic to the application layer or use Spring Data. |
| Tried `BeforeSaveCallback` but IDE cannot find it in the Couchbase package. | Confused API from another Spring Data module. | Use callbacks supported by Couchbase; see `BeforeSaveEvent` if you need to observe events. |
| `@CreatedDate` is null after save. | Auditing not enabled, entity missing `@Version`, or write bypasses framework. | Check `@EnableCouchbaseAuditing`, `@Version`, callback registration, and save path. |
| `createdBy` is not populated. | No matching `AuditorAware` or no principal present. | Check `AuditorAware<T>` type and bean, and security context. |
| `displayLabel` is missing in JSON. | Has `@Transient`, designed not to be persisted. | Check entity after read; do not expect the field in Couchbase. |
| SQL++ finder returns entity with missing data. | Projection does not select enough required fields/metadata. | Check query, aliases, type filter, and how converter materializes entities. |
| `@Version` does not increment like a 1, 2, 3 counter. | Couchbase uses opaque CAS rather than an app counter. | Do not increment version manually; test optimistic locking. |
| Callback sends email twice. | Command was retried or side effect is not idempotent. | Move side effect to outbox/workflow with deduplication. |
| Event listener reports success before write actually finishes. | Event is handled asynchronously or the listened event is not transaction confirmation. | Separate mutation state from listener state. |
| After KV write, SQL++ finder does not see the document yet. | Index/scan consistency has not caught up or query targets wrong keyspace. | Check KV by ID, indexes, query, and scan consistency. |
| TTL expiration does not fire `AfterDeleteEvent`. | Expiry is handled by Couchbase on the server, not via Spring Data delete. | Design separate expiry monitoring/CDC if needed. |
| Entity missing `_class` when written by raw SDK. | Type metadata was not generated by Spring converter. | Inspect JSON and Spring Data query filter/mapping. |
| Callback runs but JSON does not change. | Only modified a `@Transient` field or used a read-side callback. | Check which fields are persisted and which hook is invoked. |
| Tenant A receives Tenant B's data. | Routing/authorization bug, not purely a converter issue. | Verify `bucket.scope.collection` and pre-read/write policies. |

## 21. Self-check exercises

**Question 1.** `OrderDocument` has a `@Transient String displayLabel` field. After `repository.save(order)`, you do not see `displayLabel` in the JSON. Did the save fail?

**Answer:** No. `@Transient` prevents the field from being persisted by normal mapping. It can be recomputed in `AfterConvertCallback`.

**Question 2.** A job directly calls the Java SDK `collection.upsert(id, json)`. Will it automatically run `BeforeConvertCallback<OrderDocument>` and populate `@CreatedDate`?

**Answer:** No. That job bypasses Spring Data mapping/auditing; required rules must be applied where the SDK is used or switched to Spring Data APIs.

**Question 3.** A `BeforeSaveEvent` listener calls a payment API, and then the Couchbase mutation hits a CAS conflict. Will the payment transaction automatically roll back?

**Answer:** No. Lifecycle events do not automatically create a transaction between the DB and the payment system. An appropriate workflow/outbox design is needed.

**Question 4.** A repository uses `@Version long version`. After two saves, `version` does not equal 2. Does that prove a bug?

**Answer:** No. `@Version` in Couchbase is tied to opaque CAS, not an application-incremented counter.

**Question 5.** Calling `findById` sees the new document, but `findByStatus` immediately afterward does not. What should you check?

**Answer:** Verify the keyspace, mapping/type discriminator, index, and scan consistency; do not immediately conclude `BeforeConvert` failed.

**Question 6.** Can you use `AfterConvertCallback` to modify `status` and expect Couchbase to automatically save the new status?

**Answer:** No. `AfterConvertCallback` runs when materializing the entity in the JVM and does not emit mutations. To persist changes, issue a separate controlled write command.

**Question 7.** The application uses a reactive repository but only registered a synchronous `BeforeConvertCallback`. Is the callback guaranteed to run in the `Mono` pipeline?

**Answer:** No. Reactive uses the corresponding reactive callback interfaces. You must register the right type and have integration tests covering the publisher.

**Question 8.** How do you prove a normalized field was **actually written** to Couchbase?

**Answer:** Create an entity with unnormalized input, save it via Spring Data, then read the JSON directly with the SDK from the exact collection and assert the normalized value. A test that only calls `repository.findById` back is not completely independent.

## Takeaways

- **Write:** application selects keyspace and operation → pre-conversion entity callbacks/auditing → `MappingCouchbaseConverter` → KV mutation → result/CAS and corresponding lifecycle events.
- **Read:** KV/SQL++ → converter restores entity → `AfterConvertCallback` → object returned to service.
- **EntityCallback** is suitable for ordered entity transformations, whereas **application events** are suitable for observation; do not confuse the two mechanisms.
- **Auditing** automatically populates metadata when enabled and routed through Spring Data; in Couchbase, `@Version` is important for creation detection.
- **CustomConversions** change how a data type is stored/read; they should not contain business side effects.
- **CAS** is opaque document version metadata and **TTL** is a server expiration mechanism; neither is equivalent to auditing timestamps.
- **Direct Java SDK calls, SQL++ UPDATE, import/ETL, and expiry** do not automatically trigger the full Spring Data lifecycle.
- **Reactive** requires reactive callbacks and a subscriber; do not rely on uncontrolled mutable thread context to resolve tenant or actor.

## References

1. [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Id`, `@Field`, `@Version`, optimistic locking, and auditing.
2. [Spring Data Couchbase — MappingCouchbaseConverter Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/convert/MappingCouchbaseConverter.html): conversion between entities and `CouchbaseDocument`.
3. [Spring Data Couchbase — BeforeConvertCallback Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/mapping/event/BeforeConvertCallback.html): pre-conversion hook on write.
4. [Spring Data Couchbase — AfterConvertCallback Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/mapping/event/AfterConvertCallback.html): post-materialization hook on read.
5. [Spring Data Couchbase — Lifecycle Event Package](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/mapping/event/package-summary.html): events and callbacks available in the module.
6. [Spring Data Couchbase — EnableCouchbaseAuditing Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/repository/auditing/EnableCouchbaseAuditing.html): auditing configuration and options.
7. [Spring Data Commons — Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html): callback registration, `@Order`, synchronous/reactive, and differences from application events.
8. [Spring Data Couchbase — CouchbaseCustomConversions Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/convert/CouchbaseCustomConversions.html): registering custom conversions.
9. [Spring Data Couchbase — Repository Reference](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): CRUD, query derivation, and SQL++.
