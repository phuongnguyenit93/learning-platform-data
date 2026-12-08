# Validating Multiway Tree Invariants Across Update Sequences

A multiway tree may still contain all expected keys after an insertion or deletion while already suffering structural corruption: a node has too few keys, child count mismatches key count, a subtree sits in the wrong interval, or leaves no longer share the same depth. These bugs may not surface in a single point lookup; they often reveal themselves only after a sequence of updates.

For a B-tree, correctness is protected by a set of invariants that must hold **after every completed update**. Verification therefore goes beyond running a few sample queries. We must validate occupancy, key ordering, key-to-child count ratios, leaf depth, tree acyclicity, and metadata consistency. Then we must compare tree contents against a reference model to catch cases where the structure is valid yet keys were dropped or duplicated.

This lesson belongs to the **Multiway Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the focus is on **invariants, operations, and time/space complexity**. This lesson uses B-trees under the **minimum degree t** convention as the concrete model to demonstrate how to verify invariants across an insert/delete sequence, design a validator, and test against a reference model.

## 1. Scope and B-tree Conventions

This lesson uses a B-tree of minimum degree t, where t is an integer and t >= 2. Keys inside each node are unique and sorted ascending under the same comparator. An empty tree is represented by root = None.

For a B-tree of minimum degree t:

| Property | Rule |
| --- | --- |
| Max keys in any node | 2t - 1 |
| Min keys in a non-root node | t - 1 |
| Min keys in a non-empty root | 1 |
| Max children of an internal node | 2t |
| Min children of a non-root internal node | t |
| Min children of the root if internal | 2 |
| Children of an internal node with k keys | Exactly k + 1 |
| Depth of all leaves | Equal |

**The root has an occupancy exception.** The root does not need at least t-1 keys; a non-empty root only needs at least one key. If the root is internal, it must have at least two children. If deletion leaves the root with zero keys and one child, that child becomes the new root. If the root becomes empty with no children, the tree becomes empty.

These invariants describe standard B-trees. B+ trees may use different separator, record, and leaf-link rules; if validating a B+ tree, write a validator matching that exact variant instead of applying these rules blindly.

## 2. Invariants to Validate

A comprehensive validator must check all of the following groups simultaneously.

### 2.1. Occupancy: Key Count in Every Node

Let k be a node's key count:

- Every node has k <= 2t-1.
- Every non-root node has k >= t-1.
- The root of a non-empty tree has k >= 1.
- Keys inside a node strictly increase under a unique-key policy.

A node with fewer keys than the minimum bound is in **underflow**. A node with more keys than the maximum bound is in **overflow**. An update operation is complete only after both conditions are resolved.

### 2.2. Arity: Child Count Must Equal Key Count Plus One

Leaf nodes have 0 children. An internal node with k keys must have exactly k+1 children. Example:

~~~text
[20]                 has 2 children
[20 | 40]            has 3 children
[10 | 30 | 50]       has 4 children
~~~

Never accept an internal node with fewer or more than k+1 children. Each subtree corresponds to one interval between separator keys.

### 2.3. Key Ordering and Subtree Bounds

For a node with keys k1 < k2 < ... < km, subtrees must lie within their corresponding intervals:

- C0: all keys smaller than k1.
- Ci: all keys between ki and k(i+1).
- Cm: all keys greater than km.

Ancestor bounds must also hold. Checking child keys only against their immediate parent is insufficient; a descendant might satisfy its immediate parent's interval while violating an ancestor's bound.

### 2.4. Balance: All Leaves at the Same Depth

All leaves must have the exact same edge distance from the root. If one leaf is at depth 3 and another at depth 4, the tree is not a valid B-tree, even if occupancy and key order are correct.

### 2.5. Structure Must Truly Be a Tree

A node must not form a cycle through its children, and a node must not appear simultaneously under two different parents. While traversing, the validator should track the identity of each visited node. Encountering the same object again indicates a cycle or shared node and must be rejected.

### 2.6. Optional Metadata

If the implementation stores extra fields, verify their consistency:

- Parent pointers must point back to the exact parent node.
- Subtree size must equal total keys across the entire subtree.
- Key counters or element counts at the root must match actual keys.
- If leaf links exist as in a B+ tree, leaf links must follow key order without skipping or duplicating nodes.

The validator only checks fields the implementation actually stores; never assume metadata exists if the node lacks that field.

## 3. Why Validate After Every Update?

A B-tree often mutates structurally across multiple internal steps. For example, inserting into a full node can split the node, promote the middle key to the parent, and split the parent if it is also full. Deletion may borrow from a sibling or merge with a sibling; merging can underflow the parent and propagate to the root.

If you check only at the end of a long sequence, catching a failure makes it hard to tell which operation broke the invariant. Validating after every completed operation narrows down the bug:

~~~text
Create empty tree
   |
insert(k1)
   |
Validate all invariants
   |
insert(k2)
   |
Validate all invariants
   |
delete(k3)
   |
Validate all invariants
   |
... continue update sequence
~~~

Distinguish two points in time:

- **While an operation is running:** intermediate states may temporarily have overflow/underflow if permitted by the algorithm; those states are not yet a finished tree exposed to callers.
- **After the operation succeeds:** all B-tree invariants must hold.

If an operation fails or aborts, the implementation must have a clear contract: roll back to the previous state, or raise an error without exposing a half-updated tree. This is the atomicity requirement for updates.

## 4. Checking Occupancy and the Root Exception

With t = 2, every non-root node has 1 to 3 keys. A non-empty root has 1 to 3 keys. With t = 3, non-root nodes have 2 to 5 keys.

Example t = 3:

~~~text
Valid non-root node:   [10 | 20]
Invalid non-root node: [10]
Valid non-root node:   [10 | 20 | 30 | 40 | 50]
Overfull node:         [10 | 20 | 30 | 40 | 50 | 60]
~~~

The root may have fewer keys than regular nodes. For instance, with t = 3, a leaf root containing one key is valid. A validator enforcing min keys = t-1 on the root would falsely reject valid trees.

### 4.1. Empty Root After Deletion

After a chain of merges, the root may lose its last key. If the root still has one child, that child must be promoted to root:

~~~text
Before:
             []
            /
         [10 | 20 | 30]

After:
         [10 | 20 | 30]
~~~

Never leave a 0-key root with a single child if the standard representation requires collapsing the root. If neither keys nor children remain, root must become None.

## 5. Checking Child Counts and Interval Ordering

For a node with m keys, the child list must have m+1 elements. Child ordering matters: the i-th child must hold keys in the interval defined by its adjacent separators.

Example:

~~~text
                 [20 | 50]
                /    |    \
               C0    C1    C2
~~~

Conditions:

- C0 contains only keys < 20.
- C1 contains only keys in (20, 50).
- C2 contains only keys > 50.

Subtree C1 cannot contain 55, even if 55 exceeds some key deep inside C1. Every key in C1 must respect both parent separator bounds.

### 5.1. Propagating Bounds Downward

When the validator descends into C0, upper bound is 20. Descending into C1, lower bound is 20 and upper bound is 50. Descending into C2, lower bound is 50. Bounds from higher ancestors are carried down and tightened with new bounds.

This enforces global ordering and catches bugs deep in the tree that local comparisons miss.

## 6. Checking Leaf Depth

The validator maintains a shared leaf_depth value:

1. Upon hitting the first leaf, record its depth.
2. Upon hitting every subsequent leaf, compare its depth with the recorded value.
3. If they differ, the tree violates the balance invariant.

Example:

~~~text
                 [40]
                /    \
             [20]    [60]
             /  \    /  \
           [10] [30][50] [70]
~~~

All leaves are at depth 2.

Counterexample failing only depth:

~~~text
                    [40]
                   /    \
                [20]    [60]
                /  \    /  \
              [10][30][50] [70]
                           /  \
                         [65] [80]
~~~

With t = 2, all internal nodes have one key and two children; keys sit in valid intervals. Yet leaves 10, 30, 50 are at depth 2 while 65 and 80 are at depth 3. The validator must reject this tree.

## 7. B-tree Validator in Python

The example below uses nodes with two lists:

- keys: keys in the node, strictly increasing.
- children: list of subtrees; empty if leaf.

The validator checks occupancy, arity, global key ordering, leaf depth, and node identity. If nodes have parent pointers or subtree_size, it checks those two metadata fields as well.

~~~python
_UNBOUNDED = object()


class BNode:
    def __init__(self, keys=None, children=None, parent=None):
        self.keys = [] if keys is None else keys
        self.children = [] if children is None else children
        self.parent = parent


def validate_btree(root, t):
    if not isinstance(t, int) or isinstance(t, bool) or t < 2:
        raise ValueError("minimum degree t must be an integer >= 2")

    if root is None:
        return True

    seen = set()
    leaf_depth = None

    def visit(node, is_root, depth, lower, upper, expected_parent):
        nonlocal leaf_depth

        if node is None:
            return (False, 0)

        # Detect cycles or the same node attached under two parents.
        identity = id(node)
        if identity in seen:
            return (False, 0)
        seen.add(identity)

        if not isinstance(node.keys, list):
            return (False, 0)
        if not isinstance(node.children, list):
            return (False, 0)

        keys = node.keys
        children = node.children
        key_count = len(keys)

        # 1. Occupancy and root exception.
        if key_count > 2 * t - 1:
            return (False, 0)

        if is_root:
            if key_count < 1:
                return (False, 0)
        elif key_count < t - 1:
            return (False, 0)

        # 2. Parent pointer, if the implementation stores it.
        if hasattr(node, "parent") and node.parent is not expected_parent:
            return (False, 0)

        # 3. Keys in node must be strictly increasing and within bounds.
        try:
            for i in range(1, key_count):
                if not (keys[i - 1] < keys[i]):
                    return (False, 0)

            for key in keys:
                if lower is not _UNBOUNDED and not (lower < key):
                    return (False, 0)
                if upper is not _UNBOUNDED and not (key < upper):
                    return (False, 0)
        except (TypeError, ValueError):
            return (False, 0)

        # 4. Leaves must share the same depth.
        if len(children) == 0:
            if leaf_depth is None:
                leaf_depth = depth
            elif leaf_depth != depth:
                return (False, 0)

            subtree_size = key_count
            if (
                hasattr(node, "subtree_size")
                and node.subtree_size != subtree_size
            ):
                return (False, 0)
            return (True, subtree_size)

        # 5. Internal node with k keys must have exactly k+1 children.
        if len(children) != key_count + 1:
            return (False, 0)

        if is_root:
            if len(children) < 2:
                return (False, 0)
        elif len(children) < t:
            return (False, 0)

        # 6. Check each subtree with separator and ancestor bounds.
        total_keys = key_count

        for i, child in enumerate(children):
            child_lower = lower if i == 0 else keys[i - 1]
            child_upper = upper if i == key_count else keys[i]

            child_ok, child_size = visit(
                child,
                False,
                depth + 1,
                child_lower,
                child_upper,
                node,
            )
            if not child_ok:
                return (False, 0)

            total_keys += child_size

        if (
            hasattr(node, "subtree_size")
            and node.subtree_size != total_keys
        ):
            return (False, 0)

        return (True, total_keys)

    valid, _ = visit(root, True, 0, _UNBOUNDED, _UNBOUNDED, None)
    return valid
~~~

### 7.1. Scope of the Validator

The validator assumes:

- Keys can be compared reliably with the less-than operator.
- No duplicate keys.
- Empty tree is root = None.
- Nodes use lists for keys and children.
- Parent pointer, if present, uses None for root's parent.
- Subtree size, if present, counts total keys in the subtree, not node count.

If using custom comparators, composite keys, or a different duplicate policy, update comparisons and bounds accordingly. This validator verifies B-tree structure; it does not replace testing the business outputs of your API.

### 7.2. Validator Complexity

Let N be node count and n be total key count:

- Every node is visited once if the tree is valid.
- Every key is checked for ordering and bounds.
- Every child link is traversed once.
- Time is O(N+n), often written O(n) since N <= n+1 for non-empty trees.
- Auxiliary space is O(N) for the visited-identity set and O(h) for the call stack.

For a valid B-tree, h = O(log_t n). On corrupted structures containing cycles, the identity set halts when revisiting a node rather than recursing infinitely. If handling untrusted inputs that could be abnormally deep, consider an iterative validator to avoid recursion limits.

## 8. A Validator Is Not Enough: You Need a Reference Model

A tree can satisfy every structural invariant yet hold the wrong set of keys. For example, during a merge, code might accidentally drop a key; the remaining tree could still pass occupancy, arity, order, and leaf depth.

Therefore, after each operation, compare contents against a simple independent model, such as a Python set or sorted list.

Under a unique-key policy:

- insert(k): add k to the reference model.
- delete(k): remove k if present.
- search(k): result must match the model.
- inorder(): must equal the sorted reference key list.

The reference model does not need high performance. Its purpose is providing a trustworthy ground truth to cross-check the B-tree.

### 8.1. Helper Function After an Operation

Suppose a B-tree implementation provides:

- root: current root.
- insert(key): insert key.
- delete(key): delete key if present.
- inorder_keys(): return ascending keys.

We can write a helper:

~~~python
def assert_tree_matches(tree, reference_keys, t):
    assert validate_btree(tree.root, t)
    assert tree.inorder_keys() == sorted(reference_keys)
    assert len(tree.inorder_keys()) == len(reference_keys)
~~~

In real tests, avoid calling inorder_keys twice if it builds a large list; store the result once and check both order and length.

### 8.2. Testing Search and Missing Keys

For every key in the reference model, search must report found. For keys outside the set, search must report not found. Test keys between separators, keys smaller than min, and keys larger than max.

Do not test search only on inserted keys; separator bugs can leave a key existing in the tree yet unreachable by search.

## 9. Checking After Insert: Splits and Root Growth

During insertion, bugs typically appear in:

- Splitting a full node yet failing to push the median to parent.
- Partitioning keys yet partitioning subtrees wrongly.
- Forgetting to update parent's child count.
- Splitting the root yet failing to update the tree's root pointer.
- Creating a node with fewer than t-1 keys.
- Placing a key in the wrong interval after splitting.

With t = 2, inserting 10, 20, 30 creates a full root:

~~~text
[10 | 20 | 30]
~~~

Next, insert 40 top-down: split root first, promote median 20 to be the new root, then insert 40 into the right node:

~~~text
             [20]
            /    \
          [10]  [30 | 40]
~~~

After the operation, verify:

- Root has 1 key, valid.
- Both leaf nodes have 1 and 2 keys, within 1..3.
- Root has 2 children, matching k+1.
- Leaves share depth 1.
- Inorder is 10, 20, 30, 40.

Inserting 50 and 60 next can fill and split the right node; after each completed insert, run the validator and compare against the reference model.

### 9.1. Inserting Duplicate Keys

If the policy enforces unique keys, inserting an existing key must have explicit semantics: reject, update value, or return unchanged status. In all three cases, key count must not grow unexpectedly.

Tests should record key counts before/after and verify inorder contains no duplicates. Never let duplicate handling create two equal keys if the validator enforces strict order.

## 10. Checking After Delete: Borrow, Merge, and Root Collapse

Deletion is a complex source of bugs because underflow can propagate up to parents.

### 10.1. Borrowing from a Sibling

If a node lacks keys and a sibling has more than t-1 keys, we can borrow a key via the parent's separator. Afterward verify:

- Receiving node meets occupancy.
- Sibling does not drop below min occupancy.
- Separator in parent is replaced with the right key.
- If internal, a corresponding child pointer transferred.
- Child count per node still equals key count plus one.

### 10.2. Merging with a Sibling

If borrowing is impossible, merge two sibling nodes with a separator from the parent. With t = 2, each node might have one key; after merging, the new node has three keys, matching max = 3.

After merging, the parent loses one key and one child. The parent may underflow, so repairs can continue upward.

### 10.3. Root Collapse

If the root loses its last key after merging and has only one child left, that child must become the root. Without root collapse, the tree might retain a redundant empty level or the validator will flag the root as invalid.

### 10.4. Post-Delete Verification Contract

After every delete, including deleting a non-existent key, verify:

- Tree remains valid.
- Key count changes according to semantics.
- If deleting an existing key, that key is gone from inorder/search.
- All other keys remain.
- Root collapsed properly if needed.
- Metadata such as subtree_size updated.

## 11. Reproducible Update-Sequence Testing

A thorough test sequence should include ascending inserts, descending inserts, random operations, and deletions triggering underflow, borrow, merge, and root collapse.

Example helper assuming a BTree class implementing insert, delete, search, and inorder_keys:

~~~python
def run_sequence(BTree, t, operations):
    tree = BTree(t)
    reference = set()

    for operation, key in operations:
        if operation == "insert":
            tree.insert(key)
            reference.add(key)

        elif operation == "delete":
            tree.delete(key)
            reference.discard(key)

        else:
            raise ValueError("unsupported operation")

        # Validate structure after every completed update.
        assert validate_btree(tree.root, t)

        # Validate contents and order against reference model.
        actual = tree.inorder_keys()
        expected = sorted(reference)

        assert actual == expected
        assert len(actual) == len(reference)

        # Every key in the model must be found.
        for expected_key in expected:
            assert tree.search(expected_key) is True

    return tree
~~~

The name and return type of search depend on the implementation; if the API returns a node or value, adjust assertions accordingly. What matters is checking after **every** update, not waiting until the end of the sequence.

### 11.1. Generating Pseudo-Random Operation Sequences

Use a fixed seed so failures are reproducible:

~~~python
import random


def randomized_sequence(BTree, t, seed=2026, steps=500):
    rng = random.Random(seed)
    tree = BTree(t)
    reference = set()

    for _ in range(steps):
        key = rng.randrange(0, 200)

        if rng.random() < 0.6:
            tree.insert(key)
            reference.add(key)
        else:
            tree.delete(key)
            reference.discard(key)

        assert validate_btree(tree.root, t)

        expected = sorted(reference)
        actual = tree.inorder_keys()
        assert actual == expected

        for probe in (0, key, 199, 200):
            assert (tree.search(probe) is True) == (probe in reference)

    return tree
~~~

This is model-based testing. It does not prove every possible sequence is bug-free, yet it uncovers combinations of split/borrow/merge that static hand-crafted examples miss. On failure, record the seed and step index for reproduction.

### 11.2. Shrinking Failing Sequences

When a long sequence fails the validator, shrink the sequence by dropping operations unnecessary to trigger the failure. The goal is finding the shortest sequence reproducing the bug, for example:

~~~text
insert(10)
insert(20)
insert(30)
insert(40)
delete(10)
delete(20)
~~~

A tiny sequence pinpoints whether the bug sits in split, borrow, merge, or root collapse. Never patch just to pass a sample test; understand which invariant was violated.

## 12. Validating Metadata and Auxiliary Links

Implementations may store extra parent pointers, subtree_size, or leaf links. These fields do not replace core B-tree invariants; they add extra conditions to validate.

### 12.1. Parent Pointers

If nodes have parent:

- Root must have parent = None.
- Each child must have parent equal to the node holding it.
- No child is referenced by two parents.
- On split, borrow, and merge, all parent pointers of affected nodes and transferred children must be updated.

The validator in Section 7 already checks parent pointers if nodes define that attribute.

### 12.2. Subtree Size

If subtree_size counts total keys in the subtree:

\[
subtree\_size(v)=keys(v)+\sum_{c\in children(v)}subtree\_size(c).
\]

After split, borrow, merge, or root collapse, recompute metadata on affected nodes. A structurally valid B-tree with stale subtree_size can return wrong rank/select or count-range results.

The validator in Section 7 checks subtree_size if that attribute exists with these semantics.

### 12.3. Leaf Links in B+ Trees

B+ trees usually link leaves for sequential range scans. With that structure, verify:

- Every leaf.next points to the next leaf in key order.
- Links form no unintended cycles.
- If previous pointers exist, next/previous stay consistent.
- Walking leaves in order produces the exact left-to-right leaf sequence.
- Keys collected along leaf links match full-tree traversal.

Leaf-link conditions are B+ tree extensions; they are not required fields for basic B-trees in this lesson.

## 13. Atomicity and Update Safety

A split/merge operation can mutate many pointers and keys. If an error hits mid-operation, the tree can be left invalid. Update APIs should uphold clear contracts:

- Publish the new state only after the entire operation finishes.
- If an error occurs before commit, roll back or retain a copy of the prior state.
- With transactions or write-ahead logs, the validator can run at commit boundaries in test environments.
- Under concurrent threads, synchronize so readers never observe half-updated intermediate states.

Running an O(n) validator after every production update is unnecessary and too costly for large trees. Yet in tests, debug builds, or property-based testing, full validation after every operation is invaluable. Production systems rely on proven algorithms, local checks, transactions, and monitoring.

## 14. Complexity of Validation and Testing

Let n be total keys, N node count, and h tree height:

| Task | Time | Auxiliary space | Purpose |
| --- | --- | --- | --- |
| Validate entire B-tree | O(N+n), usually O(n) | O(N+h) | Verify all invariants |
| Full tree inorder | O(n) | O(h) or O(h+output) | Verify order and contents |
| Search single key | O(log_t n) | O(1) or O(h) by implementation | Verify lookup |
| Compare with reference set/list | O(n log n) if sorting model | O(n) | Catch dropped/duplicated keys |
| Validate subtree_size metadata | O(N+n) if recomputing tree | O(h) | Verify augmentation |
| Validate after every update in m-step sequence | O(mn) overall if full validation each step | O(n) | Catch bugs at exact step |

O(mn) cost can be large, yet that is testing overhead, not the complexity of a B-tree operation. One can use local checks in debug mode and periodic full validation; correctness suites should still retain a full-verification mode.

## 15. Common Mistakes

1. **Checking only key counts.** Subtrees can have wrong intervals or leaves at varying depths.
2. **Enforcing min occupancy on the root like regular nodes.** The root has an exception.
3. **Forgetting arity.** An internal node with k keys must have k+1 children.
4. **Comparing keys only against immediate separators.** Descendants can still violate ancestor bounds.
5. **Not checking leaf depth.** The tree might still answer lookups while no longer being B-tree balanced.
6. **Failing to catch shared child pointers or cycles.** Recursive validators can loop infinitely or overlook aliasing.
7. **Running only structural validation without comparing contents.** A dropped key can leave behind a structurally valid tree.
8. **Comparing inorder only at the end of a sequence.** Hard to pinpoint which step broke; check after each update.
9. **Not testing duplicate keys and deleting absent keys.** These cases require clear semantics.
10. **Forgetting to update parent pointers after split/merge.** Downward paths work while upward navigation fails.
11. **Forgetting to update subtree_size.** Search passes while rank/select fails.
12. **Forgetting root collapse after merge.** Empty root with one child stays unnormalized.
13. **Confusing intermediate states with committed states.** Temporary underflow/overflow is allowed only internally while repairing.
14. **Using unrecorded random seeds.** Bugs become hard to reproduce.
15. **Testing only inserts, skipping deletes.** Borrow/merge usually harbor far more edge cases.
16. **Applying a B-tree validator to B+ trees unadjusted.** Separators and leaf links have different semantics.

## 16. Self-Practice Exercises and Hints

**Exercise 1.** For a B-tree of minimum degree t = 3, a non-root node has 1 key. Is it valid?

*Hint:* No. Non-root nodes require at least t-1 = 2 keys.

**Exercise 2.** An internal node has 3 keys and 4 children. Does it satisfy arity? What else must be checked?

*Hint:* Yes, since k+1 = 4. Still need to check occupancy, key order/subtree bounds, and leaf depth.

**Exercise 3.** A tree has a one-key root with two children; both children are one-key leaves. With t=2, is the tree valid?

*Hint:* Yes, if keys in both leaves lie in the right intervals and root has two children; leaves share depth 1.

**Exercise 4.** Why does the validator need a visited-identity set?

*Hint:* To detect cycles or the same node attached under two parents, preventing infinite recursion and non-tree structures.

**Exercise 5.** After deletion, a B-tree passes occupancy, arity, order, and leaf depth, yet is missing a previously inserted key. Does a structural validator catch this?

*Hint:* Not necessarily. You must compare inorder against a reference model to catch dropped keys.

**Exercise 6.** When splitting a full root, why does height increase by one while equal leaf depth stays valid?

*Hint:* All old subtrees sit under two new nodes on the same level; every leaf increases depth uniformly by one.

**Exercise 7.** When a merge leaves the root with no keys and only one child, what must be done?

*Hint:* Promote that child to be the new root and remove the empty root level.

**Exercise 8.** If nodes store subtree_size, what is the validation formula?

*Hint:* Key count at the node plus subtree_size of all children; for leaves, subtree_size equals key count in the leaf.

**Exercise 9.** Why can validating the whole tree after every operation in tests take O(mn) for m operations?

*Hint:* Each validator pass visits O(n) keys/nodes; repeating m times totals O(mn) relative to peak size.

**Exercise 10.** A random sequence fails the validator at step 217. What should you do to turn that failure into a useful test?

*Hint:* Save the seed and sequence, shrink the sequence to find the minimal reproducer, and keep it as a regression test.

## 17. Key Takeaways

- In a B-tree of minimum degree t, nodes have at most 2t-1 keys; non-root nodes have at least t-1 keys; non-empty root has at least one key.
- An internal node with k keys must have exactly k+1 children; leaves have 0 children.
- Keys inside each node must strictly increase and every subtree must stay within intervals determined by separators and ancestors.
- All leaves must share the same depth; this is the balance invariant of a B-tree.
- Validators should detect cycles or shared nodes, and verify parent pointers and metadata if stored by the implementation.
- Structural validators alone cannot catch all content bugs; compare inorder/search against a reference model.
- Checking after **every completed update** pinpoints the exact failing operation.
- Insert must handle splits; delete must handle borrow/merge and root collapse; every operation must end in a valid state.
- Testing ascending/descending/random sequences with fixed seeds uncovers complex update combinations and makes bugs reproducible.
- Full O(n) tree validation is a test/debug tool; it does not need to run after every production update.

When testing a multiway tree across update sequences, separate two questions: **Is the structure still a valid B-tree, and does the tree still contain the exact key set demanded by the operation sequence?** The validator answers the first question; the reference model answers the second. Combining both after every operation is an effective way to catch split, borrow, merge, and metadata bugs before they turn into hard-to-trace failures.
