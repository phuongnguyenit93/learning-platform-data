# B-Trees and B+ Trees: Organizing Ordered Search

When a table has only a few dozen rows, the DBMS can scan sequentially to find a value. But when a table has millions of rows, inspecting every row requires many data page reads. An **index** helps the DBMS reach the region containing the target keys faster.

A foundational structure behind many database indexes is the **multi-way balanced search tree**. Two common names are **B-tree** and **B+ tree**. They organize keys in sorted order, divide data into pages/nodes, and keep tree height relatively small. As a result, the DBMS can locate keys, search value ranges, and scan in order without reading the entire index.

This lesson belongs to the **Indexes** chapter of **DATABASE_FUNDAMENTALS**. Learners will understand internal and leaf node structures, separator keys, branching factor (fanout), tree height, searching, splitting/merging nodes on key insertion or deletion, and the differences between B-trees and B+ trees. Examples use relational tables and PostgreSQL to connect tree structures to real-world indexes. Naming and implementation details may vary across database management systems.

## 1. Why Do Databases Need Ordered Search Trees?

Suppose the `products` table has several million products and the application frequently asks:

- Where is the product with a specific SKU code?
- Which rows have prices between 100,000 and 200,000 VND?
- Fetch the 20 cheapest products.
- Find products in a category, sorted by price.

Without a suitable index, the DBMS may have to scan many rows, check predicates, and only then return results. With a key-ordered index, the DBMS can start at the root node, traverse a few intermediate nodes, and reach the leaf region containing the target keys.

### 1.1. Sequential search vs. tree search

Suppose we have sorted keys:

```text
10, 20, 30, 40, 50, 60, 70, 80, 90, 100, ...
```

- **Sequential scan:** checks each element one by one until found or data ends.
- **Binary search on an array:** repeatedly halves the search range, but insertions/deletions in an array may require shifting many elements.
- **Multi-way tree:** each node holds multiple separator keys and multiple pointers, eliminating a large fraction of the range at each step down.

In databases, data is read by **page**. A page can store many keys and pointers. Therefore, a tree node typically corresponds to an index page, rather than a small standalone object in memory as in basic algorithm textbook examples.

### 1.2. Why must the tree stay balanced?

If a tree becomes skewed, search paths could grow nearly as long as the number of keys. B-trees and B+ trees enforce key-distribution and height rules so that all paths from root to leaf have equivalent length. Consequently, the number of index pages traversed grows slowly as the number of keys increases.

## 2. Core Components of B-Trees and B+ Trees

| Term | Meaning |
|---|---|
| **Node** | A unit in the tree, typically illustrated as an index page |
| **Root** | The starting node for all search paths |
| **Internal node** | A node containing pointers down to child nodes |
| **Leaf** | A node at the bottom level of the tree |
| **Key** | A value used for ordering and guiding searches |
| **Separator key** | A value in an internal node dividing key ranges of child branches |
| **Child pointer** | A link from a parent node to a child node |
| **Record pointer** | A reference to the corresponding record or storage location, depending on structure/DBMS |
| **Fanout** | Maximum number of children or child ranges a node can manage |
| **Tree height** | Number of levels or edges along the root-to-leaf path; clarify counting convention when comparing |

### 2.1. Internal nodes and leaf nodes

An internal node can be pictured as a router:

```text
[ 30 | 60 ]
  /    |    \
 <30  30..60  >=60
```

If the search key is less than 30, take the left branch. If it is from 30 to less than 60, take the middle branch. If 60 or greater, take the right branch. Exact boundary rules depend on how separators are represented and how duplicate keys are handled, though the core idea is that separator keys partition the search space into ranges.

Leaf nodes sit at the end of the search path. In the textbook B+ tree model, data entries or record pointers live in leaf nodes; internal nodes store only separator keys and child pointers.

### 2.2. One node holds many keys

Unlike a binary tree, each B-tree/B+ tree node can hold many keys:

```text
             [ 30 | 60 ]
            /     |     \
 [ 5 | 10 | 20 ] [ 35 | 40 | 50 ] [ 70 | 80 | 90 ]
```

The root has two keys and three branches. Leaf nodes hold keys in sorted order. This example only illustrates range partitioning; maximum and minimum key counts and separator placement depend on the tree's order definition.

### 2.3. Order, fanout, and capacity

Books and documentation may use **order**, **degree**, or **fanout** under different conventions. Therefore, when saying "order-4 tree", specify whether that means at most 4 children or at most 4 keys.

To avoid ambiguity, this lesson uses the following illustrative convention:

- **Max children = 4:** an internal node has at most 4 child pointers.
- **Max separator keys = 3:** in a typical internal node layout, 4 child ranges are divided by at most 3 keys.
- In illustrative B+ trees, a leaf holds at most 3 data keys before needing a split.

This is a small illustrative convention for easy drawing. Real structures in DBMSs are designed around page size, key size, pointers, metadata, and balancing rules; never infer that every index page holds exactly 3 keys.

### 2.4. High fanout keeps the tree shallow

If one node holds many keys and child pointers, each level can point to a huge number of pages at the level below. The tree therefore usually has a small height.

Approximate example: if average fanout is 100, three levels of branching can cover around one million key ranges (100 × 100 × 100). A search path then touches only a handful of index pages. This is an intuitive explanation, not a guarantee that every tree has constant fanout or that every query reads exactly three pages.

**Key point:** DBMSs optimize page layout so a single page read brings in many keys and pointers. Multi-way trees reduce page accesses compared to binary trees with low fanout.

## 3. What Is a B-Tree?

A **B-tree** is a multi-way balanced search tree in which keys are sorted inside each node and child pointers partition the key space into ranges. Under the general B-tree definition, key entries and data/record pointers can appear in both internal nodes and leaf nodes.

Every root-to-leaf path has equivalent length according to balancing rules. Internal nodes do not exceed maximum capacity; non-root nodes must also satisfy minimum occupancy limits per the chosen B-tree variant.

### 3.1. Small B-tree example

Suppose a B-tree contains the keys:

```text
                  [ 20 | 40 ]
                 /     |     \
        [ 5 | 10 ] [ 25 | 30 ] [ 50 | 60 ]
```

To find key 30:

1. Start at root `[20 | 40]`.
2. Since `20 ≤ 30 < 40`, take the middle branch.
3. Arrive at node `[25 | 30]`.
4. Find 30 directly inside this node.

In the general B-tree definition, a key found in an internal node may already be the data entry to return. Going all the way to a leaf is not required in every case.

### 3.2. Key properties

- Keys inside each node are sorted.
- Child pointers partition key ranges.
- The tree stays balanced per the B-tree variant's rules.
- Nodes can hold multiple keys, giving high fanout.
- Search, insert, and delete costs grow with tree height in the algorithmic model.
- When a node overflows or underflows, the tree may need to split, redistribute, or merge nodes.

### 3.3. Do not confuse B-trees with binary trees

| Binary search tree | B-tree |
|---|---|
| A node has at most two children | A node can have many children |
| Typically illustrated with one key per node | Holds many keys in a single node |
| If skewed, height can approach element count | Balancing rules keep all leaves at the same depth |
| Few keys per node | Many keys per page, suited to block/page storage access |

## 4. What Is a B+ Tree?

A **B+ tree** is a multi-way balanced search tree variant. Key differences compared to the textbook B-tree are:

- **Internal nodes primarily hold separator keys and pointers to child nodes.**
- **Data entries or pointers to records reside in leaf nodes.**
- Leaf nodes are typically linked together in key order, making range traversal convenient.

A separator key may repeat a value that also appears in a leaf. It guides the search path, while the actual record reference is found at the leaf level.

### 4.1. Illustrative B+ tree structure

```text
                 [ 30 | 60 ]
                /     |     \
 [ 10 | 20 ] -> [ 30 | 40 | 50 ] -> [ 60 | 70 | 80 ]
     leaf               leaf               leaf
```

- Internal node `[30 | 60]` divides key ranges.
- Data keys reside in the leaves.
- Arrows between leaves represent sequential links in key order.
- A point lookup starts at the root and descends to a leaf.
- A range query can locate the first leaf and follow through subsequent leaves.

In the example, separators 30 and 60 also appear in the leaves. These are routing key copies, not two independent data records.

### 4.2. Why are leaves linked together?

Suppose an application needs products priced from 100,000 to 150,000 VND. The DBMS locates the starting point in the leaf containing 100,000, then scans subsequent entries in order until exceeding 150,000.

Because leaves are linked sequentially, the DBMS does not have to return to the root to find each next value. This organization is very useful for:

- `BETWEEN` queries.
- Greater-than / less-than comparisons.
- Sorting by the index key.
- Fetching leading/trailing values in order.
- Scanning a contiguous key range.

Leaf links are doubly linked in many implementations, though exact details depend on the system. Textbook diagrams should not be treated as exact blueprints of every pointer on a DBMS index page.

## 5. How Do B-Trees and B+ Trees Differ?

| Criterion | General B-tree | Textbook B+ tree |
|---|---|---|
| Data entry placement | Can be in internal and leaf nodes | Data entries / record pointers are concentrated in leaves |
| Role of internal nodes | Can contain keys and data entries, while also routing | Primarily contain separators and child pointers |
| Key search | May terminate at an internal node if found | Traverses down to a leaf to locate the data entry |
| Key occurrence count | Keys are stored per B-tree structure; not necessarily duplicated in separators like B+ tree | Separators may repeat boundary keys present in leaves |
| Range traversal | Possible depending on linking/traversal method | Very convenient via ordered leaf links |
| Key density in internal nodes | Some space may go to data entries | Internal nodes dedicate more space to separators and pointers |
| Applications | General balanced search structure | Very common in storage indexes and systems needing range scans |

### 5.1. Why do B+ trees usually fit database indexes?

In the B+ tree model:

1. Internal nodes only need to hold separator keys and child pointers.
2. Without full data entries, an internal node can pack more separators into the same page.
3. Fanout can be larger, keeping the tree shallower.
4. Record entries are concentrated at the leaves, convenient for sequential scanning and range scans.
5. Linked leaf nodes allow continuous reading of a key interval.

This is why B+ trees are commonly used to explain database indexes. However, each DBMS may implement its own variant; do not conclude from the name alone that every system implements an identical textbook B+ tree diagram.

### 5.2. When can a B-tree search finish early?

In a general B-tree, if the target key and corresponding data entry sit in an internal node, the result can be returned right at that node. In a B+ tree, separator keys in internal nodes only direct the path; reaching a leaf is needed to obtain the data entry.

Even so, actual cost still depends on page size, cache, data layout, and how the DBMS stores index entries. Do not count levels in a diagram alone to claim one implementation is always faster than another.

## 6. Step-by-Step Search in a B+ Tree

Using the following tree:

```text
                   [ 30 | 50 ]
                  /     |     \
        [ 10 | 20 ] [ 30 | 40 ] [ 50 | 60 ]
            leaf        leaf        leaf

Leaf chain:
[10 | 20] -> [30 | 40] -> [50 | 60]
```

Separators 30 and 50 define the branches' key ranges. For simplicity, assume keys are unique.

### 6.1. Finding key 40

1. Read root node `[30 | 50]`.
2. `40` lies in the range from 30 up to below 50.
3. Follow to the middle leaf `[30 | 40]`.
4. Locate key `40` and retrieve the corresponding record information.

### 6.2. Finding key 50

1. At the root, choose the branch starting at separator `50` per the tree's boundary rule.
2. Go to the right leaf `[50 | 60]`.
3. Locate entry `50` in the leaf.

Key `50` appears in the internal node as a separator and in the leaf as a data entry. Do not mistake these two appearances for two records.

### 6.3. Searching for a non-existent key

Search for key `45`:

1. At the root, choose the middle branch.
2. At leaf `[30 | 40]`, inspect the keys.
3. `45` is absent, conclude not found.

The DBMS does not need to read every leaf to prove `45` does not exist; the path through separators already narrowed the search scope.

### 6.4. Range search

Find keys from 20 to 55:

1. Locate starting point `20` by traversing from root to the left leaf.
2. Read `20` in the first leaf.
3. Follow the leaf link to `[30 | 40]`.
4. Follow to `[50 | 60]`, take `50`.
5. Stop upon encountering key `60`, which exceeds the upper bound `55`.

Result: **20, 30, 40, 50**.

```mermaid
flowchart TD
    R["Root: 30 | 50"] --> L1["Leaf: 10 | 20"]
    R --> L2["Leaf: 30 | 40"]
    R --> L3["Leaf: 50 | 60"]
    L1 -. next .-> L2
    L2 -. next .-> L3
    S["Range search 20..55"] --> L1
    L1 --> L2
    L2 --> L3
    L3 --> E["Stop at 60 > 55"]
```

Arrows from the root show the search path; leaf links enable sequential reading once the starting point is found.

## 7. Inserting Keys: Why Must Nodes Split?

When inserting a new key, the tree must preserve key order within nodes, capacity limits, separator range-partitioning rules, level balance, and leaf links if it is a B+ tree.

If the node has room, insert the key in sorted position. If the node exceeds capacity, it must **split** and push/update a separator in the parent node.

### 7.1. Illustrative B+ tree with at most 3 keys per leaf

Start with an empty tree and insert keys 10, 20, 30 in order.

```text
After inserting 10, 20, 30:

          [10 | 20 | 30]
             root/leaf
```

The root is simultaneously a leaf because the tree has only one node.

### 7.2. Inserting 40 overflows the leaf

A leaf holds at most 3 keys. Inserting 40 temporarily yields four keys:

```text
[10 | 20 | 30 | 40]  <- overflow
```

Split into two leaves:

```text
             [ 30 ]
            /      \
    [10 | 20] -> [30 | 40]
```

The first key of the right leaf is copied up as the separator in the parent in this illustrative B+ tree variant. The right leaf still retains key 30 as a data entry.

### 7.3. Inserting 50

Key 50 belongs in the right leaf:

```text
             [ 30 ]
            /      \
    [10 | 20] -> [30 | 40 | 50]
```

The right leaf has three keys, within capacity. No split is needed.

### 7.4. Inserting 60 overflows the right leaf

Temporarily the right leaf has `[30 | 40 | 50 | 60]`. Split into two leaves and add a new separator to the parent:

```text
                   [ 30 | 50 ]
                  /     |     \
        [10 | 20] -> [30 | 40] -> [50 | 60]
```

The tree remains balanced; all leaves sit at the same depth. Leaf links are updated so range scans can walk key order.

### 7.5. When the parent node is also full

In the example above, the new root has two separators and is not yet full. In a large tree, a leaf-level split can push the parent node past capacity.

In that case:

1. Split the parent node.
2. Push the appropriate separator up to the level above.
3. If that upper node is also full, continue splitting.
4. If the root splits, create a new root with two child branches.

Splits can propagate from leaf to root. This is the mechanism that keeps tree height balanced.

```mermaid
flowchart TD
    A["Insert key into leaf"] --> B{"Leaf has space?"}
    B -->|Yes| C["Insert in order"]
    B -->|No| D["Split leaf and update links"]
    D --> E["Add separator to parent"]
    E --> F{"Parent has space?"}
    F -->|Yes| G["Done"]
    F -->|No| H["Split parent and push separator up"]
    H --> I{"Reached root?"}
    I -->|No| E
    I -->|Yes| J["Create new root"]
```

The diagram illustrates the principle. Separator selection and key counts per half depend on the tree variant's split rule and page size.

## 8. Deleting Keys: Redistribution or Node Merging

Deleting a key can leave a node with fewer keys than the minimum allowed. The tree must restore balance and capacity invariants.

Two common operations:

- **Redistribution/borrow:** take a key from a sibling node that has spare keys, and update the separator in the parent.
- **Merge:** if nodes cannot maintain minimum occupancy via redistribution, merge them and adjust the parent node.

### 8.1. Illustrative redistribution

Suppose two adjacent leaves have:

```text
Parent separator: [30]

Left leaf:  [10 | 20]
Right leaf: [30 | 40 | 50]
```

If 10 is deleted and the left node falls below the minimum key rule, a key can be redistributed from the right leaf:

```text
Parent separator: [40]

Left leaf:  [20 | 30]
Right leaf: [40 | 50]
```

The diagram illustrates adjusting the separator; in a B+ tree, the parent separator must reflect the proper key boundary after moving entries. Not every variant chooses the exact same borrowing direction or separator value.

### 8.2. Illustrative merge

If after deletion the left leaf has only `[20]` and the right leaf is at its minimum with `[30 | 40]`, so redistribution is impossible, the two leaves can be merged. The result has three keys, staying within the three-key maximum of our example:

```text
Before:
Parent: [30]
Left:   [20]
Right:  [30 | 40]

After:
Parent: (separator removed)
Leaf:   [20 | 30 | 40]
```

After merging, the parent loses a separator and a child pointer. If the parent underflows, the adjustment can propagate upward. If the root ends up with only one child, the root can be removed and tree height decreases by one level.

### 8.3. Why is deletion more complex than removing a value?

Key deletion does not just alter leaf contents. It can affect parent separators, parent child-pointer counts, leaf links, minimum occupancy rules across multiple levels, and tree height if the root shrinks.

In a real DBMS, deletion also handles transactions, concurrent locks, row versions, pages currently in use by other sessions, and recovery mechanisms. Textbook examples explain only the balancing principles.

## 9. Why Are B+ Trees Effective for Range Searches?

An index that only supports exact single-value lookup is insufficient for many real queries. Applications often need ranges or sorted output: prices from 100,000 to 200,000, creation dates within a month, order IDs greater than a threshold, or the 50 newest records.

In a B+ tree:

1. Find the first leaf containing the starting key.
2. Read entries in order inside the leaf.
3. When reaching the end of a leaf, follow the link to the next leaf.
4. Stop upon exceeding the range bound or exhausting results.

### 9.1. Point search and range search

| Query type | How the tree is used |
|---|---|
| `WHERE price = 150000` | Descend from root to leaf containing key |
| `WHERE price < 100000` | Locate start region, scan keys smaller than bound |
| `WHERE price BETWEEN 100000 AND 200000` | Locate start point then scan consecutive leaves to end bound |
| `ORDER BY price` | Traverse index in ascending or descending order as needed |
| `ORDER BY price LIMIT 20` | Can read the start of the index in order and stop once enough rows are gathered, if the plan fits |

A range scan query can still read many pages if the range is wide. An index does not make returning millions of results free.

### 9.2. General complexity

For a balanced tree with average fanout `f` and `N` keys, height typically grows logarithmically:

```text
h ≈ log_f(N)
```

A point search generally traverses a number of levels proportional to tree height. A range query also reads the additional entries/leaves containing results.

This is an algorithmic analysis model. Real-world performance depends on cache, physical page counts, key size, page fill level, returned row count, random/sequential I/O, and the query plan.

### 9.3. An index is not always faster than a table scan

If a table is small or a query returns most of the rows, a sequential scan can be cheaper than traversing an index and fetching individual rows from the heap. The DBMS uses statistics and the optimizer to pick a plan.

A good index matches **real query patterns**, rather than blindly creating as many indexes as possible.

## 10. Connection to Indexes in Relational Tables

In a database management system, an index is usually a separate structure supporting table access by one or more columns.

Example `products` table:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    category_id BIGINT NOT NULL,
    price_vnd NUMERIC(14, 2) NOT NULL CHECK (price_vnd >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Creating a B-tree index in PostgreSQL:

```sql
CREATE INDEX idx_products_price
ON products USING btree (price_vnd);
```

Price range query:

```sql
SELECT product_id, product_name, price_vnd
FROM products
WHERE price_vnd BETWEEN 100000 AND 200000
ORDER BY price_vnd;
```

An index organized by price can help the DBMS find the start region and traverse values in the range. The DBMS still retains the choice to pick a sequential scan if it estimates that to be cheaper.

### 10.1. Exact key lookup

```sql
SELECT product_id, sku, product_name
FROM products
WHERE sku = 'SKU-10025';
```

The `UNIQUE` constraint on `sku` is typically backed by a unique index in PostgreSQL. The index helps look up keys; the constraint is the rule guaranteeing no two rows share the same unique key value.

### 10.2. Filtering by category and sorting by price

A common query:

```sql
SELECT product_id, product_name, price_vnd
FROM products
WHERE category_id = 10
ORDER BY price_vnd;
```

A composite index may fit:

```sql
CREATE INDEX idx_products_category_price
ON products USING btree (category_id, price_vnd);
```

The leading column `category_id` helps identify the category's range; within that range, entries are sorted by `price_vnd`. This directly connects tree key ordering to composite index design.

### 10.3. Column order in a composite index

Indexes `(category_id, price_vnd)` and `(price_vnd, category_id)` are not equivalent for all queries.

- `(category_id, price_vnd)` fits filtering by category and then filtering/sorting by price.
- `(price_vnd, category_id)` may fit better when queries start with a price range across the whole table.
- DBMSs have leftmost-prefix and predicate usage rules; inspect actual query plans.

Do not choose column order solely because one column has more distinct values. Start from filter predicates, sort order, and workload.

## 11. B-Tree in PostgreSQL: Naming and Real Implementation

PostgreSQL provides an access method named **B-tree** and uses it by default for many regular indexes. PostgreSQL's B-tree is designed for comparison-operator lookups and ordered queries.

Note carefully: **PostgreSQL B-trees should not be mechanically equated with every textbook B-tree or B+ tree diagram.** The internal implementation uses a B-link tree variant based on the Lehman–Yao algorithm, featuring concurrency-supporting mechanisms such as high keys and right-links on pages.

### 11.1. Internal pages and leaf pages

At a high level:

- **Internal page:** contains pivot/separator tuples and routing information down to child pages.
- **Leaf page:** contains index tuples with the index key and TID (tuple identifier) referencing the row in the heap, plus extra data when relevant features are used.
- Pages have horizontal links supporting ordered traversal and handling concurrent scenarios.

The TID points to a row version's location in the heap. When returning columns not present in the index, the DBMS may need to read the heap. Certain queries can use an index-only scan when needed columns are in the index and visibility conditions permit.

### 11.2. High key and right-link

In a B-link tree, a page can store a **high key** defining the page's key upper bound and a **right-link** to the sibling page to its right at the same level. If a search encounters a page that was split while the tree is being modified, the right-link helps it continue locating the right key region.

This idea supports splits and concurrent access without requiring every operation to lock the entire tree. This is an advanced implementation detail; beginners just need to remember that DBMS trees include additional mechanisms to preserve correct searches while multiple transactions modify the index concurrently.

### 11.3. Index and heap are two separate structures

For standard heap tables in PostgreSQL:

- The table stores data tuples in the heap.
- A B-tree index stores keys and TIDs referencing tuples.
- Looking up via an index may require accessing the heap for missing columns.
- Index-only scans can avoid some heap reads when visibility map conditions permit.

Therefore, do not claim that a PostgreSQL B-tree index always stores entire data rows inside leaf nodes. Indexes and table storage layout can differ in other storage engines.

### 11.4. Viewing plans that use indexes

```sql
EXPLAIN
SELECT product_id, product_name, price_vnd
FROM products
WHERE price_vnd BETWEEN 100000 AND 200000
ORDER BY price_vnd;
```

Nodes you may encounter include:

- `Index Scan`: reads the index and then fetches tuples from the heap.
- `Index Only Scan`: attempts to return results from the index when conditions allow.
- `Bitmap Index Scan` and `Bitmap Heap Scan`: collects matching positions and accesses the heap via a bitmap.
- `Seq Scan`: sequential table scan.

There is no single fixed node for all datasets. Use `EXPLAIN (ANALYZE, BUFFERS)` in a suitable environment to observe actual behavior; `ANALYZE` executes the query, so be careful with write statements.

## 12. Duplicate Keys, Composite Keys, and Sort Order

Real-world indexes often do not contain only unique values. Many rows can share the same `category_id`, `status`, or `price_vnd`.

### 12.1. Duplicate keys

Suppose many products cost 100,000 VND. The index must still distinguish entries corresponding to different rows. The DBMS uses extra information such as TID or key components to identify each index tuple.

When searching `price_vnd = 100000`, the query may need to return many rows rather than a single entry.

### 12.2. Composite keys

With the index:

```sql
CREATE INDEX idx_orders_customer_date
ON orders (customer_id, created_at);
```

Index keys are sorted by `customer_id` first; within the same customer, they are sorted by `created_at`. This is lexicographic order.

Query:

```sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
  AND created_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
ORDER BY created_at;
```

can leverage the contiguous range of keys starting with `customer_id = 42`, then scan by timestamp.

### 12.3. ASC, DESC, and NULL

An ordered index can support ascending or descending sorts depending on the index definition and how the DBMS traverses it. PostgreSQL has default rules for `NULL` placement in `ORDER BY`, and supports specifying direction and NULL placement in an index when needed.

```sql
CREATE INDEX idx_products_price_desc
ON products (price_vnd DESC NULLS LAST);
```

Not every query requires a separate index for the reverse direction; many DBMSs can scan an index backward. Verify DBMS support and query plans.

## 13. Costs and Limitations of Tree Indexes

Indexes speed up reads in many queries, yet they come with costs.

### 13.1. Write costs

When inserting, updating, or deleting rows, the DBMS may need to update every affected index:

- Inserting keys into leaf pages.
- Splitting pages when space runs out.
- Updating separators or related structures.
- Writing WAL/logs and recovery info.
- Maintaining unique indexes if constraints exist.

A table with too many indexes can slow down `INSERT`, `UPDATE`, `DELETE` and consume storage space.

### 13.2. Page splits and fragmentation

When a leaf page is full, inserting a key can trigger a page split. Splits allocate new pages and update parent links/structures. Sequential ascending inserts, random inserts, key sizes, and page fill levels can produce different page distribution patterns.

Do not assume every split is a bug or that an index must always be 100% full. DBMSs have page management and space reuse mechanisms; index maintenance should be driven by operational metrics.

### 13.3. An index might not be used

Situations where the DBMS may choose a sequential scan:

- The table is too small.
- The query returns most rows.
- Conditions do not align with composite index column order.
- Expressions or comparison types are incompatible with the operator class.
- Statistics do not accurately reflect data distribution.
- Random heap reads via the index are costlier than a sequential scan.

An index is an access option, not a command forcing the optimizer to use it.

### 13.4. B-trees are not optimal for every search type

B-trees fit equality and range comparisons on ordered data types. However, full-text search, string similarity, spatial data, or certain containment checks may require other access methods.

In PostgreSQL, other index types include:

- **Hash:** supports equality queries in supported scenarios.
- **GIN:** useful for multi-element types like arrays, JSONB, and full-text search.
- **GiST:** generalized index framework for diverse data types and operations.
- **BRIN:** stores summaries per page range, suited to certain very large tables with physical correlation to the key.

Choosing an access method depends on query patterns and data types; not every index is a B+ tree.

## 14. Practical Rules When Reading Tree Diagrams

When reading a B-tree or B+ tree diagram, check:

1. Are keys inside each node sorted?
2. Do separators partition key ranges properly?
3. Do all root-to-leaf paths have the same depth per tree rules?
4. Does any node exceed capacity or fall below minimum key count?
5. If it is a B+ tree, are data entries concentrated in leaves?
6. Are leaves linked in order if the diagram illustrates a range scan?
7. Is a key appearing in an internal node a data entry or just a separator?
8. On split, does the separator added to the parent match the two new child ranges?
9. On delete, are separators and leaf links updated?
10. What order/fanout convention is being used?

Do not look only at the tree shape and call every multi-way tree a B+ tree. Verify where data entries are stored and how leaves are linked.

## 15. Practice Exercises with Answers

These exercises use the illustrative conventions from the lesson. They test structural reasoning rather than requiring full balancing-algorithm implementation.

### Exercise 1 — Identifying nodes

In the diagram:

```text
             [30 | 60]
            /    |    \
       [10|20] [40|50] [70|80]
```

Identify the root node, internal nodes, leaf nodes, and number of branches from the root.

**Answer:** `[30 | 60]` is the root and also an internal node. The three nodes below are leaves. The root has 3 child pointers and 2 separator keys.

### Exercise 2 — Choosing a search branch

Using the B+ tree diagram in Exercise 1, which branch do you take to find key 50?

**Answer:** Take the middle branch covering the range from separator 30 up to before 60, then locate 50 inside leaf `[40 | 50]`.

### Exercise 3 — Distinguishing separator keys and data entries

In a B+ tree, key 30 appears in both an internal node and a leaf. Does that mean there are two records with value 30?

**Answer:** No. In the internal node, 30 is a separator used for routing. In the leaf, 30 is a data key entry attached to a record or record pointer.

### Exercise 4 — Range search

Using leaves `[10 | 20] -> [30 | 40] -> [50 | 60]`, find keys in the range from 20 to 50.

**Answer:** Start at the first leaf containing 20, traverse sequentially across subsequent leaves, take 20, 30, 40, 50, and stop once exceeding the bound.

### Exercise 5 — Why is high fanout useful?

A tree has average fanout 100. Why is it typically much shallower than a binary tree with the same number of keys?

**Answer:** Each level branches to many more nodes; the number of levels grows logarithmically with base fanout. For the same key count, higher fanout reduces height and the number of index pages to traverse.

### Exercise 6 — Key insertion without split

A B+ tree leaf holds at most 4 keys and currently contains `[10 | 20]`. Insert 15.

**Answer:** The leaf has space; insert in sorted order to get `[10 | 15 | 20]`; no split needed yet.

### Exercise 7 — Key insertion causing a split

A leaf holds at most 3 keys and currently contains `[10 | 20 | 30]`. Insert 40. Using the lesson's illustrative convention, split the leaf.

**Answer:** After temporary insertion, we have `[10 | 20 | 30 | 40]`. Split into `[10 | 20]` and `[30 | 40]`; add separator 30 to the parent and link the two leaves in order.

### Exercise 8 — Split propagating to root

A leaf splits, yet its parent node is already full. What can happen?

**Answer:** The parent node must also split, pushing a separator up to the level above. This process can continue up to the root; if the root splits, a new root is created and the tree gains one level.

### Exercise 9 — Key deletion and underflow

A leaf node drops below the minimum key count after deletion. What are two common handling approaches?

**Answer:** Redistribute/borrow a key from a sibling with spare keys and update the separator; or merge with a sibling and adjust the parent node.

### Exercise 10 — Why are B+ trees convenient for range scans?

**Answer:** After locating the first leaf of the range, entries inside the leaf can be scanned and traversal continues via the next-leaf link without returning to the root for each key.

### Exercise 11 — B-tree vs. B+ tree

State one important difference regarding where data entries are stored.

**Answer:** A general B-tree can store data entries in both internal and leaf nodes; a textbook B+ tree concentrates data entries/record pointers at the leaves, while internal nodes primarily hold separators and pointers.

### Exercise 12 — Choosing composite index column order

An application frequently filters `category_id = 10` and then sorts by `price_vnd`. Which index is suitable to consider?

**Answer:** `(category_id, price_vnd)` is the natural candidate to test because keys are ordered by category first and then price within each category. Confirm with query plans and workload testing.

### Exercise 13 — Is an index always used?

A table has only 8 rows, and a query returns all 8 rows. Can the DBMS choose a sequential scan even if a B-tree index exists?

**Answer:** Yes. For small tables or queries returning most rows, sequential scan can be cheaper. Indexes are never mandatory to use.

### Exercise 14 — TID in PostgreSQL

A PostgreSQL B-tree index has key `price_vnd`. Leaf pages hold keys and TIDs. What is the TID used for?

**Answer:** The TID references the tuple's location in the heap so the DBMS can fetch the data row. If the index does not hold all columns needed for output, heap reads may be required.

### Exercise 15 — Distinguishing textbook structures from real DBMSs

PostgreSQL calls its access method B-tree. Can we assert that internally it matches a textbook B-tree diagram identically?

**Answer:** No. PostgreSQL uses a B-link tree variant based on Lehman–Yao with high keys/right-links and concurrency support mechanisms. The access method name does not mean every detail matches a single textbook definition.

## 16. Checklist When Designing and Using Tree Indexes

Before creating or evaluating a B-tree index, check:

- [ ] Does the query need equality lookups, range lookups, or ordered output?
- [ ] Do key columns have comparison ordering compatible with the data type and operator class?
- [ ] If composite, does column order match filter/sort conditions?
- [ ] Are there many duplicate keys requiring many records to be returned?
- [ ] Does the index need to support `ASC`/`DESC` or specific `NULL` ordering?
- [ ] How does the DBMS implement B-tree/B+ tree/B-link tree?
- [ ] Does the query need heap reads after finding TIDs, or can it use index-only scan?
- [ ] Does the returned row ratio make sequential scan cheaper?
- [ ] Have `INSERT`/`UPDATE`/`DELETE` overhead and index size been accounted for?
- [ ] Are there duplicate or unused indexes?
- [ ] Have `EXPLAIN`/`EXPLAIN ANALYZE` been checked on data close to real workload?
- [ ] Does the index enforce a `UNIQUE` constraint or only serve queries?
- [ ] Is B-tree being used for a search type that actually needs GIN, GiST, BRIN, or another access method?

## 17. Summary

**B-trees** and **B+ trees** are multi-way balanced search structures that organize keys in sorted order to reduce page reads during lookups.

Five key points to remember:

1. **Nodes hold many keys and branches.** High fanout keeps tree height small, suited to page/block storage.
2. **General B-trees can place data entries in internal or leaf nodes.** Searches can terminate at an internal node if the target entry resides there.
3. **B+ trees concentrate data entries in leaves.** Internal nodes hold separators for routing; leaves are linked in order so range scans are convenient.
4. **Insertions and deletions can change tree structure.** Splits, redistribution, merges, and separator updates preserve capacity and balance invariants.
5. **Indexes are access structures with costs.** They can accelerate reads while adding overhead to writes; the optimizer decides whether to use an index.

When inspecting an index, visualize the path from root to leaf, how separators partition key ranges, and how leaves are traversed in order. When applying this to databases, combine structural understanding with query patterns, column order, write costs, and execution plans. This gives learners a foundation to design and evaluate indexes while progressing toward advanced topics such as composite indexes, index-only scans, page fragmentation, and query optimization.
