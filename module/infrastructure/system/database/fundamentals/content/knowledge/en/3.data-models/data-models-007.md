# Graph Model: Nodes, Edges, and Multi-Hop Relationships

> **Lesson placement:** **Data Models** · **DATABASE_FUNDAMENTALS**.  
> **Guiding problem:** an online store needs to find customers, orders, products, and categories connected to one another, even when traversing through multiple intermediate objects.

In database management systems, the relational model represents data primarily through **tables, rows, columns, and foreign keys**. The graph data model places focus on **entities and the connections between them**. When users frequently ask "How is A related to B and through whom or what?", "Is there a path from A to B?", or "Within at most three hops, which objects are reachable?", representing data as a graph can be very natural.

This lesson focuses on the **labeled property graph**, a widely used model in graph databases. We will use **Cypher** syntax from Neo4j for illustration. Other graph query languages or management systems vary in syntax and feature support; the ideas of nodes, edges, properties, and paths remain the core knowledge.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Explain **node/vertex**, **relationship/edge**, **label**, **relationship type**, **properties**, and **path**.
2. Design a small graph from business requirements, clearly expressing the **direction** and **meaning** of relationships.
3. Distinguish **direct (single-hop)** from **indirect (multi-hop)** relationships.
4. Read and write basic Cypher queries using `MATCH`, `WHERE`, `RETURN`, `WITH`, and path patterns.
5. Identify scenarios where a graph database is useful, as well as limits around integrity, performance, concurrency, and operations.
6. Compare the property graph with the relational model and recognize the role of non-relational models in the database ecosystem.

## 2. Problem Statement: Relationships Do Not Live in Just One Table

A store may manage four groups of data:

- **Customers** buy goods.
- **Orders** are placed by customers.
- **Products** appear in orders.
- **Categories** group products.

A question like "Whose order is `O101`?" needs only a single link. However, the following questions require **traversing a chain of connections**:

- Which categories of products has customer `C001` purchased?
- What products have customers `C001` and `C002` both bought?
- From purchase history, are there products bought by customers with similar behavior that `C001` has not bought yet?
- If an account or device is suspected of fraud, which accounts are connected to it within two or three hops?

Those questions can still be solved with SQL and `JOIN` operations (or recursive queries for variable-length paths). What stands out in a graph is that **relationships become first-class citizens of the data model**: relationships have types, directions, and can carry their own properties.

## 3. Components of a Property Graph

### 3.1. Nodes (Vertices) Represent Entities

A **node** is an object requiring identification: a customer, order, product, category, account, device, or location.

Examples:

```text
(:Customer {customerId: 'C001', name: 'Lan'})
(:Order    {orderId: 'O101'})
(:Product  {productId: 'P01', sku: 'KEY-01', name: 'Keyboard'})
```

In the illustrative syntax:

- `Customer`, `Order`, and `Product` are **labels**, helping describe or group nodes by role. A node in Neo4j's model can have multiple labels.
- `customerId`, `name`, and `sku` are **properties**, storing object values.
- `C001`, `O101`, and `P01` are **business IDs** managed by the application. Do not rely on a tool's internal ID as a durable business identifier.

A node can carry many properties, though that does not imply every property is mandatory or unique. To enforce uniqueness or presence of properties, the system needs appropriate constraints or application-layer validation.

### 3.2. Relationships (Edges) Represent Connections

An **edge** links two nodes. In Neo4j's property graph, each relationship has a **start node**, **end node**, **relationship type**, and can carry **properties**.

```text
(:Customer {customerId: 'C001'})-[:PLACED]->(:Order {orderId: 'O101'})

(:Order {orderId: 'O101'})
    -[:CONTAINS {quantity: 1, unitPriceVnd: 450000}]->
(:Product {productId: 'P01'})

(:Product {productId: 'P01'})-[:IN_CATEGORY]->(:Category {categoryId: 'CAT01'})
```

Different edge types answer different questions:

| Edge Type | Direction in Model | Meaning |
|---|---|---|
| `PLACED` | `Customer → Order` | The customer placed the order. |
| `CONTAINS` | `Order → Product` | The order contains a product, with quantity and locked price. |
| `IN_CATEGORY` | `Product → Category` | The product is assigned to a category. |
| `USED_DEVICE` | `Customer → Device` | The account used a device; useful when studying account networks. |

**Edge direction carries meaning.** `Customer -[:PLACED]-> Order` says "customer placed order," not "order placed customer." However, when querying, a user can traverse forward or look backward from an order to its customer. That does not change the stored direction on the edge.

**Edge properties** are useful when values belong to **the interaction**, not solely to either endpoint. For instance, `quantity` and `unitPriceVnd` belong to that product's appearance in the order; the product's current list price belongs on the `Product` node. When catalog prices change, locked order prices stay unchanged.

### 3.3. Paths and Hop Counts

A **path** is a connected sequence of nodes and edges:

```text
Lan (Customer C001)
    ──PLACED──▶ Order O101
                    ──CONTAINS──▶ Mouse (Product P02)
                                      ──IN_CATEGORY──▶ Accessories (CAT01)
```

From Lan to `O101` is **1 hop**; to `P02` is **2 hops**; to `CAT01` is **3 hops**. Hop count counts **edges**, not nodes.

In graph theory, distinguish:

- **Walk:** can revisit a node or edge, depending on definition and tool.
- **Path:** terminology may differ between graph theory and query languages; in many contexts it is a connected sequence subject to non-repeating edge or node rules.
- **Cycle:** a connected sequence returning to its starting node.

When working with a specific DBMS, check the **query pattern's node/edge repetition rules**, rather than assuming every path automatically contains only unique nodes.

### 3.4. One-to-Many, Many-to-Many, and Node Degree

A customer can place many orders; an order contains many products; a product appears in many orders. Graphs represent those relationships directly with edges. **Node degree** is the number of edges connected to a node; one can examine in-degree, out-degree, and total degree.

For example, a popular product can have huge numbers of incoming `CONTAINS` edges. This is a **high-degree node (supernode)**. When multi-hop queries pass through it, intermediate result counts can explode rapidly.

## 4. Designing the Store Graph

We agree on a conceptual schema:

```mermaid
flowchart LR
    C["Customer<br/>customerId, name"] -->|PLACED| O["Order<br/>orderId, placedAt"]
    O -->|"CONTAINS<br/>quantity, unitPriceVnd"| P["Product<br/>productId, sku, name"]
    P -->|IN_CATEGORY| G["Category<br/>categoryId, name"]
```

This is a **conceptual model**, not table-creation DDL. Unlike relational schemas that define foreign keys on columns, here we choose **node labels**, **edge types**, **edge directions**, and **which properties sit on edges**.

We will use the following small dataset:

**Customers**

| ID | Name |
|---|---|
| `C001` | Lan |
| `C002` | Minh |
| `C003` | Hoa |

**Orders and Purchased Products**

| Customer | Order | Products in Order |
|---|---|---|
| Lan | `O101` | `P01` Keyboard, `P02` Mouse |
| Minh | `O102` | `P02` Mouse, `P03` Mousepad |
| Hoa | `O103` | `P03` Mousepad, `P04` Monitor |

**Categories**

| Category ID | Name | Products |
|---|---|---|
| `CAT01` | Accessories | `P01`, `P02`, `P03` |
| `CAT02` | Monitors | `P04` |

For instance, Lan and Minh **share a purchased product `P02` (Mouse)**. Minh also bought `P03` (Mousepad), which Lan has not bought. This will serve as the baseline data for finding product recommendations via multi-hop paths.

## 5. Creating Sample Data with Cypher

Cypher is a graph query language based on **pattern matching**. The snippets below illustrate modern Neo4j. The data-creation commands target an **empty test database**; when re-running, do not reuse `CREATE` to insert duplicate samples.

### 5.1. Creating Identity Constraints

```cypher
CREATE CONSTRAINT customer_id IF NOT EXISTS
FOR (c:Customer) REQUIRE c.customerId IS UNIQUE;

CREATE CONSTRAINT order_id IF NOT EXISTS
FOR (o:Order) REQUIRE o.orderId IS UNIQUE;

CREATE CONSTRAINT product_id IF NOT EXISTS
FOR (p:Product) REQUIRE p.productId IS UNIQUE;

CREATE CONSTRAINT category_id IF NOT EXISTS
FOR (cat:Category) REQUIRE cat.categoryId IS UNIQUE;
```

In Neo4j, an `IS UNIQUE` constraint prevents two nodes **with the same label** from sharing the same non-null ID. It **does not automatically force the property to exist**; enforcing mandatory properties is a separate requirement depending on DBMS features and edition/version. Identity constraints also help queries start from one clear anchor node.

### 5.2. Creating Nodes and Edges

```cypher
CREATE
  (lan:Customer {customerId: 'C001', name: 'Lan'}),
  (minh:Customer {customerId: 'C002', name: 'Minh'}),
  (hoa:Customer {customerId: 'C003', name: 'Hoa'}),

  (o101:Order {orderId: 'O101', placedAt: date('2026-12-01')}),
  (o102:Order {orderId: 'O102', placedAt: date('2026-12-02')}),
  (o103:Order {orderId: 'O103', placedAt: date('2026-12-03')}),

  (p01:Product {
    productId: 'P01', sku: 'KEY-01',
    name: 'Bàn phím', currentPriceVnd: 450000
  }),
  (p02:Product {
    productId: 'P02', sku: 'MOU-01',
    name: 'Chuột', currentPriceVnd: 250000
  }),
  (p03:Product {
    productId: 'P03', sku: 'PAD-01',
    name: 'Lót chuột', currentPriceVnd: 150000
  }),
  (p04:Product {
    productId: 'P04', sku: 'MON-01',
    name: 'Màn hình', currentPriceVnd: 3000000
  }),

  (accessory:Category {categoryId: 'CAT01', name: 'Phụ kiện'}),
  (monitor:Category {categoryId: 'CAT02', name: 'Màn hình'}),

  (lan)-[:PLACED]->(o101),
  (minh)-[:PLACED]->(o102),
  (hoa)-[:PLACED]->(o103),

  (o101)-[:CONTAINS {quantity: 1, unitPriceVnd: 450000}]->(p01),
  (o101)-[:CONTAINS {quantity: 1, unitPriceVnd: 250000}]->(p02),
  (o102)-[:CONTAINS {quantity: 1, unitPriceVnd: 250000}]->(p02),
  (o102)-[:CONTAINS {quantity: 1, unitPriceVnd: 150000}]->(p03),
  (o103)-[:CONTAINS {quantity: 1, unitPriceVnd: 150000}]->(p03),
  (o103)-[:CONTAINS {quantity: 1, unitPriceVnd: 3000000}]->(p04),

  (p01)-[:IN_CATEGORY]->(accessory),
  (p02)-[:IN_CATEGORY]->(accessory),
  (p03)-[:IN_CATEGORY]->(accessory),
  (p04)-[:IN_CATEGORY]->(monitor);
```

After running once, the graph contains **3 customers + 3 orders + 4 products + 2 categories = 12 nodes** and **3 + 6 + 4 = 13 edges**. Each `CONTAINS` edge carries quantity and price at purchase time. The dataset is deliberately minimal: no payments, inventory, refunds, or order cancellations yet.

Quick check:

```cypher
MATCH (n)
RETURN labels(n) AS labels, count(*) AS numberOfNodes
ORDER BY labels;
```

This command groups by the label set of each node. In the sample above, each node carries one label, so the output consists of four groups—`Customer`, `Order`, `Product`, `Category`—with corresponding counts.

## 6. Single-Hop Relationship Queries

**Question:** Which orders did Lan place?

```cypher
MATCH (c:Customer {customerId: 'C001'})-[:PLACED]->(o:Order)
RETURN c.name AS customer, o.orderId AS orderId
ORDER BY orderId;
```

Result:

| customer | orderId |
|---|---|
| Lan | `O101` |

Reading left to right: **find Customer node with ID C001** → follow edge `PLACED` → get `Order` node → return order ID.

**Question:** Whose order is `O101`? You can traverse backward from order to customer:

```cypher
MATCH (o:Order {orderId: 'O101'})<-[:PLACED]-(c:Customer)
RETURN o.orderId AS orderId, c.name AS customer;
```

The `<-` arrow indicates searching toward the **source node** of the `PLACED` edge. The stored edge direction remains `Customer → Order`.

## 7. Multi-Hop Queries: Traversing Intermediate Relationships

### 7.1. Two Hops: Customer → Order → Product

**Question:** Which products did Lan buy?

```cypher
MATCH (c:Customer {customerId: 'C001'})
      -[:PLACED]->(o:Order)
      -[item:CONTAINS]->(p:Product)
RETURN
    o.orderId AS orderId,
    p.productId AS productId,
    p.name AS product,
    item.quantity AS quantity,
    item.unitPriceVnd AS unitPriceVnd
ORDER BY productId;
```

| orderId | productId | product | quantity | unitPriceVnd |
|---|---|---|---:|---:|
| `O101` | `P01` | Bàn phím | 1 | 450000 |
| `O101` | `P02` | Chuột | 1 | 250000 |

This is a **2-hop** pattern. `item` is a variable bound to the `CONTAINS` edge, letting us read properties **of the edge**, not only node properties.

### 7.2. Three Hops: Customer → Order → Product → Category

**Question:** Which product categories has Lan purchased from?

```cypher
MATCH (c:Customer {customerId: 'C001'})
      -[:PLACED]->(o:Order)
      -[:CONTAINS]->(p:Product)
      -[:IN_CATEGORY]->(cat:Category)
RETURN DISTINCT cat.categoryId AS categoryId,
                cat.name AS category
ORDER BY categoryId;
```

The result is only `CAT01 — Phụ kiện` (Accessories). Even though Lan bought two products in this category, `DISTINCT` ensures the category appears once.

To inspect the **paths** themselves, bind a `path` variable:

```cypher
MATCH path = (c:Customer {customerId: 'C001'})
             -[:PLACED]->(:Order)
             -[:CONTAINS]->(:Product)
             -[:IN_CATEGORY]->(cat:Category)
RETURN cat.name AS category,
       length(path) AS hops,
       path
ORDER BY category;
```

Because Lan has two products in category `CAT01`, the query returns **two paths**, each of **3 hops**, even though the category name is the same. `length(path)` counts the number of edges on the path.

### 7.3. Traversing Connections Between Two Customers

**Question:** Are there products that both Lan and Minh purchased?

```cypher
MATCH (a:Customer {customerId: 'C001'})
      -[:PLACED]->(:Order)-[:CONTAINS]->(p:Product)
MATCH (b:Customer {customerId: 'C002'})
      -[:PLACED]->(:Order)-[:CONTAINS]->(p)
RETURN DISTINCT p.productId AS productId,
                p.name AS sharedProduct
ORDER BY productId;
```

Result: **`P02 — Chuột`** (Mouse). Both `MATCH` patterns reuse variable `p`, forcing them to connect to **the same Product node**. That is the difference between "both people bought products in the Accessories category" and "both people actually bought the same product."

If a customer bought the same product across multiple orders, `DISTINCT` or appropriate grouping is needed to avoid duplicate results.

### 7.4. Multi-Hop Product Recommendations

We want to find products that **customers who bought the same product as Lan** have bought, yet **Lan has not bought**. In our sample, Minh and Lan both bought mouse `P02`; Minh also bought mousepad `P03`.

```cypher
// Collect products Lan has already bought.
MATCH (target:Customer {customerId: 'C001'})
      -[:PLACED]->(:Order)-[:CONTAINS]->(owned:Product)
WITH target, collect(DISTINCT owned) AS ownedProducts

// Find other customers who bought a product in common with Lan.
MATCH (target)-[:PLACED]->(:Order)-[:CONTAINS]->(shared:Product)
MATCH (peer:Customer)-[:PLACED]->(:Order)-[:CONTAINS]->(shared)
WHERE peer <> target

// Fetch products those peers bought that Lan has not bought.
MATCH (peer)-[:PLACED]->(:Order)-[:CONTAINS]->(candidate:Product)
WHERE NOT candidate IN ownedProducts

RETURN
    candidate.productId AS productId,
    candidate.name AS candidateProduct,
    count(DISTINCT peer) AS numberOfSimilarCustomers
ORDER BY numberOfSimilarCustomers DESC, productId;
```

Result on sample data:

| productId | candidateProduct | numberOfSimilarCustomers |
|---|---|---:|
| `P03` | Lót chuột | 1 |

This is only a **rudimentary recommendation rule**, not a complete recommender model. Real systems must account for signal quality, purchase recency, privacy, repeat purchases, and product constraints; counting co-buyers also easily biases toward overly popular items.

## 8. Variable-Length Path Queries

Not every question knows the exact hop count upfront. For example: "Starting from customer Lan, within **at most three outgoing edges**, which nodes can be reached?"

Using traditional variable-length syntax commonly seen in Cypher:

```cypher
MATCH path = (c:Customer {customerId: 'C001'})-[*1..3]->(v)
RETURN
    labels(v) AS destinationLabels,
    properties(v) AS destinationProperties,
    length(path) AS hops
ORDER BY hops
LIMIT 20;
```

In our sample dataset, reachable targets are:

- **1 hop:** order `O101`.
- **2 hops:** products `P01` and `P02`.
- **3 hops:** category `CAT01`, via **two distinct paths**.

`*1..3` expresses a path length range from 1 to 3 edges. **This is a traditional syntax example; newer Cypher/Neo4j versions may recommend newer quantified path pattern syntax.** When implementing, check the exact syntax for your target version. In real queries, **constrain hop counts, direction, and relationship types** as specifically as possible, since `[*1..3]` does not restrict edge types.

Key distinctions:

| Pattern | Meaning |
|---|---|
| `[:PLACED]->` | Traverse exactly one `PLACED` edge in the outgoing direction. |
| `<-[:PLACED]-` | Traverse backward along an incoming `PLACED` edge. |
| `-[:PLACED]-` | Match a `PLACED` edge, ignoring direction during the query. |
| `[*1..3]` | Traverse one to three edges without restricting relationship type. |
| `length(path)` | Count the number of edges in a matched path. |

Checking **reachability**, finding the **shortest path**, detecting cycles, and identifying central nodes are common graph problems. With **unweighted** edges, a breadth-first search (**BFS**) idea finds the fewest hops; with non-negative weighted edges, algorithms such as **Dijkstra** optimize total weight. These are algorithmic principles; exact query or procedure calls depend on the tool.

**The shortest path by hop count is not necessarily the cheapest or most business-meaningful path.** For instance, a shipping route with fewer legs might cost more than one with more legs. Weights, direction, allowed edge types, target criteria, and cycle-exclusion rules must all be defined.

### When Do Multi-Hop Queries Become Expensive?

If each step branches across roughly `d` outgoing edges on average, potential paths over `k` hops can grow around `d^k` in the worst case. This is an intuition for **branching explosion**, not an exact cost formula for every database.

Ways to control cost include: starting from a **precisely identified anchor node**, bounding `k`, restricting edge types, filtering early, avoiding supernodes when unnecessary, returning only needed fields, and inspecting the **execution plan** before running heavy queries.

## 9. From the Relational Model to the Graph Model

For the same store data, a relational model might have tables:

- `customers(customer_id, name)`
- `orders(order_id, customer_id)`
- `order_items(order_id, product_id, quantity, unit_price_vnd)`
- `products(product_id, category_id, name, ...)`
- `categories(category_id, name)`

To answer "Which categories of products has Lan purchased?", SQL can express:

```sql
SELECT DISTINCT cat.category_id, cat.name
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
JOIN order_items AS oi ON oi.order_id = o.order_id
JOIN products AS p ON p.product_id = oi.product_id
JOIN categories AS cat ON cat.category_id = p.category_id
WHERE c.customer_id = 'C001';
```

Conceptually equivalent Cypher:

```cypher
MATCH (:Customer {customerId: 'C001'})
      -[:PLACED]->(:Order)
      -[:CONTAINS]->(:Product)
      -[:IN_CATEGORY]->(cat:Category)
RETURN DISTINCT cat.categoryId, cat.name;
```

Both can return **`CAT01 – Accessories`**. There is no basis to conclude that SQL is always slower than a graph just because there are multiple `JOIN`s: performance depends on data volume, indexes, selectivity, storage layout, and execution plans.

| Criterion | Relational Model | Property Graph Model |
|---|---|---|
| Core building blocks | Tables, rows, keys, joins | Nodes, directed/typed edges, properties, paths |
| Many-to-many relationships | Usually via junction tables | Expressed with multiple edges, optionally carrying properties |
| Multi-hop path questions | Multiple `JOIN`s or recursive queries | Path patterns and edge traversals |
| Large-scale aggregations | SQL, grouping, aggregation; typically strong and ubiquitous | Can aggregate, though must be benchmarked per engine and query |
| Referential constraints | Foreign keys and table constraints relatively explicit | Actual connections between nodes; edge count/label rules may need extra checks |
| Evolving relationship types | Add tables/columns/links depending on design | Can add edge types; still need conventions and schema management |
| Common strengths | Structured transactions and reporting | Complex relationship queries, paths, cluster or link discovery |

Notably, **choosing a graph database does not automatically eliminate the need for normalization, integrity, and transactions**. For instance, if an order must have at most one `PLACED` edge from exactly one customer, the system must **design and enforce** that rule. Multiplicity rules or label-pairing constraints are not automatically enforced merely by defining an edge type.

A graph model can serve as the **primary data store** for problems centered on relationship networks, or as a **supplementary read model** synchronized from a relational database to optimize multi-hop queries. When two stores exist, define the source of truth, sync latency, and error-handling procedures.

## 10. Property Graph vs. RDF / Knowledge Graph

Not every "graph database" organizes data the same way.

| Concept | Labeled Property Graph | RDF / Semantic Graph |
|---|---|---|
| Unit of representation | Nodes and edges that can carry properties | **Subject–predicate–object** triples |
| Expressing entity types | Typically via **labels** | Typically via `rdf:type` and vocabularies/ontologies |
| Data attached to relationships | Properties can sit directly on edges | Techniques exist for statement metadata, depending on standard/tool |
| Example query languages | Cypher, Gremlin depending on platform | SPARQL |
| Typical use cases | Interactive queries, paths, entity interactions | Knowledge integration, linked data, semantic reasoning |

Both represent data based on relationship networks. **Knowledge graph** is also a broad term for systems representing entities and knowledge; it is not tied by default to a single engine or format.

## 11. Designing Well: Identity, Edges, Constraints, and Consistency

### 11.1. Choosing Nodes and Edges from Business Facts

Check three questions whenever designing:

1. **Does the object exist independently?** If yes, it is usually a candidate node: `Customer`, `Product`.
2. **Does the information belong to a connection?** When a customer places an order, edge `PLACED` expresses the customer–order link event; `quantity` belongs to the order–product relationship.
3. **Do you need to query from multiple directions?** If one account uses multiple devices and one device appears across multiple accounts, modeling `Device` as a node enables bidirectional queries.

Do not turn every field into a node: a value used only for display or simple filtering, such as `Product.name`, is usually a property. Conversely, something with complex independent connections (like `Supplier` or `Device`) is often worth separating into its own node.

### 11.2. Distinguishing Edges from Lifecycle Events

A payment attempt has an ID, status, provider response, retry capability, and its own history. In that case, modeling `Payment` as a **separate node** connected to `Order` via `HAS_PAYMENT` is usually clearer than cramming an entire payment lifecycle into an unidentifiable edge.

Similarly, if an order can contain multiple lines of the same product with different options or promotions, using an **`OrderLine` node** with its own ID is worth considering:

```text
(Order O101)-[:HAS_LINE]->(OrderLine L001)-[:FOR_PRODUCT]->(Product P01)
```

The `Order -[:CONTAINS {quantity, unitPriceVnd}]-> Product` model earlier intentionally assumed one line per order–product pair to focus on graph structure.

### 11.3. Preventing Uncontrolled Duplicate Data

`CREATE` inserts new nodes/edges. To find or create a node by ID, `MERGE` can be used:

```cypher
MERGE (p:Product {productId: 'P05'})
ON CREATE SET
    p.sku = 'CAM-01',
    p.name = 'Webcam',
    p.currentPriceVnd = 990000
RETURN p.productId, p.name;
```

`MERGE` matches an existing pattern or creates it; it **cannot replace a uniqueness constraint** if duplicates must be prevented under concurrent transactions. Also, if node `P05` already exists, `ON CREATE SET` will not update its name or price: this must be decided explicitly in synchronization workflows.

Relationships can also be duplicated if every run executes `CREATE`. Choose a business key for **repeatable events** and organize updates inside transactions. For payments or inventory holds, enforce rules at the business and transaction layers rather than relying solely on graph shape.

### 11.4. Deleting and Changing Connections

Deleting a node with attached edges requires deciding **what happens to connected edges**. For example, in Neo4j, `DETACH DELETE` deletes both the node and its incident edges; this is inappropriate for casually deleting a customer who already has order history.

Operational data needs retention, anonymization, or controlled deletion policies, access control, and auditing. Operations involving orders, payments, and inventory still must satisfy ACID properties where the DBMS provides appropriate transactions.

## 12. Indexes and Optimizing Graph Queries

Each multi-hop query typically has two parts:

**(1) Finding the anchor node.** For instance, finding `Customer {customerId: 'C001'}`. Uniqueness constraints/indexes on `customerId` narrow the starting node set.

**(2) Traversing relationships.** Moving from customer to order, order to product, then to category. The number of expanded edges and traversal depth heavily drive cost.

In Neo4j, execution plans can be inspected:

```cypher
EXPLAIN
MATCH (c:Customer {customerId: 'C001'})-[:PLACED]->(o:Order)
RETURN o.orderId AS orderId;
```

`EXPLAIN` shows the plan without executing the query; `PROFILE` executes it and provides actual runtime statistics. With large datasets, inspect intermediate row counts, edge expansion steps, query starting points, and filter selectivity.

Key principles:

- **Have clear anchor keys:** start from specific nodes rather than scanning all nodes.
- **Bound traversal depth:** do not traverse the whole graph when requirements specify at most three hops.
- **Specify direction and edge types:** `PLACED`, `CONTAINS`, and `IN_CATEGORY` express semantics and prune irrelevant paths.
- **Watch out for supernodes:** a generic category or ultra-popular product can generate enormous path counts.
- **Use `DISTINCT` appropriately:** path count does not necessarily equal unique target node count. Deduplicate only when unique nodes are desired.
- **Measure on realistic data:** hop count, selectivity, degree distribution, memory, and storage layout strongly impact outcomes.

A large graph does not automatically run every query faster than relational tables. Simple queries like "total quantity sold per month" may fit SQL / an analytic warehouse better.

## 13. Typical Applications of Multi-Hop Relationships

| Problem | Possible Nodes and Edges | Question |
|---|---|---|
| Product recommendations | Customer – Order – Product | What additional products did people with similar purchase behavior choose? |
| Fraud risk detection | Account – Device – PaymentMethod | Do two accounts share devices/payment methods across multiple layers of links? |
| System dependency analysis | Service – Database – Queue | If one service fails, which components can be impacted across dependency links? |
| Knowledge network | Person – Organization – Project | Which projects is a person connected to via organizations, roles, or co-authors? |
| Supply chain | Supplier – Part – Product | If a supplier halts, which products are impacted across multiple tiers? |
| Routing | Location – Route | Is there a path to the destination? Fewest legs or lowest total cost? |

For fraud, **having a connecting path does not automatically imply misconduct**: legitimate users can share devices or addresses. Models must combine business evidence, relationship weights, and investigation workflows.

## 14. Practice Exercises

**Exercise 1 — Counting Hops.** How many nodes and edges are in the path `Customer C001 → Order O101 → Product P02 → Category CAT01`?

<details>
<summary>Answer</summary>

There are **4 nodes** and **3 edges**, i.e., **3 hops**.

</details>

**Exercise 2 — Predicting Query Output.** In the sample dataset, which customers have bought `P03` (Mousepad)?

```cypher
MATCH (c:Customer)-[:PLACED]->(:Order)-[:CONTAINS]->(p:Product)
WHERE p.productId = 'P03'
RETURN DISTINCT c.customerId, c.name
ORDER BY c.customerId;
```

<details>
<summary>Answer</summary>

`C002` (Minh) and `C003` (Hoa).

</details>

**Exercise 3 — Placing Properties Correctly.** Should `unitPriceVnd` on the `CONTAINS` edge be replaced by always reading `Product.currentPriceVnd`?

<details>
<summary>Answer</summary>

**No.** Price in an order is the historical price locked at purchase time; the product's current catalog price can change.

</details>

**Exercise 4 — Distinguishing Two Questions.** Why does the query "two customers bought the **same product**" differ from "two customers bought products in the **same category**"?

<details>
<summary>Answer</summary>

"Same product" requires both paths to meet at **one Product node**. "Same category" only requires meeting at a shared **Category node** and may involve two different products.

</details>

**Exercise 5 — Ensuring Integrity.** If an order must belong to exactly one customer, is merely creating a `PLACED` edge enough to guarantee two customers cannot link to that order?

<details>
<summary>Answer</summary>

**Not yet.** Additional business checks or suitable constraint mechanisms are needed to enforce allowed edge counts and handle concurrent writes. An edge type alone does not enforce an "exactly one" rule.

</details>

**Exercise 6 — Choosing a Model.** An application only has customers, orders, and products, mostly creates orders and aggregates revenue, and has no complex multi-hop queries. Is a graph database mandatory?

<details>
<summary>Answer</summary>

**No.** A relational database with junction tables, foreign keys, transactions, and indexes can serve this well. Base the decision on query shapes and real operational requirements.

</details>

## 15. Graph Model Design Checklist

Before deploying a graph dataset, verify:

1. **Entities:** what object does each node label represent? Which business ID is unique?
2. **Relationships:** do edge type names have clear verbs/meanings? From which node to which node does direction point?
3. **Properties:** does information belong on a node, on an edge, or on an event needing its own node?
4. **Invariants:** which rules must hold, e.g., each order belongs to exactly one customer? Which constraints or transactions enforce them?
5. **Queries:** do you need ID lookups, single-hop, multi-hop, shortest path, or aggregations?
6. **Bounds:** can traversal depth, edge types, starting anchors, and result counts be bounded?
7. **Operations:** how will backups, permissions, slow-query inspection, logging, and syncing with other systems work?
8. **Tool choice:** is relational SQL, graph, document, or a hybrid model best suited for the workload and data volume?

## 16. Core Takeaways

**Nodes** represent objects; **edges** represent connections and can carry properties; **paths** are sequences of edges connecting nodes. A **multi-hop** query follows indirect links, such as `Customer → Order → Product → Category` to answer which categories a customer bought from.

The graph model is especially valuable when **the structure and meaning of connections** drive lookups: multi-hop relationship discovery, pathfinding, dependency networks, or network-based recommendations. Within **DATABASE_FUNDAMENTALS**, it is a design option **complementary to the relational model**. Whether using tables or a graph, the designer must still define sound business rules, integrity constraints, transactions, indexes, and data operations.
