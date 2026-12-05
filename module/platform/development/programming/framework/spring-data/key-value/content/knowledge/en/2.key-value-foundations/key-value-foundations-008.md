# Model Limitations for Joins, Constraints, and Complex Queries

The key–value model fits well when the application knows the key to read or write and most operations center on a single record or a simply structured group of data. When business requirements call for joining multiple data types, enforcing cross-record constraints, or querying across many combined conditions, this model shifts additional responsibility onto the application and adapter.

In `SPRING_DATA_KEY_VALUE`, repositories and `KeyValueTemplate` provide unified data access via keyspaces, keys, and values. They do not automatically turn a key–value store into a relational database. Querying capabilities, indexing, atomicity, transactions, and durability depend on the actual `KeyValueAdapter` and backend. In particular, `MapKeyValueAdapter` stores data in memory and should not be treated as proof that another backend shares the same capabilities.

## 1. Why Are Joins Not a Native Key–Value Operation?

In a relational database, data is organized into tables and can be combined via foreign keys and `JOIN` operations. For example, an order can reference a customer via `customer_id`; a query can join orders with customers to return the customer name, address, and total amount.

In the key–value model, fundamental operations generally take the form:

```text
get(keyspace, key) -> value
put(keyspace, key, value)
delete(keyspace, key)
```

The backend is asked to locate a value by key. One keyspace does not implicitly have a foreign-key relationship with another keyspace, and the adapter does not inherently combine two sets of values under arbitrary conditions. When data across multiple keyspaces is needed, the application must usually read each part separately, store linking keys, or maintain a pre-built data structure.

For example, data may be stored across two keyspaces:

```text
customers
  C-100 -> { id: "C-100", name: "Linh" }

orders
  O-900 -> { id: "O-900", customerId: "C-100", total: 1250000 }
```

To display an order alongside the customer name, the application must fetch the order, read `customerId`, and then fetch the corresponding customer. That is a series of key-based lookups, not a relational join executed natively by the store.

## 2. Data Constraints Often Move to the Application Layer

A relational database management system can enforce constraints such as `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `NOT NULL`, and `CHECK`. These constraints protect data at the storage layer, even when multiple components write concurrently.

With a key–value store, certain guarantees may exist in a specific backend or adapter, yet you should not assume Spring Data KeyValue automatically provides full relational database constraint semantics.

| Requirement | Issue in the key–value model | How applications typically handle it |
|---|---|---|
| Unique ID | A key identifies a record within a keyspace, but uniqueness rules on non-ID properties do not arise automatically | Create secondary lookup keys, check before writing, and use atomic operations if supported by the backend |
| Valid references | `customerId` in an order may point to a non-existent customer | Verify the referenced record before writing and define deletion rules |
| Required fields | Values may omit fields if the application does not check them | Validate in the domain/service layer and check data on read if needed |
| Cross-field conditions | Rules such as `quantity > 0` or `startDate <= endDate` are not automatically enforced by the key–value abstraction | Place rules in the domain model/service; test every write path |
| Cross-record integrity | Updating one key and a related key may not fall inside the same transaction | Design update ordering, compensation mechanisms, or use a backend with appropriate transaction support |

For instance, `@Id` helps Spring Data recognize an entity's identifier property. It does not mean every other property has a unique constraint, nor that `customerId` becomes a backend-enforced foreign key.

### Checking References Before Saving

A service can verify that a customer exists before creating an order:

```java
import java.math.BigDecimal;
import java.util.UUID;

public Order createOrder(String customerId, BigDecimal total) {
    Customer customer = customerRepository.findById(customerId)
            .orElseThrow(() -> new IllegalArgumentException(
                    "Customer does not exist: " + customerId));

    Order order = new Order(UUID.randomUUID().toString(),
            customer.getId(), total);

    return orderRepository.save(order);
}
```

This check clarifies the business rule, yet if another process deletes the customer right after the check step, the reference can still become invalid. Eliminating that race window requires appropriate atomicity guarantees from the backend, a carefully designed synchronization flow, or a different data model.

## 3. Complex Queries Must Be Evaluated Against Adapter Capabilities

A repository can declare derived query methods such as `findByStatus` or `findByCustomerId`. However, Spring Data's ability to parse the method name does not mean the backend has an index or can execute that query efficiently.

When evaluating a query, separate three questions:

1. **Can the API express the condition?** Can the repository/query abstraction construct the corresponding query request?
2. **Can the adapter execute the condition?** Does the adapter support the needed predicate types, comparisons, sorting, or pagination?
3. **At what cost does the backend execute it?** Is there a suitable index, or must it scan the entire keyspace and pull many values into the application?

For example, a method finding orders by customer and status can be written as:

```java
List<Order> findByCustomerIdAndStatus(
        String customerId,
        OrderStatus status
);
```

This expresses the requirement at the repository layer. Actual support and performance depend on the query engine and adapter. If the backend has no index for `customerId` or `status`, searching may have to scan many values. If the adapter does not support that combination of conditions, the query approach or data structure must change.

The following requirements typically need careful inspection:

- Multiple conditions combined with `AND`/`OR`, negation, and conditions on nested fields.
- Range comparisons, string matching, fuzzy search, or full-text search.
- Multi-field sorting and pagination over large result sets.
- Grouping, group counts, aggregations, statistics, and analytical queries.
- Combining data from multiple keyspaces or multiple storage sources.

Do not design a repository API first and assume the backend will run every query like SQL. Inspect the query capabilities provided by the adapter and measure costs on data close to real scale.

## 4. Modeling Approaches When Related Data Is Needed

There is no single way to handle relationships in key–value stores. The choice depends on read/write frequency, data size, consistency requirements, and primary query patterns.

### Storing References Between Entities

Orders store `customerId`, while customers are stored in their own keyspace. When customer details are needed, the application reads the order and then reads the customer.

```java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;

public class Order {

    @Id
    private String id;

    private String customerId;
    private BigDecimal total;
    private OrderStatus status;
}
```

The advantage is avoiding duplicating full customer details into every order. Customer information is updated in one place. In return, screens needing combined data must perform multiple reads and handle invalid references.

### Embedding Required Data Snapshots

If an order history screen always needs the customer's name and address at purchase time, the order can store a snapshot of those fields:

```java
public class OrderCustomerSnapshot {
    private String customerId;
    private String displayName;
    private String shippingAddress;
}
```

The order can contain `OrderCustomerSnapshot` alongside its fields. This reduces read counts and preserves information as it stood at the time of the transaction. However, when customer details change, the snapshot does not update automatically. This is intentional if the domain requires history; if current data is needed, a synchronization process is required.

### Maintaining Secondary Lookup Keys or ID Lists

If finding orders by customer is needed frequently, a secondary structure can be maintained:

```text
orders
  O-900 -> { id: "O-900", customerId: "C-100", ... }

orders-by-customer
  C-100 -> ["O-900", "O-901", "O-915"]
```

When creating or deleting an order, the application updates both the order key and the ID list. Reading the per-customer list is faster and more direct if the adapter/backend supports the required operations. However, the secondary structure is extra maintained data: if one write succeeds while the other fails, the list can drift out of sync with the `orders` keyspace.

### Building Projections for Queries

If a screen frequently needs to combine multiple pieces of data, a pre-aggregated value such as `customer-order-summary` can be created. Business update flows maintain that projection whenever orders or customers change.

This approach shifts cost from read time to write time. Read queries become simpler, yet the projection may lag or need rebuilding when calculation rules change. Clearly define the canonical source of truth, duplicate-event handling, update ordering, and repair procedures for inconsistent data.

## 5. Trade-Offs Among References, Embedding, and Secondary Data

| Strategy | Suitable when | Costs and risks |
|---|---|---|
| ID reference | Related data updates independently; duplication must be avoided | Multiple reads; references can become orphaned |
| Embedded snapshot | Read patterns frequently need related data; snapshots are acceptable | Data duplication; can become stale relative to source |
| Secondary lookup key | Fast lookup by a non-ID property is needed | Must synchronize multiple keys; data can drift |
| Projection / materialized view | A complex query pattern is executed frequently | Maintenance overhead, lag, and need for rebuild mechanisms |
| Read and combine in application | Few related records and small scale | Multiple access round-trips; prone to N+1 and higher latency |

A useful rule is to design values and keyspaces around known primary access patterns. If every requirement demands scanning multiple keyspaces, combining arbitrary filters, and aggregating data ad hoc, the model may be forced to do work better suited to a dedicated query-oriented DBMS.

## 6. Cost of Combining Data at the Application Layer

Suppose a page displays 50 orders and the customer name for each order. The straightforward way is to read 50 orders and then call `findById` for each customer. If multiple orders belong to the same customer, the application can avoid redundant reads by collecting unique IDs first.

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

List<Order> orders = orderRepository.findRecentOrders();

Set<String> customerIds = orders.stream()
        .map(Order::getCustomerId)
        .collect(Collectors.toSet());

Map<String, Customer> customersById = new HashMap<>();
for (String customerId : customerIds) {
    customerRepository.findById(customerId)
            .ifPresent(customer -> customersById.put(
                    customerId, customer));
}
```

The example illustrates deduplicating IDs so the same customer is not loaded repeatedly. It still performs one read per unique ID. At larger scale, network latency, backend call counts, and memory used to hold results can become problematic. A batch-read API by ID set or an appropriate projection can reduce costs if supported by the adapter.

When combining data in the application, pay attention to:

- Bounds on how many records are read per request and value sizes.
- Backend call counts, cumulative latency, and connection limits.
- Related records being deleted or modified while reads are in progress.
- Whether pagination remains stable while data changes.
- Partial-failure handling when some reads succeed and others fail.

## 7. Consistency When Updating Multiple Keys

A business operation may have to update multiple values. For example, creating an order simultaneously requires:

1. Writing the order into the `orders` keyspace.
2. Adding the order ID to `orders-by-customer`.
3. Updating the customer's total order count in a projection.

If the backend supports atomic transactions spanning these operations and the adapter exposes that capability, an appropriate transaction mechanism can be used. Otherwise, the application must accept and manage intermediate states.

A workflow can write the canonical source of truth first and then update secondary data via events or background jobs. When secondary updates fail, the system needs safe retries, idempotency against duplicate processing, and reconciliation to rebuild secondary data. This is a design responsibility of the application and backend; `KeyValueTemplate` does not automatically guarantee atomicity across multiple keyspaces for all adapters.

Questions to answer before choosing a model:

- Which keys must change together for the business operation to count as successful?
- Does the backend support the required transactions or compare-and-set/conditional writes?
- If the process stops between two writes, how is the leftover state detected and recovered?
- Can the operation be re-run without creating duplicate data or corrupting totals?
- Is there an authoritative data source to rebuild secondary indexes and projections?

## 8. When Should You Choose a Different Model?

Key–value is a sound choice when access is primarily by key, value structures are relatively stable, and primary read patterns are predictable. Consider another technology or a polyglot persistence architecture when business logic depends heavily on:

- Frequent dynamic joins across datasets.
- Referential and uniqueness constraints that must be enforced at the storage layer.
- Ad hoc queries with many filters, sorting, and pagination.
- Reporting requiring `GROUP BY`, aggregations, or multi-dimensional analytics.
- Multi-record transactions with strict atomicity and isolation requirements.
- Full-text search, geospatial search, or specialized graph queries.

For example, a relational database fits when business logic needs joins and cross-table constraints; a search engine fits text search and ranking; an analytical store fits aggregate queries over massive datasets. You can use key–value for high-traffic ID lookups and another system for reporting, provided the authoritative source and synchronization mechanism are clearly defined.

Not every complex requirement forces replacing the data store. If queries follow only a few stable patterns, secondary lookup keys or projections can solve them cleanly. Base the decision on the number of access patterns, data volume, consistency requirements, acceptable latency, and operational cost.

## 9. Pre-Design Evaluation Checklist

| Question | If the answer is "yes" |
|---|---|
| Do multiple keyspaces need to be combined in arbitrary queries? | Consider application-side joins, projections, or another query-capable DBMS |
| Must unique/foreign-key constraints be enforced under concurrent writes across processes? | Verify whether the backend provides corresponding constraints/transactions; service-level checks alone may be insufficient |
| Are there multi-condition queries over large datasets? | Check index support, query support, and scan cost of the adapter/backend |
| Are stable sorting, pagination, or complex aggregations needed? | Verify API and backend support; consider query-oriented data structures |
| Must a multi-key business update never be left half-finished? | Require appropriate transactions or design consistent recovery workflows |
| Can secondary data be rebuilt from an authoritative source? | Build rebuild and reconciliation procedures before relying on indexes/projections |

## 10. Takeaways

- Key–value is optimized for key-based access and well-defined read/write patterns; joins and ad hoc queries are not default capabilities.
- `@Id` identifies an entity's key. Unique constraints, foreign keys, check constraints, and cross-key atomicity must be evaluated against the concrete backend.
- Repositories can express queries, but the adapter/backend determines which queries are supported and their execution cost.
- References, embedded snapshots, secondary lookup keys, and projections are ways to organize data for access patterns; each carries its own consistency cost.
- When using `MapKeyValueAdapter`, data resides in process memory. Do not extrapolate transaction, indexing, durability, or scalability capabilities of another backend from this adapter.
- If business needs frequently demand dynamic joins, strong constraints, and complex analytics, consider a more suitable storage system or a multi-store architecture.
