# Checking Element Preservation, Ordering, and Consistency Across Indices

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we learn how to build and select arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs based on operations, invariants, and time and memory costs. A data structure can work on a few examples while silently dropping elements, duplicating entries, corrupting order, or leaving secondary indices pointing to deleted records.

Verifying data structures therefore requires more than checking one sample output. We must define what must be preserved after every operation, which ordering must be maintained, and whether different lookup paths still describe the exact same dataset. Three key verification pillars are **element preservation**, **order preservation**, and **cross-index consistency**.

## 1. Start from Contracts and Invariants

Before writing tests, describe the data structure's contract:

- What constitutes a valid state of the structure?
- What inputs does each operation take and what results does it return?
- Which portions of state may the operation mutate?
- Which properties must hold before and after the operation?
- How are missing elements, duplicate keys, or empty structures handled?

An **invariant** is a condition that must always hold in every valid state of the structure. For example:

- An array with `size` valid elements and `capacity` slots satisfies `0 ≤ size ≤ capacity`.
- A stack preserves last-in, first-out order.
- A queue returns elements in enqueue order.
- A search tree maintains key ordering between each node and its subtrees.
- A min-heap maintains parent priority no greater than its children.
- A secondary index contains no keys pointing to non-existent records.

A correct operation starts from a valid state, transitions to another valid state, and returns results conforming to the contract.

Separate two verification checks:

1. **External outcome checks:** callers see the right elements, order, and return values.
2. **Internal state checks:** pointers, sizes, buckets, metadata, and secondary indices still obey invariants.

A structure can return the right answer on one call while leaving internal state corrupted, exposing the bug only on a later operation.

## 2. What Is Element Preservation?

Element preservation means an operation adds, removes, replaces, or transforms elements strictly per contract. Elements outside the scope of change must remain present with the proper multiplicity.

Distinguish **sets** from **multisets**:

- A set cares only whether a value appears; occurrence count does not matter.
- A multiset tracks the multiplicity of every value.

For example:

~~~text
Before: [A, B, A, C]
After proper sorting: [A, A, B, C]
~~~

Both sequences have the same elements and counts, even though positions changed. Comparing only sets would fail to notice if one `A` disappeared while another value was duplicated in a way that kept the unique value set unchanged.

A general check is comparing multisets:

~~~python
from collections import Counter

before = ["A", "B", "A", "C"]
after = ["A", "A", "B", "C"]

assert Counter(before) == Counter(after)
~~~

This works when elements are hashable. For complex or unhashable records, compare by unique ID, normalize to tuples, or count by identifying key.

Not every operation preserves all elements. Specify the exact rule:

| Operation | What Must Be Checked |
|---|---|
| Sort | Pre- and post-multisets are equal |
| Reverse array | Multiset unchanged; order is reversed |
| Filter by predicate | Result contains exactly matching elements, preserving multiplicities |
| Insert | Result contains all old elements plus exactly one new element |
| Delete one element | Decrements count of only the target element per contract |
| Update value | Record ID/identity preserved; only target fields changed as requested |
| Merge two datasets | Each element appears per the chosen duplicate rule |

For instance, removing a value from a multiset usually drops one occurrence; removing from a set eliminates its presence entirely. These two contracts differ and must be explicit in tests.

## 3. Checking Ordering After Operations

Ordering can be part of the contract or merely an implementation artifact. Determine which applies before testing.

### Linear Order

For arrays or lists, linear order is the front-to-back sequence of elements. Stacks and queues also define specific ordering rules:

- Stack: the last pushed element must be popped first.
- Queue: the first enqueued element must be dequeued first.
- Deque: elements are added and removed at either end per defined rules.

For example, a queue receiving A, B, C must return A, B, C across successful dequeues absent other removals or mutations.

### Sorted Order

For ordered structures, verify adjacent element relations. If a sequence is sorted ascending by comparator `less`, the condition is:

~~~python
for i in range(1, len(values)):
    assert not less(values[i], values[i - 1])
~~~

This verifies no later element is smaller than its predecessor under the comparator. For descending order, flip the comparison accordingly.

Never assume every type can be compared with `<`. If the structure accepts a custom comparator, tests must use that exact comparator. Comparators must also obey consistent rules; if comparison outcomes vary over time or violate transitivity, tree ordering and sorting become ill-defined.

### Stable Order

A **stable** sort preserves the relative order of elements with equal keys. For example, orders placed on the same day retain their original order when sorted by date.

To test stability, tag each element with its initial index:

~~~python
items = [
    ("Lan", 2),
    ("Minh", 1),
    ("An", 2),
    ("Binh", 1),
]

tagged = [(key, original_pos, name)
          for original_pos, (name, key) in enumerate(items)]

result = candidate_sort(tagged, key=lambda x: x[0])

for i in range(1, len(result)):
    previous = result[i - 1]
    current = result[i]
    if previous[0] == current[0]:
        assert previous[1] < current[1]
~~~

Test stability only when promised by contract. An unstable sort is entirely valid if the contract guarantees only key order.

## 4. Checking Core Structures

Each structure has distinct invariants. General element-count checks should pair with structure-specific checks.

| Structure | Invariants to Check | Post-Operation Checks |
|---|---|---|
| Dynamic array | `0 ≤ size ≤ capacity`; valid elements lie in used range | Insert/delete drops no elements; resize preserves order |
| Linked list | `next`/`prev` links valid; `head`/`tail` consistent; acyclic if disallowed | Traverse all nodes, verify count matches `size`, verify back links |
| Stack | LIFO order | Pop sequence matches reversed push sequence, accounting for removals per contract |
| Queue | FIFO order | Dequeue sequence matches enqueue order |
| Hash table | Each key sits in its valid slot/bucket; no keys lost on resize | All keys remain reachable; count and duplicate rules hold |
| Search tree | Ordering holds across entire tree; no node breaks duplicate rules | Inorder traversal is ordered; node counts and links are accurate |
| Heap | Parent obeys priority relation with every child | Sequential extractions follow priority order; element count preserved |
| Graph | Adjacency lists and metadata obey directed/undirected conventions | All edges have valid endpoints; symmetric edges if undirected |

### Linked Lists

Checking only `head.next` or `tail.prev` is insufficient. In a doubly linked list, every link must match in both directions:

- If `x.next = y`, then `y.prev = x`.
- If `x.prev = y`, then `y.next = x`.
- `head.prev` and `tail.next` must be null if no sentinel is used.
- Traversed node count must equal `size`.
- If cycles are disallowed, traversal must terminate.

Floyd's algorithm (slow/fast pointers) detects cycles in a singly linked list in `O(n)` time and `O(1)` auxiliary space.

### Search Trees

Never compare a node only with its direct children. A node deep in the left subtree must remain smaller than every ancestor imposing an upper bound. Checkers should pass lower and upper bounds recursively:

~~~text
validate(node, lower, upper):
    if node is null:
        return valid

    if lower exists and key(node) <= lower:
        report error

    if upper exists and key(node) >= upper:
        report error

    check left subtree with (lower, key(node))
    check right subtree with (key(node), upper)
~~~

This describes a tree disallowing duplicate keys. If duplicates are permitted, adjust bounds and duplicate-placement checks to match the concrete contract.

### Heaps

A min-heap guarantees only that each parent key is no greater than its children's keys. It does not guarantee the backing array is sorted. Therefore, checking `values[i] ≤ values[i+1]` is wrong for heaps in general. Verify every parent-child edge via index arithmetic or node links.

## 5. Differential Testing Against a Reference Model

A strong technique for verifying data structures is comparing against a simpler, more trustworthy reference model.

For instance, test a hash set against a Python `set`; test a priority queue by maintaining a list and scanning for the minimum; test an ordered tree against a list re-sorted after every operation.

Reference models need not be fast. They need simplicity and clear semantics to act as comparison baselines.

For example, testing a multiset supporting `add`, `remove_one`, and `count`:

~~~python
from collections import Counter

reference = Counter()
candidate = CandidateMultiset()

def add(value):
    reference[value] += 1
    candidate.add(value)
    assert candidate.count(value) == reference[value]

def remove_one(value):
    expected = reference[value] > 0
    result = candidate.remove_one(value)

    assert result == expected
    if expected:
        reference[value] -= 1
        if reference[value] == 0:
            del reference[value]

    assert candidate.total_size() == sum(reference.values())
~~~

`CandidateMultiset` is the structure under test. After every operation, we compare the outcome and total count against the reference model. You can add a method dumping all candidate elements to compare full `Counter`s after every step.

Reference models shine when operations interact intricately. A bug may surface only after a chain of inserts, deletes, resizes, and lookups; testing calls in isolation misses accumulated corruption.

## 6. Checking Consistency Between Primary and Secondary Indices

Applications commonly store primary records by ID and maintain multiple indices for lookup by SKU, email, category, timestamp, or price. Indices are different views over the same underlying record set.

Suppose a catalog maintains:

- `records`: ID → primary record.
- `by_sku`: SKU → ID.
- `by_category`: category → set of IDs.
- `by_price`: sorted list of `(price, ID)` pairs.

We must uphold these relationships:

1. Every record in `records` has a unique SKU and `by_sku` maps that SKU back to the exact ID.
2. Every ID in `by_category` exists in `records`, and that record belongs to that category.
3. Every record appears exactly once in `by_price` with its current price.
4. `by_price` is sorted by `(price, ID)` so tie-breaking among equal prices is deterministic.

An independent checker can rebuild expected indices from primary data:

~~~python
def validate_catalog(catalog):
    records = catalog.records

    # Rebuild SKU index from primary data.
    expected_by_sku = {
        record["sku"]: record_id
        for record_id, record in records.items()
    }

    # Contract assumes SKUs are unique.
    assert len(expected_by_sku) == len(records)
    assert catalog.by_sku == expected_by_sku

    # Rebuild category index.
    expected_by_category = {}
    for record_id, record in records.items():
        category = record["category_id"]
        expected_by_category.setdefault(category, set()).add(record_id)

    actual_by_category = {
        category: set(ids)
        for category, ids in catalog.by_category.items()
        if ids
    }
    assert actual_by_category == expected_by_category

    # Rebuild ordered price list.
    expected_by_price = sorted(
        (record["price"], record_id)
        for record_id, record in records.items()
    )
    assert catalog.by_price == expected_by_price
~~~

This validator treats `records` as the source of truth and reconstructs expected indices. Full structural comparisons catch discrepancies in both directions:

- **Missing entries:** a record exists yet is absent from an index.
- **Orphan entries:** an index holds an ID no longer in primary data.
- **Mismatched keys:** SKU or price in an index disagrees with the record.
- **Duplicate entries:** the same record appears multiple times in a unique index.
- **Wrong order:** entries are present yet out of sorted order.

Where duplicate keys are allowed, indices must store lists or sets of IDs per key. The validator must then reconstruct multi-valued mappings rather than using a single-valued dictionary that overwrites duplicates.

## 7. Checking After Inserts, Deletes, and Updates

Indices often drift when an operation updates primary data without updating all secondary views.

Suppose a new product is added. Logical steps require:

1. Check that ID and SKU do not already exist if required unique.
2. Insert the record into `records`.
3. Insert the SKU into `by_sku`.
4. Add the ID to `by_category`.
5. Insert `(price, ID)` into `by_price`.

Deleting a record must purge corresponding entries from all indices. Updating an SKU must remove the old key and add the new key. Updating price must remove the old price pair and insert the new price pair in position.

A common mistake is checking only from records to indices: verifying every record appears in each index. That misses orphan entries. Always verify the reverse direction too: every ID in an index exists and matches the primary record.

### Updating Multiple Indices Transactionally

If an update mutating multiple structures fails mid-way, data can end up half-updated. For example, a record changed its SKU while `by_sku` still points under the old SKU.

Strategies include:

- **Transactions:** update primary data and all indices inside one transaction; commit only when all succeed.
- **Locking:** guard the full update region with a mutex so other threads cannot see intermediate states.
- **Rollback:** if a step fails, undo completed steps.
- **Copy-on-write:** construct a complete new state and publish it atomically once ready.
- **Index rebuild:** in some systems, rebuild indices from primary data after a fault.

Which mechanism fits depends on concurrency needs, data size, and recovery requirements. Regardless of mechanism, the contract must clarify whether readers may observe intermediate states.

## 8. Property-Based Testing and Random Operation Sequences

Fixed-example tests cover only pre-imagined cases. **Property-based testing** generates diverse inputs or operation chains to verify general properties.

For example, rather than testing sort once on five items, generate many arrays with negative numbers, positives, duplicates, and empty arrays. Properties can include:

- Output has the same multiset as input.
- Output is sorted per comparator.
- Length stays unchanged.
- Sorting twice produces the same result as sorting once.
- Sorting an already sorted array leaves it unchanged.

A simple test can use a fixed-seed generator:

~~~python
import random
from collections import Counter

rng = random.Random(2026)

for _ in range(500):
    values = [rng.randint(-20, 20)
              for _ in range(rng.randint(0, 100))]

    result = candidate_sort(values)

    assert Counter(result) == Counter(values)
    assert all(result[i - 1] <= result[i]
               for i in range(1, len(result)))
    assert candidate_sort(result) == result
~~~

Fixed seeds make bugs reproducible. Once a sequence breaks a structure, save it as a regression test.

For stateful structures like hash tables, trees, or queues, generate command sequences:

~~~text
insert(A)
insert(B)
remove(A)
insert(C)
find(B)
resize()
remove(B)
find(C)
~~~

After each operation, do three things:

1. Compare return values with the reference model.
2. Check internal structure invariants.
3. Check consistency across related indices.

Per-step verification pinpoints the exact first operation that corrupted state, rather than discovering corruption at the end of a long chain.

## 9. Metamorphic Testing: Checking Relations Across Multiple Runs

Some problems make exact outputs hard to know beforehand for every input. **Metamorphic testing** checks relationships that must hold across outcomes of related inputs.

Useful relations:

| Transformation | Required Relation |
|---|---|
| Sort twice | Result unchanged after the first sort |
| Reverse sequence twice | Restores original sequence |
| Insert then remove same element at matching position | Restores initial state absent side effects |
| Rebuild indices from primary data | Pre- and post-rebuild query results match |
| Resize hash table | Set of key-value pairs remains unchanged |
| Inorder traversal of search tree | Produces identical sorted key sequence before and after rebalancing |
| Merge two sets and count | Total occurrences match merge rules |

For example, after resizing a hash table, bucket locations may shift while the set of key-value pairs stays invariant. Therefore, do not assert buckets stay fixed; assert every key remains findable and maps to the exact same value.

Metamorphic testing is especially valuable when a relation is easy to check even when an independent oracle is hard to write per case.

## 10. Checking Counts, IDs, and Operation Traces

Counting elements is necessary yet insufficient. Two structures can share the same `size` while holding different elements. Combine:

- **Size:** current count matches expected count.
- **ID multiset:** every ID appears the exact contract count.
- **Record values:** fields for each ID match primary data.
- **Operation trace:** return values follow history order.

For queues, log successful enqueues and compare against the dequeue sequence. For stacks, compare pops against reversed pushes. For trees, compare inorder against a sorted reference model. For hash tables, compare the complete key-value mapping after an operation sequence.

If IDs can be reused after deletion, define how old and new objects are distinguished. Generation numbers or non-reused IDs help tests catch stale references.

## 11. Testing Duplicates and Edge Cases

Many bugs emerge only at boundaries:

- Empty structure.
- Single element.
- Many elements sharing the same sort key.
- Inserting minimum or maximum keys.
- Deleting the first, last, or sole element.
- Resizing right as the table nears full.
- Deleting then re-inserting the same key.
- Keys with empty string, zero, or Unicode characters.
- Multiple records sharing a non-unique attribute.
- An index holding multiple entries pointing to records under a one-to-many contract.

Distinguish **unique keys** from **non-unique attributes**. For example, `user_id` may be unique while `city` is non-unique. A `city → user_id` index must support multiple IDs per city; using a single-value slot lets later records overwrite earlier ones.

When testing duplicates, specify comparison rules. Two strings can look identical visually while differing in Unicode representation; two floats may differ slightly due to rounding. Contracts must define normalization or comparators before testing.

## 12. Verifying Consistency Under Concurrent Access

If multiple threads use a structure, index checks must account for observation timing. An operation updating multiple indices can expose intermediate states; a concurrent checker may read half old state and half new state, triggering false failures or missing real bugs.

Approaches include:

- Running the checker under the same mutex protecting updates.
- Taking a consistent snapshot and validating the snapshot.
- Using a version counter: read version before and after scanning; if changed or mid-update, retry.
- Using transaction snapshots if storage supports them.
- Pausing writers in test environments to inspect quiescent state.

Concurrency checkers must distinguish memory/data safety from logical consistency. Absence of data races does not guarantee cross-index consistency; individually atomic operations can still leave inconsistent relationships across structures.

## 13. Cost and Placement of Verification Checks

A full validator typically scans the entire structure and all indices, costing `O(n)` time and auxiliary memory. For instance, rebuilding a category index and comparing against the live index visits every record.

Distinguish accordingly:

- **Full checks:** run in unit tests, property tests, debug builds, migrations, or post-recovery verification.
- **Incremental checks:** verify only regions touched by the latest operation.
- **Sampled checks:** pick a subset of records for fast spot-checks on huge datasets; may miss bugs in unsampled portions.

Never put a full `O(n)` check on every low-latency production operation unless intentionally designed for it. Keep cheap assertions on hot paths and run full validators at controlled checkpoints.

Validators should also stay independent of update logic. If both the updater and validator share the same buggy indexing helper, both produce and accept the same error. Recomputing from primary data via a simpler method reduces that risk.

## 14. Practical Verification Workflow

Apply this workflow to a data structure or index group:

1. **Write the contract.** Specify operations, outputs, duplicate rules, ordering, and missing-key behavior.
2. **List invariants.** Document size, pointers, ordering, heap properties, key relations, and index mappings.
3. **Create a reference model.** Use a simple structure with unambiguous semantics to mirror operations.
4. **Check preservation.** Compare pre/post multisets or ID sets per operation contract.
5. **Check ordering.** Use the official comparator; verify FIFO/LIFO, sorted order, and stability if required.
6. **Rebuild indices.** Derive expected mappings from primary data and compare bidirectionally against each secondary index.
7. **Generate operation sequences.** Combine fixed examples, seeded random inputs, and metamorphic transformations.
8. **Test edge cases.** Include empty data, duplicate keys, resizes, final-element deletions, and multi-field updates.
9. **Save bugs as regression tests.** Shrink failing traces and retain them to prevent regressions.
10. **Measure validator cost.** Pick full, incremental, or sampled checks per execution context.

## 15. Conclusion

A trustworthy data structure upholds everything its contract promises after every operation: elements are neither dropped nor duplicated unexpectedly, ordering holds per rules, and all indices describe the exact same underlying dataset.

Combine multiset checks, ordering checks, invariant validators, reference models, and bidirectional checks between primary and secondary indices. Property-based testing with random operation sequences uncovers cumulative bugs; metamorphic testing verifies cross-run relations. Under concurrent updates, use snapshots or proper synchronization so checkers observe consistent states. Systematic verification surfaces structural bugs early, protects data integrity, and grounds data structure choices in reliable evidence.
