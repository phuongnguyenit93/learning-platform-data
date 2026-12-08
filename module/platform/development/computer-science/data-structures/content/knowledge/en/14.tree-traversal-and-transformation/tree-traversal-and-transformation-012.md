# Detecting When a Structure Is No Longer a Tree Due to Cycles or Multiple Parents

A structure originally designed as a **tree** can gradually lose its tree properties after a bad pointer assignment, an unintended node reuse, or an incomplete pointer transformation. Two major defects are **cycles** and **multiple parents**. A cycle can cause DFS/BFS traversals to loop forever; multiple parents can cause a node to appear in multiple branches, breaking algorithms that assume every node has a unique path from the root.

This lesson belongs to the **Tree Traversal and Transformation** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. We model child links as a directed graph, distinguish trees from DAGs and general graphs, detect cycles using colored DFS with an explicit stack, count incoming links to spot multiple parents, prove invariants, and establish safe validation and testing workflows. This connects directly with **stacks, queues, hash tables/sets, graphs, and tree transformations**: once a structure ceases to be a tree, algorithms must match the actual structure rather than variable names or original intent.

## 1. What Conditions Must a Rooted Tree Maintain?

In this lesson, we examine **rooted trees** represented via parent-to-child links. For binary trees, each node has at most two links: **left** and **right**.

A valid tree satisfies:

1. There is one **root**.
2. The root has **no parent**.
3. Every non-root node has **exactly one incoming parent–child link**.
4. Every node in the tree is **reachable from `root`** along child links.
5. There are **no cycles** following parent-to-child links.

~~~text
Valid tree:

             A
            / \
           B   C
          / \   \
         D   E   F

root = A
Each of B, C, D, E, F has exactly one parent.
No path following child links returns to an already visited node.
~~~

These conditions ensure a unique path from the root to every node—the foundation for defining parents, subtrees, depth, height, and traversal orders.

**Note on edges:** we consider only **parent → child** links. If a node class also stores a `parent` back-pointer for upward navigation, that back-link is navigation metadata; exclude it from the child graph when checking for cycles, or every parent–child pair would form a false bidirectional cycle.

## 2. When Is a Structure No Longer a Tree?

Two common structural defects:

### Cycle Along Child Links

~~~text
        A
       / \
      B   C
       \ /
        D
        |
        └────► B

A path can return to an already visited node.
~~~

A smaller example: **A.left = B** and **B.right = A**. Following child links gives **A → B → A**. A DFS without cycle checks will keep looping forever.

### A Node with Multiple Parents

~~~text
          A
         / \
        B   C
         \ /
          D

D is referenced by both B and C.
~~~

Here there is **no cycle**, yet D has two parents. The structure is a **DAG** (*directed acyclic graph*) if there are no back-paths. It may be a valid DAG in an application domain, yet it is **not a rooted tree** under our definition.

Both defects can occur together. For example, a node might both be referenced by two parents and have a link pointing back to an ancestor. Thus a validator should report **cycles** and **multiple parents** separately.

## 3. Modeling Child Links as a Directed Graph

We treat each node object as a **vertex**, and each non-None `left` or `right` link as a **directed edge** from parent to child.

~~~python
class TreeNode:
    def __init__(self, value, left=None, right=None):
        self.value = value
        self.left = left
        self.right = right
~~~

Valid tree example:

~~~python
d = TreeNode("D")
e = TreeNode("E")
b = TreeNode("B", d, e)
c = TreeNode("C")
root = TreeNode("A", b, c)
~~~

The child-link graph contains:

~~~text
A -> B
A -> C
B -> D
B -> E
~~~

We use two concepts:

- **Indegree:** the number of incoming edges to a node from parent nodes.
- **Parent set:** the set of distinct nodes having a child link pointing to that node.

In a valid tree, **indegree(root) = 0** and every other node has **indegree = 1**. If a node has indegree greater than 1, it has multiple **incoming links**; if those links come from different parent objects, it has multiple parents in the usual sense.

We must also catch the case where one parent accidentally assigns the **same node to both `left` and `right`**. There are then two incoming links from the same parent, even though the distinct parent set has size 1. This is still not a valid binary tree because the two branches are not independent.

## 4. Three Concepts to Distinguish: Cycle, Multiple Parents, and Shared Node

| Phenomenon | Characteristic | Has cycle? | Is a tree? |
| --- | --- | --- | --- |
| **Valid tree** | Root has no parent; every other node has one parent | No | Yes |
| **Shared-node DAG** | Two paths from root reach the same node | Not necessarily | No |
| **Cyclic graph** | A path along child edges returns to a node on the path | Yes | No |
| **One parent pointing both slots to same node** | E.g., `left` and `right` reference the same object | Not necessarily | Not a proper binary tree |
| **Root has an incoming link** | Another node links to `root` | Yes, if that node is reachable from `root` | No |

**Multiple paths to a node** indicate shared structure. **A cycle** indicates a loop path. Never rely on a single check to infer both.

A multi-parent DAG can be an **intentional design**, such as two expressions sharing a precomputed subexpression node. If the application needs sharing, call it a DAG/directed graph and use matching algorithms rather than forcing it to be a tree.

## 5. Detecting Cycles Using Three-Color DFS

A standard way to detect cycles in a **directed graph** is three-color DFS:

- **WHITE:** not yet discovered.
- **GRAY:** entered by DFS and still active; the node is currently on the active DFS path.
- **BLACK:** finished exploring all outgoing edges.

When inspecting edge **u → v**:

| Color of v | Meaning | Action |
| --- | --- | --- |
| WHITE | Unvisited | Descend into v |
| GRAY | On the active DFS path | Found a **back edge**, hence a cycle |
| BLACK | Already finished | Not evidence of a cycle; move to next edge |

~~~text
DFS currently on path:

    A (GRAY)
    |
    v
    B (GRAY)
    |
    v
    C (GRAY)

Edge C -> A exists:

    C (GRAY) ─────► A (GRAY)

This points back to an active ancestor => cycle exists.
~~~

Why does an edge to a BLACK node not prove a cycle? In a DAG, two branches can converge on a node already finished by an earlier branch. That is a shared/cross edge, not a path back to an active ancestor.

## 6. Why Use an Explicit Stack?

Recursive three-color DFS can detect cycles, yet a structure hundreds of thousands of nodes deep can overflow the call stack. We can simulate DFS using a stack storing **(node, next_child_index)**:

1. Push the node onto the stack and color it GRAY.
2. Inspect each outgoing edge of the node on top of the stack.
3. If the child is WHITE, color it GRAY and push a frame for the child.
4. If the child is GRAY, record a cycle.
5. If the child is BLACK, skip that edge.
6. Once all children are examined, color the node BLACK and pop its frame.

Each frame stores the **next edge index to inspect**, so returning to a parent resumes at the exact remaining position—the same state recursive calls store in call frames.

### Pseudocode

~~~text
for each unvisited start vertex:
    color[start] = GRAY
    stack = [(start, 0)]

    while stack is not empty:
        (u, next_index) = stack.top

        if u has finished all edges:
            color[u] = BLACK
            stack.pop()
            continue

        v = next outgoing neighbor of u
        increment next_index in u's frame

        if color[v] == WHITE:
            color[v] = GRAY
            stack.push((v, 0))
        if color[v] == GRAY:
            report cycle
        if color[v] == BLACK:
            continue
~~~

For a structure considered only from a single `root`, start at `root`. For a general graph with multiple components, start DFS from **every remaining WHITE vertex**.

## 7. Collecting the Reachable Graph and Counting Incoming Links

Before checking cycles and parent counts, collect all nodes **reachable from `root`** and their child edges. For binary trees, each node has at most two outgoing edges, making collection simple.

~~~python
def collect_binary_graph(root):
    """Collect reachable nodes and left/right edges.

    Uses id(node) so TreeNode does not need to be hashable.
    Inspects only child links, ignoring any parent attribute.
    """
    if root is None:
        return {}, {}, {}

    nodes = {id(root): root}
    children = {}
    incoming = {}
    pending = [root]

    while pending:
        node = pending.pop()
        node_id = id(node)
        if node_id in children:
            continue

        child_ids = []
        for child in (node.left, node.right):
            if child is None:
                continue

            child_id = id(child)
            nodes[child_id] = child
            child_ids.append(child_id)
            incoming.setdefault(child_id, []).append(node_id)

            if child_id not in children:
                pending.append(child)

        children[node_id] = child_ids

    return nodes, children, incoming
~~~

**Why use `id(node)`?** A node class might define equality without defining hashing, making objects unusable as dict/set keys. `id` gives an identifier valid for the object's lifetime. Keeping `nodes` also retains references to every node so no object is garbage-collected while its ID is in use.

`incoming[child_id]` records **every incoming link**, even when the same parent references the child in both slots. That lets us distinguish:

- **Incoming link count** for a node.
- **Distinct parent count** for the node.
- **Duplicate links from the same parent**.

The function inspects only the structure **reachable from `root`**. It cannot detect detached node objects sitting elsewhere in memory unconnected to `root`, as they do not belong to the reachable graph passed to the API.

## 8. Implementing Iterative Colored DFS and Extracting Cycle Paths

To explain errors clearly, beyond a `has_cycle` flag we can extract **one or more cycle paths**. When hitting a GRAY child, that node is already on the stack. The slice from that node to the top of the stack, followed by the node itself, forms a cycle.

~~~python
def find_directed_cycles(children):
    """Return cycle paths detected via three-color DFS.

    children: dict[node_id] -> list[node_id]
    """
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {node_id: WHITE for node_id in children}
    cycles = []

    for start in children:
        if color[start] != WHITE:
            continue

        color[start] = GRAY
        frames = [(start, 0)]
        position = {start: 0}

        while frames:
            node_id, next_index = frames[-1]

            if next_index >= len(children[node_id]):
                color[node_id] = BLACK
                frames.pop()
                position.pop(node_id)
                continue

            child_id = children[node_id][next_index]
            frames[-1] = (node_id, next_index + 1)

            if color[child_id] == WHITE:
                color[child_id] = GRAY
                position[child_id] = len(frames)
                frames.append((child_id, 0))
            elif color[child_id] == GRAY:
                begin = position[child_id]
                cycle_ids = [
                    frame[0] for frame in frames[begin:]
                ] + [child_id]
                cycles.append(cycle_ids)
            # BLACK: edge to already finished node, not a cycle.

    return cycles
~~~

**Color invariant:** every node in `frames` is GRAY; each GRAY node has an exact index in `position`; every node popped from `frames` is colored BLACK. Hence hitting a GRAY node guarantees the edge target sits on the active DFS path.

Each GRAY edge detects a cycle. If the graph contains multiple cycles, the output contains cycles discovered via those back edges; it **does not necessarily enumerate every possible simple cycle**. Enumerating all simple cycles is a separate problem whose output can grow exponentially.

## 9. Detecting Multiple Parents and Duplicate Child Links

After collecting `incoming`, we classify nodes:

- **Multiple distinct parents:** number of distinct parent IDs > 1.
- **Duplicate links from one parent:** the same parent ID appears multiple times in `incoming` for a child.
- **Non-root node with indegree ≠ 1:** violates tree structure, usually 0 or > 1 incoming links.
- **Root with indegree > 0:** `root` is referenced by another reachable node; in a finite graph reachable from `root`, this also creates a cycle.

~~~python
def inspect_parent_links(nodes, incoming, root):
    root_id = id(root) if root is not None else None
    multiple_parents = []
    duplicate_links = []
    invalid_indegree = []

    for node_id, node in nodes.items():
        parents = incoming.get(node_id, [])
        distinct_parents = list(dict.fromkeys(parents))

        if len(distinct_parents) > 1:
            multiple_parents.append({
                "node": node,
                "parents": [nodes[parent_id]
                            for parent_id in distinct_parents],
            })

        counts = {}
        for parent_id in parents:
            counts[parent_id] = counts.get(parent_id, 0) + 1
        for parent_id, count in counts.items():
            if count > 1:
                duplicate_links.append({
                    "parent": nodes[parent_id],
                    "child": node,
                    "link_count": count,
                })

        expected = 0 if node_id == root_id else 1
        if len(parents) != expected:
            invalid_indegree.append({
                "node": node,
                "actual": len(parents),
                "expected": expected,
            })

    return {
        "root_has_parent": bool(
            root_id is not None and incoming.get(root_id)
        ),
        "multiple_parents": multiple_parents,
        "duplicate_child_links": duplicate_links,
        "invalid_indegree": invalid_indegree,
    }
~~~

**Why not check only distinct parent count?** Because in `A.left is A.right` there are two incoming links from the same parent. The distinct parent set has only A, yet the binary tree is invalid: the two child slots are not independent subtrees. Thus both **edge count** and **distinct parent count** should be checked separately.

## 10. Combined Validator: Tree, Shared-Node DAG, or Cyclic?

We combine both checks: colored DFS for cycles, and `incoming` statistics for multiple parents / duplicate links.

~~~python
def inspect_binary_structure(root):
    if root is None:
        return {
            "is_tree": True,
            "reachable_count": 0,
            "cycle_paths": [],
            "root_has_parent": False,
            "multiple_parents": [],
            "duplicate_child_links": [],
            "invalid_indegree": [],
        }

    nodes, children, incoming = collect_binary_graph(root)
    cycle_ids = find_directed_cycles(children)
    parent_report = inspect_parent_links(nodes, incoming, root)

    is_tree = (
        not cycle_ids
        and not parent_report["root_has_parent"]
        and not parent_report["multiple_parents"]
        and not parent_report["duplicate_child_links"]
        and not parent_report["invalid_indegree"]
    )

    cycle_paths = [
        [nodes[node_id] for node_id in path]
        for path in cycle_ids
    ]

    return {
        "is_tree": is_tree,
        "reachable_count": len(nodes),
        "cycle_paths": cycle_paths,
        **parent_report,
    }
~~~

The output is more informative than a bare True/False. A structured report lets callers **reject data, log diagnostics, repair links, or switch to graph algorithms**.

Example:

~~~python
valid = TreeNode(
    "A",
    TreeNode("B", TreeNode("D"), TreeNode("E")),
    TreeNode("C"),
)
report = inspect_binary_structure(valid)
assert report["is_tree"]
assert report["cycle_paths"] == []
assert report["multiple_parents"] == []
~~~

**Assumption:** this validates a binary tree along `left/right` links across all nodes reachable from `root`. If a node class uses other child fields or is multi-way, swap the child-fetching part of `collect_binary_graph` with the appropriate child provider; colored DFS and indegree logic stay identical.

## 11. Example 1: Cycle Returning to an Ancestor

Create two nodes and wire a back-edge:

~~~python
a = TreeNode("A")
b = TreeNode("B")
a.left = b
b.right = a

report = inspect_binary_structure(a)

assert not report["is_tree"]
assert len(report["cycle_paths"]) >= 1
cycle_values = [
    node.value for node in report["cycle_paths"][0]
]
assert cycle_values == ["A", "B", "A"]
assert report["root_has_parent"]
~~~

The cycle path is **A → B → A**. Root A has an incoming link from B. In a finite graph reachable from A, an edge entering the root proves a path from the root back to the root—hence a cycle.

Calling a regular preorder function without `visited` would keep pushing A and B onto the stack forever. Validation must run **before** tree-only algorithms, or traversal itself must handle cycles appropriately.

## 12. Example 2: DAG with Two Parents and No Cycles

~~~python
shared = TreeNode("D")
b = TreeNode("B", left=shared)
c = TreeNode("C", left=shared)
root = TreeNode("A", left=b, right=c)

report = inspect_binary_structure(root)

assert not report["is_tree"]
assert report["cycle_paths"] == []
assert len(report["multiple_parents"]) == 1
assert report["multiple_parents"][0]["node"] is shared
assert len(report["multiple_parents"][0]["parents"]) == 2
~~~

There are no back-edges to ancestors, so colored DFS finds no cycles. Yet D has two distinct parents, B and C. The structure is a **shared-node DAG**, not a tree.

A plain preorder traversal without `visited` visits D twice: once via B and once via C. That may be desired when listing **all paths to nodes**, yet wrong when requiring **visiting each object once**.

## 13. Example 3: One Parent Pointing Both Branches to the Same Node

~~~python
child = TreeNode("X")
root = TreeNode("A", left=child, right=child)

report = inspect_binary_structure(root)

assert not report["is_tree"]
assert report["cycle_paths"] == []
assert report["multiple_parents"] == []
assert len(report["duplicate_child_links"]) == 1
assert report["duplicate_child_links"][0]["link_count"] == 2
~~~

There is neither a cycle nor two distinct **parent objects**. Still, A used the same node X for both `left` and `right` slots. In a standard binary tree, each child slot represents an independent subtree; two slots pointing to one object is **node sharing** that breaks tree structure.

This example shows why a report with only `has_cycle` and `has_multiple_parents` flags can miss a bug. You must count **incoming links**, not only distinct parents.

## 14. Why Is `visited` Alone Insufficient to Verify a Tree?

A DFS using `visited` prevents the program from **processing the same object twice**:

~~~python
def preorder_unique(root):
    if root is None:
        return []

    result = []
    visited = set()
    stack = [root]

    while stack:
        node = stack.pop()
        node_id = id(node)
        if node_id in visited:
            continue

        visited.add(node_id)
        result.append(node.value)

        if node.right is not None:
            stack.append(node.right)
        if node.left is not None:
            stack.append(node.left)

    return result
~~~

On cycles, `visited` ensures termination. On shared-node DAGs, `visited` prevents processing D twice. Yet **`visited` does not tell why a node appeared a second time**:

- The second encounter might come from **a cycle**.
- It might come from **a second parent**.
- It might come from **the same parent referencing both slots**.

If the goal is merely visiting every **reachable vertex once**, `visited` suffices. If the goal is **verifying tree structure**, colored DFS and indegree checks are required.

**Never treat `visited` as a silent fix for bad data.** Skipping the second encounter only hides sharing/cycles; it does not decide whether the application should retain or split nodes.

## 15. Validator Invariants

A reliable validator maintains these conditions:

### During Graph Collection

1. `nodes[id]` holds the exact node object corresponding to that ID.
2. `children[id]` lists all non-None child edges, including duplicate-slot edges.
3. `incoming[child_id]` has one entry per **incoming edge** to `child`, not just one per distinct parent.
4. Every vertex in `nodes` is reachable from `root`.

### During Colored DFS

1. WHITE means DFS has not visited the node yet.
2. GRAY corresponds exactly to nodes currently on the active stack.
3. BLACK means all outgoing edges have been explored.
4. An edge to GRAY points back to the active path, proving a cycle.
5. An edge to BLACK must never be treated as a cycle.

### When Confirming a Tree

For root `r` and reachable node set `V`:

\[
\operatorname{indegree}(r)=0
\]

\[
\forall v\in V,\ v\ne r:\quad
\operatorname{indegree}(v)=1.
\]

Additionally, the graph has no cycles and no duplicate links pointing both child slots to the same node. Under the single-root reachable model, if these hold then every non-root node has a unique parent and a unique path from `root`.

**No need to scan arbitrary objects in memory:** only nodes in the provided structure / reachable from `root` are in scope for validation.

## 16. When Nodes Have a `parent` Attribute

Many tree structures store bidirectional links:

~~~python
class ParentNode:
    def __init__(self, value):
        self.value = value
        self.parent = None
        self.left = None
        self.right = None
~~~

Linking A as the parent of B:

~~~python
a = ParentNode("A")
b = ParentNode("B")
a.left = b
b.parent = a
~~~

If you include **both `left/right` and `parent`** in the same graph when checking for cycles, you get:

~~~text
A.left -> B
B.parent -> A
~~~

That is a two-way cycle by design, **not a cycle in the parent–child hierarchy**. Therefore define clearly which edge type belongs to the check:

- To validate top-down tree structure, inspect only **`left/right/children`**.
- To validate consistency of parent pointers, separately verify **`child.parent is parent`**.
- Never include `parent` back-pointers as child edges.

### Checking Whether Parent Pointers Are Consistent

~~~python
def parent_pointer_mismatches(root):
    if root is None:
        return []

    mismatches = []
    seen = set()
    stack = [root]

    if root.parent is not None:
        mismatches.append({
            "node": root,
            "expected_parent": None,
            "actual_parent": root.parent,
        })

    while stack:
        node = stack.pop()
        node_id = id(node)
        if node_id in seen:
            continue
        seen.add(node_id)

        for child in (node.left, node.right):
            if child is None:
                continue
            if child.parent is not node:
                mismatches.append({
                    "node": child,
                    "expected_parent": node,
                    "actual_parent": child.parent,
                })
            stack.append(child)

    return mismatches
~~~

If a node has two parents yet only one `parent` field, at least one parent–child edge will mismatch the stored `parent` pointer. This check complements **indegree** rather than replacing it: some multi-parent bugs show up in both reports.

## 17. When to Reject, Repair, or Accept Shared Structures?

Not every non-tree structure is corrupted data. The right action depends on **application semantics**:

| Case | Interpretation | Handling |
| --- | --- | --- |
| Proper rooted tree | Unique path from root to each node, acyclic | Use standard tree algorithms |
| Intentional shared-node DAG | Multiple parents share an immutable/reused node | Use DAG algorithms, topological order, or memoization |
| Disallowed cycle | Links form an unintended loop | Reject, report error, trace offending edge |
| Multiple parents from accidental attach | Unintended sharing | Identify true owner parent; detach/copy or remove bad link |
| Structure has both cycles and sharing | More general graph | Do not run tree algorithms until a policy is chosen |

If an application needs to turn a DAG back into a tree, there are at least two distinct options:

1. **Duplicate shared nodes:** each parent branch gets an independent copy of the node and possibly its subtree. Define payload, ID, and external-reference copy rules.
2. **Pick one owning parent:** keep the node in one branch and remove links from other parents. You need domain rules to know which link is authoritative.

When a cycle exists, identify **which edge is invalid** before cutting. Detection can report a cycle path, yet cannot guess which edge to delete without domain rules.

## 18. Safe Tree Transformations: Pre- and Post-Checks

Operations such as **attaching a subtree**, **pruning a branch**, or **swapping children** can accidentally introduce cycles or multiple parents.

### Example: Attaching a Subtree at a New Position

Suppose we want to attach `subtree` as the left child of `parent`. Before mutating, ask:

- Is `subtree` currently owned by another parent?
- Is `subtree` equal to `parent` or an ancestor of `parent`?
- Will attaching it create a path from `subtree` back to `parent`?
- If nodes have `parent` pointers, how should both directions be updated?

A necessary condition to attach without creating a cycle is that **`parent` must not lie inside `subtree`**. Check this by traversing from `subtree` to see if `parent` is reachable. Also, to keep the tree unshared, `subtree` must have no other owning parent or must be detached/copied per contract.

### Pre-Attach Check Pattern

~~~python
def reachable_by_children(start, target):
    if start is None:
        return False

    seen = set()
    stack = [start]
    while stack:
        node = stack.pop()
        if node is target:
            return True
        node_id = id(node)
        if node_id in seen:
            continue
        seen.add(node_id)

        if node.right is not None:
            stack.append(node.right)
        if node.left is not None:
            stack.append(node.left)
    return False


def can_attach_as_left_child(parent, subtree):
    if subtree is None:
        return True
    if subtree is parent:
        return False
    # If parent lies under subtree, attaching creates a cycle.
    if reachable_by_children(subtree, parent):
        return False
    return True
~~~

This is only a **basic cycle check** for attaching a child link. To guarantee no multiple parents, you must also know whether `subtree` is already referenced by another parent and whether ownership transfer is allowed. If `subtree` already sits under another branch, attaching it without detaching the old link creates sharing.

**Avoid non-atomic check-then-update under concurrency:** between verification and attachment, another thread can alter the structure. Wrap **check + update** in a lock or transaction.

### Post-Transformation Verification

After a batch of updates, re-run:

- Cycle check.
- Root-has-no-parent check.
- Every other node has indegree 1.
- `parent` pointer consistency if present.
- Reachable node count and domain invariants.

If updates happen very frequently, running full `O(V+E)` validation after **every** edit can be too costly. In that case, design proven local preconditions, run periodic audits, or encapsulate structure inside a data structure that strictly enforces parent–child invariants.

## 19. Complexity, Testing, and Common Pitfalls

Let **V** be the number of reachable nodes and **E** be the number of child links. For binary trees, E is at most 2V; for multi-way trees, E can be larger depending on child counts.

| Task | Time | Auxiliary memory |
| --- | --- | --- |
| Collect nodes and edges | O(V + E) | O(V + E) to store graph/incoming relations |
| Iterative three-color DFS | O(V + E) | O(V) colors and up to O(V) stack |
| Count indegree / parent sets | O(V + E) | O(V + E) when storing all parents |
| Check parent pointers | O(V + E) | O(V) visited/stack |
| Full tree validation | O(V + E) | O(V + E) if keeping detailed reports |

For binary trees, each node has at most two outgoing edges so **E = O(V)**, making the entire validation **O(V)** time and **O(V)** memory. You cannot use only `O(h)` stack if you must retain **colors, indegrees, and full parent reports**; that metadata scales with vertices/edges.

### Essential Test Cases

1. **Empty tree:** accepted per `root is None` contract.
2. **Single node:** no cycle, root indegree 0.
3. **Valid multi-level tree:** every non-root node has indegree 1.
4. **Self-loop:** `root.left = root`, must report cycle.
5. **Two-node cycle:** `A → B → A`.
6. **Long cycle:** `A → B → C → D → B`.
7. **Two-parent DAG:** same node referenced by B and C, no cycle yet multiple parents.
8. **Same parent, both slots:** `A.left is A.right`, duplicate child link.
9. **Root re-referenced:** `root` has an incoming edge and a cycle.
10. **Duplicate node values:** never confuse value equality with node identity.
11. **Large depth:** non-recursive detection must complete without relying on the call stack.
12. **Parent pointers:** inconsistencies between child links and `parent` fields must be reported separately.

### Common Pitfalls Table

| Pitfall | Why it falls short | Right approach |
| --- | --- | --- |
| Running plain DFS assuming input is a tree | Can loop forever on cycles | Validate or use `visited` matching the goal |
| Using only `visited` | Cannot tell cycles apart from shared children | Three-color DFS + indegree |
| Treating every edge to a visited node as a cycle | Edges to BLACK in a DAG are not cycles | Only edges to GRAY are back edges in directed DFS |
| Counting only distinct parents | Misses one parent pointing both slots to same node | Count both edge count and distinct parent count |
| Using `node.value` as identifier | Distinct nodes can share values | Use object identity or stable IDs |
| Including `parent` back-links in child DFS | Every parent–child edge forms a false 2-cycle | Walk only parent → child edges for tree validation |
| Checking only whether root has a parent | Cycles can sit inside a branch not reaching root | Run colored DFS across all reachable nodes |
| Mutating links immediately upon finding an issue | Can cut valid domain edges | Report paths/edges first, then apply explicit repair policy |
| Assuming every multi-parent DAG is corrupted data | Apps sometimes share nodes intentionally | Separate tree-contract violations from domain bugs |
| Non-atomic check then update | Another thread can introduce a cycle in between | Synchronize check + update together |

### Property-Based Checks

Beyond output sequence comparisons, these properties catch bugs:

1. **Exact node count:** every full-tree traversal returns n items (for a valid tree).
2. **Value preservation:** all traversal orders yield the same multiset of values despite different orderings.
3. **Single-node agreement:** on a one-node tree, all three outputs match.
4. **Double mirror:** `mirror(mirror(tree))` restores the original link structure.
5. **Bottom-up calculation:** `subtree_sizes(root)` equals n, and every leaf has `size = 1`.
6. **Iterative–recursive equivalence:** on small validated trees, cross-check two independent implementations.
7. **High-depth testing:** use a left or right chain exceeding standard recursion limits to verify iterative checks do not rely on the call stack.

## 20. Verification Workflow and Self-Check Questions

When given a structure expected to be a tree that shows anomalies:

1. **Identify edge type:** inspect only parent-to-child links; keep `parent` pointers and metadata separate.
2. **Define scope:** check everything reachable from `root`, or an input list of general graph vertices?
3. **Collect nodes/edges:** use a stack to record each edge and all incoming links.
4. **Detect cycles:** three-color WHITE/GRAY/BLACK DFS with explicit state frames; an edge to GRAY proves a cycle.
5. **Detect multiple parents:** count indegrees and distinct parent sets; report duplicate links from the same parent separately.
6. **Verify tree conditions:** root indegree 0, every other node indegree 1, no cycles, and no shared child slots.
7. **Choose resolution:** reject, repair links, clone shared nodes, or accept as a DAG/graph per domain rules.
8. **Re-verify after mutation:** re-run validation on the updated structure and verify relevant invariants.

### Self-Check Questions

1. What conditions must a rooted tree satisfy regarding `root`, indegree, reachability, and cycles?
2. Why can a two-parent DAG be acyclic yet still fail to be a tree?
3. In three-color DFS, what do edges to WHITE, GRAY, and BLACK signify?
4. Why does an edge to GRAY prove a cycle in a directed graph?
5. A node assigned to both `left` and `right` of the same parent has how many distinct parents and how many incoming edges? Is it still a valid tree?
6. Why count incoming edges instead of storing only a single `parent` pointer?
7. Why is `id(node)` safer than `node.value` for tracking encountered nodes?
8. Why exclude the `parent` attribute from the edge list when detecting cycles along child links?
9. A global `visited` set helps DFS terminate on a DAG, yet what information can it lose if the app wants to list all paths?
10. If you attach `subtree` as a child of a node inside `subtree` itself, what happens?
11. Why synchronize both the check step and the update step when multiple threads modify a tree?
12. What is the complexity of full structure validation in terms of V vertices and E edges?

**Takeaway:** a rooted tree requires a **parentless root**, **exactly one incoming parent–child edge** for every other node, reachability of all nodes from `root`, and **no cycles**. Three-color DFS uses **WHITE/GRAY/BLACK** to detect cycles via edges to GRAY; tracking **indegree and distinct parents** detects shared nodes, multiple parents, and duplicate links. **A `visited` set alone only prevents revisiting nodes—it never proves a structure is a tree.** Inspect the right edge types, distinguish intentional DAGs from corrupted data, and mutate only under clear rules that preserve structural integrity.
