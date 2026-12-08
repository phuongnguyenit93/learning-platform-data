# Node Height Distribution and Expected Cost of Skip Lists

A **skip list** is an ordered data structure using multiple levels of linked lists. The lowest level contains all elements; higher levels contain an increasingly sparse random sample of the level immediately below. When searching, we move horizontally across nodes at higher levels to skip many elements, then drop down to lower levels when about to pass the target key.

Each node's height is chosen randomly via independent coin flips. If the probability that a node is promoted to the next level is \(p\), the probability that the node appears at level k decays as \(p^k\). Consequently, the number of nodes at higher levels shrinks exponentially, the expected maximum height is only logarithmic, and search, insert, and delete operations have **O(log n) expected** cost.

This is a guarantee under the random distribution, not an O(log n) worst-case for every configuration. A skip list can degenerate into a long linked list if nodes are not promoted appropriately; an operation can then take O(n). For implementations capped at M levels, the general worst-case bound is O(n+M); if M=O(n), it is typically O(n). The theoretical unbounded-level model can generate an arbitrarily tall tower with very small probability, so there is no hard height bound solely in terms of n.

After this lesson, you can:

1. Describe how a skip list organizes its levels and search paths.
2. Compute the probability that a node appears at level k.
3. Compute the expected number of nodes at each level and expected pointer count.
4. Estimate maximum height and the probability of an overly tall or shallow structure.
5. Explain the expected cost of search, insert, and delete.
6. Analyze the effect of the promotion probability p.
7. Distinguish expected complexity from worst-case complexity.
8. Read and implement a skip list with randomized height selection.

## 1. Which levels compose a skip list?

A skip list stores keys in ascending order. Level 0 is the base linked list containing all n elements. Some nodes are randomly chosen to also appear at level 1; a subset of those continues to level 2; repeating the process creates higher levels.

Illustrative example:

~~~text
Level 3:  HEAD ---------------------- 40 -------- NIL
Level 2:  HEAD -------- 20 ---------- 40 -------- NIL
Level 1:  HEAD -- 10 -- 20 ---------- 40 -- 50 -- NIL
Level 0:  HEAD -- 10 -- 15 -- 20 -- 30 -- 40 -- 50 -- 60 -- NIL
~~~

When searching for key 30:

1. Start at HEAD at the highest level.
2. Move right if the next node is still smaller than 30.
3. If the next step exceeds 30 or is NIL, drop down one level.
4. Repeat until level 0 to confirm the key.

Higher levels skip over long spans; lower levels guarantee every element remains reachable.

### Height convention in this lesson

For consistent formulas:

- The lowest level has index 0.
- Every node appears at level 0.
- \(L\) is the highest level at which a node appears; the number of levels/pointers for the node is \(L+1\).
- \(H=\max_i L_i\) is the highest level index across the entire skip list.
- The actual number of levels in the structure is \(H+1\).

Some sources call \(L\) the height, while others call \(L+1\) the height. This one-unit difference does not affect asymptotic bounds.

## 2. Promotion rule with probability p

When creating a node, first place it at level 0. Then flip a coin:

- With probability p, promote the node to the next level.
- With probability \(1-p\), stop.
- If promoted, continue flipping independently for the next level.

We have:

\[
0<p<1.
\]

Example with \(p=1/2\):

~~~text
Start at level 0
       |
       +-- flip coin
              |
              +-- fail (1/2) --> stop at level 0
              |
              +-- succeed (1/2) --> promote to level 1
                                         |
                                         +-- fail --> stop at level 1
                                         |
                                         +-- succeed --> promote to level 2
                                                               ...
~~~

A node can rise 0, 1, 2, ... levels. To appear at level k, it must succeed in k consecutive promotions.

### Probability of appearing at a level

Denote \(L\) as a node's highest level. Because promotions are independent:

\[
P(L\ge k)=p^k.
\]

This is the probability that the node has a pointer at level k.

The probability that a node stops at exactly level k is:

\[
P(L=k)=p^k(1-p).
\]

Example with \(p=1/2\):

| Highest level L | Probability of stopping at exactly that level |
| ---: | ---: |
| 0 | 1/2 |
| 1 | 1/4 |
| 2 | 1/8 |
| 3 | 1/16 |
| 4 | 1/32 |

A node at level 3 also appears at levels 0, 1, and 2; the probability of stopping at exactly level 3 is 1/16.

## 3. Expected number of nodes at each level

Suppose a skip list has n data nodes. Let \(X_k\) be the number of nodes appearing at level k.

Each node has probability \(p^k\) of appearing at level k. The total number of nodes at that level is the sum of n independent indicator variables, so:

\[
X_k\sim\operatorname{Binomial}(n,p^k).
\]

Expectation:

\[
E[X_k]=np^k.
\]

Variance:

\[
Var(X_k)=np^k(1-p^k).
\]

### Example with n = 1,024 and p = 1/2

| Level k | Probability a node appears \(p^k\) | Expected nodes \(np^k\) |
| ---: | ---: | ---: |
| 0 | 1 | 1,024 |
| 1 | 1/2 | 512 |
| 2 | 1/4 | 256 |
| 3 | 1/8 | 128 |
| 4 | 1/16 | 64 |
| 5 | 1/32 | 32 |
| 6 | 1/64 | 16 |
| 7 | 1/128 | 8 |
| 8 | 1/256 | 4 |
| 9 | 1/512 | 2 |
| 10 | 1/1,024 | 1 |

The expected number of nodes halves at each level. Level 0 is dense, while level 10 has only about one expected node.

Note: an expectation of 1 does not mean that level is guaranteed to have exactly one node. There may be zero nodes, one node, or multiple nodes. The probability distribution describes this fluctuation.

## 4. Distribution of maximum height

The height of the entire structure determines the number of downward steps during search. Let H be the highest level appearing among n nodes:

\[
H=\max(L_1,L_2,\ldots,L_n).
\]

For H to be less than k, no node may appear at level k. Each node has probability \(1-p^k\) of not appearing at level k; assuming node heights are independent:

\[
P(H<k)=(1-p^k)^n.
\]

Therefore:

\[
P(H\ge k)=1-(1-p^k)^n.
\]

Hence the probability that the highest level is exactly k is:

\[
P(H=k)=(1-p^{k+1})^n-(1-p^k)^n.
\]

Using the inequality \(1-(1-x)^n\le nx\), we obtain the upper bound:

\[
P(H\ge k)\le np^k.
\]

### Logarithmic maximum height

Level k has about one expected node when:

\[
np^k\approx1.
\]

Which gives:

\[
p^k\approx\frac1n
\]

and:

\[
k\approx\log_{1/p}n.
\]

With fixed p in `(0,1)`:

\[
E[H]=\Theta(\log_{1/p}n).
\]

The actual number of levels \(H+1\) has the same growth rate.

### Example n = 1,000,000, p = 1/2

\[
\log_2(1,000,000)\approx19.93.
\]

Thus the highest level usually lies near level 20:

- Level 19 has about \(1,000,000/2^{19}\approx1.91\) expected nodes.
- Level 20 has about \(0.95\) expected nodes.
- Level 21 has about \(0.48\) expected nodes.

These are typical values, not hard limits. A single run can be taller or shorter.

### Probability that the structure exceeds a threshold

Choose \(k=\lceil(1+\varepsilon)\log_{1/p}n\rceil\), with \(\varepsilon>0\). Then:

\[
P(H\ge k)\le np^k\le n^{-\varepsilon}.
\]

That is, the probability that height exceeds a logarithmic multiple greater than 1 decays polynomially in n.

Conversely, with \(k=\lfloor(1-\varepsilon)\log_{1/p}n\rfloor\), we have approximately \(np^k\ge n^\varepsilon\), so:

\[
P(H<k)=(1-p^k)^n\le e^{-np^k}
\le e^{-n^\varepsilon}.
\]

Therefore, maximum height concentrates tightly around \(\log_{1/p}n\), with large relative deviations having tiny probability when n is large.

## 5. Expected pointer count and memory

A node whose highest level is L stores \(L+1\) forward pointers. The expected number of pointers of a node can be computed by summing its appearance probabilities across every level:

\[
E[L+1]=\sum_{k=0}^{\infty}P(L\ge k)
=\sum_{k=0}^{\infty}p^k.
\]

This is a geometric series:

\[
E[L+1]=\frac{1}{1-p}.
\]

With n nodes, the expected number of data pointers is:

\[
E[\text{pointers}]=\frac{n}{1-p}.
\]

Since p is a constant less than 1, expected memory is O(n).

### Comparing several values of p

| p | Expected pointers per node | Total expected pointers |
| ---: | ---: | ---: |
| 1/4 | 4/3 ≈ 1.33 | about 1.33n |
| 1/3 | 3/2 = 1.5 | about 1.5n |
| 1/2 | 2 | about 2n |
| 2/3 | 3 | about 3n |
| 3/4 | 4 | about 4n |

The pointer counts here refer to forward links held by data nodes, excluding header, keys, values, allocator overhead, and programming-language object overhead. A Python implementation typically uses many more bytes than the theoretical pointer count.

### Skip list with a maximum level cap

In implementations, we usually set a maximum level M to avoid unbounded pointer array allocations. Then:

\[
E[\text{pointers per node}]
=\sum_{k=0}^{M-1}p^k
=\frac{1-p^M}{1-p}.
\]

If M is large enough that hitting the cap is negligible, the formula is nearly \(1/(1-p)\). If M is too low relative to \(\log_{1/p}n\), upper levels are truncated and search paths may need to take more horizontal steps.

## 6. Search path and expected number of steps

Search starts at the highest level, moves right while the next key is smaller than the target key, and drops down when unable to continue.

At level k, a node also appears at level k+1 with probability p. The span between two nodes promoted to level k+1 consists of some level-k nodes not promoted further. The count of such nodes follows a geometric distribution.

For each promotion trial:

- Probability of stopping at the current level is \(1-p\).
- Probability of continuing to the higher level is p.

The expected number of failures before one success is:

\[
E[\text{horizontal steps per level}]
=\frac{1-p}{p}.
\]

Each level also has one downward step. Because the expected number of levels is O(\(\log_{1/p}n\)), the expected total number of steps is bounded asymptotically by:

\[
E[\text{search steps}]
=O\left(\frac1p\log_{1/p}n\right).
\]

With constant p, this is:

\[
E[\text{search}]=O(\log n).
\]

The expression above describes the growth order and constant dependence on p; exact comparison counts also depend on how downward steps, sentinels, and boundary paths are counted.

### Intuition via p = 1/2

At each level:

- Roughly one non-promoted node is traversed horizontally before hitting a taller node.
- The number of levels is only around \(\log_2 n\).
- The total number of horizontal and downward steps grows logarithmically.

Search therefore avoids scanning through n elements at level 0.

## 7. Expected cost of search, insert, and delete

With n elements and a fixed promotion probability p:

| Operation | Expected cost | Worst-case |
| --- | --- | --- |
| Search | O(log n) | O(n) |
| Insert | O(log n) | O(n) |
| Delete | O(log n) | O(n) |
| Find predecessor/successor | O(log n) | O(n) |
| Full ordered traversal | O(n) | O(n) |

The worst-case column assumes the structure is capped at M=O(n) levels; with fixed M, the bound is also O(n). If keeping an unbounded-level promotion model, the actual number of levels H must be added to the path bound, i.e., O(n+H).

### Search

Search follows a path from the highest level down to level 0. Expected height is O(log n) and expected horizontal steps per level are bounded by a constant depending on p. Hence search takes expected O(log n).

### Insert

Insert consists of:

1. Searching to locate the insertion point and recording predecessor nodes at each level.
2. Randomly generating the height L for the new node.
3. Splicing the node into levels 0 through L.

Expected search cost is O(log n). The number of pointers to link has expectation \(1/(1-p)\), which is constant for fixed p. Therefore insert is expected O(log n).

### Delete

Delete finds the target node and its predecessors at each level. It then unlinks the node from every level in which it appears. A node's number of levels has expectation \(1/(1-p)\), and search cost is expected O(log n). Thus delete is also expected O(log n).

A skip list requires no tree rotations or rebalancing after deletion. If the highest level has no nodes left, we lower the header's current active level.

### Ordered traversal

To list all keys in ascending order, simply walk level 0. Each node is visited exactly once, so the time is O(n), independent of random heights.

## 8. Expected is not worst-case

This is the most important distinction when reading skip list complexity.

- **Expected complexity:** expectation taken over random height choices.
- **Worst-case complexity:** maximum cost over any valid configuration, regardless of how unlikely that configuration is.

A skip list can have every node at level 0 and none at higher levels. It then reduces to an ordinary ordered linked list:

~~~text
Level 0: HEAD -- 1 -- 2 -- 3 -- 4 -- 5 -- ... -- n -- NIL
~~~

Finding the last key can require O(n) steps. This configuration has probability \((1-p)^n\) under the independent promotion model.

Conversely, a configuration where too many nodes get promoted to upper levels can also make search paths take more steps than typical.

### Probability that all nodes are only at level 0

For each node, the probability of not being promoted to level 1 is \(1-p\). Assuming independence, the probability all n nodes stop at level 0 is:

\[
P(H=0)=(1-p)^n.
\]

This probability decays rapidly as n grows, yet remains nonzero for finite n. Thus one cannot claim the worst-case is O(log n).

### A single operation can be slow despite good expectation

Expected O(log n) does not mean every query takes around log n steps. Some queries can be slower; others can be faster. The guarantee describes the average over the structure's randomness, not a fixed time for every individual run.

## 9. Effect of promotion probability p

Changing p alters both the number of levels and node density at higher levels.

### Small p

- Fewer nodes are promoted to higher levels.
- Each node stores fewer pointers.
- Expected number of levels \(\log_{1/p}n\) is smaller.
- Gaps between taller nodes are longer, so more horizontal steps may be needed at each level.

### Large p

- More nodes appear at higher levels.
- Horizontal spans on each level are shorter.
- Expected number of levels increases because \(\log_{1/p}n\) grows as p approaches 1.
- Each node stores more pointers because \(1/(1-p)\) increases.

### Comparison table

| p | Typical maximum level | Expected pointers per node | Expected horizontal gap between next-level nodes |
| ---: | --- | ---: | --- |
| 1/4 | \(\log_4 n\) | 1.33 | About 3 nodes |
| 1/3 | \(\log_3 n\) | 1.5 | About 2 nodes |
| 1/2 | \(\log_2 n\) | 2 | About 1 node |
| 2/3 | \(\log_{3/2} n\) | 3 | About 0.5 nodes |
| 3/4 | \(\log_{4/3} n\) | 4 | About 0.33 nodes |

The gaps give intuition based on the count of unpromoted nodes, not exact step counts for every query.

### How to choose p?

Common implementations usually choose p = 1/2 or p = 1/4. The choice depends on:

- Memory cost for pointers.
- Cost of key comparisons and horizontal traversal.
- Memory/cache access costs.
- Expected data size.
- Maximum level limit of the implementation.

There is no single optimal p for all hardware and workloads. Measure on representative data when constant factors matter.

## 10. Probability calculation examples

Suppose there are n = 10,000 nodes, p = 1/2.

### Probability a node reaches level 5

\[
P(L\ge5)=\left(\frac12\right)^5=\frac1{32}.
\]

### Expected number of nodes at level 5

\[
E[X_5]=10,000\times\frac1{32}=312.5.
\]

### Probability of having at least one node at level 14

\[
P(H\ge14)=1-\left(1-\frac1{2^{14}}\right)^{10,000}.
\]

Approximate value:

\[
1-e^{-10,000/16,384}\approx0.457.
\]

Thus the probability of at least one node at level 14 is around 45.7%. The expected number of nodes at level 14 is only about 0.61; the probability of having at least one node is not equal to the expected node count.

### Expected pointer count

\[
E[\text{pointers}]=\frac{10,000}{1-1/2}=20,000.
\]

The skip list has about 20,000 expected data forward links, excluding header and overhead.

## 11. Generating random heights

Pseudocode:

~~~text
random_level():
    level = 0
    while random() < p:
        level = level + 1
    return level
~~~

Each successful loop adds one level. When `random()` is no longer less than p, the algorithm stops.

Python:

~~~python
import random


def random_level(p=0.5, max_level=32, rng=None):
    if not 0 < p < 1:
        raise ValueError("p must be in the interval (0, 1)")
    if max_level < 1:
        raise ValueError("max_level must be at least 1")

    if rng is None:
        rng = random

    level = 0
    while level < max_level - 1 and rng.random() < p:
        level += 1
    return level


rng = random.Random(7)
levels = [random_level(p=0.5, max_level=32, rng=rng)
          for _ in range(10)]
~~~

`max_level` is the maximum number of levels, not the maximum level index. With `max_level=32`, levels are indexed from 0 to 31.

### Choosing max_level

If maximum expected n and p are known, M can be chosen slightly above:

\[
\log_{1/p}n.
\]

For instance, with p = 1/2 and n around one million, the typical top level is near 20; a limit of 32 leaves headroom. If M is too low, many nodes are capped at the top level and the structure no longer follows the unbounded geometric distribution.

## 12. Simple skip list implementation

The following example stores key/value pairs, maintains ascending key order, and allows updating values when inserting an existing key. `max_level` is bounded so each node's pointer array has finite size.

~~~python
import random


class Node:
    def __init__(self, key, value, level):
        self.key = key
        self.value = value
        self.level = level
        self.forward = [None] * (level + 1)


class SkipList:
    def __init__(self, p=0.5, max_level=32, seed=None):
        if not 0 < p < 1:
            raise ValueError("p must be in the interval (0, 1)")
        if max_level < 1:
            raise ValueError("max_level must be at least 1")

        self.p = p
        self.max_level = max_level
        self.level = 0
        self.size = 0
        self.rng = random.Random(seed)
        self.head = Node(None, None, max_level - 1)

    def _random_level(self):
        level = 0
        while (
            level < self.max_level - 1
            and self.rng.random() < self.p
        ):
            level += 1
        return level

    def find(self, key):
        current = self.head
        for level in range(self.level, -1, -1):
            while (
                current.forward[level] is not None
                and current.forward[level].key < key
            ):
                current = current.forward[level]

        current = current.forward[0]
        if current is not None and current.key == key:
            return True, current.value
        return False, None

    def insert(self, key, value):
        update = [self.head] * self.max_level
        current = self.head

        for level in range(self.level, -1, -1):
            while (
                current.forward[level] is not None
                and current.forward[level].key < key
            ):
                current = current.forward[level]
            update[level] = current

        current = current.forward[0]
        if current is not None and current.key == key:
            current.value = value
            return False

        new_level = self._random_level()
        if new_level > self.level:
            for level in range(self.level + 1, new_level + 1):
                update[level] = self.head
            self.level = new_level

        node = Node(key, value, new_level)
        for level in range(new_level + 1):
            node.forward[level] = update[level].forward[level]
            update[level].forward[level] = node

        self.size += 1
        return True

    def delete(self, key):
        update = [None] * self.max_level
        current = self.head

        for level in range(self.level, -1, -1):
            while (
                current.forward[level] is not None
                and current.forward[level].key < key
            ):
                current = current.forward[level]
            update[level] = current

        current = current.forward[0]
        if current is None or current.key != key:
            return False

        for level in range(current.level + 1):
            update[level].forward[level] = current.forward[level]

        while self.level > 0 and self.head.forward[self.level] is None:
            self.level -= 1

        self.size -= 1
        return True

    def __iter__(self):
        current = self.head.forward[0]
        while current is not None:
            yield current.key, current.value
            current = current.forward[0]


skip = SkipList(p=0.5, max_level=16, seed=7)
skip.insert(20, "twenty")
skip.insert(10, "ten")
skip.insert(30, "thirty")

assert skip.find(20) == (True, "twenty")
assert skip.find(15) == (False, None)
assert list(skip) == [
    (10, "ten"),
    (20, "twenty"),
    (30, "thirty"),
]

assert skip.delete(20)
assert not skip.delete(20)
assert list(skip) == [
    (10, "ten"),
    (30, "thirty"),
]
~~~

### Reading the key parts

- `forward[k]` is the pointer to the next node at level k.
- A node's `level` is the highest level in which it participates; `delete()` uses this value to unlink properly.
- The skip list's `level` is the highest level currently containing data nodes.
- `_random_level()` generates height with probability p.
- `find()` traverses from upper levels down to level 0.
- `insert()` stores predecessors in the `update` array, then splices the node into levels 0 through the new height.
- `delete()` removes the node from all levels it participates in and lowers `level` if the highest level becomes empty.
- Keys must have a consistent comparison order; the example assumes keys support `<` and `==`.

The sample code uses `max_level=16` in the example for readability. Real applications must choose a cap matching maximum n and p. This implementation is also not thread-safe; if multiple threads update concurrently, appropriate synchronization is needed.

## 13. Measuring the distribution by simulation

Simulation helps compare empirical distributions against theoretical expectations. Do not expect every single run to match the expected table exactly; random variation is normal.

~~~python
import random
from collections import Counter


def sample_level(p, rng):
    level = 0
    while rng.random() < p:
        level += 1
    return level


n = 100_000
p = 0.5
rng = random.Random(123)
levels = [sample_level(p, rng) for _ in range(n)]

counts = Counter(levels)

for level in range(8):
    observed = sum(
        count for sampled_level, count in counts.items()
        if sampled_level >= level
    )
    expected = n * (p ** level)
    print(level, observed, expected)

print("maximum level:", max(levels))
print("pointer count:", sum(level + 1 for level in levels))
print("expected pointers:", n / (1 - p))
~~~

In the simulation:

- `observed` is the actual number of nodes appearing at a level at least equal to `level`.
- `expected` is \(np^{level}\).
- `maximum level` is H for that run.
- `pointer count` is the total number of data pointers allocated.

As n increases or across many repetitions, averages tend to approach theoretical expectations; individual runs still fluctuate.

## 14. Common pitfalls

| Error | Consequence | How to avoid |
| --- | --- | --- |
| Confusing probability of stopping at level k with probability of reaching level k | Using the wrong distribution formula | \(P(L\ge k)=p^k\), whereas \(P(L=k)=p^k(1-p)\) |
| Assuming the node count at level k always equals \(np^k\) | Confusing expectation with certainty | That is the expected node count; actual counts fluctuate binomially |
| Calling \(\log_{1/p}n\) the exact height | Ignoring random fluctuations | It is the typical/expected level in growth order |
| Saying search is always O(log n) | Confusing expected with worst-case | State O(log n) expected and O(n) worst-case |
| Ignoring upper-level pointer cost | Underestimating memory usage | Use expected \(n/(1-p)\) data pointers |
| Choosing p close to 1 without considering memory | Each node gets many pointers and many levels | Evaluate the p tradeoff before deploying |
| Choosing p too small | Fewer levels but more horizontal traversal | Benchmark workload or use standard p as baseline |
| Setting `max_level` too low | Upper levels get truncated, slowing search | Choose M above log base \(1/p\) of max n |
| Deleting a node while missing one level | Corrupted linked list | Save predecessors for all levels and unlink every level the node joins |
| Forgetting to lower `level` after deleting the tallest node | Search starts across empty levels | Decrement `level` when header has no forward pointer at top level |
| Assuming skip list has AVL worst-case | Ignoring bad random configurations | Use balanced BST if O(log n) worst-case is required |
| Using a predictable random source in adversarial settings | Attackers can induce unfavorable configurations | Use a suitable random source and assess the threat model |

## 15. Self-check exercises

### Exercise 1 — Probability of reaching a level

With p = 1/2, what is the probability a node appears at level 4?

**Answer:** \(p^4=(1/2)^4=1/16\).

### Exercise 2 — Probability of stopping at an exact level

With p = 1/2, what is the probability a node has highest level equal to 3?

**Answer:** \(p^3(1-p)=(1/2)^3(1/2)=1/16\).

### Exercise 3 — Expected node count

With n=800 nodes, p=1/2, what is the expected number of nodes at level 3?

**Answer:** \(800(1/2)^3=100\) nodes.

### Exercise 4 — Variance of node count

With n=100 and p=1/2, what is the variance of the node count at level 2?

**Answer:** \(np^2(1-p^2)=100(1/4)(3/4)=18.75\).

### Exercise 5 — Typical height

With n=4,096 and p=1/2, around what level is the typical highest level?

**Answer:** \(\log_2(4,096)=12\), so the highest level is typically near level 12.

### Exercise 6 — Expected pointers

With n=1,000 and p=1/4, what is the expected total number of data pointers?

**Answer:** \(1,000/(1-1/4)=1,000/(3/4)\approx1,333.33\) pointers.

### Exercise 7 — Memory comparison

For the same n, between p=1/2 and p=3/4, which choice has more expected pointers per node?

**Answer:** p=3/4 has \(1/(1-3/4)=4\) expected pointers per node; p=1/2 has 2.

### Exercise 8 — Worst-case

If every node appears only at level 0, what can the search cost be?

**Answer:** O(n), because the skip list becomes an ordinary linked list.

### Exercise 9 — Insert cost

Why is insert expected O(log n) even though the node must be spliced into multiple levels?

**Answer:** Finding the position costs expected O(log n); the new node's number of levels/pointers has expectation \(1/(1-p)\), which is constant for fixed p.

### Exercise 10 — Probability of having a node at level k

With n nodes, p=1/2, what is the expression for the probability of having at least one node at level 10?

**Answer:** \(1-(1-(1/2)^{10})^n\).

### Exercise 11 — Level cap

Why should `max_level` not be much smaller than \(\log_{1/p}n\)?

**Answer:** When the cap is low, many nodes get clamped at the top level; the structure loses necessary sparse levels and must traverse more horizontally.

### Exercise 12 — Expected and worst-case

What must be added to the statement "skip list has O(log n) search" to make it accurate?

**Answer:** Search is O(log n) expected under the random height distribution with fixed p; worst-case remains O(n).

---

**Key takeaways:** With promotion probability p, a node appears at level k with probability \(p^k\), so the expected number of nodes at that level is \(np^k\). Expected pointers per node is \(1/(1-p)\), and the typical highest level is around \(\log_{1/p}n\). Because the search path has a logarithmic number of levels and the expected horizontal steps per level are bounded by a constant depending on p, search, insert, and delete are all O(log n) expected for fixed p. Worst-case remains O(n); p and `max_level` determine the tradeoff among pointer count, level count, and horizontal steps.
