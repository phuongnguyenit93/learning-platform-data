# Defining Aggregate Boundaries and Data Access Patterns in Spring Data Couchbase

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish an **aggregate** in domain design from a **document** and **collection** in Couchbase.
2. Determine which data should be embedded, which should be referenced by ID, and which can be replicated into a read model.
3. Sketch a data model around primary read/write operations before choosing JSON structures, document keys, and indexes.
4. Map an aggregate using Spring Data Couchbase, choosing Key-Value (KV), repositories, or SQL++ for each requirement while anticipating consistency and write concurrency costs.

Context: **Spring Data Couchbase** provides document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries; Couchbase organizes data by bucket/scope/collection and supports CAS, TTL, transactions, and reactive APIs. This lesson focuses on **data boundary** and **access pattern** decisions; the capabilities mentioned above are the tools for implementing those decisions.

## 1. Start from Business Invariants, Not from Tables

In Domain-Driven Design (DDD), an **aggregate** is a cluster of objects modified through an **aggregate root** to protect conditions that must always hold true (*invariants*). For example:

- An order has order lines, quantities, and a total amount. When adding an order line, the total amount must be recalculated to match those exact lines.
- A product in the catalog has its own current price and display name; updating a product's price must not alter the locked-in price of past orders.
- Inventory has its own reservation rules and write concurrency. The entire inventory of a product should not be treated as an internal component of a single order.

A Couchbase **JSON document** is a storage unit with its own key; a mutation on a single document is atomic. Therefore, mapping a small aggregate whose child data changes together into one document often helps preserve invariants in a single write. However, an **aggregate is a domain concept**, whereas a document is a technical unit: you must not assume that every object relationship must be embedded, or that every collection is an aggregate.

~~~mermaid
flowchart LR
    C["Customer\nseparate aggregate"] -->|"customerId"| O["Order\naggregate root"]
    O --> I["OrderLine[]\nembedded in Order"]
    I -.->|"sku; price and name at purchase time"| P["Product\nseparate aggregate"]
    O -.->|"stock reservation request"| S["Inventory\nseparate aggregate"]
~~~

**Priority principle:** data that must remain consistent **within the same business operation** is a good candidate to share an aggregate; objects with independent lifecycles, modification permissions, or write contention levels should usually be separated.

## 2. Map Access Patterns Before Designing Documents

Derive questions from actual APIs, background jobs, and reports. For example, in an e-commerce system:

| Operation | Access Condition | Expected Frequency | Consistency Requirement | Suitable Access Method |
| --- | --- | --- | --- | --- |
| View order details | Exact `orderId` known | High | See saved order data | KV by ID via repository |
| Add line to draft order | `orderId` known | Medium | Total amount and line list must stay in sync | Read–modify–write a single document, check CAS |
| List customer's orders | Filter `customerId`, sort by time | High | Freshness depends on screen | SQL++ via repository/query + secondary index |
| View current product price | `sku` known | High | Follow product document | KV by product ID |
| Reserve stock on checkout | Involves order and inventory | Medium, with contention | Cannot oversell inventory | Coordinated design across aggregates |
| Revenue reporting | Scan/filter many orders over time | Batch | Controlled delay acceptable | Query/projection or dedicated read model |

The table above uses **illustrative assumptions**, not production measurements. For a real system, add metrics such as QPS, p95 latency, document size, maximum array elements, data growth rate, number of concurrent writers modifying one key, pagination needs, and acceptable staleness.

Three questions must be answered for **every** flow:

1. **Reads:** retrieving by known key, by filter condition, or traversing relationships? Does it need the full document or only a few fields?
2. **Writes:** which fields must be updated atomically? Who writes to the same document concurrently? Are there cross-aggregate operations?
3. **Growth:** is the number of child elements clearly bounded? How long does the data live, and does it need to be queried independently?

KV access by ID typically has a direct path and requires no secondary index. Querying by non-ID attributes uses SQL++/indexes and has different indexing, execution, and freshness costs than KV. Spring Data Couchbase also distinguishes these two paths: single-document operations with a known ID use KV by default; many other operations are implemented using SQL++ queries.

## 3. Rules for Choosing Embed, Reference, and Read Model

| Option | Suitable When | Benefits | Costs/Risks |
| --- | --- | --- | --- |
| **Embed** child values in root document | Child shares lifecycle, usually read/written together, bounded size | Single fetch/persist; atomic document mutation | Document bloat; multiple writers hitting one CAS; data duplication if shared objects are embedded |
| **Reference by ID** to separate document | Object has independent identity/lifecycle, used by many aggregates or updated independently | Avoids duplicating source data; reduces write contention on root document | Extra key reads or queries; cross-document consistency needs separate mechanisms |
| **Snapshot/denormalization** | Data must reflect a point-in-time business state or serve very frequent read queries | Fast reads, fewer joins; preserves accurate history | Must define the source of truth and how to sync when the source changes |
| **Separate read model / projection** | Reporting, dashboards, and search differ significantly from write operations | Optimizes indexes and read structures, avoids bloating aggregates | Update latency, pipeline operations, and event replay handling |

**How to evaluate boundaries:**

- If a change must keep multiple fields consistent immediately, consider keeping them in the **same aggregate**.
- If an entity continues to live and be updated independently when the parent does not exist, consider a **separate aggregate**.
- If an array can grow without bound (comments, tracking events, page views), **do not embed it all** in the parent document.
- If multiple processes frequently write to different parts of a single document, evaluate **hot document/CAS conflict** before embedding.
- If an object is only read as a historical snapshot (product name and price at purchase time), you can **embed a snapshot**, while clearly documenting the source of truth for the current price.
- If repeated searching on child data is required, consider an array index or read model; **do not split an aggregate just to query a field** when invariants still require atomic writes.

**The balance point:** embedding too little causes many read round-trips and coordination overhead; embedding too much increases document size, contention, and update costs. Choose based on **invariants + lifecycle + workload**, not on how many nesting levels JSON allows.

## 4. Sample Design: Orders, Products, and Inventory

Suppose orders are stored in bucket **shop**, scope **sales**, collection **orders**; catalog and inventory live in other appropriate collections. Organizing buckets/scopes/collections is a deployment and authorization decision; it **does not automatically establish aggregate boundaries**.

A document with Couchbase key `order::2026::00125`:

~~~json
{
  "customerId": "customer::u18",
  "createdAt": "2026-11-23T09:15:00Z",
  "status": "CONFIRMED",
  "items": [
    {
      "sku": "product::coffee250",
      "productNameAtPurchase": "Coffee 250 g",
      "unitPriceAtPurchase": 120000,
      "quantity": 2
    },
    {
      "sku": "product::cup01",
      "productNameAtPurchase": "Ceramic Mug",
      "unitPriceAtPurchase": 90000,
      "quantity": 1
    }
  ],
  "totalAmount": 330000
}
~~~

An independent product document might use key `product::coffee250` and store the **current** name/price. Another inventory document manages available/reserved quantities. Order lines store a **snapshot** of the name and unit price at order confirmation time so history does not change when the catalog updates. In practice, you should specify the currency unit (e.g., VND) and handle discounts, taxes, and rounding within the same total calculation rules.

**Note on keys:** a key like `order::2026::00125` is a Couchbase **document key**; it does not require an `id` field inside the JSON. Spring Data maps the key via `@Id`; prefixed naming helps with observability and logical routing, but does not replace scopes/collections or business constraints.

### Proposed Boundaries

**Order** is the aggregate root; **OrderLine** is a value object inside Order. Operations to add/remove lines, finalize status, and recalculate totals are defined through Order. **Customer**, **Product**, and **Inventory** remain separate aggregates; Order only stores IDs or necessary snapshots.

When confirming an order requires deducting inventory, that rule crosses **two aggregates**. You need an explicit choice: a multi-document transaction if committing together is mandatory, or stock reservation plus compensating events if a multi-step workflow is acceptable. You should not assume calling two `repository.save(...)` operations forms an atomic transaction.

## 5. Mapping Aggregates with Spring Data Couchbase

The example below illustrates the structure (omitting getters and unrelated state-management APIs):

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class Order {
    @Id
    private String id;                 // Couchbase document key

    @Version
    private Long version;              // CAS managed by Spring Data

    @Field
    private String customerId;

    @Field
    private Instant createdAt;

    @Field
    private String status = "DRAFT";

    @Field
    private List<OrderLine> items = new ArrayList<>();

    @Field
    private BigDecimal totalAmount = BigDecimal.ZERO;

    protected Order() {}              // for data mapping mechanism

    public Order(String id, String customerId, Instant createdAt) {
        this.id = id;
        this.customerId = customerId;
        this.createdAt = createdAt;
    }

    public void addLine(OrderLine line) {
        if (!"DRAFT".equals(status)) {
            throw new IllegalStateException("Only draft orders can be modified");
        }
        if (line == null || line.quantity() <= 0
                || line.unitPriceAtPurchase().signum() < 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
        items.add(line);
        totalAmount = totalAmount.add(
            line.unitPriceAtPurchase()
                .multiply(BigDecimal.valueOf(line.quantity()))
        );
    }

    // Getters and state transition methods omitted.
}

public record OrderLine(
    String sku,
    String productNameAtPurchase,
    BigDecimal unitPriceAtPurchase,
    int quantity
) {}
~~~

**Design decisions explained:**

- `@Document` marks the root class stored as a document; `@Id` maps the key.
- **OrderLine has no independent repository or ID** in this design: it is stored as a nested value inside Order.
- `@Version Long` holds the CAS value for optimistic locking; **do not increment/modify version manually** like a normal counter.
- Business methods must protect invariants. Production code also needs null checks, SKU validation, duplicate line handling, currency handling, post-discount totals, and controlled state transitions.
- The example uses a Java record for child values; if your project uses a different Java version/mapping setup, choose a POJO with an appropriate constructor. The scope/collection configuration of the repository or template must point to the correct location storing Order.

A repository illustrating two access styles:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository extends CouchbaseRepository<Order, String> {
    // Find by ID: inherits findById(...), uses KV when key is known.
    // Find by customerId: derives a query, requires a corresponding index.
    List<Order> findByCustomerIdOrderByCreatedAtDesc(String customerId);
}
~~~

Flow for modifying an aggregate:

~~~java
public void addOrderLine(String orderId, OrderLine line) {
    Order order = orderRepository.findById(orderId)
        .orElseThrow(() -> new IllegalArgumentException("Order not found"));
    order.addLine(line);
    orderRepository.save(order);
}
~~~

If two requests read the same version and then both write, the stale version can cause `OptimisticLockingFailureException`. Handle this by **re-reading, re-evaluating business rules, and retrying the entire cycle** with an appropriate retry limit, or returning a conflict error to the client. Do not simply call `save` again on the stale object; any external side effects must avoid being duplicated during retries.

### When to Use CouchbaseTemplate?

Repositories are suitable for common aggregate operations and simple query methods. Use **CouchbaseTemplate** when you need explicit control over advanced queries/writes, sub-document mutations, or complex operation building; still maintain the rule of modifying aggregates only through domain/business services. Choose the reactive API when the entire processing path and concurrent load benefit from non-blocking I/O; reactive does not change aggregate boundaries or consistency guarantees.

## 6. Designing Queries and Indexes Around Read Patterns

**Read by ID:**

~~~java
Order order = orderRepository.findById("order::2026::00125")
    .orElseThrow();
~~~

This is a KV access; no secondary index on `customerId` is needed to read a document whose key is already known.

**Customer order list over time:** assuming direct querying on collection `shop.sales.orders` configured in an illustrative environment:

~~~sql
CREATE INDEX ix_orders_customer_created
ON `shop`.`sales`.`orders`(customerId, createdAt DESC);

SELECT META(o).id AS orderId,
       o.createdAt,
       o.status,
       o.totalAmount
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

- **The index starts with the filter field** `customerId`, followed by `createdAt` for sorting. This is a starting point to measure and tune, not a claim that it is always optimal.
- The query above is only a **projection for reading a list**. If mapping results into full `Order` entities via Spring Data, you must use the appropriate SELECT/mapping form, including metadata and class discriminator conditions when needed. Inspect the actual SQL++ generated by repositories, especially when Spring Data adds `_class` filters.
- Check `EXPLAIN` and measure latency/document fetch count before finalizing an index. Indexes add memory/storage costs and impact write throughput.
- For large lists, use keyset pagination with stable continuation keys (e.g., `createdAt` plus ID as a tie-breaker), avoid deep `OFFSET`, and avoid returning the entire `Order` when the UI only needs a summary.
- If queries filter deeply inside the **items** array, SQL++ has `ANY ... SATISFIES ... END` syntax and Couchbase supports **array indexes**. Only create this type of index when access patterns truly require it; do not build every possible index.

**Data freshness:** indexes serving SQL++ may be updated asynchronously relative to KV. A list queried immediately after a write might not reflect the result under the default scan consistency level. For flows needing immediate read-after-write, consider KV reads by ID or configuring an appropriate **scan consistency** for the query; higher consistency levels may increase latency. Verify via measurements under real workloads.

## 7. Aggregate Boundaries Determine Consistency Strategies

| Scenario | Reasonable Approach | Notes |
| --- | --- | --- |
| Modify `items` and `totalAmount` of the same Order | Single document mutation, `@Version`/CAS with multiple writers | Invariants inside Order are preserved within one version |
| Two processes modify Order concurrently | Optimistic locking + conflict handling | Retries must re-read and avoid repeating payments/notifications |
| Finalize Order while reserving Inventory | Multi-document transaction **if strict atomicity is required** | Must configure and evaluate overhead/contention risk |
| Place order with asynchronous stock reservation | Reservation + pending status + idempotency/compensation | Must model intermediate states and compensation rules |
| Update revenue read model | Event/projection that may lag | Attach update timestamps and a replay procedure for errors |

Couchbase supports ACID transactions across multiple documents, even across different collections/buckets. In Spring Data Couchbase, supported template/repository operations can participate in a transaction when `CouchbaseTransactionManager` and `@Transactional` are configured properly; Spring Data documentation requires entities participating in transactions to have a `@Version Long` field. **Transactions do not replace aggregate design:** the more documents that must coordinate, the higher the overhead and contention scope.

TTL is useful for temporary documents (e.g., expiring reservation requests) when the data lifecycle permits deletion; do not enable TTL on the entire Order history just because carts or reservations expire. CAS and TTL are storage attributes/operations; business invariants must still be expressed in code.

## 8. Design Smells to Review

1. **Embedding full history:** a `Customer` containing an array of hundreds of thousands of `Order`s or a `Product` containing all `Review`s. Unbounded arrays make every read/write progressively heavier. Separate `Order`/`Review` into standalone documents and query via indexes.
2. **Storing full Product details in every Order and trying to keep them synced:** historical prices get altered against business rules, and fan-out updates are extremely expensive. Only store a snapshot of the fields needed at purchase time.
3. **Splitting OrderLine into independent documents even though it always updates with the total amount:** turns a simple operation into multiple reads/writes and a consistency problem. Embedding bounded order lines is usually more sensible.
4. **Using one Order as the target of continuous updates from every workflow:** payments, shipments, tracking, and audits writing together cause CAS conflicts. Distinguish core Order state from entities/states with independent lifecycles; keep only necessary summary data in Order if appropriate.
5. **Using a query to look up a known ID:** adds index overhead and update latency risks. Choose KV when you already have the key.
6. **Adding indexes on every JSON field:** increases write costs without guaranteeing query improvements. Only design around filter/sort patterns and confirm with `EXPLAIN`.
7. **Assuming ID references act as foreign keys:** Couchbase does not automatically enforce foreign-key constraints across documents like relational databases. The application must manage referential validity and corresponding delete/update strategies.

## 9. Practice Workflow and Self-Check Questions

When receiving a new data requirement, proceed in order:

1. Write **3–5 business invariants** and identify which operations must be atomic.
2. List **5–10 real read/write patterns**, specifying access keys, filters, sorting, record counts, SLA, frequency, and write contention.
3. Group data sharing the same lifecycle and consistency rules into aggregates, marking the roots.
4. Choose **embed/reference/snapshot/read model** for each relationship, setting clear growth bounds.
5. Define document keys, appropriate collections, `@Id`, `@Version`, repositories, and KV/SQL++ paths.
6. Design indexes for critical queries, inspect `EXPLAIN`, and measure p95, read counts, document sizes, and CAS conflict rates.
7. Rehearse failure cases: two requests adding lines concurrently, changing Product price after purchase, out-of-stock during order confirmation, lagging read models, and sudden child data growth.

**Exercise:** A marketplace has Product (current price), Order (max 50 lines), Review (potentially millions of reviews), and Inventory (continuously updated). Propose where to store the order line list, purchase price, reviews, and stock count.

**Reference answer:** order lines are embedded in Order because they share the same lifecycle and have a bounded size; purchase price is stored as a snapshot in `OrderLine`; Review is a separate document linked by `productId` and queried via an index/read model; Inventory is a separate aggregate, coordinated with Order via transactions or reservations depending on atomicity requirements. If in practice orders exceed the bound or multiple writers modify the same Order concurrently, re-evaluate the design based on workload.

## Official References

- [Couchbase — The Couchbase Data Model](https://docs.couchbase.com/server/current/learn/data/document-data-model.html): weighing embed vs. reference based on read/write patterns.
- [Couchbase — Key-Value Operations](https://docs.couchbase.com/server/current/guides/kv-operations.html): reading/writing documents when the key is known.
- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Id`, mapping, and CAS.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): KV and query derivation.
- [Spring Data Couchbase — Transactions](https://docs.spring.io/spring-data/couchbase/reference/couchbase/transactions.html): multi-document transactions in Spring.
- [Couchbase — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): indexes for SQL++.
