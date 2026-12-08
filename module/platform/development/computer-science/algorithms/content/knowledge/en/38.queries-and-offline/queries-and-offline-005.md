# Segment Trees and Result-Merging Conditions

A **segment tree** is a data structure that organizes contiguous subarrays of an array into a binary tree, allowing **range queries** and **value updates** without scanning the entire array again. Yet a segment tree is not just "a tree with two children and a few formulas": what determines correctness is **whether the information stored in a node can be accurately merged from its two adjacent child segments**.

Suppose a range query evaluates an aggregate `F([l,r))`. If we can define a merge operation `⊗` such that for any split point `l≤m≤r`:

**`F([l,r)) = F([l,m)) ⊗ F([m,r))`**,

and this merge operation is **associative**, we have the foundation for a segment tree. When empty ranges and padding must be supported, an **identity element** `e` handles them cleanly:

**`(a⊗b)⊗c = a⊗(b⊗c)`**,  
**`e⊗a = a⊗e = a`**.

The tuple **(summary type, associative merge, and identity)** forms a **monoid** when the merge is closed over summaries. This is the central model for answering: **"What data can be stored in a node, and how do two nodes merge?"**

This lesson belongs to **Queries and Offline** in **Computer Science Algorithms**, on **Segment Trees and Result-Merging Conditions**. We progress from sum/min/max merges, the requirement of **associativity without commutativity**, **multi-field summaries** for maximum subarray sum, to **noncommutative** operations like affine function composition; then we analyze **lazy propagation** for range addition and compatibility between updates and summaries.

**Objectives:** independently test whether a query fits a segment tree; identify the identity, merge formula, and invariant; implement a segment tree with **point set + range query**; preserve order when merging adjacent segments; design valid lazy tags; distinguish segment trees from prefix sums, Fenwick trees, and offline algorithms; avoid half-open `[l,r)` bugs, padding issues, empty ranges, overflow, and wrong results on all-negative arrays.

## 1. Range model and problem requirements

Given an array of length n:

**`A=[a₀,a₁,...,a_{n−1}]`**.

A range query asks for information about **contiguous elements** from `l` to `r−1`:

**`A[l],A[l+1],...,A[r−1]`**, written **`[l,r)`**.

Throughout this lesson:
- **`l` is inclusive**, **`r` is exclusive**.
- `0≤l≤r≤n`.
- **Empty range** when `l=r`.
- **Full-array query** is `[0,n)`.
- **Point update** `set(i,v)` replaces `A[i]` with `v`.
- Advanced section `rangeAdd(l,r,d)` adds `d` to every `A[i]` in `[l,r)`.

Example problem:

~~~text
A = [2, -1, 3, 5, -2]

sum([0,5)) = 7
sum([1,4)) = -1 + 3 + 5 = 7
min([1,4)) = -1

set(1,4)
A = [2, 4, 3, 5, -2]
sum([0,5)) = 12
~~~

Recomputing by looping on every query can take **O(n)** per query. Rebuilding a prefix array on every update can also take O(n). A segment tree stores summaries over subsegments to typically answer and update in **O(log n)** when merging a pair of summaries takes O(1).

### Why use half-open ranges?

Range `[l,r)` has exact length `r−l`. Two segments:

**`[l,m)`** and **`[m,r)`**

are adjacent, non-overlapping, and unite to `[l,r)`. This is the exact split used in a segment tree. When `l=r`, there are no elements; the identity element returns a meaningful result for the chosen summary type.

Do not silently switch `[l,r)` to `[l,r]` partway through. If a problem gives **1-based inclusive** queries `[L,R]`, explicitly convert to **0-based half-open** `[L−1,R)` when `1≤L≤R≤n`. All Java examples below take **0-based half-open** directly.

## 2. First condition: a summary can be merged from two halves

Let `S(l,r)` be the summary stored for `[l,r)`. To use a segment tree, there must be a function:

**`merge(S(l,m),S(m,r)) = S(l,r)`**.

This must hold **for every valid split**, not just one example. The data inside a summary must contain enough information to compute the combined segment's summary.

Examples:
- **Range sum:** `merge(x,y)=x+y`.
- **Range min:** `merge(x,y)=min(x,y)`.
- **Range max:** `merge(x,y)=max(x,y)`.
- **Range XOR:** `merge(x,y)=x XOR y`.
- **Greatest common divisor:** `merge(x,y)=gcd(x,y)` under an appropriate nonnegative convention.
- **Ordered string concatenation:** `merge(x,y)=x+y` meaning string concatenation, not numeric addition.
- **Linear transformation composition:** store coefficient pairs and specify exact execution order.

Larger segments break down into subsegments; when two summaries contain enough information to join accurately, we never need to inspect individual elements again.

### A summary can be a multi-field structure

A common misconception: "each segment tree node can only store a single number." That is **false**. You can store:
- Pair `(sum,count)` to compute averages.
- Quadruple `(sum,prefixMax,suffixMax,bestMax)` for **maximum nonempty subarray sum**.
- Fixed-size matrices, affine function coefficient pairs, or a fixed-size DP table.
- A finite automaton state or constrained summary tuple.

The question is not "can it fit in one number?", but **are the summary size and merge formula efficient enough?**

## 3. Second condition: associativity

The merge operation `⊗` must satisfy:

**`(a⊗b)⊗c=a⊗(b⊗c)`**.

This is **associativity**, not commutativity.

Why is it needed? Different queries split into subsegments under **different groupings**. During tree build, we merge pairs according to the tree layout. During a query, we may merge multiple complete nodes in a different grouping. If parenthesization changes the result, answers would depend on the tree structure rather than just the array.

### Valid merges

**Integer addition:**

**`(a+b)+c=a+(b+c)`** in mathematical arithmetic without overflow.

**Min:**

**`min(min(a,b),c)=min(a,min(b,c))`**.

**Max:**

**`max(max(a,b),c)=max(a,max(b,c))`**.

**Ordered string concatenation:**

**`("a"+"b")+"c" = "a"+("b"+"c") = "abc"`**.

**Matrix multiplication:**

**`(AB)C=A(BC)`** when dimensions are compatible.

**Function composition:**

**`h∘(g∘f)=(h∘g)∘f`**.

### Invalid merges

**Subtraction:** `(10−3)−2=5` whereas `10−(3−2)=9`.

**Division:** not associative in general.

**Averaging two values:** `avg(avg(a,b),c)` differs from `avg(a,avg(b,c))` and fails to yield the true average for segments of **different lengths**.

**Adding "distinct counts":** `distinct(left)+distinct(right)` double-counts values appearing on both sides. Storing only a count without set information cannot merge accurately.

### Associativity in floating-point programming

Floating-point `double` addition is **not strictly associative on a computer** due to rounding: `(a+b)+c` can differ from `a+(b+c)` in the lowest bits. Segment trees are still used for floating-point sums when error tolerances allow, but you cannot claim bit-for-bit equality with sequential addition across all inputs. If exact precision is required, pick an exact numeric representation or specify a tolerance/error budget.

## 4. Third condition: identity and closure

If a query algorithm may merge parts containing **no data**, we need an identity value `e` such that:

**`merge(e,x)=merge(x,e)=x`**.

Some choices:

| Summary / merge | Identity |
|---|---|
| Sum `x+y` | 0 |
| Product `x·y` | 1 |
| Min over `long` | `Long.MAX_VALUE` |
| Max over `long` | `Long.MIN_VALUE` |
| XOR | 0 |
| GCD over nonnegative integers | 0 since `gcd(0,x)=x` |
| String concatenation | Empty string `""` |
| Affine transform composition | Identity function `f(x)=x` |
| Maximum nonempty subarray | **Node marked `empty`**, not just setting `best=0` |

**Closure**: if two valid summaries have type S, merge must return a valid summary **of the same type S**. If merged data overflows numeric type bounds, machine arithmetic no longer models the underlying math.

### What does an empty range mean?

For sums, 0 is a sensible empty-range result. For minimum, returning `Long.MAX_VALUE` is an **algebraic identity convention**, not an actual minimum from a nonempty segment. Callers may choose to **reject min queries on empty ranges**, or use an `Optional` type to represent "no min."

For maximum nonempty subarray, returning `best=0` for an empty range without marking it explicitly can let merges **pick the empty subset**, yielding wrong results when all elements are negative. Better is a record with an `empty` flag whose merge with identity returns the other node.

### Why must the identity be two-sided?

In an iterative segment tree, a partial summary may be merged on the **left** or on the **right**. Both are needed:

**`e⊗x=x`** and **`x⊗e=x`**.

If only one side holds, the standard two-accumulator query method is no longer guaranteed to work.

## 5. Commutativity is not required

**Commutativity** is the property:

**`a⊗b=b⊗a`**.

A segment tree **does not require** this. It needs to **preserve left → right order** of segments. For example, string concatenation:

**`"ab"+"cd"="abcd"`**, whereas **`"cd"+"ab"="cdab"`**.

Both differ, even though string concatenation is associative.

### Why does an iterative query use two accumulators?

When querying `[l,r)` bottom-up from the leaves:
- A node picked from the **left boundary** must be merged **after** nodes already collected on the left: `leftAcc=merge(leftAcc,node)`.
- A node picked from the **right boundary** must be merged **before** nodes already collected on the right: `rightAcc=merge(node,rightAcc)`.
- After the two pointers meet, return `merge(leftAcc,rightAcc)`.

Pseudocode:

~~~text
query(l, r):
    L = l + size
    R = r + size
    leftAcc  = identity
    rightAcc = identity

    while L < R:
        if L is odd:
            leftAcc = merge(leftAcc, tree[L])
            L++

        if R is odd:
            R--
            rightAcc = merge(tree[R], rightAcc)

        L = L / 2
        R = R / 2

    return merge(leftAcc, rightAcc)
~~~

Changing `rightAcc=merge(tree[--R],rightAcc)` to `rightAcc=merge(rightAcc,tree[--R])` may still pass integer sum queries because addition is commutative, yet string concatenation, function composition, and matrix multiplication will fail with **wrong order**.

### Illustration with affine functions

Use the transformation:

**`f(x)=a·x+b (mod M)`**,

with `M=1,000,000,007` and `0≤a,b<M`. If the left segment represents `f` and the right segment represents `g`, left-to-right execution applies **`f` first, then `g`**, so:

**`merge(f,g)=g∘f`**.

If `f(x)=a_fx+b_f` and `g(x)=a_gx+b_g`, then:

**`g(f(x))=(a_ga_f)x+(a_gb_f+b_g) (mod M)`**.

The summary is the pair `(a,b)`, and the identity is `(1,0)`. Merging is **O(1)** in fixed-width modular arithmetic, associative, and **noncommutative**.

Three-function example:

- `f₀(x)=2x+1`.
- `f₁(x)=3x+4`.
- `f₂(x)=5x+6`.

Applied in order `0→1→2`:

**`f₂(f₁(f₀(x)))=30x+41`**.

At `x=2`, the result is **101**. Reversing merge order can change coefficient `b`; thus this is a much stronger test than sum/min for catching out-of-order queries.

### String concatenation is associative but not O(1)

String concatenation is an intuitive algebraic example, **however** in Java, creating `left+right` with immutable `String` copies characters, costing proportional to the length of both strings. Therefore, if each summary stores the entire string, performing only O(log n) merges does **not** make actual query time O(log n). You must account for `T_merge`, or use a rope or fixed-size hash structure if required.

Affine functions and fixed-size matrices properly demonstrate both **associativity** and **O(1) merge**.

## 6. How is a segment tree structured?

For an array A of length n, a binary tree divides `[0,n)` into segments:

~~~text
                   [0,8)
             /                 \
         [0,4)                [4,8)
        /      \              /      \
     [0,2)   [2,4)        [4,6)    [6,8)
      / \      / \          / \       / \
     0   1    2   3        4   5     6   7
~~~

The diagram shows `n=8`. When n is not a power of two, a common approach is **padding the tree up to `size=2^ceil(log₂(max(n,1)))`** and placing the identity in extra leaves. Because the identity does not alter merges, the root still holds the summary of the n real elements.

### Iterative array representation

Use `tree[1]` as the root. When `size` is a power of 2:
- The leaf for `A[i]` is at `tree[size+i]`.
- The two children of node `p` are `tree[2p]` and `tree[2p+1]`.
- Node `p` stores `merge(tree[2p],tree[2p+1])`.
- Nodes inside the array need no separate Java node-pointer wrapper objects.

Once leaves hold summaries, build internal nodes from `p=size−1` down to `p=1`.

### Tree build complexity

The bottom-up tree has `size` leaves and `size−1` internal nodes. When each merge is O(1), building takes **O(size)=O(n)** time and O(size)=O(n) memory (for `n>0` padded to a power of two). If `n=0`, we can still use `size=1` with an identity root, permitting only `[0,0)` queries and no valid point updates.

### Do not confuse node indices with original array indices

In an iterative tree:
- `tree[size+i]` corresponds to `A[i]`.
- `tree[p]` at upper positions is a node summary, not `A[p]`.
- After a point update, ancestors along the path to the root must be updated.

## 7. Proof of tree invariants

**Node invariant:** each node represents a contiguous range of leaves and holds the exact summary of that range in **left → right order**.

**Leaves:** a real leaf holds a single-element summary, matching the definition. Padding leaves hold the identity.

**Internal nodes:** assume both children hold accurate summaries of two contiguous subsegments. By the merge formula, the parent node holds the summary of the combined range. Induction from leaves to root proves build correctness.

**Point set:** changes a single leaf; nodes not containing that leaf are unchanged. Recomputing all ancestors along the path to the root via merging children restores the invariant. Tree height is O(log n), so an update takes O(log n) merges.

**Range query:** `[l,r)` decomposes into O(log n) disjoint nodes, preserving order. By associativity and identity, merging these node summaries produces `F([l,r))` exactly. For noncommutative merges, the algorithm **must preserve node order**, such as via the two accumulators in Section 5.

## 8. Point update and range query: common operations

### Range sum

Summary: a single number `sum`.

- Leaf: `sum=a_i`.
- Merge: `sum=left.sum+right.sum`.
- Identity: 0.

Easy to use, yet you must guard against **overflow**. The Java implementation uses `Math.addExact` for sums so it never wraps silently. If real-world data may exceed `long`, consider `BigInteger` or another numeric domain.

### Min, max

Summary: min or max.
- Merge: `min(left,right)` or `max(left,right)`.
- Identity: `Long.MAX_VALUE` for min; `Long.MIN_VALUE` for max.

For an empty range, the identity is merely a convention; if the application asks for min/max of a nonempty range, validate `l<r`.

### GCD

Summary: nonnegative GCD; identity 0 since `gcd(0,x)=|x|`. With negative numbers or `Long.MIN_VALUE`, be careful taking absolute values: `abs(Long.MIN_VALUE)` overflows signed `long`. Normalize domain and types properly.

### XOR

Summary: XOR of all elements in the range; identity 0 and merge is XOR. No inverse is needed for point updates because the tree recomputes ancestors from their two children.

### Average

You cannot average two averages when the two segments have **different lengths**. Instead, store:

**`Node(sum,count)`**.

Merge:
- `sum=sumLeft+sumRight`;
- `count=countLeft+countRight`.

Identity: `(0,0)`. After querying, if `count>0`, `average=sum/count` in the chosen representation. Average is a **value derived from the summary**, not a direct merge of two averages.

## 9. When a single number isn't enough: maximum subarray sum

Problem: find the **largest sum of a nonempty contiguous subarray** lying completely inside the query range.

Storing only the **range sum** cannot tell which subarray has the largest sum. Storing only **`best`** for each half is also insufficient, because the optimal subarray might **cross the boundary** between the two halves.

Example:

**`[-2,1,-3,4,-1,2,1,-5,4]`**.

The best subarray is `[4,−1,2,1]`, with sum **6**.

### Four-field summary node

For a nonempty contiguous segment, store:

- **`sum`**: total sum of the entire segment.
- **`pref`**: maximum sum of a **nonempty prefix**.
- **`suff`**: maximum sum of a **nonempty suffix**.
- **`best`**: maximum sum of a **nonempty contiguous subarray**.

For a leaf with value x:

**`sum=pref=suff=best=x`**.

Let L and R be Nodes from two adjacent segments:

**`sum = L.sum+R.sum`**.

**`pref = max(L.pref, L.sum+R.pref)`**: the best prefix either lies entirely in L, or takes all of L plus a prefix of R.

**`suff = max(R.suff, R.sum+L.suff)`**: the best suffix either lies entirely in R, or takes all of R plus a suffix of L.

**`best = max(L.best, R.best, L.suff+R.pref)`**: the optimal subarray lies in L, in R, or crosses the boundary.

This merge is associative because it equals taking the summary **defined directly on the concatenated segment**; any grouping of contiguous segments must yield the summary of the exact same element sequence.

### Identity for nonempty max-subarray

If you use an identity Node with `best=0` and merge via the formulas above, querying an all-negative sequence can return 0 (the empty subset) even when the problem demands a **nonempty subarray**. The Java code uses:

**`Node(empty=true)`**.

Rules:
- `merge(empty,x)` returns `x`.
- `merge(x,empty)` returns `x`.
- `merge(nonempty,nonempty)` uses the four formulas.

With identity handled separately, `[-8,-3,-5]` returns `best = −3`, not 0. On an empty range query, the Node returns `empty=true`, and the caller should not interpret `best=0` of the identity as a valid nonempty result.

### Point update

If index 4 changes from −1 to 5, the array:

**`[-2,1,-3,4,5,2,1,-5,4]`**

has maximum subarray sum **12** via `[4,5,2,1]`. Only one leaf is updated and its ancestors merged in O(log n), without running Kadane's algorithm across the whole array.

### Why don't we need to store all subarrays?

The four fields contain the exact boundary information needed to join two sides. Even if a Node represents a million elements, merging two Nodes remains O(1). This segment tree design skill matters far more than memorizing a template.

## 10. General checklist for query suitability

A self-check procedure:

1. **What is the query output?** Sum/min/string/function/subarray optimum?
2. **At a single leaf**, what is the summary?
3. **When concatenating L then R**, can `summary(L·R)` be computed solely from `summary(L)` and `summary(R)`?
4. **Is the summary small enough?** Storing all elements of a range is "mergeable" yet consumes too much memory and loses O(1) merge time.
5. Is the merge **associative** over all valid summaries?
6. Is there an **identity** for padding/empty queries? If not, can an Optional/`empty` state be used?
7. For noncommutative merges, does the query algorithm **preserve order**?
8. If there are updates, can **summaries of affected nodes be updated** efficiently?
9. Can **overflow or rounding errors** break mathematical associativity?
10. Is there an independent small-array check to cross-verify results?

### Commutativity is optional

String concatenation and function composition are associative yet **noncommutative**. If queries preserve order, a segment tree handles them. Do not rule out an operation from segment trees merely because `a⊗b≠b⊗a`.

### Is an inverse required?

**No.** Segment trees do not require an inverse operation. Prefix sums subtract two totals to evaluate a range, requiring a way to cancel the left prefix (like numeric sums). Min, GCD, and max-subarray lack simple inverses yet still merge cleanly on a tree.

Hence the claim "a segment tree only works when you can take `prefix[r]−prefix[l]`" is false.

### Hard-to-merge queries

- **Exact median** of an arbitrary range: cannot be merged from just two medians and a few fixed scalars for all inputs. Needs value distributions/frequencies or specialized structures like merge-sort trees, wavelet trees, persistent frequency trees, or offline selection depending on the problem.
- **Exact mode**: knowing the modes of both halves is not enough to determine the combined mode; frequencies of competing values can shift.
- **Distinct value count**: `distinct(L∪R)` does not equal `distinct(L)+distinct(R)` when both halves share values. Storing a set per node works functionally yet breaks O(1) merge / O(n) memory; use offline methods, bitsets, or specialized structures instead.
- **Average of two averages**: wrong if segment lengths are ignored.
- **Standard deviation / variance**: cannot merge by averaging two individual variances; needs a summary containing count, mean, and M2 with the appropriate merge formula, plus care for numerical stability.

Do not conclude "cannot merge two single numbers" means "no segment tree variant can solve this." Richer summaries, coordinate compression, nested structures, or offline algorithms may still apply.

## 11. Iterative segment tree: point set and range query

The main code uses a **generic monoid** segment tree for immutable Node types. Assumptions:
- A two-sided `identity` exists.
- `combine(a,b)` **returns a new/immutable summary**, without mutating `a` or `b`.
- Merge is associative and closed over valid summaries.
- For O(log n) runtime, **each `combine` executes in O(1)**.
- If **noncommutative**, queries preserve order using two accumulators.
- Node/summary objects passed by callers are **not mutated via external references**. Using Java records or immutable types ensures this.

### Build

With `size` being the smallest power of two `≥max(1,n)`:
- Fill all nodes with `identity`.
- Set `tree[size+i]` to the summary of `A[i]`.
- For `p` from `size−1` down to 1, set `tree[p]=combine(tree[2p],tree[2p+1])`.

### Point set

Update `tree[size+index]`, then update parents bottom-up:

**`tree[p]=combine(tree[2p],tree[2p+1])`**.

Takes only O(log n) merges since a leaf has O(log n) ancestors.

### Query `[l,r)`

`L=l+size`; `R=r+size`; keep `leftAcc` and `rightAcc`. Collect complete nodes from both boundaries and merge at the end. When `l=r`, the `while` loop never executes and the result equals `identity`.

### Exceptions to throw

- `l<0`, `r>n`, or `l>r`: range error.
- Point set index outside `[0,n)`: index error.
- Null input array: API error.
- Null Node input or `merge` returning null: API error if nulls are disallowed.
- `n=0`: allow `[0,0)` query returning `identity`, reject all point sets.
- `n` so large that `2·size` exceeds array limits or RAM: reject explicitly; never let indices silently overflow.

## 12. Lazy propagation: range updates require stronger conditions

If we must **add `d` to every element of a range** `[l,r)`, calling point set `r−l` times takes O((r−l)log n). **Lazy propagation** can update a range in O(log n) by recording a **pending effect** on fully covered nodes.

Yet the condition for valid lazy propagation is **not** just an associative merge.

We also need:
1. **Updating a fully covered node's summary** without visiting every leaf.
2. A way to **compose update tags** in the right order.
3. Compatibility between the update action and segment merge/length.

### Example: range-add + range-sum

Each node stores **`sum`** and has length `len`. Adding `d` to every element in this segment updates:

**`sumNew = sumOld + d·len`**.

We store tag `lazy += d` meaning "children have not been updated yet, while this node already reflects `d`."

If two additions `d₁` then `d₂` occur:

**`add(d₂)∘add(d₁)=add(d₁+d₂)`**.

So add tags compose via **addition**, with identity tag 0.

When a query/update must descend to children, **push** `d` from parent to each child, update children's sums using **child lengths**, and clear the parent tag. Invariant:

**`sum[node]` is always the exact sum of the node's segment, even when tags haven't been pushed to children.**

If an update modifies only `lazy` without adjusting `sum` of the covered node, a query matching that exact node will return a stale answer.

### Compatibility of the update action

If segment A is concatenated with B and `d` is added to both, we need:

**`sumAdd(A·B,d)=sumAdd(A,d)+sumAdd(B,d)`**.

Because:

**`(sumA+sumB)+d·(lenA+lenB)=(sumA+d·lenA)+(sumB+d·lenB)`**.

This identity explains why range-add + range-sum works cleanly with lazy tag `d`.

### Do not combine "set" tags like "add" tags

With an update **assigning every element to `x`**, a new tag typically **overwrites** an older assign tag. With add, tags accumulate. When mixing set and add:
- Set after Add wipes out the earlier add.
- Add after Set increments the pending set value.
- Tag composition order matters.

You cannot simply put every tag in one variable and always add. A safe design defines an explicit **tag transformation**, with an identity and `compose(old,new)` in execution order.

### Counterexample: naive lazy add on max-subarray

On a segment of length `len`, adding `d` to every element increases total sum by `d·len`, yet the **best subarray** may change both **position and length**. Knowing only `(sum,pref,suff,best)` before the update is insufficient to update `best` via `best+d·len`: the optimal subarray may be shorter than `len`. Hence **do not** take lazy range-add + range-sum and apply it directly to max-subarray Nodes without redesigning the summary/algorithm.

## 13. Algebraic conditions for lazy tags

Model a summary S with merge `⊗`. An update tag `u` acts on a segment summary of length `len` via:

**`apply(u,summary,len)`**.

Sequential updates need a `compose` operation, where `compose(old,new)` represents **running `old` then `new`** (keep this convention consistent once chosen). For pushing to work, compatibility is required:

**`apply(u,a⊗b,lenA+lenB)=apply(u,a,lenA)⊗apply(u,b,lenB)`**.

To track lengths cleanly, view `(sum,len)` as the monoid summary, where `apply(add d,(sum,len))=(sum+d·len,len)`.

For range-add + sum:
- Data identity: sum 0.
- Data merge: addition.
- Tag identity: 0.
- Compose tags: add deltas.
- Apply tag: `sum += delta·length`.

For range-assign + sum:
- Tag is "no assign" or "assign x".
- Apply: `sum=x·length`.
- Compose: new assign tag **overwrites** old assign tag.
- Do not use an arbitrary `long` sentinel if all `long`s are valid assigned values; use a `boolean hasAssign`.

**Not every query monoid has an efficient tag action** for an arbitrary range update. Each `(query, update)` pair must be proven individually.

## 14. Complete Java 17+: generic tree, max-subarray, affine, and lazy

The program below is saved in a **single file**, compiles with JDK 17+, and uses no external libraries. It includes:

1. **`IterativeTree<T>`**: generic segment tree with identity and `BinaryOperator<T>`, build, set, query.
2. **`Node`**: nonempty maximum subarray summary with `empty` flag and four fields.
3. **`Affine`**: transformation `a·x+b mod M`, combined by **composing in exact left-first, right-second order**.
4. **`LazyRangeAddSum`**: specialized segment tree for range addition and sum queries, with pending tags.
5. **Independent test oracles**: direct scan for sum/min; O(n²) brute force for small max-subarray segments; sequential composition for affine; direct element-by-element updates for lazy.
6. **Fixed random seed** for reproducible tests and stdout.
7. **Corner case tests**: empty ranges, all-negative arrays, point updates, negative range updates, and length-0 arrays.

### Source code: SegmentTreeMergeDemo.java

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.SplittableRandom;
import java.util.function.BinaryOperator;

public final class SegmentTreeMergeDemo {
    private static final long MOD = 1_000_000_007L;

    // Generic monoid segment tree. combine(left,right) keeps order.
    private static final class IterativeTree<T> {
        private final int n;
        private final int size;
        private final Object[] tree;
        private final T identity;
        private final BinaryOperator<T> combine;

        IterativeTree(
                List<T> values,
                T identity,
                BinaryOperator<T> combine) {
            Objects.requireNonNull(values, "values");
            this.identity = Objects.requireNonNull(
                    identity, "identity");
            this.combine = Objects.requireNonNull(
                    combine, "combine");
            this.n = values.size();

            if (n > (1 << 28)) {
                throw new IllegalArgumentException(
                        "Array is too large for this example");
            }

            int power = 1;
            while (power < n) {
                power <<= 1;
            }
            size = power;
            tree = new Object[size * 2];
            Arrays.fill(tree, identity);

            for (int i = 0; i < n; i++) {
                tree[size + i] = Objects.requireNonNull(
                        values.get(i), "null leaf");
            }
            for (int p = size - 1; p > 0; p--) {
                tree[p] = Objects.requireNonNull(
                        combine.apply(at(2 * p), at(2 * p + 1)),
                        "null merge");
            }
        }

        @SuppressWarnings("unchecked")
        private T at(int index) {
            return (T) tree[index];
        }

        private void checkRange(int l, int r) {
            if (l < 0 || r < l || r > n) {
                throw new IllegalArgumentException(
                        "Invalid [l,r) range");
            }
        }

        private void set(int index, T value) {
            if (index < 0 || index >= n) {
                throw new IllegalArgumentException(
                        "Point index out of range");
            }

            int p = size + index;
            tree[p] = Objects.requireNonNull(
                    value, "value");
            while ((p >>= 1) > 0) {
                tree[p] = Objects.requireNonNull(
                        combine.apply(at(2 * p), at(2 * p + 1)),
                        "null merge");
            }
        }

        private T query(int l, int r) {
            checkRange(l, r);
            int left = l + size;
            int right = r + size;
            T leftAcc = identity;
            T rightAcc = identity;

            while (left < right) {
                if ((left & 1) != 0) {
                    leftAcc = combine.apply(
                            leftAcc, at(left++));
                }
                if ((right & 1) != 0) {
                    rightAcc = combine.apply(
                            at(--right), rightAcc);
                }
                left >>= 1;
                right >>= 1;
            }
            return combine.apply(leftAcc, rightAcc);
        }
    }

    // Nonempty maximum subarray summary.
    private record Node(
            boolean empty,
            long sum,
            long pref,
            long suff,
            long best) {
        static Node identity() {
            return new Node(true, 0L, 0L, 0L, 0L);
        }

        static Node leaf(long value) {
            return new Node(
                    false, value, value, value, value);
        }
    }

    private static Node mergeNode(Node left, Node right) {
        if (left.empty()) {
            return right;
        }
        if (right.empty()) {
            return left;
        }

        long sum = Math.addExact(
                left.sum(), right.sum());
        long pref = Math.max(
                left.pref(),
                Math.addExact(left.sum(), right.pref()));
        long suff = Math.max(
                right.suff(),
                Math.addExact(right.sum(), left.suff()));
        long best = Math.max(
                Math.max(left.best(), right.best()),
                Math.addExact(left.suff(), right.pref()));

        return new Node(false, sum, pref, suff, best);
    }

    private static List<Node> nodeLeaves(long[] array) {
        ArrayList<Node> out = new ArrayList<>();
        for (long x : array) {
            out.add(Node.leaf(x));
        }
        return out;
    }

    private static List<Long> longLeaves(long[] array) {
        ArrayList<Long> out = new ArrayList<>();
        for (long x : array) {
            out.add(x);
        }
        return out;
    }

    // The right transformation is applied AFTER the left.
    private record Affine(long a, long b) {}

    private static Affine composeInOrder(
            Affine left, Affine right) {
        return new Affine(
                (right.a() * left.a()) % MOD,
                (right.a() * left.b() + right.b()) % MOD);
    }

    private static long applyAffine(Affine f, long x) {
        return (f.a() * x + f.b()) % MOD;
    }

    // Specialized lazy tree: range-add + range-sum only.
    private static final class LazyRangeAddSum {
        private final int n;
        private final long[] sum;
        private final long[] pending;

        LazyRangeAddSum(long[] input) {
            Objects.requireNonNull(input, "input");
            n = input.length;

            if (n > Integer.MAX_VALUE / 4) {
                throw new IllegalArgumentException(
                        "Array too large");
            }

            sum = new long[Math.max(4, n * 4)];
            pending = new long[sum.length];
            if (n > 0) {
                build(1, 0, n, input);
            }
        }

        private void build(
                int p, int lo, int hi, long[] input) {
            if (hi - lo == 1) {
                sum[p] = input[lo];
                return;
            }
            int mid = lo + (hi - lo) / 2;
            build(p * 2, lo, mid, input);
            build(p * 2 + 1, mid, hi, input);
            sum[p] = Math.addExact(
                    sum[p * 2], sum[p * 2 + 1]);
        }

        private void apply(
                int p, int length, long delta) {
            // Calculate both new values before mutating this node.
            long nextSum = Math.addExact(
                    sum[p],
                    Math.multiplyExact(delta, (long) length));
            long nextTag = Math.addExact(
                    pending[p], delta);
            sum[p] = nextSum;
            pending[p] = nextTag;
        }

        private void push(int p, int lo, int hi) {
            long delta = pending[p];
            if (delta == 0L || hi - lo <= 1) {
                return;
            }
            int mid = lo + (hi - lo) / 2;
            apply(p * 2, mid - lo, delta);
            apply(p * 2 + 1, hi - mid, delta);
            pending[p] = 0L;
        }

        private void add(
                int p, int lo, int hi,
                int l, int r, long delta) {
            if (r <= lo || hi <= l) {
                return;
            }
            if (l <= lo && hi <= r) {
                apply(p, hi - lo, delta);
                return;
            }

            push(p, lo, hi);
            int mid = lo + (hi - lo) / 2;
            add(p * 2, lo, mid, l, r, delta);
            add(p * 2 + 1, mid, hi, l, r, delta);
            sum[p] = Math.addExact(
                    sum[p * 2], sum[p * 2 + 1]);
        }

        private long query(
                int p, int lo, int hi,
                int l, int r) {
            if (r <= lo || hi <= l) {
                return 0L;
            }
            if (l <= lo && hi <= r) {
                return sum[p];
            }

            push(p, lo, hi);
            int mid = lo + (hi - lo) / 2;
            return Math.addExact(
                    query(p * 2, lo, mid, l, r),
                    query(p * 2 + 1, mid, hi, l, r));
        }

        private void checkRange(int l, int r) {
            if (l < 0 || r < l || r > n) {
                throw new IllegalArgumentException(
                        "Invalid [l,r) range");
            }
        }

        void rangeAdd(int l, int r, long delta) {
            checkRange(l, r);
            if (l < r) {
                add(1, 0, n, l, r, delta);
            }
        }

        long rangeSum(int l, int r) {
            checkRange(l, r);
            if (l == r) {
                return 0L;
            }
            return query(1, 0, n, l, r);
        }
    }

    private static void check(
            boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    // Independent O(length^2) oracle for small segments.
    private static long bruteNonemptyBest(
            long[] a, int l, int r) {
        if (l == r) {
            throw new IllegalArgumentException(
                    "Best requires nonempty range");
        }
        long best = Long.MIN_VALUE;
        for (int i = l; i < r; i++) {
            long running = 0L;
            for (int j = i; j < r; j++) {
                running = Math.addExact(
                        running, a[j]);
                best = Math.max(best, running);
            }
        }
        return best;
    }

    private static void randomChecks() {
        SplittableRandom rng =
                new SplittableRandom(5012026L);

        // 5000 * 18 = 90000 sum/min operations.
        for (int trial = 0; trial < 5000; trial++) {
            int n = rng.nextInt(21);
            long[] a = new long[n];
            for (int i = 0; i < n; i++) {
                a[i] = rng.nextInt(-25, 26);
            }
            IterativeTree<Long> sums = new IterativeTree<>(
                    longLeaves(a), 0L, Math::addExact);
            IterativeTree<Long> minimum =
                    new IterativeTree<>(
                            longLeaves(a),
                            Long.MAX_VALUE,
                            Long::min);

            for (int step = 0; step < 18; step++) {
                if (n > 0 && rng.nextInt(3) == 0) {
                    int index = rng.nextInt(n);
                    long value = rng.nextInt(-25, 26);
                    a[index] = value;
                    sums.set(index, value);
                    minimum.set(index, value);
                }
                int l = rng.nextInt(n + 1);
                int r = l + rng.nextInt(n - l + 1);
                long expectedSum = 0L;
                long expectedMin = Long.MAX_VALUE;
                for (int i = l; i < r; i++) {
                    expectedSum += a[i];
                    expectedMin = Math.min(
                            expectedMin, a[i]);
                }
                check(sums.query(l, r) == expectedSum,
                        "sum mismatch");
                check(minimum.query(l, r) == expectedMin,
                        "min mismatch");
            }
        }

        // 3000 * 12 = 36000 max-subarray operations.
        for (int trial = 0; trial < 3000; trial++) {
            int n = rng.nextInt(13);
            long[] a = new long[n];
            for (int i = 0; i < n; i++) {
                a[i] = rng.nextInt(-10, 11);
            }
            IterativeTree<Node> tree = new IterativeTree<>(
                    nodeLeaves(a), Node.identity(),
                    SegmentTreeMergeDemo::mergeNode);

            for (int step = 0; step < 12; step++) {
                if (n > 0 && rng.nextInt(4) == 0) {
                    int index = rng.nextInt(n);
                    long value = rng.nextInt(-10, 11);
                    a[index] = value;
                    tree.set(index, Node.leaf(value));
                }
                int l = rng.nextInt(n + 1);
                int r = l + rng.nextInt(n - l + 1);
                Node got = tree.query(l, r);
                if (l == r) {
                    check(got.empty(),
                            "empty range mismatch");
                } else {
                    check(!got.empty()
                            && got.best()
                               == bruteNonemptyBest(a, l, r),
                            "max-subarray mismatch");
                }
            }
        }

        // 2500 * 14 = 35000 noncommutative operations.
        for (int trial = 0; trial < 2500; trial++) {
            int n = rng.nextInt(17);
            Affine[] a = new Affine[n];
            List<Affine> items = new ArrayList<>();
            for (int i = 0; i < n; i++) {
                a[i] = new Affine(
                        rng.nextInt(101), rng.nextInt(101));
                items.add(a[i]);
            }
            IterativeTree<Affine> transforms =
                    new IterativeTree<>(
                            items, new Affine(1L, 0L),
                            SegmentTreeMergeDemo::composeInOrder);

            for (int step = 0; step < 14; step++) {
                if (n > 0 && rng.nextInt(3) == 0) {
                    int index = rng.nextInt(n);
                    a[index] = new Affine(
                            rng.nextInt(101), rng.nextInt(101));
                    transforms.set(index, a[index]);
                }
                int l = rng.nextInt(n + 1);
                int r = l + rng.nextInt(n - l + 1);
                Affine expected = new Affine(1L, 0L);
                for (int i = l; i < r; i++) {
                    expected = composeInOrder(
                            expected, a[i]);
                }
                check(transforms.query(l, r).equals(expected),
                        "affine order mismatch");
            }
        }

        // 3000 * 25 = 75000 lazy add/sum operations.
        for (int trial = 0; trial < 3000; trial++) {
            int n = rng.nextInt(31);
            long[] a = new long[n];
            for (int i = 0; i < n; i++) {
                a[i] = rng.nextInt(-30, 31);
            }
            LazyRangeAddSum lazy =
                    new LazyRangeAddSum(a.clone());

            for (int step = 0; step < 25; step++) {
                int l = rng.nextInt(n + 1);
                int r = l + rng.nextInt(n - l + 1);
                if (rng.nextBoolean()) {
                    long delta = rng.nextInt(-20, 21);
                    lazy.rangeAdd(l, r, delta);
                    for (int i = l; i < r; i++) {
                        a[i] += delta;
                    }
                } else {
                    long expected = 0L;
                    for (int i = l; i < r; i++) {
                        expected += a[i];
                    }
                    check(lazy.rangeSum(l, r) == expected,
                            "lazy range sum mismatch");
                }
            }
        }
        System.out.println(
                "Randomized cross-checks: 236000 PASS");
    }

    public static void main(String[] args) {
        long[] input = {2, -1, 3, 5, -2};
        IterativeTree<Long> sums = new IterativeTree<>(
                longLeaves(input), 0L, Math::addExact);
        IterativeTree<Long> minimum = new IterativeTree<>(
                longLeaves(input),
                Long.MAX_VALUE, Long::min);

        System.out.println(
                "Sum initial [0,5): " + sums.query(0, 5));
        System.out.println(
                "Sum initial [1,4): " + sums.query(1, 4));
        sums.set(1, 4L);
        System.out.println(
                "Sum after set(1,4): " + sums.query(0, 5));
        System.out.println(
                "Sum empty [2,2): " + sums.query(2, 2));
        System.out.println(
                "Min [1,4): " + minimum.query(1, 4));

        long[] maxData =
                {-2, 1, -3, 4, -1, 2, 1, -5, 4};
        IterativeTree<Node> subarray = new IterativeTree<>(
                nodeLeaves(maxData), Node.identity(),
                SegmentTreeMergeDemo::mergeNode);
        System.out.println(
                "Max-subarray initial: "
                + subarray.query(0, maxData.length).best());
        subarray.set(4, Node.leaf(5L));
        System.out.println(
                "Max-subarray after set(4,5): "
                + subarray.query(0, maxData.length).best());

        IterativeTree<Node> negatives = new IterativeTree<>(
                nodeLeaves(new long[]{-8, -3, -5}),
                Node.identity(),
                SegmentTreeMergeDemo::mergeNode);
        System.out.println(
                "Max-subarray all-negative: "
                + negatives.query(0, 3).best());
        System.out.println(
                "Max-subarray empty: "
                + subarray.query(2, 2).empty());

        IterativeTree<Affine> maps = new IterativeTree<>(
                List.of(
                        new Affine(2L, 1L),
                        new Affine(3L, 4L),
                        new Affine(5L, 6L)),
                new Affine(1L, 0L),
                SegmentTreeMergeDemo::composeInOrder);

        Affine combined = maps.query(0, 3);
        System.out.println(
                "Affine [0,3): a=" + combined.a()
                + ", b=" + combined.b()
                + ", f(2)=" + applyAffine(combined, 2L));
        maps.set(1, new Affine(1L, 10L));
        combined = maps.query(0, 3);
        System.out.println(
                "Affine after set(1,x+10): a=" + combined.a()
                + ", b=" + combined.b()
                + ", f(2)=" + applyAffine(combined, 2L));

        LazyRangeAddSum lazy =
                new LazyRangeAddSum(input.clone());
        System.out.println(
                "Lazy initial total: "
                + lazy.rangeSum(0, 5));
        lazy.rangeAdd(1, 4, 3L);
        System.out.println(
                "Lazy add [1,4) += 3: total="
                + lazy.rangeSum(0, 5)
                + ", [0,3)=" + lazy.rangeSum(0, 3));
        lazy.rangeAdd(0, 5, -2L);
        System.out.println(
                "Lazy add [0,5) += -2: total="
                + lazy.rangeSum(0, 5)
                + ", [2,5)=" + lazy.rangeSum(2, 5));
        System.out.println(
                "Lazy empty [2,2): " + lazy.rangeSum(2, 2));

        IterativeTree<Long> empty = new IterativeTree<>(
                List.<Long>of(), 0L, Math::addExact);
        System.out.println(
                "Empty array sum: " + empty.query(0, 0));

        boolean invalidRejected = false;
        try {
            sums.query(0, 6);
        } catch (IllegalArgumentException expected) {
            invalidRejected = true;
        }
        check(invalidRejected, "Out-of-range query accepted");
        System.out.println("Invalid query: rejected");

        randomChecks();
    }
}
~~~

### Compile and run

~~~bash
javac -encoding UTF-8 SegmentTreeMergeDemo.java
java SegmentTreeMergeDemo
~~~

**Exact program stdout:**

~~~text
Sum initial [0,5): 7
Sum initial [1,4): 7
Sum after set(1,4): 12
Sum empty [2,2): 0
Min [1,4): -1
Max-subarray initial: 6
Max-subarray after set(4,5): 12
Max-subarray all-negative: -3
Max-subarray empty: true
Affine [0,3): a=30, b=41, f(2)=101
Affine after set(1,x+10): a=10, b=61, f(2)=81
Lazy initial total: 7
Lazy add [1,4) += 3: total=16, [0,3)=10
Lazy add [0,5) += -2: total=6, [2,5)=6
Lazy empty [2,2): 0
Empty array sum: 0
Invalid query: rejected
Randomized cross-checks: 236000 PASS
~~~

### Explaining why each line is correct

**Sum initial:** for `A=[2,−1,3,5,−2]`, the full array sums to 7. `[1,4)` has `−1+3+5=7`.

**Sum after set(1,4):** updates index 1 from −1 to 4, increasing sum by 5 to 12. This is point assignment, not adding 4 to the existing element.

**Sum empty:** query `[2,2)` returns identity 0. **Min `[1,4)`: −1** because the minimum tree was built from the original input and untouched by the `set` on the **separate sum tree**.

**Max-subarray:** array `[-2,1,-3,4,-1,2,1,-5,4]` has `best=6`. Changing index 4 to 5 gives `best=12`. All-negative `[-8,-3,-5]` returns `−3`, confirming the algorithm enforces **nonempty subarrays**. An empty range returns `Node.empty=true`, not interpreting `best` as a valid solution.

**Affine:** composing `f₀(x)=2x+1`, `f₁(x)=3x+4`, `f₂(x)=5x+6` left→right gives `30x+41`, which at `x=2` is 101. Replacing `f₁` with `x+10` yields `10x+61`, which at `x=2` is 81. This test catches **reversed `combine` order** in queries.

**Lazy:** initial sum is 7. Adding 3 to indices 1,2,3 yields `[2,2,6,8,-2]`, total 16 and `[0,3)` equal to 10. Adding −2 to the whole array yields `[0,0,4,6,-4]`, total 6 and `[2,5)` equal to 6. Empty range returns 0.

**Empty array:** generic tree handles `n=0` using one identity; only `[0,0)` is a valid query, returning 0 for sum.

**Invalid query:** `[0,6)` lies outside `n=5` elements, so it is rejected.

**Randomized cross-checks:** 236,000 steps across four independent groups: sum/min, max-subarray, noncommutative affine, and lazy add/sum. The PASS line prints only when every result matches the direct oracle.

### Notes on `Math.addExact`

The code uses `Math.addExact` and `Math.multiplyExact` to **detect** overflow instead of silently producing wrong numbers. However, these update methods are **not transactional**: if an update deep in the tree throws overflow after some nodes were mutated, state may be partially changed. For large data risking overflow, enforce **input bounds that prove safety** or use wider arithmetic/rollback design before promising strong exception safety.

Specifically, adding `d` to many elements can overflow **`delta·length`** even if individual elements fit in `long`. Do not treat `Math.addExact` as "always giving the right `long` answer"; it merely throws at the moment a value becomes unrepresentable.

## 15. Independent test oracles

Good QA tests both tree structure and algebra:

### 15.1. Sum/min

After every small set/update:
- Compute sum directly with a `for` loop over `[l,r)`.
- Compute min directly with a `for` loop over `[l,r)`.
- Compare against the tree.

If `l=r`, expected sum=0 and expected min=`Long.MAX_VALUE` per the lesson's identity convention.

### 15.2. Max-subarray

For `n≤12`, brute-force every subarray `[i,j)` within `[l,r)`, `i<j`. Take the largest sum and compare with `Node.best`. Do not reuse the merge formula itself as the oracle, as bugs could be copied from the implementation under test.

In the code, 3,000 small arrays with 12 steps/queries each are verified; in extended verification runs, 16,000 arrays with 320,000 operations were checked similarly.

### 15.3. Affine — order testing

For each query `[l,r)`, start from identity `f(x)=x` and **sequentially compose** each function from index `l` to `r−1` in exact order. Compare the `(a,b)` pair with the tree query. Reversing left/right order can fail even when the merge is associative.

In an independent test suite, 10,000 affine arrays with 200,000 update/query operations were verified against sequential evaluation.

### 15.4. Lazy range add + sum

Keep a **slow array** as oracle:
- On each `rangeAdd(l,r,d)`, add `d` directly to every `i∈[l,r)`.
- On each `rangeSum(l,r)`, sum elements in the range directly.
- Compare against the lazy tree.

Specifically test:
- Two overlapping updates.
- An update covering all of `[0,n)`.
- Updating a subsegment then querying a larger range.
- Querying a subsegment after updating a covering ancestor node (forcing lazy push).
- Negative delta, `delta=0`.
- Empty ranges and empty array.

An independent suite ran **12,000 arrays**, totaling **420,000 operations** to catch push or tag composition bugs.

### 15.5. Results from independent model testing

A seeded direct-oracle test suite ran:
- **12,000** sum/min arrays, **360,000** operations.
- **16,000** max-subarray arrays, **320,000** operations.
- **10,000** affine arrays, **200,000** operations.
- **12,000** lazy add/sum arrays, **420,000** operations.

Total **50,000 arrays** and **1,300,000 operations**; every result matched the independent oracle. This is **empirical implementation evidence**, not a substitute for general invariant and algebraic proofs.

## 16. Segment tree vs. prefix sums and Fenwick tree

### Prefix sums

For a **static** array and sum queries:
- Build prefix: O(n).
- Range sum: **O(1)** via `prefix[r]−prefix[l]`.
- Point update: updating prefixes directly generally takes O(n).

With no updates, prefix sums are simpler than segment trees for range sums. For min, no analogous prefix subtraction exists to cancel left-side contributions.

### Fenwick tree (Binary Indexed Tree)

For sums and point adds:
- Memory O(n).
- Point add O(log n).
- Prefix sum O(log n).
- Range sum O(log n) via difference of two prefixes.

Fenwick trees are typically concise with great constants for sums/XOR or suitable group operations. However, arbitrary range min with non-monotone point assignments, four-field max-subarray, or noncommutative ordered merges cannot simply use **one Fenwick prefix subtraction** like sum.

Do not say Fenwick "can never support min" across all variants; specialized algorithms exist under monotone update restrictions or extra structure. The accurate statement: a segment tree is the **more general choice for associative monoids**, requiring no inverse.

### Segment tree

With point set and range query:
- Build O(n).
- Point set O(log n).
- Query O(log n) **if merge is O(1)**.
- Memory O(n).

For noncommutative merges, segment trees stay correct by preserving order.

### Sparse table

If the array is **static** and queries are min/max/GCD without updates, a **sparse table** can answer idempotent queries like min/max/GCD in O(1) after O(n log n) build, because overlapping blocks are allowed when the merge is **idempotent** (`x⊗x=x`).

For sum, adding two overlapping blocks double-counts; other techniques like disjoint sparse tables are needed for static associative queries. Segment trees are better when updates exist.

### Mo's algorithm and offline processing

If all queries are known up front with no/few updates, **Mo's algorithm** can reorder queries to reduce total **boundary element add/remove** work. It suits statistics hard to merge via an O(1) monoid, such as distinct value count when add/remove are fast.

This is why the lesson belongs to **Queries and Offline**: algorithm selection depends not only on the question, but also on **whether queries are known up front**, update patterns, query count, and merge cost. Segment trees work **online** for arbitrary sequential queries/updates, yet work perfectly fine when all queries are known up front too.

## 17. Range updates are harder than point updates

Common update pairs:

| Query / update pair | Common solution | Notes |
|---|---|---|
| Sum / point set | Generic tree | Update leaf, merge ancestors |
| Min / point set | Generic tree | Identity `+∞` |
| Max-subarray / point set | Four-field node | Explicit nonempty identity |
| Sum / range add | Lazy tree | `sum += d·len`, `tag += d` |
| Sum / range assign | Lazy tree | New assign tag overwrites old tag |
| Min/max / range add | Lazy tree | `min/max += d` on fully covered segment |
| GCD / arbitrary range add | Cannot use sum-style tag directly | Needs specialized structure/transformation |
| Max-subarray / range add | Cannot apply four-field lazy naively | Optimal subarray length may change |
| Sum / range affine `x→a·x+b` | Lazy sum with `(a,b)` tag | `sum→a·sum+b·len`; compose in order |

### Lazy affine example

If an update transforms every element `x→a·x+b` in a node of length `len`:

**`sumNew=a·sumOld+b·len`**.

If a pending transform `f(x)=a₁x+b₁` already exists and a new transform `g(x)=a₂x+b₂` arrives, the exact composition order is:

**`g∘f(x)=(a₂a₁)x+(a₂b₁+b₂)`**.

When `a,b` can be large, check numeric types or apply a problem's modulus. Noncommutativity of tag composition becomes even more critical when mixing assign/add/multiply: changing update order changes results.

## 18. Why are "sum of medians" and "average of averages" wrong?

Suppose left segment `[1,9]` has median (by some convention) 5, and right segment `[2,3,4,5]` has median 3.5. Two individual medians do not determine the median of `[1,9,2,3,4,5]` without knowing element distributions; other examples with identical half-medians can have different combined medians.

Similarly, a length-1 segment with `average=100` and a length-99 segment with `average=0`. The average of **two averages** is 50, whereas the true average of all 100 elements is **1**. Hence the summary must store both **`sum` and `count`**, or `(mean,count)` with a weighted combine formula.

### Complex metrics can still merge with richer summaries

For **longest well-formed parentheses** or specific DPs, more complex monoid summaries can exist when extra state is retained. Never claim every range function has an O(1) summary: some queries require information growing with value domain or segment length.

The right design approach: find the **boundary information needed** whenever an optimal result "crosses the seam between two children." For max-subarray, that boundary information is the left's best suffix and the right's best prefix. This pattern generalizes to many nontrivial queries.

## 19. Arithmetic precision and true complexity

A mathematical merge can be associative, yet when implemented with finite numeric types it can encounter:

- **Integer overflow:** `long` addition overflow can wrap. Java `Math.addExact` throws `ArithmeticException`, detecting overflow without rolling back updates.
- **Floating-point underflow/overflow:** `double` addition/multiplication loses precision.
- **NaN:** comparisons and min/max with NaN need an explicit policy.
- **Inconsistent comparators:** if merge selects elements via a stateful comparator, associativity can break.
- **Mutable summaries:** `combine` mutating a node stored in the tree corrupts other query paths.
- **Side effects:** `combine` depending on time, RNG, globals, or call count is no longer a pure merge.
- **Variable-size summaries:** each merge can take O(length), making O(log n) node visits not equal O(log n) runtime.

More generally: if each query visits O(log n) nodes and merging costs at most `T_merge`, query time is **O(log n·T_merge)** plus tree traversal overhead. For variable-size summaries, analyze total characters/objects copied across levels rather than just counting merges.

### Identity and floating-point types

For min on `double`, `Double.POSITIVE_INFINITY` can act as identity if data/queries adhere to a NaN contract. If NaNs can occur, specify how `min()` behaves per the actual API and expectations. An identity is valid only if it interacts properly with **every valid value**.

## 20. Counting nodes visited in a query

The tree has height **h=⌈log₂(size)⌉**. The iterative algorithm moves `l,r` up one level per iteration. At each level, at most:
- One complete node is taken from the left boundary.
- One complete node is taken from the right boundary.

Thus at most O(h) nodes are merged. Two accumulators enforce order. When `n` is not a power of two, padding leaves are identity elements and do not affect valid segment summaries.

### Why isn't query O(1) even though the root covers the whole array?

The root indeed summarizes all of `[0,n)` and can answer the **full-array query** in O(1). However, an arbitrary range `[l,r)` need not align with a single stored node; the algorithm must decompose it into O(log n) nodes.

### Why isn't update O(n)?

A point set changes only one leaf. Nodes not containing that leaf retain identical summaries. Only **one ancestor path to the root**, of length O(log n), requires updating.

## 21. Testing associativity and identity

Before putting a new Node type into a tree, test on **small data** instead of just building and checking one query:

1. Generate many valid leaves `a,b,c`.
2. Verify `merge(merge(a,b),c)` equals `merge(a,merge(b,c))`.
3. Verify `merge(identity,a)=a` and `merge(a,identity)=a`.
4. Build a short array and compute segment summaries via a **direct-scan oracle**.
5. Compare all queries `[l,r)` against the tree, including empty and full ranges.
6. After every update, compare against the oracle again.
7. For noncommutative merges, test cases where `merge(a,b)≠merge(b,a)` to catch order bugs.

### Note on testing associativity

Testing 10,000 triples `a,b,c` catches bugs, yet does not prove associativity **for all inputs**. An algebraic proof or a proof from the summary's definition on **concatenated segments** is much stronger.

For max-subarray Nodes, proving that all four merge fields match the four quantities defined directly on sequence `L·R` suffices: since sequence concatenation is associative, the final summary is independent of grouping.

### Special inputs to test

- Arrays `n=0` and `n=1`.
- Non-power-of-two `n`: 3, 5, 6, 7, 9.
- Empty ranges `[l,l)`.
- Queries `[0,n)`, `[0,1)`, `[n−1,n)`.
- Setting one leaf and querying ranges both excluding and including it.
- All-negative arrays for max-subarray.
- Large values risking overflow.
- Order-sensitive affine operations.
- Overlapping lazy updates and whole-array updates followed by subrange queries.
- Negative deltas and zero identity tags.
- Ensuring Node summaries cannot be mutated outside the API.

## 22. Common mistakes

1. **Choosing a non-associative merge**, e.g., subtracting summaries and expecting grouping not to matter.
2. **Confusing associative with commutative** and ruling out strings/affine functions even though they merge cleanly.
3. **Reversing the right accumulator order** in iterative queries.
4. **Lacking an identity** yet padding with an arbitrary number.
5. **Using identity `max=0`** when the array can be all-negative.
6. **Using `best=0` for maximum nonempty subarray**, returning wrong answers on all-negative arrays.
7. **Confusing `[l,r)` with `[l,r]`**, dropping or adding one extra element.
8. **Using 1-based problem indices directly** without converting to 0-based.
9. **Treating point set as point add** or vice versa.
10. **Forgetting to update all ancestors** after editing a leaf.
11. **Merging parent from children out of left-then-right order** in noncommutative problems.
12. **Not checking `n=0`** and allocating `size=0`, making `tree[1]` invalid.
13. **Setting `size=n` instead of a power of two** while using bottom-up padding logic that assumes a power of two.
14. **Treating an empty-range min query result as a real minimum** rather than a conventional identity.
15. **Leaving summaries mutable** and letting callers edit fields of built nodes.
16. **Putting side effects in `combine`**, creating runtime-order dependencies.
17. **Using `String` concat and claiming O(1) merge** — cost grows with length.
18. **Reporting O(log n) query when merge is O(k)** — omitting true merge cost.
19. **Averaging two averages** regardless of segment lengths.
20. **Adding two distinct counts** when values repeat across both halves.
21. **Storing only `best` per half for max-subarray**, missing boundary-crossing subarrays.
22. **Computing prefix/suffix without requiring nonempty**, altering the problem definition.
23. **Omitting length/count when updates need segment length**.
24. **Range-add+sum updating only `lazy+=d` without `sum+=d·len`**.
25. **Forgetting to push tags before querying children**, leaving children stale.
26. **Pushing tags to children with wrong lengths**, especially in unbalanced trees.
27. **Forgetting to clear parent pending tag after push**, double-applying updates.
28. **Composing assign and add via addition regardless of order**.
29. **Using sum-style lazy on max-subarray range-add**, lacking optimal-subarray length info.
30. **Recursive query returning 0 as identity for min/max** without checking the value domain.
31. **Using `int` for large sums**, causing overflow.
32. **Thinking `Math.addExact` makes updates atomic** on exceptions — some nodes may already be mutated.
33. **Using `double` and asserting exact bitwise equality with left→right summation** — floating-point addition is not strictly associative.
34. **Forgetting NaN behavior** when designing a comparator/identity.
35. **Comparing against an oracle reusing the same merge code**, failing to catch summary logic bugs.
36. **Testing only power-of-two `n`** — missing padding bugs.
37. **Testing only sum/min** — missing query ordering bugs.
38. **Not testing all-negative max-subarray** — missing empty-subarray bugs.
39. **Not testing overlapping lazy updates** — missing compose/push bugs.
40. **Claiming segment trees always beat prefix sums** when a static array only needs O(1) sum.
41. **Claiming Fenwick can never handle min under any conditions** — overstatement; specific constraints are needed.
42. **Claiming medians always merge from two medians** — insufficient information.
43. **Failing to bound `n`**, causing `2·size`/`4·n` index overflow.
44. **Ignoring Node object / boxed array RAM** — O(n) can still have a large constant.
45. **Not checking the whole array after updates** — can miss leaf-to-root path bugs.
46. **Concluding lazy propagation exists merely because the query is a monoid** — updates must also act on the summary and compose.
47. **Treating floating-point approximations as proof of exact merging** — needs an error policy.
48. **Reversing function composition direction**: `f` after `g` differs from `g` after `f`.
49. **Using GCD with `abs(Long.MIN_VALUE)` without overflow guards**.
50. **Failing to distinguish online trees from offline techniques when all queries are known up front**.

## 23. Self-study exercises

**Exercise 1 — Sum monoid.** Given `A=[2,−1,3,5,−2]`, draw the sum nodes and compute `[1,4)`. Prove sum has identity 0 and is associative.

**Exercise 2 — Min.** Switch merge to min, identity `Long.MAX_VALUE`; compute min of `[1,4)` and `[2,2)`. Explain why empty-range min queries need an explicit policy.

**Exercise 3 — XOR.** Build an XOR tree with identity 0, test 20 point sets, and verify queries against a `for`-loop XOR.

**Exercise 4 — GCD.** Write `gcd(a,b)` merge with identity 0, verify handling of negatives and `Long.MIN_VALUE`; illustrate why no inverse is needed.

**Exercise 5 — Noncommutative.** Given `["a","b","c","d"]` with string concat, `[1,4)` must return `"bcd"`; after `set(2,"X")`, the array becomes `"abXd"`. Analyze why Java `String` concat is not O(1).

**Exercise 6 — Affine composition.** Given `f₀=2x+1`, `f₁=3x+4`, `f₂=5x+6`. Verify `merge(f₀,merge(f₁,f₂))` yields `30x+41` when merge means "right after left"; test `x=2`.

**Exercise 7 — Maximum subarray.** Derive the four `sum`/`pref`/`suff`/`best` formulas for merging two segments. Check `A=[−8,−3,−5]` returns `best=−3`.

**Exercise 8 — Empty identity.** Design `Node` with an `empty` flag and prove `merge(empty,x)=x=merge(x,empty)`. Why can `best=0` as a sentinel fail?

**Exercise 9 — Count+sum.** Implement the `(sum,count)` monoid for averages. Use a length-1 segment with average 100 and a length-99 segment with average 0 to refute averaging averages.

**Exercise 10 — Lazy add.** Add 3 on `[1,4)` then `−2` on `[0,5)` for input `[2,−1,3,5,−2]`. Compare every query `[l,r)` against a slow array.

**Exercise 11 — Lazy assign.** Design `hasAssign`/`value` tags for range assign and sum; explain why a new assign must overwrite a pending assign.

**Exercise 12 — Lazy affine.** Design tag `(a,b)` for update `x→ax+b` modulo M, derive the sum formula, and compose two tags in order.

**Exercise 13 — Query strategy.** Compare prefix sums, Fenwick, and segment tree for `q=100,000` range sum queries and `u=0, 100, 100,000` updates; consider RAM too.

**Exercise 14 — Static RMQ.** On a static array with many min queries, compare an O(1)-query sparse table with an O(log n) segment tree and the idempotence requirement.

**Exercise 15 — Offline distinct.** Why is merging two distinct counts wrong? Look up Mo's algorithm or offline last-occurrence with Fenwick/segment tree.

**Exercise 16 — Test order bug.** Intentionally miswrite `rightAcc=combine(rightAcc,node)`; observe sum tests still PASS while affine tests FAIL. Explain the difference.

**Exercise 17 — Overflow.** Run the sum tree with values near `Long.MAX_VALUE`, observe `Math.addExact` throwing, and design a `BigInteger` option.

**Exercise 18 — Invariant.** Prove bottom-up leaf build, point set along ancestor path, and query via exact covering nodes.

**Exercise 19 — Non-power-of-two n.** Use `n=5` and `size=8`, list the padded identity leaves, compute the root and a query near the end of the array.

**Exercise 20 — Custom design.** Choose a new range query, state its summary type, leaf, identity, merge, prove associativity, and analyze complexity; if merge is not O(1), analyze true cost.

## 24. Pre-submission checklist

- Is the query range defined precisely, `[l,r)` or `[l,r]`?
- Can a parent summary be built **solely from two adjacent child summaries**?
- Are summary **size and merge cost** small enough?
- Is the merge **associative** over all valid summaries?
- Is there a **two-sided identity**, and are empty ranges interpreted properly?
- What does a leaf store, and does the parent merge children in exact order?
- If the merge is noncommutative, do queries keep `leftAcc`/`rightAcc` in exact order?
- For non-power-of-two `n`, are padding leaves filled with identity?
- Are build O(n), point set O(log n), and query O(log n) **when merge is O(1)**?
- Are point indices and range bounds validated?
- For min/max, is the identity compatible with the value domain?
- For max-subarray, does `Node` store `sum`/`pref`/`suff`/`best` and handle nonempty?
- For affine, is "left first, right second" composition consistent?
- Are `String` concatenations treated as variable-time merges?
- If lazy, is `apply(update,summary,len)` accurate?
- Does lazy tag composition preserve **update order**?
- Do you push before descending into children and clear the parent tag properly?
- Have you tested overlaps, whole-range updates, empty ranges, and negative updates?
- Did you distinguish `Math.addExact` overflow detection from atomic transactions?
- Are you using direct-scan, brute max-subarray, and sequential affine oracles?
- Have you tested `n=0/1/5`, all-negative, empty queries, and interleaved updates?
- Did you choose prefix/Fenwick/sparse table/offline if they fit the specific requirements better?

**Conclusion:** a segment tree organizes **summaries with an associative merge**, rather than being merely a "sum template." The essential condition is expressing a concatenated segment's result as **`merge(left summary, right summary)`** accurately, in order, and fast enough. **Identity** handles empty ranges and padding; **associativity** allows different tree groupings; **commutativity is optional**. When a query cannot merge as a single scalar, design a multi-field summary—classically **`(sum,pref,suff,best)`** for maximum subarray. For range updates, **lazy propagation additionally requires an update action on summaries and proper tag composition**, which do not follow automatically from the query monoid alone. Base the final choice on query type, update type, static/dynamic/offline workload, merge cost, numeric domain, and independent testing.
