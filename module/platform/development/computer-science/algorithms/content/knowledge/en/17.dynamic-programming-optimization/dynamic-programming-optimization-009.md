# Li Chao Tree and the Query Domain of Lines

A **Li Chao tree** is a data structure for maintaining many linear functions of the form **`f(x)=a·x+b`** and quickly answering queries for the **minimum or maximum value at coordinate x**. Lines can be **inserted in arbitrary order**; queried points x need not be increasing or decreasing. This is an especially useful tool for **dynamic programming optimization** when a transition step can be transformed into an extremum over a set of lines.

In this lesson, we build a **minimum Li Chao tree** over a **closed, finite integer coordinate domain `[L,R]`**. Each inserted line takes effect across **that entire domain**. The tree bisects the domain at the midpoint, keeps at each node a line performing well at the midpoint, and pushes the other line down into a single branch where it might have an advantage. The key property enabling this: **the difference of two lines is a linear function, so two distinct lines intersect at most once**.

This lesson belongs to **Dynamic Programming Optimization**. It covers query definitions, choosing the domain of x, the invariant and line swap at mid, correctness proof, time/memory bounds, negative domains and large numbers, parallel-line scenarios, comparison with convex hull trick, quadratic DP recurrence, standalone runnable Java 17+, and brute-force cross-checking.

**Goals:** implement `addLine(a,b)` and `minAt(x)` accurately yourself; know how to guard out-of-domain x and `a*x+b` overflow; explain why descending only one branch per insertion suffices; cast DP transitions into `m_j·x_i+b_j`; distinguish full-domain Li Chao from coordinate compression, segment lines, or structures supporting deletion.

## 1. Minimum of a set of lines problem

Given a set of lines:

`f_j(x)=a_j x+b_j`.

Support:

- **Add line:** `addLine(a,b)` adds `y=ax+b` to the candidate set for **all x in the domain**.
- **Query:** `minAt(x)` returns `min_j(a_j x+b_j)` at a valid x.

If the set is empty, **there is no minimum value**; an API can use `OptionalLong.empty()` or a dedicated result type. Do not default an empty set's answer to 0.

Example with three lines:

`f₁(x)=2x+3`, `f₂(x)=−x+5`, `f₃(x)=1`.

| x | f₁ | f₂ | f₃ | Min |
|---:|---:|---:|---:|---:|
| -2 | -1 | 7 | 1 | **-1** |
| 0 | 3 | 5 | 1 | **1** |
| 4 | 11 | 1 | 1 | **1** |
| 10 | 23 | -5 | 1 | **-5** |

At x=4, two different lines tie at min=1. If only the value is asked, distinguishing them is unnecessary. If the problem requires the winning line index (*argmin*), a tie-breaking rule and stored IDs are needed.

### Simple approach for cross-checking

Keep a list of k pairs (a,b). Adding a line takes O(1). Each query scans all k elements and takes the min, taking **O(k)**. Space O(k). This is an excellent **oracle** for testing Li Chao on small inputs, even though queries become expensive when the number of lines is large.

## 2. Why do two lines only need handling on one side?

For two lines `f(x)=a_fx+b_f` and `g(x)=a_gx+b_g`, consider their difference:

**`f(x)−g(x)=(a_f−a_g)x+(b_f−b_g)`.**

This is a linear function. If slopes differ, the two lines intersect at **at most one real x**. If slopes are equal while intercepts differ, one line is always higher; if both coefficients are equal, the two lines coincide.

This induces an ordering structure: one line is better at mid, and the other line can only be better on **either the left side or the right side**, never suddenly winning on both sides without violating the at-most-once intersection property.

Li Chao does not need to compute intersection coordinates via division. It compares **values at integer coordinates** of the node and picks a branch; this avoids fractional division errors when using exact integer types.

**Scope of the argument:** if lines are replaced by arbitrary functions that can intersect multiple times, pushing down one branch does not suffice. Certain families of functions with limited intersections can use specialized Li Chao variants, but that condition must be proven rather than copying code verbatim.

## 3. Coordinate domain of x: design requirements

This version accepts a closed integer interval **`[L,R]` with L≤R**, containing integer points:

**`D=R−L+1`.**

The root manages [L,R]. A node over [l,r] splits into two halves:

`mid=l+⌊(r−l)/2⌋`,

- Left child manages **`[l,mid]`**.
- Right child manages **`[mid+1,r]`**.

At l=r there is a single integer point; no further splitting occurs. Tree height is **O(log D)**. A single-point domain has depth 0.

### Negative domains work normally

For instance, `[−10,10]` is a valid domain, and `f(x)=2x+3` evaluates to −1 at x=−2. The tree only compares y-values of lines at x, so there is no assumption that x must be positive. Never use negative x as raw array indices; nodes track their coordinate bounds explicitly.

### Queries outside the domain are invalid

If the tree is built for [L,R], a query at x outside that interval may return a wrong value because lines were stored/pushed based on segments **inside** that interval. Safe code **throws IllegalArgumentException**, never automatically clamping x to boundaries and never silently expanding the domain after lines have been added.

### Midpoint and overflow risk

The expression `(l+r)/2` can overflow if l+r exceeds the numeric type. The pattern `l+(r−l)/2` is usually safer, though one must also ensure `r−l` is representable. The illustrative Java code bounds coordinates within [−1,000,000,1,000,000], so `r−l≤2,000,000`, safe for `int`. If moving to `long` across nearly the full 64-bit range, design midpoint and domain-length arithmetic carefully.

### Real coordinates vs integer coordinates

Here each leaf corresponds to an **integer x**, so D is finite. With continuous real numbers, there is no finite integer count D to yield this bound; one needs a stopping depth/precision or query coordinate compression. Never claim O(log D) for an infinite-point domain without defining D.

## 4. What does each node store?

A `Node` holds:

- `line`: **one** line representing the node's segment.
- `left`: left child (may be null).
- `right`: right child (may be null).

There is no need to store a list of all lines at each node. When inserting a new line, we may **swap** the node's line with the descending line, so the line stored at the node is **no worse at the midpoint**.

**Query invariant:** for every valid x, the minimum of all added lines equals the **min of lines lying along the path from root to the leaf containing x**.

The root need not be the best line at all x. Its role is simply to keep a good candidate at the root segment's midpoint, passing remaining lines to whichever branch they can improve.

### Dynamic node allocation

Initially root=null. An insertion descends **one branch per depth level**, and creates **at most one new node** upon hitting a null child. Therefore, for k insertions of full-domain lines, the number of allocated nodes is **O(k)**. Recursion stack is O(log D).

This is the bound for **on-demand dynamic-node Li Chao, non-rollback, non-persistent, without subsegment insertions**. If using a version keeping multiple historical snapshots or lines valid only on subintervals, space complexity must be re-analyzed.

## 5. `addLine` algorithm: keeping the better line at mid

Suppose a node manages [l,r] and holds line `old`. We want to insert `candidate`. Compute:

- **`betterLeft = candidate(l) < old(l)`**.
- **`betterMid = candidate(mid) < old(mid)`**.

Compute both booleans **before swapping** the node's line.

1. If `betterMid` is true, **swap** the new line and the node's line. After this step, the node's line is better at mid (or tied if tie rules allow).
2. If l=r, stop.
3. If `betterLeft != betterMid`, push the remaining line down the **left child** `[l,mid]`.
4. If both booleans are equal, push the remaining line down the **right child** `[mid+1,r]`.

Four cases:

| betterLeft | betterMid | Line kept at node | Branch for remaining line |
|---|---|---|---|
| false | false | old | Right |
| true | false | old | Left |
| false | true | candidate (after swap) | Left |
| true | true | candidate (after swap) | Right |

For two parallel lines, comparing at l/mid remains valid: a line with smaller intercept always wins when slopes match. No division to find intersections is needed.

### Why not insert into both branches?

The line kept at the node is already good at mid. The remaining line can improve the answer on **at most one side** because the difference of two lines changes sign at most once. If that side is left, insert into left; otherwise insert into right (even if it wins nowhere, descending further causes no wrong answer, only extra work).

An optimization could discard a completely dominated line, though it is unnecessary. The full code favors the **easily provable base algorithm**, avoiding early-termination branches that can go wrong without careful checks.

### Parallel lines and ties

- Same slope, larger intercept ⇒ always worse for min.
- Same slope, smaller intercept ⇒ always better.
- Identical lines ⇒ answer unchanged.
- Tie at some x ⇒ both lines give the min; strict `<` comparison suffices to preserve the **minimum value**, though it does not necessarily select a line ID by lexicographical order.

If reconstructing the source ID of the best line is required, extend the line record and comparison rule to `(value, id)` rather than inferring ID from result y.

## 6. `minAt(x)` algorithm: following one path

When querying at x, descend from the root along the half containing x. At **every visited node**, evaluate its stored line and take the min with the running answer:

~~~text
minAt(x):
    require L <= x <= R
    if root is null:
        return NO_LINE

    best = +infinity
    current = root
    l = L; r = R

    while current != null:
        best = min(best, current.line(x))
        if l == r: break

        mid = l + floor((r-l)/2)
        if x <= mid:
            current = current.left
            r = mid
        else:
            current = current.right
            l = mid+1

    return best
~~~

The pseudocode uses infinity conceptually. Actual Java uses `OptionalLong` in the API to distinguish an empty tree; once root is known non-null, `best=Long.MAX_VALUE` can be initialized provided all valid y-values fit in `long`.

**Query complexity:** one branch per level, O(log D) line evaluations. Never scans k lines; never descends both children.

## 7. Tracing a three-line example on domain [−10,10]

Insert:

`f₁(x)=2x+3`, `f₂(x)=−x+5`, `f₃(x)=1`.

**Step 1:** tree is empty, adding f₁ creates root holding f₁. Querying x=−2 returns −1.

**Step 2:** insert f₂ at root [−10,10] with mid=0:

- At l=−10: f₂=15, f₁=−17 ⇒ betterLeft=false.
- At mid=0: f₂=5, f₁=3 ⇒ betterMid=false.
- No swap. Both booleans equal ⇒ push f₂ down **right [1,10]**.

At x=4, querying inspects root f₁=11 and right branch f₂=1, returning **1**.

**Step 3:** insert f₃=1 at root:

- At l=−10: f₃=1, f₁=−17 ⇒ betterLeft=false.
- At mid=0: f₃=1, f₁=3 ⇒ betterMid=true.
- Swap so root keeps f₃, and f₁ becomes the remaining line.
- The two booleans differ ⇒ push f₁ to **left [−10,0]**.

At x=−2, query goes root→left and takes min(1,−1)=**−1**. At x=0, min is **1**. At x=4, root and right child give min(1,1)=**1**. At x=10, root and right child give min(1,−5)=**−5**.

**Step 4:** insert f₄=−x+7, parallel and always worse than f₂=−x+5, so answers stay unchanged. Next insert f₅=−x+2, parallel and better than f₂. Now query(10)=**−8** and query(4)=**−2**.

There is no assumption that query x values increase, or that lines are inserted in any slope order.

## 8. Proof of correctness by invariant

Consider inserting `candidate` into a node holding `old` over [l,r]. The difference `candidate(x)−old(x)` is linear, so it **changes sign at most once** unless completely coincident.

At mid, the algorithm keeps the line that is **no worse** at the node. The other line, if better anywhere, can only be better on **one side** of mid. The two comparisons at l and mid before swapping identify that potentially advantageous side. The other side already has the node's line **no higher** than the remaining line, so skipping the remaining line on that other side cannot lose the min answer.

Suppose before insertion, for every x, the min of lines stored along root→x equals the min over the set of inserted lines. During insertion:

1. The kept line and `candidate` still represent the **same two original lines**, merely swapped if needed.
2. The unvisited side already has a node line no worse than the remaining line.
3. The side needing exploration receives the remaining line at the corresponding child; if that child is missing, a new node is created.
4. All existing lines in unrelated branches remain untouched.

Hence after insertion, for every x, the path from root to x still contains a line achieving the min of the inserted set. Induction on the number of `addLine` calls proves correctness of the whole tree. When querying, reading all lines on the right path and taking the min returns the exact answer.

### What happens at tie points?

Comparisons use `<` rather than `<=`. If two lines tie at mid, keeping the old line is still correct in **value** at mid. Since the difference is linear, the other line cannot have a better region on both sides without changing sign multiple times. The branching rule still suffices to preserve the min; only the returned line ID/tie-break may depend on insertion order.

**Note:** the proof assumes each added line is valid for **all x in domain [L,R]**. If a line is valid only on a smaller segment, the algorithm and invariant must be extended.

## 9. Time and memory analysis

Let k be the number of line insertions, q the number of queries, D=R−L+1 integer points in the domain.

| Operation | Cost with dynamic Li Chao |
|---|---|
| Create empty tree | O(1) |
| One `addLine` | **O(log D)** |
| One `minAt` | **O(log D)** |
| k insertions and q queries | **O((k+q)log D)** |
| Memory for k full-domain lines | **O(k)** nodes, plus O(log D) insertion stack |
| Evaluating `a·x+b` | O(1) when `long` is safe in RAM model |

During one insertion, the algorithm descends **one child per level**. Each insertion allocates at most one new node, so the **dynamic nodes** version uses O(k) nodes; no dense O(D) segment tree preallocation is needed. If keeping past versions or inserting on subsegments, memory can be larger.

If D=1, every operation at the single coordinate is O(1). Log bounds are often written O(log(D+1)) to cover D=1. With very large yet finite D, depth grows only with the bit width of the point count, though multiplication and coordinate types still must be controlled.

**Comparison with scanning k lines:** scanning takes O(1) add, O(k) query; Li Chao takes O(log D) add/query. With only a few lines and very few queries, direct scanning can be faster due to smaller constants and simplicity. With many interleaved lines/queries, Li Chao is usually worth considering.

## 10. Safe arithmetic: never let comparisons overflow

Li Chao relies **entirely on comparing y(x)**. If `a*x+b` overflows `long`, a smaller line can appear larger (or vice versa), causing the wrong branch to be taken. Algorithmically, arithmetic checks are part of **correctness**, not mere optimization.

There are three common approaches:

1. **Input bounds:** if `|a|≤A`, `|x|≤X`, `|b|≤B`, and `A·X+B≤Long.MAX_VALUE`, every line evaluation fits in `long`. Compute bounds using non-overflowing types.
2. **Checked arithmetic:** `Math.multiplyExact(a,x)` and `Math.addExact(product,b)` throw `ArithmeticException` if an intermediate overflows. Note the product can overflow even if the exact mathematical sum fits in `long` thanks to cancellation by b; if that case must be supported, use a wider type.
3. **BigInteger:** evaluate and compare large values exactly; time/memory depend on bit length, removing the assumption that all arithmetic ops are O(1).

**Never use `double` carelessly** when exact comparison of large integers is required; precision loss near intersection points can flip the ordering of two lines and corrupt the tree.

### Bounds of the Java code in this lesson

The illustrative code deliberately requires:

- Domain x lies in **[−1,000,000,1,000,000]**; each tree can choose a subinterval [L,R] of that range.
- Slope `|a|≤1,000,000`.
- Intercept `|b|≤1,000,000,000,000`.

Then `|a·x+b|≤2,000,000,000,000`, safe in `long`. These bounds are the **example's contract**, not a mathematical limitation of the Li Chao structure.

When validating `long` coefficients, check `a<−limit || a>limit`; do not use `Math.abs(a)>limit` for arbitrary `long` because `Math.abs(Long.MIN_VALUE)` stays negative due to representation limits.

## 11. Complete Java 17+ program

The example supports:

- `new MinTree(L,R)` creates a closed integer domain. Does not preallocate the whole tree.
- `addLine(a,b)` inserts a **full-domain** line, bounding coefficients for exact evaluation.
- `minAt(x)` returns `OptionalLong.empty()` if the tree has no lines; throws `IllegalArgumentException` if x is out of domain.
- `minSquaredJumpCost` demonstrates DP optimized via lines, with coordinates in the example lying within [-10,10].

Save as **`LiChaoDomainDemo.java`**:

~~~java
import java.util.OptionalLong;

public final class LiChaoDomainDemo {
    private static final int COORD_LIMIT = 1_000_000;
    private static final long SLOPE_LIMIT = 1_000_000L;
    private static final long INTERCEPT_LIMIT = 1_000_000_000_000L;

    private record Line(long slope, long intercept) {
        long valueAt(int x) {
            // Bounds in addLine and constructor prevent long overflow.
            return slope * x + intercept;
        }
    }

    private static final class Node {
        Line line;
        Node left;
        Node right;

        Node(Line line) {
            this.line = line;
        }
    }

    private static final class MinTree {
        private final int domainLeft;
        private final int domainRight;
        private Node root;

        MinTree(int left, int right) {
            if (left < -COORD_LIMIT || right > COORD_LIMIT
                    || left > right) {
                throw new IllegalArgumentException("Invalid domain");
            }
            domainLeft = left;
            domainRight = right;
        }

        void addLine(long slope, long intercept) {
            if (slope < -SLOPE_LIMIT || slope > SLOPE_LIMIT
                    || intercept < -INTERCEPT_LIMIT
                    || intercept > INTERCEPT_LIMIT) {
                throw new IllegalArgumentException("Line out of bounds");
            }
            root = insert(
                    root, new Line(slope, intercept),
                    domainLeft, domainRight);
        }

        private static Node insert(
                Node node, Line candidate, int left, int right) {
            if (node == null) {
                return new Node(candidate);
            }

            int mid = left + (right - left) / 2;
            boolean betterLeft =
                    candidate.valueAt(left) < node.line.valueAt(left);
            boolean betterMid =
                    candidate.valueAt(mid) < node.line.valueAt(mid);

            if (betterMid) {
                // Better line at mid stays at node.
                Line old = node.line;
                node.line = candidate;
                candidate = old;
            }

            if (left == right) {
                return node;
            }

            // Use comparisons from BEFORE the swap.
            if (betterLeft != betterMid) {
                node.left = insert(
                        node.left, candidate, left, mid);
            } else {
                node.right = insert(
                        node.right, candidate, mid + 1, right);
            }
            return node;
        }

        OptionalLong minAt(int x) {
            if (x < domainLeft || x > domainRight) {
                throw new IllegalArgumentException("x outside domain");
            }
            if (root == null) {
                return OptionalLong.empty();
            }

            long best = Long.MAX_VALUE;
            Node node = root;
            int left = domainLeft;
            int right = domainRight;

            while (node != null) {
                best = Math.min(best, node.line.valueAt(x));
                if (left == right) {
                    break;
                }

                int mid = left + (right - left) / 2;
                if (x <= mid) {
                    node = node.left;
                    right = mid;
                } else {
                    node = node.right;
                    left = mid + 1;
                }
            }
            return OptionalLong.of(best);
        }
    }

    // dp[i] = min_{0<=j<i}(dp[j] + (x[i]-x[j])^2), dp[0]=0.
    static long minSquaredJumpCost(int[] x) {
        if (x == null || x.length == 0) {
            throw new IllegalArgumentException("Empty positions");
        }

        // Domain must contain all queried coordinates in the example.
        MinTree tree = new MinTree(-10, 10);
        for (int coordinate : x) {
            if (coordinate < -10 || coordinate > 10) {
                throw new IllegalArgumentException("Position outside domain");
            }
        }

        long[] dp = new long[x.length];
        long x0 = x[0];
        tree.addLine(-2L * x0, x0 * x0);

        for (int i = 1; i < x.length; i++) {
            long xi = x[i];
            long best = tree.minAt(x[i]).orElseThrow();
            dp[i] = xi * xi + best;

            // State i is valid only for i' > i.
            tree.addLine(-2L * xi, dp[i] + xi * xi);
        }
        return dp[x.length - 1];
    }

    private static String display(OptionalLong value) {
        return value.isPresent()
                ? Long.toString(value.getAsLong())
                : "none";
    }

    public static void main(String[] args) {
        MinTree tree = new MinTree(-10, 10);
        System.out.println("Empty x=0: " + display(tree.minAt(0)));

        tree.addLine(2, 3);  // y = 2x + 3
        System.out.println("One line x=-2: "
                + display(tree.minAt(-2)));

        tree.addLine(-1, 5); // y = -x + 5
        System.out.println("Two lines x=4: "
                + display(tree.minAt(4)));

        tree.addLine(0, 1);  // y = 1
        System.out.println("Three lines x=-2: "
                + display(tree.minAt(-2)));
        System.out.println("Three lines x=0: "
                + display(tree.minAt(0)));
        System.out.println("Three lines x=4: "
                + display(tree.minAt(4)));
        System.out.println("Three lines x=10: "
                + display(tree.minAt(10)));

        tree.addLine(-1, 7); // Parallel but worse.
        System.out.println("Parallel dominated x=10: "
                + display(tree.minAt(10)));

        tree.addLine(-1, 2); // Parallel and better.
        System.out.println("Parallel better x=10: "
                + display(tree.minAt(10)));
        System.out.println("Parallel better x=4: "
                + display(tree.minAt(4)));

        System.out.println("Squared jump DP: "
                + minSquaredJumpCost(new int[] {0, 1, 3, 4}));
    }
}
~~~

Compile/run with **JDK 17 or newer**:

~~~bash
javac LiChaoDomainDemo.java
java LiChaoDomainDemo
~~~

**Exact output:**

~~~text
Empty x=0: none
One line x=-2: -1
Two lines x=4: 1
Three lines x=-2: -1
Three lines x=0: 1
Three lines x=4: 1
Three lines x=10: -5
Parallel dominated x=10: -5
Parallel better x=10: -8
Parallel better x=4: -2
Squared jump DP: 6
~~~

### Explanation of key parts

**Line.valueAt:** computes `slope*x+intercept` in `long`. Input bounds ensure the expression always fits in `long`, preventing comparison errors.

**insert:** computes `betterLeft` and `betterMid` before swapping; keeps the better line at mid; descends exact one branch according to whether the two booleans differ. Creates a `Node` upon reaching null. For a single-point domain, returns immediately after compare/swap.

**minAt:** descends from root along the half containing x, taking min over all visited lines. Returns `OptionalLong.empty` on an empty tree, and rejects out-of-domain x.

**Parallel lines:** `−x+7` never beats `−x+5` at any x; `−x+2` beats `−x+5`, so at x=10 the min drops from −5 to −8 and at x=4 drops from 1 to −2.

**DP:** the line for j=0 is added first. Each i queries first, computes dp[i], and only then adds i's line. This order preserves `j<i` and avoids self-dependency.

## 12. Example optimizing squared-distance DP

Consider integer coordinate sequence `x[0..n−1]` and recurrence:

**`dp[0]=0`**,

**`dp[i]=min_{0≤j<i}(dp[j]+(x[i]−x[j])²)`**, for i≥1.

The direct approach tries every j before i, taking **Θ(n²)** transitions for n states.

Expand:

`(x[i]−x[j])²=x[i]²−2x[i]x[j]+x[j]²`.

Factor out the i-only part from min:

**`dp[i]=x[i]²+min_{j<i}((−2x[j])·x[i]+(dp[j]+x[j]²))`.**

Set:

- Current query coordinate `X=x[i]`.
- Line from state j has slope **`a_j=−2x[j]`**.
- Intercept **`b_j=dp[j]+x[j]²`**.

So we have:

**`dp[i]=X²+queryMin(X)`**.

After computing dp[i], add line:

**`f_i(X)=−2x[i]·X+(dp[i]+x[i]²)`**.

### Hand-working x=[0,1,3,4]

- i=0: dp[0]=0, first line `f₀(X)=0`.
- i=1, X=1: dp[1]=1+0=**1**. Add `f₁(X)=−2X+2`.
- i=2, X=3: min(f₀(3)=0, f₁(3)=−4), so dp[2]=9−4=**5**. Add `f₂(X)=−6X+14`.
- i=3, X=4: min(0,−6,−10)=−10, so dp[3]=16−10=**6**.

Cross-check original formula at i=3:

`min(dp[0]+(4−0)², dp[1]+(4−1)², dp[2]+(4−3)²)`

`=min(16,1+9,5+1)=**6**`.

With one query and one add per i, runtime becomes **O(n log D)** on finite integer domain D, versus Θ(n²) earlier. Space is O(n) Li Chao nodes plus O(n) if storing full dp.

### Requirements so optimization does not alter the problem

- The transition must algebraically convert to **`base(i)+min_j(a_j·x_i+b_j)`**, not merely "look like" a square.
- Line for j must be inserted **after dp[j] is determined** and **before any i allowed to use j**.
- If the transition requires j<i, **query before adding line i**.
- Do not use an expired line when DP has a candidate window or lifetime limit.
- Every queried x[i] must lie inside the tree's domain, and every computed value must not overflow numeric types.
- If DP asks for max, reverse comparison operators or use sign negation with safe arithmetic.

## 13. Li Chao vs Convex Hull Trick (CHT)

Both techniques solve line-set extremum problems yet exploit different assumptions.

| Criterion | Finite-domain Li Chao | Convex Hull Trick |
|---|---|---|
| Slope insertion order | **Arbitrary** | Many fast variants require monotonic slopes or more complex structures |
| Query x order | **Arbitrary** | Some pointer variants require monotonic x |
| Domain of x | Needs [L,R] or supported coordinate set | Variant-dependent, sometimes uses line intersections |
| Add | O(log D) in this version | Depends on slope order and hull storage |
| Query | O(log D) in this version | Can be O(log k) or O(1) amortized with sufficient assumptions |
| Arithmetic | Evaluate line at x, avoid overflow | Compare intersections/slopes, also avoid overflow or precision error |
| Deletion | Absent in basic version | Variant-dependent, not present by default |
| Structure | Binary domain-splitting tree | Convex hull of lines, deque, binary search, or other structure |

If inserted slopes are ordered and queries x also rise/fall suitably, deque CHT can be very efficient. If slopes and queries arrive arbitrarily, Li Chao is often easier to apply by avoiding slope sorting. Even so, it has node/tree overhead and requires choosing an x domain. Choose based on **the actual problem assumptions**, not the tool's name.

## 14. Coordinate compression and query-domain variants

### 14.1. Discrete Li Chao on known x values

Suppose queries only hit very sparse coordinates, e.g., `−10⁹,3,8,10⁹`. Instead of spanning the whole interval between extremes, we can:

1. Collect all x values that will be queried, sort, and deduplicate: `coords[0..q−1]`.
2. Build the Li Chao structure over **indices** 0..q−1.
3. At index node [l,r], when comparing lines evaluate at **`coords[l]` and `coords[mid]`**, **not** at indices l and mid.
4. Querying x uses its index in `coords` and descends by that index.

Depth is O(log q), where q is the number of distinct coordinates. This is a reasonable choice when the set of x is known upfront, as in offline query handling (though add/query chronological order must still be respected).

If later an x appears outside `coords`, never guess a rank and query. Re-compress, expand the structure with a proven mechanism, or choose a numeric domain from the start.

### 14.2. Dynamic tree does not mean unbounded domain

**Dynamic nodes** means allocating nodes lazily when inserting lines, not having an automatically infinite x domain. The root still must represent a known [L,R]. Expanding the domain after adding lines requires a proper mechanism for expansion and reallocation, not merely mutating L,R variables.

If using very wide `long` coordinates, computing mid and `R−L+1` can overflow `long`. Switching y(x) to `BigInteger` alone does not fix coordinate errors if domain bounds or bisection still use insufficiently wide types.

### 14.3. Lines valid only on a subsegment

The basic version here adds each line for **all x in [L,R]**. If a line is valid only at `x∈[ql,qr]`, inserting it at the root as a full-domain line can return too-low answers for x outside the segment.

One extension is **segment Li Chao**: decompose validity onto segment-tree nodes and apply Li Chao at appropriate nodes. Some designs achieve roughly **O(log² D)** per segment insertion, though exact cost depends on structure and storage. One must re-prove invariants and resource bounds; never reuse full-domain `addLine` verbatim without restricting validity.

### 14.4. Deleted or expired candidates

Basic Li Chao only adds and queries, without supporting deletion of an inserted line. If DP allows only a window of j or lines with expiration times, leaving old lines in the tree can yield an overly good yet **invalid** minimum.

Advanced techniques can use rollback Li Chao, decomposition over **active time intervals**, or an alternative structure. That is a different problem; never infer correctness from the add-only version.

## 15. Common mistakes

1. **Forgetting the x domain:** queries outside [L,R] have no correctness guarantee.
2. **Mixing closed and half-open intervals:** in this code left is [l,mid], right is [mid+1,r]; no overlapping point.
3. **Overflow when computing mid:** analyze the range of r−l and l+r.
4. **Comparing slopes instead of y at mid:** lines also have intercepts and intersection points.
5. **Computing `betterLeft`/`betterMid` after swapping:** breaks the four-case table of the algorithm.
6. **Pushing a line down both children:** unnecessary for straight lines, increases cost.
7. **Not stopping at leaf l=r:** infinite recursion or empty intervals.
8. **Using greater-than for min queries:** accidentally builds a max structure.
9. **Handling parallel lines by dividing for intersection:** no intersection when intercepts differ; comparing y directly suffices.
10. **Using `double` for large integer inputs:** precision errors can invert less-than/greater-than ordering.
11. **Letting `a*x+b` overflow `long`:** wrong comparisons can corrupt the whole tree.
12. **Returning 0 for an empty tree:** 0 can be a valid value; use `OptionalLong.empty` or a dedicated contract.
13. **Reading only the root line during query:** the best line at x may sit in a child node.
14. **Changing domain after `addLine`:** branches were chosen under the old domain.
15. **Confusing O(k) nodes with O(D):** dynamic full-domain differs from a densely allocated segment tree.
16. **Inserting DP line i before computing `dp[i]`:** accidentally uses j=i.
17. **Using full-domain lines for interval-restricted candidates:** needs a method accounting for expiration/segments.
18. **Compressing coordinates then plugging rank instead of true x into `ax+b`:** wrong line evaluation.
19. **Not checking tie cases:** if returning line ID, a clear tie-breaking policy is required.
20. **Assuming all functions intersect at most once:** standard Li Chao is invalid for arbitrary functions.

## 16. Independent cross-check testing

A strong verification method is maintaining a simple line list alongside the tree. For each query x, compute:

**`expected=min(a_j·x+b_j)`** by scanning all existing lines. Compare with `minAt(x)`. On a small domain like [-20,20], after **each insertion** one can test **every x** in the domain, not just one random point. This catches wrong-branch bugs very effectively.

| Test | Expected |
|---|---|
| No lines added | `OptionalLong.empty()` |
| Single-point domain [L,L] | Min of all lines evaluated at L |
| Negative x | add(2,3), minAt(-2)=-1 |
| Constant line | add(0,1), can win at some x |
| Worse parallel line | add(-1,5), add(-1,7), answer unchanged |
| Better parallel line | add -x+2, can reduce min |
| Duplicate line | add(2,3) twice, answer unchanged |
| Tie | min(−4+5,1)=1 at x=4 |
| Exact boundaries L,R | Valid queries |
| x outside domain | IllegalArgumentException |
| Coefficients exceeding demo limits | IllegalArgumentException |
| Reversed insertion order | Final min of same set stays identical |
| DP x=[0,1,3,4] | Final value 6 |
| Random DP x, negative/duplicate | Compare against two-loop O(n²) |

### Random testing

1. Generate small integer domains, including single-point domains and domains containing negative x.
2. Interleave adding lines with negative, zero, and positive slopes/intercepts; deliberately create parallel and duplicate lines.
3. After insertions, query many points or all points in the domain, comparing against direct scanning.
4. For the squared-distance DP, generate `x[i]∈[−10,10]` and compare Li Chao results against the O(n²) formula, including repeated coordinates and non-increasing x orders.
5. Check API contracts: empty tree, out-of-domain x, out-of-bounds slope/intercept.
6. If the problem requires line IDs, test the tie-breaking rule specifically, not just the min value.

Do not test by running two Li Chao versions sharing the same swap logic and treating agreement as enough. **Brute force** or the original DP recurrence is a far more reliable independent oracle on small inputs.

## 17. Checklist before using Li Chao in DP

- Has the transition been transformed **algebraically accurately** into `base(i)+min_j(a_j·x_i+b_j)`?
- Is j's line inserted **exactly when j becomes valid** and after dp[j] is known?
- Do candidates ever need deletion or validity restricted to an x subsegment?
- Do all queried x lie in a declared domain? Are there negative x?
- Is the domain understood as integer coordinates or a compressed coordinate set?
- Does every pair of candidate functions satisfy the required intersection property?
- Are `a*x+b` evaluation and comparisons safe against overflow/rounding error?
- Is the structure taking **min** or **max**? Do comparison operators match?
- On insertion, is the better line at mid kept at the node and the other pushed down **one branch**?
- Are booleans `betterLeft` and `betterMid` saved **before swapping**?
- On query, are all lines along root→x evaluated?
- Are empty tree, single-point domain, negative x, equal slopes, ties, and out-of-domain x handled?
- Has complexity been analyzed in **D=R−L+1**, number of adds/queries, and node memory?
- With coordinate compression, does line evaluation use true **`coords[index]`** rather than `index`?
- If argmin is asked, are IDs and tie-breaking rules tracked?
- Has random testing been run against line scanning and O(n²) DP on small inputs?

**Remember:** a Li Chao tree exploits the property that **two lines intersect at most once**. We keep the better line at a segment's midpoint and push the other line down only the side where it can improve; hence insertion and query take **O(log D)** over a finite integer domain. When combined with dynamic programming, the biggest win comes from turning an O(n) transition into **one query and one add**, though it is correct only when **x domain, line-insertion timing, transition math, and machine arithmetic** are all handled consistently.
