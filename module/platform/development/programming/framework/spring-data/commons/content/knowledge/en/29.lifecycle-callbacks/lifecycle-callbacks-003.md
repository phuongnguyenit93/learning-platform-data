# Choosing Before/After Conversion or Save Callbacks by Store

## 1. Purpose and Scope

In the **Lifecycle and Callbacks** chapter of the **Spring Data Commons** module, this lesson covers choosing the right checkpoint to inspect or modify data during reads and writes.

After this lesson, you should be able to:

- Distinguish modifying an entity before conversion from modifying the storage representation before writing.
- Recognize `AfterConvert` in the read flow and `AfterSave` in the write flow.
- Choose the right interface and method signature for MongoDB, JDBC, or R2DBC.
- Maintain proper entity return contracts, callback ordering, and synchronous/reactive styles.
- Verify the data actually persisted rather than only observing objects in memory.

Entity callbacks share a common extension model, but concrete interfaces and additional parameters are provided by store modules. There is no single `BeforeSaveCallback` signature that substitutes across all data stores.

## 2. Choosing Checkpoints Along Two Processing Directions

### 2.1. Write Flow

A conceptual diagram is often helpful:

```text
Entity from application
    -> BeforeConvert
    -> convert to store write representation
    -> BeforeSave
    -> perform write operation
    -> AfterSave
    -> resulting entity returned to application
```

The write representation may be MongoDB's `Document`, R2DBC's `OutboundRow`, or JDBC's aggregate change plan.

This diagram only illustrates the checkpoints under discussion. Determining new entities, generating identifiers, handling versions, and transactions also have store-specific details.

### 2.2. Read Flow

```text
Data read from store
    -> convert to domain object
    -> AfterConvert
    -> resulting entity returned to application
```

**AfterConvert belongs to the read flow in the stores illustrated in this lesson.** It is not a default step sitting between `BeforeConvert` and `BeforeSave` in the write flow.

For example, MongoDB defines `AfterConvertCallback` as the callback after a domain object is materialized from a `Document` when reading results. See [MongoDB AfterConvertCallback](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/core/mapping/event/AfterConvertCallback.html).

### 2.3. Quick Selection Table

| Need | Point to Consider | Reason |
| --- | --- | --- |
| Normalize domain properties so the mapper writes the new values | BeforeConvert | The mapper has not yet created the storage representation |
| Validate entity before building write data | BeforeConvert or a store-supported validation checkpoint | Can reject early before the write operation |
| Directly adjust the Document or OutboundRow about to be sent | Store-specific BeforeSave | The write representation has been created and supplied to the callback |
| Process the resulting entity after the write operation | AfterSave | The checkpoint's write operation has completed |
| Populate transient state after reading and constructing the entity | AfterConvert | The domain object has been materialized |
| Perform work only when the transaction has committed | Transaction-bound mechanism | AfterSave does not itself provide after-commit semantics |

If you only need to convert one Java type into a storage type, a custom converter may be a more suitable extension point. A callback represents a point in the lifecycle; a converter represents a conversion rule between types.

## 3. Store-Specific Differences to Know Before Coding

| Store | BeforeConvert | BeforeSave | AfterConvert |
| --- | --- | --- | --- |
| MongoDB | Receives entity and collection name | Receives entity, Document, and collection name | Receives loaded entity, source Document, and collection name |
| JDBC | Works with aggregate root before creating aggregate change | Works with aggregate and change plan per JDBC API | After constructing aggregate from query results |
| R2DBC | Receives entity and table SqlIdentifier, returns Publisher | Additionally receives OutboundRow, returns Publisher | After reading entity, returns Publisher |

This is a reference guide, not interface declarations to copy verbatim. When implementing, verify full packages, return types, and signatures in your project's version.

A class with the short name `BeforeConvertCallback` in JDBC differs from the identically named class in R2DBC. In MongoDB, reactive callbacks also use interfaces named such as `ReactiveBeforeConvertCallback`.

An application using multiple stores must register the proper callbacks for each infrastructure. Sharing the repository abstraction does not automatically make a MongoDB callback run for a JDBC repository.

## 4. MongoDB: Modifying the Entity at BeforeConvert

### 4.1. Sample Model

Suppose an application manages customers:

- `displayName` is data to be persisted.
- `displayLabel` is only used transiently after reading.
- `id` is managed by the storage infrastructure according to application configuration.

```java
package com.example.lifecycle.mongo;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("customers")
public class Customer {

    @Id
    private String id;

    private String displayName;

    @Transient
    private String displayLabel;

    public Customer() {
    }

    public Customer(String displayName) {
        this.displayName = displayName;
    }

    public String getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getDisplayLabel() {
        return displayLabel;
    }

    public void setDisplayLabel(String displayLabel) {
        this.displayLabel = displayLabel;
    }
}
```

`@Transient` here is Spring Data's annotation used to exclude a field from persistence mapping. It is not synonymous with a callback and does not automatically compute a value for the field.

The example assumes the application has configured MongoDB and component scanning for the corresponding package. The classes below are separate classes in the same package.

### 4.2. Normalizing Before the Mapper Builds the Document

```java
package com.example.lifecycle.mongo;

import org.springframework.core.annotation.Order;
import org.springframework.data.mongodb.core.mapping.event.BeforeConvertCallback;
import org.springframework.stereotype.Component;

@Component
@Order(200)
public class NormalizeCustomerName
        implements BeforeConvertCallback<Customer> {

    @Override
    public Customer onBeforeConvert(
            Customer entity, String collection) {

        String name = entity.getDisplayName();

        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException(
                    "displayName must not be blank");
        }

        entity.setDisplayName(name.strip());
        return entity;
    }
}
```

If the input is `"  An  "`, the callback returns an entity with `displayName="An"`. Only afterward does the mapper create the `Document`, so the mapped value is also `"An"`.

The key takeaway is that **the modification happens before conversion**. Returning the entity is part of the callback contract, not an optional detail.

The example uses a mutable entity to make the data flow clear. With an immutable entity, the callback can return a new instance; the processing chain must use the returned instance.

The `@Order(200)` value only illustrates how to declare ordering. Do not copy this number as a general rule for every application or every auditing callback.

## 5. MongoDB: Modifying the Document at BeforeSave

### 5.1. Why Modifying the Entity Here May Be Too Late

In MongoDB, `BeforeSaveCallback` is invoked after the entity has already been converted into a `Document`.

If you only do the following:

```text
entity.displayName = "New name"
return entity
```

at this checkpoint, you must not assume that the `Document` waiting to be written also updates automatically.

The MongoDB API explicitly states that modifying persistent fields on the domain object in `BeforeSave` is not used to overwrite already-converted data; to modify write data here, you must modify the `Document`. See [MongoDB BeforeSaveCallback](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/core/mapping/event/BeforeSaveCallback.html).

### 5.2. Example Adding Storage Representation Metadata

```java
package com.example.lifecycle.mongo;

import org.bson.Document;
import org.springframework.data.mongodb.core.mapping.event.BeforeSaveCallback;
import org.springframework.stereotype.Component;

@Component
public class AddWriteFormatVersion
        implements BeforeSaveCallback<Customer> {

    @Override
    public Customer onBeforeSave(
            Customer entity,
            Document document,
            String collection) {

        document.put("writeFormatVersion", 1);
        return entity;
    }
}
```

This callback adjusts the `Document` about to be written. `writeFormatVersion` is storage metadata in the example, not a property on the `Customer` class.

Expected data portion in the document:

```json
{
  "displayName": "An",
  "writeFormatVersion": 1
}
```

The actual document also has an identifier and may have other metadata supplied by mapper configuration.

When choosing to edit raw data, maintain the contract between the storage schema and the model. If it is a business property that the application frequently reads or queries, representing it explicitly in domain mapping may be more appropriate.

### 5.3. Do Not Use AfterSave to Rewrite Just-Persisted Data

`AfterSave` occurs after the checkpoint's write operation. Changing an entity field or editing the document object at this point does not automatically create a new write operation.

If the goal is to alter the record for the current save, choose a checkpoint before data is sent. Calling `save` again from inside a `save` callback can also cause callback loops and make the lifecycle hard to control.

## 6. AfterConvert: Enriching Data After Reading

With the model in section 4, `displayLabel` can be populated after MongoDB has constructed the entity:

```java
package com.example.lifecycle.mongo;

import org.bson.Document;
import org.springframework.data.mongodb.core.mapping.event.AfterConvertCallback;
import org.springframework.stereotype.Component;

@Component
public class PopulateCustomerDisplayLabel
        implements AfterConvertCallback<Customer> {

    @Override
    public Customer onAfterConvert(
            Customer entity,
            Document document,
            String collection) {

        String name = entity.getDisplayName();

        entity.setDisplayLabel(
                name == null ? "(no name)" : name);

        return entity;
    }
}
```

This checkpoint is suitable when transient domain state is needed after materialization. For a simple display value, a computed getter or projection can also satisfy the requirement without a callback; choose based on how the data is used.

Things to distinguish:

- The callback modified the object returned by the read operation.
- The callback does not automatically update the document in the database.
- `displayLabel` continues not to be persisted by the mapper because it has `@Transient`.

If you modify a persistent field in `AfterConvert`, that change might be persisted during a later explicit `save`. Therefore, do not use read callbacks to silently alter durable data unless the application has a clear policy.

### 6.1. Contrasting the Behavior of the Three Callbacks

Sample repository:

```java
package com.example.lifecycle.mongo;

import org.springframework.data.mongodb.repository.MongoRepository;

public interface CustomerRepository
        extends MongoRepository<Customer, String> {
}
```

Usage flow:

```java
Customer saved = repository.save(new Customer("  An  "));

Customer loaded = repository.findById(saved.getId())
        .orElseThrow();
```

Points to observe:

| Observation | Expected Outcome | Related Callback or Mapping |
| --- | --- | --- |
| displayName in raw document | `An` | BeforeConvert normalizes before mapping |
| writeFormatVersion in raw document | `1` | BeforeSave modifies Document |
| displayLabel in raw document | Absent | @Transient excludes from mapping |
| displayLabel on loaded | `An` | AfterConvert on the read path |
| AfterConvert merely from calling save | Do not assume an implicit read | Save and read are two separate paths |

Do not inspect only the values on `saved` and conclude data was persisted properly. Inspect the raw document and reload through the mapping path.

## 7. JDBC: Notes on the Write Plan and When New Entities Are Determined

In Spring Data JDBC, the aggregate save flow includes critical decisions:

```text
Determine whether aggregate is new or existing
    -> BeforeConvert
    -> create aggregate change and decisions regarding write values
    -> BeforeSave
    -> execute SQL
    -> AfterSave
```

The JDBC documentation describes `BeforeConvert` as the appropriate point when programmatically assigning an ID. Determining whether an aggregate is new or existing already happened before that checkpoint; the decision on the ID sent to the database is formed when converting the aggregate into a write plan. Do not use `BeforeSave` to generate an ID for a new aggregate. See [JDBC Lifecycle Events and EntityCallbacks](https://docs.spring.io/spring-data/relational/reference/jdbc/events.html).

Implications when choosing callbacks:

- If you need to assign domain values before the write plan is created, consider `BeforeConvert`.
- Do not apply MongoDB's rule by assuming all entity changes in `BeforeSave` behave identically in JDBC.
- Inspect the aggregate change contract and specific API before altering the write plan.
- Do not assign an ID and assume insert/update will be re-selected based on the new ID.

Application-generated IDs must also align with the new-entity detection strategy and the store schema. A callback is where a designed step executes, not a substitute for the entire identity contract.

Spring Data JDBC dispatches callbacks for the aggregate root along supported paths. Do not assume each child object of an aggregate receives an independent callback. If data inside the aggregate needs processing, it can be done from the root callback with an explicit scope.

## 8. R2DBC: Same Checkpoints, Reactive Contract

### 8.1. Interface Name and Return Type

In R2DBC, `BeforeConvertCallback` lives in package:

```text
org.springframework.data.r2dbc.mapping.event
```

and its method returns `Publisher<T>`. Not having a `Reactive` prefix in the interface name does not make it a synchronous callback.

A separate model for the R2DBC example:

```java
package com.example.lifecycle.r2dbc;

import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Table;

@Table("customers")
public record SqlCustomer(
        @Id Long id,
        String displayName) {
}
```

Callback:

```java
package com.example.lifecycle.r2dbc;

import org.reactivestreams.Publisher;
import org.springframework.data.r2dbc.mapping.event.BeforeConvertCallback;
import org.springframework.data.relational.core.sql.SqlIdentifier;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
public class NormalizeSqlCustomerName
        implements BeforeConvertCallback<SqlCustomer> {

    @Override
    public Publisher<SqlCustomer> onBeforeConvert(
            SqlCustomer entity, SqlIdentifier table) {

        return Mono.fromSupplier(() -> {
            String name = entity.displayName();

            if (name == null || name.isBlank()) {
                throw new IllegalArgumentException(
                        "displayName must not be blank");
            }

            return new SqlCustomer(
                    entity.id(),
                    name.strip());
        });
    }
}
```

The example uses Java 17 or newer for records and assumes the application has configured the store, schema, and corresponding component scanning.

The callback returns a publisher emitting the new entity. Do not call `subscribe()` inside the callback to run a separate branch, and do not call `block()` to force the pipeline synchronous.

If the entity is unchanged, return a publisher emitting that entity, such as `Mono.just(entity)`. Do not use an empty publisher merely to express "no changes".

The signature and contract of the checkpoint are described at [R2DBC BeforeConvertCallback](https://docs.spring.io/spring-data/r2dbc/docs/current/api/org/springframework/data/r2dbc/mapping/event/BeforeConvertCallback.html).

### 8.2. R2DBC BeforeSave Works with OutboundRow

Before saving, R2DBC can provide the `OutboundRow` created from the entity. If the need is to adjust column values in the representation about to be written, that is the data to inspect at `BeforeSave`.

To modify domain fields before mapping, the name-normalization example above still chooses `BeforeConvert`.

The module's callback list distinguishes:

- `BeforeConvert`: before converting the domain object to an `OutboundRow`.
- `BeforeSave`: before saving, can modify the `OutboundRow`.
- `AfterSave`: after saving, can adjust the returned domain object.
- `AfterConvert`: after the domain object is read from a row.

See [R2DBC EntityCallbacks](https://docs.spring.io/spring-data/relational/reference/r2dbc/entity-callbacks.html).

### 8.3. Callbacks Must Participate in the Same Pipeline

In reactive flows, data produced by a callback must continue being used by the pipeline. If you split off a separate subscription to normalize or validate data, the write operation can run before that branch finishes.

Similarly, synchronous MongoDB callbacks do not substitute for `ReactiveMongoTemplate` callbacks. Synchronous and reactive APIs use their respective callback sets.

## 9. Callback Registration, Ordering, and Scope

### 9.1. Registering in the Right ApplicationContext

The callbacks in the examples are declared with `@Component`. Ensure that:

- The callback package is scanned.
- The template/repository in use is wired to the corresponding callback infrastructure.
- The callback implements the store's exact interface.
- The generic type matches the actual entity.

Instantiating a callback with `new` inside a service does not register it with the store infrastructure. With manually created templates or multiple templates in an application, check how each template receives callbacks.

The [Commons Entity Callbacks documentation](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html) describes stores obtaining callback beans from the `ApplicationContext`, supporting ordering, and allowing the entity to be replaced by the returned instance.

### 9.2. Ordering Only Has Meaning Within the Corresponding Checkpoint

You can use `Ordered` or `@Order` to coordinate multiple callbacks in the same stage. Lower order values generally run earlier according to Spring's sorting rules.

However:

```text
A very small @Order on BeforeSave
    does not move BeforeSave ahead of BeforeConvert
```

The store's lifecycle dictates checkpoints. Callback order only coordinates callbacks applied at the corresponding position.

Do not rely on bean scanning order to express business dependencies. If a normalization step must run before a validation step, declare explicit ordering or combine them into one controllable step.

### 9.3. Callbacks and Lifecycle Events Are Two Different Mechanisms

Entity callbacks return an entity for the processing chain to continue. Lifecycle events serve notification through the event infrastructure.

If the event multicaster runs asynchronously, having a listener mutate an entity in time for the write may no longer preserve the expected order. Stores may also still publish lifecycle events alongside entity callbacks.

Do not perform the same transformation in both a listener and a callback unintentionally, as data could be processed twice. For entity modifications at a defined checkpoint, callbacks generally express the contract more clearly.

### 9.4. Auditing Has Module-Specific Mechanisms

Modules can integrate auditing via callbacks, such as updating created-by, last-modified-by, or modification timestamp fields.

Before writing manual callbacks for the same data fields, check the existing auditing configuration. Two callbacks updating the same field can create subtle ordering dependencies.

Do not assume an auditing order number is fixed across all stores or all versions.

## 10. AfterSave Does Not Mean After-Commit

Consider a save operation inside a service-layer transaction:

```text
Begin transaction
    -> repository save
    -> driver performs write
    -> AfterSave
    -> service continues processing
    -> commit or rollback
```

`AfterSave` reflects the store's post-write checkpoint. If an outer transaction is still open, an error can still occur that rolls back the transaction after this checkpoint.

Therefore:

- Do not treat the name `AfterSave` as proof the transaction has committed.
- Do not assume modifying the entity here creates another write.
- Do not assume an exception from a post-write callback can always revert all changes without an appropriate transaction.

If work must depend on a successful commit, you need a transaction-bound mechanism, such as `@TransactionalEventListener` with the appropriate phase. That mechanism also depends on whether a transaction is actually active; see [Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html).

If the requirement is reliable notification delivery to another system, switching from a callback to an after-commit listener alone does not create a retry/delivery guarantee. Separate reliability design is required, such as an outbox aligned with the application's transaction.

## 11. Execution Path Determines Whether Callbacks Run

Callbacks attach to operations that the module actually integrates into the entity lifecycle.

Query-based updates, bulk operations, native SQL/driver calls, or custom repositories may follow paths that do not materialize entities and do not pass through the expected callback chain.

Specifically, the JDBC documentation states that save/delete-related callbacks are not invoked for derived query methods or annotated queries performing those operations, because the framework does not have all affected aggregates to pass to callbacks.

Distinguish this from reading entities through a supported query: do not infer that every query method disables all read callbacks.

Design implications:

- Callbacks do not replace database constraints across all write paths.
- A critical invariant must be protected at layers matching actual data paths.
- When adding a custom repository, check whether it uses template/entity operations or direct driver access.
- Do not assume root callbacks automatically run for every nested object across all stores.

A normalization callback should behave stably when repeated. For example, calling `strip()` twice still yields the same result, whereas appending a suffix on every save can alter data unintentionally during retries.

## 12. Verifying You Chose the Right Callback

Do not only check that the callback was invoked. Verify the impact at the persistence boundary.

| Question | How to Verify |
| --- | --- |
| Is normalization in BeforeConvert persisted? | Save entity, inspect raw data, then read back |
| Does modifying Document or OutboundRow target the right field/column? | Inspect write representation and data in store |
| Does AfterConvert only modify the loaded object? | Compare returned object against raw data |
| Is a new immutable entity carried forward? | Inspect resulting instance and written data |
| Are callbacks in the right order? | Record checkpoint sequence and order in test |
| What happens to data if transaction rolls back after AfterSave? | Test inside a transaction configured for the store |
| Do update/bulk paths trigger callbacks? | Test the exact API the application uses |
| Does reactive API use the right callbacks? | Subscribe to pipeline in test and observe emitted entity |

For the MongoDB example, a minimal scenario is:

1. Save a `Customer` with name `"  An  "`.
2. Read the collection via raw driver, confirming `displayName="An"`.
3. Confirm `writeFormatVersion=1`.
4. Confirm there is no `displayLabel` field in the document.
5. Read back via repository and confirm `displayLabel="An"`.
6. Save a blank name, observing validation in `BeforeConvert` rejecting the operation.
7. Separately test another update path if the application uses that path.

Do not add extra queries inside a callback just to prove the callback is running. Observation should be performed in tests or appropriate tracing tools.

## 13. Practice Exercise

Pick **one** store and perform the following:

1. List the read/write callbacks supported by the module and version in use.
2. Pick a domain property that needs normalization before mapping.
3. Pick a storage-representation need, if genuinely needed, and identify the checkpoint providing that representation.
4. Pick a transient post-read value; decide between callback, getter, or projection.
5. Register a callback with an explicit generic type and test the actual repository/template path.
6. With immutable entities or reactive APIs, confirm the returned entity is carried forward in the processing chain.
7. Explain what has completed at AfterSave and what still depends on the transaction.

The exercise meets the standard when you can pinpoint **the checkpoint**, **the data mutable at that checkpoint**, **the impact on actual records**, and **store limitations**, rather than relying solely on callback names.