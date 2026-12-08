# Recovery Cases After Deletion in a Red–Black Tree

In a plain binary search tree, deleting a node may only require linking its parent to a subtree or promoting its **successor** into its place. However, in a **Red–Black Tree**, deleting a black node can also reduce the number of black nodes along a root-to-leaf path. The tree may still preserve valid search order, yet **no longer satisfy the color balance invariants**.

To recover, the algorithm uses a state commonly called **double black**: a node or `NIL` position carries an extra conceptual unit of "black" that must be resolved. Depending on the colors of its sibling and the sibling's two children, the algorithm applies one of four cases: **recoloring and rotating**, or **pushing the black deficit up to the parent**. The cases on the right branch are mirror images of those on the left branch.

This lesson belongs to the **Balanced Search Trees** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds data-structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; while studying invariants, operations, and time/space complexity to select appropriate structures. This lesson explains **deletion in red–black trees and its fixup cases**, paying close attention to parent links, the root, `NIL` nodes, colors, and rotations.

## 1. Learning Objectives

After this lesson, you can:

1. State the five fundamental invariants of a red–black tree and understand **black-height**.
2. Explain why deleting a black node can create a position **missing one black node**.
3. Distinguish the **structurally spliced-out node** from the successor node moved into its place.
4. Correctly identify `x`, `y`, `y_original_color`, and `x.parent` in the deletion algorithm.
5. Analyze the four fixup cases when `x` is a left child, along with the four symmetric cases when `x` is a right child.
6. Explain how recoloring and rotation resolve double black or push it up to the parent.
7. Maintain `root`, `parent`, `left`, `right`, and the `NIL` sentinel links.
8. Understand how to update augmented metadata such as `subtree_size` after transplant and rotation.
9. Analyze the `O(log n)` deletion time and thoroughly test all recovery cases.

## 2. Five Invariants of a Red–Black Tree

A red–black tree is a BST with an added **RED** or **BLACK** color per node, along with empty `NIL` leaves treated as black. A valid tree must satisfy:

1. Every node is red or black.
2. The root is black.
3. Every `NIL` leaf is black.
4. If a node is red, then both its children are black (no two consecutive red nodes on a path).
5. For every node, all paths from that node to descendant `NIL` leaves contain the **same number of black nodes**.

```text
                 8(B)
                /    \
              3(R)   12(B)
              / \     / \
            NIL NIL 10(R) NIL
                    / \
                  NIL NIL

(B) = BLACK, (R) = RED
All NILs are BLACK.
```

### Black-Height

The **black-height** of a node is the number of black nodes on a path from that node down to a `NIL` leaf, under a consistent counting convention. Some definitions exclude the starting node itself; some include `NIL`. When comparing paths, what matters is that **every path from the same node has the same black count**.

We can adopt the convention:

- `NIL` has black-height `1` (counting the `NIL` leaf itself).
- For a black node, the node's black-height is one greater than its child's black-height.
- For a red node, the node's black-height equals its child's black-height.

There is no need to memorize a single counting formula; just stay consistent when checking paths.

## 3. Why Does Deleting a Black Node Cause a Problem?

If a red node is deleted, the number of black nodes on every path through that location is unchanged. The remaining color invariants normally stay intact once links are rewired properly.

If a black node is deleted, paths through its position lose **one black node**. Other paths do not lose that black node, causing a black-height mismatch. The algorithm must make up for the missing black.

```text
Before deletion:
                 P(B)
                /    \
             X(B)    W(B)
              |       |
             NIL     ...

After deleting the black node at X's position:
                 P(B)
                /    \
            NIL(?)    W(B)

The left path is missing one BLACK compared to the right path.
```

The notation `NIL(?)` here does not mean the sentinel turns red. It represents **the replacement position conceptually carrying an extra unit of black**. This framing lets the algorithm restore black-height balance during repair.

### What If the Replacement Node Is Red?

When deleting a black node with exactly one non-empty child in a valid red–black tree, that child must be red. Simply recoloring the replacement child black compensates for the lost black node on the path. The fixup loop does not need to run.

This is why the algorithm tracks the **original color of the node physically removed from its old spot**, not merely the color of the node moved into the new position.

## 4. Three Key Roles in RB-DELETE

In the standard deletion algorithm, three variables carry distinct roles:

| Variable | Meaning |
|---|---|
| `z` | The node the user requested to delete |
| `y` | The node physically spliced out of its old position during deletion |
| `x` | The subtree that moves into `y`'s old position; may be a real node or `NIL` |

`y_original_color` saves `y`'s color **before** detaching it from its old position. If that color was black, black-height at the old position dropped by one and fixup is required.

Case where `z` has two children:

- `y` is **minimum(z.right)**, the inorder successor of `z`.
- `x = y.right`, because the successor has no left child.
- `y` is moved into `z`'s old slot and takes `z`'s color.
- Yet whether fixup runs still depends on **`y`'s original color**.

Do not confuse `z` and `y`: when deleting a two-child node, the object spliced out of its old spot to affect black-height is successor `y`, even though the requested key belonged to `z`.

## 5. Structural Step: Transplant First, Fixup Second

Red–black deletion has two parts:

1. **BST deletion:** find the replacement node, swap parent–child links, update root and parent.
2. **RB delete fixup:** if the node removed from its old position was black, restore black-height and color rules.

Transplant replaces node `u` with subtree `v`:

```text
transplant(u, v):
    if u.parent == NIL:
        root = v
    else if u == u.parent.left:
        u.parent.left = v
    else:
        u.parent.right = v

    v.parent = u.parent
```

In the sentinel model, `v.parent` is assigned **even when `v` is `NIL`**. `NIL.parent` temporarily holds the parent of the replacement site so fixup knows where to find the sibling.

If using `None` instead of `NIL`, you cannot write `x.parent` when `x is None`; you must pass the parent and left/right side of the deficient position separately. Both representations can be correct, as long as their assumptions are not mixed.

## 6. Deleting a Node with Two Children: Successor and Original Color

When `z` has two children, find `y = minimum(z.right)`. `y.left` is guaranteed to be `NIL`, while `y.right` may be a real node or `NIL`.

### Successor Is the Direct Right Child

If `y.parent == z`:

1. `x = y.right`.
2. Set `x.parent = y` (even if `x` is `NIL`).
3. Transplant `z` with `y`.
4. Attach `z.left` as `y.left` and update parent.
5. Set `y.color = z.color`.

### Successor Lies Deeper

If `y.parent != z`:

1. `x = y.right`.
2. Transplant `y` with `y.right`, moving `y`'s right child into `y`'s old spot.
3. Attach `z`'s old right subtree to `y.right`.
4. Transplant `z` with `y`.
5. Attach `z`'s old left subtree to `y.left`.
6. Set `y.color = z.color`.

```text
        z                         y
       / \                       / \
      L   R       ─────▶        L   R'
         /                           \
        ...                           ...
       /
      y
       \
        x

y is detached from its old position; x replaces y there.
y moves up to replace z and takes z's old color.
Fixup depends on y's original color.
```

If `y_original_color` was red, no black-height was lost at the old position. If it was black, call `RB-DELETE-FIXUP(x)`.

## 7. What Is Double Black?

**Double black** is an interpretation of the state in which `x` represents a position carrying **an extra unit of black that needs to be redistributed**. It is not necessarily a third color stored in a node.

In standard implementations, `x.color` remains `BLACK`; "double black" lives in the **semantics of the position** while fixup runs. The algorithm must eliminate that extra black without breaking the other invariants.

Each iteration examines:

- `x`: position currently carrying double black.
- `p = x.parent`: parent of that position.
- `w`: sibling of `x`.
- `near`: nephew closer to `x`, the child of `w` on the same side as `x`.
- `far`: nephew farther from `x`, the child of `w` on the opposite side.

If `x` is a left child:

```text
          p
         / \
        x   w
           / \
        near far

near = w.left
far  = w.right
```

If `x` is a right child, the two sides reverse:

```text
          p
         / \
        w   x
       / \
     far near

near = w.right
far  = w.left
```

The four cases below first describe `x` as a left child; a mirror table appears later so rotation directions are never confused.

## 8. Case 1: Red Sibling

Suppose `x` is a left child and sibling `w` is red:

```text
             p(B)
            /    \
          x(BB)   w(R)
                 /   \
               a(B)  b(B)
```

In a valid red–black tree, the children of red node `w` must be black. Perform:

1. Color `w` black.
2. Color `p` red.
3. **Left-rotate at `p`**.
4. Update `w = x.parent.right`.

```text
After left-rotating at p:

              w(B)
             /    \
           p(R)    b(B)
          /   \
        x(BB)  a(B)
```

**Case 1 does not directly eliminate double black.** It transforms the configuration into an equivalent one with a black new sibling so we can proceed to Case 2, 3, or 4.

Easy pitfall: after rotation, `p` becomes the left child of `w`, and `x`'s new sibling is node `a` (`w`'s old left child). Thus you must **recompute the sibling**, not keep using the old `w`.

## 9. Case 2: Black Sibling, Both Nephews Black

Suppose `w` is black and both `w.left` and `w.right` are black:

```text
             p(?)
            /    \
          x(BB)   w(B)
                 /   \
               a(B)  b(B)
```

Action:

1. Color `w` red.
2. Set `x = p`, meaning **push the extra black up to the parent**.
3. Repeat if the new position is not yet the root and still carries a black state needing resolution.

```text
Before:                 After:
       p                     p(BB)
      / \                   /    \
   x(BB) w(B)              x?     w(R)
         / \                     / \
       B   B                   B   B
```

Because the sibling loses one black node on both of its branches, black counts on both sides at `p`'s level match again; the deficit shifts up to `p`.

There are two outcomes:

- If `p` was red, the loop terminates because the condition requiring `x` to be black is no longer true; at the end, `p` is colored black to absorb the extra black.
- If `p` was black, the deficit keeps pushing upward to ancestors.

This is **the only case that can loop across multiple levels**, so the fixup loop can take `O(log n)` iterations.

## 10. Case 3: Black Sibling, Red Near Nephew, Black Far Nephew

Suppose `x` is a left child:

- `w` is black.
- `w.left` (near nephew) is red.
- `w.right` (far nephew) is black.

```text
             p(?)
            /    \
          x(BB)   w(B)
                 /   \
               a(R)  b(B)
```

We need to turn the near nephew into a red far nephew to apply Case 4:

1. Color `a` black.
2. Color `w` red.
3. **Right-rotate at `w`**.
4. Update `w = x.parent.right`.

```text
After right-rotating at w:

             p(?)
            /    \
          x(BB)   a(B)
                    \
                    w(R)
                   /
                 b(B)
```

After this transformation, the new sibling is `a` (black), and the new far nephew of `x` is `w` (red). We transition to **Case 4**.

**Case 3 also does not finish fixup by itself**; it only normalizes the shape so Case 4 can eliminate the extra black.

## 11. Case 4: Black Sibling, Red Far Nephew

Suppose `x` is a left child and `w.right` (far nephew) is red:

```text
             p(P)
            /    \
          x(BB)   w(B)
                 /   \
               a(?)  b(R)
```

Perform:

1. Set `w.color = p.color`.
2. Set `p.color = BLACK`.
3. Set `w.right.color = BLACK` (far nephew becomes black).
4. **Left-rotate at `p`**.
5. Set `x = root` to end the loop.

```text
Before:                   After left-rotating at p:

       p(P)                        w(P)
      /   \                       /   \
    x(BB)  w(B)                 p(B)   b(B)
          /   \                / \
        a(?)  b(R)          x(B) a(?)
```

`w` takes the parent's old color, while the parent and far nephew become black. The rotation redistributes structure so black-heights on both sides match and **double black is eliminated**.

After Case 4, the algorithm sets `x = root` (or breaks directly). At the end of the function, `x` is colored black to ensure both the root and replacement node are black.

## 12. Four Symmetric Cases When x Is a Right Child

If `x` is a right child, sibling `w = x.parent.left`. Near and far roles flip sides:

| Case | When `x` is a left child | When `x` is a right child |
|---|---|---|
| 1 — red sibling | `w = parent.right`, left-rotate at parent | `w = parent.left`, right-rotate at parent |
| 2 — both nephews black | Color `w` red, `x = parent` | Identical: color `w` red, `x = parent` |
| 3 — near red, far black | `w.left` red; right-rotate at `w` | `w.right` red; left-rotate at `w` |
| 4 — far red | `w.right` red; left-rotate at parent | `w.left` red; right-rotate at parent |

Remember by the rules:

- **Case 1:** rotate at parent toward the red sibling (bringing the sibling up).
- **Case 3:** rotate at sibling away from `x` to move the red nephew to the far side.
- **Case 4:** rotate at parent toward `x` (away from the sibling), using the red far nephew to absorb double black.

You do not need to memorize eight separate diagrams if you understand **near/far** and left–right reflection.

## 13. Pseudocode for RB-DELETE-FIXUP

The pseudocode below uses a black `NIL` sentinel whose `left` and `right` point to itself. It fully describes both the `x` is left child branch and the symmetric branch:

```text
RB-DELETE-FIXUP(T, x):
    while x != T.root and x.color == BLACK:
        if x == x.parent.left:
            w = x.parent.right

            // Case 1: red sibling
            if w.color == RED:
                w.color = BLACK
                x.parent.color = RED
                LEFT-ROTATE(T, x.parent)
                w = x.parent.right

            // Case 2: black sibling, both nephews black
            if w.left.color == BLACK and w.right.color == BLACK:
                w.color = RED
                x = x.parent
            else:
                // Case 3: far nephew black, near nephew red
                if w.right.color == BLACK:
                    w.left.color = BLACK
                    w.color = RED
                    RIGHT-ROTATE(T, w)
                    w = x.parent.right

                // Case 4: far nephew red
                w.color = x.parent.color
                x.parent.color = BLACK
                w.right.color = BLACK
                LEFT-ROTATE(T, x.parent)
                x = T.root
        else:
            w = x.parent.left

            // Case 1 symmetric
            if w.color == RED:
                w.color = BLACK
                x.parent.color = RED
                RIGHT-ROTATE(T, x.parent)
                w = x.parent.left

            // Case 2 symmetric
            if w.right.color == BLACK and w.left.color == BLACK:
                w.color = RED
                x = x.parent
            else:
                // Case 3 symmetric
                if w.left.color == BLACK:
                    w.right.color = BLACK
                    w.color = RED
                    LEFT-ROTATE(T, w)
                    w = x.parent.left

                // Case 4 symmetric
                w.color = x.parent.color
                x.parent.color = BLACK
                w.left.color = BLACK
                RIGHT-ROTATE(T, x.parent)
                x = T.root

    x.color = BLACK
```

In each branch, Case 1 may execute first and then the algorithm evaluates Case 2/3/4 with the new sibling. Case 3 also transitions into Case 4 within the same iteration. Case 2 can repeat up toward the parent.

In a valid red–black tree, a fixup state where `x` is black and not yet the root cannot have a `NIL` sibling in a situation requiring Case 2 recoloring; if both `x` and its sibling were `NIL`, black-height before deletion was already invalid. The sentinel must always be kept **black**; never infer from a corrupted input structure that the sentinel should be colored red.

## 14. Pseudocode for RB-DELETE: Identifying x and the Color Needing Fixup

```text
RB-DELETE(T, z):
    y = z
    y_original_color = y.color

    if z.left == T.NIL:
        x = z.right
        RB-TRANSPLANT(T, z, z.right)

    else if z.right == T.NIL:
        x = z.left
        RB-TRANSPLANT(T, z, z.left)

    else:
        y = TREE-MINIMUM(z.right)
        y_original_color = y.color
        x = y.right

        if y.parent == z:
            x.parent = y
        else:
            RB-TRANSPLANT(T, y, y.right)
            y.right = z.right
            y.right.parent = y

        RB-TRANSPLANT(T, z, y)
        y.left = z.left
        y.left.parent = y
        y.color = z.color

    if y_original_color == BLACK:
        RB-DELETE-FIXUP(T, x)

    // Root must be black; fixup normally already guarantees this.
    T.root.color = BLACK
```

If an empty tree uses `T.root = T.NIL`, the sentinel is also black, so the final assignment remains valid. An implementation with `None` as root needs an explicit condition.

### Why Does the Condition Use y_original_color?

In the two-child case, `y` takes `z.color` when moved into `z`'s position. However, `y`'s old position is where a node was physically removed. If `y` was originally black, black-height at that old position decreased by one; if `y` was originally red, no black-height was lost. Therefore:

```text
Fixup condition = (y_original_color == BLACK)
Not:
    z.color == BLACK
Not:
    y.color after taking z's color
```

This is one of the most common implementation bugs.

## 15. NIL Sentinel and Parent Pointers

Many red–black tree implementations use one shared `NIL` sentinel instead of null child pointers:

- `NIL.color = BLACK`.
- `NIL.left = NIL`, `NIL.right = NIL` (or an equivalent convention).
- `root.parent = NIL`.
- Every `left/right` without a real child points to `NIL`.

Benefit: fixup code can read `w.left.color` or `w.right.color` without checking for `None` first.

### Why Must NIL.parent Be Updated?

When `x` is `NIL`, fixup still needs to know:

- Is `x` currently a left child or right child, and of whom?
- Which node is sibling `w` of `x`'s position?

Hence `transplant(u, v)` sets `v.parent = u.parent` **even when `v` is the sentinel**. Skipping this assignment leaves `x=NIL` unable to identify its parent when deleting a black leaf to run fixup cases.

### Do Not Overwrite NIL's Parent in Rotations

With a shared sentinel, rotations should only update the parent of a **real child** being moved. For example, in `LEFT-ROTATE(x)` when moving `y.left` to `x.right`, only set `y.left.parent = x` if `y.left != NIL`. If `y.left` is the sentinel, do not arbitrarily overwrite `NIL.parent`, because the sentinel may currently represent the `x` position that fixup is tracking.

In short:

- **Transplant:** must set the replacement's parent, even for `NIL`, so fixup tracks the empty position.
- **Rotation:** update parent only for real moved nodes; do not overwrite the shared sentinel's parent across an unrelated edge.

An alternative design using `None` and passing `(x, parent, is_left)` explicitly is also valid, provided it is applied consistently throughout fixup.

## 16. Keeping Root and Parent Links Valid During Rotation

Left-rotate at `x`:

```text
Before:                   After:
       x                         y
      / \                       / \
     A   y                     x   C
        / \                   / \
       B   C                 A   B
```

Links that must change:

1. `x.right = y.left`.
2. If `y.left` is a real node, set `y.left.parent = x`.
3. `y.parent = x.parent`.
4. If `x` was root, `root = y`; otherwise replace the matching child link of `x`'s parent with `y`.
5. `y.left = x`.
6. `x.parent = y`.

Right rotation is symmetric. In both:

- Do not forget to update `root` when rotating at the root.
- Do not attach `y` to the wrong side of the old parent.
- Do not forget to update the parent of middle subtree `B`.
- If maintaining metadata like `subtree_size`, height, or aggregates, recompute in the order **demoted node first, promoted node second**.

## 17. Augmented Metadata During Deletion and Rotation

A basic red–black tree only needs colors and links. However, an application may also store:

| Metadata | Update on deletion |
|---|---|
| `tree.size` | Decrement by one on successful deletion |
| `subtree_size` | Fix the path from which the node was removed; recompute at each rotation |
| `height` | Recompute affected nodes; RB trees do not use height for balance |
| `sum`, `min`, `max` | Recompute ancestors of the structurally modified region |
| Stored `black_height` | Must be maintained per specific definition; most implementations do not store it |
| `parent` | Must be updated in transplant and rotation |
| `root` | Must be updated if transplant/rotation affects root |

### Updating subtree_size in Rotation

For left rotation:

- `x` is demoted, receiving subtree `B` as its right child.
- `y` is promoted, receiving `x` as its left child.

After reattaching:

1. Recompute `subtree_size(x)` from `x.left` and `x.right`.
2. Recompute `subtree_size(y)` from `y.left` and `y.right`.

Higher ancestors still contain the **exact same set of nodes** before and after rotation, so their `subtree_size` does not change purely from the rotation. However, the earlier deletion reduced counts; the ancestor path affected by the deletion must still be updated.

### Recoloring Does Not Change Subtree Size

Changing colors does not alter node counts or parent–child links, so `subtree_size`, key sums, and height do not change from recoloring alone. If a system stores **black-height** as metadata, recoloring can alter it and needs separate handling.

## 18. Loop Invariant of Delete Fixup

During the `RB-DELETE-FIXUP` loop, we maintain an invariant idea:

1. `x` represents a position carrying **an extra/missing unit of black to be resolved**.
2. Every other red–black invariant still holds, except the black-height requirement on paths through `x`.
3. BST links and parent–child relationships remain valid.
4. The tree remains acyclic with root and sentinel properly linked.

Each case has a clear effect:

| Case | Effect on double-black state |
|---|---|
| Case 1 | Reshapes so sibling becomes black; continues classification |
| Case 2 | Pushes double black up to parent; can iterate |
| Case 3 | Reshapes so far nephew becomes red; proceeds to Case 4 |
| Case 4 | Uses red far nephew and rotation to eliminate double black |

The loop terminates when `x` reaches the root, `x` is red and colored black, or Case 4 eliminates the deficit. Finally `x.color = BLACK` guarantees the node at that position is black and the root is black.

## 19. Complexity of Red–Black Deletion

A red–black tree guarantees height `h = O(log n)`. Therefore:

| Work | Cost |
|---|---:|
| Find node to delete | `O(log n)` |
| Find successor | `O(log n)` |
| Transplant and basic link updates | `O(1)` assignments |
| Fixup loop | `O(log n)` |
| Recoloring | `O(log n)` in Case 2 upward loop |
| Rotations | At most 3 in standard deletion |
| Update metadata along path | `O(log n)` if recomputed per node in `O(1)` |

Hence:

\[
\boxed{T_{\mathrm{delete}}=O(\log n).}
\]

Fixup can climb multiple levels via Case 2, moving `x` up one parent level per step. Cases 1/3 normalize to proceed, and Case 4 finishes. Since tree height is logarithmic, total iterations are `O(log n)`.

The standard fixup algorithm uses **no more than three rotations** in a single deletion; recoloring counts may be higher because Case 2 propagates up ancestors.

If augmented metadata is stored and each recompute is `O(1)`, updating along ancestor paths remains `O(log n)`. If metadata requires scanning an entire subtree or running an expensive calculation, actual cost can exceed the basic bound.

## 20. Post-Deletion Invariant Validation Suite

After each deletion in development, verify:

1. Root is `NIL` or black.
2. `root.parent` is `NIL`.
3. Every `NIL` is black.
4. Every real child's `parent` points back to its exact parent.
5. No red node has a red child.
6. Every path from any node to `NIL` leaves has equal black-height.
7. BST ordering holds across the entire tree.
8. `tree.size` equals the number of real nodes reachable from root.
9. Augmented metadata matches recomputed values.

Pseudocode to verify black-height:

```text
check(node, lower, upper, expected_parent):
    if node == NIL:
        return 1  // NIL is black under this lesson's counting convention.

    assert node.parent == expected_parent
    assert lower < node.key < upper

    if node.color == RED:
        assert node.left.color == BLACK
        assert node.right.color == BLACK

    left_bh = check(node.left, lower, node.key, node)
    right_bh = check(node.right, node.key, upper, node)

    assert left_bh == right_bh
    return left_bh + (1 if node.color == BLACK else 0)
```

This pseudocode assumes distinct keys and standard ordering. When using a shared sentinel, avoid assuming `NIL.parent` is a fixed parent for all leaves; during fixup it only represents the **`NIL` slot currently under repair**. A general structural checker should verify real nodes' parents while handling `NIL` by sentinel rules.

Validating the entire tree costs `O(n)` time and `O(h)` stack if recursive, or `O(n)` stack in the worst case if explicit structures are used. This is test cost, not added to each deletion in production implementations.

## 21. Required Deletion Test Cases

| Case | What to verify |
|---|---|
| Delete red leaf | No fixup needed; parent and size are right |
| Delete black leaf | Fixup handles `NIL` position and sentinel parent |
| Delete black node with red child | Replacement child is colored black |
| Delete root | New root is black, parent is `NIL` |
| Delete two-child node, direct successor | `x.parent` is set properly to successor |
| Delete two-child node, deeper successor | Successor's right child properly replaces old spot |
| Case 1 | Red sibling, rotates and updates new sibling |
| Case 2 | Both nephews black, double black pushes up to parent |
| Case 3 | Near nephew red, far nephew black, rotates at sibling |
| Case 4 | Far nephew red, rotates at parent and terminates |
| Symmetric cases | Test when `x` is a right child |
| Delete non-existent key | Root, size, colors, and links unchanged |
| Repeated deletion until empty | No real nodes left, root equals `NIL` |

A good test suite does not merely construct one tree per case; it must test **both left/right orientations**, as well as Case 1 transitioning into Case 2, 3, or 4.

## 22. Common Mistakes

| Mistake | Consequence | How to avoid |
|---|---|---|
| Using `z`'s color to decide fixup | Misses that the spliced-out successor was black | Use `y_original_color` |
| Forgetting `x = y.right` in two-child case | Fixup repairs wrong deficient position | `x` is the subtree replacing successor's old slot |
| Deep successor: forgetting to transplant `y` with `y.right` | Drops successor's right subtree or corrupts links | Splice out successor before attaching `z`'s right subtree |
| Direct successor: forgetting `x.parent = y` | `x=NIL` loses parent for fixup | Set parent even when `x` is sentinel |
| Forgetting `y.color = z.color` | New position gets wrong color, breaking black-height | Successor inherits replaced node's color |
| Case 1 not recomputing sibling after rotation | Subsequent cases use wrong node | Reassign `w = x.parent.right/left` |
| Mixing up near and far nephew | Rotates wrong way or terminates wrongly | Determine near/far from `x`'s side |
| Case 3 rotating at parent | Fails to turn near nephew into far nephew | Rotate at sibling |
| Case 4 not transferring parent's color to sibling | Black-height wrong after rotation | `w.color = parent.color`, parent and far nephew black |
| Forgetting symmetric branch | Deletions on right side break | Flip left/right and rotation directions consistently |
| Coloring sentinel `NIL` red | Breaks all-leaves-black invariant | Keep `NIL` always black |
| Transplant skipping `NIL.parent` | Fixup loses parent of empty slot | Set parent for sentinel replacement |
| Rotation overwriting shared sentinel's parent | `x=NIL` can lose needed parent | Only update parent of real children in rotation |
| Checking only BST order | Tree may be ordered yet fail black-height | Validate all color invariants |
| Forgetting to update `subtree_size` after rotation | Rank/select return wrong results | Recompute demoted node first then promoted node |

## 23. Practice Exercises

**Exercise 1 — Why does original color matter?** When deleting two-child node `z`, successor `y` was originally black, then moved into `z`'s slot and given color red. Is fixup needed?

**Hint:** Yes. `y`'s old slot lost a black node; the decision depends on `y_original_color`, not `y`'s new color.

**Exercise 2 — Red replacement node.** If `y_original_color` is black and `x` is a red node, what must be done to restore black-height?

**Hint:** Color `x` black. It absorbs the missing black; the while loop does not need to run.

**Exercise 3 — Case 1.** `x` is a left child and its sibling is red. After coloring sibling black, parent red, and left-rotating at parent, why must the sibling be recomputed?

**Hint:** Rotation lifts the old sibling upward; `x`'s new sibling is the old left child of that red sibling.

**Exercise 4 — Case 2.** Sibling is black and both nephews are black. What happens to double black?

**Hint:** Color sibling red and move `x` up to parent. The extra black moves up one level and may loop.

**Exercise 5 — Case 3.** `x` is a left child, sibling is black, near nephew is red, and far nephew is black. Where and which way do you rotate?

**Hint:** Color near nephew black, sibling red, then right-rotate at sibling; the configuration then becomes Case 4.

**Exercise 6 — Case 4.** `x` is a left child and the sibling's far nephew is red. Where does the final rotation happen?

**Hint:** Copy parent's color to sibling, color parent and far nephew black, then left-rotate at parent.

**Exercise 7 — Symmetric branch.** When `x` is a right child, where is the sibling and which child of the sibling is the far nephew?

**Hint:** Sibling is `parent.left`; far nephew is `sibling.left`.

**Exercise 8 — Sentinel.** Why must transplant update `NIL.parent` when `x=NIL`?

**Hint:** Fixup needs to know the parent and side of the empty position to locate the sibling.

**Exercise 9 — Deep successor.** `y` is the minimum of `z.right`, with right child `x`. After detaching `y`, which node replaces `y` at its old position?

**Hint:** `x=y.right`; transplant `y` with `x` before moving `y` up to `z`'s position.

**Exercise 10 — Complexity.** Why can Case 2 loop `O(log n)` times while standard RB deletion still uses no more than three rotations?

**Hint:** Case 2 only pushes state up to the parent without rotating. Cases 1/3 normalize and Case 4 finishes; tree height is `O(log n)`.

**Exercise 11 — Metadata.** After a left rotation in fixup, if `subtree_size` is stored, which node must be recomputed first?

**Hint:** The demoted node (`x`) first, then the promoted node (`y`), because `y`'s size depends on `x`'s new size.

**Exercise 12 — Testing.** A tree still produces an increasing inorder traversal after deletion. Does that prove the red–black tree is valid?

**Hint:** Not yet. You must also verify black root, black NIL, no two consecutive red nodes, and equal black-height on all paths.

## 24. Checklist Before Concluding Deletion

After deleting a node from a red–black tree, verify:

1. **Which node was physically removed from its old slot?** `z` or successor `y`?
2. **Was original color saved?** Was `y_original_color` recorded before recoloring?
3. **Is `x` right?** Is `x` the subtree replacing `y`'s old slot?
4. **Deep successor:** was `y.right` transplanted into `y`'s old slot?
5. **Direct successor:** was `x.parent` set to `y`, even when `x=NIL`?
6. **Successor color:** did `y.color` inherit `z`'s old color?
7. **Root:** did transplant/rotation update `T.root` and keep root black?
8. **Parent/child:** do all bidirectional links match?
9. **Sentinel:** is `NIL` always black; is the parent of `x=NIL` accurate?
10. **Case 1:** after rotating a red sibling, was the sibling recomputed?
11. **Case 2:** did two black nephews move `x` up to parent?
12. **Case 3:** did rotation at sibling go the right way to move the red nephew to the far side?
13. **Case 4:** did recoloring and rotation at parent resolve double black?
14. **Symmetry:** are all cases where `x` is a right child handled?
15. **Metadata:** were size, `subtree_size`, height, or aggregates updated after transplant/rotation?
16. **Final invariants:** are BST order, colors, black-height, root, parent, and node count all valid?

## 25. Summary

Deletion in a red–black tree consists of **a structural BST removal step** and, when the node removed from its old slot was black, **a black-height fixup step**. For two-child nodes, the successor moves into the deleted node's slot; `y_original_color` is what determines whether fixup is needed. `x` represents the replacement site even when it is the `NIL` sentinel, so `NIL`'s parent must be preserved enough for the algorithm to identify the sibling.

The four fixup cases each have a clear purpose: **Case 1** reshapes so the sibling becomes black; **Case 2** pushes double black up to the parent; **Case 3** turns a red near nephew into a red far nephew; **Case 4** uses the red far nephew, recoloring, and rotation to eliminate the extra black. When `x` is on the right branch, roles and rotation directions reflect symmetrically.

With height `O(log n)`, red–black tree deletion runs in `O(log n)` time; the fixup loop can iterate across levels in Case 2, while total rotations in the standard algorithm are bounded by a constant. A correct implementation must simultaneously maintain **BST order, colors, black-height, root, parent, sentinel, and auxiliary metadata**. Checking inorder order alone is not enough to prove the tree has been restored.
