# Composing Update Tags and Preserving Aggregate Invariants

Lazy propagation allows a segment tree to process updates across an entire range without descending to every leaf. Instead of updating every element immediately, we apply a transformation to the aggregate value at the node representing that range and store a **pending update tag** (lazy tag) to propagate down to child nodes when needed.

When a range receives multiple consecutive updates, tags must be **composed in chronological order**. This is the easiest part to get wrong: adding then assigning is not equivalent to assigning then adding. If composed in the wrong order, a node's aggregate may look right on some whole-range queries yet turn out wrong when querying a subrange after pushing tags down.

This lesson belongs to the **Range Queries** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; the focus is on **invariants, operations, and time/space complexity**. This lesson shows how to model tags as transformations on aggregates, composition rules, invariants during apply/push/pull, range add/range assign examples, and an implementation of a lazy segment tree for range sums.

## 1. Segment Trees and Range Aggregates

Given an array A with n elements. A segment tree partitions the array into contiguous ranges. Each node represents a range [l,r) and stores an aggregate value of the elements in that range.

Example with array:

~~~text
A = [2, 1, 4, 3]

                 [0,4) sum=10
                 /           \
          [0,2) sum=3      [2,4) sum=7
           /     \          /     \
       [0,1)2  [1,2)1   [2,3)4  [3,4)3
~~~

Here the aggregate is sum. If min or max queries are needed, each node can store the minimum or maximum value. If multiple query types are needed, a node can store a tuple such as (sum, min, max, length).

The operation combining two child aggregates is:

\[
sum(parent)=sum(left)+sum(right).
\]

We call this combine. For sum, the identity element is 0; for min, the identity is typically +∞; for max, it is -∞.

### 1.1. Why Is Lazy Propagation Needed?

If adding d to every element of range [l,r), direct updates can take O(n) in the worst case. A segment tree typically touches only O(log n) boundary and fully covered nodes.

For a node representing a range with length = r-l and sum s, adding d to every element transforms the sum into:

\[
s'=s+d\cdot length.
\]

There is no need to walk down to every leaf to recompute individual elements. We update the aggregate at the node and record an "add d" tag so child nodes receive that update later.

## 2. An Update Tag Is a Transformation

A lazy tag is not merely a number to add; it represents **a transformation to be applied to each element in the range**.

Let f be the transformation on element values. For a range X, denote its aggregate by S(X). We need a map function to update the aggregate without iterating over every element:

\[
map(f,S(X),length(X))=S(f(X)).
\]

For example, with sum and addition d:

\[
map(add(d),sum,length)=sum+d\cdot length.
\]

With assigning every element to c:

\[
map(assign(c),sum,length)=c\cdot length.
\]

If only sum is stored, range length is required information to update accurately.

### 2.1. Two Conditions for Valid Lazy Propagation

An aggregate and a family of tags support efficient lazy propagation when:

1. The aggregate of an entire range can be updated by a sufficiently fast formula, typically O(1).
2. Two tags can be composed into a single equivalent tag without storing the entire update history.

If an update cannot be expressed accurately on the stored aggregate, we must add metadata or choose another structure. You cannot store only sum and expect to handle arbitrary transformations.

### 2.2. Compatibility with combine

If a range consists of two subranges L and R, the parent aggregate is combine(SL, SR). The transformation must be compatible with combine:

\[
map(f,combine(S_L,S_R))
=
combine(map(f,S_L),map(f,S_R)).
\]

For sum, combine is addition and the map of add(d) uses length:

\[
(s_L+s_R)+d(len_L+len_R)
=
(s_L+d\,len_L)+(s_R+d\,len_R).
\]

Both sides are equal. Therefore we can update the parent aggregate first and push the tag down to children later while preserving the invariant.

## 3. Lazy Invariant of a Node

A lazy segment tree node maintains two layers of information:

- **Aggregate:** the exact result for the node's entire range after all updates applied to that range.
- **Lazy tag:** the transformation still pending propagation down to child nodes.

The pending tag has already been applied to the node's own aggregate. It just has not yet been applied to the children's aggregates.

This is the critical invariant:

> The aggregate at a node always reflects the latest state of its entire range; the lazy tag records the update portion that its subtrees have not yet received.

For instance, node [0,4) has sum=30 after adding 5 across all four elements. Its two children may still store old sums, such as 7 and 3, while the parent stores 30 and lazy tag add(5). On push, each child gets +5 on every element in its range; the sum of the two children after push will equal 30.

### 3.1. Apply

Applying a tag f to a node:

1. Transform the node's aggregate using map(f, aggregate, length).
2. Compose f onto the node's existing lazy tag.
3. Do not descend to children.

If the node had an old tag g and just received a new update f, the new tag must represent "do g first, then do f":

\[
tag_{new}=f\circ g.
\]

Read right to left: g is executed first; f is executed second.

### 3.2. Push

Push propagates the pending tag from a parent down to its two children:

1. Apply the parent's tag to the left child's aggregate and lazy tag.
2. Apply the parent's tag to the right child's aggregate and lazy tag.
3. Reset the parent's pending tag back to the identity.

After pushing, the parent's aggregate stays accurate. Because the tag has been propagated, the combine of the two child aggregates now equals the parent's aggregate.

### 3.3. Pull

After updating part of a subrange, pull recomputes the parent aggregate from its two children:

\[
aggregate(parent)=combine(aggregate(left),aggregate(right)).
\]

Pull is safe only after the parent's tag has already been pushed down beforehand. If the parent still holds an unpropagated tag and we overwrite its aggregate with the combine of stale children, the pending update is lost.

## 4. Tag Composition Must Preserve Chronological Order

Suppose an element initially equals x. We perform:

1. Add 5.
2. Assign the result to 3.

The final result is 3, regardless of the initial x.

If we reverse the order:

1. Assign to 3.
2. Add 5.

The final result is 8.

Thus:

\[
assign(3)\circ add(5)\ne add(5)\circ assign(3).
\]

Updates do not commute. A combined lazy tag must preserve the exact order.

### 4.1. Convention of the compose Function

In this lesson, define:

\[
compose(new,old)=new\circ old.
\]

This means old is applied first, and new is applied second.

If a node already holds tag old and receives a new update new, we store compose(new, old). This convention is used consistently across all examples and code.

Some libraries or codebases order parameters in the opposite direction. When reading an implementation, verify with a non-commutative example like assign and add; never infer order solely from the function name.

## 5. Example of Addition and Assignment Tags

With range add(d) and range assign(c) updates, a tag can be represented in one of two forms:

- add(d): add d.
- assign(c): replace every value with c.

Composition table, with new update in the middle column and old tag in the left column:

| Old tag | New tag | Composed tag |
| --- | --- | --- |
| add(a) | add(b) | add(a+b) |
| assign(c) | add(b) | assign(c+b) |
| add(a) | assign(c) | assign(c) |
| assign(c1) | assign(c2) | assign(c2) |

Examples:

- Old add(5), new assign(3): final tag is assign(3).
- Old assign(3), new add(5): final tag is assign(8).
- Old add(5), new add(2): final tag is add(7).

If code stores only one add field and one assign field, clearly define the "no assignment" state and clear old adds whenever a new assignment arrives.

## 6. General Representation Using Affine Transformations

A unified approach is representing a tag with two coefficients (a,b), corresponding to the transformation:

\[
f(x)=a x+b.
\]

Common operations:

| Update | a | b |
| --- | ---: | ---: |
| No change | 1 | 0 |
| Add d | 1 | d |
| Multiply by m | m | 0 |
| Assign c | 0 | c |
| Multiply by m then add d | m | d |

This representation supports add, multiply, assign, and their combinations, provided the value domain and operations are properly defined.

### 6.1. Affine Composition Formula

Suppose the old tag is:

\[
g(x)=a_1x+b_1
\]

and the new tag is:

\[
f(x)=a_2x+b_2.
\]

We apply g first, then f:

\[
f(g(x))=a_2(a_1x+b_1)+b_2.
\]

Simplify:

\[
f(g(x))=(a_2a_1)x+(a_2b_1+b_2).
\]

Therefore:

\[
\boxed{compose((a_2,b_2),(a_1,b_1))
=(a_2a_1,\ a_2b_1+b_2)}.
\]

In code, if the current tag is (lazy_a, lazy_b) and the new update is (a,b), we assign:

~~~python
lazy_a = a * lazy_a
lazy_b = a * lazy_b + b
~~~

Do not use lazy_b = lazy_b + b in general, because a new multiplication must act on the old b part as well.

### 6.2. Verification with a Non-Commutative Example

Old add(5) = (1,5), new assign(3) = (0,3):

\[
(0,3)\circ(1,5)=(0,3).
\]

Result is assign(3), correct.

Old assign(3) = (0,3), new add(5) = (1,5):

\[
(1,5)\circ(0,3)=(0,8).
\]

Result is assign(8), correct.

This is a short yet very effective test for catching inverted composition order.

## 7. Mapping Tags onto Sum Aggregates

If a node represents a range with length = L and sum, under affine tag:

\[
x'=ax+b,
\]

then:

\[
sum'=\sum_{i=1}^{L}(ax_i+b)
=a\sum_{i=1}^{L}x_i+bL.
\]

Thus:

\[
\boxed{map((a,b),sum,L)=a\cdot sum+b\cdot L}.
\]

Special cases:

- Range add(d): sum' = sum + dL.
- Range assign(c): sum' = cL.
- Range multiply(m): sum' = m·sum.
- Identity: sum' = sum.

Range length is mandatory. Forgetting to multiply b by L would set the sum to c instead of c times the number of elements.

### 7.1. Aggregate Consisting of Sum and Length

We can store the pair (sum,length). On combine:

\[
(s_1,l_1)\oplus(s_2,l_2)=(s_1+s_2,l_1+l_2).
\]

On affine map:

\[
map((a,b),(s,l))=(as+bl,l).
\]

This makes explicit that length is part of the summary needed for accurate mapping.

## 8. Mapping Tags onto Min and Max

If the aggregate stores the min and max of a range, with affine tag x' = ax+b:

- If a >= 0, order does not reverse:
  - min' = a·min+b.
  - max' = a·max+b.
- If a < 0, order reverses:
  - min' = a·max+b.
  - max' = a·min+b.

For example, a range has min=2, max=9. Applying x'=-2x+1:

- Old minimum 2 becomes -3.
- Old maximum 9 becomes -17.
- New min is -17; new max is -3.

If only min is stored while allowing multiplication by negative factors, we lack enough info to compute the new min; both min and max must be stored.

### 8.1. Range Add with Min/Max

For range add(d), a=1 so:

\[
min'=min+d,\qquad max'=max+d.
\]

Length is not needed. For range assign(c), min'=max'=c.

This shows why the same tag can map onto different aggregate types, though each type requires adequate metadata.

## 9. Invariants When Updating a Range

Suppose node u represents interval I and holds lazy tag t.

- Aggregate[u] must equal the true aggregate of all elements in I after all updates applied to I.
- Tag t must accurately represent the transformation not yet propagated to its children.
- Applying t to each child's aggregate and then combining must equal aggregate[u].
- If u is a leaf, there are no children to push to; the tag can be kept or discarded depending on the implementation since the leaf value is already updated directly.

When executing a new update f fully covering I:

1. Map f onto aggregate[u].
2. Replace lazy[u] with compose(f, lazy[u]).
3. No need to touch children.

When the update only partially covers I:

1. Push lazy[u] down to children.
2. Recurse into children intersecting the update range.
3. Pull aggregate[u] from both children.

### 9.1. Invariant After Push

Before push, the parent reflected the tag while the children did not. After push:

- Both children have received the tag.
- The parent's lazy tag returns to the identity.
- The parent's aggregate does not change.
- Combining both children equals the parent's aggregate.

If code clears the parent tag before applying successfully to both children, a mid-operation failure could drop an update. In implementations without exceptions between simple assignments, that risk is low; in transactional systems or where map can fail, ensure updates are atomic.

## 10. Python Implementation: Lazy Segment Tree for Sums with Affine Tags

The implementation below supports:

- Adding d on a range.
- Assigning c on a range.
- Multiplying by m on a range.
- Affine update x := ax+b.
- Range sum queries.

Half-open convention [l,r): includes l, excludes r. Thus length = r-l.

~~~python
class RangeAffineSumTree:
    def __init__(self, values):
        self.n = len(values)
        capacity = max(1, 4 * self.n)

        self.tree = [0] * capacity
        # Lazy tag at node: x -> lazy_a*x + lazy_b.
        self.lazy_a = [1] * capacity
        self.lazy_b = [0] * capacity

        if self.n:
            self._build(1, 0, self.n, values)

    def _build(self, node, left, right, values):
        if right - left == 1:
            self.tree[node] = values[left]
            return

        middle = (left + right) // 2
        self._build(node * 2, left, middle, values)
        self._build(node * 2 + 1, middle, right, values)
        self._pull(node)

    def _pull(self, node):
        self.tree[node] = (
            self.tree[node * 2] + self.tree[node * 2 + 1]
        )

    def _apply(self, node, left, right, a, b):
        length = right - left

        # Map affine transformation onto sum aggregate.
        self.tree[node] = a * self.tree[node] + b * length

        # New tag executes after old tag:
        # (a,b) o (old_a,old_b).
        self.lazy_a[node] = a * self.lazy_a[node]
        self.lazy_b[node] = a * self.lazy_b[node] + b

    def _push(self, node, left, right):
        a = self.lazy_a[node]
        b = self.lazy_b[node]

        if (a, b) == (1, 0) or right - left == 1:
            return

        middle = (left + right) // 2

        self._apply(node * 2, left, middle, a, b)
        self._apply(node * 2 + 1, middle, right, a, b)

        # Children received tag; parent has no pending tag.
        self.lazy_a[node] = 1
        self.lazy_b[node] = 0

    def _update(self, ql, qr, a, b, node, left, right):
        # Node range lies completely inside update range.
        if ql <= left and right <= qr:
            self._apply(node, left, right, a, b)
            return

        self._push(node, left, right)
        middle = (left + right) // 2

        if ql < middle:
            self._update(
                ql, qr, a, b, node * 2, left, middle
            )

        if qr > middle:
            self._update(
                ql, qr, a, b, node * 2 + 1, middle, right
            )

        self._pull(node)

    def range_affine(self, left, right, a, b):
        self._check_range(left, right)

        if left == right:
            return

        self._update(left, right, a, b, 1, 0, self.n)

    def range_add(self, left, right, delta):
        self.range_affine(left, right, 1, delta)

    def range_assign(self, left, right, value):
        self.range_affine(left, right, 0, value)

    def range_multiply(self, left, right, factor):
        self.range_affine(left, right, factor, 0)

    def _query(self, ql, qr, node, left, right):
        if ql <= left and right <= qr:
            return self.tree[node]

        self._push(node, left, right)
        middle = (left + right) // 2
        result = 0

        if ql < middle:
            result += self._query(
                ql, qr, node * 2, left, middle
            )

        if qr > middle:
            result += self._query(
                ql, qr, node * 2 + 1, middle, right
            )

        return result

    def range_sum(self, left, right):
        self._check_range(left, right)

        if left == right:
            return 0

        return self._query(left, right, 1, 0, self.n)

    def _check_range(self, left, right):
        if not (
            isinstance(left, int)
            and not isinstance(left, bool)
            and isinstance(right, int)
            and not isinstance(right, bool)
        ):
            raise TypeError("range indices must be integers")

        if not 0 <= left <= right <= self.n:
            raise IndexError("range is out of bounds")
~~~

### 10.1. Key Detail in _apply

The two tag-composition lines:

~~~python
self.lazy_a[node] = a * self.lazy_a[node]
self.lazy_b[node] = a * self.lazy_b[node] + b
~~~

correspond to:

\[
new\circ old.
\]

Changing this to `lazy_b += b` fails whenever a multiply or assign tag follows an existing tag.

### 10.2. Why Doesn't push Need an Immediate pull?

Before pushing, the parent's aggregate already holds the exact value after pending tags. When applying the same tag to both children, the sum of the two updated children equals the old parent aggregate. Hence push merely moves where the information is stored; it does not change the logical content of the parent's range.

Only after a partial update do we pull to recombine children modified according to the new request.

## 11. Examples of Differently Ordered Updates

~~~python
tree = RangeAffineSumTree([1, 2, 3, 4, 5])

# [1,4): add 10
tree.range_add(1, 4, 10)
assert tree.range_sum(0, 5) == 45

# [2,5): assign 7
tree.range_assign(2, 5, 7)
assert tree.range_sum(0, 5) == 34

# [3,4): add 3
tree.range_add(3, 4, 3)

assert tree.range_sum(0, 5) == 37
assert tree.range_sum(1, 4) == 29
~~~

Logical array after each step:

~~~text
Initial:          [1, 2,  3,  4, 5]
After add [1,4):  [1,12, 13, 14, 5]
After set [2,5):  [1,12,  7,  7, 7]
After add [3,4):  [1,12,  7, 10, 7]
~~~

### 11.1. Two Orders Yield Different Results

~~~python
first = RangeAffineSumTree([1, 2])
first.range_add(0, 2, 5)
first.range_assign(0, 2, 3)
assert first.range_sum(0, 2) == 6

second = RangeAffineSumTree([1, 2])
second.range_assign(0, 2, 3)
second.range_add(0, 2, 5)
assert second.range_sum(0, 2) == 16
~~~

In the first case, the final tag is assign(3), so both elements equal 3. In the second case, the final tag corresponds to assign(8), so both elements equal 8.

## 12. Preserving Aggregates When Multiple Statistics Exist

A node can store multiple fields to support multiple queries. For instance:

\[
Summary=(sum,min,max,length).
\]

When combining two children:

- sum = sumL + sumR.
- min = min(minL,minR).
- max = max(maxL,maxR).
- length = lengthL + lengthR.

With affine tag x' = ax+b:

- sum' = a·sum+b·length.
- If a >= 0: min'=a·min+b and max'=a·max+b.
- If a < 0: min'=a·max+b and max'=a·min+b.
- length is unchanged.

Thus an affine tag maps onto the entire summary in O(1).

### 12.1. Not Every Aggregate Has Enough Information

If only sum is stored, you cannot answer min after arbitrary updates. If only min is stored, you cannot compute sum. Metadata must suffice for every query and transformation supported by the structure.

Examples:
- Range add + range sum: needs sum and length.
- Range add + range min/max: needs min and/or max.
- Range affine with negative factor + min/max: needs both min and max to swap roles when order reverses.
- Range assign + range sum: needs length to compute c·length.

## 13. When an Update Cannot Map onto the Aggregate

Not every update can be handled with a simple lazy tag.

For example, range chmin(c): replace each element x with min(x,c), while querying sum. If only sum and length are stored, we cannot determine the new sum because we need to know how many elements exceed c and their values.

Segment Tree Beats solves some problems of this kind by storing additional max, second maximum, and count of max, applying updates only when safety conditions hold. This is a specialized technique; not every update fits a lazy affine tag.

Before designing a tag, check whether the current aggregate suffices to compute the post-update aggregate without scanning every element.

## 14. Complexity

For a segment tree with n elements:

| Operation | Complexity |
| --- | --- |
| Build tree | O(n) |
| Range update with valid lazy tag | O(log n) for standard range update |
| Range query | O(log n) for standard range query |
| Apply one tag at one node | O(1) if map and compose are O(1) |
| Push one node | O(1) |
| Pull one node | O(1) if combine is O(1) |
| Memory | O(n) |

A range update decomposes into O(log n) canonical covered nodes; each node is applied in O(1). Push/pull occur along boundary paths of O(log n) nodes. Thus range updates and range queries are O(log n) in the standard model.

If map or compose costs C, each operation's cost is multiplied by that factor. If summary is a fixed vector of k fields, C is typically O(k).

## 15. Common Mistakes

1. **Composing in the wrong order.** The new tag must be applied after the old tag: new ∘ old.
2. **Assuming add and assign commute.** Add then assign differs from assign then add.
3. **Adding b to lazy_b while forgetting to multiply the old tag.** Affine composition needs lazy_b = a·old_b+b.
4. **Forgetting to multiply delta by length when updating sum.** Range add d increases sum by d·length.
5. **Setting sum to c on assign(c).** The true sum must be c·length.
6. **Pulling while parent still has an unpushed lazy tag.** Can overwrite an already-updated aggregate.
7. **Pushing down to children without composing with children's existing lazy tags.** Prior updates on children get lost.
8. **Clearing the parent tag before propagating to both children.** Can drop updates if propagation fails halfway.
9. **Descending in a query without pushing.** Children may not reflect the latest state.
10. **Using min to apply affine with negative a without storing max.** Negative multiplication reverses order.
11. **Using sum to handle range chmin.** The aggregate lacks info to compute the new sum.
12. **Confusing closed [l,r] with half-open [l,r).** Length formulas and overlap checks will be off by one.
13. **Not handling empty ranges.** [l,l) has no elements and sum must be 0.
14. **Not distinguishing the identity tag from assigning 0.** assign(0) is a real update; identity is no change.
15. **Thinking tags must be pushed immediately after every update.** Lazy propagation defers deliberately; push only when descending.

## 16. Testing Invariants and Reference Models

A reliable testing method is maintaining a Python list as a reference model. After each range update, apply the same operation directly to the list; then compare random sum queries.

~~~python
def apply_affine_naive(values, left, right, a, b):
    for i in range(left, right):
        values[i] = a * values[i] + b


def check_against_list():
    values = [3, 1, 4, 1, 5, 9]
    tree = RangeAffineSumTree(values.copy())

    operations = [
        ("add", 0, 4, 2),
        ("assign", 1, 5, 7),
        ("add", 3, 6, -3),
        ("affine", 0, 6, 2, 1),
        ("assign", 2, 2, 8),  # empty range: no change
    ]

    for operation in operations:
        kind = operation[0]

        if kind == "add":
            _, left, right, delta = operation
            tree.range_add(left, right, delta)
            apply_affine_naive(values, left, right, 1, delta)

        elif kind == "assign":
            _, left, right, value = operation
            tree.range_assign(left, right, value)
            apply_affine_naive(values, left, right, 0, value)

        else:
            _, left, right, a, b = operation
            tree.range_affine(left, right, a, b)
            apply_affine_naive(values, left, right, a, b)

        for ql in range(len(values) + 1):
            for qr in range(ql, len(values) + 1):
                assert tree.range_sum(ql, qr) == sum(values[ql:qr])
~~~

This code illustrates sequential testing, including non-commutative assignments and additions. In a complete test suite, add sequences generated from a fixed seed and check after every operation.

### 16.1. Edge Cases

- Empty array.
- Single-element array.
- Whole-array update.
- Single-element update.
- Empty-range update.
- Empty-range query.
- Assigning 0.
- Adding negative numbers.
- Multiplying by 0.
- Multiplying by negative numbers.
- Add then assign, and assign then add.
- Multiple full-range updates before querying a subrange.
- Queries interleaved between updates to force tag pushes.

### 16.2. Testing Compose Order Directly

Besides tree tests, test the compose function directly:

~~~python
def compose(new_tag, old_tag):
    new_a, new_b = new_tag
    old_a, old_b = old_tag

    return (
        new_a * old_a,
        new_a * old_b + new_b,
    )


assert compose((0, 3), (1, 5)) == (0, 3)  # add 5, then assign 3
assert compose((1, 5), (0, 3)) == (0, 8)  # assign 3, then add 5
assert compose((1, 2), (1, 5)) == (1, 7)
~~~

These assertions lock down the new ∘ old convention. If you change the parameter convention in a codebase, update documentation and tests simultaneously.

## 17. Practice Exercises and Hints

**Exercise 1.** A range has 6 elements and sum 20. After range add(3), what is the new sum?

*Hint:* 20 + 3×6 = 38.

**Exercise 2.** A range of length 4 is given assign(5). What must the sum aggregate equal?

*Hint:* 5×4 = 20.

**Exercise 3.** Old tag is add(7), new tag is assign(2). What is the composed tag?

*Hint:* assign(2), because the new assignment overwrites the prior result.

**Exercise 4.** Old tag is assign(2), new tag is add(7). What is the composed tag?

*Hint:* assign(9), not add(7).

**Exercise 5.** With old affine tag (2,3) and new tag (4,5), what is the composed tag new ∘ old?

*Hint:* (4×2, 4×3+5) = (8,17).

**Exercise 6.** Why does mapping affine onto sum require knowing length?

*Hint:* Every element receives +b; total sum increases by b times the number of elements.

**Exercise 7.** Given a range with min=2, max=9, apply x'=-x. What are the new min and max?

*Hint:* New min = -9; new max = -2. Negative factor reverses order.

**Exercise 8.** Why must you not pull a node while its lazy tag has not been pushed?

*Hint:* Both children may not have received the update yet while the parent's aggregate already reflects it; pulling would overwrite the valid state.

**Exercise 9.** Can range chmin(c) and sum queries use tags storing only sum and length? Why?

*Hint:* No. We need to know which elements exceed c and their values; Segment Tree Beats stores extra metadata.

**Exercise 10.** Under convention compose(new, old)=new∘old, which tag is applied first?

*Hint:* old is applied first, new is applied second.

## 18. Key Takeaways

- A lazy tag is a transformation waiting to be pushed down to children; the node's own aggregate already reflects that tag.
- When receiving a new update f while holding tag g, the new tag is **f ∘ g**: apply g first, f second.
- Add and assign do not commute; verify with differently ordered examples.
- For affine tag x' = ax+b, composing new tag (a2,b2) onto old tag (a1,b1) yields (a2a1, a2b1+b2).
- For sum aggregate and length L, affine map is sum' = a·sum+b·L.
- For min/max, negative factors reverse order, requiring swapping min and max roles.
- Apply updates aggregate and composes lazy; push propagates tags to both children and clears parent tag; pull combines both children after parent has been pushed.
- Lazy propagation is valid only when aggregates have enough info to map and map is compatible with combine.
- Not every update, such as range chmin + sum, supports a simple tag; Segment Tree Beats may be needed.
- With O(1) map/compose/combine, build is O(n), range updates and range queries are O(log n), and memory is O(n).
- Testing must include add/assign in both orders, empty ranges, whole-range updates followed by subrange queries, and cross-checking against a list model.

When designing a lazy segment tree, write down three things before coding: **what the aggregate stores, the formula by which a tag transforms the aggregate, and the order in which a new tag composes with an existing tag**. If those three rules are consistent, apply, push, and pull will preserve invariants even across overlapping updates.
