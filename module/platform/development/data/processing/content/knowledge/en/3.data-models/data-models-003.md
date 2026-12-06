# Tabular Data, Nested Structures, and Graphs

> **Chapter:** Data Models  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation, combining Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while addressing state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe **tabular data**, **nested/hierarchical structures**, and **graphs** using the same business example.
2. Distinguish **data representation** from **storage technology** and **pipeline execution mode**: a relational database can store JSON, and graph edges can live inside a table.
3. Identify keys, relationships, schemas, field requiredness, and cardinality for each model.
4. Transform deliberately between models—specifically **flatten/explode**, **join**, and building an **edge list/adjacency list**—without double-counting or losing information.
5. Use Java Collections and the Stream API to process data, recognizing when state, time windows, partitioning, and recovery mechanisms are needed when moving to distributed batch or streaming.
6. Verify results using invariants: identity preservation, monetary conservation, cardinality checks, and detection of anomalous edges or states.

## 2. One Business Domain, Three Ways to View Data

Consider a sales system with **customers**, **orders**, **order line items**, and **customer referral relationships**.

Suppose the dataset has two orders:

| Order | Customer | Occurrence time (UTC) | Line item | Value |
| --- | --- | --- | --- | ---: |
| O100 | C1 | 10:00:05 | P1 × 2 × 100.000 VND | 200.000 VND |
| O100 | C1 | 10:00:05 | P2 × 1 × 50.000 VND | 50.000 VND |
| O101 | C2 | 10:00:50 | P1 × 1 × 100.000 VND | 100.000 VND |

There are **2 orders**, **3 line items**, and total line-item value is **350.000 VND**. The example assumes all values are valid and already unified in VND; this is the **line-item order value**, not automatically the settled payment amount.

Customer referral relationships are represented by three directed edges:

- C1 referred C2.
- C2 referred C3.
- C3 referred C1.

All three representations coexist:

~~~mermaid
flowchart LR
    subgraph "Tabular data"
      T["orders(order_id, customer_id, occurred_at)\norder_items(order_id, sku, qty, unit_price)"]
    end
    subgraph "Nested structure"
      N["{orderId, customerId, items:[...]}"]
    end
    subgraph "Graph"
      G["(C1) → (C2) → (C3) → (C1)"]
    end
    T <-->|"Rule-based transformation"| N
    T <-->|"Nodes/edges and relationships"| G
~~~

**No single model is always best.** For "revenue per minute", tables or event aggregations fit well; for "fetch an entire order with its items", nested structures are convenient; for "which customers are indirectly connected to C1 across multiple referral hops", graphs naturally express path queries.

Note: a **data model** answers "how information is organized and related"; **batch, micro-batch, and streaming** answer "when and how data is processed". You can apply all three execution strategies to the same model.

## 3. Tabular Data: Rows, Columns, Keys, and Relationships

### 3.1. Basic Structure

Tabular form organizes data into **rows** and **columns**. Each column has a name, type, and meaning; each row represents an entity, an event, or a relationship at a defined **grain**.

A minimal relational design:

~~~sql
-- Illustrative schema description; exact syntax may vary by DBMS.
CREATE TABLE orders (
    order_id      VARCHAR(32) PRIMARY KEY,
    customer_id   VARCHAR(32) NOT NULL,
    occurred_at   TIMESTAMP NOT NULL
);

CREATE TABLE order_items (
    order_id        VARCHAR(32) NOT NULL,
    line_no         INT NOT NULL,
    sku             VARCHAR(32) NOT NULL,
    quantity        INT NOT NULL,
    unit_price_vnd  BIGINT NOT NULL,
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id) REFERENCES orders(order_id),
    CHECK (quantity > 0),
    CHECK (unit_price_vnd >= 0)
);
~~~

The key distinctions are:

- **Grain of `orders`:** one row per **order**.
- **Grain of `order_items`:** one row per **line item within an order**.
- **Key `orders.order_id`:** unique identifier of the order.
- **Key `(order_id, line_no)`:** identifies a line item within an order; `sku` alone is insufficient because one SKU can appear in many orders, or even on multiple lines of the same order.
- **Foreign key `order_items.order_id`:** indicates which order each line item belongs to.

Sample data:

**Table `orders`**

| order_id | customer_id | occurred_at (UTC) |
| --- | --- | --- |
| O100 | C1 | 10:00:05 |
| O101 | C2 | 10:00:50 |

**Table `order_items`**

| order_id | line_no | sku | quantity | unit_price_vnd |
| --- | ---: | --- | ---: | ---: |
| O100 | 1 | P1 | 2 | 100000 |
| O100 | 2 | P2 | 1 | 50000 |
| O101 | 1 | P1 | 1 | 100000 |

This design avoids repeating full order information on every product line. When analyzing by line item, we **join** the parent and child tables.

### 3.2. Joins and the Row-Multiplication Trap

Example summing line-item values per order:

~~~sql
SELECT
    o.order_id,
    SUM(i.quantity * i.unit_price_vnd) AS total_vnd
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.order_id
GROUP BY o.order_id;
~~~

The result is O100 = 250000 VND and O101 = 100000 VND. However, after the join, there are **3** rows because O100 has **2 line items**. Therefore:

~~~sql
-- This is the row count after join, NOT the number of orders.
SELECT COUNT(*) AS rows_after_join
FROM orders o JOIN order_items i ON i.order_id = o.order_id;
-- 3

-- To count orders that have items, count distinct order keys.
SELECT COUNT(DISTINCT o.order_id) AS orders_with_items
FROM orders o JOIN order_items i ON i.order_id = o.order_id;
-- 2
~~~

If the requirement is to count **all orders**, including orders without any line items yet, start from `orders` or use an appropriate join such as `LEFT JOIN`. An `INNER JOIN` drops orders that have no child rows.

**Rule of thumb:** after every join, verify **cardinality**: one-to-one, one-to-many, many-to-one, or many-to-many. A poorly constrained join can increase row counts and **multiply total monetary sums** even when the raw data has no duplicates.

### 3.3. Strengths and Limitations

**Suitable when** data has a relatively clear schema, requires filtering/sorting/grouping/joining by fields, aggregate queries, or key constraints. SQL, data warehouse tables, and `List<Record>` in Java all embody a row/column perspective.

**Watch out when** an object has many nested levels, the schema changes frequently, or queries traverse paths across an unbounded number of relationships. Tabular forms can still handle these, but may require numerous joins, bridge tables, or recursive queries.

Tabular format is **not synonymous with normalized data**: a wide table can repeat customer details on every row, a table can contain JSON columns, and an aggregated table can have a different grain from source data.

## 4. Nested Structures: Objects Containing Objects, Lists, and Attributes

### 4.1. JSON Example

An order can be transmitted as a JSON document:

~~~json
{
  "orderId": "O100",
  "customerId": "C1",
  "occurredAt": "2026-11-29T10:00:05Z",
  "currency": "VND",
  "items": [
    {"lineNo": 1, "sku": "P1", "quantity": 2, "unitPriceVnd": 100000},
    {"lineNo": 2, "sku": "P2", "quantity": 1, "unitPriceVnd": 50000}
  ]
}
~~~

Here `items` is an **array of objects**; all line items reside within the boundary of a single order. This organization suits APIs returning "order details", JSON or Avro/Protobuf documents with nested fields, and events carrying required child data.

Unlike two separate tables `orders` and `order_items`, nested data preserves the **parent object boundary** directly in its structure, so readers do not need an extra join to obtain an order's line items.

A structure can nest multiple levels: `order → shipments[] → packages[] → items[]`. The deeper the nesting, the more carefully counts and semantics over child elements must be handled.

### 4.2. Object, Array, Null, Missing, and Empty

The following values are **not synonymous**:

| JSON | Possible semantics | Action to define |
| --- | --- | --- |
| `"items": []` | Product list present, currently zero items | Are empty orders allowed or not? |
| `"items": null` | Field present with no value | Does the contract allow null or route to error? |
| Missing `items` key | Producer omitted field, possibly a different schema version | Apply default, wait for enrichment, or quarantine? |
| `"quantity": 0` | Quantity equals 0 | Valid or a constraint violation? |
| `"unitPriceVnd": "100000"` | Price is a string instead of a number | Controlled type conversion or reject? |

Do not automatically turn every missing or null field into `0`. In data analysis, **"unknown" differs from "zero"**; inserting an incorrect default can corrupt reports without throwing an exception.

### 4.3. Flatten / Explode

**Flattening** turns elements inside an object into flat rows. For O100 and O101, the result can be:

| order_id | customer_id | line_no | sku | quantity | line_amount_vnd |
| --- | --- | ---: | --- | ---: | ---: |
| O100 | C1 | 1 | P1 | 2 | 200000 |
| O100 | C1 | 2 | P2 | 1 | 50000 |
| O101 | C2 | 1 | P1 | 1 | 100000 |

To achieve this cleanly, the transformation must:

1. Preserve the **parent key** (`orderId`) and **child line key** (`lineNo`), not just `sku`.
2. Emit one row **per element** in `items[]`.
3. Repeat needed parent attributes, such as `customerId` and `occurredAt`, **deliberately**.
4. Compute `lineAmount = quantity × unitPrice` using the chosen monetary type; handle overflow, invalid types, and currency units.
5. Specify how orders with `items=[]` are handled: standard explode produces zero child rows, so if order counts must be retained, store a separate `orders` set or apply controlled outer explode/left join.

**Row-multiplication trap when exploding multiple arrays:**

~~~json
{
  "orderId": "O100",
  "items": [{"sku": "P1"}, {"sku": "P2"}],
  "coupons": [{"code": "A"}, {"code": "B"}, {"code": "C"}]
}
~~~

If you explode `items[]` and then explode `coupons[]` directly on the same record, you can generate **2 × 3 = 6 rows**. Summing money per row will then triple the total unless the grain is redesigned. The safe approach is usually to **split into independent child tables**, or aggregate each array before joining on `orderId`; only use a Cartesian product when the business requirement explicitly calls for all item-coupon pairs.

### 4.4. Denormalization/Re-nesting and Lossless Transformations

From `orders` + `order_items`, you can reconstruct order JSON by grouping rows by `orderId` and sorting by `lineNo`. However, for accurate reconstruction, you must preserve:

- Parent keys, required ordering, or per-element array keys.
- Distinctions between an empty list, null, and a missing field **if they carry business meaning**.
- Schema/version, timestamp formats, currency units, and selective fields dropped during flattening.
- Cardinality semantics: one line item must not turn into two rows or be dropped because a join lacked a key.

Therefore, flattening is typically a **one-to-many transformation**, not merely column renaming; it can lose information if key metadata is not preserved.

## 5. Graphs: Nodes, Edges, and Paths

### 5.1. Graph Structure

A graph model represents data through:

- **Node (vertex):** an entity such as a customer, product, account, or device.
- **Edge:** a relationship between nodes; can be **directed** or **undirected**, with relationship labels/types, properties, and validity intervals.
- **Path:** a sequence of connected nodes/edges used to query direct or indirect links.

In our example, directed edges `C1 → C2`, `C2 → C3`, `C3 → C1` represent the **"referral"** relationship. The path C1 → C2 → C3 has **two edges**. Edge C3 → C1 forms a **cycle**.

~~~mermaid
flowchart LR
    A["C1"] -->|"referred"| B["C2"]
    B -->|"referred"| C["C3"]
    C -->|"referred"| A
~~~

Do not arbitrarily reverse direction: if `C1 → C2` means C1 referred C2, that **does not mean** C2 referred C1.

A graph can also be a **multigraph** with multiple edges between the same pair of vertices differing in type or timestamp. Keeping only `(from, to)` can lose "which referral event" or "under which campaign".

### 5.2. Edge List and Adjacency List

You can store the graph itself in an **edge table**:

| from_customer_id | to_customer_id | relation |
| --- | --- | --- |
| C1 | C2 | REFERRAL |
| C2 | C3 | REFERRAL |
| C3 | C1 | REFERRAL |

Or organize it as an **adjacency list**:

~~~text
C1 -> [C2]
C2 -> [C3]
C3 -> [C1]
~~~

These are two **representations of the same graph**; a specialized graph database is not strictly required. From an edge table, you can group by `from_customer_id` using Java's `Collectors.groupingBy`. From an adjacency list, you can run BFS/DFS to find reachable vertices.

Typical graph questions include:

| Question | Way of thinking |
| --- | --- |
| Who was directly referred by C1? | Outgoing neighbors from C1, one edge |
| Who can C1 connect to within at most 2 hops? | Traverse paths limited to 2 edges |
| Are there any referral loops? | Cycle detection |
| Which two accounts share a device? | Path account → device ← account |
| Clusters of strongly related accounts? | Connected components/communities, per definition |

**Pitfall:** a node with many neighbors can generate huge numbers of paths; unbounded-depth queries on large graphs risk combinatorial explosion. Specify **edge types, direction, max depth, validity window, result limits, and business objective**.

### 5.3. Safe Cycle Traversal

With edges C1 → C2 → C3 → C1, a traversal without a `visited` set will loop forever. Standard BFS:

1. Start at C1, add C1 to the queue and the seen set.
2. Pop a node from the queue and iterate over its outgoing edges.
3. Enqueue only **unseen** adjacent nodes.
4. Continue until the queue is empty or depth/result limits are reached.

The set of reachable nodes **including the start node** is `{C1, C2, C3}`. If the question asks for "other connected customers", **exclude C1 at reporting time**, not in the cycle-avoidance mechanism.

For an in-memory graph stored as an adjacency list, BFS over a component has time complexity roughly **O(V + E)** in visited vertices V and edges E; in distributed systems, cross-partition messaging, state storage, and high-degree nodes introduce additional challenges.

### 5.4. Time and Edge Reliability

A relationship "customer A referred B" can arise from an event, be revoked, or be corrected. An analytical system must distinguish:

- **Current snapshot:** edges still valid at query time.
- **Historical graph:** edges valid at a given business time (`validFrom`, `validTo`).
- **Change stream:** edge add/delete/update events, which may arrive late or be replayed.

When querying relationships as of an order's occurrence time, using the current graph can yield false conclusions about the past. Likewise, do not interpret a `usesSameDevice` edge as proof that two customers are the same person; an edge only means what the **source's definition and quality** support.

## 6. Comparison Table and Model Selection Rules

| Criterion | Tabular | Nested | Graph |
| --- | --- | --- | --- |
| **Unit of organization** | Rows/columns, explicit grain | Root object and child fields/arrays | Nodes/edges/properties |
| **Relationships** | Primary/foreign keys, joins | Containment (parent-child), ID references | Directed/typed edges, paths |
| **Natural operations** | Filtering, group-by, aggregation, joins | Reading/writing whole objects, tree processing | Finding connections, neighbors, paths, cycles |
| **Schema changes** | Often requires managing columns and constraints | Easy to add optional fields, must still version | Easy to add edge/node types, must manage semantics |
| **Correctness risks** | Join multiplication, unclear grain | Explode loses parent, multiplies rows, null/missing | Wrong edge direction, cycles, path explosion |
| **Key checks** | Unique key, foreign key, cardinality, sums | Element counts, parent-child keys, aggregate conservation | Node/edge IDs, type/direction/time, traversal limits |
| **Example** | Total value by customer/time | Order API payload with `items[]` | Referral or shared-device network |

**Do not tie a model to a specific vendor or file format.** Tables can live in SQL, CSV, or Parquet; nested data can live in JSON/Avro or struct/array columns; graphs can live in edge tables, Java memory, or graph databases. Models and tools are chosen based on **query patterns, scale, data constraints, and operational capabilities**.

A real-world pipeline often combines all three:

~~~text
Nested JSON events (raw)
  -> validate schema + normalize units/time
  -> split order + order_items into tables by grain
  -> filter and join reference data
  -> aggregate by customer and event-time window
  -> emit customer/referral edges from valid events
  -> traverse graph to detect relationship patterns for review
  -> write results with keys, versions, and lineage
~~~

## 7. Java 17: From Nested Orders to Tables, From Edges to Graphs

The following example **runs in a single JVM** using Collections and the Stream API. We use records to represent nested orders, `flatMap` to create item rows, `groupingBy` to build an adjacency list, and BFS to traverse a cyclic graph.

~~~java
import java.time.Instant;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class DataModelsExample {
    record Item(int lineNo, String sku, int quantity, long unitPriceVnd) {
        Item {
            if (lineNo < 1 || sku == null || sku.isBlank()
                    || quantity <= 0 || unitPriceVnd < 0) {
                throw new IllegalArgumentException("Invalid item");
            }
        }

        long amountVnd() {
            return Math.multiplyExact(quantity, unitPriceVnd);
        }
    }

    record Order(
        String orderId,
        String customerId,
        Instant occurredAt,
        List<Item> items
    ) {
        Order {
            if (orderId == null || orderId.isBlank()
                    || customerId == null || customerId.isBlank()
                    || occurredAt == null || items == null) {
                throw new IllegalArgumentException("Invalid order");
            }
            items = List.copyOf(items);
        }
    }

    record ItemRow(
        String orderId,
        String customerId,
        Instant occurredAt,
        int lineNo,
        String sku,
        long amountVnd
    ) {}

    record Referral(String fromCustomerId, String toCustomerId) {}

    static Set<String> reachable(
        String start,
        Map<String, List<String>> adjacency
    ) {
        Set<String> visited = new LinkedHashSet<>();
        Deque<String> queue = new ArrayDeque<>();
        visited.add(start);
        queue.addLast(start);

        while (!queue.isEmpty()) {
            String current = queue.removeFirst();
            for (String next : adjacency.getOrDefault(current, List.of())) {
                if (visited.add(next)) {
                    queue.addLast(next);
                }
            }
        }
        return visited;
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order(
                "O100", "C1", Instant.parse("2026-11-29T10:00:05Z"),
                List.of(
                    new Item(1, "P1", 2, 100_000),
                    new Item(2, "P2", 1, 50_000)
                )
            ),
            new Order(
                "O101", "C2", Instant.parse("2026-11-29T10:00:50Z"),
                List.of(new Item(1, "P1", 1, 100_000))
            )
        );

        // Grain: one row per line item, NOT per order.
        List<ItemRow> rows = orders.stream()
            .flatMap(order -> order.items().stream().map(item ->
                new ItemRow(
                    order.orderId(),
                    order.customerId(),
                    order.occurredAt(),
                    item.lineNo(),
                    item.sku(),
                    item.amountVnd()
                )
            ))
            .toList();

        // In this example: orderIds are assumed unique.
        long uniqueOrders = orders.stream()
            .map(Order::orderId)
            .distinct()
            .count();

        Map<String, Long> totalByCustomer = rows.stream()
            .collect(Collectors.toMap(
                ItemRow::customerId,
                ItemRow::amountVnd,
                (a, b) -> Math.addExact(a, b),
                TreeMap::new
            ));

        List<Referral> edges = List.of(
            new Referral("C1", "C2"),
            new Referral("C2", "C3"),
            new Referral("C3", "C1")
        );

        Map<String, List<String>> adjacency = edges.stream()
            .collect(Collectors.groupingBy(
                Referral::fromCustomerId,
                Collectors.mapping(
                    Referral::toCustomerId,
                    Collectors.toList()
                )
            ));

        System.out.println("Order count: " + uniqueOrders);
        System.out.println("Item rows: " + rows.size());
        System.out.println("Total by customer: " + totalByCustomer);
        System.out.println("Reachable from C1: " + reachable("C1", adjacency));
    }
}
~~~

Output:

~~~text
Order count: 2
Item rows: 3
Total by customer: {C1=250000, C2=100000}
Reachable from C1: [C1, C2, C3]
~~~

Here:

- `flatMap` is the **`items[]` explode** operation: one `Order` emits multiple `ItemRow`s.
- `distinct().count()` counts **unique order keys**, whereas `rows.size()` is the **number of line items**.
- `Collectors.toMap` includes a merge function summing per customer; `Math.addExact` throws on `long` overflow. The example uses integer VND; if the domain involves fractional amounts or multiple currencies, use an exact numeric type and unit specified by the contract.
- `groupingBy` and `mapping` convert an **edge list** into an **adjacency list**.
- `LinkedHashSet` preserves node discovery order in BFS, and `visited.add(next)` ensures **termination** in the presence of cycles.
- `List.copyOf` makes an unmodifiable copy of the item list, reducing bugs from external list mutation after order creation.

**Intentional limitations of the example:** the program does not connect to external sources, parse JSON, handle duplicate orders or order revisions, persist checkpoints, or compute across distributed nodes. It demonstrates transformations over a finite collection; `java.util.stream.Stream` is **not synonymous** with an event streaming system.

## 8. Designing Pipelines Around Data Models

### 8.1. Normalization and Filtering

Before converting between shapes, define the **data contract**:

| Condition | Tabular | Nested | Graph |
| --- | --- | --- | --- |
| Identifiers | `orderId` and `(orderId,lineNo)` unique within scope | Parent `orderId` and child `lineNo` | `nodeId`, `edgeId`, or appropriate edge key |
| Required fields | `NOT NULL` or validation | Missing/null/empty distinguished | Edge endpoints must refer to valid nodes per policy |
| Types / units | Quantities, VND, UTC | JSON types, child fields, schema version | Edge type, direction, weight, timestamp |
| Auditability | Source row, key, version | Raw payload, field path | Edge source, version, validity interval |
| Invalid data | Reject or quarantine | Missing fields, wrong types, malformed arrays | Self-loops, orphan nodes, wrong direction, invalid edges |

Not all self-loops are invalid: "an account linked to itself" may be forbidden, whereas cycles in certain business graphs are legitimate. **Constraints must come from relationship semantics**, not from a blanket graph rule.

### 8.2. Batch and Streaming Differ in How They Maintain State

In **batch**, a program can read a full snapshot of orders and items within a closed scope, validate keys, compute totals, and write results. When data is corrected, you can **re-run the partition** according to source versions and backfill policies.

In **micro-batch**, order events may arrive across small batches. An order might appear in batch 1 and gain line items in batch 2; if a report must wait for order completion, the pipeline needs **cross-batch state**, or must accept emitting and updating provisional results.

In **event streaming**, data arrives continuously and potentially out of order. An `OrderCreated`, multiple `OrderItemAdded`, and `OrderCancelled` must be interpreted using **versions and event semantics**. Never sum every update as though each were a new order.

Across all three execution models, align on:

1. **Grain and state keys:** by `orderId`, `(orderId,lineNo)`, `customerId`, or edge `(from,to,type)`.
2. **Time basis:** `eventTime` or `processingTime`; should window `[10:00,10:01)` accept late-arriving records?
3. **Deduplication and correction strategy:** redelivery differs from a new revision; deleting/updating a line must retract its old contribution from aggregates if effective.
4. **Join rules:** orders and items may arrive in different batches or partitions; missing the other side must be buffered, quarantined, or tagged per contract.
5. **Checkpoints/sink writes:** outputs must be safe when re-reading after a crash; upserts by key and version are generally safer than "blindly adding regardless of prior processing".
6. **Late-data policy:** watermarks only guide closing/updating windows per rules; they do not guarantee old events will never arrive again.

For example, `OrderItemAdded` for O100 has `eventTime=10:00:05` but reaches the processor at 10:02:00. If reporting uses order creation time, that item still belongs to the 10:00 minute window **when the late-event policy allows**; if the window is finalized, correction or backfill is required. When orders and items arrive on separate topics, account for lateness on **both join sides**, not only orders.

### 8.3. Partitioning and Backpressure

Partitioning by `orderId` helps route all updates for an order to the same state partition. If partitioning by `customerId` to aggregate per customer, account for key shuffling or data exchange. In graphs, edges connecting nodes on different partitions can make multi-hop traversals expensive; **very high-degree nodes** can cause load skew.

Suppose a source produces 12,000 line items/sec while the pipeline finishes only 9,000 line items/sec. Backlog grows by roughly **3,000 rows/sec** while sustained. Exploding large arrays or performing many-to-many joins at the wrong grain can amplify record counts after transformation, overloading processors even when source event rates remain unchanged.

Metrics to track include: input/output record counts per stage, **amplification ratio after explode/join**, error row counts, state size, lag, processing latency, newly created edges/nodes, high-degree vertices, and late updates. You can bound array sizes, validate cardinality, apply backpressure to sources, or scale capacity per business requirements.

## 9. Verifying Transformations Across Models

A pipeline that throws no exceptions can still produce wrong results. The test matrix below ties directly to our sample dataset:

| Scenario | Expectation | Common mistake |
| --- | --- | --- |
| 2 orders and 3 line items | `orderCount=2`, `itemRowCount=3` | Counting 3 joined rows as 3 orders |
| O100 has 2 lines, total 250000 | Flattens to 2 rows, sum stays 250000 | Repeating order total on every item row |
| O101 has 1 line worth 100000 | Dataset total 350000 | Dropping orders/items during filtering |
| An order has `items=[]` | Still counted as an order if report counts orders | `flatMap` emits 0 rows, losing the parent |
| An item has `quantity=null` | Handled per contract, not silently treated as 0 | Artificially low revenue total |
| O100 has 2 items and 3 coupons | Does not triple the order total | Double explode into 6 rows then summing money |
| C1 → C2 → C3 → C1 | BFS terminates, finding all 3 nodes | Infinite loop without `visited` |
| Attempting reverse edge C1 → C2 | Allowed only if reverse edge or undirected relation is defined | Treating directed edges as undirected |
| Replaying the same `OrderItemAdded` | Does not double the total | Missing idempotency key |
| Updating item P1 from qty 2 to qty 1 | Recomputes contribution and result | Adding the modified snapshot onto the old total |
| Joining customer data with 2 versions | Selects version valid at required time | Join duplicates rows or picks wrong history |

### 9.1. Useful Invariants

**Invariant 1 — Identity preservation:** every child row after flattening must trace back to the right `orderId` and line identifier (`lineNo`). If a child row lacks a parent, an orphan policy must apply.

**Invariant 2 — Monetary conservation:** for a valid set of lines in the same unit before other business filters,

\[
\sum_{\text{orders}}\sum_{\text{items of order}}(\text{quantity}\times\text{unit price})
=
\sum_{\text{flattened rows}}\text{line amount}.
\]

In the example: `200000 + 50000 + 100000 = 350000` VND. Conditions on this invariant must be stated explicitly if refunds, discounts, taxes, or currency conversions exist.

**Invariant 3 — No unintended cardinality multiplication:** after a one-to-many join, row counts can grow by the number of child rows; after joining a reference table specified as many-to-one, primary row counts **should not increase**. If they increase, the reference table may have duplicate or multi-version records.

**Invariant 4 — Graph traversal follows contract:** for directed graphs, results must respect direction, edge type, validity intervals, and depth limits. Cyclic graphs must never cause non-terminating traversals.

**Invariant 5 — Replay yields the same final state:** reprocessing events and versions under the contract must yield the same summary tables and final graph state, unless recorded source changes or calculation policies changed.

### 9.2. Mitigations When Data Is Faulty

- **Invalid schema / values:** quarantine the record with reason and lineage; avoid continuing calculations with guessed values.
- **Missing parent table or reference node:** apply defined waiting, orphan queue, or reject rules; avoid inventing false relationships.
- **Duplicate or out-of-order records:** deduplicate by event key and apply business versioning; requires durable state in streaming.
- **Join produces more rows than expected:** measure pre/post counts, verify cardinality, select appropriate version before summing.
- **Desynchronized graph state:** process edge add/delete operations with identifiers and versions so state can be rebuilt from source logs or finalized snapshots.
- **Crash between sink write and checkpoint:** use transactions or idempotent writes keyed by identity/version to prevent duplicate effects on replay.

## 10. Applied Exercises

**Exercise 1 — Choosing a model.** You need to design three endpoints: (a) fetch full details of an order and all its items, (b) aggregate quantity sold per SKU per day, (c) find accounts connected to a given account within at most three hops via shared devices. Which model expresses each most conveniently?

**Hint:** (a) nested document, constructible from tables; (b) flat table/rows with `groupBy`; (c) typed-edge graph with depth-limited BFS. Final storage technology can differ from the representation used for computation.

**Exercise 2 — Explode trap.** An order has 4 items and 2 coupons. If both arrays are exploded simultaneously, how many rows are produced? Why must you be careful when summing amounts?

**Answer:** Up to **8 rows (4 × 2)** if every item pairs with every coupon. Each item repeats twice, doubling the monetary sum if added row-by-row without handling grain. Separate them, pre-aggregate, or join with explicit conditions.

**Exercise 3 — Order-counting trap.** A dataset has one order with two items and one order with zero items. Does running `flatMap(items)` followed by `count()` give the order count?

**Answer:** No. The result is **2 item rows**, whereas the actual order count is **2** only by coincidence. With three items in the first order, `count()` becomes 3; the empty order also vanishes. Count order keys on parent data or preserve parents intentionally.

**Exercise 4 — Cyclic graph.** Given C1 → C2 → C3 → C1, what is needed to find all customers reachable from C1 without looping?

**Answer:** BFS/DFS with a `visited` set, following edge direction, and on large graphs bounding depth, node count, time, or resource consumption. Reachable set including C1 is `{C1,C2,C3}`.

**Exercise 5 — Streaming.** An event modifying an item quantity previously counted in minute 10:00 arrives at 10:03. What must be decided before writing code?

**Hint:** Event type (delta vs. replacement snapshot), idempotency key, version, how old contribution is retracted, event time, watermark and late-event policy, and whether the sink supports corrections/upserts.

---

**Key takeaway:** Tabular form clarifies **grain and keys for joins/aggregations**; nested structures preserve **parent–child object boundaries**; graphs model **relationships and paths**. Converting between them is reliable only when preserving **identity, cardinality, units, time, versions, and reconciliation** throughout the `DATA_PROCESSING` pipeline.
