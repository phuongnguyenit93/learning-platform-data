# Distinguishing Business Write Models from Reporting Read Models

In a Neo4j-backed application, the same data often serves two very different workloads. The **business write** path must protect domain rules, persist authoritative state, and update related relationships consistently. The **reporting read** path typically needs to aggregate many records, group by time or category, and return the exact metrics a screen or analytics system requires.

Trying to force a single structure to serve both goals can make the model hard to update or make reporting queries expensive. A helpful approach is distinguishing the **write model** from the **read model**. This mindset is common in CQRS, though it does not require full CQRS or splitting into two databases. With Spring Data Neo4j, we can keep authoritative business data in one canonical graph, use repositories/services for writes, and build dedicated queries or projections for read needs.

## 1. Two models solving two goals

The **write model** describes how the application creates and mutates business state. It is the authoritative source of truth for decisions such as which customer owns an order, which products are in the order, purchased quantities, price at purchase time, and payment status.

The **read model** describes data in a shape convenient for one or more read queries. It can be a query result mapped to a DTO, a projection returning selected fields, or a precomputed graph structure serving frequent reports.

| Criterion | Write model | Read model |
|---|---|---|
| Goal | Execute business commands and preserve domain rules | Answer read queries quickly, clearly, and in the right shape |
| Design question | Which entities and relationships must be stored to update state accurately? | Which data must the report group, filter, aggregate, and display? |
| Data | Authoritative business data, along with required events/states | Data selected, transformed, aggregated, or denormalized from the write model |
| How it changes | Through controlled business operations | Computed at query time or updated from changes in the write model |
| Common APIs | Services, repositories, `Neo4jTemplate` | `@Query`, projections, `Neo4jClient`, reporting Cypher queries |
| Priority | Correctness, consistency, and maintainability | Read performance, result shape, and analytical capability |

The two models are two purpose-driven ways of organizing data and operations. They can share a single Neo4j database, share the same set of nodes, or use a separately stored read model. The choice depends on read load, query complexity, update requirements, and how much data staleness the business accepts.

## 2. Designing the write model around business rules

Suppose a sales system needs to store customers, orders, products, and order line items. The write model might include:

- `Customer`: the customer placing the order.
- `Order`: the order, with an order number, creation timestamp, and status.
- `Product`: a product in the catalog.
- `PLACED_BY`: relationship connecting an order to its customer.
- `CONTAINS`: relationship connecting an order to a product, carrying quantity and unit price at purchase time.

Graph representation:

```text
(Order)-[:PLACED_BY]->(Customer)
(Order)-[:CONTAINS {quantity, unitPrice}]->(Product)
```

`quantity` and `unitPrice` are properties of the `CONTAINS` relationship because they describe a product line within a specific order. A `Product`'s current price may change, but `unitPrice` on the line item must retain the price applied at purchase time so historical revenue reports remain accurate.

Entity example with Spring Data Neo4j:

```java
@Node("Order")
public class PurchaseOrder {
    @Id
    @GeneratedValue
    private Long id;

    private String orderNumber;
    private String status;
    private Instant createdAt;

    @Relationship(type = "PLACED_BY", direction = Relationship.Direction.OUTGOING)
    private Customer customer;

    @Relationship(type = "CONTAINS", direction = Relationship.Direction.OUTGOING)
    private List<OrderLine> lines = new ArrayList<>();
}

@RelationshipProperties
public class OrderLine {
    @TargetNode
    private Product product;

    private int quantity;
    private BigDecimal unitPrice;
}
```

`Customer` and `Product` are also declared as node entities with `@Node` and appropriate identifier properties. This snippet focuses on illustrating order structure and relationship properties; a production application needs constructors, getters/setters, validation, and ID generation rules per its design.

The write model should store the information needed to execute business logic and reconstruct the facts that occurred. For instance, do not store only `totalAmount` if the application also needs per-product quantities, purchase-time prices, and which category each product belonged to. Conversely, do not add dozens of properties solely for one chart if they can be derived from business data.

### Rules when updating the write model

- Change order status through a business service that validates allowed state transitions.
- Preserve historically significant prices, quantities, and transaction details in line items or an appropriate snapshot.
- Use constraints and indexes for business keys that must be unique or are frequently looked up, such as `orderNumber` or `customerId`.
- Place changes that must succeed together inside a single Neo4j transaction.
- Never let a reporting flow mutate business data merely to make a displayed number convenient.

## 3. Reading reports directly from the write model

Not every system needs to store a separate read model. When data volume is moderate and reporting queries meet latency requirements, you can read directly from the business graph using Cypher.

For example, a monthly revenue report by product category:

```cypher
MATCH (o:Order)-[line:CONTAINS]->(p:Product)-[:IN_CATEGORY]->(c:Category)
WHERE o.status = 'PAID'
  AND date(o.createdAt) >= $fromDate
  AND date(o.createdAt) < $toDate
WITH date.truncate('month', date(o.createdAt)) AS month,
     c.categoryId AS categoryId,
     c.name AS categoryName,
     count(DISTINCT o) AS orderCount,
     sum(line.quantity) AS unitsSold,
     sum(line.quantity * line.unitPrice) AS grossRevenue
RETURN toString(month) AS yearMonth,
       categoryId,
       categoryName,
       orderCount,
       unitsSold,
       grossRevenue
ORDER BY month DESC, grossRevenue DESC
```

The query traverses from orders through `CONTAINS` to products and then to categories. It counts only paid orders within the requested date range. `sum(line.quantity * line.unitPrice)` computes revenue from each line item's values; `count(DISTINCT o)` counts distinct orders in each month-and-category group.

Parameters `$fromDate` and `$toDate` bound the reporting period. The upper bound is exclusive (`< $toDate`) so contiguous time windows can be chained cleanly without double-counting boundary dates. Agree on time zone and how transaction timestamps map to business dates before aggregating.

Direct reads offer several benefits:

- No need to synchronize a duplicate copy of reporting data.
- Results reflect the current state of the write model within the read transaction.
- Fewer operational moving parts and lower risk of divergence between source data and aggregated data.

However, the query may need to scan many orders, relationships, and line items each time a dashboard opens. When reports run continuously, cover long time spans, or the graph grows large, repeated aggregation can become a bottleneck. At that point, measure the query and consider a read projection.

## 4. Creating a read model for reporting

A materialized read model is data prepared in the exact shape that reports frequently require. For the example above, you can create a `MonthlyCategorySales` node for each month-and-category pair:

```text
(MonthlyCategorySales {
    yearMonth,
    categoryId,
    categoryName,
    orderCount,
    unitsSold,
    grossRevenue,
    updatedAt
})
```

This read model already aggregates orders into metrics by month and category. Dashboards can read the summary nodes directly instead of traversing every order and product line item.

Create a constraint to ensure each month-and-category pair has at most one summary node:

```cypher
CREATE CONSTRAINT monthly_category_sales_key IF NOT EXISTS
FOR (s:MonthlyCategorySales)
REQUIRE (s.yearMonth, s.categoryId) IS UNIQUE
```

Example updating an aggregate bucket after an order is paid:

```cypher
MERGE (s:MonthlyCategorySales {
    yearMonth: $yearMonth,
    categoryId: $categoryId
})
ON CREATE SET s.orderCount = 0,
              s.unitsSold = 0,
              s.grossRevenue = 0
SET s.orderCount = s.orderCount + $orderCountDelta,
    s.unitsSold = s.unitsSold + $unitsSoldDelta,
    s.grossRevenue = s.grossRevenue + $revenueDelta,
    s.categoryName = $categoryName,
    s.updatedAt = datetime()
```

Before executing this statement, the application must calculate deltas from the newly paid order and group line items of the same category together. For each category appearing in the order, `orderCountDelta` is typically `1`, `unitsSoldDelta` is the total quantity for that category in the order, and `revenueDelta` is the sum of quantities multiplied by snapshot unit prices. If an order has multiple lines in the same category, sum them before updating the summary node so order count is not incremented multiple times.

The reporting read query then becomes much simpler:

```cypher
MATCH (s:MonthlyCategorySales)
WHERE s.yearMonth >= $fromMonth
  AND s.yearMonth < $toMonth
RETURN s.yearMonth AS yearMonth,
       s.categoryId AS categoryId,
       s.categoryName AS categoryName,
       s.orderCount AS orderCount,
       s.unitsSold AS unitsSold,
       s.grossRevenue AS grossRevenue
ORDER BY yearMonth DESC, grossRevenue DESC
```

This is an intentionally denormalized read model: category name and aggregate totals are stored together for convenient reading. If a category's name changes, decide whether reports should show the current name or the name at the time of the transaction, and update the projection according to the chosen rule.

## 5. Updating read models and consistency

Read models are derived from the write model, so they need a synchronization strategy. Two common approaches are synchronous updates within the same transaction or asynchronous updates via events.

### Synchronous updates

After the business write succeeds, the application updates the projection in the same Neo4j transaction. If both operations use the same transaction manager and database, the transaction guarantees that business changes and projection updates commit or roll back together.

The advantage is that reporting data is up to date immediately after the transaction finishes. In return, the write transaction performs extra aggregation work; write latency increases and the projection update logic becomes coupled to the business write flow.

### Asynchronous updates

The write flow emits an event such as `OrderPaid`, and a projection handler receives the event and updates `MonthlyCategorySales`. Events can be delivered via a message broker or an appropriate event transport mechanism. This offloads reporting work from write requests and allows building multiple independent projections.

In return, the read model can lag behind the write model for a period of time. This is **eventual consistency**: after an order is paid, the dashboard might not reflect that order until the projection finishes processing the event.

When implementing asynchronous updates, design these aspects carefully:

- **Reliable event publishing:** avoid the case where the write transaction commits but the event is never sent. You can use a transactional outbox or equivalent mechanism.
- **Idempotent handling:** message brokers can redeliver events. Handlers must use an idempotency key or a processed-event table/graph record so revenue is never counted twice.
- **Event ordering:** if order status can change multiple times, define how late or out-of-order events are handled.
- **Retries and monitoring:** track pending event backlog, projection failures, and update lag.
- **Projection rebuilding:** maintain a procedure to clear/recreate or recompute the read model from source data when reporting formulas change or discrepancies are found.

In particular, incrementing a counter via `s.orderCount = s.orderCount + 1` is not inherently idempotent. If the same payment event is processed twice, metrics get double-counted. Record the applied event/order identifier before applying deltas, or use a recomputation strategy that produces the same result when re-run.

## 6. Integrating with Spring Data Neo4j

In a Spring Boot application, you can organize both flows using services and repositories separated by responsibility.

The write flow uses entity repositories to persist the business model:

```java
public interface PurchaseOrderRepository
        extends Neo4jRepository<PurchaseOrder, Long> {
    Optional<PurchaseOrder> findByOrderNumber(String orderNumber);
}

@Service
public class OrderCommandService {
    private final PurchaseOrderRepository orderRepository;

    public OrderCommandService(PurchaseOrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Transactional
    public PurchaseOrder save(PurchaseOrder order) {
        // Validate business rules before saving in a real application.
        return orderRepository.save(order);
    }
}
```

The read flow can use `@Query` with an interface projection to return exact report columns without loading entire entities and unrelated relationships:

```java
public interface MonthlyCategorySalesView {
    String getYearMonth();
    String getCategoryId();
    String getCategoryName();
    Long getOrderCount();
    Long getUnitsSold();
    BigDecimal getGrossRevenue();
}

public interface OrderReportRepository
        extends Neo4jRepository<PurchaseOrder, Long> {

    @Query("""
        MATCH (o:Order)-[line:CONTAINS]->(p:Product)-[:IN_CATEGORY]->(c:Category)
        WHERE o.status = 'PAID'
          AND date(o.createdAt) >= $fromDate
          AND date(o.createdAt) < $toDate
        WITH date.truncate('month', date(o.createdAt)) AS month,
             c.categoryId AS categoryId,
             c.name AS categoryName,
             count(DISTINCT o) AS orderCount,
             sum(line.quantity) AS unitsSold,
             sum(line.quantity * line.unitPrice) AS grossRevenue
        RETURN toString(month) AS yearMonth,
               categoryId AS categoryId,
               categoryName AS categoryName,
               orderCount AS orderCount,
               unitsSold AS unitsSold,
               grossRevenue AS grossRevenue
        ORDER BY month DESC, grossRevenue DESC
        """)
    List<MonthlyCategorySalesView> findMonthlySales(
        @Param("fromDate") LocalDate fromDate,
        @Param("toDate") LocalDate toDate
    );
}
```

The interface projection declares only the getters required for the report. Aliases in `RETURN` must match the property names exposed by the projection. Depending on the Spring Data Neo4j version and result mapping setup, you can use DTO classes or `Neo4jClient` to control custom result conversion.

If using a materialized read model, the reporting repository queries the `MonthlyCategorySales` label. You can create a dedicated repository for the projection or use `Neo4jClient` to execute Cypher. Do not assume every reporting projection is an entity with the same lifecycle as the write model: a DTO returned from a query is just a result structure, while a summary node stored in Neo4j is data that requires an update and rebuild mechanism.

## 7. Choosing direct reads or building a projection?

There is no need to create a separate read model for every screen. Start by querying the write model, measure latency and load, and materialize only those reports with high frequency or significant computation cost.

| Situation | Appropriate approach | Reason |
|---|---|---|
| Single order detail screen | Read write model via repository | Data is clearly structured and requires current state. |
| Small report with fast query execution | Direct Cypher aggregation | Avoids maintaining duplicate data. |
| Frequently opened daily/monthly summary dashboard | Materialized read model | Avoids recomputing the same aggregation across many requests. |
| Multiple reports needing different data shapes | Multiple read-oriented projections | Each projection can be optimized for one query family. |
| Report requiring near-real-time figures | Direct read or synchronous projection | Minimizes lag between state change and displayed result. |
| Report tolerating seconds/minutes of lag under heavy write load | Asynchronous projection | Decouples aggregation load from write requests. |

Before creating a projection, answer three questions: where is the current query slow, how much staleness can the report tolerate, and which team owns fixing/rebuilding the projection when formulas change? If you do not yet have answers, a clean Cypher query over the source data is usually the right starting point.

## 8. Risks of maintaining two models

Read models speed up reads by storing extra data, which also introduces operational responsibilities.

- **Duplicated data:** a value such as `categoryName` may exist on both `Category` and the summary node. Define which source is authoritative and when copies are updated.
- **Drift from missed updates:** if one write path changes order status without emitting an event or updating the projection, reports become wrong. Every path mutating the write model must participate in the same sync workflow.
- **Duplicate events:** delta-based increments can inflate report metrics when a handler receives an event again. Idempotency must be designed from the start.
- **Formula changes:** when the definition of revenue changes, version or rebuild projections so reporting periods do not mix old and new formulas.
- **Cancellations or refunds:** decide whether order cancellations, refunds, or returns decrement historical metrics, create adjustment entries, or record separate metrics. Do not erase the audit trail of occurred transactions if the business requires auditing.
- **Security and authorization:** projections must preserve the same tenant, organization, or data-visibility boundaries as the write model. Aggregated data is not automatically safe to expose to all users.
- **Storage and write overhead:** every projection consumes storage and adds write work. Maintain only projections with clear users and purposes.

For financial or revenue reports, agree on currency units, rounding rules, revenue recognition timing, time zones, and tax/refund handling. A fast aggregated figure with an ambiguous business definition is still a wrong report.

## 9. Practical design workflow

1. **Define commands and business rules.** List creation, update, cancellation, payment operations, and invariants to protect.
2. **Design the write model.** Choose nodes, labels, relationships, directions, and relationship properties that reflect business facts.
3. **List reporting questions.** Identify filters, grouping dimensions, aggregations, time periods, and output formats.
4. **Test direct queries.** Write Cypher and inspect execution plans with `EXPLAIN`/`PROFILE` on near-realistic data.
5. **Create a read model only when evidence justifies it.** Choose DTO projections when only result mapping is needed, or summary nodes/relationships when precomputed results must be stored for reuse.
6. **Choose the synchronization mechanism.** Decide between same-transaction updates or asynchronous event handling, paired with idempotency and retry strategies.
7. **Measure and reconcile.** Compare projection metrics against queries computed from the write model; monitor lag and build rebuild capability.

## 10. Key takeaways

The write model is the authoritative structure for executing business logic and preserving data integrity. The read model is a data organization designed to answer queries or reports efficiently. In Neo4j, the write model typically expresses domain entities and relationships; the read model can be a Cypher-backed DTO/projection or a materialized summary graph.

Spring Data Neo4j supports both paths: repositories and transactions for writes; `@Query`, projections, and `Neo4jClient` for reads. Maintain a separately stored read model only when read benefits outweigh the costs of synchronization, event handling, deduplication, reconciliation, and rebuilding data.
