# Mapping Results to Entities or Required Representations

## Learning Objectives

After this lesson, you will be able to:

1. Explain how Spring Data Couchbase converts a JSON document, document ID, and CAS metadata into a Java entity through `CouchbaseTemplate`/`CouchbaseOperations`.
2. Choose **full entity**, **projection containing only needed fields**, **API-facing DTO**, or **JSON/aggregate results from the Couchbase SDK** based on processing needs.
3. Use `findById(…).one(id)`, `findByQuery(…).all()`, and the `project(String[])`/`as(Class)` capabilities of the fluent API.
4. Distinguish Template projections from repository projections and from the `map(entity → dto)` step inside an application service.
5. Handle common issues: `@Field` names differing from property names, document ID not inside JSON, CAS, missing/null fields, nested objects, numeric types, date/time types, and schema evolution.
6. Explain how indexes, SQL++, TTL, reactive queries, and access permissions affect correctness and performance of returned data.

**Context:** The `SPRING_DATA_COUCHBASE` module builds the Couchbase data access layer with document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries. The **Template** chapter enables controlling operations by bucket/scope/collection, results, TTL, CAS, and reactive API selection. This lesson focuses on **the shape of data after reading**, from stored documents to objects tailored for business logic or UI presentation.

## 1. Why Is "Getting the Data" Not Enough?

Imagine an e-commerce system storing order documents containing ID, customer, status, amount, and shipping address. Three callers need three representations:

- **Order update worker** needs the **full entity**, including fields required by business rules and the CAS value to avoid overwriting another worker's changes.
- **Order list page** only needs order ID, status, and total amount; loading the full address and internal fields wastes bandwidth and introduces data-exposure risk.
- **Analytics dashboard** only needs order counts by status; there is no need to map each document to an entity and count in Java.

A query with the right filter can still lead to an inefficient data access layer if it returns the wrong representation.

| Need | Representation to Consider | How to Implement |
| --- | --- | --- |
| Read one order by ID to update it | Full entity, with `@Id` and `@Version` | `CouchbaseOperations.findById(OrderDocument.class).one(id)` |
| Fetch multiple orders by condition for business processing | `List<OrderDocument>` | `findByQuery(OrderDocument.class).matching(query).all()` |
| Display a list with only a few fields | DTO/record or projection interface | `project(…).as(…)` in Template or repository projection |
| Return order details over REST | DTO mapped by service from entity | `new OrderDetail(…)` or controlled mapper |
| Count orders by status | Scalar/aggregate result | `count()` or SQL++ `GROUP BY` via SDK |
| Manipulate JSON outside domain mapping | `JsonObject`, `QueryResult` | Couchbase Java SDK with explicit mapping |
| WebFlux pipeline | `Mono<T>`, `Flux<T>` then `map(…)` | `ReactiveCouchbaseOperations` |

```mermaid
flowchart TD
    A["Document + metadata in Couchbase"] --> B{"Choose read path"}
    B --> C["KV: findById"]
    B --> D["SQL++: findByQuery"]
    B --> E["SDK: GetResult / QueryResult"]
    C --> F["MappingCouchbaseConverter"]
    D --> F
    F --> G["Full entity"]
    F --> H["Selected Projection/DTO"]
    G --> I["Service maps to API DTO"]
    E --> J["JsonObject or aggregate result"]
    I --> K["Controller / Client"]
    H --> K
    J --> K
```

**Principle:** Storage entities, read projections, and response DTOs may share fields yet serve **three different contracts**. You do not have to use a single Java class for writing, reading, exposing over REST, and analytics.

## 2. Running Data Model for This Lesson

The application uses bucket `appdata`, scope `commerce`, and collection `orders`. Document IDs have the form `order::1001`, stored in Couchbase metadata and not necessarily appearing as an `id` field in the JSON.

An illustrative document:

```json
{
  "_class": "com.example.orders.OrderDocument",
  "customerId": "customer::42",
  "state": "PAID",
  "amountCents": 129900,
  "delivery_address": {
    "city": "Hanoi",
    "street": "Example Street"
  }
}
```

This data can be stored under document ID `order::1001` with CAS managed by Couchbase. The `_class` field is type metadata added by Spring Data in standard mapping configurations; the exact value depends on package/class and converter settings. The JSON document may also contain other fields as the schema evolves across versions.

### 2.1. Java Entity with ID, CAS, and Custom Field Names

```java
package com.example.orders;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    @Field
    private String customerId;

    @Field
    private String state;

    @Field
    private long amountCents;

    @Field("delivery_address")
    private ShippingAddress deliveryAddress;

    @Version
    private long version;

    @Transient
    private String presentationLabel;

    public OrderDocument() {}

    public OrderDocument(
            String id,
            String customerId,
            String state,
            long amountCents,
            ShippingAddress deliveryAddress) {
        this.id = id;
        this.customerId = customerId;
        this.state = state;
        this.amountCents = amountCents;
        this.deliveryAddress = deliveryAddress;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getCustomerId() { return customerId; }
    public void setCustomerId(String value) { this.customerId = value; }

    public String getState() { return state; }
    public void setState(String value) { this.state = value; }

    public long getAmountCents() { return amountCents; }
    public void setAmountCents(long value) { this.amountCents = value; }

    public ShippingAddress getDeliveryAddress() {
        return deliveryAddress;
    }
    public void setDeliveryAddress(ShippingAddress value) {
        this.deliveryAddress = value;
    }

    public long getVersion() { return version; }

    public String getPresentationLabel() {
        return presentationLabel;
    }

    public static class ShippingAddress {
        private String city;
        private String street;

        public ShippingAddress() {}

        public ShippingAddress(String city, String street) {
            this.city = city;
            this.street = street;
        }

        public String getCity() { return city; }
        public void setCity(String city) { this.city = city; }

        public String getStreet() { return street; }
        public void setStreet(String street) { this.street = street; }
    }
}
```

Mapping meanings:

- `@Document` marks the domain type; Spring Data uses entity metadata to convert Java objects to JSON and back.
- `@Scope("commerce")` and `@Collection("orders")` choose the default location **within the configured bucket**.
- `@Id` represents the document key. A KV read recovers `id` from metadata; the JSON does not need an extra `id` field.
- `@Version` holds the CAS value read from Couchbase. Do not modify it like an auto-incrementing counter; when writing an entity with version, Spring Data uses the appropriate optimistic locking mechanism.
- `@Field("delivery_address")` maps Java property `deliveryAddress` to JSON field `delivery_address`. When querying/projecting fields, check Spring Data's mapping rules for your version.
- `@Transient` excludes property `presentationLabel` from persisted data; if needed for display, the service must derive it from relevant fields.
- `ShippingAddress` is a **nested object**: mapped from a JSON object, not an independent Couchbase document with its own ID.

In a real application, standardize currency and unit design. This lesson uses `amountCents` as `long` to avoid floating-point comparison in money calculations; if handling multiple currencies, add `currency` and conversion rules.

### 2.2. How Does Spring Data Create and Populate Objects?

For mapped entities, the read process typically involves:

1. Resolving the target class and mapping metadata.
2. Instantiating via the appropriate constructor/factory. If multiple constructors exist, Spring Data prioritizes by rules such as `@PersistenceCreator` or a no-arg constructor.
3. Mapping JSON fields to Java properties using accessors/fields and registered converters.
4. Mapping document key and CAS from metadata into `@Id` and `@Version` when the API provides full metadata.
5. Returning the instance to the service layer.

Do not treat Spring Data as a simple `ObjectMapper.readValue(json, Entity.class)` call. Couchbase metadata and Spring Data mapping rules also participate in this process.

For immutable classes or Java records, constructor parameters must match properties and have proper parameter-name metadata. A required field missing in JSON can cause instantiation to fail; for mutable entities, it may receive a Java default/null value. Test both old and new schemas rather than assuming mapping detects the business meaning of missing fields.

## 3. Reading the Full Entity by ID with KV

When the document key is known, the right operation is usually `findById`:

```java
import org.springframework.data.couchbase.core.CouchbaseOperations;

public class OrderLookup {
    private final CouchbaseOperations operations;

    public OrderLookup(CouchbaseOperations operations) {
        this.operations = operations;
    }

    public OrderDocument load(String id) {
        return operations.findById(OrderDocument.class).one(id);
    }
}
```

Example:

```java
OrderDocument order = orderLookup.load("order::1001");

if (order == null) {
    // Translate to a "not found" error at the application boundary.
} else {
    System.out.println(order.getCustomerId());
    System.out.println(order.getVersion()); // CAS, do not edit manually.
}
```

**Benefits:** Directly accesses the key in the exact bucket/scope/collection without needing a SQL++ secondary index. The result is converted into an `OrderDocument` with fields and metadata ready for further service processing.

**Limitations:** The entity may contain internal fields, addresses, or sensitive data. Do not return the entity directly from a REST controller if the API contract only calls for a restricted set of fields. Moreover, if you only want to display a short label, reading the entire JSON may be less efficient than a properly designed projection.

## 4. Reading Full Entities by Condition with findByQuery

When filtering by `customerId` or `state`, use SQL++ through Template:

```java
import java.util.List;
import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;

public List<OrderDocument> findPaidOrders(
        CouchbaseOperations operations,
        String customerId) {

    Query query = Query.query(
            QueryCriteria.where("customerId").is(customerId)
                    .and("state").is("PAID"))
            .limit(50);

    return operations.findByQuery(OrderDocument.class)
            .matching(query)
            .all();
}
```

- `findByQuery(OrderDocument.class)` specifies the domain type used for mapping and querying.
- `matching(query)` supplies the filter and limit.
- `all()` returns `List<OrderDocument>`; if there are no matches, the list is empty.

Spring Data-generated queries may automatically fetch document key/CAS and add type-metadata conditions. They differ in several details from a hand-written `SELECT o.*` SQL++ statement. To see what data is actually selected and the query plan, inspect the emitted query and run `EXPLAIN`.

An example index:

```sql
CREATE INDEX `idx_orders_customer_state`
ON `appdata`.`commerce`.`orders`(customerId, state);
```

The index must exist on the right collection. KV by ID needs no secondary index, whereas SQL++ usually does. After a KV mutation, secondary indexes may update asynchronously, so attribute queries might not see the change immediately. Consider scan consistency such as `REQUEST_PLUS` if required by business logic; this can increase latency and does not create a consistent snapshot across multiple queries.

## 5. Projections in Template: Choosing Fields and Result Types

Two steps have distinct roles in the `findByQuery` fluent API:

- **`project(String[])`**: specifies which fields to include in the projection, avoiding fetching all attributes when only a few fields are needed.
- **`as(Class<R>)`**: requests converting results to a return type different from the initial domain type.

Spring Data Couchbase Javadoc describes both on `ExecutableFindByQueryOperation`. `project` accepts a **String array** in modern query APIs, unlike some other operations that declare varargs.

### 5.1. Creating a Type Holding Only List Data

For example, a list page only needing customer, status, and total amount:

```java
package com.example.orders;

public record OrderListItem(
        String customerId,
        String state,
        long amountCents) {
}
```

A Java record provides a canonical constructor to map each property. This is a *read model* used solely for lists; do not annotate it with `@Document` or use it as an entity to save back the whole document.

### 5.2. Using project(…).as(…) in a Fluent Chain

```java
import java.util.List;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;

Query query = Query.query(
        QueryCriteria.where("customerId").is("customer::42"))
        .limit(20);

List<OrderListItem> items = operations
        .findByQuery(OrderDocument.class)
        .project(new String[] {
                "customerId", "state", "amountCents"
        })
        .as(OrderListItem.class)
        .matching(query)
        .all();
```

How to read it:

1. `OrderDocument.class` tells Spring the domain type used to build the query and determine initial mapping.
2. `project(new String[]{…})` lists the fields needed for the result.
3. `as(OrderListItem.class)` sets the target type; this class has a constructor accepting the selected properties.
4. `matching(query).all()` executes and returns a list of `OrderListItem`.

**Why not write `.project("customerId", "state")`?** The `project(String[])` signature on the query branch in some versions is not varargs, so explicitly passing `new String[] { … }` keeps code aligned with the Javadoc.

Important notes:

- Projected properties must match the **query result** and the mapping mechanism of your Spring Data version. If an entity uses `@Field("delivery_address")`, verify whether projecting by property name or stored field name maps as expected; do not guess from Java names.
- `OrderListItem` lacks `id` and `version` because this list does not edit documents. If the UI needs the ID to open details, add a strategy to retrieve document keys from metadata and test the corresponding projection.
- Projections load only a subset of fields; if cast back to `OrderDocument` and passed to `save`, you risk overwriting with missing fields. **Reading for display** and **reading for update** must use separate contracts.
- Having `project` does not mean every query becomes a *covering index query*. The Query Service may still fetch documents or scan indexes depending on the actual plan. Check `EXPLAIN` and latency.
- If a Java record or immutable DTO has parameter names that don't match the returned data, mapping can fail. You may need `@PersistenceCreator` on classes with multiple constructors, or opt for DTO mapping in the service.

### 5.3. Project Only While Keeping the Domain Type?

```java
List<OrderDocument> partialOrders = operations
        .findByQuery(OrderDocument.class)
        .project(new String[] {"customerId", "state"})
        .matching(query)
        .all();
```

The Java type remains `OrderDocument`, but instances may **lack `amountCents`, `deliveryAddress`, document ID/CAS, or other fields** depending on the projection and returned metadata. Primitive `long amountCents` may hold `0L`, misleading callers into thinking it is a real value. Therefore, use this style only when you understand the missing data and **never save** the instance back as a full entity.

## 6. DTOs in the Service Layer: Separating API Contracts Cleanly

Even when loading the entire entity, the API layer should usually expose a dedicated representation. This approach is direct, easy to control, and less coupled to datastore projection specifics.

Detailed DTO example:

```java
package com.example.orders;

public record OrderDetail(
        String id,
        String customerId,
        String state,
        long amountCents,
        String deliveryCity) {
}
```

Mapping helper:

```java
public OrderDetail toDetail(OrderDocument entity) {
    String city = entity.getDeliveryAddress() == null
            ? null
            : entity.getDeliveryAddress().getCity();

    return new OrderDetail(
            entity.getId(),
            entity.getCustomerId(),
            entity.getState(),
            entity.getAmountCents(),
            city);
}
```

This method omits `version`, `_class`, street address, and internal fields. If the API needs an ETag to support conditional updates, design an explicit ETag/If-Match contract and authorization rather than automatically serializing CAS into public JSON.

### 6.1. Why Not Just Use the Entity for Every Endpoint?

If an entity gains `internalRiskScore`, `paymentToken`, or other operational details, a controller returning the entity directly can accidentally leak new fields when DTOs are not maintained. Furthermore:

- Database schema changes do not automatically force REST contract changes.
- DTOs can combine fields, mask sensitive data, convert currency units, or format dates.
- Nullability/optionality and API version compatibility can be controlled.
- Services can actively restrict data by caller permissions (e.g., support staff can view status but not full street addresses).

In return, mapping in the service after loading the entity **does not shrink the payload from Couchbase to the application**. If the read set is large and only a few fields are needed, consider query-level projections to reduce transfer load.

### 6.2. Combining Server Projection and Service Mapping

A sound architecture uses Template to fetch `OrderListItem` with only required fields, then converts it at the API layer into a formatted DTO. For instance, to display amounts in VND, the service can convert units per currency rules instead of requiring the database to store a separate presentation field.

Keep business/formatting logic separate from persistence converters so UI changes do not alter Couchbase document serialization.

## 7. Repository Projections: Interfaces and DTO Types

Repositories can use Spring Data projections directly as query method return types. This is a **different mechanism** from calling `project(…).as(…)` on Template, even though both aim for a leaner representation.

### 7.1. Interface-Based Projections

```java
package com.example.orders;

import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderCard {
    String getCustomerId();
    String getState();
    long getAmountCents();
}

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    List<OrderCard> findByCustomerId(String customerId);
}
```

*The snippet above illustrates two interface types; in a Java project, each public top-level type belongs in its own file.*

Spring Data generates projection implementations/proxies from interface accessors. With **closed projections** (getters matching entity properties), the infrastructure can optimize which fields to fetch; actual optimization depends on the datastore and query. A projection interface is not a writable entity and must not be used as an uncontrolled update source.

If an interface uses `@Value` with SpEL to compute complex properties, that is an **open projection**. The infrastructure cannot always determine a minimal field set to optimize queries because the expression can reference the entire entity.

### 7.2. Class-Based DTOs and Dynamic Projections

A record like `OrderListItem` can also be used as a projection returned by a query method when its constructor matches. Spring Data supports **dynamic projections**: selecting the return type at call time.

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    <T> List<T> findByState(String state, Class<T> projectionType);
}
```

Example usage:

```java
List<OrderDocument> full =
        orderRepository.findByState("PAID", OrderDocument.class);

List<OrderListItem> compact =
        orderRepository.findByState("PAID", OrderListItem.class);
```

This is useful when multiple callers need different representations sharing the same filter condition. However, do not turn a repository method into an arbitrary API letting external clients pick classes. The server must restrict allowed projection types and always enforce tenant-based access control.

**For DTOs with multiple constructors**, use `@PersistenceCreator` to designate the mapped constructor, or design a Java record with a clear canonical constructor. Parameter names must match the fields being read.

## 8. When the Result Is Not an Entity: SQL++ Aggregates and SDK JSON

Some queries do not produce an `OrderDocument` in any true sense. For example, counting **orders by status**:

```sql
SELECT o.state AS state, COUNT(*) AS quantity
FROM `appdata`.`commerce`.`orders` AS o
WHERE o.customerId = $customerId
GROUP BY o.state;
```

Each returned row looks like:

```json
{ "state": "PAID", "quantity": 12 }
```

There is no `customerId`, `amountCents`, nested `deliveryAddress`, document ID, or CAS in each row. This is an **aggregate result**, not a full order document. Forcing this result into `OrderDocument` produces incomplete instances and misrepresents the data.

### 8.1. Receiving JsonObject via the Java SDK

```java
import java.util.List;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryResult;

public List<StateCount> countByState(
        Cluster cluster, String customerId) {

    String sql = """
        SELECT o.state AS state, COUNT(*) AS quantity
        FROM `appdata`.`commerce`.`orders` AS o
        WHERE o.customerId = $customerId
        GROUP BY o.state
        """;

    QueryResult result = cluster.query(
            sql,
            QueryOptions.queryOptions()
                    .parameters(JsonObject.create()
                            .put("customerId", customerId)));

    return result.rowsAsObject().stream()
            .map(row -> new StateCount(
                    row.getString("state"),
                    row.getLong("quantity")))
            .toList();
}

public record StateCount(String state, long quantity) {}
```

*The snippet above illustrates a method and record; place them inside an appropriate Java class. On JDK 17+, `Stream.toList()` can be used directly.*

- `rowsAsObject()` returns SQL++ `List<JsonObject>`, not `List<OrderDocument>`.
- `JsonObject.getString/getLong` reads exact aliases and types from the SELECTed columns.
- `StateCount` is a representation dedicated to dashboards, not an entity to write back to Couchbase.
- Parameter `$customerId` is passed via `QueryOptions.parameters` to avoid interpolating user strings into SQL++.
- The query needs an appropriate index and collection permissions. Query results can be affected by scan consistency like any other SQL++.

### 8.2. Reading Raw Documents by ID

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;

public JsonObject loadRawOrder(Cluster cluster, String id) {
    GetResult result = cluster.bucket("appdata")
            .scope("commerce")
            .collection("orders")
            .get(id);

    long cas = result.cas(); // Metadata, not a JSON field.
    return result.contentAsObject();
}
```

The raw SDK fits when inspecting ad-hoc JSON, building non-entity data pipelines, or using SDK options not yet supported by Template. **However:** direct SDK calls do not automatically apply Spring Data's `MappingCouchbaseConverter`, `@Field`/`@Version` annotations, or Template entity callbacks. When converting raw JSON to domain objects, explicitly define the mapping layer and metadata contract.

### 8.3. Avoiding Mismatches Between SQL++ Projections and Mapping

When writing `SELECT` manually, give fields aliases consistent with your DTO:

```sql
SELECT META(o).id AS id,
       o.customerId AS customerId,
       o.state AS state,
       o.amountCents AS amountCents
FROM `appdata`.`commerce`.`orders` AS o
WHERE o.customerId = $customerId
LIMIT 20;
```

Here `id` comes from `META(o).id`; if you only wrote `SELECT o.*` and mapping expects a JSON `id` field, the result may lack the key metadata as expected. With Spring Data Template, entity results have their own mapping pipeline; do not infer the exact SQL++ emitted by Template from hand-written SQL++.

## 9. Custom Conversion: When JSON and Java Have No Direct Type Correspondence

JSON has basic types: string, number, boolean, null, array, and object. Java has richer types: value objects, enums, monetary types, identifiers, and date/time types. Spring Data provides default converters for many cases, though a **custom converter** may be needed if storage schemas differ from application standards.

For example, if you want Java to use a `PaymentChannel` value object while JSON stores a string:

```java
public record PaymentChannel(String code) {
    public PaymentChannel {
        if (code == null || code.isBlank()) {
            throw new IllegalArgumentException("empty code");
        }
    }
}
```

Read and write converters:

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;
import org.springframework.data.convert.WritingConverter;

@ReadingConverter
class StringToPaymentChannel
        implements Converter<String, PaymentChannel> {

    @Override
    public PaymentChannel convert(String source) {
        return new PaymentChannel(source);
    }
}

@WritingConverter
class PaymentChannelToString
        implements Converter<PaymentChannel, String> {

    @Override
    public String convert(PaymentChannel source) {
        return source.code();
    }
}
```

For Spring Data to use them, **register the converters** with `CouchbaseCustomConversions`/corresponding configuration rather than just annotating them and relying on component scanning. In modern Spring Data configuration extending `AbstractCouchbaseConfiguration`, you can add converters via the `additionalConverters(…)` hook:

```java
@Override
protected void additionalConverters(java.util.List<Object> converters) {
    converters.add(new StringToPaymentChannel());
    converters.add(new PaymentChannelToString());
}
```

This is **an override placed inside a configuration class extending `AbstractCouchbaseConfiguration`**, not a standalone config file. When an application relies on Spring Boot auto-configuration, verify the proper way to customize converters so you do not accidentally override active default beans.

**Notes on custom conversion:**

- Use `@ReadingConverter` and `@WritingConverter` to distinguish conversion directions, especially for common pairs like `String ↔ value object`.
- A broad converter can affect multiple properties of the same type. If only one property needs special conversion, investigate **property-specific value converters** or a tailored mapping approach.
- When legacy data uses numbers while newer data uses strings, the reading converter must handle both if supporting live migration; missing a case causes runtime failures.
- When handling dates or timestamps, standardize units (seconds/milliseconds) and timezones. Never assume every JSON numeric value represents the same time unit.
- Converters govern storage data types, while DTO serializers govern API types; separate the two responsibilities so UI edits do not inadvertently alter database schemas.

## 10. Handling Missing Fields, Nulls, and Schema Changes

Couchbase stores flexible JSON. Over time, multiple document shapes may coexist simultaneously.

Example legacy version:

```json
{ "customerId": "customer::42", "state": "NEW" }
```

Newer version:

```json
{
  "customerId": "customer::42",
  "state": "PAID",
  "amountCents": 129900,
  "delivery_address": { "city": "Hanoi" }
}
```

When `amountCents` is primitive `long`, an old document lacking that field can instantiate an entity with `0L`. If the service treats 0 as real financial data, that is a semantic bug even though mapping throws no exception.

**Handling strategies to consider:**

1. For optional fields, use appropriate nullable types such as `Long` or a value object explicitly representing "absent".
2. For required fields, validate at the read/write boundary and plan migrations/backfills for old documents.
3. For renamed fields (e.g., `amount` → `amountCents`), define conversion/schema-versioning rules instead of merely adding `@Field` and assuming both shapes stay compatible.
4. For nested objects, guard against `deliveryAddress == null` before reading `city`.
5. For metadata, never assume a projection omitting ID/CAS can safely write an entity back.
6. For `_class`, understand how Spring Data resolves entity types under polymorphism; avoid deleting/editing type metadata without understanding its effect on queries and mapping.

### Mapping Does Not Replace Validation

A converter can successfully construct an entity with `state="PAIDD"` or `amountCents=-500`; the library does not know your business rules for valid states or amounts. Enforce input validation, domain invariants, and access control at the service/validation layer.

Additionally, mistyped data such as `amountCents="unknown"` can make the converter fail. Classify mapping errors separately from zero-match queries, missing-index errors, or permission errors. Never catch all `Exception` types and return an empty list.

## 11. Reactive Mapping: Mono/Flux and Result Transformation Steps

With `ReactiveCouchbaseOperations`, domain mapping still applies, but results are publishers:

| Operation | Imperative | Reactive |
| --- | --- | --- |
| Read by ID | `OrderDocument` or `null` | `Mono<OrderDocument>` |
| Query multiple entities | `List<OrderDocument>` | `Flux<OrderDocument>` |
| Projection query for multiple items | `List<OrderListItem>` | `Flux<OrderListItem>` |
| Map entity to DTO | `stream().map(…).toList()` | `Flux.map(…)` or `Mono.map(…)` |

Example transforming entities into DTOs in a pipeline:

```java
import org.springframework.data.couchbase.core.ReactiveCouchbaseOperations;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public class ReactiveOrderQuery {
    private final ReactiveCouchbaseOperations operations;

    public ReactiveOrderQuery(ReactiveCouchbaseOperations operations) {
        this.operations = operations;
    }

    public Mono<OrderDetail> findDetail(String id) {
        return operations.findById(OrderDocument.class)
                .one(id)
                .map(this::toDetail);
    }

    public Flux<OrderListItem> findForCustomer(String customerId) {
        Query query = Query.query(
                QueryCriteria.where("customerId").is(customerId))
                .limit(20);

        return operations.findByQuery(OrderDocument.class)
                .project(new String[]{
                        "customerId", "state", "amountCents"
                })
                .as(OrderListItem.class)
                .matching(query)
                .all();
    }

    private OrderDetail toDetail(OrderDocument entity) {
        String city = entity.getDeliveryAddress() == null
                ? null
                : entity.getDeliveryAddress().getCity();

        return new OrderDetail(
                entity.getId(),
                entity.getCustomerId(),
                entity.getState(),
                entity.getAmountCents(),
                city);
    }
}
```

*Add the `Query` and `QueryCriteria` imports as shown in section 4 when using the class above.*

`Mono.empty()` indicates an ID read found nothing; `Flux` can complete emitting no items on an empty query. Never coerce to `null` or call `block()` on a WebFlux event loop. Repeated subscriptions can trigger fresh queries; when processing results, distinguish snapshot data from live changes in Couchbase.

## 12. How Do Performance, Indexes, CAS, and TTL Affect Mapping?

Several result-related decisions directly impact data access:

| Mechanism | Impact on Returned Data Type | Considerations |
| --- | --- | --- |
| **KV by ID** | Constructs entity from one document and metadata | No secondary index needed; ideal when key is known |
| **SQL++** | Can return entity, DTO, or aggregate | Usually requires secondary index and proper query plan |
| **Field projection** | Builds object containing only selected fields | Payload savings can help; does not guarantee a covering index |
| **CAS / @Version** | Version metadata can populate entity | Requires full entity / valid CAS for optimistic-locked updates |
| **TTL** | Document can expire between reads | Do not confuse "no data" with a mapping error |
| **REQUEST_PLUS** | Increases chance query sees mutations indexed up to request | Can increase latency; does not guarantee a shared snapshot across queries |
| **Reactive API** | `Mono<T>`/`Flux<T>` instead of immediate values | Manage subscriptions, errors, and pipelines |
| **Transaction** | Consistency boundary for coordinated operations | Does not automatically fix field aliases or bad DTOs |

### 12.1. Projections and Covering Indexes

Suppose the UI only needs `customerId, state, amountCents`. If an index is designed around the filter and required read fields, the Query Service can return data more efficiently than fetching whole documents. However, some cases still require fetching the document body due to fields missing from the index or because the actual query also needs `_class` metadata, ID/CAS, or additional predicates.

Do not assume shrinking a Java DTO from 20 fields to 3 proportionally cuts disk/SQL++ work. Inspect `EXPLAIN` for the actual query, index scan duration, fetch phase, network transfer, and response p95/p99.

### 12.2. Security Risks of Projections

Projections can reduce exposed fields, yet **do not replace authorization**. If a service omits the `tenantId` filter, returning even just `customerId`/`state` can leak another customer's data.

Always derive tenant/scope from the authenticated security context; validate permissions before querying. When using `.inScope(…).inCollection(…)` or raw SQL++, never trust client-supplied scope/collection names directly without an allowlist/tenant mapping.

## 13. Sample Service: Three Result Types in One Data Access Layer

After defining `OrderDocument`, `OrderListItem`, and `OrderDetail` above, you can build a service with three clear contracts:

```java
package com.example.orders;

import java.util.List;
import java.util.NoSuchElementException;

import org.springframework.data.couchbase.core.CouchbaseOperations;
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;
import org.springframework.stereotype.Service;

@Service
public class OrderReadService {

    private final CouchbaseOperations operations;

    public OrderReadService(CouchbaseOperations operations) {
        this.operations = operations;
    }

    // Used for business flows that may need CAS for subsequent writes.
    public OrderDocument loadEntityForBusiness(String orderId) {
        OrderDocument entity = operations
                .findById(OrderDocument.class)
                .one(orderId);

        if (entity == null) {
            throw new NoSuchElementException(
                    "Order not found: " + orderId);
        }

        return entity;
    }

    // Used for REST details: does not expose version/internal fields.
    public OrderDetail getDetail(String orderId) {
        OrderDocument entity = loadEntityForBusiness(orderId);

        String city = entity.getDeliveryAddress() == null
                ? null
                : entity.getDeliveryAddress().getCity();

        return new OrderDetail(
                entity.getId(),
                entity.getCustomerId(),
                entity.getState(),
                entity.getAmountCents(),
                city);
    }

    // Used for lists: selects leaner fields and result type.
    public List<OrderListItem> listForCustomer(String customerId) {
        Query query = Query.query(
                QueryCriteria.where("customerId").is(customerId))
                .limit(50);

        return operations
                .findByQuery(OrderDocument.class)
                .project(new String[] {
                        "customerId", "state", "amountCents"
                })
                .as(OrderListItem.class)
                .matching(query)
                .all();
    }

    public long countPaidForCustomer(String customerId) {
        return operations.findByQuery(OrderDocument.class)
                .matching(Query.query(
                        QueryCriteria.where("customerId").is(customerId)
                                .and("state").is("PAID")))
                .count();
    }
}
```

The goal of this design is that callers clearly understand **which type represents full data**, **which type is display-only**, and **when aggregates are returned**. Enforce access control before ID-based or customer-based read methods; the example omits authentication/authorization to keep focus on mapping.

Do not treat `OrderListItem` as an entity eligible for `save`. When a user clicks "update order", the service should load the full entity by key, check business rules and CAS, and only then write.

## 14. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Entity reads fine, but `id == null` | Raw query omitted ID metadata; projection did not select ID | Check read path and `META().id`/Template mapping |
| `version == 0` after projection | CAS not provided in result or omitted | Do not save partial entity; load full entity to update |
| `deliveryAddress == null` property | JSON missing `delivery_address` or field name mismatch | Check `@Field` and real JSON sample |
| Amount field is `0` despite missing in legacy JSON | Primitive `long` used when field is absent | Use nullable type/migration and validation |
| DTO record fails to instantiate | Constructor parameter name/type mismatch or missing needed field | Use canonical constructor, verify projection, consider explicit mapper |
| Query runs without an index | Missing index on the right scope/collection | Create index and inspect query plan |
| KV read sees update, but query does not | SQL++ index has not caught up with mutation | Consider `REQUEST_PLUS` or KV lookup by ID |
| Raw SDK returns JSON, but `@Field` has no effect | SDK does not use Spring Data converters | Map manually or use Template |
| Number/string conversion error | Inconsistent data schema or unregistered converter | Standardize schema, write backward-compatible reading converter |
| REST accidentally returns sensitive fields | Controller serializes entity directly | Use DTOs and enforce authorization |
| Used `first()` and assumed only one match exists | First returns the leading item without checking uniqueness | Use `one()` when at most one match is required |
| Projection query is slow despite few fields | Query still fetches document / suboptimal index | Measure actual plan, check covering index |
| Passing projected entity to `save` | Unselected fields get overwritten as null/0 | Separate read models from write models; load full entity before writing |

**Observability tip:** log query types and result classes (entity/DTO/aggregate) in a controlled manner, along with returned item counts, scope/collection, KV/SQL++ latencies, and conversion errors. Never log full JSON payloads containing customer data or payment tokens.

## 15. Hands-On Practice with Verification Criteria

Prepare Couchbase Server with bucket `appdata`, scope `commerce`, collection `orders`, and secondary indexes matching `customerId` and `state`. Use test data only.

1. **Basic mapping:** Insert document `order::lab-01` with nested `delivery_address`. Read with `findById(OrderDocument.class).one(id)`; cross-check JSON, `@Field`, and `@Id`.
2. **CAS:** Read an existing entity and verify `@Version` receives CAS. Explain why partial projections must not enter a CAS-checked `save` flow.
3. **Full query:** Insert at least 10 orders across three statuses and two customers. Use `findByQuery(...).matching(...).all()` and inspect `List<OrderDocument>`.
4. **Template projection:** Create the `OrderListItem` record, call `project(new String[]{…}).as(OrderListItem.class)`, and compare field counts and payload sizes when reading data.
5. **Service DTO:** Build `OrderDetail` from the entity. Confirm the response excludes `version`, `_class`, or street details if disallowed by the API.
6. **Repository projection:** Create the `OrderCard` interface and query by customer. Compare against dynamic projections and manual mappers.
7. **Aggregates:** Use SQL++ `GROUP BY state` via the SDK, receive `rowsAsObject()`, and map to `StateCount`. Confirm `OrderDocument` is not returned for aggregates.
8. **Legacy schema:** Insert one document missing `amountCents` and one with string `amountCents`. Observe null/default behavior or type conversion errors; propose a migration or converter.
9. **Field names:** Try changing `@Field("delivery_address")` to another mapping in a test environment and observe the difference. Verify how query projections select nested fields.
10. **Performance:** Run `EXPLAIN` on both a full-entity query and a projection query; determine whether document fetches occur or a covering index is used.
11. **Reactive:** Port a list query to `ReactiveCouchbaseOperations`; compare `Flux<OrderDocument>` and `Flux<OrderListItem>`.
12. **Security:** Add a tenant filter from the security context and verify DTOs do not expose fields outside the caller's permissions.

### Self-Check Questions

- Why can `@Id` and `@Version` be populated even though the JSON document does not contain `id` and `version` as regular fields?
- How does `project(String[])` differ in purpose from `as(Class)`?
- Why should a projection DTO not be passed directly to `save` as a full entity?
- Is a `COUNT(*) GROUP BY state` result an `OrderDocument`?
- When should you trim fields at the query level, and when is mapping entity to DTO in the service sufficient?
- Why can `@Field("delivery_address")` make the Java property name differ from the JSON field name?
- Why should you not rely solely on `@Transient` or projections to enforce authorization?
- If SQL++ returns an entity from a different point in time than KV on the same dataset, does the issue lie in mapping or scan consistency?

## Official Documentation

- [Spring Data Couchbase — Template & direct operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html).
- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html).
- [Spring Data Couchbase — Projections](https://docs.spring.io/spring-data/couchbase/reference/repositories/projections.html).
- [Javadoc — ExecutableFindByQueryOperation: project/as/matching/all](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/ExecutableFindByQueryOperation.html).
- [Javadoc — FindByQueryWithProjecting.project(String[])](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/ExecutableFindByQueryOperation.FindByQueryWithProjecting.html).
- [Javadoc — FindByQueryWithProjection.as(Class)](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/ExecutableFindByQueryOperation.FindByQueryWithProjection.html).
- [Spring Data Couchbase — Custom Conversions](https://docs.spring.io/spring-data/couchbase/reference/data-commons/custom-conversions.html).
- [Couchbase Java SDK — KV operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html).
- [Couchbase Java SDK — SQL++ Query](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html).

> **Version note:** Method names `project(String[])`, `as(Class)`, constructor mapping mechanics, and query options must be cross-checked against the Javadoc for your locked Spring Data Couchbase version. Projection examples are instructional; integration testing against real buckets/scopes/collections, indexes, and data schemas is essential before production deployment. This lesson was completed at authoring step STEP 4 and has not yet undergone STEP 6 academic Content QA.
