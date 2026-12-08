# Associativity, Identity, Inverse, and Idempotence

A range query data structure does not depend solely on the number of elements and how ranges are split. It also depends on **the operation used to combine elements**. Sum, product, min, max, gcd, XOR, and string concatenation have different algebraic properties; those properties determine whether we can use prefix sums, a Fenwick tree, a segment tree, or a sparse table.

The four properties to recognize are:

- **Associativity:** parentheses can be regrouped without changing the result.
- **Identity:** a neutral value when combined with any other element.
- **Inverse:** can cancel out an already-combined portion to recover the remainder.
- **Idempotence:** combining a value with itself leaves that value unchanged.

They are not synonymous. For example, min is associative, has identity \(+\infty\), and is idempotent, but has no general inverse. Integer addition is associative, has identity 0 and additive inverse, but is not idempotent. Understanding these differences accurately helps choose a structure that is both correct and efficient.

After this lesson, you will be able to:

1. Check whether a combine operation is associative.
2. Identify the identity element and inverse if they exist.
3. Distinguish idempotence from associativity and commutativity.
4. Explain why prefix queries require an inverse to cancel the leading prefix.
5. Choose among prefix aggregates, Fenwick trees, segment trees, and sparse tables.
6. Preserve order when the combine operation is non-commutative.
7. Implement a general segment tree with a custom combine operation.

## 1. Model of a Range Query

Given a sequence:

\[
A=[a_0,a_1,\ldots,a_{n-1}]
\]

We want to compute the combined result over an index range. This lesson uses the half-open range \([l,r)\), meaning it takes the elements:

\[
a_l,a_{l+1},\ldots,a_{r-1}
\]

The range length is \(r-l\). An empty range has \(l=r\).

Let the combine operation be \(\otimes\). The query result is:

\[
Q(l,r)=a_l\otimes a_{l+1}\otimes\cdots\otimes a_{r-1}.
\]

For example, with addition:

\[
Q(1,4)=a_1+a_2+a_3.
\]

With min:

\[
Q(1,4)=\min(a_1,a_2,a_3).
\]

When the sequence is long, recomputing from scratch for every query can cost O(r−l). We want to preprocess or organize the data to answer faster. The available optimizations depend on the algebra of \(\otimes\).

### Ordered Combination

We always interpret the result in left-to-right sequence order. If the operation is non-commutative, elements must not be arbitrarily reordered.

For example, string concatenation:

\[
\operatorname{concat}(\text{ab},\text{CD})=\text{abCD}\ne\text{CDab}.
\]

Associativity allows regrouping parentheses, not permuting operands.

## 2. Associativity

An operation \(\otimes\) is associative if for all valid values x, y, z:

\[
(x\otimes y)\otimes z=x\otimes(y\otimes z).
\]

We can split a range into subranges, compute each subrange's result, and combine them without altering the final outcome.

Example with addition:

\[
(2+5)+7=2+(5+7)=14.
\]

Example with string concatenation:

\[
\operatorname{concat}(\operatorname{concat}(\text{ab},\text{c}),\text{D})
=\operatorname{concat}(\text{ab},\operatorname{concat}(\text{c},\text{D}))
=\text{abcD}.
\]

### Why Does Associativity Matter?

A segment tree partitions the sequence into subranges. During a query, it takes the results of certain representative nodes and combines them. Associativity guarantees the result does not depend on how the tree groups the ranges.

A sparse table also preprocesses results for power-of-two-length blocks. Combining block results requires an associative operation.

### Common Associative Operations

| Operation | Associative? | Notes |
| --- | --- | --- |
| Integer addition | Yes | \((a+b)+c=a+(b+c)\) |
| Integer multiplication | Yes | \((ab)c=a(bc)\) |
| Min, max | Yes | Can be combined in any grouping |
| GCD | Yes | \(\gcd(\gcd(a,b),c)=\gcd(a,\gcd(b,c))\) |
| Bitwise XOR, AND, OR | Yes | Bitwise Boolean operations are associative |
| String concatenation | Yes | But non-commutative |
| Matrix multiplication | Yes | But generally non-commutative |
| Subtraction | No | \((a-b)-c\) usually differs from \(a-(b-c)\) |
| Division | No | Grouping changes the result |

### Note on Floating-Point Numbers

In mathematics, addition is associative. However, computers represent floating-point numbers with finite precision; rounding after each operation can cause:

\[
(a+b)+c\ne a+(b+c)
\]

in some practical cases. A segment tree or another grouping may produce slight discrepancies compared to sequential addition. If reproducible results or strict accuracy are needed, choose an appropriate numeric type and summation rule, such as bounded integers, exact decimals, or compensated summation.

## 3. Identity Element

An identity element e for operation \(\otimes\) is a value satisfying:

\[
e\otimes x=x\otimes e=x
\]

for all x in the value domain.

Examples:

| Combine operation | Identity element | Why? |
| --- | --- | --- |
| Addition | 0 | \(0+x=x+0=x\) |
| Multiplication | 1 | \(1x=x1=x\) |
| Min | \(+\infty\) | \(\min(x,+\infty)=x\) |
| Max | \(-\infty\) | \(\max(x,-\infty)=x\) |
| GCD on non-negative integers | 0 | \(\gcd(x,0)=x\) |
| Bitwise OR | 0 (all 0 bits) | \(x\ OR\ 0=x\) |
| Bitwise AND | All-1s bitmask | \(x\ AND\ all\_ones=x\) |
| XOR | 0 | \(x\ XOR\ 0=x\) |
| String concatenation | Empty string (epsilon) | concat(x, epsilon) = concat(epsilon, x) = x |
| Square matrix multiplication | Identity matrix I | AI = IA = A |

### What Is the Identity Used For?

The identity handles empty ranges and nodes without data in tree structures. It is also the initial accumulator value when combining results:

~~~text
result = identity
for each value in range:
    result = combine(result, value)
~~~

If empty ranges are allowed in queries, the natural result is the identity.

### Semigroup and Monoid

- **Semigroup:** a set of values with an associative operation.
- **Monoid:** a semigroup that also has a two-sided identity element.

Examples:

- Strings with concatenation and the empty string form a monoid.
- Integers with addition and 0 form a monoid.
- Square matrices with multiplication and the identity matrix form a monoid.

A general segment tree is typically described by a monoid: an associative combine operation and an identity. If queries are never empty, some implementations can work directly with a semigroup, though an identity makes the API and algorithm cleaner.

### Choosing the Right Identity

For min, using 0 as the neutral value is wrong because:

\[
\min(7,0)=0\ne7.
\]

The identity must be neutral with respect to the operation, not an intuitively "small" or "large" value. With a bounded data domain, a sufficiently large/small sentinel can be used; if there is no safe bound, represent the identity with a dedicated value or optional type.

## 4. Inverse Element

For an element x, an inverse element \(x^{-1}\) satisfies:

\[
x\otimes x^{-1}=x^{-1}\otimes x=e.
\]

An inverse allows canceling out an already-combined portion. This is the basis for extracting a subrange aggregate from two prefix aggregates.

Example with addition:

- The identity is 0.
- The inverse of x is −x.
- \(x+(-x)=0\).

Example with XOR:

- The identity is 0.
- Every value is its own inverse because \(x\ XOR\ x=0\).

### From Prefix Aggregates to Range Aggregates

Define the prefix:

\[
P_0=e,\qquad
P_k=a_0\otimes a_1\otimes\cdots\otimes a_{k-1}.
\]

For an associative operation:

\[
P_r=P_l\otimes Q(l,r).
\]

If an inverse exists, we cancel \(P_l\) on the left:

\[
Q(l,r)=P_l^{-1}\otimes P_r.
\]

For addition, the formula becomes:

\[
sum(l,r)=P_r-P_l.
\]

For XOR:

\[
xor(l,r)=P_l\ XOR\ P_r.
\]

This is why prefix sums answer range sums in O(1) after O(n) preprocessing.

### Non-Commutative Operations: Inverse Order Matters

If the operation is associative but non-commutative, prefix cancellation via inverse still works, but the inverse must be placed on the correct side:

\[
P_r=P_l\otimes Q(l,r)
\]

so:

\[
Q(l,r)=P_l^{-1}\otimes P_r.
\]

Do not change this to \(P_r\otimes P_l^{-1}\). For matrix multiplication, multiplication order generally cannot be swapped.

### Group

A **group** is a monoid in which every element has an inverse. If the operation is also commutative, it is an abelian group.

Examples:

- Integers under addition form a group.
- Bit vectors under XOR form a group.
- Integers modulo m under addition modulo m form a group.
- Non-zero real numbers under multiplication form a group.
- Invertible matrices under multiplication form a group, though multiplication is non-commutative in general.

Not every operation with an identity has an inverse for every element. For example, multiplication modulo m only has inverses for elements coprime to m.

## 5. Idempotence

An operation \(\otimes\) is idempotent if:

\[
x\otimes x=x
\]

for all x in the value domain.

Examples:

- \(\min(x,x)=x\).
- \(\max(x,x)=x\).
- \(\gcd(x,x)=x\) for non-negative x.
- \(x\ OR\ x=x\).
- \(x\ AND\ x=x\).
- Union of a set with itself remains the same set.

Non-idempotent:

- \(x+x=2x\), not equal to x in general.
- \(x\ XOR\ x=0\), not equal to x in general.
- \(x\times x=x^2\), not equal to x in general.
- Concatenating string x with itself doubles the string.

### Idempotence Differs from Associativity

The two properties answer different questions:

- Associativity: does changing parenthesization preserve the result?
- Idempotence: does combining the same value twice preserve the result?

Min is both associative and idempotent. Addition is associative but not idempotent. An idempotent operation in a data structure still needs to be checked separately for associativity before using block-splitting range query algorithms.

### Idempotence Differs from Commutativity

Commutativity means:

\[
x\otimes y=y\otimes x.
\]

Idempotence means:

\[
x\otimes x=x.
\]

Min, max, GCD, AND, and OR are both commutative and idempotent. However, an idempotent operation is not necessarily commutative in every algebra; the two properties must be evaluated independently.

## 6. The Four Properties Across Examples

| Combine operation | Associative | Identity | Inverse for all elements | Idempotent | Commutative |
| --- | --- | --- | --- | --- | --- |
| Integer addition | Yes | 0 | Yes, −x | No | Yes |
| XOR | Yes | 0 | Yes, x itself | No | Yes |
| Min | Yes | +∞ | No | Yes | Yes |
| Max | Yes | −∞ | No | Yes | Yes |
| Non-negative GCD | Yes | 0 | No | Yes | Yes |
| Bitwise OR | Yes | 0 | No | Yes | Yes |
| Bitwise AND | Yes | all-ones | No | Yes | Yes |
| String concatenation | Yes | Empty string | No | No | No |
| Matrix multiplication | Yes | Matrix I | Invertible matrices only | Not in general | Not in general |
| Subtraction | No | No two-sided identity | — | No | No |

This table assumes the value domains and operations are defined as described. For instance, GCD uses non-negative integers; the AND identity depends on the chosen bit width or mask.

### Two Easily Confused Pairs

**Sum and min**

- Sum has an inverse, so prefix sums compute a range by taking the difference of two prefixes.
- Min has no general inverse, so you cannot "subtract prefix mins."
- Min is idempotent, so an overlapping two-block sparse table can answer static queries in O(1).

**Sum and XOR**

- Both are associative and have an identity.
- Both have inverses, so prefix aggregates support O(1) range queries.
- XOR is not idempotent; the overlapping two-block sparse table trick used for min cannot be applied.

## 7. Prefix Aggregates: When an Inverse Exists

For an associative combine operation with inverses, we can preprocess prefix aggregates:

\[
P_0=e,\quad P_{i+1}=P_i\otimes a_i.
\]

Then:

\[
Q(l,r)=P_l^{-1}\otimes P_r.
\]

### Example: Prefix Sum

~~~python
def build_prefix_sum(values):
    prefix = [0]
    for value in values:
        prefix.append(prefix[-1] + value)
    return prefix


def range_sum(prefix, left, right):
    return prefix[right] - prefix[left]


values = [4, 2, 7, 1, 3]
prefix = build_prefix_sum(values)

assert range_sum(prefix, 1, 4) == 10  # 2 + 7 + 1
assert range_sum(prefix, 0, 5) == 17
assert range_sum(prefix, 2, 2) == 0
~~~

### Example: Prefix XOR

~~~python
def build_prefix_xor(values):
    prefix = [0]
    for value in values:
        prefix.append(prefix[-1] ^ value)
    return prefix


def range_xor(prefix, left, right):
    return prefix[left] ^ prefix[right]


values = [5, 2, 7, 3]
prefix = build_prefix_xor(values)
assert range_xor(prefix, 1, 4) == (2 ^ 7 ^ 3)
~~~

### Complexity and Limitations

| Operation | Cost |
| --- | --- |
| Build prefix | O(n) |
| Range query | O(1) |
| Update one element | O(n) to fix subsequent prefixes |
| Memory | O(n) |

Prefix aggregates suit sequences with few or no updates. When there are many point updates, a dynamic structure such as a Fenwick tree or segment tree is needed.

## 8. Fenwick Trees and the Role of the Inverse

A Fenwick tree (Binary Indexed Tree) stores structured partial sums to support:

- Updating a single element.
- Querying a prefix aggregate.
- Querying a range by combining two prefixes using the inverse.

In the standard version for range sums, integer addition is an abelian group: associative, identity 0, inverse −x, and commutative. Commutativity allows the Fenwick structure to simplify merging blocks across updates.

For an array of numbers:

- Point add: O(log n).
- Prefix sum: O(log n).
- Range sum: O(log n) via prefix(r) − prefix(l).
- Memory: O(n).

For addition, a Fenwick tree directly supports point add. When assigning an element from old to new, we convert the assignment into delta = new − old and add delta at that position. This uses the inverse to express a replacement update as an addition.

### Why Can't Min Be Used in the Usual Range-Sum Way?

Min has identity \(+\infty\) and idempotence, but no inverse. From:

\[
prefixMin(r)=\min(a_0,\ldots,a_{r-1})
\]

you cannot cancel out prefixMin(l) to obtain the min of [l,r). If the earlier prefix already contains a very small value, it masks information about subsequent elements.

There are Fenwick variants supporting prefix min or restricted updates, such as decrease-only updates. However, those are not general-purpose versions supporting arbitrary increases/decreases and range min via the difference of two prefixes.

### Conditions to State Clearly

A Fenwick tree does not automatically support every operation and every update type merely because the operation is "associative." Check specifically:

- Does the structure need prefix aggregates or range aggregates?
- Does the operation have an inverse?
- Is the operation commutative?
- Is the update adding a delta or assigning arbitrary values?
- Do we need min/max queries after both increase and decrease updates?

For range sums and point assignments, we compute delta = new − old and update Fenwick with delta. This relies on the algebraic structure of addition.

## 9. Segment Trees: Only Associativity and Identity Needed

A segment tree splits the sequence into ranges, with each node storing that range's aggregate. When combining left and right children:

\[
tree[v]=tree[2v]\otimes tree[2v+1].
\]

The operation must be associative so the result does not depend on how the tree partitions the ranges. The identity is used for out-of-range nodes or empty accumulators in queries.

Unlike prefix aggregates, a segment tree **does not need an inverse**. Thus it handles:

- Range min/max.
- Range gcd.
- Range sum/product.
- XOR, AND, OR.
- String concatenation or non-commutative combines, provided they are associative.
- Matrix multiplication in order.

For a monoid:

| Operation | Cost |
| --- | --- |
| Build | O(n) |
| Range query | O(log n) |
| Point update | O(log n) |
| Memory | O(n) |

### Order When Combining Non-Commutative Operations

A segment tree must preserve left-to-right order. In iterative queries, two accumulators are typically used:

- Pieces taken from the left side are appended to the end of the left accumulator.
- Pieces taken from the right side are prepended to the start of the right accumulator.
- Finally, combine the left accumulator with the right accumulator.

If right-side pieces are combined in the order they are encountered without prepending, string concatenation or matrix multiplication can produce wrong results.

### Example: General Segment Tree

~~~python
class SegmentTree:
    def __init__(self, values, combine, identity):
        self.n = len(values)
        self.combine = combine
        self.identity = identity

        self.size = 1
        while self.size < self.n:
            self.size *= 2

        self.tree = [identity] * (2 * self.size)
        self.tree[self.size:self.size + self.n] = values

        for node in range(self.size - 1, 0, -1):
            self.tree[node] = combine(
                self.tree[2 * node],
                self.tree[2 * node + 1],
            )

    def update(self, index, value):
        if not 0 <= index < self.n:
            raise IndexError("index out of sequence bounds")

        node = self.size + index
        self.tree[node] = value
        node //= 2

        while node:
            self.tree[node] = self.combine(
                self.tree[2 * node],
                self.tree[2 * node + 1],
            )
            node //= 2

    def query(self, left, right):
        if not (0 <= left <= right <= self.n):
            raise IndexError("invalid query range")

        left += self.size
        right += self.size
        left_result = self.identity
        right_result = self.identity

        while left < right:
            if left & 1:
                left_result = self.combine(
                    left_result, self.tree[left]
                )
                left += 1

            if right & 1:
                right -= 1
                right_result = self.combine(
                    self.tree[right], right_result
                )

            left //= 2
            right //= 2

        return self.combine(left_result, right_result)


values = [8, 3, 6, 2, 9]
minimum_tree = SegmentTree(values, min, float("inf"))
assert minimum_tree.query(1, 4) == 2
minimum_tree.update(3, 7)
assert minimum_tree.query(1, 4) == 3

text_tree = SegmentTree(
    ["ab", "C", "d"],
    lambda left, right: left + right,
    "",
)
assert text_tree.query(0, 3) == "abCd"
assert text_tree.query(1, 3) == "Cd"
~~~

In the code, the query range is half-open [left, right). The two accumulators preserve order even when combine is non-commutative. The identity is used when one side has not picked up any segment.

## 10. Sparse Tables: Idempotence Allows Overlapping Blocks

A sparse table is typically used for static queries: after construction, there are no element updates.

We preprocess aggregates of ranges of length \(2^k\). For query [l,r), set:

\[
k=\lfloor\log_2(r-l)\rfloor.
\]

The two blocks of length \(2^k\) at the two ends are:

- Left block starting at l.
- Right block ending at r.

They may overlap. If the combine operation is idempotent, the overlap is counted twice without changing the result:

\[
x\otimes x=x.
\]

To see this, let L be the aggregate of the portion only in the left block, M be the aggregate of the intersection, and R be the aggregate of the portion only in the right block. By associativity, combining the two blocks gives:

\[
(L\otimes M)\otimes(M\otimes R)
=L\otimes(M\otimes M)\otimes R
=L\otimes M\otimes R.
\]

Since M is also a value in the operation's domain, idempotence gives \(M\otimes M=M\). Commutativity is not needed; associativity and idempotence suffice, provided the left block precedes the right block in order. If the left-only or right-only portion is empty, omit it from the expression; if the two blocks coincide, the result still holds by idempotence.

Therefore:

\[
Q(l,r)=st[k][l]\otimes st[k][r-2^k].
\]

For min, max, gcd, AND, or OR, queries are answered in O(1) after O(n log n) preprocessing.

### Why Can't Sum Use This Approach?

Suppose the intersection contains the value 5. When combining the two blocks, the sum would add 5 twice. Addition is not idempotent:

\[
5+5=10\ne5.
\]

Thus an overlapping two-block sparse table does not yield correct range sums. Sum has an inverse, so prefix sums are the better choice.

### Complexity

| Operation | Cost |
| --- | --- |
| Build | O(n log n) |
| Range query with idempotent operation | O(1) |
| Element update | Not efficiently supported; usually must rebuild |
| Memory | O(n log n) |

### Example: Sparse Table for Range Min

~~~python
class SparseTableMin:
    def __init__(self, values):
        if not values:
            raise ValueError("at least one element is required")

        self.n = len(values)
        self.logs = [0] * (self.n + 1)
        for length in range(2, self.n + 1):
            self.logs[length] = self.logs[length // 2] + 1

        self.table = [list(values)]
        level = 1
        while (1 << level) <= self.n:
            half = 1 << (level - 1)
            previous = self.table[level - 1]
            current_length = self.n - (1 << level) + 1
            current = [
                min(previous[i], previous[i + half])
                for i in range(current_length)
            ]
            self.table.append(current)
            level += 1

    def query(self, left, right):
        if not (0 <= left < right <= self.n):
            raise IndexError("a valid non-empty range is required")

        level = self.logs[right - left]
        block_length = 1 << level
        return min(
            self.table[level][left],
            self.table[level][right - block_length],
        )


values = [8, 3, 6, 2, 9, 4]
table = SparseTableMin(values)
assert table.query(1, 5) == 2
assert table.query(0, 2) == 3
~~~

The two blocks in query can overlap; this is valid because min is idempotent and associative.

## 11. Without Idempotence, Other Sparse Tables Exist

Idempotence is the condition for using **two overlapping blocks** in a standard sparse table with O(1) queries. It is not a prerequisite for every sparse table structure.

A **Disjoint Sparse Table** splits a query into two non-overlapping blocks, so it only requires an associative combine operation. It can support sum, string concatenation, or non-idempotent associative operations with:

- Preprocessing: O(n log n).
- Query: O(1).
- Update: not suitable; usually requires rebuilding.
- Memory: O(n log n).

The O(1) query bound here applies to non-empty ranges. If the API needs to query empty ranges, define an identity or handle that case separately. In return, building and querying are more complex than a basic sparse table. If updates are needed, a segment tree is usually more suitable.

## 12. Choosing a Structure from Algebraic Properties

| Properties of combine | Typically suitable structure | Reason |
| --- | --- | --- |
| Associative + inverse, static sequence | Prefix aggregate | Cancel left prefix in O(1) |
| Abelian group + point updates | Fenwick tree | Prefix query and inverse for range |
| Associative + identity, with updates | Segment tree | Split range and merge child results |
| Associative + idempotent, static | Overlapping sparse table | Two blocks may intersect |
| Associative, non-idempotent, static | Disjoint sparse table | Combine two disjoint blocks |
| Min/GCD with arbitrary updates | Segment tree | No inverse needed |
| Ordered string concatenation or matrix multiplication | Segment tree or disjoint sparse table | Preserves order, does not require commutativity |

### Quick Decision Tree

~~~text
Is the combine operation associative?
    |
    +-- No  --> Do not use grouping-based range aggregate structures
    |           such as standard segment tree / sparse table.
    |
    +-- Yes
         |
         +-- Has inverse?
         |    |
         |    +-- Static sequence --> Prefix aggregate
         |    |
         |    +-- Point updates, commutative operation --> Fenwick
         |    |
         |    +-- Complex updates / order matters --> Segment tree
         |
         +-- No inverse
              |
              +-- Has updates --> Segment tree
              |
              +-- Static and idempotent --> Sparse table
              |
              +-- Static, associative only --> Disjoint sparse table
~~~

This is a common selection guide, not an exhaustive list. Data size, update types, and memory constraints can still change the choice.

## 13. Commutativity, Order, and Updates

A commutative operation satisfies:

\[
x\otimes y=y\otimes x.
\]

Commutativity is not required to build a segment tree. What is required is associativity and an identity; left-to-right order must be preserved.

For example, string concatenation is associative but non-commutative. The segment tree in the earlier section still queries correctly because:

- The left accumulator appends new blocks on the right.
- The right accumulator prepends new blocks on the left.
- The final result is left_result concatenated with right_result.

### Combine Operations and Update Operations Play Two Different Roles

In a segment tree with lazy propagation, a range update must transform a node's aggregate in a way compatible with combining child nodes. For instance, adding x to all elements of a range changes the sum as \(sum' = sum + x\cdot length\). To support general lazy updates, we also need rules for how updates act on aggregates and how updates compose.

Knowing only that the combine operation is associative is not enough to conclude every kind of lazy update is valid.

### Example: Range Assignment and Sum

If all elements in a range are assigned c, the new sum of the range is:

\[
sum'=c\cdot length.
\]

The node must additionally store the range length to apply the update. This is extra information beyond the identity and associativity of sum.

## 14. Common Mistakes

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Confusing associativity with commutativity | Arbitrarily reordering elements | Associativity only allows regrouping parentheses; not permuting |
| Thinking every associative operation has an inverse | Incorrectly using prefix differences for min/gcd | Check that an inverse exists for all elements |
| Choosing the wrong identity | Empty queries or accumulators return wrong results | Verify \(e\otimes x=x\otimes e=x\) |
| Confusing idempotence with associativity | Using overlapping sparse table for sum | Separately check \(x\otimes x=x\) |
| Using prefix min to get range min by subtraction | Cannot cancel the smallest prefix | Use a sparse table or segment tree |
| Using two overlapping blocks for XOR | Intersection gets XORed twice and cancels out | Use prefix XOR or disjoint sparse table |
| Merging right accumulator in wrong order | Wrong results for string concat / matrices | Prepend blocks taken from the right side |
| Using Fenwick for every monoid | Not generally supported without an inverse | Check operation group and update types |
| Assuming floating-point addition is always exact-associative | Results depend on grouping | Consider rounding error and numeric types |
| Assuming associativity suffices for lazy propagation | Updates might not distribute over aggregate | Define the update's action on aggregate and range length |
| Updating a prefix array like a tree | Point modification requires updating many prefixes | Use Fenwick or segment tree under frequent updates |
| Using a sparse table on frequently changing data | Must rebuild table after updates | Use a dynamic structure |

## 15. Self-Check Exercises

### Exercise 1 — Check Associativity

Is subtraction associative? Use a=10, b=3, c=2 to check.

**Answer:** No. \((10-3)-2=5\), while \(10-(3-2)=9\).

### Exercise 2 — Identity of Min

What is the identity element of min over the extended real numbers?

**Answer:** \(+\infty\), because min(x,+∞)=min(+∞,x)=x.

### Exercise 3 — Inverse of XOR

What is the inverse of x under XOR?

**Answer:** x itself, because x XOR x = 0 and the identity of XOR is 0.

### Exercise 4 — Does Min Have an Inverse?

Min is associative, has an identity, and is idempotent. Can we find a general inverse to cancel a prefix min?

**Answer:** No. Min has no general inverse; a small prefix min can mask all subsequent values.

### Exercise 5 — Classify Addition

Which of the four properties in this lesson does integer addition have?

**Answer:** It has associativity, identity 0, and inverse −x; it does not have idempotence.

### Exercise 6 — Prefix Sum

Given prefix [0, 4, 6, 13, 14]. What is the sum of range [1,4)?

**Answer:** prefix[4] − prefix[1] = 14 − 4 = 10.

### Exercise 7 — Prefix XOR

With prefix XOR P, what is the expression for the XOR of range [l,r)?

**Answer:** P[l] XOR P[r], because each value in the left prefix appears twice and cancels out.

### Exercise 8 — Sparse Table

Why can a min sparse table use two overlapping blocks?

**Answer:** Min is associative and idempotent. The intersection is evaluated twice, but min(x,x)=x leaves the result unchanged.

### Exercise 9 — Sparse Table for Sum

Why can't two overlapping blocks be used to query sum?

**Answer:** The intersection is added twice; addition is not idempotent.

### Exercise 10 — Segment Tree for String Concatenation

String concatenation is non-commutative. Can a segment tree query it accurately?

**Answer:** Yes. Concatenation is associative and has the empty string as identity; the implementation must preserve left-to-right order.

### Exercise 11 — Choosing Fenwick or Segment Tree

A sequence has point updates and arbitrary range min queries. Should we choose a standard sum Fenwick or a segment tree?

**Answer:** Segment tree. Min has no inverse to extract a range from two prefixes; min Fenwicks generally support only restricted update types.

### Exercise 12 — Distinguishing Structures

A combine operation is associative but has no inverse and is not idempotent; the sequence is static, and O(1) queries are needed. Which structure may fit?

**Answer:** Disjoint sparse table. It uses two disjoint blocks, so it only requires associativity, not an inverse or idempotence.

---

**Takeaway:** Associativity enables splitting ranges and regrouping parentheses; identity handles empty ranges; an inverse allows canceling prefixes; idempotence allows certain structures to merge overlapping blocks. Prefix aggregates suit operations with inverses, standard Fenwick trees typically use an abelian group for point updates and range queries, segment trees require a monoid and support min/gcd or non-commutative combines, and overlapping sparse tables require associativity together with idempotence. Always verify the exact properties of the combine operation and preserve order when the operation is non-commutative.
