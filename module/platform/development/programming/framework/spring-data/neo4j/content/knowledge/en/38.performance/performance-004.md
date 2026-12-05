# Limiting the Loaded Graph with Modeling, Projections, or Cypher

An entity in Spring Data Neo4j can connect to many other nodes, and each related node can continue linking to other parts of the graph. If a screen only needs an order ID, status, and customer name, yet the application loads products, transaction history, reviews, and neighboring relationships, query cost, data transfer, and object mapping overhead grow unnecessarily.

Spring Data Neo4j (SDN) provides three main ways to control how much of the graph gets loaded:

1. **Entity modeling and aggregate boundaries:** define loading boundaries directly on the domain model.
2. **Projections:** declare only the properties and relationships a use case needs to read.
3. **Custom Cypher:** explicitly decide which nodes, relationships, and records are returned.

These approaches can be combined. The goal is to return sufficient data for the current business need while avoiding hydrating unused branches.

## 1. Why Does Over-Fetching the Graph Hurt Performance?

Suppose an order model has the following structure:

```text
PurchaseOrder
  ├── Customer
  ├── OrderLine
  │     └── Product
  ├── Payment
  ├── Shipment
  └── OrderEvent
```

An order list screen might only need `orderId`, `status`, `createdAt`, and the customer's name. If a query loads every relationship declared on the entity, the data can expand into many nodes and relationships per order.

Over-fetching introduces several types of cost:

- The database has to locate and read extra nodes, relationships, and properties.
- Larger results increase the payload transmitted over Bolt.
- SDN must instantiate more Java objects, collections, and relationship properties.
- Heap memory rises when concurrent requests load large graphs.
- JSON responses may contain data the client never uses.
- When the model contains bidirectional relationships or cycles, the number of branches considered can grow sharply.

Therefore, performance does not depend solely on how many root nodes are found. You must also consider how many nodes/relationships are hydrated per root node and the width of each result record.

## 2. SDN Maps Relationships Declared in the Model

SDN uses entity metadata to build queries and map results. A field annotated with `@Relationship` signals that the entity has a relationship branch to process during mapping.

Simple model example:

```java
import java.time.Instant;
import java.util.Set;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("PurchaseOrder")
public class PurchaseOrder {

    @Id
    private String orderId;

    private String status;
    private Instant createdAt;

    @Relationship(type = "PLACED_BY", direction = Relationship.Direction.OUTGOING)
    private Customer customer;

    @Relationship(type = "CONTAINS", direction = Relationship.Direction.OUTGOING)
    private Set<OrderLine> lines;

    @Relationship(type = "HAS_PAYMENT", direction = Relationship.Direction.OUTGOING)
    private Set<Payment> payments;
}
```

`OrderLine` may in turn reference `Product`, while `Customer` may reference other orders. SDN does not apply a fixed depth number across every query the way some older Neo4j-OGM versions did. Graph mapping construction is driven by the relationships in the model and the declared boundaries.

Accordingly, do not treat `@Depth` from legacy Neo4j-OGM examples as the graph-limiting configuration in modern SDN. In SDN, use aggregate boundaries, projections, or custom queries tailored to the use case.

This is a key design point for entities: adding a bidirectional relationship for convenience in Java can also expand the graph SDN traverses when reading. Only declare navigation directions truly needed by the domain model; do not add reverse relationships merely for convenience on a single screen.

## 3. Choosing Relationship Directions Deliberately in the Model

Neo4j relationships are directed, and SDN's `@Relationship` defaults to `OUTGOING`. Declare directions based on how the domain model navigates.

For example, if `PurchaseOrder` is the aggregate root and business flows typically go from order to customer, you can declare only:

```java
@Relationship(type = "PLACED_BY", direction = Relationship.Direction.OUTGOING)
private Customer customer;
```

You do not necessarily need an `orders` collection on `Customer` if the application can query orders through a dedicated repository method:

```java
List<PurchaseOrder> findByCustomer_CustomerId(String customerId);
```

A bidirectional model can cause SDN to keep traversing relationships declared on the opposite side. If both `PurchaseOrder -> Customer` and `Customer -> PurchaseOrder` are mapped, a single read could expand into many other orders belonging to the same customer.

This does not mean every bidirectional relationship is wrong. Use bidirectional relationships when the domain genuinely needs navigation from both sides and the loading scope is well-defined. If a use case only needs one direction, a query or projection can restrict the results.

## 4. Setting Aggregate Boundaries with @Node

When an entity type is often referenced from another aggregate without needing its full contents loaded, SDN lets you declare `aggregateBoundary` on `@Node`.

For instance, an order links to `Customer` and `Product`, yet when loading the `PurchaseOrder` aggregate we only need the identities of those nodes:

```java
import java.util.Set;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node(aggregateBoundary = {Customer.class, Product.class})
public class PurchaseOrder {

    @Id
    private String orderId;

    private String status;

    @Relationship(type = "PLACED_BY")
    private Customer customer;

    @Relationship(type = "CONTAINS")
    private Set<OrderLine> lines;
}
```

When `Customer` or `Product` is encountered as an aggregate boundary within this entity's graph, SDN only requires the ID of the entity at that boundary; it does not follow that entity's relationships or load its other properties along this mapping path.

`aggregateBoundary` accepts one or more classes. It is a mapping boundary at the entity-model level, ideal when certain node types serve mainly as cross-aggregate references. It is not an access-control filter and does not delete relationships from the database.

If a screen also needs `customer.name`, use a projection or dedicated query for that use case. An interface projection can describe a wider view than the declared aggregate boundary. Therefore, treat the aggregate boundary as the default for aggregate mapping, and projections as the specific data contract for individual queries.

## 5. When Should You Use an Aggregate Boundary?

An aggregate boundary is helpful when:

- An entity is referenced by multiple aggregates, but only its identity is needed in most operations.
- A node has many neighboring relationships and should not be expanded on every read.
- The domain model has large subgraphs, such as `Customer`, `Product`, `Organization`, or `Catalog`.
- You want to bound both loading and persistence boundaries along aggregate structure lines.

Avoid placing a boundary on a type if most use cases need to read its properties or relationships. In that scenario, explicit projections are usually more flexible.

An aggregate boundary also does not replace query design. If custom Cypher explicitly returns extra nodes/relationships or a DTO asks for extra fields, the explicitly queried data still obeys that query.

## 6. Using Interface Projections to Read Only Needed Properties

A projection defines a narrower view than the full entity. An interface projection declares only the accessors required. SDN uses accessor names to resolve the matching properties in the domain model and can limit which properties/relationships are sent over the wire.

Example: an order list screen that only needs the ID, status, and customer name:

```java
public interface OrderCard {

    String getOrderId();

    String getStatus();

    CustomerCard getCustomer();

    interface CustomerCard {
        String getName();
    }
}
```

Repository:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PurchaseOrderRepository
        extends Neo4jRepository<PurchaseOrder, String> {

    List<OrderCard> findByStatus(String status);
}
```

`OrderCard` does not declare `lines`, `payments`, or other relationships. The nested `CustomerCard` projection only asks for `name`. Consequently, SDN can generate a query fetching only the data required by the projection.

An interface projection is a read proxy backed by the root entity. Accessor names must match properties in the domain model; if the property is `customer`, the accessor must be `getCustomer()`. Nested projections can further restrict properties on related nodes.

## 7. Multi-Level Projections to Bound Each Branch

If a screen needs order details, part of the order lines, and product names, describe each level:

```java
import java.util.List;

public interface OrderDetailView {

    String getOrderId();

    String getStatus();

    List<LineView> getLines();

    interface LineView {
        Integer getQuantity();
        ProductView getProduct();
    }

    interface ProductView {
        String getSku();
        String getName();
    }
}
```

This projection specifies three levels of data:

1. `PurchaseOrder`: only `orderId` and `status`.
2. `OrderLine`: only `quantity` and the `product` relationship.
3. `Product`: only `sku` and `name`.

SDN supports multi-level projections and builds queries matching the nested structure. Projection logic does not loop infinitely if the model has cyclic relationships; it generates an acyclic query shaped by the declared projection.

`@RelationshipProperties` classes are also part of graph mapping. If a relationship carries properties like `quantity`, `unitPrice`, or `addedAt`, include the needed fields in the corresponding nested projection.

## 8. Closed vs. Open Projections

A closed projection declares only accessors that map directly to properties of the domain type. SDN knows the exact data required by the projection and can optimize the query.

Example:

```java
public interface CustomerNameView {
    String getCustomerId();
    String getName();
}
```

An open projection can use expressions like `@Value`/SpEL to compute properties from `target`. Because the expression might access other fields on `target`, the framework cannot reliably narrow down the exact subset of properties to load. If your primary goal is minimizing read data, prefer closed projections and compute derived values after fetching only the required fields.

If the computation requires lots of data or complex rules, consider a DTO projection or a custom query instead of embedding heavy logic in SpEL.

## 9. Using DTO Projections for Fixed-Structure Responses

DTOs fit well when an API needs a clear return structure without proxying an entity. A Java record is a concise way to define a DTO:

```java
import java.time.Instant;

public record OrderListItem(
    String orderId,
    String status,
    Instant createdAt
) {}
```

If the query is derived from the repository domain model, domain properties and relationships are determined from metadata. With a custom query, a DTO can receive extra properties from the returned record. Extra property names must match the result alias names exactly; data types must be simple types supported by SDN or known persistent entities. Collections of supported types are supported, but avoid designing DTO projections with a `Map` as an extra property.

Example of a DTO receiving a line count from a custom query:

Add the following method to the `PurchaseOrderRepository` declared in the interface projection section:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    MATCH (o:PurchaseOrder {orderId: $orderId})
    OPTIONAL MATCH (o)-[:CONTAINS]->(line:OrderLine)
    RETURN o, count(line) AS lineCount
    """)
Optional<OrderSummary> findSummary(@Param("orderId") String orderId);
```

```java
public record OrderSummary(
    String orderId,
    String status,
    Long lineCount
) {}
```

In this example, `orderId` and `status` come from node `o`; `lineCount` is an extra property populated from the record. The alias `lineCount` must match the DTO component name. If the alias differs in casing or name, SDN cannot guess the intent.

## 10. Dynamic Projections When Multiple Use Cases Share a Finder

If a single search criterion needs to return multiple shapes of data, you can use dynamic projections:

```java
import java.util.List;

<T> List<T> findByStatus(String status, Class<T> projectionType);
```

This method extends `PurchaseOrderRepository` from Section 6; it lets callers pass the projection type at call time. Example:

```java
List<PurchaseOrder> fullOrders = repository.findByStatus("OPEN", PurchaseOrder.class);

List<OrderCard> cards = repository.findByStatus("OPEN", OrderCard.class);

List<OrderListItem> items = repository.findByStatus("OPEN", OrderListItem.class);
```

Dynamic projections are useful when screens need different property subsets under the same filter criteria. Still, avoid creating excessive nearly-identical projection types unless they represent meaningful data contracts.

## 11. Using Custom Cypher for Precise Graph Control

Projections work well when queries can be generated from the domain model. When you need complex patterns, relationship limits, filtering on related node properties, or combining multiple branches, custom Cypher lets you specify the exact subgraph to return.

Example: loading only an order and its direct order lines:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    MATCH (o:PurchaseOrder {orderId: $orderId})
    OPTIONAL MATCH (o)-[r:CONTAINS]->(line:OrderLine)
    RETURN o, collect(r), collect(line)
    """)
Optional<PurchaseOrder> findOrderWithLines(@Param("orderId") String orderId);
```

The query returns the root node `o`, the `CONTAINS` relationships, and `OrderLine` nodes in a single record. SDN uses the returned nodes/relationships to hydrate the matching part of the entity graph.

If you only return `o`, relationships omitted from the record are not hydrated by that query. This is an intentional way to shrink the loaded graph, resulting in a partially loaded entity. Do not assume that object contains all relationships present in the database.

## 12. Why Collect Relationships and Nodes?

SDN processes custom query results record by record. For a root node with multiple relationships, a query like:

```cypher
MATCH (o:PurchaseOrder {orderId: $orderId})-[r:CONTAINS]->(line:OrderLine)
RETURN o, r, line
```

can return multiple records for the same `PurchaseOrder`, each holding one order line. If mapped directly, the root node can repeat and the graph will not assemble as intended.

To get one record per root node, collect the relationships and related nodes:

```cypher
MATCH (o:PurchaseOrder {orderId: $orderId})
OPTIONAL MATCH (o)-[r:CONTAINS]->(line:OrderLine)
RETURN o, collect(r) AS lineRelationships, collect(line) AS lines
```

The result has just one record for that order. `collect()` ignores null values produced by `OPTIONAL MATCH`, so an order with no lines can still be returned with empty collections.

When a custom query returns multiple root nodes, ensure each root node appears only once in the result after collecting its respective branches.

## 13. Avoiding Cartesian Products When Loading Multiple Branches

Suppose an order has 4 order lines and 3 payments. If both branches are matched together:

```cypher
MATCH (o:PurchaseOrder {orderId: $orderId})
OPTIONAL MATCH (o)-[lineRel:CONTAINS]->(line:OrderLine)
OPTIONAL MATCH (o)-[paymentRel:HAS_PAYMENT]->(payment:Payment)
RETURN o,
       collect(lineRel), collect(line),
       collect(paymentRel), collect(payment)
```

the two branches can multiply intermediate rows to 4 × 3 before `collect`, duplicating data and wasting resources. `collect(DISTINCT ...)` may remove duplicates afterward, but it does not eliminate the cost of building the Cartesian product first.

Separate independent branches into subqueries so each branch is collected independently:

```cypher
MATCH (o:PurchaseOrder {orderId: $orderId})
CALL {
    WITH o
    OPTIONAL MATCH (o)-[r:CONTAINS]->(line:OrderLine)
    RETURN collect(r) AS lineRelationships,
           collect(line) AS lines
}
CALL {
    WITH o
    OPTIONAL MATCH (o)-[r:HAS_PAYMENT]->(payment:Payment)
    RETURN collect(r) AS paymentRelationships,
           collect(payment) AS payments
}
RETURN o,
       lineRelationships, lines,
       paymentRelationships, payments
```

Each subquery returns one record containing that branch's collections, preventing cross-multiplication between collections. Use clear aliases to inspect results and mapping easily.

## 14. Querying Deeper While Taking Only a Bounded Branch

If a use case needs orders, order lines, and products without loading the entire product graph, bound the path:

```cypher
MATCH (o:PurchaseOrder {orderId: $orderId})
OPTIONAL MATCH (o)-[contains:CONTAINS]->(line:OrderLine)
OPTIONAL MATCH (line)-[forProduct:FOR_PRODUCT]->(product:Product)
RETURN o,
       collect(contains),
       collect(line),
       collect(forProduct),
       collect(product)
```

This query only requests nodes/relationships along the specified path. It does not fetch the customer's other orders, products in the same category, or product reviews if those patterns are omitted from the query.

If the same root has multiple deep independent branches, split them into subqueries as in the previous section to avoid Cartesian products. If you only need a couple of product properties rather than the `Product` entity, return scalar properties and map to a DTO instead of hydrating nodes.

## 15. When to Use Neo4jClient Instead of Entity Mapping

Not every result needs to become an entity graph. For reports, statistics, or flat display lists, `Neo4jClient` can return just the required columns.

Example: fetching only order ID, status, and line count:

```java
import java.util.Collection;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

public record OrderRow(String orderId, String status, long lineCount) {}

@Repository
public class OrderReadDao {

    private final Neo4jClient neo4jClient;

    public OrderReadDao(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public Collection<OrderRow> findOrderRows(String status) {
        return neo4jClient.query("""
            MATCH (o:PurchaseOrder {status: $status})
            OPTIONAL MATCH (o)-[:CONTAINS]->(line:OrderLine)
            RETURN o.orderId AS orderId,
                   o.status AS status,
                   count(line) AS lineCount
            ORDER BY o.orderId
            """)
            .bind(status).to("status")
            .fetchAs(OrderRow.class)
            .mappedBy((typeSystem, record) -> new OrderRow(
                record.get("orderId").asString(),
                record.get("status").asString(),
                record.get("lineCount").asLong()
            ))
            .all();
    }
}
```

The result is a flat DTO, with no entities or relationships hydrated. This is a good fit for dashboards, reports, autocomplete, and fixed-structure list APIs.

Rules of thumb for choosing an API:

| Need | Suitable Approach |
|---|---|
| Domain object needing its declared relationships | Repository or `Neo4jTemplate` |
| Only a subset of properties/relationships of a domain object | Interface/DTO projection |
| Query needing a specific subgraph, filters, or custom traversal | Repository `@Query` or `Neo4jTemplate` with Cypher |
| Only scalars, aggregates, or flat DTOs | `Neo4jClient` |

## 16. Limiting Result Counts and Traversal Depth in Cypher

In addition to limiting which entity types are returned, limit how many nodes/relationships are traversed. Do not use unbounded variable-length paths when the business requirement only needs a fixed number of hops.

Example: traversing at most three hops:

```cypher
MATCH p = (start:Category {categoryId: $categoryId})-[:PARENT_OF*1..3]->(child:Category)
RETURN start, collect(nodes(p)), collect(relationships(p))
```

The `*1..3` bound prevents the query from traversing arbitrarily deep. For multi-path queries, aggregate nodes/relationships down to one record per root and consider deduplicating before mapping.

Traversal depth in Cypher and entity mapping depth are two distinct concepts:

- Cypher patterns govern which paths the database must search.
- The nodes/relationships in `RETURN` govern what data is available to the mapper.
- Projections and aggregate boundaries govern which parts of the entity model are hydrated in SDN-generated queries.

Limiting one of the three layers does not automatically substitute for limits in the other two.

## 17. Paginating and Loading Only the Displayed Page

For large lists, do not load all root entities with every relationship and slice the list in Java. Limit directly in the query using `Pageable`, `LIMIT`/`SKIP`, or repository scrolling mechanisms.

Example custom Cypher limiting the number of orders:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    MATCH (o:PurchaseOrder {status: $status})
    RETURN o
    ORDER BY o.createdAt DESC, o.orderId ASC
    SKIP $skip
    LIMIT $limit
    """)
List<PurchaseOrder> findOrderPage(
    @Param("status") String status,
    @Param("skip") long skip,
    @Param("limit") long limit
);
```

This query returns only `PurchaseOrder` nodes. If the screen needs the customer name or line count, use a projection/DTO and add only the required pattern or scalar property. When using `Page<T>` with a custom query, provide an appropriate count query if the repository method requires total element counts.

For stable pagination, `ORDER BY` should include a unique tie-breaker such as `orderId`. Sorting solely by a non-unique timestamp can cause items sharing a timestamp to shift between pages.

## 18. Caution When Saving Partially Loaded Entities

An entity loaded via a projection or custom Cypher may omit some relationships stored in the database. If you take that object and call `save` as if it were a complete aggregate, SDN may treat relationships absent from the object as relationships to remove.

For example, a screen reads only `PurchaseOrder` and `Customer` while omitting `payments`. Do not take that partial entity, mutate `status`, and call `repository.save(order)` if the save operation syncs the full graph according to the entity mapping.

Safer alternatives:

- Use projections strictly on the read path; when updating, load the full aggregate for the write scope and apply the command.
- Use `Neo4jTemplate.saveAs(domainObject, Projection.class)` if you want persistence to update only the fields/relationships defined in the projection blueprint.
- Use custom Cypher `SET` for single-property updates when syncing the entire entity graph is unnecessary.
- Clearly define aggregate boundaries and relationship ownership before designing save operations.

Projections can serve as persistence blueprints, provided you understand exactly which fields and relationships get updated. Load only what is needed for writing and ensure business-critical relationships are never accidentally dropped.

## 19. Evaluating Performance with EXPLAIN and PROFILE

Limiting the graph in Java mapping does not replace query plan optimization. After narrowing the returned data, verify that the database locates root nodes efficiently and avoids generating excessive intermediate rows.

Verification steps:

1. Use `EXPLAIN` to inspect the execution plan without running the query.
2. Use `PROFILE` on suitable test data to inspect actual row counts and DB hits.
3. Verify that root filter predicates use appropriate indexes/constraints.
4. Inspect intermediate record counts before `collect`, especially in multi-branch queries.
5. Measure result size and mapping time when returning an entity graph versus a DTO.
6. Check heap usage and latency under concurrent requests.

Example:

```cypher
PROFILE
MATCH (o:PurchaseOrder {orderId: $orderId})
OPTIONAL MATCH (o)-[r:CONTAINS]->(line:OrderLine)
RETURN o, collect(r), collect(line)
```

If a query returns one root node yet traverses hundreds of thousands of relationships before `collect`, collecting does not erase the traversal cost. Bound patterns, filter early, index root lookups, and fetch only required branches.

## 20. Testing the Loaded Graph

Tests should verify both the returned data and that unrequested branches remain untouched. You can set up an order with a customer, multiple line items, payments, and events.

Cases to test:

1. The repository returns the full `PurchaseOrder` for the detail use case with expected relationships.
2. Interface projections populate only declared accessors, including nested projections.
3. DTO projections populate domain properties and matching extra aliases.
4. Aggregate boundaries hydrate only the identity of boundary types in the corresponding query.
5. Custom Cypher returns one record per root and collects all required relationships/target nodes.
6. Orders with no relationships are still returned when using `OPTIONAL MATCH`.
7. Multi-branch queries do not duplicate collections due to Cartesian products.
8. DTOs/`Neo4jClient` return scalars only and do not accidentally hydrate entity graphs.
9. Pagination returns exact element counts and deterministic ordering.
10. Updating partially loaded entities does not accidentally delete unrelated relationships.

Do not assert only root entity counts. Inspect relationship lists, related nodes, and database state after write operations.

## 21. Common Mistakes

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| One query loads too many nodes | Model has many relationships or bidirectional navigation | Trim the model, use aggregate boundaries, or use projections. |
| Root entity repeats in `@Query` results | Each relationship generates a separate record | `collect()` relationships and related nodes to emit one record per root. |
| Relationship collection has duplicate items | Multiple branches form a Cartesian product | Split branches using subqueries; do not rely solely on `DISTINCT` after cross-joining. |
| Related node has ID but missing properties | Type is configured as an aggregate boundary | Use a projection or separate query if the use case needs properties of that node. |
| Projection fails to find property | Accessor name does not match domain property name | Align getter names with field/property mappings. |
| DTO misses extra column | Alias in Cypher differs from DTO component/property name | Use an exact-matching alias and supported data type. |
| Custom Cypher returns entity missing relationships | Query omits nodes/relationships needed for hydration | Return root, relationship, and target nodes in the record. |
| Saving partial entity loses relationships | Object treated as a full graph despite partial loading | Use dedicated read projections, load full graph before writes, or use `saveAs`/targeted Cypher updates. |
| Query is fast in dev but slow in production | Larger graph, missing indexes, or higher intermediate rows | Check `PROFILE`, indexes, cardinality, and traversal branches. |
| Pagination shifts items between pages | Sort order is non-unique | Add a deterministic tie-breaker to `ORDER BY`. |

## 22. Workflow for Limiting the Loaded Graph

1. Identify which properties and relationships the screen or business flow actually needs.
2. Check entity models for unintended bidirectional relationships or expanding branches.
3. Configure `aggregateBoundary` on entity types where only identity is needed in most operations.
4. Use closed interface projections or DTO projections for specific read models.
5. Use nested projections when only select properties are needed at deeper relationship levels.
6. Use custom Cypher when you need to restrict patterns, hop counts, or specific branches.
7. For custom entity mappings, return one record per root and collect required nodes/relationships.
8. Split independent branches into subqueries to prevent Cartesian products.
9. Use `Neo4jClient` for scalar results, statistics, or flat DTOs that need no graph hydration.
10. Limit root counts with pagination/limits and deterministic ordering.
11. Never save a partially loaded entity back as a full aggregate; define write boundaries explicitly.
12. Use `EXPLAIN`/`PROFILE` and integration tests to verify query plans, hydrated graphs, and post-write database state.

## 23. Key Takeaways

SDN maps graphs based on the domain model and declared relationships. A model with many branches or bidirectional navigation can cause queries to fetch more than a use case needs. `@Node(aggregateBoundary = {...})` bounds specific types at the ID level; interface/DTO projections restrict properties and relationships via read contracts; custom Cypher lets you specify exact nodes, relationships, and paths to return.

For custom queries returning entities, collect relationships and target nodes into one record per root, avoiding Cartesian products across branches. For reports or flat outputs, use DTOs/`Neo4jClient` instead of hydrating entity graphs. Treat partially loaded entities as read models: before writing, load the full required graph or use persistence projections/targeted Cypher updates so relationships are never lost. Combining graph bounding with indexes, pagination, `PROFILE`, and integration tests reduces query, network transfer, and object mapping costs.

## References

- [Spring Data Neo4j – Projections and aggregate boundaries](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
- [Spring Data Neo4j – Custom queries and relationship mapping](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
- [Spring Data Neo4j – Metadata-based mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Spring Data Neo4j – FAQ: Custom queries and mapping](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
