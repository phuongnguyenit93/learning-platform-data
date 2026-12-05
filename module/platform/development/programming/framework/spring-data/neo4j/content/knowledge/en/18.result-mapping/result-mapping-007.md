# Multi-Level Data Aggregation on the Database or Application Side

When reading a multi-level graph branch, an application often needs to return a nested structure rather than a flat list of disconnected nodes and relationships. For example, a customer detail screen needs to display the customer, their orders, and each product inside every order. Spring Data Neo4j (SDN) can map an object graph from Cypher results, but how the returned records are structured determines whether that mapping is accurate and efficient.

There are two main aggregation strategies. **Database-side aggregation** uses Cypher constructs such as **collect()**, **COLLECT {}**, and **reduce()** to build a grouped result structure before sending it over the network. **Application-side aggregation** returns grouped nodes, relationships, or flat data rows and combines them in the mapping/service layer. SDN also supports a client-side aggregation style: returning nested lists of nodes and relationships so SDN's mapper flattens them while building the entity graph.

After this lesson, you will be able to:

- Explain why SDN custom queries need one record per root entity when mapping an object graph.
- Collect relationships and nodes using **collect()** to map a single relationship level.
- Aggregate multiple levels using **reduce()** in Cypher or nested lists on the client side.
- Use map projections and **COLLECT {}** to create nested DTOs for APIs.
- Choose between **Neo4jClient**, DTO projections, or entity mapping based on the required result shape.
- Avoid Cartesian products, duplicate data, N+1 queries, and excessive memory usage during aggregation.

## 1. The Problem: From Multi-Level Graphs to Nested Results

Suppose an e-commerce application has this model:

~~~mermaid
flowchart TD
    C["Customer"]
    O1["Order A"]
    O2["Order B"]
    P1["Product: Keyboard"]
    P2["Product: Mouse"]
    P3["Product: Monitor"]
    C -->|PLACED| O1
    C -->|PLACED| O2
    O1 -->|CONTAINS, quantity=1| P1
    O1 -->|CONTAINS, quantity=2| P2
    O2 -->|CONTAINS, quantity=1| P3
~~~

The customer detail screen might need a structure like this:

~~~json
{
  "customerCode": "C-100",
  "name": "An",
  "orders": [
    {
      "orderCode": "O-100",
      "items": [
        {"sku": "KB-01", "name": "Keyboard", "quantity": 1},
        {"sku": "MS-01", "name": "Mouse", "quantity": 2}
      ]
    },
    {
      "orderCode": "O-101",
      "items": [
        {"sku": "MN-01", "name": "Monitor", "quantity": 1}
      ]
    }
  ]
}
~~~

This data has three levels: customer, orders, and product line items. A Cypher query joining all three node types generates multiple records, each representing a path from a customer to a product. If the root node is returned repeatedly across multiple records, SDN may struggle to merge the object graph. Therefore, decide where aggregation should happen before writing the query.

## 2. The Record Rule When Mapping Entities with SDN

SDN processes custom query results record by record. When a repository method returns a root entity, the result should contain **one record per root entity**. Related nodes and relationships of that root must be gathered into collection columns within the same record so SDN has enough data to build the object graph.

For example, finding a movie along with its cast:

~~~cypher
MATCH (m:Movie {title: $title})<-[r:ACTED_IN]-(p:Person)
RETURN m,
       collect(r) AS actingRelationships,
       collect(p) AS actors
~~~

The query returns one record for the movie, where:

- **m** is the root node.
- **actingRelationships** holds the **ACTED_IN** relationships.
- **actors** holds the related **Person** nodes.

If you return **m, r, p** directly, each actor creates a separate record. When SDN maps the result list, the same movie appears repeatedly across multiple records and the relationships may not merge the way the application expects. Collecting relationships and nodes before returning lets SDN construct a single root entity along with its links.

### Watch Out for Cartesian Products

A common mistake is joining multiple independent branches in the same query:

~~~cypher
MATCH (m:Movie {title: $title})<-[acted:ACTED_IN]-(actor:Person)
OPTIONAL MATCH (m)<-[rating:RATED]-(viewer:Person)
RETURN m,
       collect(acted) AS actingRelationships,
       collect(actor) AS actors,
       collect(rating) AS ratings,
       collect(viewer) AS viewers
~~~

If a movie has 5 actors and 100 ratings, the join can generate around 500 intermediate rows before aggregation. Consequently, the same actor and relationship can repeat many times inside the collections. **collect(DISTINCT ...)** can eliminate duplicates in the result, but it does not necessarily eliminate the cost of building the Cartesian product.

When branches are independent of one another, aggregate each branch using subqueries or separate patterns and then combine the results. For example, on Neo4j versions supporting **COLLECT {}**:

~~~cypher
MATCH (m:Movie {title: $title})
RETURN m,
       COLLECT {
           MATCH (m)<-[r:ACTED_IN]-(actor:Person)
           RETURN r
       } AS actingRelationships,
       COLLECT {
           MATCH (m)<-[r:ACTED_IN]-(actor:Person)
           RETURN actor
       } AS actors,
       COLLECT {
           MATCH (m)<-[r:RATED]-(viewer:Person)
           RETURN r
       } AS ratingRelationships,
       COLLECT {
           MATCH (m)<-[r:RATED]-(viewer:Person)
           RETURN viewer
       } AS viewers
~~~

Each subquery handles only one branch, avoiding multiplying rows between the cast and ratings. **COLLECT {}** was introduced in Neo4j 5.6; if your system runs an older version, use subqueries or **OPTIONAL MATCH** and **WITH** patterns compatible with that version.

## 3. Multi-Level Aggregation in the Database Using reduce()

When you need to map a deeper graph, you can find all paths starting from the root, then extract nodes and relationships from those paths. However, returning only paths is not enough because SDN does not directly map the Path type into an entity graph. The result must contain the actual nodes and relationships.

For example, retrieving a movie, its actors, and the other movies they acted in:

~~~cypher
MATCH path =
    (root:Movie {title: $title})
    <-[:ACTED_IN]-(person:Person)
    -[:ACTED_IN]->(otherMovie:Movie)
WITH root, collect(path) AS paths
WITH root,
     reduce(
         allNodes = [],
         path IN paths |
         allNodes + nodes(path)
     ) AS flattenedNodes,
     reduce(
         allRelationships = [],
         path IN paths |
         allRelationships + relationships(path)
     ) AS flattenedRelationships
WITH root,
     reduce(
         uniqueNodes = [],
         node IN flattenedNodes |
         CASE
             WHEN node IN uniqueNodes THEN uniqueNodes
             ELSE uniqueNodes + node
         END
     ) AS uniqueNodes,
     reduce(
         uniqueRelationships = [],
         relationship IN flattenedRelationships |
         CASE
             WHEN relationship IN uniqueRelationships
                 THEN uniqueRelationships
             ELSE uniqueRelationships + relationship
         END
     ) AS uniqueRelationships
RETURN root, uniqueNodes, uniqueRelationships
~~~

The query performs these steps:

1. Finds all paths going from the root movie through actors to other movies.
2. Collects the paths per root using **collect(path)**.
3. Uses **nodes(path)** and **relationships(path)** to extract the components of each path.
4. Flattens the nested lists using **reduce()**.
5. Removes duplicate nodes and relationships, then returns one record per root.

The result contains the root node, the node list, and the relationship list. SDN can use these components to construct a multi-level object graph, provided the entity mapping accurately describes the relevant labels and relationship types.

**reduce()** executes on the Neo4j side. The database must hold the paths and intermediate lists in memory while aggregating them. For large graph branches or many overlapping paths, this cost can grow significantly. Limit traversal depth, filter roots before expanding the graph, and inspect the query plan using **PROFILE**.

The example above uses **MATCH path**, so roots without matching sub-branches will not appear in the result. If you still need to return roots without child relationships, start with **MATCH** on the root and then use **OPTIONAL MATCH path = ...**. In that case, **collect(path)** produces an empty list when no paths match; the subsequent **reduce()** steps will preserve the empty-list case.

## 4. Collecting Nested Lists on the Client Side for SDN to Flatten

If you do not want to flatten and deduplicate using **reduce()** in Cypher, SDN lets you return nested lists of nodes and relationships. SDN's mapper converts those nested lists into flat lists when constructing the entity graph.

Reusing the movie and paths example:

~~~cypher
MATCH path =
    (root:Movie {title: $title})
    <-[:ACTED_IN]-(person:Person)
    -[:ACTED_IN]->(otherMovie:Movie)
RETURN root,
       collect(nodes(path)) AS nodePaths,
       collect(relationships(path)) AS relationshipPaths
~~~

The two collections can have a structure like:

~~~text
nodePaths:
[
  [movieA, personA, movieB],
  [movieA, personA, movieC],
  [movieA, personB, movieD]
]

relationshipPaths:
[
  [actedInA, actedInB],
  [actedInA, actedInC],
  [actedInD, actedInE]
]
~~~

SDN accepts these nested lists and flattens them during mapping. The application does not need to write loops to stitch nodes and relationships back together if the goal is building an entity graph matching the declared mapping.

This approach shifts part of the aggregation work to the client side. It avoids writing long **reduce()** expressions in Cypher, though the nested lists are still transmitted over Bolt and consume memory on the application side. The returned record must still contain all required nodes and relationships to hydrate the entities.

### Comparing Both Graph Aggregation Approaches for SDN

| Criterion | Database-Side Aggregation with reduce | Client-Side Aggregation with Nested Lists |
|---|---|---|
| Flattening method | Cypher uses **reduce()** and deduplicates elements | SDN flattens node/relationship lists during mapping |
| Cypher complexity | Higher | Simpler |
| Database memory | Must hold paths and intermediate lists | Less reduce work |
| Client memory | Receives flat lists | Receives nested lists and then flattens them |
| Best suited when | You need exact control over the returned set of nodes/relationships | You want SDN to handle object graph flattening |

Neither option is always faster. The decision depends on path count, how many nodes/relationships overlap, and the memory limits of both the Neo4j server and the application.

## 5. Building Nested DTO Structures Directly in Cypher

Not every result needs to be mapped into an entity graph. For read screens or APIs, sometimes all you need is a nested DTO structure. Cypher supports **map projection** to build maps from nodes while adding computed fields or collections.

Example aggregating a customer, orders, and product line items:

~~~cypher
MATCH (c:Customer {customerCode: $customerCode})
RETURN c {
    .customerCode,
    .name,
    orders: COLLECT {
        MATCH (c)-[:PLACED]->(o:Order)
        RETURN o {
            .orderCode,
            .placedAt,
            items: COLLECT {
                MATCH (o)-[r:CONTAINS]->(p:Product)
                RETURN p {
                    .sku,
                    .name,
                    quantity: r.quantity
                }
                ORDER BY p.sku
            }
        }
        ORDER BY o.placedAt DESC
    }
} AS customer
~~~

Each level is aggregated separately:

- The outer query returns a customer map.
- The first **COLLECT {}** returns the customer's list of orders.
- The inner **COLLECT {}** returns each order's list of products.
- Map projection picks only the exact properties needed by the client.

If the customer has no orders yet, the **orders** collection is an empty list. If an order has no product items yet, **items** is also an empty list. This gives the API a stable structure and avoids dealing with a series of null values caused by **OPTIONAL MATCH**.

**COLLECT {}** must end with a **RETURN** clause and return exactly one column. Unlike the **collect()** aggregate function, a **COLLECT {}** subquery does not automatically discard null values; if nulls can arise, filter them explicitly using **WHERE**.

### Using Multi-Level Projections When the Result Is Still an Entity Graph

If the nested structure directly mirrors properties and relationships already declared on entities, you can use a multi-level interface projection:

~~~java
import java.util.List;

public interface CustomerSummary {

    String getCustomerCode();

    String getName();

    List<OrderSummary> getOrders();

    interface OrderSummary {
        String getOrderCode();
        List<ItemSummary> getItems();
    }

    interface ItemSummary {
        Integer getQuantity();
        ProductSummary getProduct();
    }

    interface ProductSummary {
        String getSku();
        String getName();
    }
}
~~~

The accessors must correspond to entity and relationship properties in the domain model. SDN creates multi-level projection proxies and queries only the attributes needed for the projection. Projections can avoid following cycles in the graph, so the result is constructed as an acyclic structure. **@RelationshipProperties** classes also count as a level in the projection.

Interface projections are ideal when you want to read a subset of the domain model. If the result requires extra calculations or custom maps that do not exist on entities, consider a custom query with a DTO or **Neo4jClient**.

### Reading Nested Maps with Neo4jClient

For custom map results, you can use **Neo4jClient** to receive a record as a map and convert it into a DTO:

~~~java
import java.util.Map;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class CustomerReadRepository {

    private final Neo4jClient neo4jClient;

    public CustomerReadRepository(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public Map<String, Object> findCustomerView(String customerCode) {
        return neo4jClient.query("""
            MATCH (c:Customer {customerCode: $customerCode})
            RETURN c {
                .customerCode,
                .name,
                orders: COLLECT {
                    MATCH (c)-[:PLACED]->(o:Order)
                    RETURN o {
                        .orderCode,
                        .placedAt,
                        items: COLLECT {
                            MATCH (o)-[r:CONTAINS]->(p:Product)
                            RETURN p {
                                .sku,
                                .name,
                                quantity: r.quantity
                            }
                        }
                    }
                }
            } AS customer
            """)
            .bind(customerCode).to("customerCode")
            .fetch()
            .one()
            .orElseThrow();
    }
}
~~~

**fetch().one()** returns a record as a **Map<String, Object>**. The **customer** entry is a nested map; **orders** and **items** are collections. The service layer can convert this structure into concrete records/DTOs or return a controlled view model.

If you want to convert each record to a Java type yourself, **Neo4jClient** provides **fetchAs(Target.class).mappedBy(...)**. The mapping function receives **TypeSystem** and **Record**, allowing it to read nested maps/lists or use an existing mapping function from **Neo4jMappingContext** for declared node entities.

Note: SDN's DTO projections support simple properties, known entities, and collections of them; maps are not among the property types supported by that DTO projection mechanism. When a Cypher result contains arbitrary maps like the example above, using **Neo4jClient** with a map or custom mapping function is clearer.

## 6. Aggregating Data in Java from Flat Records

Another option is to let Cypher return flat data rows and then group them in Java. This approach is useful when the transformation involves complex business rules, requires data validation, or builds a view model that does not mirror the entity graph.

Query returning one row per product in an order:

~~~cypher
MATCH (c:Customer {customerCode: $customerCode})
      -[:PLACED]->(o:Order)
OPTIONAL MATCH (o)-[r:CONTAINS]->(p:Product)
RETURN o.orderCode AS orderCode,
       o.placedAt AS placedAt,
       p.sku AS sku,
       p.name AS productName,
       r.quantity AS quantity
ORDER BY o.placedAt DESC, p.sku
~~~

DTO representing a single row:

~~~java
import java.time.LocalDateTime;

public record OrderLineRow(
    String orderCode,
    LocalDateTime placedAt,
    String sku,
    String productName,
    Long quantity
) {
}
~~~

Using **Neo4jClient** to map records:

~~~java
import java.util.List;

import org.springframework.data.neo4j.core.Neo4jClient;

public class OrderLineReader {

    private final Neo4jClient neo4jClient;

    public OrderLineReader(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public List<OrderLineRow> findOrderLines(String customerCode) {
        return neo4jClient.query("""
            MATCH (c:Customer {customerCode: $customerCode})
                  -[:PLACED]->(o:Order)
            OPTIONAL MATCH (o)-[r:CONTAINS]->(p:Product)
            RETURN o.orderCode AS orderCode,
                   o.placedAt AS placedAt,
                   p.sku AS sku,
                   p.name AS productName,
                   r.quantity AS quantity
            ORDER BY o.placedAt DESC, p.sku
            """)
            .bind(customerCode).to("customerCode")
            .fetchAs(OrderLineRow.class)
            .mappedBy((types, record) -> new OrderLineRow(
                record.get("orderCode").asString(),
                record.get("placedAt").asLocalDateTime(),
                record.get("sku").isNull()
                    ? null
                    : record.get("sku").asString(),
                record.get("productName").isNull()
                    ? null
                    : record.get("productName").asString(),
                record.get("quantity").isNull()
                    ? null
                    : record.get("quantity").asLong()
            ))
            .all()
            .stream()
            .toList();
    }
}
~~~

Then group rows by order code:

~~~java
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class OrderGrouper {

    public record OrderItemView(
        String sku,
        String productName,
        Long quantity
    ) {
    }

    public record OrderView(
        String orderCode,
        LocalDateTime placedAt,
        List<OrderItemView> items
    ) {
    }

    private static class OrderAccumulator {
        final String orderCode;
        final LocalDateTime placedAt;
        final List<OrderItemView> items = new ArrayList<>();

        OrderAccumulator(String orderCode, LocalDateTime placedAt) {
            this.orderCode = orderCode;
            this.placedAt = placedAt;
        }
    }

    public List<OrderView> groupOrders(List<OrderLineRow> rows) {
        Map<String, OrderAccumulator> grouped = new LinkedHashMap<>();

        for (OrderLineRow row : rows) {
            OrderAccumulator order = grouped.computeIfAbsent(
                row.orderCode(),
                code -> new OrderAccumulator(code, row.placedAt())
            );

            // OPTIONAL MATCH produces a row with sku = null if the order has no products yet.
            if (row.sku() != null) {
                order.items.add(new OrderItemView(
                    row.sku(),
                    row.productName(),
                    row.quantity()
                ));
            }
        }

        return grouped.values().stream()
            .map(order -> new OrderView(
                order.orderCode,
                order.placedAt,
                List.copyOf(order.items)
            ))
            .toList();
    }
}
~~~

**LinkedHashMap** preserves order sequence by first appearance in the sorted result. **computeIfAbsent** ensures each order code creates only one accumulator. A row with **sku = null** still keeps an order that has no products, without adding a dummy item to the list.

When aggregating flat data, choose a stable, unique grouping key. If you use a name or mutable attribute, distinct orders could be merged by mistake. In this example, **orderCode** must be guaranteed unique by application data rules and a corresponding constraint.

## 7. Choosing Where to Aggregate Data

| Criterion | Aggregating in Cypher | Aggregating via SDN Mapping | Aggregating in Java Service |
|---|---|---|---|
| Result shape | One record containing nested maps/lists or root with collections | Root and node/relationship collections, including nested lists | DTO or map rows grouped into a view model |
| Primary mechanism | **collect()**, **COLLECT {}**, map projection, **reduce()** | SDN maps nodes/relationships and flattens collections | Using maps/DTOs and grouping structures in Java |
| Ideal use case | Read APIs with fixed structure, needing reduced network payload | Need to hydrate a multi-level entity graph | Complex business logic or specialized output formatting |
| Main risk | Database memory usage, harder-to-maintain Cypher | Returning wrong record shape or missing nodes/relationships | Application memory usage, easy to cause N+1 if querying per group |

Prefer database-side aggregation when the output structure is clear, expresses cleanly in Cypher, and reduces network transfer size. Use SDN mapping when the goal is building an entity graph driven by domain annotations. Aggregate in the service layer when transformation logic is complex or the result is a specialized view model.

Do not load each root and then issue extra queries for each branch or child node. That pattern causes the **N+1 queries** problem: one query fetches the list of roots, followed by an additional query per root or per relationship. Aggregate data in a single query or load in bounded batches.

## 8. Pagination, Limits, and Performance

Multi-level aggregation can produce large results even when the root entity count is small. A customer with thousands of orders, each with hundreds of product lines, can create a huge object graph. Control data volume before expanding branches:

- Filter roots using indexed labels and properties before traversing relationships.
- Limit the number of roots before expanding deep branches; do not place **LIMIT** at the end of a query after multiplying a root across many rows if the goal is paginating roots.
- Bound traversal depth and avoid unbounded variable-length paths on large graphs.
- Return only the properties and relationships that the screen or use case actually needs.
- Use **DISTINCT** when duplicates can arise, but fix the root cause of Cartesian products rather than relying solely on **DISTINCT**.
- For very large results, split into root pages or batches and process incrementally instead of holding the whole graph in memory.
- Use **EXPLAIN** to inspect the plan and **PROFILE** to measure intermediate rows, DB hits, and execution operators.

When paginating, identify the roots first before collecting each root's branches. For example, fetch a page of orders by **orderCode** or timestamp, then use **COLLECT {}** to fetch items for each order. If you apply **LIMIT** after a join that generates multiple rows per root, an order with many items could consume the entire page and drop other roots.

## 9. Common Mistakes

**Returning multiple records for the same root entity.** SDN maps record by record. Collect related nodes and relationships so each root has one record when returning an entity graph.

**Returning Path expecting SDN to auto-hydrate a root entity.** When you need to aggregate multiple branches onto one root, extract **nodes(path)** and **relationships(path)** and collect them. Returning all nodes across paths as separate results is a different goal; choose the result shape based on the root the repository needs to map.

**Collecting independent branches in the same MATCH.** Intermediate rows can grow by the product of element counts in each branch. Aggregate separately using subqueries or appropriate patterns.

**Failing to deduplicate nodes and relationships when flattening multiple paths.** A node can appear in multiple paths. Use **DISTINCT** or **reduce()** with membership checks before returning flat collections.

**Using a DTO projection to receive arbitrary maps.** SDN DTO projections support simple properties, known entities, and collections of them; maps are not among the supported types. Use **Neo4jClient.fetch()** or a custom mapping function when results contain nested maps.

**Confusing an empty collection with null.** The **collect()** function skips null values; **COLLECT {}** does not automatically remove nulls. Filter data when you must ensure lists contain no nulls.

**Aggregating in Java without a stable grouping key.** Choose a unique ID or business key for each root to avoid accidentally merging distinct entities.

**Issuing sub-queries per root.** Avoid looping over nodes and calling a repository method for each one. Use a single query with collections or fetch data in batches.

## 10. Self-Check

1. Why should a custom query returning an entity graph have one record per root entity?
2. How do **collect(r)** and **collect(p)** help SDN construct related relationships and nodes?
3. Why does returning multiple Paths not mean SDN can automatically map the entire graph?
4. When should you use **reduce()** to aggregate nodes and relationships from multiple paths?
5. Why can aggregating independent branches with multiple **COLLECT {}** blocks prevent Cartesian products?
6. When should you use **Neo4jClient** instead of a repository DTO projection?
7. Why should you paginate roots before expanding multi-level relationships?

**Practice Exercise:** Build a query to fetch a customer, their orders, and the products in each order. Write one Cypher version using map projections and **COLLECT {}** to return nested maps, then read it with **Neo4jClient**. Write a second version returning flat order/product rows and group them using **LinkedHashMap** in Java. Compare record counts, network payload size, mapping complexity, and memory usage. Finally, create a multi-branch query prone to Cartesian products, use **PROFILE** to observe intermediate row counts, and fix it by aggregating each branch separately.

## References

- [Spring Data Neo4j — Custom queries and multi-level graph mapping](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
- [Spring Data Neo4j — Neo4jClient and custom result mapping](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
- [Spring Data Neo4j — Multi-level projections](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
- [Neo4j Cypher Manual — COLLECT subqueries](https://neo4j.com/docs/cypher-manual/current/subqueries/collect/)
- [Neo4j Cypher Manual — Aggregating functions](https://neo4j.com/docs/cypher-manual/current/functions/aggregating/)
- [Neo4j Cypher Manual — Map projections](https://neo4j.com/docs/cypher-manual/5/expressions/map-expressions/)
