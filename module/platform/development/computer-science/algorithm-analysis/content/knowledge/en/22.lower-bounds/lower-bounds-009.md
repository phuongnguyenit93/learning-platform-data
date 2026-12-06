# Information counting and limits of a single query

An algorithm sometimes does not see all the data at once. It must ask questions, read a memory cell, compare two keys, or send queries to an information-providing component. Each query can return only a finite number of outcomes in the given model. Therefore, the number of queries needed is limited by the amount of information the answers can provide.

The information-counting method turns this intuition into a mathematical lower bound. We count the number of cases the algorithm must distinguish, model the queries as a decision tree, and compare the required number of leaves with the maximum number of leaves a tree of given depth can produce.

The resulting lower bound depends on the query model. A question with two answers can distinguish at most two branches; a three-way comparison can have three outcomes; a query returning a large value can reveal more information. Information counting also only tells us a minimum number of queries. It does not automatically prove an algorithm achieves that bound, and sometimes additional adversary or certificate arguments are needed for a stronger bound.

This lesson presents how to count cases needing distinction, prove lower bounds by query branching factor, relate to entropy and expected query counts, and apply them to searching, sorting, and finding the maximum element.

## 1. Learning objectives

After this lesson, you can:

- Identify the input cases an algorithm must distinguish.
- Model a query algorithm using a decision tree.
- Explain why a query with at most \(b\) outcomes creates at most \(b\) branches.
- Derive the \(\lceil\log_b N\rceil\) lower bound when \(N\) cases must be distinguished.
- Distinguish the number of possible outcomes from the actual information of an answer.
- Apply information-counting bounds to comparison-based searching and sorting.
- Recognize when information bounds are weak and require adversary or certificate arguments.
- Use entropy to establish lower bounds for expected query count.
- Clearly state assumptions and limits of the query model.
- Distinguish query count from the total time and memory of an algorithm.

## 2. Query problems and amount of information

### 2.1. Unknown state

Suppose there is an unknown state \(x\) belonging to a finite set:

\[
\mathcal X=\{x_1,x_2,\ldots,x_N\}.
\]

The algorithm must determine that state or find a result sufficient to solve the problem.

For example:

- A secret key lies at one of \(N\) positions.
- An element in an array has a rank to be found.
- The correct order of \(n\) distinct keys is one of \(n!\) permutations.
- An object has a true or false property.
- A vertex is a special vertex in a graph.

If every state in \(\mathcal X\) can lead to a different final answer, the algorithm must distinguish all \(N\) possibilities.

If multiple states yield the same valid output, we only need to distinguish equivalence classes by output. Then the number of cases needing distinction can be smaller than \(N\).

### 2.2. A query is an information measurement

A query \(q\) is a question posed to the data or an information-providing unit. The answer can lie in the set:

\[
R(q)=\{r_1,r_2,\ldots,r_b\}.
\]

If the query has at most \(b\) possible answers, its outcome selects at most one of \(b\) branches.

Examples:

| Query | Possible answers |
|---|---|
| "Is condition \(P\) true?" | True, false |
| Comparing two distinct keys | Less than, greater than |
| Comparing two keys that may be equal | Less than, equal to, greater than |
| Reading a cell holding a bit | 0, 1 |
| Reading a cell holding an integer in range \(0\) to \(M-1\) | At most \(M\) values |
| Asking whether an object belongs to a specified group | Yes, no |

A query with \(b\) distinct outcomes can convey at most:

\[
\log_2 b
\]

bits of information when the outcomes are viewed as equiprobable choices. This is a limit on the number of possibilities distinguished, not an assertion that every actual query provides exactly \(\log_2 b\) bits.

### 2.3. Answers may not be balanced

Suppose the unknown state is chosen uniformly among 100 possibilities. A query splitting the possibility set into two groups of size 50 and 50 can provide nearly one bit of information.

Another query that only separates one case from the remaining 99 cases has two outcomes, yet generally provides less information when answers are viewed under the uniform distribution.

Thus one must distinguish:

- **Maximum branching factor:** number of different answers the query can return.
- **Actual information:** how much the answer reduces uncertainty under the current distribution.

Branch-counting bounds use the maximum number of outcomes to establish a worst-case lower bound. Entropy analysis uses the probabilities of outcomes to establish an expected bound.

## 3. Decision tree of a query algorithm

An algorithm can choose the next query based on prior answers. A decision tree describes this process precisely.

### 3.1. Nodes, branches, and leaves

- Each internal node represents a query.
- Each branch corresponds to a possible answer.
- Each leaf represents the point where the algorithm stops and returns a result.

For example, an algorithm guessing a secret number from 1 to 8 using yes/no questions can ask:

1. Is the secret number less than or equal to 4?
2. Depending on the answer, ask next in the interval 1–4 or 5–8.
3. Continue halving until only one possibility remains.

A binary tree can illustrate:

    Start: {1,2,3,4,5,6,7,8}
                    |
             x <= 4 ?
              /      \
            Yes       No
           /            \
        x <= 2 ?       x <= 6 ?
         /   \          /   \
        Yes   No       Yes   No
        ...    ...     ...    ...

Each path from root to leaf is a sequence of answers. If the algorithm must determine the exact state, each state must lead to a leaf with the correct output for that state.

### 3.2. Why cannot two states share a leaf?

Suppose two states \(x_i\) and \(x_j\) lead to the same sequence of answers. The algorithm observed the same history, so it makes the same subsequent decisions and eventually produces the same output.

If the two states require two different outputs, that shared output cannot be correct for both. Thus, a correct algorithm must produce different answer paths for states that must be distinguished.

This leads to the principle:

> The required number of leaves in the decision tree is at least the number of input cases that must be distinguished.

If the problem only asks for a common property instead of determining the entire state, each leaf can represent multiple states sharing a valid output.

### 3.3. Adaptive queries are still limited by the tree

Choosing a query after seeing prior answers makes the algorithm adaptive. However, adaptivity does not eliminate the branch-counting bound.

Every history-dependent query choice can be represented by a decision tree. The lower bound considers the entire tree, so it already covers the ability to ask different questions on different branches.

## 4. Lower bound by branching factor

Suppose:

- There are \(N\) cases to distinguish.
- Each query has at most \(b\) answers.
- The algorithm always identifies the case correctly.
- Each query counts as one unit.

If the decision tree has maximum depth \(q\), the maximum number of leaves is:

\[
b^q.
\]

To have at least \(N\) leaves:

\[
b^q\ge N.
\]

Taking base-\(b\) logarithm:

\[
q\ge\log_b N.
\]

Since the number of queries is an integer:

\[
\boxed{
q\ge\left\lceil\log_b N\right\rceil.
}
\]

This is the fundamental information-counting lower bound.

### 4.1. Yes/no query case

If each query has only two answers, \(b=2\). Therefore:

\[
\boxed{
q\ge\lceil\log_2 N\rceil.
}
\]

For example, to identify one number among 1,024 possibilities using yes/no questions, at least:

\[
\log_2 1024=10
\]

queries are needed in the worst case.

A balanced halving strategy can achieve exactly 10 questions for 1,024 possibilities, because:

\[
1024=2^{10}.
\]

### 4.2. Three-outcome query case

If each query has at most three answers, the lower bound is:

\[
q\ge\lceil\log_3 N\rceil.
\]

For \(N=81\):

\[
81=3^4,
\]

so at least 4 queries are needed in the worst case.

If a comparison returns less than, equal to, or greater than, we have at most three branches. If keys are assumed distinct, the equality branch cannot occur, and the effective branching factor drops to two.

### 4.3. Branching factor varying by depth

If at depth \(i\), every node has at most \(b_i\) branches, the maximum number of leaves after \(q\) levels does not exceed:

\[
\prod_{i=1}^{q}b_i.
\]

Therefore, if \(N\) cases must be distinguished:

\[
\prod_{i=1}^{q}b_i\ge N.
\]

Taking logarithms:

\[
\sum_{i=1}^{q}\log_2 b_i\ge\log_2 N.
\]

This formula is useful when queries have different numbers of outcomes at different stages.

### 4.4. Trees need not be full

An algorithm can stop early on some branches. The decision tree is then not full at every level.

The \(b^q\) bound still holds because it is the maximum number of leaves of any tree of depth at most \(q\) and maximum branching factor \(b\). A sparser tree can only have fewer leaves.

## 5. Example 1: Guessing a number with yes/no queries

A secret number \(x\) lies in the set:

\[
\{1,2,\ldots,N\}.
\]

We are allowed to ask questions of the form:

\[
\text{“Is }x\le k\text{?”}
\]

Each answer is true or false.

### 5.1. Lower bound

There are \(N\) possibilities to distinguish. Each question has two outcomes. If at most \(q\) questions are needed:

\[
2^q\ge N.
\]

Therefore:

\[
q\ge\lceil\log_2N\rceil.
\]

### 5.2. Halving algorithm

Pick \(k\) near the middle of the current possibility interval.

- If \(x\le k\), keep the left half.
- If \(x>k\), keep the right half.

Each question reduces the remaining possibilities by roughly half. After at most:

\[
\lceil\log_2N\rceil
\]

questions, only one value remains.

Because the algorithm matches the lower bound, the optimal number of queries in the worst case is:

\[
\boxed{\Theta(\log N).}
\]

### 5.3. Limit of the question type

If we are only allowed to ask:

\[
\text{“Does }x=k\text{?”}
\]

then each "no" answer eliminates only one value. In the worst case, \(N-1\) questions may be needed.

The information bound \(\lceil\log_2N\rceil\) remains a lower bound, yet it does not assert that every query set can achieve that bound. To get close to the bound, we need question types capable of splitting the possibility set into balanced groups.

This is an important point: the number of outcomes of a query limits the maximum information, while the structure of permitted questions determines how effectively an algorithm can exploit that information.

## 6. Example 2: Searching in a sorted array

Suppose an array has \(n\) distinct keys and is sorted in ascending order. We must determine the position of the target key or conclude the key is not in the array.

There are \(n+1\) outcomes to distinguish:

- Key is at position 1.
- Key is at position 2.
- ...
- Key is at position \(n\).
- Key does not appear.

A comparison between the target key and an array element has at most three outcomes:

- Less than.
- Equal to.
- Greater than.

Therefore, a decision tree of depth \(q\) must satisfy:

\[
3^q\ge n+1.
\]

Hence:

\[
q\ge\lceil\log_3(n+1)\rceil.
\]

This bound shows at least \(\Omega(\log n)\) comparisons are needed. Binary search uses \(O(\log n)\) comparisons, so it has optimal order complexity:

\[
\boxed{\Theta(\log n).}
\]

The \(\log_3(n+1)\) bound does not assert binary search is optimal in constant factors. It only proves the asymptotic order cannot be lower than \(\log n\).

### 6.1. If the key is guaranteed to exist

If the problem guarantees the target key lies in the array, only \(n\) outcomes must be distinguished:

\[
3^q\ge n.
\]

Therefore:

\[
q\ge\lceil\log_3n\rceil.
\]

Changing between \(n\) and \(n+1\) does not alter the asymptotic order, yet reflects the problem's exact outcome set.

### 6.2. Why must the sorted-array assumption be stated?

If the array is not sorted and the algorithm can only read one cell at a time, a cell-read query reveals the value at that cell without allowing inference about other cells.

To conclude a key does not appear, the algorithm may have to inspect all \(n\) cells in the worst case. If one unread cell remains, an adversary can place the target key at that cell.

Therefore, the same search goal under different data models can lead to different lower bounds:

- Sorted array, comparison queries: \(\Theta(\log n)\).
- Unsorted array, cell-read queries: \(\Theta(n)\) in the worst case.

A lower bound is always tied to the information the model allows the algorithm to observe.

## 7. Example 3: Lower bound for comparison sorting

There are \(n\) distinct keys. A sorting algorithm is only allowed to learn order between keys via comparisons.

There are:

\[
n!
\]

possible input permutations. Because keys are distinct, each permutation demands a different output order. The algorithm must distinguish all \(n!\) cases.

A comparison has at most three outcomes:

- First key is less than second key.
- Two keys are equal.
- First key is greater than second key.

With distinct keys, equality does not occur, so each comparison actually has at most two branches. Using the two-branch bound:

\[
2^q\ge n!.
\]

Hence:

\[
q\ge\log_2(n!).
\]

Using Stirling's approximation:

\[
\log_2(n!)
=
n\log_2 n-\Theta(n).
\]

Therefore:

\[
\boxed{q=\Omega(n\log n).}
\]

Mergesort and heapsort have \(O(n\log n)\) comparisons, thus matching the lower bound in order within the comparison sorting model.

### 7.1. Why not use \(3^q\) for distinct keys?

If keys are distinct, comparisons cannot return "equal." The decision tree only needs at most two branches at each node.

If keys can repeat, equality outcomes can appear. However, sorting with duplicate keys can have fewer than \(n!\) distinct orders, depending on multiplicities. The bound needs to be computed by the number of input cases whose outputs must be distinguished.

### 7.2. Why does this bound apply only to comparison sorting?

If keys are integers in a small range or have special structure, an algorithm can exploit values directly instead of asking only pairwise order relations between two keys.

Counting sort, radix sort, and bucket sort use other assumptions about key domain or data representation. They do not contradict the \(\Omega(n\log n)\) bound, because that bound is for the comparison-only model.

## 8. Example 4: Finding the maximum element and the limit of information counting

Given \(n\) distinct elements. We need to identify the maximum element using comparisons.

There are \(n\) possibilities for the identity of the maximum element. Each comparison has two outcomes when elements are distinct. Information counting only yields:

\[
q\ge\lceil\log_2n\rceil.
\]

Yet this bound is weak. In reality, at least \(n-1\) comparisons are needed.

### 8.1. Adversary argument

In a comparison between two elements, the loser definitely cannot be the maximum. The winner can still be the maximum.

Initially, all \(n\) elements can be the maximum. After each comparison, at most one candidate is eliminated from being the maximum.

To leave only one candidate, at least \(n-1\) elements must be eliminated:

\[
\boxed{q\ge n-1.}
\]

The linear scan algorithm compares the current element with the temporary maximum, using exactly \(n-1\) comparisons. Therefore the bound is tight.

### 8.2. Takeaway

Information counting asks how many possibilities must be distinguished. Adversary arguments ask how many candidates each query can eliminate or how much evidence it creates.

Information bounds can be very useful, yet are not always the strongest. When a query eliminates only a few possibilities or when the result needs a specific certificate, adversary arguments can yield a better bound.

## 9. Entropy and expected number of queries

Branch-counting bounds typically examine the maximum number of queries in the worst case. If inputs have a probability distribution, we can establish a bound on the expected number of queries using entropy.

### 9.1. Entropy of an unknown state

Suppose state \(X\) has possibilities \(x_1,\ldots,x_N\) with probabilities:

\[
P(X=x_i)=p_i.
\]

The entropy of \(X\), measured in bits, is:

\[
H(X)=-\sum_{i=1}^{N}p_i\log_2p_i.
\]

If all states are equiprobable:

\[
p_i=\frac1N,
\]

then:

\[
H(X)=\log_2N.
\]

If one state has very high probability, entropy can be smaller than \(\log_2N\), because average uncertainty is lower.

### 9.2. Lower bound for expected binary queries

Suppose each query has two answers and the algorithm must identify the state exactly.

The answer string terminating at each leaf forms a prefix code: no answer string of one leaf is a prefix of another leaf's string, because the algorithm has already stopped at the leaf.

By the coding inequality, the average length of a prefix code cannot be smaller than the entropy of the state:

\[
\boxed{E[Q]\ge H(X).}
\]

If \(X\) is equiprobable across \(N\) states:

\[
E[Q]\ge\log_2N.
\]

This bound applies to the expected number of queries under the stated distribution, with exact identification required and appropriate coding assumptions.

### 9.3. Queries with at most \(b\) outcomes

If each query has at most \(b\) answers, each answer carries at most \(\log_2b\) bits. Therefore:

\[
\boxed{
E[Q]\ge\frac{H(X)}{\log_2b}.
}
\]

When \(b=2\), we recover:

\[
E[Q]\ge H(X).
\]

This bound states that the total information to gather is at least the entropy of the state, while each query can provide only a finite amount of information.

### 9.4. Unbalanced queries can cost more

If a query splits possibilities into very unbalanced groups, the common answer may not reduce uncertainty much.

For example, with 8 equiprobable states:

- A query splitting 4 and 4 can provide 1 bit.
- A query splitting 1 and 7 has answer entropy lower than 1 bit.

Therefore, to reduce the expected number of queries, an algorithm usually wants to choose questions balanced under the current probability distribution.

## 10. Entropy analysis via the chain rule

Let \(T\) be the entire sequence of answers the algorithm receives. If the algorithm identifies \(X\) exactly, then \(T\) must contain enough information to determine \(X\). For a deterministic decision tree and exact output:

\[
H(X\mid T)=0.
\]

Hence:

\[
H(X)=I(X;T)=H(T).
\]

One can decompose the entropy of the answer sequence by the chain rule:

\[
H(T)
=
\sum_{t\ge1}
P(Q\ge t)\,
H(Y_t\mid Y_1,\ldots,Y_{t-1},Q\ge t),
\]

where \(Y_t\) is the \(t\)-th answer.

Each query has at most \(b\) outcomes, so the conditional entropy of the answer does not exceed:

\[
\log_2b.
\]

Hence:

\[
H(X)
\le
\log_2b\sum_{t\ge1}P(Q\ge t).
\]

Since:

\[
E[Q]=\sum_{t\ge1}P(Q\ge t),
\]

we have:

\[
H(X)\le E[Q]\log_2b.
\]

Therefore:

\[
E[Q]\ge\frac{H(X)}{\log_2b}.
\]

This argument clearly shows why the entropy bound applies to adaptive queries: the \(t\)-th question can depend on prior answers, yet each answer still has entropy at most \(\log_2b\).

## 11. Worst-case bounds and expected bounds

The two bound forms answer two different questions.

| Bound form | Quantity | Main assumption |
|---|---|---|
| Leaf counting | Maximum query count | \(N\) cases to distinguish, at most \(b\) branches per query |
| Entropy | Expected query count | Input has a probability distribution and algorithm identifies exactly |
| Adversary | Queries needed to eliminate candidates or build certificate | Adversary can retain uneliminated cases |
| Distributional bound | Average cost under specific distribution | Input distribution is clearly specified |

Under the uniform distribution, entropy is \(\log_2N\). Yet an algorithm can have an average query count smaller than the worst-case bound because common states are handled quickly while rare states need more queries.

### 11.1. Skewed distribution example

Suppose there are 4 states:

\[
P(X=1)=\frac12,\quad
P(X=2)=P(X=3)=P(X=4)=\frac16.
\]

Entropy is:

\[
H(X)
=
-\frac12\log_2\frac12
-3\cdot\frac16\log_2\frac16.
\]

Hence:

\[
H(X)=\frac12+\frac12\log_2 6
\approx1.792\text{ bits}.
\]

Therefore, the expected number of binary queries cannot be lower than about 1.792. This bound is smaller than 2 bits, which is the entropy of 4 equiprobable states.

State 1 has high probability so a good decision tree can place it at shallow depth, while rarer states lie deeper.

## 12. How much information can one query reveal?

The question "how many bits per query?" must be answered according to the model.

### 12.1. Binary answers

A yes/no query has at most two outcomes, so the maximum amount of information is 1 bit.

For example: a bit test, a membership question, or a comparison having only two outcomes in the distinct-keys model.

### 12.2. Multi-valued answers

If a query returns one of \(b\) labels, the maximum amount of information is:

\[
\log_2b
\]

bits.

If the labels are not equally likely, the actual entropy of the answer can be smaller.

### 12.3. Queries returning a large value

A memory-cell read can return an integer in a range of \(M\) values. In the ideal case, one answer can distinguish at most \(M\) cases and carry at most \(\log_2M\) bits.

If a memory cell holds a real number with finite precision of \(w\) bits, the number of representable values is finite and the maximum information is limited by that bit count.

If the model allows a query to return an exact real number with infinite precision or an object containing arbitrary amounts of data, the number of outcomes can be infinite. Then the \(\log_bN\) bound with finite \(b\) no longer applies directly. Answer length, precision, or reading cost must be bounded.

### 12.4. Queries with different costs

If query \(q_i\) has cost \(c_i\), counting queries may not reflect total resources.

For example:

- A network query may take tens of milliseconds.
- A RAM read can be very cheap.
- A database query can return many records.
- A comparison can have varying costs depending on data type.

When costs differ, we must model total cost:

\[
C=\sum_{i=1}^{Q}c_i.
\]

Query-count bounds remain useful, yet establishing a time bound requires relating per-query cost to the machine or system model.

## 13. Adaptive queries and information limits

An algorithm can choose the next question based on earlier answers. That helps ask questions suited to the remaining possibilities.

However:

- A query cannot create more branches than the model permits.
- An unbalanced answer may eliminate few cases.
- Asking the same question again provides no new information if data has not changed.
- A history-dependent query still resides within the decision tree.
- Choosing good questions can match the lower bound, yet does not make the lower bound vanish.

### 13.1. Example: binary search

Binary search is an adaptive strategy. Each answer decides the next half-segment to search.

Its decision tree has height \(O(\log n)\), matching the \(\Omega(\log n)\) lower bound in the comparison-search model on sorted arrays.

### 13.2. Example: asking value by value

If one is only allowed to ask "does the value equal \(k\)?", after each wrong answer only one candidate is eliminated. An adaptive strategy cannot turn this weak query type into a halving query.

Therefore, query interface design is an important part of query complexity.

## 14. Lower bounds for randomized algorithms

A randomized algorithm can choose queries based on internal coin flips. One must state clearly which type of guarantee is under consideration.

### 14.1. Zero-error randomized algorithms

If the algorithm must always be correct, we can fix its random string. For each fixed random string, the algorithm becomes a deterministic decision tree.

If all inputs must be solved correctly, each such tree must have enough leaves to distinguish the required cases. Hence the worst-case lower bound on query count still constrains runs with a correctness guarantee.

For expected bounds, one can take expectation over inputs and randomness, then use the entropy bound if the algorithm can be viewed as deterministically correct under each valid random string.

### 14.2. Algorithms with error probability

If the algorithm is allowed to answer wrongly with small probability, one leaf can represent multiple states with a certain error level. The "each state needs a separate leaf" argument no longer applies directly.

In this case, stronger tools are needed, such as:

- Fano's inequality to relate error to the amount of information needed.
- Distributional lower bounds via Yao's principle.
- Adversary arguments or distinguishing two distributions.
- Specialized lower bounds for noisy/faulty query models.

One should not apply leaf bounds of always-correct algorithms to an algorithm with error without adjusting the argument.

## 15. Information bounds and adversary bounds complement each other

Information counting is usually fast and general. However, it looks only at the number of cases to distinguish and the maximum outcomes of each query.

Adversary arguments can exploit the fact that an answer only eliminates a few candidates or does not yet create enough evidence.

| Problem | Information-counting bound | Stronger or better-suited bound |
|---|---|---|
| Guessing one of \(N\) values via binary group-splitting queries | \(\Omega(\log N)\) | Can achieve \(\Theta(\log N)\) |
| Searching a sorted array by comparisons | \(\Omega(\log n)\) | Binary search achieves \(\Theta(\log n)\) |
| Sorting \(n\) distinct keys by comparisons | \(\Omega(n\log n)\) | Mergesort/heapsort achieve the same order |
| Finding the maximum element among \(n\) elements | Only \(\Omega(\log n)\) | Adversary/certificate gives \(n-1\) |
| Searching a key in an unsorted array by cell reads | Counting possible outcomes may be insufficient | Adversary gives \(\Omega(n)\) reads in the worst case |

A good proof strategy usually starts with an information bound, then checks whether it is strong enough. If the bound is still far from the best algorithm, look for an invariant, a certificate, or an adversary capable of retaining many possibilities after each query.

## 16. Assumptions to check before using counting bounds

Before writing the inequality, determine:

1. What is the set of valid states or inputs?
2. How many cases must be distinguished?
3. Does the problem require identifying the entire state or only a property?
4. What is a query allowed to ask?
5. At most how many distinct answers does a query have?
6. Are answers bounded in length or precision?
7. Do queries have equal costs?
8. Must the algorithm always be correct or is an error probability allowed?
9. Are we considering worst-case queries or expected queries?
10. Does the input have any probability distribution?
11. Are there assumptions on distinct keys, sorted data, or value ranges?
12. Can the considered bound be achieved by a concrete query strategy?

Omitting one assumption can make the bound wrong or apply only to a narrower model than intended.

## 17. Procedure for proving a lower bound via information counting

One can use the following procedure:

**Step 1: Identify cases needing distinction.**

Count the number of inputs or states that can require different outputs. Call that count \(N\).

**Step 2: Identify the query unit.**

Clearly state whether a query is a comparison, a cell read, a membership question, or an oracle query.

**Step 3: Count maximum answers.**

Let the maximum number of distinct outcomes be \(b\). If outcome counts vary, record limits by stage.

**Step 4: Model the decision tree.**

Explain why every correct case must end at an appropriate leaf and two cases with different outputs cannot share a leaf.

**Step 5: Count leaves.**

If height is \(q\), the number of leaves does not exceed \(b^q\).

**Step 6: Set up the inequality.**

\[
b^q\ge N.
\]

**Step 7: Solve for the lower bound.**

\[
q\ge\lceil\log_bN\rceil.
\]

**Step 8: Compare with algorithms.**

If an algorithm using \(O(\log_bN)\) queries exists, we can conclude query order is optimal. If not, the lower bound only indicates a minimum limit.

**Step 9: Check model limits.**

State assumptions such as finite query outcomes, exact answers, and zero-error requirements.

## 18. Self-check exercises

### Exercise 1: Binary queries

There are 512 equiprobable states. Each query has two answers. At least how many queries are needed in the worst case?

**Solution.**

\[
q\ge\lceil\log_2 512\rceil=9.
\]

### Exercise 2: Three-outcome queries

An algorithm must distinguish 100 cases. Each query has at most three outcomes. What is the lower bound on query count?

**Solution.**

\[
q\ge\lceil\log_3 100\rceil=5,
\]

because \(3^4=81<100\) and \(3^5=243\ge100\).

### Exercise 3: Comparison sorting

Why does sorting \(n\) distinct keys require \(\Omega(n\log n)\) comparisons?

**Solution.** There are \(n!\) input orders to distinguish. With distinct keys, each comparison has at most two outcomes. Hence \(2^q\ge n!\), implying \(q\ge\log_2(n!)=\Omega(n\log n)\).

### Exercise 4: Finding the maximum element

Information counting for \(n\) candidates gives only an \(\Omega(\log n)\) bound. Why is the actual bound \(n-1\)?

**Solution.** Each comparison eliminates at most one element from candidacy as maximum. \(n-1\) candidates must be eliminated, so at least \(n-1\) comparisons are needed.

### Exercise 5: Balanced questions

With 8 equiprobable states, does a query splitting 4/4 or 1/7 provide more expected information?

**Solution.** A query splitting 4/4 has two outcomes with probability \(1/2\), so answer entropy is 1 bit. A query splitting 1/7 has entropy lower than 1 bit.

### Exercise 6: Unsorted search

An unsorted array has \(n\) elements. The algorithm is only allowed to read one cell per query. Why does searching for an absent key have an \(\Omega(n)\) lower bound?

**Solution.** If an unread cell remains, an adversary can place the target key at that cell without changing any seen answers. Thus to conclude the key is absent, the worst case must read all \(n\) cells.

### Exercise 7: Skewed entropy

One state has probability \(1/2\), and the remaining three states each have probability \(1/6\). What is the entropy?

**Solution.**

\[
H(X)
=
-\frac12\log_2\frac12
-3\cdot\frac16\log_2\frac16
\approx1.792\text{ bits}.
\]

Therefore the expected number of binary queries is at least roughly 1.792.

### Exercise 8: Query returning an integer

A query returns one of 256 possible values. What is the maximum information in bits by branching factor?

**Solution.**

\[
\log_2 256=8\text{ bits}.
\]

This is the maximum limit; actual entropy can be lower if outcomes are not equiprobable.

### Exercise 9: Query with infinite answers

A model allows a query to return an exact real number with infinitely many digits. Can the \(b^q\) bound with finite \(b\) be applied directly?

**Solution.** No. Precision, answer length, or reading cost must be bounded. Otherwise, a single answer could encode unbounded information in the abstract model.

## 19. Conclusion

Information counting establishes lower bounds by comparing the number of cases needing distinction with the number of branches each query can create. If there are \(N\) cases and each query has at most \(b\) outcomes, every always-correct algorithm requires at least:

\[
\left\lceil\log_bN\right\rceil
\]

queries in the worst case.

Decision trees also describe adaptive algorithms. Entropy extends the argument to expected query counts when inputs have a distribution. Search and sort examples show information bounds can match optimal algorithms, whereas the maximum-finding problem shows branch counting is sometimes weak and requires adversary arguments.

Every bound depends on the query model: permitted question types, number of outcomes, answer precision, cost, and correctness requirements. A lower bound on query count is also not automatically a lower bound on total time if per-query cost or post-query processing has not been modeled.
