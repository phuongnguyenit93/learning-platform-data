# Projection, Aggregation, and Query-Capability-Driven Pagination

## 1. A MongoDB Query Must Return the Right Data, Shape, and Scope

A Java application using Spring Data MongoDB often starts with `MongoRepository<OrderDocument, String>` and `findBy...` methods. As data grows, returning the entire `OrderDocument` for every screen becomes unsuitable: list pages only need a few fields, dashboards need aggregated numbers, and history scrolling views do not need a total order count on every request.

In the **Spring Data MongoDB** chapter, part of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, the broader service goal is practicing Java access to NoSQL stores, choosing read/write patterns, and evaluating indexes, consistency, transactions, scalability, and error handling. This lesson dives into the question:

> When should we use **projection**, when should we use **aggregation**, and when should we use **Page**, **Slice**, or **Window/keyset** to return results aligned with MongoDB's actual query capabilities?

These three concepts address different concerns:

- **Projection:** selecting or transforming fields to return—for example, taking only code, creation date, status, and total amount from a very large order document.
- **Aggregation:** running a `match → unwind/group → project/sort` pipeline to summarize, compute, or reshape data.
- **Pagination/scrolling:** bounding and continuing traversal of an ordered result set instead of returning millions of documents at once.

An API using `Pageable` correctly can still leak cross-tenant data if its filter is wrong; a projection returning few fields can still be slow if an aggregation scans the whole collection; a cursor missing sort keys can skip records. Therefore, **query semantics, result shape, indexes, and consistency** must be designed as a unified contract.

After this lesson, you will be able to build repository projections and DTOs, write pipelines with `MongoTemplate` or `@Aggregation`, pick `Page`/`Slice`/`Window` properly, handle sorting/indexing, implement validated Java services, and test behavior when data changes between pages.

## 2. Sample Problem and MongoDB Document

Suppose a commerce platform serves multiple stores (tenants). Each document in the `orders` collection contains:

```javascript
{
  _id: "ORD-1001",
  tenantId: "SHOP-A",
  customer: {
    id: "CUS-10",
    displayName: "Minh",
    email: "minh@example.test"
  },
  status: "PAID",
  createdAt: ISODate("2026-11-20T09:15:00Z"),
  totalAmount: NumberDecimal("530000.00"),
  currency: "VND",
  delivery: {
    city: "Hồ Chí Minh",
    method: "EXPRESS"
  },
  items: [
    {
      lineId: "L-1",
      sku: "BOOK-02",
      quantity: 3,
      unitPrice: NumberDecimal("150000.00")
    },
    {
      lineId: "L-2",
      sku: "PEN-01",
      quantity: 2,
      unitPrice: NumberDecimal("40000.00")
    }
  ],
  internalNotes: ["Đã xác minh địa chỉ"],
  version: 7
}
```

This illustrative document contains sensitive or unnecessary fields for a list view: email, internal notes, and all order lines. If the client only displays `orderId, createdAt, status, totalAmount`, returning the entire document both wastes bandwidth and increases data exposure risk.

Three independent use cases:

| Use Case | Unit of Data to Return | Recommended Query Capability |
| --- | --- | --- |
| List of 20 newest orders for a tenant | One **order card**/order with ID and display fields | Filter + sort + projection + limit and cursor |
| Dashboard of order count and revenue by status | One **summary row** per status | Aggregation `$match` + `$group` + `$project` |
| Orders containing at least one line with a target SKU | One order or individual **order lines**, per UI | `$elemMatch` to filter documents; `$filter`/`unwind` if array transformation is needed |
| Admin page needing page jump and total pages | Order list + count | `Page<T>` if total count is genuinely needed |
| Infinite scroll by creation date | Next page, no total count needed | `Slice<T>` or keyset `Window<T>` |

Before coding, identify the **authoritative tenant source**: `tenantId` comes from the server-verified security principal, never trusting a user-editable key inside a cursor.

### 2.1. Domain Mapping for Spring Data MongoDB

Java 17+ example with Spring Data MongoDB:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;
import org.springframework.data.mongodb.core.mapping.FieldType;

@Document(collection = "orders")
public class OrderDocument {

    @Id
    private String id;

    private String tenantId;
    private String status;
    private Instant createdAt;
    @Field(targetType = FieldType.DECIMAL128)
    private BigDecimal totalAmount;
    private String currency;
    private Customer customer;
    private Delivery delivery;
    private List<OrderLine> items;
    private List<String> internalNotes;
    private long version;

    // Constructors, getters/setters, or mapping configuration
    // must match the project's materialization strategy.
}

public record Customer(
    String id, String displayName, String email
) {}

public record Delivery(
    String city, String method
) {}

public record OrderLine(
    String lineId,
    String sku,
    int quantity,
    BigDecimal unitPrice
) {}
```

This is an illustrative model, not a complete application. When using `BigDecimal`, verify configuration/annotations to map to BSON Decimal128 like the sample data; otherwise, the written BSON type may differ from expectations. For `Instant`, standardize timezone and precision when constructing sort keys/cursors. Do not assume all stored dates or decimals share consistent types if data originates from multiple sources.

If the model uses field names differing from Java names (e.g., `@Field("created_at")`), Spring Data mapping handles aliasing. Pipelines authored with raw BSON must pay special attention when **Java property names differ from MongoDB field names**.

## 3. Three Result Layers: Document, View, and Aggregate

Keep these three concepts separate:

1. **Document model** (`OrderDocument`): maps the stored structure; serves use cases needing full aggregate reads/writes with clear boundaries.
2. **Read projection** (`OrderCard`, `OrderHeaderView`): carries only fields needed by a screen; may exclude parts of the document.
3. **Aggregation result** (`RevenueByStatus`): represents computed values across multiple documents, not a source document to save back.

Example:

```java
import java.math.BigDecimal;
import java.time.Instant;

public record OrderCard(
    String id,
    Instant createdAt,
    String status,
    BigDecimal totalAmount
) {}

public record RevenueByStatus(
    String status,
    long orderCount,
    BigDecimal revenue
) {}
```

A common mistake is using `OrderDocument` to read a partial projection, then calling `save` with the incomplete object. Saving an entity with only a subset of fields **can overwrite or erase unloaded data**, depending on the operation and mapping. Projections should be treated as **read-only** models; to modify notes/status, use conditional updates on the specific fields rather than full replacement via a partial entity.

### 3.1. Choosing Spring Data Components

| Need | Suitable Tool | Note |
| --- | --- | --- |
| Fixed query filtering by property names | Repository query methods (`findBy...`) | Readable, though method names grow long for complex filters |
| Returning a subset of properties | Closed interface or DTO projection | Understand actual field-selection optimization behavior |
| View with computed getter logic | Open projection with `@Value`/SpEL | Computed in app memory, not server-side MongoDB aggregation |
| Caller-selected projection | Dynamic projection `Class<T>` | Restrict allowed types; avoid exposing sensitive data |
| Flexible filter/projection/sort | `MongoTemplate` + `Query`/`Criteria` | For complex queries and controlled adapters |
| Grouping, summing, array transformation | `Aggregation` + `MongoTemplate` or `@Aggregation` | Verify stage order and output shape |
| Need total pages | `Page<T>` | May incur an extra count query |
| Only need "is there a next page?" | `Slice<T>` | Skips total count; still offset-based with `Pageable` |
| Deep scrolling on stable sort | `Window<T>` + `KeysetScrollPosition` or keyset adapter | Sort keys must be non-null and present in projection |

Not all combinations work identically: **repository methods with `@Aggregation` do not directly support a `Page<T>` return type**, though `Pageable` can be used with `Slice`. If a pipeline genuinely needs a total page count, design a dedicated count query or structured pipeline.

## 4. Interface-Based Projections: Selecting Views with Clear Fields

Spring Data lets you declare interface projections. A **closed projection** references only properties existing on the domain type, allowing the framework to optimize fetched fields based on query capabilities.

```java
import java.math.BigDecimal;
import java.time.Instant;

public interface OrderHeaderView {
    String getId();
    String getStatus();
    Instant getCreatedAt();
    BigDecimal getTotalAmount();
}
```

Repository:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface OrderRepository
    extends MongoRepository<OrderDocument, String> {

    Page<OrderHeaderView> findByTenantIdAndStatus(
        String tenantId,
        String status,
        Pageable pageable
    );
}
```

This method expresses the intent: find documents by tenant and status, return a field-restricted view, and include pagination totals via `Page`. The service layer must still:

- Derive the tenant from the identity context.
- Cap `pageSize` and allowed sort fields.
- Check whether `Page` fits SLA/count costs.
- Prevent controllers from sorting/filtering on arbitrary sensitive fields.
- Define null/missing-field behavior during projection mapping.

The framework can optimize field selection for closed projections, yet actual optimization depends on declaration structure and nested properties; **do not assume the query reads strictly only the bytes behind Java getters**.

### 4.1. Nested Projections

To include the delivery city:

```java
public interface DeliveryView {
    String getCity();
}

public interface OrderWithCityView {
    String getId();
    String getStatus();
    DeliveryView getDelivery();
}
```

Spring Data can create nested projections when reading an `OrderDocument`. However, a nested projection may require reading the entire nested sub-property/embedded document depending on support level; using a nested projection **does not promise** an index-only query or minimal sub-field reads. Measure actual projected fields and query plans.

Especially for `items` (an array of embedded documents), a projection getter returning `List<OrderLineView>` does not mean MongoDB automatically filters **array elements** by query predicates. To return only items matching a SKU/quantity, use appropriate array projection or `$filter` aggregation.

### 4.2. Open Projections Using SpEL

```java
import org.springframework.beans.factory.annotation.Value;

public interface OrderLabelView {
    String getId();
    String getStatus();

    @Value("#{target.id + ' - ' + target.status}")
    String getLabel();
}
```

Open projections using expressions can access more properties than declared getters. The framework generally **cannot deduce a minimal field set** as with closed projections. Furthermore, `getLabel()` is computed in Java on `target`—it **does not mean the database executed `$concat` server-side**.

Use open projections only for lightweight display formatting; for large datasets or aggregate calculations, prefer simple DTO/projections and database-side aggregation. Never build queries using user-supplied SpEL expressions.

### 4.3. Projections Are Not an Authorization Mechanism

An `OrderHeaderView` with fewer fields than the entity reduces accidental exposure, yet **does not replace** tenant/authorization checks. If a developer accidentally returns the full entity on another endpoint or omits the tenant filter, data still leaks. Authorization must be enforced during document selection and at the application/API layer.

## 5. DTO Projections with Records and Dynamic Projections

When results cross multiple layers, an immutable Java `record` can be cleaner than an interface proxy:

```java
import java.math.BigDecimal;
import java.time.Instant;

public record OrderListRow(
    String id,
    Instant createdAt,
    String status,
    BigDecimal totalAmount
) {}
```

Spring Data supports class/DTO-based projections using constructors to map properties. Records suit DTOs well thanks to clear primary constructors and value semantics. However, if parameter/field names mismatch, fields may become null or fail to materialize; verify with integration tests on real mappings.

### 5.1. Dynamic Projections

```java
import java.util.List;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface ProjectingOrderRepository
    extends MongoRepository<OrderDocument, String> {

    <T> List<T> findByTenantIdAndStatus(
        String tenantId, String status, Class<T> type
    );
}
```

The application can call:

```java
List<OrderHeaderView> cards =
    repository.findByTenantIdAndStatus(
        tenantId, "PAID", OrderHeaderView.class);

List<OrderListRow> rows =
    repository.findByTenantIdAndStatus(
        tenantId, "PAID", OrderListRow.class);
```

Dynamic projections help reuse filters, yet **clients must never directly choose `Class<T>` or class names**. Select from a server-controlled safe set of types. If an API exposes different sensitive vs. public fields, separating repository methods by privilege level can reduce risk.

### 5.2. DTO Projections and Schema Evolution

MongoDB documents may not be completely uniform, especially across multiple software releases. A record using primitive `long` cannot safely represent `null` or missing fields, whereas boxed `Long` or a stateful decoding model handles optional fields cleanly.

If a DTO expects a nested property that is missing, tests must clarify:
- Is a default value allowed?
- Must "missing" be distinguished from "null"?
- Should documents with wrong types be rejected?
- Should the API flag missing data instead of guessing?

A concise DTO does not automatically guarantee valid output data.

## 6. `@Query(fields=...)` and Separating Filter from Projection

Repositories can declare explicit MongoDB queries:

```java
import java.util.List;
import org.springframework.data.mongodb.repository.Query;

public interface OrderSearchRepository
    extends org.springframework.data.repository.Repository<
        OrderDocument, String> {

    @Query(
        value = "{ 'tenantId': ?0, 'status': ?1 }",
        fields = "{ '_id': 1, 'status': 1, " +
                 "'createdAt': 1, 'totalAmount': 1 }"
    )
    List<OrderHeaderView> readHeaders(
        String tenantId, String status
    );
}
```

In this annotation:

- `value` determines **which documents are filtered**.
- `fields` determines **which fields are returned**.
- The return projection interface/DTO determines **how Java maps results**.

Do not use `fields` to enforce business conditions, such as "only return items with quantity ≥ 3", if the filter still selects documents by other criteria. For embedded arrays, projecting inner fields can retain **many non-matching elements**. To filter an array, choose aggregation or an appropriate array projection operator.

### 6.1. Dot-Notation Pitfall on Arrays

Consider:

```json
{
  "items": [
    { "sku": "BOOK-02", "quantity": 1 },
    { "sku": "PEN-01", "quantity": 5 }
  ]
}
```

The query:

```javascript
{
  "items.sku": "BOOK-02",
  "items.quantity": { "$gte": 3 }
}
```

can match because **SKU and quantity appear in two different elements**. If the requirement is "a single BOOK-02 line with at least 3 units", use:

```javascript
{
  "items": {
    "$elemMatch": {
      "sku": "BOOK-02",
      "quantity": { "$gte": 3 }
    }
  }
}
```

Equivalent Spring Data `Criteria`:

```java
import org.springframework.data.mongodb.core.query.Criteria;

Criteria sameLine = Criteria.where("items").elemMatch(
    Criteria.where("sku").is("BOOK-02")
        .and("quantity").gte(3)
);
```

When filtering documents with `elemMatch`, **the returned document can still include the entire items array**. To return **all array elements** matching the condition, use `$filter` in an aggregation. To return just the first matching element, explore `$elemMatch` in the projection position; do not conflate those two responsibilities.

## 7. Choosing `MongoTemplate` for Flexible Yet Controlled Queries

When conditions vary by screen (status, date range, total amount, city, SKU) and queries need indexing/observability, an adapter using `MongoTemplate` can be cleaner than dozens of long-named repository methods.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

import org.bson.Document;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.domain.Sort;

final class OrderCardReader {

    private final MongoTemplate mongoTemplate;

    OrderCardReader(MongoTemplate mongoTemplate) {
        this.mongoTemplate = mongoTemplate;
    }

    List<OrderListRow> latest(
        String authenticatedTenantId,
        Instant startInclusive,
        int requestedLimit
    ) {
        if (requestedLimit < 1 || requestedLimit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }

        Criteria predicate = Criteria.where("tenantId")
            .is(authenticatedTenantId)
            .and("createdAt")
            .gte(startInclusive);

        Query query = new Query(predicate)
            .with(Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("_id")))
            .limit(requestedLimit);

        query.fields().include(
            "_id", "createdAt", "status", "totalAmount"
        );

        List<Document> docs = mongoTemplate.find(
            query, Document.class, "orders"
        );

        List<OrderListRow> output = new ArrayList<>();
        for (Document d : docs) {
            // Illustrative mapping: verify actual BSON types in tests.
            output.add(new OrderListRow(
                d.getString("_id"),
                d.getDate("createdAt").toInstant(),
                d.getString("status"),
                d.get("totalAmount",
                    org.bson.types.Decimal128.class)
                    .bigDecimalValue()
            ));
        }
        return List.copyOf(output);
    }
}
```

This example uses `Document` to demonstrate field projection and converting `Decimal128` per sample data. It intentionally avoids treating a field-stripped `OrderDocument` as a full entity. When BSON stores `totalAmount` as string/number or `createdAt` is null/mistyped, mapping must handle schema rules properly instead of letting a `NullPointerException` turn into an empty result.

When `MongoTemplate` uses typed mapping, Java property names map to stored field names via entity metadata. When using `Document.class` and field strings, names usually track physical BSON names; if the schema uses `@Field("created_at")`, verify actual mapping and test. Never accept raw client query strings as filters.

### 7.1. Read-Model DTOs Are Not Write Entities

For projection queries, avoid:

```java
OrderDocument partial = ...; // only has id, status, createdAt
repository.save(partial);     // Can overwrite unread data!
```

Instead, when changing status, use a conditional update:

```java
import org.springframework.data.mongodb.core.query.Update;
import static org.springframework.data.mongodb.core.query.Criteria.where;

var query = Query.query(
    where("_id").is(orderId)
        .and("tenantId").is(tenantId)
        .and("version").is(expectedVersion)
);

var update = new Update()
    .set("status", newStatus)
    .inc("version", 1);

var result = mongoTemplate.updateFirst(
    query, update, OrderDocument.class
);
```

Check `matchedCount` and handle concurrency. If a write times out, **do not** assume "nothing changed"; the outcome may be unknown and require idempotency/reconciliation per use case.

## 8. Aggregation Pipelines: Changing Data Unit and Shape

The MongoDB Aggregation Framework processes sequential stages. Spring Data provides `Aggregation` and `AggregationResults` to express pipelines via `MongoTemplate`.

Suppose a dashboard needs, per `status` in a tenant, the total order count and total amount:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "SHOP-A" } },
  {
    $group: {
      _id: "$status",
      orderCount: { $sum: 1 },
      revenue: { $sum: "$totalAmount" }
    }
  },
  {
    $project: {
      _id: 0,
      status: "$_id",
      orderCount: 1,
      revenue: 1
    }
  },
  { $sort: { status: 1 } }
]);
```

Here **one result row no longer corresponds to one original Order document**, but to a group of orders. Key differences from `find`:

- `$match` narrows the input document set.
- `$group` groups by key and computes across multiple documents.
- `$project` builds a new output schema.
- `$sort` orders **aggregated rows** (when placed after `$group`).
- A pipeline with `$unwind` can expand intermediate documents, because one document with an array yields multiple pipeline rows.

Choosing the right stage order affects both **semantics** and **cost**. For example, to sum revenue across **all orders in a tenant**, compute the sum first; putting `$limit: 20` at the start before `$group` summarizes only 20 sampled orders, not the whole tenant.

### 8.1. Using the `Aggregation` Builder with MongoTemplate

```java
import java.util.List;

import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.aggregation.Aggregation;
import org.springframework.data.mongodb.core.aggregation.AggregationResults;
import org.springframework.data.mongodb.core.query.Criteria;

import static org.springframework.data.mongodb.core.aggregation.Aggregation.*;

final class RevenueStatisticsReader {
    private final MongoTemplate mongoTemplate;

    RevenueStatisticsReader(MongoTemplate mongoTemplate) {
        this.mongoTemplate = mongoTemplate;
    }

    List<RevenueByStatus> totalsByStatus(String tenantId) {
        Aggregation pipeline = newAggregation(
            match(Criteria.where("tenantId").is(tenantId)),
            group("status")
                .count().as("orderCount")
                .sum("totalAmount").as("revenue"),
            project("orderCount", "revenue")
                .and("_id").as("status"),
            sort(org.springframework.data.domain.Sort.Direction.ASC,
                "status")
        );

        AggregationResults<RevenueByStatus> results =
            mongoTemplate.aggregate(
                pipeline, "orders", RevenueByStatus.class
            );

        return List.copyOf(results.getMappedResults());
    }
}
```

Results are mapped into `RevenueByStatus` from fields produced by the pipeline. Test the `status` alias, `Decimal128` mapping to `BigDecimal`, and missing/null handling. If a pipeline uses typed aggregation on an entity with `@Field` aliases, check mapping and field-validation strictness for your Spring Data version.

### 8.2. Monetary Data and Quantities

Never use `double` for money when exact decimal currency calculations are required. Use a consistent `Decimal128`/`BigDecimal` storage convention and define rounding, tax, and refund policies. In aggregations, `$sum` over mixed or wrong field types may produce unexpected business figures; write-boundary validation matters more than hiding errors behind implicit conversions in reports.

If a tenant handles multiple currencies, **grouping only by `status` to sum total revenue is a business bug**. Group by both `status` and `currency`, or convert using explicitly defined exchange rates and reference timestamps.

## 9. `$unwind`, `$filter`, and Why Aggregated Row Counts Multiply Easily

Suppose you need total `quantity` per SKU for paid orders within a tenant:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "SHOP-A", status: "PAID" } },
  { $unwind: "$items" },
  {
    $group: {
      _id: "$items.sku",
      soldQuantity: { $sum: "$items.quantity" }
    }
  },
  {
    $project: {
      _id: 0,
      sku: "$_id",
      soldQuantity: 1
    }
  },
  { $sort: { soldQuantity: -1, sku: 1 } }
]);
```

After `$unwind`, **each order line** becomes an intermediate document. If an `Order` has 5 lines, it can contribute 5 times across SKU groups. That is right for summing quantities sold per SKU, yet wrong if you want to count **orders** and run `$sum: 1` after `$unwind` without deduplicating order IDs.

### 9.1. Spring Data Builder for Arrays

```java
import org.springframework.data.mongodb.core.aggregation.Aggregation;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.domain.Sort;

import static org.springframework.data.mongodb.core.aggregation.Aggregation.*;

Aggregation soldPerSku = newAggregation(
    match(Criteria.where("tenantId").is(tenantId)
        .and("status").is("PAID")),
    unwind("items"),
    group("items.sku")
        .sum("items.quantity").as("soldQuantity"),
    project("soldQuantity")
        .and("_id").as("sku"),
    sort(Sort.Direction.DESC, "soldQuantity")
);
```

When results need SKU for stable tie-breaking, add a secondary sort by SKU at the end so two groups with identical `soldQuantity` do not flip order between requests. Adding secondary sorts requires checking operator builders supporting `Sort` or using `sort(Sort.by(...))`.

### 9.2. Returning Only Matching Array Elements

If you need each order with `matchingItems` containing only lines where `sku = "BOOK-02"` and `quantity ≥ 3`, use aggregation `$filter`:

```javascript
db.orders.aggregate([
  {
    $match: {
      tenantId: "SHOP-A",
      items: {
        $elemMatch: {
          sku: "BOOK-02",
          quantity: { $gte: 3 }
        }
      }
    }
  },
  {
    $project: {
      _id: 1,
      status: 1,
      matchingItems: {
        $filter: {
          input: "$items",
          as: "line",
          cond: {
            $and: [
              { $eq: ["$$line.sku", "BOOK-02"] },
              { $gte: ["$$line.quantity", 3] }
            ]
          }
        }
      }
    }
  }
]);
```

`$elemMatch` in **filter** selects documents with at least one matching element; `$filter` in **aggregation projection** keeps **all matching elements** in the response. Substituting `$elemMatch` projection in `find` would return only the first matching element. These differences directly affect the API contract.

### 9.3. Missing/Null Array Fields and Summation Pitfalls

With heterogeneous data:

- `$unwind` has specific rules for empty, missing/null arrays and the `preserveNullAndEmptyArrays` option.
- `$filter` requires an array input, or handles null per expression semantics; non-array inputs can error.
- If `quantity` was stored with the wrong type (e.g., `"3"` instead of a number), `$sum` may skip or treat it unexpectedly; never assume reports are correct automatically.
- When reporting how many orders contain a SKU, count **distinct order IDs** after unwind if one order can have multiple lines with the same SKU.

Design a counterexample test: an order with two lines of `BOOK-02 ×2` and no line of `BOOK-02 ×3`. "One line with at least 3" must exclude that order; "total SKU quantity at least 3" might include it. Those are two different business rules.

## 10. `@Aggregation` in Repositories and Return Type Limits

For simple, fixed, readable pipelines, declaring `@Aggregation` on a repository saves adapter boilerplate.

```java
import java.util.List;
import org.springframework.data.mongodb.repository.Aggregation;
import org.springframework.data.repository.Repository;

public interface OrderAggregationRepository
    extends Repository<OrderDocument, String> {

    @Aggregation(pipeline = {
        "{ '$match': { 'tenantId': ?0 } }",
        "{ '$group': { '_id': '$status', " +
            "'orderCount': { '$sum': 1 } } }",
        "{ '$project': { '_id': 0, " +
            "'status': '$_id', 'orderCount': 1 } }"
    })
    List<OrderCountByStatusView> countByStatus(String tenantId);
}

public interface OrderCountByStatusView {
    String getStatus();
    long getOrderCount();
}
```

The annotation binds parameter `?0` for `tenantId`; never concatenate HTTP request strings directly. When a pipeline needs dynamic stages, optional filter branches, complex aggregations, index hints, or custom options, `MongoTemplate` is usually clearer and easier to test.

**Important limitation:** Spring Data MongoDB documentation notes that repository methods annotated with `@Aggregation` **do not directly support returning `Page<T>`**. You can pass `Pageable` to append `skip/limit/sort` where supported and return `Slice<T>`. If an accurate `totalElements` is required for a pipeline, construct the corresponding count query intentionally rather than assuming the framework knows how to count post-`$group` buckets.

### 10.1. Post-Aggregation Sorting Must Target the Output Schema

A pipeline:

```text
match → group(status) → project(status, orderCount) → sort
```

reshapes fields in earlier stages. When applying `Sort` appended **after the pipeline** by the framework, sorting must reference **output** fields, not assume original `OrderDocument` input properties still exist.

If a pipeline exposes `status` from the grouped `_id` or uses aliases like `orderCount`, test the actual BSON pipeline sent to MongoDB. Spring Data mapping may handle property names and aliases differently depending on context and return type. Never assume from Java method names that input fields survive all stages.

### 10.2. Choosing `@Aggregation` vs. `MongoTemplate`

| Criterion | `@Aggregation` | `MongoTemplate.aggregate(...)` |
| --- | --- | --- |
| Fixed pipeline, few stages | Concise, readable right in repository | Slightly more verbose |
| Dynamically configured filters | Hard to manage across branches | Conditional `Criteria`/stage construction |
| Stage reuse, options | More limited | Flexible with `AggregationOptions` |
| Testing generated pipeline | Needs annotation/binding integration tests | Controlled pipeline construction and testing |
| Pagination with accurate post-group count | No direct Page return | Can build count/Facet per semantics |
| Team wants domain ports framework-light | Direct Spring repository | Encapsulates logic inside adapter |

Never choose `@Aggregation` solely for fewer lines if it obscures cost or hides that `Pageable` is paginating **grouped rows**, not source documents.

## 11. `Page`, `Slice`, or `List`: Do Not Compute Totals When the Screen Does Not Need Them

Spring Data provides several return types for queries taking `Pageable`. With the same tenant/status filter, each type promises a different amount of metadata.

| Return Type | Has Item List? | Knows If Next Page Exists? | Has Total Elements/Pages? | Cost to Consider |
| --- | --- | --- | --- | --- |
| `List<T>` with `Pageable` | Yes | Not automatically guaranteed | No | Reads a slice; caller tracks context |
| `Slice<T>` | Yes | Yes, via `hasNext()` | No | Usually fetches one extra item to detect more data |
| `Page<T>` | Yes | Yes | Yes: `totalElements`, `totalPages` | May require an extra count query |
| `Window<T>` | Yes | Yes, per window/scroll position | No | Offset or keyset; depends on sort, index, continuation |
| `Stream<T>` | Iterates incrementally | Per query cursor | No | Resource/cursor management; not an API pagination substitute |

Because `Page<T>` must report total element counts, the framework may run an additional count query. Some situations can optimize or infer the count without a separate query, yet **count should never be assumed free**. With complex filters or huge datasets, `countDocuments()` under the same predicate can be the costliest part of the endpoint.

### 11.1. Repository Returning `Page` Example

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface OrderPageRepository
    extends MongoRepository<OrderDocument, String> {

    Page<OrderHeaderView> findByTenantIdAndStatus(
        String tenantId, String status, Pageable pageable
    );
}
```

Service call:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

int pageIndex = 0; // Spring Data uses 0-based page numbering.
int pageSize = 20;

var sort = Sort.by(
    Sort.Order.desc("createdAt"),
    Sort.Order.desc("id")
);

var page = repo.findByTenantIdAndStatus(
    tenantId, "PAID", PageRequest.of(pageIndex, pageSize, sort)
);

System.out.println(page.getTotalElements());
System.out.println(page.getTotalPages());
System.out.println(page.hasNext());
```

In `OrderDocument`, Java property `id` maps to `_id` in MongoDB. When querying through an unmapped `Document.class` without entity metadata, use the physical field `_id` instead of property `id`. Mismatched sort fields can yield wrong orders or unexpected query plans.

`PageRequest.of(0, 20, ...)` is the **first page**, not page one when backend uses 0-based indexing. For APIs receiving 1-based page numbers from users, convert and validate at the API boundary.

### 11.2. Repository Returning `Slice` Example

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface OrderSliceRepository
    extends MongoRepository<OrderDocument, String> {

    Slice<OrderHeaderView> findByTenantIdAndStatus(
        String tenantId, String status, Pageable pageable
    );
}
```

This is an **alternative** interface to `OrderPageRepository`—no need to declare two methods with the same name/parameters and different return types in one interface.

```java
Slice<OrderHeaderView> slice =
    sliceRepo.findByTenantIdAndStatus(
        tenantId,
        "PAID",
        PageRequest.of(
            0, 20,
            Sort.by(Sort.Order.desc("createdAt"),
                    Sort.Order.desc("id"))
        )
    );

List<OrderHeaderView> items = slice.getContent();
boolean canContinue = slice.hasNext();
```

`Slice` avoids calculating total pages; it fits "Load more" when browsing shallow pages. Still, **`Slice + Pageable` is typically still offset pagination**. It saves counting cost, not the high cost of `skip` when scrolling past tens of thousands of results.

### 11.3. When Must `Page` Be Returned?

Use `Page` when **the product genuinely needs** to show `"Page 7/103"`, total item count, or numeric page jumping. You must accept or manage:

- A count query matching the exact tenant/permission filter.
- Data potentially changing between the items query and the total count query.
- Deterministic sorting with a tie-breaker when timestamps collide.
- Capping `pageIndex`, `size`, and maximum offset; preventing users from requesting huge page numbers that overload the DB.
- Count queries potentially becoming expensive on array filters or aggregation pipelines.

If UX does not require total page counts, `Slice` or `Window` is simpler and more efficient.

## 12. Offset Pagination: API-Convenient Yet Expensive on Large Sets

With `PageRequest.of(500, 20)`, the logical offset is `500 × 20 = 10,000` documents before taking the next 20 results. In MongoDB, deep `skip` forces the server to walk past many index entries or documents even for a tiny page.

MongoDB Shell example:

```javascript
db.orders.find(
  { tenantId: "SHOP-A", status: "PAID" },
  { _id: 1, createdAt: 1, status: 1, totalAmount: 1 }
)
.sort({ createdAt: -1, _id: -1 })
.skip(10000)
.limit(20);
```

Index:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});
```

can support filtering and sorting on those fields; however, an index does not make skipping 10,000 items free. At scale, measure `totalKeysExamined`, `totalDocsExamined`, `nReturned`, and latency using `explain("executionStats")`.

### 12.1. Ordering Must Be Deterministic

If sorting only by `createdAt` and hundreds of orders share identical timestamps, two requests may return tied documents in different orders. Across pages, that causes unwanted duplicates or skipped rows.

An order worth inspecting:

```text
createdAt DESC, id DESC
```

`id` is a unique, immutable key. In MongoDB the physical field is `_id` under default `@Id`. With mixed sort directions, boundary comparisons must adjust accordingly; never apply an all-descending formula when one field is ascending.

### 12.2. Offsets Do Not Provide a Snapshot

Suppose page one returns:

```text
A, B, C
```

Then a new document `X` arrives ahead of `A`. The next page with offset=3 may return:

```text
C, D, E
```

`C` is duplicated. If a document before the boundary is deleted, unread elements can be skipped. Spring Data `Pageable` does not lock results across HTTP requests; snapshot reads or read concerns must be evaluated separately if business logic needs a point-in-time snapshot.

## 13. Scrolling with `Window` and Keyset When Deep Traversal Is Needed

Spring Data supports scrolling via `Window<T>` and `ScrollPosition`. There are two kinds:

- **Offset scrolling:** resumes by record count position, retaining `skip` limitations.
- **Keyset scrolling:** resumes from **the sort keys of the last element**, letting queries use range conditions and suitable indexes to fetch the next slice.

With MongoDB, keyset typically suits infinite scroll on `createdAt DESC`, especially for large lists. Unlike `Page`, `Window` does not automatically provide total counts.

### 13.1. Designing a Window Repository

```java
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;
import org.springframework.data.repository.Repository;

public interface OrderScrollRepository
    extends Repository<OrderDocument, String> {

    Window<OrderHeaderView>
    findFirst20ByTenantIdAndStatusOrderByCreatedAtDesc(
        String tenantId,
        String status,
        ScrollPosition position
    );
}
```

Usage example:

```java
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;

ScrollPosition position = ScrollPosition.keyset();

Window<OrderHeaderView> window =
    scrollRepo.findFirst20ByTenantIdAndStatusOrderByCreatedAtDesc(
        tenantId, "PAID", position
    );

for (OrderHeaderView card : window) {
    System.out.println(card.getId());
}

if (!window.isEmpty() && !window.isLast()) {
    position = window.positionAt(window.size() - 1);

    Window<OrderHeaderView> next =
        scrollRepo.findFirst20ByTenantIdAndStatusOrderByCreatedAtDesc(
            tenantId, "PAID", position
        );
}
```

`position` is internal Java-layer state; never expose raw framework objects directly in public APIs. For HTTP APIs, encode it as a signed **opaque token** or a well-defined, protected application token bound to tenant, filter, sort, and expiration.

### 13.2. Key Prerequisites for Keyset Scrolling

Keyset requires:

1. **Stable sort**: `createdAt` should be immutable after creation; `id` is unique to break ties.
2. **No nulls in sort keys**: properties participating in keyset sorting must store comparable values; handle legacy missing/null data beforehand.
3. **Projection includes all sort keys**: `OrderHeaderView` must contain `createdAt` and `id`, even if the UI hides the ID.
4. **Matching index**: e.g., `(tenantId, status, createdAt DESC, _id DESC)`, verified via query plans.
5. **Unchanged filters across continuations**: changing status or tenant must restart pagination.
6. **Consistent BSON types**: timestamps must share consistent precision and mapping.
7. **Minimize sort-field mutations**: records whose sort key changes can appear twice or be skipped.

Spring Data keyset can automatically append the primary key to the sort for uniqueness, yet **does not waive the requirement to return sort/primary key fields in the projection**. A projection returning only `status` without `createdAt` or ID can break keyset reconstruction.

### 13.3. Understanding `ScrollPosition` as an Exclusive Boundary

Scroll positions operate with **exclusive** semantics: the next page begins **after** the element recorded in the position. For example, `ScrollPosition.offset()` represents **the starting position**, unlike `ScrollPosition.offset(0)` which points to the first element and causes the next fetch to skip that element.

This subtle difference causes missing the first item if an initial offset is used wrongly. For keyset, start with `ScrollPosition.keyset()` per documented APIs rather than inventing an untyped empty map.

Any loop consuming windows must stop on `isLast()` or `isEmpty()` to prevent infinite calls when data runs out. For long batch scans, consider Spring Data's `WindowIterator` and manage load/resource limits.

### 13.4. Keyset Does Not Replace Snapshots

If an order is **deleted**, a cursor holding the last sort key can proceed without rereading deleted orders. However, if `createdAt` or a sort field mutates, a document can cross boundaries; or if data is inserted **behind the boundary**, new records can appear in subsequent windows.

Therefore, never promise "exactly once over a continuously changing set" purely from `KeysetScrollPosition`. For audit reports and full exports, design snapshots, high-water marks, or checkpointed workflows.

## 14. `@Aggregation` + `Pageable`: Paginating Output, Not Input

An aggregation pipeline:

```text
match tenant → group status → project summary → sort → skip/limit
```

produces **groups**. When Spring Data appends `$skip/$limit` to the end of the pipeline upon receiving `Pageable`, you are paginating **the post-group rows**, not the source orders.

For instance, 2 million orders might yield only 4 statuses. The group query yields 4 rows; paginating 20 rows barely matters. Conversely, grouping by SKU/warehouse/day can yield hundreds of thousands of rows, so paginating aggregated output must be intentionally designed.

**Key takeaway:** repository `@Aggregation` does not directly support `Page<T>`, though `Pageable` can be used with `Slice<T>` in supported cases.

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.mongodb.repository.Aggregation;
import org.springframework.data.repository.Repository;

interface StatusSummaryRepository
    extends Repository<OrderDocument, String> {

    @Aggregation(pipeline = {
        "{ '$match': { 'tenantId': ?0 } }",
        "{ '$group': { '_id': '$status', " +
            "'orderCount': { '$sum': 1 } } }",
        "{ '$project': { '_id': 0, " +
            "'status': '$_id', 'orderCount': 1 } }"
    })
    Slice<OrderCountByStatusView> summarize(
        String tenantId,
        Pageable pageable
    );
}
```

When passing `Pageable` to `@Aggregation`, verify the stage order added by the framework and **sort on post-`project` fields**, since the pipeline may have renamed fields. Never casually put `sort` and `skip` before `$group`: doing so computes statistics over a truncated input slice rather than the full dataset.

### 14.1. Aggregation `Slice` Can Still Be Expensive

Consider:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "SHOP-A" } },
  { $group: { _id: "$customer.id", orders: { $sum: 1 } } },
  { $sort: { orders: -1, _id: 1 } },
  { $skip: 100000 },
  { $limit: 20 }
]);
```

Even though only 20 rows return, MongoDB still must process all matching documents to compute `group` and sort by the aggregated metric; deep `skip` across groups also carries cost. `Slice` only omits the total count at the API level; it **does not turn tenant-wide grouping into a cheap query**.

For high-traffic dashboards on large data, consider a **materialized read model** updated from the source, complete with watermarks/lag tracking and rebuild mechanisms. Only use asynchronous projections if the business tolerates staleness; never label stale metrics as real-time.

## 15. Needing Total Group Count: `count` Must Match Pipeline Semantics

A frequent bug is calling `mongoTemplate.count(Query(...), OrderDocument.class)` to construct `Page<RevenueByStatus>`. That count returns the **number of orders**, whereas the page contains **status groups**—completely mismatched units.

When `totalGroups` is truly required, there are two options:

1. **Two queries:** one computes the page of grouped results, the second applies identical filter/group logic and counts **groups**; units and filters must match.
2. **One aggregation with `$facet`:** the pipeline builds groups, then splits into an items branch and a group-counting branch.

MongoDB Shell example:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "SHOP-A" } },
  {
    $group: {
      _id: "$customer.id",
      orderCount: { $sum: 1 }
    }
  },
  {
    $facet: {
      items: [
        { $sort: { orderCount: -1, _id: 1 } },
        { $skip: 20 },
        { $limit: 20 }
      ],
      metadata: [
        { $count: "totalGroups" }
      ]
    }
  }
]);
```

Here `totalGroups` is the count of **customer groups** after tenant filtering, not order count and not total customers across all tenants. A `$facet` pipeline avoids semantic drift between page items and total; however, it still must compute all groups upfront, carries memory/cost limits, and should not be the default for every endpoint.

### 15.1. Do Not Count If Unnecessary

If the UI only has a "Load more customer groups" button, return the items and continuation token instead of running `$count` solely for total page numbers. For large group sets sorted by frequently changing metrics, keyset pagination on `orderCount` also risks rank shifting as data updates; define snapshot policies or periodic calculation accordingly.

### 15.2. Totals and Page Items May Not Share a Point in Time

If items and count run as two independent queries, writes can occur in between. Thus a page can return 20 items while total before/after appears inconsistent. `Page<T>` does not guarantee a shared snapshot across queries.

If a contract mandates that both data and total reflect a single point in time, evaluate snapshot reads/transactions or materialized results given real capabilities and cost. Never silently claim `totalElements` is strictly consistent across multiple HTTP page requests.

## 16. Building a `Page` Manually with MongoTemplate When Count Is Genuinely Needed

With dynamic filters requiring a total order count, an adapter can control both the content query and the count query:

```java
import java.util.ArrayList;
import java.util.List;

import org.bson.Document;
import org.bson.types.Decimal128;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.Pageable;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

final class ManualOrderPageReader {

    private final MongoTemplate template;

    ManualOrderPageReader(MongoTemplate template) {
        this.template = template;
    }

    Page<OrderListRow> findPage(
        String authenticatedTenantId,
        String status,
        Pageable pageable
    ) {
        Criteria criteria = Criteria.where("tenantId")
            .is(authenticatedTenantId)
            .and("status").is(status);

        Query contentQuery = new Query(criteria).with(pageable);
        contentQuery.fields().include(
            "_id", "createdAt", "status", "totalAmount"
        );

        List<Document> docs = template.find(
            contentQuery, Document.class, "orders"
        );

        List<OrderListRow> rows = new ArrayList<>();
        for (Document d : docs) {
            Decimal128 decimal = d.get(
                "totalAmount", Decimal128.class
            );

            rows.add(new OrderListRow(
                d.getString("_id"),
                d.getDate("createdAt").toInstant(),
                d.getString("status"),
                decimal.bigDecimalValue()
            ));
        }

        long total = template.count(
            new Query(criteria), "orders"
        );

        return new PageImpl<>(rows, pageable, total);
    }
}
```

This example shows **two queries sharing the same filter criteria**; validate `Pageable` in the service and ensure actual sorting includes an ID tie-breaker. Querying `Document.class` lacks automatic domain metadata for Java property names: if an API sort specifies `"id"`, map it to BSON `"_id"` or use a unified mapping model.

`PageableExecutionUtils.getPage(...)` can omit the count query in certain cases where the framework can deduce the total. Yet that optimization does not change `Page` semantics or remove counting cost in all situations; test across varying filters and pages.

Never convert mistyped fields into defaults to suppress exceptions: a "successful" page where monetary totals silently turn from Decimal128 into null/0 is a correctness bug. Classify schema mismatches separately.

## 17. Indexes and `explain`: Small Projections Do Not Guarantee Cheap Queries

Most list read paths in this lesson filter by tenant and status, sorting by creation date and ID:

```javascript
db.orders.find(
  { tenantId: "SHOP-A", status: "PAID" },
  { _id: 1, createdAt: 1, status: 1, totalAmount: 1 }
).sort({ createdAt: -1, _id: -1 }).limit(20);
```

Index candidate:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});
```

The query planner can use this index for filtering/sorting; however, **a small projection does not guarantee a covered query**. If `totalAmount` is not in the index or the plan needs to read the document for other fields, `FETCH` can still occur. Stuffing every field into indexes to avoid FETCH enlarges indexes and slows writes; benchmark before deciding.

### 17.1. Multikey Indexes When Filtering `items`

If filtering by an order line's SKU:

```javascript
db.orders.createIndex({
  tenantId: 1,
  "items.sku": 1
});
```

This index becomes **multikey** because the path traverses an array. An order with hundreds of items creates many index entries and raises update costs.

When two conditions apply to the **same element** (SKU and quantity), use `$elemMatch` rather than two separate dot-notation filters. Regarding indexes, MongoDB enforces specific rules for compound multikey indexes: fields within the same `items` array differ from indexing two independent arrays simultaneously (e.g., `tags` and `items`), which violates parallel-array limits. Never guess compound index behavior.

### 17.2. Inspecting Execution Plans with Representative Data

```javascript
db.orders.find({
  tenantId: "SHOP-A",
  status: "PAID"
}).sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats");
```

Examine:

| Signal | Careful Interpretation Needed |
| --- | --- |
| `IXSCAN` | Which index is scanned, and across what bounds? |
| `COLLSCAN` | Is a collection scan happening due to a missing/unusable index? |
| `FETCH` | Which fields require reading full documents to check/return? |
| `SORT` | Is there an in-memory/blocking sort instead of index order? |
| `totalKeysExamined` | Number of index entries examined—growing with offset or multikey? |
| `totalDocsExamined` | Number of documents accessed—large relative to `nReturned`? |
| `nReturned` | Result count—matching expected unit after group/unwind? |
| `executionTimeMillis` | Measured under test conditions; does not replace full API p95 |

For aggregations, verify whether `$match` uses an index before `$group`, whether `$sort` can leverage an index, intermediate document counts after `$unwind`, and `allowDiskUse` behavior for resource-heavy pipelines. **Enabling `allowDiskUse` does not fix an unindexed pipeline or a semantically wrong group.**

### 17.3. Boosting Throughput with Projections—Without Measuring Only Latency

A thorough benchmark includes documents with 1/10/100 item lines, large/small tenants, common/rare statuses, tied timestamps, replication staleness, and concurrent writes.

Measure end-to-end `p50/p95/p99` from the Java API, throughput, CPU/IO/network, response size, keys/docs examined, memory, round-trips, count duration, and exception rate. An endpoint returning 20 cards quickly while running a collection-wide count every time can still saturate the cluster under load.

## 18. Freshness, Consistency, and Writes: Three Layers Not to Conflate

A projection is **a representation of query output**, not a separate data copy in the consistency sense. An interface projection querying MongoDB directly inherits the active query's read preference/read concern/transaction context; it does not make data fresher or staler on its own.

Conversely, a **materialized projection** updated via events in another collection or database is an **asynchronous replica**; it exhibits replication lag and needs dedicated replay/rebuild logic. Distinguish the meanings sharing the word "projection":

| Concept | Meaning | Consistency Considerations |
| --- | --- | --- |
| Spring Data projection | Selects/maps a subset of fields from a live query | Depends on the query's read concern and read target |
| MongoDB `$project` stage | Reshapes documents inside a running pipeline | Depends on the pipeline's read semantics |
| Materialized read model | Separately stored data updated from source or events | Can lag; requires watermarks/versions and reconciliation |

If a user confirms a payment and immediately reads back, an `OrderHeaderView` hitting a lagging secondary may still show the old status. Projection DTOs do not solve read-your-writes. Configure suitable read preferences/read concerns/sessions and enforce minimum version checks when business rules require them.

### 18.1. Pagination and Concurrent Data Changes

When writes happen between `Page`/`Slice` requests or between `Window` calls, results may span different timestamps. Typical symptoms:

- New records appear ahead of the boundary, shifting offsets.
- Deleted records reduce total counts between requests.
- Mutated sort keys cause keyset cursors to duplicate or miss records.
- Filtered `status` changes when an order moves from PAID to REFUNDED.
- Different caches or secondaries answer consecutive calls, making lists appear to jump backward.

If the product wants a "live stream view", showing refreshed state with a cursor reset is appropriate. For exact financial exports, design a snapshot/read model pinned to a defined point in time instead of combining independent HTTP pages.

### 18.2. Partial Projections Must Never Be Used to Update Entities

Reading a subset of fields and calling `save` on the full entity risks data loss. For status or array updates, use `Update` conditioned on version, tenant, and `arrayFilters` as needed, and check matched/modified counts.

If MongoDB times out after `updateFirst` or transaction commit, the outcome may be **indeterminate**. Never return `false` asserting nothing was written; if the operation has business side effects, use operation IDs/idempotency and reconcile against the authoritative store.

## 19. Security Design and Input Bounds for Dynamic Queries

Letting users pick filters, sorts, or projections via an API may be needed, yet must strictly enforce allowlists:

```java
import java.util.Set;

final class OrderQueryPolicy {
    private static final Set<String> ALLOWED_SORT_FIELDS =
        Set.of("createdAt", "id", "totalAmount");

    static void checkSort(String field) {
        if (!ALLOWED_SORT_FIELDS.contains(field)) {
            throw new IllegalArgumentException(
                "unsupported sort property"
            );
        }
    }

    static int checkSize(int requested) {
        if (requested < 1 || requested > 100) {
            throw new IllegalArgumentException(
                "page size must be 1..100"
            );
        }
        return requested;
    }
}
```

In real applications, allowlist sort directions, filter fields, `$in` element counts, maximum date spans, page numbers, group cardinality, and aggregation complexity. Never accept a client-supplied JSON pipeline and execute it verbatim against MongoDB under a broadly privileged service account.

Essential safeguards:

- Take `tenantId` from the authenticated principal; never trust editable query params or client tokens.
- Never return `customer.email`, `internalNotes`, or sensitive fields in public projections.
- Disallow sorting/filtering on unauthorized or unindexed fields in high-traffic APIs.
- Bound page sizes and offset depths; enforce query deadlines and timeouts.
- Version cursors, expire them, sign them for integrity, and bind them to filter/tenant/sort.
- Avoid logging raw queries containing PII/secrets or emitting high-cardinality metric labels.
- Enforce authorization on aggregated statistics; aggregation does not preclude leaking info through tiny groups.

### 19.1. Empty Results Are Not Database Errors

When a query matches no documents, a repository returns `Page.empty()`, an empty `Slice`, or an empty list per contract. That is a **successful execution with no data**.

If MongoDB returns a timeout, server selection error, authorization failure, BSON mapping error, or pipeline error, **never** convert the exception into an empty list:

```java
// Anti-pattern:
try {
    return repository.findByTenantIdAndStatus(
        tenantId, status, pageable
    );
} catch (Exception ex) {
    return Page.empty(pageable); // Masks real failure.
}
```

Spring Data translates data-layer exceptions, yet adapters/services still need to distinguish retryable faults, invalid input, schema errors, and infrastructure failures with proper deadlines and circuit breakers. Never infinitely retry massive scan aggregations on transient failures.

## 20. Testing Across Three Layers: Projection, Aggregation, and Pagination

Unit tests alone easily miss discrepancies between Java queries and real MongoDB pipelines. Run **integration tests** against a test MongoDB with nested fields, arrays, numeric types, and multiple tenants.

### 20.1. Functional Test Matrix

| ID | Data / Condition | Assertion Required |
| --- | --- | --- |
| P1 | Order with email/internal notes | Public projection omits disallowed fields |
| P2 | Closed interface projection | Getters match expected fields, including ID and sort keys |
| P3 | DTO record projection | Constructor maps BSON Date, Decimal128, and null policy |
| P4 | SpEL open projection | Label values accurate; not assumed pushed down to server |
| P5 | Dynamic projection | Only server-allowed types; tenant filter enforced |
| A1 | Group by status within one tenant | `orderCount` counts orders accurately |
| A2 | Group revenue with two currencies | Does not add VND and USD directly |
| A3 | `$unwind` order with multiple lines of same SKU | Line quantities/totals by SKU accurate; order count not inflated |
| A4 | `$elemMatch` SKU + quantity | Does not match conditions split across two lines |
| A5 | `$filter` in aggregation | Returns all matching lines, not only the first |
| A6 | `@Aggregation` and `Pageable` | Paginates **post-group**, sorts on output fields, no Page return |
| A7 | Group + `$facet` with count | `totalGroups` counts groups, not raw documents |
| PG1 | `Page` page 0 and 1 | 0-based paging accurate, total/count scoped to tenant |
| PG2 | `Slice` at end of list | `hasNext` false, no totalElements required |
| PG3 | Two orders sharing `createdAt` | ID tie-breaker prevents lost items during keyset scroll |
| PG4 | Keyset projection missing sort field | Test catches extraction failure or invalid design |
| PG5 | Null/missing sort key | Migration/exclusion policy handles without breaking cursor |
| PG6 | Cursor with altered filter or tenant | Rejected, no cross-tenant access |
| PG7 | Insert/delete between pages | Matches live-list policy, does not claim false snapshot |
| E1 | Query timeout/mapper error | Never returns empty page as success |
| E2 | Read partial entity then update | Does not erase unloaded fields |
| I1 | `explain` with compound index and large dataset | Inspect keys/docs examined, sort stages, and latency |

### 20.2. Minimal Dataset for Testing Keyset Pagination

```text
tenant SHOP-A, status PAID:
  (10:05, ORD-005)
  (10:04, ORD-004)
  (10:04, ORD-003)
  (10:03, ORD-002)
  (10:02, ORD-001)

Window size = 2:
  Window 1: ORD-005, ORD-004
  Window 2: ORD-003, ORD-002
  Window 3: ORD-001
```

If a cursor stored only `lastCreatedAt=10:04` and filtered `createdAt < 10:04`, `ORD-003` would be skipped. Framework keyset relies on ID tie-breaking; custom seek queries must express conditions over the **composite key pair**.

### 20.3. Integration Testing Instead of Mocking Everything

Mocking `MongoTemplate.aggregate(...)` checks which method the service called, yet cannot verify:

- Whether pipeline stages are ordered properly on MongoDB.
- Whether `@Aggregation` binds parameters accurately.
- Whether DTO projections map `_id`/aliases/Decimal128 properly.
- Whether `$unwind` handles empty arrays as expected.
- Whether compound multikey indexes can be created with the real schema.
- Whether sorting and keyset pagination avoid skipping tied timestamps.

Run against a test MongoDB matching the deployment version—using `@DataMongoTest` in Spring Boot where configured, or approved test containers/instances. Never point tests at production databases. For benchmarks, use representative volumes; small-dataset tests verify correctness, not production performance.

## 21. A Controlled Optimization Rollout Plan

Proceed step-by-step instead of blindly optimizing:

1. **Lock down the API contract**: what data does the screen need, is total count required, which fields sort, how stale can data be.
2. **Define schema, BSON types, and sensitive fields**: entity mapping, aliases, null/missing policies.
3. **Choose read projections**: closed interfaces/DTOs for lists; avoid full entities when unneeded.
4. **Assess aggregation needs**: are sums/groups/array transforms needed; verify output unit.
5. **Choose pagination**: Page when total is essential, Slice for shallow pages, keyset Window for deep stable traversal.
6. **Design candidate indexes**: equality filters → range/sort → array fields, checking multikey constraints.
7. **Inspect query plans and measure load**: explain, keys/docs examined, p95/p99, count costs.
8. **Harden inputs**: tenant from principal, filter/sort allowlists, limit/offset/deadline caps, signed cursors.
9. **Test correctness**: multi-line arrays, multi-currency sums, tied timestamps, null sort keys, legacy schemas.
10. **Test operations**: replication lag, timeouts, concurrent writes, mid-pagination mutations, error recovery.

The exit criterion is not "used all three APIs `projection`, `aggregation`, `pagination`", but **"queries return accurate results within SLOs and are verifiable"**.

## 22. Practical Exercise: From Order List Screen to Per-Tenant Dashboard

An order management system has:

- Collection `orders` with `tenantId`, `customer`, `items`, `createdAt`, `status`, `totalAmount`, `currency`, `version`.
- A staff list page with infinite scroll by default, 20 newest orders per load.
- An admin page filtering by status, showing total order count, and jumping to specific page numbers.
- A dashboard summarizing order counts and total revenue by status and currency.
- A warehouse screen finding orders with **a single line** of SKU `BOOK-02` having quantity 3 or higher.
- A batch job scanning large numbers of orders by creation date for reconciliation.

**Tasks:**

1. Design `OrderDocument` with Java/BSON types and valid mapping; document how Decimal128, Instant, and missing fields are read.
2. Write closed projection `OrderHeaderView` or record `OrderListRow` containing only strictly needed fields.
3. Explain why an open projection with SpEL is not a solution for computing revenue totals in the database.
4. Create `Page<OrderHeaderView>` and `Slice<OrderHeaderView>` repositories in separate interfaces; explain count cost.
5. Create `Window<OrderHeaderView>` using keyset scrolling sorted by `createdAt`, ID; specify how to protect the cursor over HTTP APIs.
6. Write a `MongoTemplate` aggregation `match → group(status,currency) → project → sort`; verify results via MongoDB Shell.
7. Write an `@Aggregation` returning simple group results; explain limits around `Page<T>` and `Pageable` placement.
8. Write a query using `$elemMatch` for same-element SKU/quantity; use `$filter` if the API needs all matching lines.
9. Propose at least two indexes, check multikey constraints, and compare using `explain("executionStats")`.
10. Design 10 test cases covering tenant isolation, currency, two-line arrays, group totals, tied timestamps, counts, null sort keys, query timeouts, and data drift.

**Passing criteria:** the solution cleanly separates **data shape** (projection), **data computation** (aggregation), and **traversal strategy** (pagination). Sums/counts must match post-`$group` units; cursors must rely on non-null sort keys with ID tie-breaking and protection against tampering or tenant switching.

## 23. Checklist and References

Before releasing a Spring Data MongoDB API:

1. **Right result unit:** document, array line, summary group, or read model?
2. **Minimal projection:** omit email/internal notes when UI doesn't need them; never `save` partial entities.
3. **Right projection type:** closed interface/DTO/dynamic vs. open SpEL, understanding mapping costs.
4. **Proper aggregation stage order:** never `$limit` before `$group` when summarizing the whole set.
5. **Count matches paginated unit:** order count differs from group count or post-unwind line count.
6. **Justified Page/Slice/Window choice:** use Page only when total is truly needed; measure deep offsets.
7. **Complete sort and safe keyset:** non-null sort keys, ID included in projection, invariant filters.
8. **Indexes support queries:** filter/sort, compound multikey, no parallel-array violations.
9. **Verified with explain and benchmarks:** docs/keys examined, count and aggregation costs, p95/p99.
10. **Valid tenant/scope:** queries and tokens cannot access unauthorized data.
11. **Consistency documented:** can mid-pagination writes cause duplicates/skips; is a snapshot required?
12. **Error handling never masks failures:** empty pages differ from timeouts, BSON mapping errors, and pipeline errors.
13. **Integration tests run on real test MongoDB:** queries, aliases, Decimal128, arrays, and indexes.
14. **Resource caps:** page size, deep offsets, deadlines, aggregation memory/disk, large arrays, response size.

Official documentation to consult per your active version:

- [Spring Data MongoDB — Repository Query Methods](https://docs.spring.io/spring-data/mongodb/reference/mongodb/repositories/query-methods.html): repository queries, aggregation, scrolling, fluent queries.
- [Spring Data — Projections](https://docs.spring.io/spring-data/mongodb/reference/repositories/projections.html): interface, DTO/record, dynamic, and open projections.
- [Spring Data MongoDB — Aggregation Framework](https://docs.spring.io/spring-data/mongodb/reference/mongodb/aggregation-framework.html): `Aggregation`, `MongoTemplate`, typed mapping, and stages.
- [Spring Data — Query Methods Details](https://docs.spring.io/spring-data/mongodb/reference/repositories/query-methods-details.html): `Page`, `Slice`, `Window`, `Pageable`, and pagination limits.
- [MongoDB — Aggregation Pipeline](https://www.mongodb.com/docs/manual/core/aggregation-pipeline/): stages and database behavior.
- [MongoDB — Explain Results](https://www.mongodb.com/docs/manual/reference/explain-results/): execution plans and statistics.

**Conclusion:** `Projection` returns only needed fields; `aggregation` transforms and computes on the right data unit; and `Page`, `Slice`, and `Window` let you choose traversal strategies aligned with UX needs and MongoDB behavior. Good Spring Data MongoDB design does not pick the most convenient API, but relies on **query semantics, indexes, count/skip costs, sort stability, and testability under concurrent mutations**.
