# Entity Reading and Writing Mechanism of `MappingCouchbaseConverter`

## 1. Why Is a Conversion Layer Needed?

In Spring Data Couchbase, the application works with **Java entities**, whereas Couchbase stores **JSON documents** in buckets, scopes, and collections. These two representations are not completely equivalent: Java has classes, enums, nested objects, temporal types, constructors, and business properties; JSON primarily has objects, arrays, strings, numbers, booleans, and `null`. `MappingCouchbaseConverter` is the component that maps back and forth between those two worlds.

When using `CouchbaseRepository`, `CouchbaseTemplate`, or the corresponding APIs in reactive flows to save and read **mapped entities**, Spring Data relies on this conversion mechanism. Developers usually do not need to call the converter manually for each operation. However, understanding the data path helps explain why field names in JSON differ from Java property names, why there is a `_class` field, why ID/CAS do not reside in JSON, and why a document readable via SQL++ can still fail to instantiate an entity.

**Lesson objectives**: trace an entity from Java to its Couchbase representation and back; recognize the roles of mapping metadata, conversion, type information, and document metadata; and diagnose common read/write errors.

## 2. Where Does `MappingCouchbaseConverter` Sit?

`MappingCouchbaseConverter` is an implementation of `CouchbaseConverter`, and it provides two core operations:

- `write(Object source, CouchbaseDocument target)`: reads data from a Java object and writes it into a document representation.
- `read(Class<R> clazz, CouchbaseDocument source)`: constructs an object of the requested type from a document representation.

`CouchbaseDocument` is an **intermediate object in Spring Data** that holds JSON-convertible fields along with metadata such as ID and expiration time. It is not synonymous with a raw JSON string. The encoding/decoding step with the Couchbase Java SDK takes place at a lower integration layer.

`CouchbaseMappingContext` supplies metadata about entities and individual properties; the converter uses this metadata to decide which fields to read, their stored names, and how to instantiate objects. `CouchbaseCustomConversions` and `ConversionService` assist with type conversion when a Java value cannot be represented directly in JSON.

```mermaid
flowchart LR
    A["Java Entity"] -->|"write"| B["MappingCouchbaseConverter"]
    B --> C["CouchbaseDocument"]
    C -->|"encoded via SDK layer"| D["JSON in Couchbase"]
    D -->|"read via SDK layer"| E["CouchbaseDocument"]
    E -->|"read"| F["Java Entity"]
    M["MappingContext + CustomConversions"] -.-> B
    M -.-> E
```

Here, **the converter handles data mapping**, while selecting the bucket/scope/collection, invoking KV or SQL++, indexing, write durability, transactions, and reactive orchestration belong to other layers. The converter does not create indexes on its own and does not guarantee query consistency by itself.

## 3. Which Metadata Controls Mapping?

| Component | Meaning During Reading and Writing |
| --- | --- |
| `@Document` | Marks a domain type as a Couchbase document; can declare expiry and certain document settings. |
| `@Id` | Maps the document identifier key. The key is managed as document metadata, not as an ordinary JSON field. |
| `@Field` | Declares a persisted property and can rename the field using `@Field("stored_name")`. Some unannotated properties can still be mapped, but explicit declaration clarifies the data contract. |
| `@Transient` | Excludes a property from Spring Data persistence/reading. |
| `@TypeAlias` | Allows using an alias for type information when the converter writes a type discriminator; compatibility must be managed when changing the alias. |
| `@Version` | Binds a property to the CAS value for optimistic locking when going through template/repository; it is not an auto-incrementing version counter inside JSON. |
| Constructor, factory, record | Determines how Spring Data creates instances when reading documents, especially for immutable entities. |

Note the two different levels of information:

1. **Fields inside the JSON body**, such as `customer_name`, `status`, `lines`, and, by default configuration, `_class`.
2. **Couchbase metadata**, including the document key (ID), CAS, and expiry/TTL. These are attached to the document on the server but are not business fields in the JSON body.

A Java property named `customerName` annotated with `@Field("customer_name")` will appear under the key `customer_name`. SQL++ statements and indexes on this field must use the **stored name**. Do not treat every Jackson annotation, such as `@JsonProperty`, as equivalent to Spring Data Couchbase mapping annotations; they are mechanisms with separate scopes.

## 4. End-to-End Example: Persisting an Order

Suppose a system has an order consisting of a document key, customer, status, and list of order lines. Use a Java record to represent an immutable entity; Spring Data supports the record's canonical constructor to reconstruct the object.

```java
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public record OrderDocument(
    @Id String id,
    @Field("customer_name") String customerName,
    @Field Status status,
    @Field List<OrderLine> lines
) {
    public enum Status { CREATED, PAID }

    public record OrderLine(String sku, int quantity) {}
}
```

An illustrative instance:

```java
OrderDocument order = new OrderDocument(
    "order::42",
    "Lan",
    OrderDocument.Status.PAID,
    List.of(
        new OrderDocument.OrderLine("BOOK-01", 2),
        new OrderDocument.OrderLine("PEN-02", 3)
    )
);
```

Expected JSON body, with the default type key and assuming the class is in package `com.example.orders`:

```json
{
  "_class": "com.example.orders.OrderDocument",
  "customer_name": "Lan",
  "status": "PAID",
  "lines": [
    { "sku": "BOOK-01", "quantity": 2 },
    { "sku": "PEN-02", "quantity": 3 }
  ]
}
```

The Couchbase key is `order::42` and there **does not need to be** an `"id": "order::42"` field in the body. The `_class` key name and class value illustrate the default behavior; an application can change the type key configuration or use an alias. The order of JSON keys has no business significance.

Reading and writing at the converter level can be visualized directly as follows:

```java
// converter is a Spring-configured MappingCouchbaseConverter bean.
CouchbaseDocument stored = new CouchbaseDocument();
converter.write(order, stored);

Object documentKey = stored.getId();       // document key metadata
var jsonReady = stored.export();            // map/list-structured payload

OrderDocument restored =
    converter.read(OrderDocument.class, stored);
```

The snippet above demonstrates **in-memory mapping**; it does not call the server, does not perform an `upsert`, and does not prove that the document has been persisted durably. In a real application, `repository.save(order)` or `CouchbaseTemplate` coordinates the converter with the corresponding Couchbase operation.

## 5. Write Flow: From Java Entity to Couchbase

When writing an entity, the conceptual process consists of:

1. **Resolving entity and metadata**: the converter consults `CouchbaseMappingContext` to determine the root type, persisted properties, field names, and annotations.
2. **Extracting ID and document information**: the value from `@Id` becomes the document key. Expiry configuration (such as `@Document(expiry = 3600)`) is converted into expiration metadata; it does not create an `expiry` JSON field.
3. **Iterating over properties to persist**: properties with `@Transient` are skipped; `@Field` determines the JSON name. `null` values under default mapping rules are typically not written as fields in the document.
4. **Converting values**: simple types use their corresponding JSON representations; enums, dates/times, and value objects may go through default converters or custom converters. Nested objects are traversed recursively, and collections and maps become arrays/objects.
5. **Writing type information when needed**: the type mapper may insert a discriminator, usually `_class`, into the body to assist type resolution during reads, especially in polymorphic scenarios.
6. **Building the intermediate representation**: the result is placed into a `CouchbaseDocument`; the next integration layer encodes the payload and executes the appropriate write operation.

For example, `List<OrderLine>` is converted into a JSON array containing nested objects; the Java enum `PAID` is represented by its corresponding string value. These transformations can change if the application has registered custom converters.

**Common misconception**: calling `write` is not equivalent to calling `save`. It has not communicated with the cluster, nor handled retries, durability, or CAS conditions; those concerns belong to the persistence pipeline.

## 6. Read Flow: From Couchbase Back to Entity

On the read path, the data access layer retrieves the JSON along with returned metadata and constructs a `CouchbaseDocument` representation. Then the converter:

1. **Determines the target type** from the requested Java type and the type metadata in the document (if present). The discriminator can influence the concrete type instantiated in an inheritance/polymorphic hierarchy.
2. **Resolves the constructor/factory**: Spring Data prioritizes the instantiation method defined by persistence metadata, such as a single constructor, a constructor annotated with `@PersistenceCreator`, or the canonical constructor of a Java record.
3. **Matches parameters and properties** by Java property name and `@Field` configuration; fields present in JSON are converted into appropriate Java values.
4. **Recursively reads nested objects and collections**; enums, temporal types, and special domain types are converted via their corresponding read paths.
5. **Populates metadata back onto the entity**: the ID is restored from the document key. When reading via a repository/template with versioning support, the `@Version` field is populated with the CAS value returned by the server.

Creating an instance and populating properties are two logical steps. For a Java class with a no-arg constructor, Spring Data typically instantiates it and then assigns fields. For an immutable class or record, parameters must be supplied to the constructor, and the framework may need a copy-creator mechanism to populate properties outside the constructor.

### Constructors of Immutable Entities

The record example in Section 4 is convenient because component names bind directly to the data being read. If writing a class with multiple constructors, explicitly mark the persistence constructor when needed:

```java
@PersistenceCreator
public Customer(String id, String name) {
    this.id = id;
    this.name = name;
}
```

When using immutable classes, pay attention to constructor parameter names, preserving parameter name information at compile time, the ability to map required fields, and how to handle legacy documents missing fields. A constructor with a primitive `int` cannot accept `null` like a reference type `Integer`; if historical data might omit the field, a clear default/migration strategy is required.

### Missing Fields, `null`, and Schema Evolution

A JSON document missing `customer_name` differs structurally from a document containing `"customer_name": null`, though both can produce a Java `null` value when read. If the object requires a strict constructor or a validation rule that forbids `null`, an error can occur during entity instantiation. Therefore, avoid assuming that adding a `non-null` property to a class will automatically remain compatible with all previously stored documents.

Renaming a Java property while keeping `@Field("customer_name")` intact generally preserves the storage contract; changing the JSON field name itself must be accompanied by compatible reads, data transformation, or migration.

## 7. Table of Common Conversion Rules

| Java Value | Typical Stored Representation | Points to Verify |
| --- | --- | --- |
| `String`, `boolean` | JSON string, boolean | Ensure consistent field naming. |
| `byte`, `short`, `int`, `long`, `float`, `double` | JSON number | Watch value ranges, precision, and numeric types returned when querying via SQL++. |
| `enum` | Usually the enum constant name as a string | Renaming an enum constant can make old documents unreadable. |
| `List<T>`, arrays, `Map<String,T>` | JSON array, object | Element types and nested structures must remain compatible. |
| Nested entity/POJO | Nested JSON object | Constructors and metadata of the nested type still apply. |
| `Date`, `Calendar`, and `java.time` types | Number or string via the corresponding converter | Unit conventions, timezones, and default converters depend on type/version; verify via round-trip tests. |
| Value objects like `EmailAddress` | Simple JSON type or structure depending on custom converter | Register both write and read directions for a stable round-trip. |
| `null` | Usually omitted when writing | Establish conventions distinguishing missing fields, `null`, and default values. |

**For money and date/time**, avoid inferring precision, millisecond/second units, or timezones solely from the Java type name. Define an explicit storage contract and verify the exact output produced by the version in use. A date/time value written as a number can cause major discrepancies if the reader misinterprets the unit.

## 8. `_class`, Type Aliases, and Backward Compatibility

Type information helps the converter reconstruct the concrete class when the declared Java type is a superclass/interface or a nested value that may belong to multiple subtypes. In common configurations, the type mapper uses the `_class` key; the value can be a fully qualified class name or an alias.

Example:

```java
import org.springframework.data.annotation.TypeAlias;

@TypeAlias("order")
@Document
public class OrderDocument {
    // Mapped properties.
}
```

When the type mapper supports aliases and the entity is already known in the mapping context, the type hint can use `"order"` instead of a long class name. This reduces direct coupling to package names, yet **an alias is also part of the data contract**: changing an alias requires considering previously stored documents. Do not strip `_class` arbitrarily if the application relies on it for polymorphic reads or entity-type-filtered queries.

The type key is managed by Spring Data in the **JSON body**, unlike the document key in Couchbase metadata. A custom SQL++ query must ensure it retains the information required by the mapping pipeline; if it selects only a few loose fields or uses `SELECT RAW`, the result may suit a DTO/projection better than a full entity.

## 9. Where Do Custom Converters Intervene?

When a domain type has no suitable JSON representation, you can register **bidirectional** converters. For example, a `SkuCode` value object is always stored as a string:

```java
public record SkuCode(String value) {}

@WritingConverter
public class SkuWriteConverter implements Converter<SkuCode, String> {
    @Override
    public String convert(SkuCode source) {
        return source.value();
    }
}

@ReadingConverter
public class SkuReadConverter implements Converter<String, SkuCode> {
    @Override
    public SkuCode convert(String source) {
        return new SkuCode(source);
    }
}
```

Required imports: `org.springframework.core.convert.converter.Converter`, `org.springframework.data.convert.ReadingConverter`, and `org.springframework.data.convert.WritingConverter`. In configuration based on `AbstractCouchbaseConfiguration`, converters can be registered via the converter-extension API of the version in use, for example:

```java
@Override
protected void additionalConverters(List<Object> converters) {
    converters.add(new SkuWriteConverter());
    converters.add(new SkuReadConverter());
}
```

Another configuration style may provide `CouchbaseCustomConversions` directly. What matters is that the converter **must be registered**; merely annotating the converter class or placing it on the classpath is not enough. Using `@WritingConverter` and `@ReadingConverter` removes directional ambiguity, especially when both source and target types are simple types.

Avoid registering overly broad converters that unintentionally transform every `String` or `Map` value. Whole-entity conversion also requires caution because it can affect field mapping, type discriminators, and metadata property handling. When only a single field requires special formatting, consider a property converter or a dedicated value object instead of replacing how the entire entity is written.

## 10. How Do ID, TTL, and CAS Relate to the Converter?

These three are easily confused with JSON fields:

| Component | Data Source | Practical Impact |
| --- | --- | --- |
| ID | `@Id` / Couchbase document key | Uniquely identifies the document in the collection; used in KV operations and when materializing the entity. |
| TTL / expiry | `@Document` configuration or save operation options | Determines document lifetime managed by Couchbase; not a default field named `ttl`. |
| CAS | Version metadata from server | Supports compare-and-swap and `@Version` to prevent overwriting concurrent updates. |

For example, with an entity having:

```java
@Id
private String id;

@Version
private long version;
```

`version` receives the CAS when reading the entity through template/repository and is used when saving back with optimistic locking checks. When another task has updated the document, a save based on the stale CAS can fail with `OptimisticLockingFailureException`. The typical handling is to re-read, reapply the business change, and retry saving in a controlled manner; never treat CAS as a self-incrementing counter.

With `@Document(expiry = 3600)`, the unit of the example parameter is seconds; expiry is Couchbase's responsibility. Setting per-write expiry, how TTL is updated, and TTL preservation policies also depend on the operation API and SDK version, so test them separately if required by business rules.

## 11. Same Converter, Different Behavior Across Data Access Paths

- **Repository** provides an entity-centric API and leverages mapping metadata. Derived query methods typically require appropriate indexes for SQL++.
- **CouchbaseTemplate** gives more direct control over access operations, while mapped entity reads/writes still use the Spring Data converter.
- **ReactiveCouchbaseTemplate / ReactiveRepository** change asynchronous orchestration and backpressure; the principles of converting entities to documents and back remain fundamentally similar.
- **Custom SQL++ queries** may return a full document, a projection, or a scalar. The converter cannot reconstruct fields excluded from the result or synthesize metadata that the query did not carry along.
- **SDK `JsonObject` / raw JSON** works directly with the payload; when using the raw SDK, do not assume `@Field`, `@Id`, or `@TypeAlias` annotations will be applied as in Spring Data.

For instance, if `customerName` is mapped to `customer_name`, a hand-written query filtering on `customerName` may fail to match data. If you only need an aggregate count report of orders, using an appropriate projection/DTO is clearer than trying to materialize a full `OrderDocument` from a row containing only `COUNT(*)`.

## 12. Common Errors and How to Diagnose Them

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| Field reads back as `null` | Wrong stored field name, field omitted from projection, legacy document missing data, or unsuitable read converter | Compare actual JSON against `@Field`; inspect query result shape and registered converters. |
| Cannot instantiate entity | Unsuitable constructor; parameter name mismatch; missing required field; immutable type lacks a valid instantiation path | Explicitly choose the persistence constructor, review record/default strategies and legacy document compatibility. |
| Number/date conversion error | Wrong representation, wrong time unit, overflow, or one-way custom converter | Specify the storage format clearly; test both old and new data bidirectionally. |
| Cannot resolve type from `_class` | Package/class rename, alias change, unknown type, or wrong discriminator | Check type mapper, alias, and migration strategy; avoid uncontrolled bulk edits to `_class`. |
| Concurrent overwrite rejected | Entity CAS is no longer valid | Re-read and reapply update logic or return a conflict to the caller. |
| SQL++ cannot find field / slow query | Query uses Java property name instead of JSON name; index does not cover predicate | Check actual field name; add appropriate indexes for the query rather than blaming the converter. |
| SDK results differ from repository results | SDK operates directly on JSON, bypassing the Spring Data mapping pipeline | Define clearly which layer owns conversion and use APIs consistently. |

A useful debugging workflow is to compare **four data layers**: (1) the input Java entity, (2) `CouchbaseDocument.export()` on the write path, (3) the actual JSON body plus metadata on the server, and (4) the Java entity after reading. When only step (2) is wrong, check mapping/custom conversion; when the discrepancy is between (2) and (3), check the save operation/SDK; when only step (4) fails, check constructors, type hints, and the returned query data.

## 13. Self-Verification Practice

1. Create the `OrderDocument` from Section 4 with two order lines, write it through the converter into a new `CouchbaseDocument`, and inspect `getId()` and `export()`.
2. Confirm that the JSON contains `customer_name` and does not contain a `customerName` field; compare `status` and the `lines` array with the original entity.
3. Call `read(OrderDocument.class, stored)` and verify the ID, customer name, status, and number of order lines. This is a **round-trip mapping** check and does not require a cluster.
4. Add a new field to the entity. Try reading an old `CouchbaseDocument` lacking that field, and observe the behavior with reference types versus primitive types.
5. Try changing the stored name with `@Field("buyer")`, then compare the document before and after. Note why renaming a stored field is a schema change even though the Java class still compiles.
6. Against a test Couchbase environment, also test `@Version`/CAS and expiry via repository or template, because those features require actual server metadata and operations.

### Self-Check Questions

1. Why cannot `CouchbaseDocument` simply be understood as a JSON string?
2. When persisting `@Id String id`, why might the ID not appear in the JSON body?
3. How does `@Field("customer_name")` affect both writing data and querying?
4. When is the `_class` type hint important, and what is the risk of renaming packages or aliases?
5. Why must custom converters ensure both `write` and `read` directions?
6. Why cannot `MappingCouchbaseConverter.write` completely replace `repository.save`?

## References

- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): entity mapping, constructors, `@Field`, JSON types, converters, and `@Version`.
- [`MappingCouchbaseConverter` API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/convert/MappingCouchbaseConverter.html): `read`/`write` signatures and extension points.
- [`CouchbaseDocument` API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/mapping/CouchbaseDocument.html): payload, ID, expiry, and the `export` method.
- [Spring Data — Custom Conversions](https://docs.spring.io/spring-data/couchbase/reference/data-commons/custom-conversions.html): registering converters and distinguishing read/write directions.

> This content focuses on the entity read/write mechanism of Spring Data Couchbase. Specific choices regarding buckets, scopes, collections, SQL++ indexes, TTL/CAS, transactions, and reactive APIs should be verified further at the corresponding access layer.
