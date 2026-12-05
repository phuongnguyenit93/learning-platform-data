# Comparison lower bound for searching a sorted sequence

When a sequence is already sorted, binary search can locate a key by repeatedly eliminating roughly half of the elements still capable of containing the answer. This algorithm requires \(O(\log n)\) comparisons in the worst case for a sequence of \(n\) elements. But is there any comparison-based algorithm that is always significantly faster?

To answer, we must prove a **lower bound**: every algorithm in the model under consideration must perform at least a certain number of comparisons on a hard input. For searching in a sorted sequence, we can model the algorithm as a **comparison decision tree**. Each comparison splits the input cases into branches; each leaf must determine the search result. Because there are many insertion positions or keys to distinguish, the tree cannot be too shallow.

This lesson constructs the comparison model, proves the \(\lceil\log_2(n+1)\rceil\) bound for searching in a sequence of \(n\) distinct keys, and explains why binary search achieves the exact optimal asymptotic order. We also examine average-case bounds over query distributions, randomized algorithms, memory access costs, and cases where the comparison model no longer fully describes the problem.

## 1. The problem of searching in a sorted sequence

Given a strictly increasing sequence:

\[
A=(a_1,a_2,\ldots,a_n),
\qquad a_1<a_2<\cdots<a_n.
\]

We receive a query key \(x\) and must determine one of the outcomes:

- \(x=a_i\) for some index \(i\), if the key appears in the sequence.
- \(x\) does not appear and the insertion position preserving order is needed.

If we define:

\[
r(x)=|\{i:a_i<x\}|,
\]

then the insertion position of \(x\) is between \(a_{r(x)}\) and \(a_{r(x)+1}\), with conventions \(a_0=-\infty\) and \(a_{n+1}=+\infty\). There are \(n+1\) insertion intervals:

\[
(-\infty,a_1),\ (a_1,a_2),\ldots,
(a_{n-1},a_n),\ (a_n,+\infty).
\]

For a query not equal to any element in the sequence, the search result is one of these \(n+1\) intervals. Determining the correct interval is equivalent to determining the insertion position.

In the lower bound proof, we assume the key domain can contain at least one query value in each insertion interval. This is a natural assumption for an unbounded integer domain or the real numbers. If the value domain consists only of the stored keys themselves, the problem has only successful queries and we will use a separate argument.

## 2. The comparison model

In the comparison model, the algorithm is allowed to ask for the order relation between query key \(x\) and an element \(a_i\). A three-way comparison returns one of three outcomes:

\[
x<a_i,\qquad x=a_i,\qquad x>a_i.
\]

We count each key comparison as one unit of cost. The algorithm can use the outcomes of previous comparisons to choose the next element to compare.

This model intentionally excludes ways of exploiting specific arithmetic representations of keys. For example, an algorithm may not infer a position by dividing numeric values if that is not considered a comparison. The goal is to find a limit applying to all algorithms relying solely on order information.

### 2.1. What the model allows

- The sequence is already sorted and elements can be compared by order.
- The algorithm adaptively chooses which index to compare.
- The next branch can depend on the results of earlier comparisons.
- The algorithm stops when gathered information is sufficient to determine the result.

### 2.2. What is being measured

The main quantity is the number of comparisons between \(x\) and keys in the sequence. If each comparison has constant cost, a bound on comparison count is also a time bound in the RAM model with \(O(1)\) indexed access.

If comparing strings of variable length, or accessing elements requires traversing a linked list, actual running time also has other costs. We will separate these costs in a later section.

## 3. Comparison decision trees

A deterministic search algorithm can be represented as a decision tree:

- Each internal node represents a comparison.
- Outgoing edges represent possible outcomes of the comparison.
- Each leaf represents the result the algorithm concludes.

With three-way comparisons, a node can have three branches \(<\), \(=\), \(>\). When the query equals no element, the equality branch cannot occur; the tree restricted to unsuccessful queries becomes a binary tree.

A leaf must distinguish the results the algorithm needs to return. If two different insertion intervals reach the same leaf, the algorithm does not know which position to return and may err on at least one query.

### 3.1. Illustration with three keys

Given:

\[
a_1<a_2<a_3.
\]

Unsuccessful queries belong to four intervals:

\[
G_0=(-\infty,a_1),\quad
G_1=(a_1,a_2),\quad
G_2=(a_2,a_3),\quad
G_3=(a_3,+\infty).
\]

If we compare \(x\) with \(a_2\), we know:

- \(x<a_2\): the query lies in \(G_0\) or \(G_1\).
- \(x>a_2\): the query lies in \(G_2\) or \(G_3\).

One comparison splits four possibilities into two groups. More information is needed to distinguish the two remaining intervals in the chosen group.

<text color="secondary" size="sm">Decision tree for unsuccessful queries with three keys:</text>

~~~text
                 so sánh x với a2
                  /           \
               x<a2           x>a2
               /                 \
       so sánh với a1       so sánh với a3
          /     \              /     \
         G0     G1            G2     G3
~~~

In the diagram, each leaf corresponds to an insertion interval. Every correct algorithm must have a way to distinguish all four intervals.

## 4. Lower bound via the leaf count of a binary tree

Suppose a deterministic algorithm always finds the correct insertion position for every unsuccessful query. Let \(h\) be the maximum number of comparisons on such a query.

On unsuccessful queries, each comparison has only two outcomes:

\[
x<a_i\quad\text{or}\quad x>a_i.
\]

Therefore, the decision tree restricted to this query set is a binary tree of height at most \(h\).

A binary tree of height \(h\) has at most:

\[
2^h
\]

leaves. This is achieved when every level except the leaf level has two full branches. The search tree must have at least \(n+1\) leaves to distinguish the \(n+1\) insertion intervals. Hence:

\[
2^h\ge n+1.
\]

Taking base-2 logarithm:

\[
h\ge\log_2(n+1).
\]

Since \(h\) is an integer:

\[
\boxed{
h\ge\left\lceil\log_2(n+1)\right\rceil.
}
\]

This is the lower bound on the worst-case number of comparisons of every deterministic algorithm finding insertion positions in the comparison model.

### 4.1. Why must the leaf count be at least \(n+1\)?

Each insertion interval contains queries with the same position answer, while two different intervals have different insertion positions. If two intervals reach the same leaf, the algorithm will return the same position for both, so at least one result is wrong.

Therefore, each interval must be represented by a separate leaf. This is the step connecting the number of cases to distinguish with decision tree size.

### 4.2. Why does this bound apply to the worst case?

A tree having height \(h\) means every root-to-leaf path uses at most \(h\) comparisons. If the tree needs at least \(n+1\) leaves, height cannot be smaller than \(\lceil\log_2(n+1)\rceil\). Thus, there exists at least one query forcing the algorithm to perform at least that many comparisons.

The argument does not point out in advance which query is hard. It proves that one cannot make all queries have paths shorter than the bound.

## 5. Lower bound even when querying only keys present in the sequence

One can pose a narrower problem: we know for certain that \(x\) equals one of the \(n\) keys and only need to return that key's index. When comparing \(x\) with \(a_i\), there are three outcomes, yet the equality branch terminates immediately because the key has been found. The less-than and greater-than branches continue processing the remaining keys.

Let \(S(h)\) be the maximum number of distinct keys that a search tree can correctly identify if every query uses at most \(h\) comparisons.

For \(h=0\), there are no comparisons so no key can be distinguished:

\[
S(0)=0.
\]

At the root node, the algorithm compares with a key \(a_j\):

- The equality branch identifies exactly one key \(a_j\).
- The less-than branch can identify at most \(S(h-1)\) keys.
- The greater-than branch can identify at most \(S(h-1)\) keys.

Therefore:

\[
S(h)\le1+2S(h-1).
\]

Solving by induction:

\[
S(h)\le1+2(1+2S(h-2))
\le\cdots\le2^h-1.
\]

To identify \(n\) keys:

\[
n\le2^h-1.
\]

Hence:

\[
\boxed{
h\ge\left\lceil\log_2(n+1)\right\rceil.
}
\]

Thus, even when considering only successful queries, a comparison-based search algorithm still requires \(\Omega(\log n)\) comparisons in the worst case.

## 6. The lower bound and binary search

Binary search compares the query key with the middle element of the range under consideration:

1. If equal, return the middle position.
2. If smaller, continue only in the left half.
3. If larger, continue only in the right half.

After each unsuccessful comparison, the number of elements still capable of containing the key shrinks by roughly half. After \(k\) times, the number of candidate elements does not exceed roughly \(n/2^k\). For the candidate range to become empty or leave only one case to handle, the number of comparisons is \(O(\log n)\).

Combined with the lower bound:

\[
\Omega(\log n)\le
\text{optimal number of comparisons in the worst case}
\le O(\log n).
\]

Hence:

\[
\boxed{\text{Searching in a sorted sequence has optimal comparison complexity }\Theta(\log n).}
\]

Binary search achieves optimality in asymptotic order within the comparison model. With balanced interval splitting, the decision tree has height \(O(\log n)\); the lower bound tells us no comparison algorithm can achieve \(o(\log n)\) in the worst case.

## 7. Exact bounds and asymptotic bounds

From the binary tree for unsuccessful queries, we have the exact bound:

\[
h_{\min}\ge\lceil\log_2(n+1)\rceil.
\]

In the model of finding insertion positions using binary comparisons, one can construct a balanced tree with \(n+1\) leaves and height \(\lceil\log_2(n+1)\rceil\). Therefore, this bound is achievable for the problem of determining insertion intervals.

In many algorithm analyses, we only need the conclusion:

\[
h_{\min}=\Omega(\log n).
\]

The \(\Omega\) notation ignores constants and small differences from rounding. It tells us the minimum growth rate with input scale.

One should not confuse:

- \(\lceil\log_2(n+1)\rceil\) is a concrete comparison-count bound in the stated model.
- \(\Omega(\log n)\) is an asymptotic statement, not specifying exact comparison counts for each \(n\).
- \(\Theta(\log n)\) indicates there are both an upper bound and a lower bound of the same order.

## 8. Average-case bound under a distribution over query intervals

The worst case assumes we care about the hardest query. In a practical system, query intervals may appear with different probabilities.

Let \(G_i\) be the event that the query lies in the \(i\)-th insertion interval, with:

\[
q_i=P(G_i),\qquad
\sum_{i=0}^{n}q_i=1.
\]

Let \(d_i\) be the number of comparisons on the path to the leaf corresponding to interval \(G_i\). The expected number of comparisons:

\[
\mathbb{E}[C]=\sum_{i=0}^{n}q_i d_i.
\]

The root-to-leaf paths of a binary tree form a prefix code: no path is a prefix of another path. Kraft's inequality gives:

\[
\sum_{i=0}^{n}2^{-d_i}\le1.
\]

A fundamental result of coding theory states that the average code length of a prefix code cannot be smaller than the entropy of the distribution:

\[
\boxed{
\mathbb{E}[C]\ge
H(q)
=-\sum_{i=0}^{n}q_i\log_2q_i.
}
\]

Convention \(0\log_2 0=0\).

### 8.1. Uniformly distributed queries

If all insertion intervals have equal probability:

\[
q_i=\frac1{n+1},
\]

then entropy:

\[
H(q)=\log_2(n+1).
\]

Thus:

\[
\mathbb{E}[C]\ge\log_2(n+1).
\]

In this case, even the average number of comparisons must grow as \(\log n\).

### 8.2. Queries concentrated in one interval

If one interval has very high probability, entropy can be much smaller than \(\log_2(n+1)\). A decision tree can place common intervals at shallow depth and leave rare intervals deeper.

That does not contradict the worst-case bound. An algorithm can be very fast on common queries yet still must have a long path for rare cases.

## 9. Optimal search trees for non-uniform distributions

When query probabilities are known in advance, we can construct an unbalanced decision tree to reduce average cost. The idea is:

- Place high-probability intervals near the root.
- Accept longer paths for rare intervals.
- Preserve the order of intervals in the search tree, because each comparison splits the domain into smaller-than and greater-than parts.

This is the optimal binary search tree problem when successful and unsuccessful query probabilities are given. The optimal tree can be found by dynamic programming in standard models.

Entropy is an information lower bound for average cost. Since a search tree is also constrained by ordering, not every prefix code corresponds to a valid search tree. Therefore, entropy gives a lower bound; it does not automatically provide a search tree achieving that exact value.

## 10. Lower bound for randomized algorithms

A randomized algorithm can pick a random pivot or use random bits to decide comparison order. For a randomized algorithm that **always answers correctly** (zero-error, such as Las Vegas), can it avoid the \(\Omega(\log n)\) lower bound on the worst-case expected number of comparisons?

In the comparison model, the answer is no if we consider the worst-case expected number of comparisons.

Consider the uniform distribution over the \(n+1\) insertion intervals. Fix all random choices of the algorithm beforehand. Because the algorithm is always correct, for each fixed random string, the resulting algorithm must still correctly distinguish the \(n+1\) intervals. By the entropy bound:

\[
\mathbb{E}_{G}[C\mid R=r]\ge\log_2(n+1)
\]

for every fixed random string \(r\) under which the algorithm executes correctly.

Taking expectation next over randomness \(R\):

\[
\mathbb{E}_{R}\mathbb{E}_{G}[C\mid R]
\ge\log_2(n+1).
\]

Swapping the order of expectation:

\[
\mathbb{E}_{G}\mathbb{E}_{R}[C]
\ge\log_2(n+1).
\]

Since the maximum is at least the average, there exists at least one insertion interval whose expected number of comparisons over the algorithm's randomness is at least \(\log_2(n+1)\).

Thus:

\[
\boxed{
\max_G\mathbb{E}_{R}[C(G,R)]
\ge\log_2(n+1).
}
\]

Randomization does not eliminate this comparison lower bound. It can alter the cost distribution across inputs, yet there still exists an input with expected cost at least on the order of \(\log n\).

The seed-fixing argument above applies directly to zero-error algorithms. For Monte Carlo algorithms allowed to answer wrongly with positive probability, a fixed seed can produce a decision tree that is incorrect on some inputs; then one cannot apply the exact-tree argument unchanged for each seed. To prove a bound for algorithms with error, one must state the error level and use a distributional argument such as Yao's theorem or an information bound suited to the error model.

## 11. Adversary argument

Another perspective is to let an adversary maintain the set of insertion intervals still capable of containing the query. Each comparison on an unsuccessful query splits the candidate set into two groups:

- Intervals to the left of the compared element.
- Intervals to the right of the compared element.

The adversary chooses the larger group as the continuing candidate set. After one comparison, the candidate set retains at least half of its previous size, rounded up:

\[
m_{t+1}\ge\left\lceil\frac{m_t}{2}\right\rceil.
\]

Initially \(m_0=n+1\). After \(t\) comparisons, there still remain at least approximately:

\[
\frac{n+1}{2^t}
\]

possible cases. To leave only one case, we need:

\[
2^t\ge n+1.
\]

Hence:

\[
t\ge\lceil\log_2(n+1)\rceil.
\]

This is the interpretation under an adversary strategy: regardless of which element the algorithm chooses to compare, the adversary can always preserve a large group of possible answers until enough comparisons have been made.

## 12. Comparison with linear search

Linear search checks elements one by one:

~~~text
LINEAR-SEARCH(A, x):
    for i = 1 to n:
        if A[i] == x:
            return i
    return NOT_FOUND
~~~

In the worst case, the algorithm performs \(\Theta(n)\) comparisons. It does not exploit the sorted order to eliminate half of the possibilities at each step.

Binary search has:

\[
T_{\text{binary}}(n)=\Theta(\log n),
\]

while linear search has:

\[
T_{\text{linear}}(n)=\Theta(n).
\]

When \(n\) is large and queries are not concentrated at the front of the sequence, binary search has a clear advantage. However, linear search can still be suitable if the sequence is very small, the data does not support random access, or queries frequently match the first element.

## 13. Example of computing the comparison bound

Suppose a sequence has \(n=1.000\) distinct keys. There are \(1.001\) insertion intervals. The lower bound:

\[
h\ge\lceil\log_2(1001)\rceil.
\]

We have:

\[
2^9=512<1001\le1024=2^{10}.
\]

Therefore:

\[
h\ge10.
\]

No comparison algorithm can determine the insertion position for all unsuccessful queries using at most 9 comparisons.

Binary search needs about 10 comparisons in the worst case under this balanced model. When \(n\) doubles, the number of comparisons increases by roughly one, rather than doubling like linear search.

## 14. Finding insertion position versus exact search

Two common goals:

**Searching for a key:** determine whether \(x\) appears and return its position if present.

**Finding insertion position:** return the first index \(i\) such that \(a_i\ge x\), or \(n+1\) if no such element exists.

Finding the insertion position has \(n+1\) possible outcomes for unsuccessful queries. Therefore, the decision tree must have at least \(n+1\) leaves on that query set.

Searching for a key has \(n\) successful outcomes if we consider only queries equal to an element. The recurrence argument \(S(h)\le1+2S(h-1)\) yields the same \(\lceil\log_2(n+1)\rceil\) bound.

In implementations, a `lower_bound` function often finds the insertion position first, then checks whether the element at that position equals \(x\). That final equality check may add one more comparison; this does not change the \(\Theta(\log n)\) order.

## 15. Searching in sequences with duplicate elements

Earlier proofs assumed \(n\) distinct keys. If the sequence has duplicate keys, the number of outcomes to distinguish depends on the goal:

- If only whether value \(x\) appears is needed, the number of distinct values determines the number of key groups.
- If the first or last occurrence position is needed, duplicate groups create boundaries that must be identified.
- If returning any position containing \(x\) is allowed, multiple indices can all be valid answers.

Let \(m\) be the number of distinct values. A bound in terms of the number of value groups typically has the form \(\Omega(\log(m+1))\), depending on output requirements. One should not replace \(n\) with \(m\) or vice versa without precisely specifying the outcomes to distinguish.

## 16. Impact of memory access cost

The \(\Omega(\log n)\) lower bound counts comparisons. To deduce \(O(\log n)\) running time, we usually assume the array supports accessing the middle element in \(O(1)\).

With an array or random-access memory region:

- Computing the middle index takes \(O(1)\).
- Reading the element at that index takes \(O(1)\) in the RAM model.
- Each iteration eliminates roughly half the elements.

Hence, binary search running time is \(O(\log n)\).

With a singly linked list:

- One cannot jump directly to the middle node in \(O(1)\).
- Reaching a middle node requires traversing preceding links.
- The number of comparisons can be \(O(\log n)\), yet the number of node traversals can be \(O(n)\).

Therefore, the comparison lower bound alone does not determine actual time. The data access model must be stated alongside the comparison model.

## 17. When comparisons do not have constant cost

If keys are strings, a lexicographical comparison may need to read many characters. Let \(L\) be the maximum key length; the cost of one comparison can be \(O(L)\) in the worst case.

Binary search then has:

\[
O(L\log n)
\]

time under this simple model, even though it uses only \(O(\log n)\) comparator calls.

If keys have complex structure, one must separate:

- Number of comparison calls.
- Cost of each comparison.
- Cost of reading and decoding keys.
- Memory or external storage access cost.

A lower bound on comparison count remains valid, yet converting it to a time bound requires multiplying or combining with comparison cost according to the specific model.

## 18. Limits of the lower bound in the comparison model

The \(\Omega(\log n)\) bound does not apply to every search algorithm in every computation model. It applies when the algorithm gathers order information only through comparisons.

Some techniques can exploit key-domain structure:

- **Hash tables:** can support \(O(1)\) expected lookup after building an index, under assumptions on the hash function and collision handling.
- **Direct addressing:** if the key domain is small and a table indexed by key value can be allocated, lookup can be \(O(1)\).
- **Integer dictionary structures:** specialized structures can achieve time depending on value-domain size \(U\), such as \(O(\log\log U)\) in certain models and structures.
- **Interpolation search:** can achieve better expected time on numeric data with a suitable distribution, though without an \(O(\log\log n)\) worst-case guarantee for all inputs.

These methods use extra information or operations outside the pure comparison model. They do not refute the lower bound; they solve a problem in a stronger model or under specific data assumptions.

## 19. Preprocessing and multiple queries

The lower bound here considers a single query on an already sorted sequence. If there are multiple queries, a system can invest in preprocessing to build an index.

For example:

- Sorting an unsorted sequence incurs preprocessing cost.
- Building a hash table consumes time and memory.
- Creating a secondary index can reduce accesses for later queries.

When evaluating total cost, one must compute:

\[
T_{\text{total}}
=T_{\text{preprocess}}+
\sum_{j=1}^{q}T_{\text{query},j}.
\]

A structure with faster queries can still be disadvantageous if preprocessing is too expensive or query count \(q\) is too small. A per-query lower bound in the comparison model does not automatically bound the total cost of a system with preprocessing and auxiliary structures.

## 20. Best case, average case, and worst case

Binary search can terminate right at the first comparison if \(x\) equals the middle element. That is the \(O(1)\) best case.

However:

- **Best-case:** there exists a query answered very quickly.
- **Average-case:** depends on the query distribution and choice of search tree.
- **Worst-case:** the hardest query forces the algorithm down the longest path.

The \(\Omega(\log n)\) lower bound speaks about the worst case, or about the average number of comparisons under a uniform distribution over insertion intervals. It does not assert that every query requires \(\Omega(\log n)\).

## 21. Using lower bounds to evaluate algorithms

When designing a search algorithm, one can use lower bounds as a benchmark:

1. Identify the outputs the algorithm must distinguish.
2. Count the input cases having different answers.
3. Determine how many possible outcomes one operation provides.
4. Construct a decision tree or information argument.
5. Deduce the minimum number of steps in the worst case.
6. Compare a specific algorithm against the lower bound.

If the algorithm has an upper bound of the same order as the lower bound, we call it asymptotically optimal in that model. If a gap remains, there may be room for improvement or the cost model may not be suitable.

## 22. Summary table

| Item | Result |
|---|---|
| Number of insertion intervals of \(n\) distinct keys | \(n+1\) |
| Maximum leaves of a binary tree of height \(h\) | \(2^h\) |
| Lower bound for finding insertion position | \(h\ge\lceil\log_2(n+1)\rceil\) |
| Maximum keys identified in \(h\) three-way comparisons | \(2^h-1\) |
| Worst-case lower bound for successful key search | \(h\ge\lceil\log_2(n+1)\rceil\) |
| Average bound with interval distribution \(q_i\) | \(\mathbb{E}[C]\ge-\sum_iq_i\log_2q_i\) |
| Binary search on a random-access array | \(O(\log n)\) comparisons and time |
| Optimal worst-case comparison complexity | \(\Theta(\log n)\) |

## 23. Common mistakes

- **Using element count as leaf count while forgetting insertion intervals.** Finding insertion positions has \(n+1\) unsuccessful outcomes.
- **Assuming a comparison always has three useful branches.** For unsuccessful queries, the equality branch cannot occur so the tree is restricted to a binary tree.
- **Confusing the worst-case lower bound with every query.** Some queries can be answered in \(O(1)\).
- **Using \(\log_3 n\) as an exact bound merely because comparisons have three outcomes.** The equality branch stops immediately while two order branches continue; the tree structure must be accounted for properly.
- **Forgetting the distinct-keys assumption.** If duplicate elements exist, the number of value groups and output requirements must be specified.
- **Concluding \(O(\log n)\) time solely from comparison count.** Assumptions of middle-element access and appropriate comparison cost are needed.
- **Applying the comparison bound to direct addressing or hashing.** Those methods exploit a different computation model or preprocessing.
- **Ignoring query distribution.** Average bounds can depend on the entropy of query intervals.
- **Assuming randomization beats the lower bound.** In the comparison model, there still exists an input with expected comparisons at least \(\Omega(\log n)\).
- **Ignoring preprocessing.** Index construction cost must be counted when comparing multiple queries.

## 24. Procedure for proving a lower bound for a search problem

When encountering another search problem, try this procedure:

1. Clearly write the set of valid inputs and possible answers.
2. Choose an input subset sufficient to yield the lower bound.
3. Determine precisely what information one comparison provides.
4. Construct the decision tree for inputs in the subset.
5. Prove different answers require different leaves.
6. Use the leaf limit by height to bound the number of steps.
7. If considering average case, assign probabilities to leaves and use entropy.
8. If the algorithm is randomized, fix randomness and take expectation.
9. Clearly record the computation model and type of cost being bounded.
10. Compare the lower bound with a specific algorithm to evaluate optimality.

## 25. Self-check exercises

**Question 1.** For \(n\) distinct keys, how many insertion intervals exist for an unsuccessful query?

**Answer:** There are \(n+1\) intervals: before the first key, between each pair of consecutive keys, and after the last key.

**Question 2.** Why is the decision tree for unsuccessful queries a binary tree?

**Answer:** The query does not equal any key in the sequence, so a comparison can only yield less than or greater than.

**Question 3.** What is the worst-case comparison lower bound for finding the insertion position?

**Answer:** At least \(\lceil\log_2(n+1)\rceil\), because a binary tree of height \(h\) has at most \(2^h\) leaves yet must distinguish \(n+1\) intervals.

**Question 4.** Why does searching only over keys present in the sequence still require \(\Omega(\log n)\) comparisons?

**Answer:** A comparison has one terminating equality branch and two continuing less-than/greater-than branches. A tree of height \(h\) identifies at most \(2^h-1\) keys.

**Question 5.** What is the entropy bound for average cost over insertion intervals?

**Answer:** If interval \(i\) has probability \(q_i\), then \(\mathbb{E}[C]\ge-\sum_iq_i\log_2q_i\).

**Question 6.** Why is the comparison lower bound not necessarily a time bound for linked lists?

**Answer:** Binary search requires direct access to the middle element. A linked list must traverse nodes to reach that position, so access cost can be \(O(n)\).

**Question 7.** Is binary search optimal in the comparison model?

**Answer:** Yes in asymptotic order in the worst case: the lower bound is \(\Omega(\log n)\), while binary search achieves upper bound \(O(\log n)\), so complexity is \(\Theta(\log n)\).

---

The comparison bound for searching stems from the number of distinct outcomes an algorithm must distinguish. For \(n\) distinct keys, there are \(n+1\) insertion intervals; a binary decision tree for unsuccessful queries therefore needs height at least \(\lceil\log_2(n+1)\rceil\). Even when considering only successful queries, the three-way structure of comparisons still allows identifying at most \(2^h-1\) keys in \(h\) comparisons. Binary search achieves \(O(\log n)\), so it is asymptotically optimal in the comparison model. When using this bound, one must clearly state assumptions on keys, output, memory access, comparison cost, and whether preprocessing or value-domain-exploiting operations exist.
