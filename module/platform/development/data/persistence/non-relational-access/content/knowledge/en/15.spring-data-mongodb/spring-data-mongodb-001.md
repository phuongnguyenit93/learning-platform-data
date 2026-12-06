# Document Mapping with @Document, @Id, and Field Names

In a Java application accessing MongoDB, a customer might be represented by a **CustomerDocument** object with a **displayName** property, while the actual document in the collection stores the field **display_name**. Similarly, the Java property **id** is typically stored under the BSON key **_id**; if id is declared as a **String**, the written BSON type can be an **ObjectId** in some cases, rather than defaulting to a BSON String.

**Spring Data MongoDB** helps map back and forth between Java objects and MongoDB documents. The benefit is that repositories and services can operate with meaningful Java types, but developers must understand the mapping rules to avoid queries returning no data, storing the wrong ID type, overwriting old fields, or deploying unsafe migrations.

This lesson belongs to the **Spring Data MongoDB** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. Within the scope of Java applications accessing NoSQL document, key-value, wide-column, and graph models, this lesson focuses on **document mapping**; the examples connect to driver selection, read/write design, indexing, consistency, transactions, scalability, and error handling.

After this lesson, you will be able to:

- Explain the roles of **@Document**, **@Id**, **@MongoId**, and **@Field** in Spring Data MongoDB.
- Distinguish between **Java property names**, **BSON field names**, and **collection names**.
- Understand why **_id** is a special key and why a Java String type does not always guarantee a BSON String.
- Map documents with Java classes/records, nested objects, and common data types.
- Use **MongoRepository** and **MongoTemplate** without confusing property names with database field names.
- Inspect real BSON data, plan field/schema renames, and choose appropriate indexes.
- Write integration tests that catch mapping errors before data reaches production.

## 1. The Mapping Model: Java Objects Differ from BSON Documents

MongoDB stores data as **BSON documents**, organized in **collections**. In Java, an entity/document can be represented by a class or a record. Spring Data uses mapping metadata and converters to translate between the two sides.

~~~mermaid
flowchart LR
    A["Java: CustomerDocument"] --> B["Spring Data MongoDB mapping"]
    B --> C["MongoDB BSON document"]
    D["@Document"] -.-> B
    E["@Id / @MongoId"] -.-> B
    F["@Field"] -.-> B
    C --> G["Collection: customers"]
    H["MongoRepository / MongoTemplate"] --> B
~~~

A simple mapping:

| In Java | In MongoDB | Role |
| --- | --- | --- |
| Class or record **CustomerDocument** | A document in **customers** | Object being stored |
| **@Document(collection = "customers")** | Collection **customers** | Selects where to store |
| **@Id String id** | Field **_id** | Identifies the document |
| **@Field("tenant_id") String tenantId** | Field **tenant_id** | Maps field name between sides |
| **@Field("display_name") String displayName** | Field **display_name** | Keeps Java camelCase even though BSON uses snake_case |
| **Instant createdAt** with appropriate annotation | BSON Date in field **created_at** | Converts type and name |

Annotations are **conversion rules**, not the data itself. Changing an annotation in code does not automatically update documents that were written earlier. A collection may also contain legacy documents, documents missing fields, and documents with different value types if the application does not control the schema.

### The Same Customer on Both Sides

Example Java object:

~~~java
CustomerDocument customer = new CustomerDocument(
    "cust-001",
    "tenant-01",
    "An Nguyen",
    java.time.Instant.parse("2026-11-29T08:00:00Z")
);
~~~

After mapping, the document might look like this in Extended JSON:

~~~json
{
  "_id": "cust-001",
  "tenant_id": "tenant-01",
  "display_name": "An Nguyen",
  "created_at": {"$date": "2026-11-29T08:00:00Z"},
  "_class": "example.CustomerDocument"
}
~~~

**_class** only illustrates type metadata that the default Spring Data configuration may write; the exact class name, presence of the field, and its content depend on the converter/type mapper. If the application has customized mapping, **_class** may not be present. Do not treat the _class line in the example as a business field that always exists.

## 2. @Document: Declaring Collection and Aggregate Metadata

The **@Document** annotation belongs to the package **org.springframework.data.mongodb.core.mapping.Document**. The most commonly used parameter is **collection**, which specifies the name of the collection containing the root document.

~~~java
package example;

import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document(collection = "customers")
public record CustomerDocument(
    @Id String id,
    @Field("tenant_id") String tenantId,
    @Field("display_name") String displayName,
    @Field("created_at") Instant createdAt
) {}
~~~

This is an example of an **immutable Java record**. With Spring Data MongoDB versions that support records, the converter can use the record's canonical constructor to reconstruct the object. In many projects, classes with constructors and getters/setters are also supported.

Effects of **@Document(collection = "customers")**:

- Specifies the MongoDB collection selected when calling a repository/MongoTemplate with **CustomerDocument**.
- Helps the mapping context identify the root object type and related metadata.
- Allows applying related annotations on the document type, such as configuring indexes via supported annotations.

**@Document is not equivalent to CREATE TABLE.** MongoDB may create a collection on first write depending on permissions and engine mechanics, but Spring Data does not automatically create the full schema, data, indexes, and validators solely through the @Document annotation. For production, managing collections/indexes/validation requires an explicit deployment plan.

If the collection name is not explicitly specified, Spring Data has rules to infer a default name from the entity; **you should not rely on the default name** if the application needs a stable name across refactors or class renames. Renaming **CustomerDocument** to **ClientDocument** should not silently cause the repository to access a different collection.

### Root Document and Nested Objects

Not every Java class stored in MongoDB needs @Document. An **Address** class can simply be an object nested inside the Customer document; it is not required to reside in a separate collection.

~~~java
import org.springframework.data.mongodb.core.mapping.Field;

public record Address(
    String city,
    @Field("postal_code") String postalCode
) {}
~~~

Example root having the property:

~~~java
@Field("shipping_address")
private Address shippingAddress;
~~~

The document may contain:

~~~json
{
  "shipping_address": {
    "city": "Da Nang",
    "postal_code": "550000"
  }
}
~~~

Spring Data can map nested objects and lists of nested objects into BSON subdocuments/arrays. It is not an automatic relational join like JPA. The choice between **embedding** or **referencing** must be based on read needs, document size, and update frequency.

## 3. @Id: Which Java Property Becomes _id?

Every MongoDB document has a special **_id** field. In Spring Data, a property marked with **@Id** typically maps to **_id**, whether its Java name is **id**, **customerId**, or something else.

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "orders")
public class OrderDocument {
    @Id
    private String orderId;

    private String status;

    public OrderDocument() {}

    public String getOrderId() { return orderId; }
    public void setOrderId(String orderId) {
        this.orderId = orderId;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) {
        this.status = status;
    }
}
~~~

With **orderId = "order-42"**, the field stored in MongoDB is **_id**, not **orderId**:

~~~json
{
  "_id": "order-42",
  "status": "PENDING"
}
~~~

**@Id does not by itself decide whether the domain ID must be a String, UUID, or ObjectId.** It only participates in how mapping selects the identifier field and converts types. The BSON type of _id must be understood separately.

### 3.1. The Roles of _id

- **_id** identifies the document within the collection and has a corresponding unique index mechanism according to MongoDB semantics.
- Lookup by ID on a repository can use APIs such as **findById(id)**.
- Email addresses or phone numbers should not be used as _id if those details can change.
- A document cannot simply update **_id** like a normal mutable field; changing an ID requires a process of creating a new document/updating references/migration.
- For multi-tenant systems, if an ID is only unique within a tenant, the scope must be clearly designed; each document's _id must still adhere to collection rules. A globally unique ID or a consistently encoded composite key can be used.

**Note on sharding:** the uniqueness guarantee scope of _id and indexes in a sharded collection depends on shard key/topology rules. Do not assume a single _id index suffices to enforce all cluster-wide business ID uniqueness constraints in every sharded configuration. Verify the key/partitioning strategy before release.

### 3.2. @Id String and Unexpected ObjectId Conversion

This is a very common pitfall. When an entity uses **@Id String id**, Spring Data MongoDB may attempt to convert the String value into a **BSON ObjectId** if the content is a valid ObjectId hex string; if it cannot be converted, the value may be written as a BSON String.

Example:

| Java Value of id | Possible Default BSON _id Mapping by Spring Data | Issue |
| --- | --- | --- |
| **"cust-001"** | BSON String | Not a valid ObjectId hex string |
| **"507f1f77bcf86cd799439011"** | BSON ObjectId | A 24-character hex string may be type-converted |
| Java **ObjectId** | BSON ObjectId | Explicit technical type, but domain is tightly coupled to MongoDB |

MongoDB treats **ObjectId("507f...")** and **String "507f..."** as two values of **different types**. Therefore, a native driver query using a BSON String may not find a document that Spring Data stored with a BSON ObjectId _id.

Example query using the MongoDB Java Driver:

~~~java
import org.bson.Document;
import org.bson.types.ObjectId;
import static com.mongodb.client.model.Filters.eq;

// Case where the document actually stores _id as ObjectId:
Document found = mongoCollection
    .find(eq("_id", new ObjectId(
        "507f1f77bcf86cd799439011"
    )))
    .first();

// Querying with BSON String may not match the same document:
Document notSameType = mongoCollection
    .find(eq("_id", "507f1f77bcf86cd799439011"))
    .first();
~~~

These two snippets illustrate the boundary between the **native driver** and the **Spring Data converter**. When using MongoRepository.findById(String), Spring Data can apply conversion based on entity metadata; when using a native collection, the code must pass the exact BSON type.

Do not infer the storage type merely by looking at the Java class. Inspect actual documents, indexes, and configured converters.

## 4. @MongoId: Explicitly Specifying the ID Storage Type When Needed

Spring Data MongoDB also provides the **@MongoId** annotation. Unlike the general mapping of @Id, it allows more explicit control over the ID type; default handling of @MongoId and specifying **FieldType** should be verified against the Spring Data version in use.

If the domain requirement is that **string IDs be preserved as-is**, you can use:

~~~java
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.MongoId;
import org.springframework.data.mongodb.core.mapping.FieldType;

@Document(collection = "customers")
public record CustomerWithStringId(
    @MongoId(FieldType.STRING) String id,
    String displayName
) {}
~~~

With id **"507f1f77bcf86cd799439011"**, the intent here is to store a **BSON String**, even though it looks like an ObjectId. This is useful when multiple NoSQL systems or APIs standardize on a String format and you do not want the _id type to depend on the string content.

Conversely, if intentionally using ObjectId:

~~~java
import org.bson.types.ObjectId;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "customers")
public record CustomerWithObjectId(
    @Id ObjectId id,
    String displayName
) {}
~~~

When exposing ObjectId in a JSON API, an adapter can convert via **id.toHexString()** and parse back with **new ObjectId(hex)** after validating input. However, if the business uses UUIDs or a stable customerCode across multiple systems, there is no need to force the domain to use ObjectId.

### Choosing @Id or @MongoId?

| Requirement | Usually Reasonable Choice |
| --- | --- |
| Application already uses default Spring Data mapping and clearly understands the _id type | **@Id** |
| Technical ID is genuinely an ObjectId | **@Id ObjectId** or explicit ObjectId mapping configuration |
| 24-hex strings must retain BSON String type | **@MongoId(FieldType.STRING)** |
| Domain ID is a UUID, exchanged as canonical String | Consider **@MongoId(FieldType.STRING) String id** and consistent domain converter |
| Store UUID as an appropriate BSON binary subtype | Configure UUID representation/converter per version and test round-trip |

**Do not change the BSON _id type on a running system simply by swapping annotations.** If a collection already has ObjectId _ids and a new version queries for String _ids, the read path may fail to find old documents. Changing the ID format is usually a migration involving mapping and reference updates, not a one-line refactor.

## 5. @Field: Renaming the BSON Field While Keeping the Java Property Name

The **@Field** annotation belongs to **org.springframework.data.mongodb.core.mapping.Field**. It lets you specify the field name or target type configuration in MongoDB without renaming the Java property.

Example:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document(collection = "customers")
public record CustomerNames(
    @Id String id,
    @Field("first_name") String firstName,
    @Field("last_name") String lastName,
    @Field("is_active") boolean active
) {}
~~~

Document:

~~~json
{
  "_id": "cust-002",
  "first_name": "An",
  "last_name": "Nguyen",
  "is_active": true
}
~~~

In the repository, methods are written based on **Java property names**, not the renamed BSON names:

~~~java
import java.util.List;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface CustomerNamesRepository
        extends MongoRepository<CustomerNames, String> {
    List<CustomerNames> findByFirstNameAndActive(
        String firstName, boolean active);
}
~~~

Spring Data mapping knows that **firstName** corresponds to **first_name** in BSON when generating supported queries. If a method uses **findByFirst_name** by guessing the BSON field name, it no longer follows standard Java property naming conventions and may not be parsed as intended.

### 5.1. MongoTemplate: Criteria Uses Java Property Names

~~~java
import java.util.List;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

Query query = new Query(
    Criteria.where("firstName").is("An")
        .and("active").is(true)
);

List<CustomerNames> matches =
    mongoTemplate.find(query, CustomerNames.class);
~~~

When **MongoTemplate** has the **CustomerNames** entity metadata, the query uses the Java property **firstName**, and the converter maps it to the **first_name** field upon execution. Do not arbitrarily mix Java names and BSON names, especially in nested field queries.

Conversely, when calling the native MongoDB driver with **MongoCollection<Document>**, the code does not use the Spring Data mapping context and must specify the **actual BSON field**:

~~~java
import static com.mongodb.client.model.Filters.eq;

var nativeResult = mongoClient
    .getDatabase("app")
    .getCollection("customers")
    .find(eq("first_name", "An"))
    .first();
~~~

This difference is why it must be clear **which adapter owns the mapping rules**, especially if a service uses both Spring Data and the MongoDB Java Driver.

### 5.2. Naming Conventions Should Be Consistent

| Situation | Rule to Lock In |
| --- | --- |
| Java uses camelCase, MongoDB uses snake_case | Place **@Field** on fields that need renaming, or use a configured and tested **FieldNamingStrategy** |
| Some fields have legacy names | Keep meaningful Java properties, use @Field pointing to the old name during the compatibility phase |
| Rename Java property during refactor | If @Field still points to the right old BSON field, data can be read without renaming in the database |
| Rename BSON field | Requires migration/backfill, version compatibility, and updating indexes/native queries |
| Field name starts with **$** or contains **.** | Avoid sensitive/hard-to-handle names; check MongoDB field-path rules and version |
| Mapping nested objects | Check both parent and child field names, not just leaf properties |

**@Field does not automatically rename already stored fields.** It changes how Spring Data reads/writes from the moment the new code runs. You must understand the existing data shape so migrations do not accidentally delete fields or create two fields with the same meaning in one document.

## 6. Immutable Mapping with Records and Constructor-Based Classes

In modern Java applications, **records** are well suited for documents with clear structure and a desire to avoid setters. Spring Data MongoDB can map records when supported by the framework version, using the canonical constructor and annotations on components.

~~~java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document(collection = "audit_events")
public record AuditEventDocument(
    @Id String id,
    @Field("aggregate_id") String aggregateId,
    @Field("event_type") String eventType,
    @Field("occurred_at") Instant occurredAt
) {}
~~~

For regular classes, Spring Data needs to know how to construct the object when reading BSON: via a matching constructor, a constructor selected according to framework rules, or metadata like **@PersistenceCreator** when multiple choices exist and one must be explicitly designated. Not every entity is required to have a default constructor plus setters if mapping uses constructor binding.

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document(collection = "products")
public final class ProductDocument {
    @Id
    private final String id;

    @Field("display_name")
    private final String displayName;

    @PersistenceCreator
    public ProductDocument(String id, String displayName) {
        this.id = id;
        this.displayName = displayName;
    }

    public String getId() { return id; }
    public String getDisplayName() { return displayName; }
}
~~~

The example above uses a single constructor and the annotation to clearly illustrate intent; projects must ensure constructor parameter name metadata can be recognized in the build configuration/Spring Data version (or choose an equivalent mechanism).

### @Transient: Properties Computed Only in Java

If there is a field used for calculation that should not be persisted to BSON, Spring Data provides **@Transient**:

~~~java
import org.springframework.data.annotation.Transient;

@Transient
private String calculatedLabel;
~~~

Such a field is not persisted or read by the converter as a persistent property. Do not confuse this with a required constructor field that mapping needs to instantiate the object. If a constructor requires non-persisted data, compute or set defaults in an appropriate place.

Additionally, Jackson's **@JsonProperty** handles names in JSON APIs, not Spring Data MongoDB's BSON field naming rules. One property can have three different names:

~~~text
Java property  : displayName
MongoDB BSON   : display_name       (@Field)
API JSON       : name               (@JsonProperty, if configured)
~~~

Mapping layers operate at different boundaries; do not use Jackson annotations in place of @Field.

## 7. BSON Type Mapping: Not Just Field Names

BSON has concrete types such as **String**, **ObjectId**, **Date**, **Int32**, **Int64**, **Decimal128**, **Array**, **Document**, **Boolean**, and **Binary**. Java also has corresponding types or requires converters.

| Java Type/Value | Common BSON Target | Things to Note |
| --- | --- | --- |
| String | String | String ID with @Id has the ObjectId conversion exception |
| org.bson.types.ObjectId | ObjectId | Coupled to MongoDB format, usually not passed directly across domain boundaries |
| int / Integer | Int32 | Check overflow/results from legacy data |
| long / Long | Int64 | Do not pass large IDs through JavaScript Number which loses precision |
| boolean / Boolean | Boolean | Distinguish null from false if the schema allows null |
| Instant or Date | BSON Date via codec/converter | Timezone/precision rules and configuration must be round-trip tested |
| BigDecimal | May store as String or Decimal128 depending on configuration | Do not assume BSON is always Decimal128 by default |
| List<Address> | Array of subdocuments | Nested mapping, document size, and array queries |
| Map<String, ...> | BSON document | Key names must comply with BSON field constraints and query patterns |
| Enum | Typically mapped to String name by default converter | Renaming enum constants can break reading legacy data |

### 7.1. BigDecimal and Decimal128

For example, to store **exact monetary prices** as BSON Decimal128 rather than relying on BigDecimal's default mapping:

~~~java
import java.math.BigDecimal;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;
import org.springframework.data.mongodb.core.mapping.FieldType;

@Document(collection = "products")
public record ProductPriceDocument(
    @Id String id,
    @Field(targetType = FieldType.DECIMAL128) BigDecimal price
) {}
~~~

Spring Data MongoDB supports specifying **targetType** on @Field for cases like Decimal128. You need to verify converter version, representation limits, scale/rounding, and read-back results. Do not use **double** for monetary amounts just because MongoDB can store the Double type.

### 7.2. Instant, Date, and Timezones

For example, a document has **createdAt = Instant.parse("2026-11-29T08:00:00Z")**. When saved, verify that it becomes a **BSON Date**, not a text string produced by a custom converter. The mapping mechanism for java.time types depends on version/config (native driver JSR-310 codecs and Spring Data converters may handle some types differently), so integration tests are essential.

Use **UTC Instant** for business timestamps; do not store local times lacking an offset. Avoid comparing timestamps as strings if MongoDB actually stores BSON Date.

### 7.3. Nested Documents and Arrays

~~~java
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

public record Contact(
    @Field("email_address") String emailAddress,
    String phone
) {}

@Document(collection = "customers")
public record CustomerWithContacts(
    @Id String id,
    @Field("contact_list") List<Contact> contacts
) {}
~~~

Example BSON:

~~~json
{
  "_id": "cust-003",
  "contact_list": [
    {"email_address": "an@example.com", "phone": "+84000000000"}
  ]
}
~~~

**List<Contact>** is stored as an array containing subdocuments; it does not automatically generate a **contacts** collection. If contacts are large, change frequently, or are accessed independently across multiple aggregates, consider an alternative design rather than embedding everything.

**@DBRef** and **@DocumentReference** are reference mechanisms supported by Spring Data in certain cases, but they are not automatic SQL joins and carry their own costs/lifecycle. Many systems choose to store **explicit reference IDs** and query according to access patterns to avoid hidden additional reads.

## 8. MongoRepository: CRUD Using Mapped Entities

With **CustomerDocument** from section 2:

~~~java
import java.util.List;
import java.util.Optional;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface CustomerRepository
        extends MongoRepository<CustomerDocument, String> {

    List<CustomerDocument> findByTenantId(String tenantId);

    List<CustomerDocument> findByTenantIdAndDisplayName(
        String tenantId, String displayName);

    Optional<CustomerDocument> findByIdAndTenantId(
        String id, String tenantId);
}
~~~

**MongoRepository<CustomerDocument, String>** declares the document entity and the Java-side ID type. Methods like **save**, **findById**, **findAll**, and **deleteById** have repository semantics, while derived methods like **findByTenantId** use Java properties.

Sample service:

~~~java
import java.time.Instant;
import java.util.Optional;

public final class CustomerService {
    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    public CustomerDocument create(
            String id, String tenantId, String name) {
        CustomerDocument doc = new CustomerDocument(
            id, tenantId, name, Instant.now());
        return repository.insert(doc);
    }

    public Optional<CustomerDocument> findForTenant(
            String id, String tenantId) {
        return repository.findByIdAndTenantId(id, tenantId);
    }
}
~~~

In the example, **insert** expresses the intent to create a new document and lets duplicate keys be handled explicitly; **save** can often overwrite an existing document according to repository insert/replace semantics. Do not use **save** as a "single-field update" if you need to preserve other fields outside the mapped object or require concurrency control.

### 8.1. Avoiding Accidental Overwrites When Calling save

A dangerous scenario:

1. A collection has documents with fields **display_name**, **loyalty_points**, **email_verified**.
2. An older application only maps **id** and **displayName**, without reading the new fields.
3. The service calls **save** on the whole entity to change displayName.
4. Depending on mapping/replace behavior, the rewritten document may lose fields not present in the object.

If the goal is just to update one field, it is usually more appropriate to use:

~~~java
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;

Query query = Query.query(
    Criteria.where("id").is("cust-001")
        .and("tenantId").is("tenant-01")
);

Update patch = new Update().set(
    "displayName", "An Updated");

var result = mongoTemplate.updateFirst(
    query, patch, CustomerDocument.class);
~~~

Spring Data MongoDB maps property **id** → **_id**, **tenantId** → **tenant_id**, and **displayName** → **display_name** when executing against the **CustomerDocument** entity. **updateFirst** avoids replacing the entire document when only one field is needed, though concurrency control and versioning must still be addressed appropriately.

The core practice is to **use Query/Update at the Spring Data layer with Java properties** and inspect raw BSON after writing. With MongoTemplate, read the exact result type returned by the actual method; do not equate matched document count with modified document count or with durability acknowledgment level.

### 8.2. @Version for Optimistic Locking

Spring Data has the **@Version** annotation for certain document/entity types:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "inventory")
public class InventoryDocument {
    @Id
    private String id;

    private long quantity;

    @Version
    private Long version;

    // Constructors/getters/setters per mapping configuration.
}
~~~

With optimistic locking, repositories/templates can attach a version condition to detect updates from a stale copy. On conflict, the code must handle the error appropriately, re-read, and make a business decision; do not blindly retry if the operation is not idempotent. Effectiveness and conflict detection also depend on the actual write path, write concern, API used, and whether all writers respect the version.

## 9. Indexes and Uniqueness Are Tied to Actual BSON Fields

**@Id** participates in the _id index, but other queries like **findByTenantIdAndDisplayName** require separate index evaluation. For queries filtering by tenant and name, a compound index may be appropriate:

~~~javascript
db.customers.createIndex({
  tenant_id: 1,
  display_name: 1
});
~~~

In Spring Data, indexes can be described using annotations:

~~~java
import org.springframework.data.mongodb.core.index.CompoundIndex;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "customers")
@CompoundIndex(
    name = "tenant_display_idx",
    def = "{'tenant_id': 1, 'display_name': 1}"
)
public class IndexedCustomerDocument {
    // Fields and corresponding @Field annotations declared here.
}
~~~

**Important:** annotations describe index metadata, but whether indexes are automatically created on startup depends on **auto-index-creation configuration and Spring Data version**. In many modern configurations, automatic index creation is not enabled by default. For production, prefer managing indexes through a migration/deployment workflow, monitoring impact and verifying that indexes exist with the exact keys and options.

### 9.1. Unique Index per Tenant or Whole Collection?

If **customerCode** is only unique within each tenant, the unique index must be designed on **(tenant_id, customer_code)**, not just customer_code across the whole collection:

~~~javascript
db.customers.createIndex(
  {tenant_id: 1, customer_code: 1},
  {unique: true, name: "uk_tenant_customer_code"}
);
~~~

In a sharded environment, unique index rules depend on the shard key and MongoDB capabilities; verify the topology before creating unique constraints. Moreover, a unique index does not replace tenant authorization checks on every query.

**Indexes should derive from access patterns**: filters, sorts, projections, number of documents examined, and data distribution characteristics. Do not automatically create an index on every field just because it is annotated with @Field.

## 10. Renaming a Field Is a Migration, Not Just Editing @Field

Suppose the old version stored:

~~~json
{
  "_id": "cust-001",
  "fullName": "An Nguyen"
}
~~~

The new version wants to use Java **displayName** and BSON **display_name**:

~~~java
@Field("display_name")
private String displayName;
~~~

If you only deploy the new code, old documents **do not automatically generate display_name**. When read by the new converter, the displayName property may be null or a default value depending on the model. Afterwards, if the service saves the whole document back, it might inadvertently drop the old field or unmapped data.

A safer migration workflow:

1. **Survey the actual schema:** count documents with **fullName**, **display_name**, both, or neither; record unusual value types.
2. **Define the new contract:** official BSON field name, type, nullability, default, indexes, and APIs using it.
3. **Prepare compatibility phase:** the application can read both old and new formats through an adapter/converter or explicit migration code as needed; define the source of truth.
4. **Batch backfill:** migrate old data with checkpoints, error record handling, and write-load throttling.
5. **Switch write and query paths:** once all running versions are compatible, write **display_name** properly and use indexes on the right field.
6. **Reconcile:** compare counts, before/after data, missing fields, indexes, and query results; prepare rollback.
7. **End legacy field support:** only after the compatibility window closes and old jobs and events no longer use it.

Example MongoDB Shell script illustrating rename once old writers are confirmed gone and there are no field name conflicts:

~~~javascript
db.customers.updateMany(
  {
    fullName: {$exists: true},
    display_name: {$exists: false}
  },
  {$rename: {fullName: "display_name"}}
);
~~~

**$rename** modifies documents in the database, completely unlike @Field which only configures mapping. The illustrative script does not address cross-document transactions, concurrent writers, mixed-version deployments, documents containing both fields, or rollback strategies. For production data, a checkpointed/batched migration tested beforehand is required.

### 10.1. Converting _id ObjectId to BSON String Is Harder Than Renaming a Field

The **_id** value is the document identifier; it cannot simply be renamed to a different type using **$rename** like an ordinary field. If the old version used **ObjectId** and the new version requires **String UUID**:

- Define a stable new ID for each old document; **do not generate a new UUID on every read**.
- Store the **oldObjectId → newUuid** mapping with uniqueness and progress tracking.
- Create new documents or a new collection with _id of the right type, updating all references and events/caches according to plan.
- Maintain a compatible read path or mapping table during the transition period.
- Reconcile under concurrent writes, network errors, and rollback.

**@MongoId(FieldType.STRING)** only enforces how new code intends to store/read the field type; it does not automatically convert old documents that already have a BSON ObjectId into a BSON String.

## 11. Reading and Inspecting Real BSON Data in Integration Tests

Unit tests with a mocked MongoRepository do not prove mapping works properly. Integration tests must write entities via Spring Data, then inspect the **raw document** using the MongoDB Java Driver or MongoTemplate collection to observe the actual field names and BSON types.

Example outline with a Spring Boot test slice:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static com.mongodb.client.model.Filters.eq;

import java.time.Instant;
import org.bson.Document;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.mongo.DataMongoTest;
import org.springframework.data.mongodb.core.MongoTemplate;

@DataMongoTest
class CustomerMappingTest {
    @Autowired
    MongoTemplate template;

    @Test
    void storesExpectedBsonFieldNames() {
        template.insert(new CustomerDocument(
            "cust-001", "tenant-01", "An Nguyen",
            Instant.parse("2026-11-29T08:00:00Z")
        ));

        Document raw = template.getCollection("customers")
            .find(eq("_id", "cust-001"))
            .first();

        assertThat(raw).isNotNull();
        assertThat(raw.getString("_id")).isEqualTo("cust-001");
        assertThat(raw.getString("tenant_id"))
            .isEqualTo("tenant-01");
        assertThat(raw.getString("display_name"))
            .isEqualTo("An Nguyen");
        assertThat(raw.containsKey("displayName")).isFalse();
        assertThat(raw.getDate("created_at")).isNotNull();
    }
}
~~~

**@DataMongoTest** needs to connect to a suitable test MongoDB (or Testcontainers per project setup); the annotation does not itself guarantee a database is running in every environment. This code assumes a clean test collection or each test using unique IDs/cleanup to avoid duplicate key collisions.

Very important additional checks:

- With **@Id String** holding a 24-hex value, is raw **_id** a BSON String or an ObjectId?
- With **@MongoId(FieldType.STRING)**, is raw **_id** preserved as a String?
- Does querying **findByTenantIdAndDisplayName(...)** match documents stored under **tenant_id/display_name**?
- When a BSON field is absent or null, can the record/class constructor read and handle it properly?
- Do embedded documents have the right nested paths and array types?
- Do Instant, BigDecimal/Decimal128, enums, and IDs round-trip with the right types and values?
- When renaming fields in a mixed-version deployment, can both old and new data be read?
- Does repository **save** drop unmapped fields when the application runs with old/new schemas?

### 11.1. A Dedicated Test to Prove String IDs Are Not Type-Converted

~~~java
import org.bson.Document;
import org.springframework.data.mongodb.core.MongoTemplate;

template.insert(new CustomerWithStringId(
    "507f1f77bcf86cd799439011", "An"
));

Document raw = template.getCollection("customers")
    .find(com.mongodb.client.model.Filters.eq(
        "_id", "507f1f77bcf86cd799439011"))
    .first();

if (raw == null
        || !(raw.get("_id") instanceof String)) {
    throw new AssertionError("_id must be BSON String");
}
~~~

This snippet is a standalone test fragment assuming **template** is provided by the integration test environment and the collection is properly cleaned up. It verifies the **actual BSON type**, not just whether the repository can look up the entity by String.

## 12. Common Mapping Mistakes

| Symptom | Common Cause | Fix Direction |
| --- | --- | --- |
| Repository finds by id, native BSON String find returns nothing | 24-hex @Id String was converted to BSON ObjectId | Check raw _id; unify ID mapping or use @MongoId with the right type |
| MongoTemplate query on **display_name** behaves unexpectedly | Mixing BSON names and Java property names in mapped queries | For entity queries, use Java properties; for native driver, use BSON fields |
| Renaming class causes app to read an empty collection | Relying on inferred collection name from class name | Use fixed @Document(collection = "...") and intentional migrations |
| New field in entity is always null when reading old data | Old documents do not have the new BSON field yet | Backfill, dual-read/adapter compatibility, schema validation |
| Document loses other fields after **save** | Full-object save/replace when model lacks all stored fields | Use field-level updates, versioning, migration, and cross-writer contracts |
| **@Indexed** is present but queries still do large scans | Index was never created or does not match query/sort | Check actual indexes, explain, and index creation process |
| BigDecimal stored as String instead of Decimal128 | Converter/target type configuration not as expected | Specify targetType and test raw BSON |
| Instant read/write timestamps drift | Java time/codec/timezone or inconsistent legacy data | Choose UTC Instant, test round-trip, and migrate |
| Duplicate key on insert | _id or unique business key already exists | Handle business conflict; do not infinitely retry same operation |
| Nested object lost/not queried properly | @Field on parent or child differs from actual name | Inspect raw paths and nested query mapping |
| Records leaked across tenants | findById does not enforce tenant/authorization | Apply tenant filters and check permissions in application service |
| Query too slow despite returning few documents | Filter/sort does not use index, large documents | Use projection, index matching access pattern, limit, and explain |

## 13. Java Architecture: Domain Model Need Not Match Persistence Document

Business classes are not required to carry **@Document** directly. For projects with multiple datastores or needing to shield the domain from storage changes, you can separate them:

~~~mermaid
flowchart LR
    API["REST / Message"] --> S["CustomerService"]
    S --> P["CustomerRepositoryPort"]
    P --> A["MongoCustomerAdapter"]
    A --> SD["Spring Data MongoRepository / MongoTemplate"]
    SD --> DB["MongoDB customers"]
    M["CustomerDomain"] -.-> S
    D["CustomerDocument @Document/@Id/@Field"] -.-> A
~~~

Example:

~~~java
import java.util.UUID;

public record Customer(
    UUID id, String tenantId, String displayName
) {}
~~~

The persistence document can be:

~~~java
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;
import org.springframework.data.mongodb.core.mapping.FieldType;
import org.springframework.data.mongodb.core.mapping.MongoId;

@Document(collection = "customers")
public record CustomerMongoDocument(
    @MongoId(FieldType.STRING) String id,
    @Field("tenant_id") String tenantId,
    @Field("display_name") String displayName
) {}
~~~

The adapter performs **UUID ↔ canonical String** conversion and validates inputs before accessing the repository. Separating layers adds mapping code overhead, but keeps business code independent of ObjectId or MongoDB field naming; this is particularly valuable when the module also covers Redis, Cassandra, and Neo4j.

Not every system needs two models for a small entity. If a simple CRUD application accepts that coupling, using the Spring Data entity directly remains reasonable. The goal is to **choose boundaries deliberately**, not add abstractions merely for the sake of a pattern.

## 14. Security, Data Control, and Operations

Mapping annotations do not replace the following critical mechanisms:

- **Authorization and tenant scope:** querying by **id** can return a document belonging to another tenant if the service does not verify permissions. Prefer methods with tenant filters or explicit policy checks.
- **Validation:** required fields, email format, string lengths, monetary ranges, and schemas are not automatically enforced just by having @Field. Use API/domain validation alongside collection validators where appropriate.
- **Indexes:** @Indexed/@CompoundIndex do not guarantee the deployment has the index; verify via metadata and explain.
- **Schema evolution:** old documents missing fields, fields changing types, and multiple service versions writing concurrently can break mapping.
- **Concurrency:** @Document/@Id do not prevent lost updates; use atomic updates, version/optimistic locking, or properly scoped transactions.
- **Durability:** save/insert returning success depends on write concern/configuration; it does not mean all replicas have fsynced or backups hold the data.
- **Logging:** avoid logging entire documents containing personal data, credentials, or sensitive fields on mapping errors.
- **Resource lifecycle:** MongoClient and MongoTemplate are shared across the application lifecycle; cursors/sessions must be managed per request/transaction.

### Pre-Production Entity Checklist

1. Is the collection name fixed with @Document where needed?
2. Does the ID use the right BSON type per system contract, especially for 24-hex Strings?
3. Are Java property names and BSON field names clearly distinguished across repository queries, MongoTemplate, and native drivers?
4. Does constructor/record mapping work with missing fields and different data versions?
5. Do numeric/timestamp/enum types round-trip accurately?
6. Have actual indexes and uniqueness been created and scoped properly for tenant/sharding?
7. Are field-level updates vs. full-document replacements chosen appropriately for each case?
8. Are concurrent writes/versions and duplicate key errors controlled?
9. Are migration/backfill and rollback plans in place if renaming fields or changing types?
10. Do integration tests verify raw BSON, not just Java objects?

## 15. Case Exercises

**Case 1 — @Document.** Class **CustomerDocument** does not declare a collection name. The team renames the class to **ClientDocument** during a refactor. Why might the repository stop seeing old data? How do you avoid this?

**Case 2 — @Id.** A Java entity has **@Id String id = "507f1f77bcf86cd799439011"**. A native driver query using **Filters.eq("_id", sameString)** returns nothing. What potential error should be checked first?

**Case 3 — @MongoId.** The business requires every customerId to be a BSON String, including 24-hex strings. Which annotation should be considered, and what test verifies it?

**Case 4 — @Field.** Java uses **displayName**, while MongoDB stores **display_name**. Write the appropriate annotation and the property name in a repository method searching by name.

**Case 5 — MongoTemplate.** An entity has **@Field("tenant_id") String tenantId**. Why is **Criteria.where("tenantId")** a natural choice when querying with MongoTemplate on the entity?

**Case 6 — Native Driver.** A team bypasses MongoTemplate and uses **MongoCollection<Document>** to search by **displayName**. Why might it fail to find documents actually stored with **display_name**?

**Case 7 — Field Migration.** Old documents have **fullName**. The new version only has **@Field("display_name") String displayName**. Why is displayName null even though the code compiles?

**Case 8 — Upsert/save.** A new writer includes the **loyalty_points** field; an old writer is unaware of this field and saves the full entity. What risk occurs, and what kind of update should be used?

**Case 9 — Nested Mapping.** Java's **Address.postalCode** is stored as **postal_code**, and Customer uses **shipping_address**. When querying with the native driver, what field path must be used?

**Case 10 — Index.** A class has @CompoundIndex, yet production still lacks that index. What configuration or workflow conditions could explain this?

**Case 11 — Precision.** **BigDecimal price** must preserve financial precision. Which target type should be examined, and why is **double** unsuitable?

**Case 12 — Multi-tenant.** An API calls repository.findById("cust-001") and returns the document directly. What is still missing even though @Id mapping is accurate?

**Case 13 — Class Metadata.** Documents have a **_class** field holding an old Java class name; after renaming the package/class, the converter encounters a type error. Which parts of mapping and migration need inspection?

**Case 14 — Testing.** A test mocks MongoRepository.save returning the expected object; the team concludes **_id is definitely stored as BSON String**. Why is this conclusion unproven?

### Suggested Answers

1. The default collection name may be inferred from the entity name; refactoring the class can change where the repository queries. Set a fixed **@Document(collection = "customers")** and handle migrations proactively.
2. **@Id String** can convert a valid hex string into a BSON ObjectId. Inspect the raw BSON _id and query type rather than inferring solely from the text value.
3. Consider **@MongoId(FieldType.STRING)**; write via Spring Data and then read the raw document to verify **_id** truly has BSON type String, even for 24-hex IDs.
4. Use **@Field("display_name")** on displayName; the repository can declare **findByDisplayName(...)** based on the Java property.
5. MongoTemplate uses the entity's mapping context to translate Java property **tenantId** to BSON field **tenant_id**.
6. The native driver does not automatically apply @Field annotations; raw queries must use **display_name** or apply an appropriate converter.
7. @Field only changes new code mapping, not stored BSON field names; a dual-read/backfill plan and index/query updates are needed.
8. Save/replace can drop fields absent from the old model. Consider **Update.set(...)** on the target fields with appropriate version/conditions, along with mixed-version rollout management.
9. The BSON path is **shipping_address.postal_code**, not **shippingAddress.postalCode** when querying raw.
10. Auto-index creation may be disabled and annotations are just metadata; index creation must be deployed, checking permissions, version, and actual results.
11. Consider **FieldType.DECIMAL128**, verify converter and raw BSON, and pick scale/rounding; double is a binary floating-point number that does not preserve all decimal values accurately.
12. **Authorization/tenant filtering**. _id identifies the document but does not prove the caller has permission to read it.
13. Check **MappingMongoConverter**, type mapper/alias metadata (e.g., **@TypeAlias**), and compatibility with legacy data; migration is needed if stored class names changed.
14. Mocks do not execute Spring Data mapping or the MongoDB encoder. An integration test that actually writes and checks raw BSON _id/field types is required.

## Key Takeaways

**@Document specifies the collection, @Id maps the Java identifier to _id, and @Field maps field names/types between Java and BSON.** These three annotations address different parts of document mapping. In particular, **@Id String** can convert ObjectId-like strings into BSON ObjectId; if the system requires stable String IDs, configure **@MongoId(FieldType.STRING)** and inspect raw BSON. Spring Data repositories/MongoTemplate typically work with **Java properties**, whereas the native driver sees **actual BSON fields**. Changing annotations does not migrate old data; schema migration, indexing, concurrency, tenant scoping, and integration tests are what keep mapping accurate as Java applications evolve and data grows.
