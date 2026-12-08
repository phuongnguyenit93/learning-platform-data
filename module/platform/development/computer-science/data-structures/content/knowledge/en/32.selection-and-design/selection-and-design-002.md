# Comparing Index, Key, Order, Prefix, and Range Lookups

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we learn how to choose among arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs based on operations, invariants, and time and memory costs. An important design question is: **how will the application look up data?** Finding the 500th element, locating a record by customer ID, retrieving the smallest keys, suggesting names starting with a prefix, or fetching all records within a value range are distinct queries. They do not necessarily fit the same structure.

An **index** is an auxiliary structure that helps locate data by a given attribute or ordering. Indexes can speed up queries, but they consume memory and must be updated when data changes. Choosing the right index starts from the query shape, the number of results to return, and the read/write frequency.

## 1. Identify the Query Shape

Before choosing a data structure, write the query out as a concrete question. There are five common groups:

| Lookup Type | Typical Question | Expected Result |
|---|---|---|
| By index | What is the element at position `i`? | One element at a specified position |
| By key | Where is the record with key equal to `k`? | One record or a group of records matching exactly |
| By order | What is the minimum, maximum, successor, or `r`-th ranked element? | Elements according to sorted order |
| By prefix | Which strings start with `pre`? | A result set matching the prefix |
| By range | Which keys lie within `[a, b)`? | All results within a domain |

A query can also combine multiple conditions. For example, finding customer A's orders placed in October is an equality query on `customer_id` combined with a range query on `created_at`. This query differs from finding all October orders across the entire system.

Clarify further:

- Are keys unique, or can multiple records share a single value?
- Does a query usually return a single element or potentially thousands of elements?
- Is the data updated frequently?
- Must order be preserved during insertions and deletions?
- Does the data fit in RAM, or is it large enough to require a page-based index on external storage?

These answers directly influence the choice of structure.

## 2. Lookup by Index: Arrays and Vectors

If data has a well-defined position and you need to access the `i`-th element, an array is a natural choice. Elements sit contiguously in memory, so an element's address is computed directly from the base address, index, and element size.

For a 0-based array:

~~~text
address(A[i]) = base + i × element_size
~~~

Indexed access has `O(1)` time complexity, assuming the index is valid and address arithmetic takes constant time. Arrays are also favorable for sequential traversal thanks to contiguous memory layout.

~~~python
scores = [81, 92, 76, 88, 95]

third_score = scores[2]   # 76
scores[2] = 79            # update at position 2
~~~

Primary costs:

| Operation | Fixed-Capacity Array |
|---|---:|
| Read or write element by index | `O(1)` |
| Full traversal | `O(n)` |
| Unsorted value search | `O(n)` |
| Insert in the middle | `O(n)` due to shifting elements |
| Delete in the middle | `O(n)` due to shifting elements |

Arrays fit when the index is part of the data model, such as day of the month, grid cell ID, or position in a sequence. If positions are unstable due to frequent insertions and deletions in the middle, an array may not be the right choice.

### Direct Indexing and Sparse Key Domains

Sometimes an integer key itself can serve as an array index. For example, if device IDs fall in the range 0 to 999,999, an array of one million slots can map IDs directly to records.

This approach is efficient only when the key domain is sufficiently small and relatively dense. If there are only 1,000 devices but IDs can range from 0 to 10 billion, a direct array wastes memory.

For sparse domains, you can use a hash map to map keys to positions or use **coordinate compression**: sort the keys that actually appear, assign each key a consecutive index, and store the data in an array. Coordinate compression saves index space, but requires maintaining the mapping between original keys and compressed indices; when the key set changes, the compression may need to be rebuilt or handled with an update-friendly structure.

## 3. Exact-Key Lookup: Hash Tables

When a query asks “where is the record with key equal to `k`?”, a hash table is usually a good choice. A hash function converts the key into a position or group of positions in the table. The structure handles collisions via chaining, open addressing, or a similar strategy.

~~~python
users_by_id = {
    1042: {"name": "An", "city": "Hue"},
    2088: {"name": "Binh", "city": "Da Nang"},
    3910: {"name": "Chi", "city": "Ha Noi"},
}

user = users_by_id.get(2088)
~~~

With a good hash function and a controlled load factor, lookup, insertion, and deletion have `O(1)` expected cost. The worst case can be `O(n)` if many keys collide or the table degrades.

Hash tables have several characteristics:

- They do not preserve the natural ordering of keys.
- They are well suited for exact matching.
- They do not efficiently support “less than”, “greater than”, or “between two values” queries.
- They require collision handling, resizing, and attention to key distribution.
- They may need extra memory for buckets, metadata, or empty slots.

An important invariant is that two keys that are equal under the equality rule must have the same hash value. If a key can mutate after being inserted into the table, its stored position may no longer be valid. Therefore, keys should generally remain immutable while stored in a hash map.

A hash table can map a key to a single record or to a list of records. If keys are not unique, the index value can be a collection of IDs rather than a single ID.

## 4. Ordered Lookup: Sorted Arrays and Search Trees

When an application needs min/max, successor, keys greater than a value, or ordered iteration, the structure must maintain an ordering relation.

### Sorted Arrays

If data is already sorted by key, exact search can use binary search in `O(log n)` comparisons. Finding the first position not less than `x` (lower bound) can also be performed in `O(log n)`.

~~~python
from bisect import bisect_left

values = [4, 9, 13, 21, 28, 35]

i = bisect_left(values, 21)
found = i < len(values) and values[i] == 21
~~~

Sorted arrays have the advantage of compactness and good sequential traversal. However, inserting or deleting an element in the middle generally requires shifting `O(n)` elements. If data changes infrequently and read queries dominate, this can be an effective choice.

### Balanced Search Trees

A binary search tree preserves the invariant: keys in the left subtree are smaller than the node's key, and keys in the right subtree are larger than the node's key (or follow a defined duplicate-key rule). If the tree is balanced, its height is `O(log n)`.

With an AVL tree or red-black tree, search, insertion, and deletion have `O(log n)` worst-case complexity. An inorder traversal returns keys in sorted order in `O(n)` total time.

Balanced trees fit when an application simultaneously needs:

- Exact lookup.
- Predecessor or successor lookup.
- Min/max retrieval.
- Ordered traversal.
- Range queries.

In return, each node requires pointers and balancing metadata; node allocations can be scattered in memory, reducing cache locality compared to arrays.

### B-Trees and B+ Trees for Large Datasets

If data resides on disk or SSD, B/B+ trees pack many keys per page and have high fan-out. Large fan-out reduces the number of pages that must be read. B+ trees typically link leaf nodes together for efficient ordered range scans.

In external-memory models, key or ordered lookup in a B+ tree typically takes `O(log_B n)` I/Os, where `B` represents the number of items or branching factor proportional to page capacity by model convention. Scanning `k` consecutive results costs roughly `O(log_B n + k/B)` I/Os if records lie contiguously within leaf pages.

## 5. What Other Operations Are Included in Ordered Lookups?

“Ordered lookup” is not just about sorting an entire dataset. It can encompass several distinct questions:

| Query | Suitable Supporting Structures |
|---|---|
| Minimum / maximum element | Sorted array, balanced tree, heap for one priority end |
| Next key after `x` | Ordered search tree, lower bound on a sorted array |
| Key immediately before `x` | Ordered search tree, predecessor on an array |
| Retrieve `r`-th ranked element | Sorted array; tree storing subtree sizes |
| Full ordered traversal | Sorted array or inorder tree traversal |

A heap must be distinguished from an ordered search tree. A min-heap guarantees the smallest element sits at the root, but the remaining elements are not totally ordered. Therefore, a heap supports efficient min retrieval (`O(1)` peek min, `O(log n)` delete min) without natively supporting arbitrary key search or ordered traversal without progressively extracting elements.

If `r`-th rank queries are needed in a balanced tree, you can store the size of each subtree. After each insertion/deletion and rotation, update this metadata. You can then find the `r`-th ranked element in `O(log n)` given a balanced tree and accurate metadata. This is an example of an **augmented data structure**: adding auxiliary information to support a specific query type.

## 6. Prefix Lookup: Tries and Sorted Strings

Prefix queries commonly appear in name search, command autocomplete, dictionaries, URLs, or hierarchical codes. The question is “what are all the keys starting with the string `pre`?”

### Trie

A trie (prefix tree) stores each character or character unit along paths from the root. Keys sharing a prefix share the same path segment.

For example, the words `car`, `cart`, `cat` share part of the initial branch:

~~~text
(root)
  |
  c
  |
  a
 / \
r   t
|
t
~~~

To reach the node corresponding to a prefix of length `L`, a trie traverses at most `L` steps, i.e., `O(L)` time in terms of characters/character units. Then, traversing the entire subtree to list `k` results has cost depending on the number of visited nodes and output size; often described as `O(L + output)` when child structures and result lists are organized appropriately.

Tries are useful when prefix queries are frequent and fast suggestions are needed. A drawback is potentially high memory usage for nodes and pointers. A radix tree or compressed trie merges single-child chains to reduce node count.

### Sorted List of Strings

Another approach is sorting strings lexicographically. Use binary search to find the first position that could start with the prefix, then scan until strings no longer match.

This approach saves metadata compared to a trie and supports ordered output. However, insertions/deletions can cost `O(n)` if using an array; with an ordered tree, updates are better, though each node has its own overhead.

String comparison rules must be clearly defined: case sensitivity, Unicode normalization, Vietnamese diacritics, combining marks, and locale handling. If data is indexed under one rule while queries use another, prefix results can be wrong or missing.

## 7. Range Lookup: Lower Bound, Ordered Trees, and B+ Trees

Range queries retrieve keys lying between two bounds. For example:

- Orders timestamped from Oct 01 to before Nov 01.
- Products priced from 100,000 to 500,000.
- Students with scores from 8 to 10.
- Events with IDs within a specified interval.

With a sorted array, find the lower bound of `a`, then scan until keys no longer satisfy the upper bound `b`. If there are `k` results, the cost is typically:

~~~text
O(log n + k)
~~~

The `O(log n)` part locates the starting point; the `O(k)` part reads the results. If all results must be returned, the output cost is unavoidable.

With a balanced search tree, you can locate the start in `O(log n)` and then traverse successors through matching nodes, totaling `O(log n + k)`. With a B+ tree on external storage, linked leaf nodes help scan consecutive result pages.

Hash tables do not directly support range queries because hashing scatters keys across hash positions, losing ordering relationships. You can add an ordered index or scan the entire table, though that is a different strategy from direct range lookup.

### Choosing Boundary Conventions

Clearly define whether intervals are closed or open:

- `[a, b]`: includes both endpoints.
- `[a, b)`: includes `a`, excludes `b`.
- `(a, b]`: excludes `a`, includes `b`.
- `(a, b)`: excludes both endpoints.

Half-open intervals `[a, b)` are often convenient when partitioning time into consecutive intervals because `[a, b)` and `[b, c)` do not overlap at `b`.

When keys are timestamps, using half-open intervals also avoids issues caused by millisecond, microsecond, or nanosecond precision. Standardize time zones and timestamp normalization before indexing.

## 8. Multi-Field Composite Indexes

Many queries combine multiple conditions. For instance, an orders table has the fields:

- `customer_id`
- `created_at`
- `status`
- `total`

A composite index on `(customer_id, created_at)` can support the query:

~~~sql
SELECT *
FROM orders
WHERE customer_id = 42
  AND created_at >= '2026-10-01'
  AND created_at <  '2026-11-01'
ORDER BY created_at;
~~~

In a B-tree, the order of columns in the index matters greatly. The index `(customer_id, created_at)` typically supports an equality condition on `customer_id` followed by a range condition on `created_at`. It usually does not efficiently support a query filtering only on `created_at`, because timestamps are grouped inside each customer.

This is commonly called the **leftmost prefix** rule: a query can leverage leading columns of a composite index in order, given matching conditions and query types. Once a range condition is applied on a column, the ability to use subsequent columns for range positioning can be limited; they may still help filter or return values without reading the base record.

With a composite hash index, you generally must supply the entire key combination for efficient exact lookup. A hash index does not naturally create ordering per component.

When designing a composite index, consider:

1. Which column commonly has equality conditions?
2. Which column commonly has range or sorting conditions?
3. Does the query need to retrieve additional fields?
4. Is the key combination selective enough to reduce the number of records read?
5. Can other queries reuse the leading prefix of the index?

## 9. Secondary Indexes, Covering Indexes, and Storage Cost

A data structure may be organized by a primary key, while the application needs to look up records by multiple attributes. In that case, you can build **secondary indexes**.

For example, user data is stored by `user_id`, yet the application needs to search by email and by name. You can create:

- `user_id -> record`
- `email -> user_id`
- `name -> list of user_ids` or an ordered index on name

Each secondary index must store information pointing back to the base record, usually an ID or logical pointer/address. If there are many indexes, updating a single record may require modifying multiple structures.

A **covering index** includes enough fields needed for a query so that reading the base record is unnecessary. For example, an index on `(customer_id, created_at)` can include `status` if the query only needs the two key fields and status. Covering indexes reduce base-data accesses, but make the index larger, consume more memory, and increase update cost.

An index is not free. Account for:

- Space for keys and pointers/IDs.
- Balancing or bucket metadata.
- Maintenance cost on inserts, deletes, and key updates.
- Additional accesses when the index points to records stored elsewhere.
- Cost of rebuilding or compacting the index as data changes.

If a query occurs very rarely, an `O(n)` scan may be cheaper than maintaining an extra index on every write.

## 10. Quick Comparison of Options

The following table assumes `n` is the number of elements, `L` is the key/prefix length, `k` is the number of query results, and structures are implemented with their proper invariants.

| Structure | Strongest Queries | Search | Typical Updates | Considerations |
|---|---|---:|---:|---|
| Direct array | By index or dense integer domain | `O(1)` | `O(1)` in place | Wastes memory if domain is sparse |
| Unsorted array | Scan, iterate | `O(n)` | Append `O(1)` amortized | No fast search index |
| Sorted array | Ordered, range | `O(log n)` to locate | Middle insert/delete `O(n)` | Good reads, expensive middle updates |
| Hash table | Exact key | `O(1)` expected, `O(n)` worst | `O(1)` expected, with resize | No native order/range support |
| Balanced tree | Key, order, range | `O(log n)` | `O(log n)` | Nodes and metadata consume memory |
| Trie | Prefix | `O(L)` to locate prefix | Depends on key length | Fast per character, can use many nodes |
| B+ tree | Key, order, range on large data | `O(log_B n)` I/O | `O(log_B n)` I/O typical, with split/merge | Optimized for pages and range scans |
| Heap | Priority min/max retrieval | `O(1)` peek root; `O(log n)` pop/delete root | `O(log n)` insert | Does not replace an ordered search tree |

Do not read the table as a contest to simply pick the structure with the smallest complexity. A hash table's expected `O(1)` does not mean it is always faster than an array; string hashing costs, cache misses, key distribution, and metadata size can all affect the outcome.

## 11. Example Index Design for a Product Catalog

Suppose a store has one million products. Each product has:

- `product_id`: unique ID.
- `sku`: unique stock-keeping unit.
- `name`: product name.
- `price`: price.
- `category_id`: category ID.

The application runs these queries:

1. Open the detail page by `product_id`.
2. Look up SKU code `sku`.
3. List products in ascending price order.
4. Suggest products whose names start with “máy tính”.
5. Fetch products within a price range of a category.

One possible design is:

| Query | Suggested Index | Reason |
|---|---|---|
| `product_id = ?` | Hash map or direct array if IDs are dense | Exact-key lookup |
| `sku = ?` | Hash map | Unique key, no ordering needed |
| `ORDER BY price` | B-tree/B+ tree or sorted array | Ordered traversal |
| `name starts with ?` | Trie or ordered name index | Prefix search |
| `category_id = ? AND price in range` | Composite index `(category_id, price)` | Equality on category, range on price |

If data changes infrequently, a sorted array by price may suffice. If prices change often, a B-tree/B+ tree allows updates without shifting the whole array. If names rarely change but prefix queries are very common, a trie or ordered string index may be worthwhile.

You do not have to create every index immediately. Measure common queries, observe current scan times, and add indexes when read gains outweigh storage and update costs.

## 12. Choosing a Structure by Workload

You can follow this process during design:

1. **List actual queries.** Write down search predicates, result types, ordering, and average result counts.
2. **Classify queries.** Label by index, exact key, order, prefix, range, or composite.
3. **Determine key domain and uniqueness.** Are keys dense or sparse, immutable or mutable, unique or duplicated?
4. **Select candidate structures.** Arrays for indices, hashes for exact equality, trees for order/range, tries for prefixes.
5. **Compute read and write costs.** Include index memory, index updates, resizes, splits/merges, and base record access.
6. **Verify invariants.** Is order preserved after inserts/deletes? Are hash and equality consistent? Does the trie mark end-of-key? Do secondary indexes always point to existing records?
7. **Measure on a representative workload.** Use realistically distributed data; measure latency, throughput, memory, and page reads.
8. **Review redundant indexes.** If two indexes serve the same query and one yields little benefit, consider dropping it to reduce write cost.

A good choice is usually a small set of complementary indexes. Creating too many indexes can slow down every write and increase the risk of indexes drifting out of sync with base data if updates are not applied consistently.

## 13. Invariants to Maintain

Each index type has its own invariants:

- **Direct array:** indices must lie within the allocated domain; the mapping from index to element must be unambiguous.
- **Hash table:** equal keys must produce equal hashes; buckets and slot states must stay consistent; collision handling must never lose keys.
- **Sorted array:** sorted order must be preserved after every update; the comparison rule must be stable.
- **Search tree:** subtree keys must obey the ordering relation; balanced trees must maintain balance conditions.
- **Trie:** paths must correspond to prefixes; key-ending nodes must be distinguished from nodes that are merely prefixes of longer keys.
- **Secondary index:** every index entry must point to a valid record; when modifying or deleting a record, related indexes must be updated under the same transaction or appropriate consistency mechanism.

If a field used as an index key is modified, the old entry must be removed and a new entry added. Modifying only the base record without updating the index can cause queries to return stale data or fail to find the record.

## 14. Conclusion

No single data structure is optimal for every type of lookup. Arrays fit direct positions and contiguous data; hash tables fit exact key matching; sorted arrays and balanced trees support ordering and range queries; tries support prefixes; B+ trees organize indexes efficiently across pages for large datasets.

Start from the query, identify the keys and value domain, and balance read speed against memory and update costs. When an application has multiple query types, a few targeted secondary indexes may be needed. Every index must have explicit invariants and be maintained alongside the base data; only then are its lookup benefits reliable throughout the lifetime of the data structure.
