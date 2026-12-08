# Maintaining Multiple Indexes on the Same Dataset and Consistency on Updates

## Why Does One Dataset Need Multiple Indexes?

A dataset is often queried in multiple ways. A product management system may look up records by ID, filter by category, search by name, and list by price. If products are stored only in an array or list, each query may have to scan many records. If only a hash table keyed by ID is used, ID lookup is fast, yet filtering by price still requires scanning the data.

One solution is to keep **a primary dataset** and build multiple **secondary indexes** serving different query types. For instance:

- A hash table mapping product IDs to records.
- An ordered search tree mapping prices to product IDs, supporting range queries.
- A category index mapping categories to sets of product IDs.
- A name index supporting prefix or full-text search depending on the chosen structure.

This organization allows each query to take an appropriate access path. However, when a record is inserted, deleted, or modified, every related index must be updated properly. If one index still holds an old price after the primary record's price changed, queries may return wrong results or miss data.

Therefore, multi-index design must always solve two questions simultaneously: **which index does each query need, and how do we ensure all indexes reflect the same version of the data?**

## Primary Data and Secondary Indexes

Choose one place as the source of truth. It stores the complete record and determines the current value of each field. Secondary indexes typically store search keys along with identifiers or references to the record, rather than duplicating the entire record.

For example, a product record:

~~~
Product {
    id: 501
    name: "Bàn phím cơ"
    category: "phụ kiện"
    price: 1250000
    updatedAt: 2026-11-30
}
~~~

The following indexes can be maintained:

~~~
primaryById:
    501 -> Product

byCategory:
    "phụ kiện" -> {501, 508, 512}

byPrice:
    (1250000, 501) -> 501
    (1790000, 508) -> 508
    (2200000, 512) -> 512

byName:
    normalizedName -> {productId, ...}
~~~

The price index stores pairs `(price, id)` to distinguish products sharing the same price. Using only price as a unique key would cause two equal-priced products to overwrite or drop an entry. For non-unique indexes, the index key typically needs to include the ID or point to a set of IDs.

### Choosing a Structure for Each Index

| Query Need | Suitable Index | Key Operation |
|---|---|---|
| Exact lookup by ID | Hash table, or direct array if IDs are contiguous and small | O(1) expected lookup with hash table |
| Find all records by category | Hash table from category to ID set | Retrieve ID group by key |
| Find products in a price range | Ordered search tree or B-tree | Locate start then scan range |
| Search by name prefix | Trie or suitable string index | Follow prefix characters |
| Full-text search | Inverted index | From term to document list |

Choose structures based on actual queries. Hash tables suit exact matching, while ordered trees suit range queries and ordered traversal. Do not create an index merely because a structure looks useful; every index consumes memory and increases update cost.

## Invariants Between Primary Data and Indexes

An invariant describes what must always hold true after an operation finishes. With multiple indexes, invariants must describe the relationship between primary records and each secondary index.

Suppose there is a record set P and indexes I_id, I_category, and I_price. The basic invariants are:

1. Every valid ID in P maps to exactly one record.
2. Every record in P has exactly one corresponding entry in the ID index.
3. For each product p, its ID is present in the group `I_category[p.category]`.
4. For each product p, the pair `(p.price, p.id)` exists in `I_price`.
5. No index contains an ID that no longer exists in P.
6. If an index enforces a uniqueness constraint, no two records violate that constraint.

For a non-unique index, one key can map to multiple IDs. For a unique index, each key may map to at most one ID. This rule must be documented explicitly in the data contract.

The general consistency condition can be expressed as:

~~~
For every live record p:
    every applicable secondary index contains the entry derived from p

For every secondary index entry e:
    e refers to a live record
    e.key equals the indexed value of that record
~~~

The first condition prevents indexes from missing records; the second prevents indexes from holding stale entries or outdated keys.

## Operations That Mutate Multiple Indexes

### Inserting a Record

When adding a new product, the system must add the record to the source of truth and insert corresponding entries into all secondary indexes.

~~~
insertProduct(product):
    begin transaction

    require product.id does not exist
    require product.sku is unique

    primaryById[product.id] = product
    bySku[product.sku] = product.id
    byCategory[product.category].add(product.id)
    byPrice.insert((product.price, product.id))

    commit transaction
~~~

If the SKU already exists, the operation must fail without leaving a half-inserted record in the primary store or other indexes. Uniqueness checks must be enforced atomically with the write: two threads checking an unused SKU simultaneously and both inserting must not both succeed.

### Updating an Indexed Field

Suppose product 501 changes price from 1,250,000 to 1,400,000. The ID index does not change because the ID is unchanged. The price index must remove the old pair and insert the new pair.

~~~
updatePrice(id, newPrice):
    begin transaction

    product = primaryById[id]
    oldPrice = product.price

    if oldPrice != newPrice:
        byPrice.remove((oldPrice, id))
        product.price = newPrice
        byPrice.insert((newPrice, id))

    commit transaction
~~~

If only `product.price` is modified without updating `byPrice`, price range queries will no longer reflect the record. If only the index is updated without changing the primary record, query results may point to a product whose price differs from the index key.

For records with multiple indexed fields, identify exactly which indexes are affected. For example, changing category requires moving the ID from the old category group to the new one; changing name may require deleting the old normalized name entry and adding the new one.

### Deleting a Record

Deleting a record must remove all entries depending on that record:

~~~
deleteProduct(id):
    begin transaction

    product = primaryById[id]
    if product does not exist:
        rollback
        return NOT_FOUND

    bySku.remove(product.sku)
    byCategory[product.category].remove(id)
    byPrice.remove((product.price, id))
    byName.remove(normalize(product.name), id)
    primaryById.remove(id)

    commit transaction
~~~

Deleting only the primary record leaves orphaned entries in the remaining indexes. Deleting only index entries leaves the record alive while making certain queries unable to find it.

In some systems, deletions are represented with a tombstone rather than freed immediately. Tombstones help synchronize replicas or asynchronously updated indexes, though a cleanup policy is needed so deleted data does not linger indefinitely.

## Transactions Keep Updates Consistent

When all primary data and indexes reside within a single management system supporting transactions, update them within one transaction. The goal is ensuring changes either commit together or roll back together.

ACID properties are commonly used to describe transactions:

- **Atomicity:** all changes in a transaction either succeed together or are aborted together.
- **Consistency:** a transaction transitions data from one invariant-satisfying state to another invariant-satisfying state.
- **Isolation:** concurrent transactions do not observe intermediate states in a way that violates the chosen isolation level.
- **Durability:** after a successful commit, changes are guaranteed to persist per the system's guarantees.

For example, when changing a product's price, a transaction deletes the old price key, updates the primary record, and inserts the new price key. Before commit, other operations under an appropriate isolation level do not see a committed state containing only half the changes. If an error occurs before commit, the system rolls back everything.

Distinguish a transaction from calling multiple update functions sequentially. Writing three statements in a row does not automatically provide atomicity. The storage engine must support transactions, or the application must design a recovery process itself.

### Commit Point and Recovery

A transaction typically goes through these phases:

1. Read the current version of the record and old index keys.
2. Check business rules and uniqueness constraints.
3. Write changes to the primary record and affected indexes.
4. Record sufficient recovery information according to the system's mechanism.
5. Commit to publish the results.
6. If failure occurs before commit, roll back applied changes.

In databases using write-ahead logging (WAL), log records must be durably written according to system rules before the corresponding data pages are written to disk. During crash recovery, the system uses the log to redo committed changes and undo uncommitted changes per its design. WAL is a durability and recovery technique; it does not replace identifying the exact set of indexes to update.

## Updating Multiple Indexes in Concurrent Environments

Transactions handle atomicity at the storage layer, yet multiple transactions can still contend on the same record or index keys. Isolation and synchronization mechanisms are needed to prevent lost updates, unique-key violations, or deadlocks.

### Updating the Same Record

Two threads both read a product price of 100; one changes it to 120, and the other changes it to 90. If both write without conflict control, the later write may overwrite the earlier update. The price index may reflect the later writer's price, whereas business logic wanted conflict detection.

Common approaches:

- **Pessimistic locking:** lock the necessary record or keys before modifying; other transactions wait.
- **Optimistic concurrency control:** read along with a version, updating only if the version is unchanged; on conflict, retry or report an error.
- **MVCC:** retain multiple versions so transactions read from a snapshot, while writes create new versions and resolve conflicts per system rules.

Example optimistic update:

~~~
updateProduct(id, expectedVersion, newPrice):
    begin transaction

    product = read(id)

    if product.version != expectedVersion:
        rollback
        return CONFLICT

    update product.price = newPrice
    update all indexes affected by price
    product.version = product.version + 1

    commit
    return OK
~~~

The version check and update must execute atomically, usually via a conditional update statement or equivalent mechanism. Merely reading the version and checking it in application code without locking or comparing on write allows two threads to pass the check simultaneously.

### Uniqueness Constraints and Two Conflicting New Keys

Suppose two threads concurrently insert users with email `a@example.test`. Both may check that the email does not exist yet. If each then inserts its record without index-level protection, two records with the same email can be created.

The right approach is letting the unique index or equivalent constraint mechanism arbitrate conflicts directly during the write operation. A pre-check only helps surface an early message; it does not replace an atomically enforced uniqueness constraint.

### Lock Ordering Across Multiple Locks

A transaction may need to lock a record, a hash table bucket, and an index tree leaf node. If two transactions acquire locks in opposite orders, they can deadlock.

Define a total lock order, for example:

1. Lock records in ascending ID order.
2. Lock buckets in ascending index order.
3. Lock tree regions from root to leaf.

All execution paths must follow the same rule. In database management systems, most internal locks are managed by the engine; the application still needs to handle deadlocks or serialization failures by retrying transactions under a bounded policy.

Do not assume a specific physical lock order of an engine unless system documentation guarantees it. Rely on the storage engine's contract and handle conflict errors it returns.

## When Indexes Reside in Separate Systems

Sometimes the primary record lives in a relational database, the search index lives in a search engine, and the cache lives in Redis. A local transaction in the primary database cannot automatically commit changes atomically across all external systems.

In that case, explicitly choose the consistency model:

- **Strong consistency:** readers observe changes only after all required components confirm commit; usually requires distributed transaction protocols or tightly synchronized architectures.
- **Eventual consistency:** the primary record commits first, and index update events are processed afterward; for a period of time, indexes can be stale.
- **Versioned consistency:** the index carries the record's version; queries can inspect and discard stale results or wait until a minimum version is reached.

Do not call a system strongly consistent if external indexes update asynchronously and readers can see stale data.

### Transactional Outbox

A common way to avoid losing update events is the transactional outbox:

1. Inside the primary database transaction, update the record and insert an event into an outbox table.
2. Commit both changes.
3. A worker reads unprocessed events and sends them to the index or cache system.
4. The worker marks the event processed after receiving acknowledgment.
5. If delivery fails, the worker retries under a retry policy.

Because the record and outbox event are written in the same transaction, the system avoids committing a record without saving the event. However, the worker may deliver an event multiple times if it crashes after sending yet before marking completion. Therefore, consumers must be idempotent (able to receive the same event repeatedly without applying changes multiple times).

Events should carry a unique ID, record ID, version or change sequence number, operation type, and data needed to update the index. If events arrive out of order, the consumer can use the version to reject updates older than the current version.

### Outbox Flow Example

~~~text
Application
   |
   v
Transaction in Primary DB
   |-- update Product
   |-- insert IndexUpdateEvent into Outbox
   |
   v
Commit
   |
   v
Outbox Worker ---- retry on error
   |
   +----> Search Index
   |
   +----> Cache
~~~

In this model, the source of truth may already reflect a change while the search index has not yet updated. The API must decide whether that lag is acceptable. For operations needing immediate read-your-writes visibility, you can read directly from the source of truth, wait for the index to reach the required version, or return a syncing status.

## Designing Idempotent and Retryable Updates

In distributed environments, retries are normal. A request may be re-sent due to a timeout even though the previous attempt succeeded. If adding an index entry is not idempotent, the same event can create duplicate entries.

For example, `set index[key] = id` is generally idempotent for the same key and ID; `list.append(id)` is not idempotent without duplicate checks. For multi-valued indexes, use sets or a uniqueness constraint on the pair `(key, id)`.

A version-aware index consumer can work as follows:

~~~
applyIndexEvent(event):
    current = indexVersion[event.recordId]

    if event.version <= current:
        return ALREADY_APPLIED

    apply change described by event
    indexVersion[event.recordId] = event.version
    return APPLIED
~~~

To avoid succeeding on the index change yet failing to update the version, both steps must execute atomically inside the index system, or have an equivalent recovery mechanism. Version checks skip stale events; they do not magically create transactions if separate storage writes can fail independently.

For delete events, retain tombstones or deletion versions long enough so delayed old events do not recreate deleted entries. Immediately purging version records prevents consumers from distinguishing an old insert event from the latest state.

## Costs of Multiple Indexes

Each index speeds up matching queries while increasing storage and update cost. On inserting a record, the system may have to update the primary store and m indexes. If each index requires an O(log n) operation, total write cost scales on the order of O(m log n), excluding transaction, I/O, and locking overhead.

Primary costs include:

- **Memory:** each index stores keys, IDs, pointers, nodes, or auxiliary structures.
- **Write amplification:** one logical update triggers multiple physical writes.
- **Write latency:** transactions must wait to update and commit affected indexes.
- **Contention:** multiple transactions may update the same key or index region concurrently.
- **Maintenance:** rebuilding, validating, compacting, or dropping unused indexes.

Not every field warrants its own index. An index should serve queries frequent or important enough to justify write and memory overhead.

### Composite Indexes

When queries frequently filter on multiple fields together, a composite index can replace multiple single-field indexes. For example, `(category, price)` supports filtering by category and then retrieving products by price range within that category.

However, field order in a composite index matters. The index `(category, price)` suits queries constraining `category` with an optional range on `price`. It does not necessarily serve queries filtering solely on `price` without `category`. Choose field order according to query patterns.

### Covering Indexes

A covering index contains all fields needed to answer a query, avoiding base-record reads. This reduces read I/O while making the index larger and raising update cost when duplicated fields change.

Covering indexes fit frequent read queries with a stable set of output fields. Do not stuff every field into an index, as memory and write amplification can grow substantially.

## Checking and Repairing Consistency

Even with transactions or an outbox, tools are needed to detect drift. Software bugs, migrations, data imports, operational incidents, or consumer bugs can cause indexes to diverge from primary data.

### Reconciliation from the Source of Truth

A batch verification job can run:

1. Read each primary record.
2. Compute expected index keys from current fields.
3. Verify corresponding index entries exist.
4. Find index entries pointing to IDs that no longer exist.
5. Log discrepancies and repair via transactions or a safe rebuild process.

Reconciliation pseudocode:

~~~
validateIndexes():
    for product in primaryById:
        assert bySku[product.sku] == product.id
        assert byCategory[product.category].contains(product.id)
        assert byPrice.contains((product.price, product.id))

    for id in everyIdInSecondaryIndexes:
        assert primaryById.contains(id)
~~~

In large systems, stopping the entire service to verify is unnecessary. Data can be partitioned, verified via snapshots or versions, discrepancies logged, and repairs applied in batches. If data mutates during verification, ensure reconciliation compares against a single snapshot or replays changes occurring after the snapshot.

### Rebuilding an Index

If a secondary index is corrupted or untrusted, rebuild it from the source of truth:

1. Create a new index in a separate staging state.
2. Scan a snapshot of the primary data and populate corresponding index entries.
3. Track changes occurring during the rebuild via logs or change events.
4. Apply incremental changes to the index being built.
5. Verify counts and invariants.
6. Switch read references to the new index via an atomic publish or versioning mechanism.
7. Retain the old index long enough for in-flight readers to finish before freeing it.

Do not delete an index currently serving queries before the replacement index is complete and verified. For distributed data, cutover may require tracking checkpoints and versions to avoid missing events.

## Comprehensive Example: Online Store

Suppose a store has one million products. Main queries include:

- Look up a product by ID.
- Look up a product by SKU.
- Filter products by category and price range.
- Search by name prefix.
- Update price, category, and stock status.

A possible design is:

| Component | Structure | Purpose |
|---|---|---|
| Canonical record | Table or array stored by ID | Primary data source |
| ID index | Hash table or primary key | Record lookup |
| SKU index | Hash table with uniqueness constraint | Exact lookup |
| Category-price index | Ordered tree or composite B-tree | Filtering and sorting within category |
| Name index | Trie or search index | Prefix/keyword search |

When moving a product from the accessories category to devices, the transaction must:

1. Read the current record and verify its version.
2. Remove the ID from the accessories group.
3. Add the ID to the devices group.
4. Update the composite category-price key.
5. Update the primary record and version.
6. Commit all changes.

If the search index lives in a separate system, the primary transaction also inserts an outbox event. A worker updates the search index by version, retrying on failure. During the lag window, search queries might not yet see the new category, so the API must document the consistency level it promises.

## Multi-Index Design Process

1. **List queries:** specify filter conditions, result ordering, returned fields, and frequencies.
2. **Choose the source of truth:** determine what governs the current value of each record.
3. **Choose minimal indexes:** match each query type to hash tables, trees, tries, inverted indexes, or composite indexes.
4. **Write invariants:** specify the relation between each record and every related index entry.
5. **Design update transactions:** define insert, update, delete, and duplicate-key handling.
6. **Design concurrency:** choose isolation, locks, or versions; define deadlock and conflict handling.
7. **If external systems exist:** choose strong or eventual consistency; design outbox, retries, versions, and idempotency.
8. **Measure costs:** track memory, write latency, write amplification, cache hits, and query efficiency.
9. **Verify and recover:** build reconciliation tools, rebuild workflows, and safe index cutovers.

## Conclusion

Multiple indexes enable the same dataset to serve diverse queries: hash tables for exact lookups, ordered trees for range queries, grouped indexes for attribute filtering, and string indexes for name search. Every index must be treated as part of the data state that must be maintained.

Sound design starts from the source of truth and the invariants tying records to indexes. When all components reside within a single transactional system, update them within one transaction. When indexes live in separate systems, define the consistency level, use an outbox or equivalent mechanism, handle idempotent retries, and track versions. Finally, balance query gains against memory, write amplification, and operational overhead so you retain only the indexes truly needed.
