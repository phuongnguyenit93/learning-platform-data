# Adversary arguments and deferring information

The adversary method proves lower bounds by viewing the algorithm as a questioner and constructing answers so that the algorithm is forced to perform many operations. The adversary may not answer arbitrarily: every answer must be consistent with at least one valid input. The key idea is **deferring information**. After each question, many inputs still remain compatible with what the algorithm has observed; the algorithm cannot yet conclude correctly until enough of those possibilities are eliminated.

In the comparison model, one comparison reveals only the relation between two keys. Before enough information is gathered, multiple total orders remain compatible with the seen outcomes. A decision tree represents this process: each internal node is a question, each branch is an outcome, and each leaf is a conclusion the algorithm can return. If a problem has many distinct output outcomes, the algorithm needs enough leaves to distinguish them; from the leaf count we derive the required depth.

This lesson belongs to the **Lower Bounds** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also studies lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. The lesson focuses on constructing valid adversaries, maintaining candidate sets, deferring decisions, and using comparison graphs and decision trees to prove lower bounds.

## 1. Which question does a lower bound answer?

Upper-bound analysis tells us at most how much work an algorithm needs. Lower-bound analysis asks the opposite: given a computation model and input assumptions, every correct algorithm must perform at least how much work in the case under consideration?

For example:

- Searching for a key in an unsorted array requires \(\Omega(n)\) checks in the worst case.
- Sorting \(n\) distinct keys by comparison requires \(\Omega(n\log n)\) comparisons in the worst case.
- Finding the maximum element among \(n\) elements requires at least \(n-1\) comparisons.

A lower bound is meaningful when it clearly specifies:

1. The problem and set of valid inputs.
2. The computation model, such as the comparison model.
3. The cost unit being counted.
4. The type of guarantee: worst-case, average-case, amortized, or expected.
5. An argument showing every correct algorithm in the model must pay that cost.

One cannot conclude a problem needs \(\Omega(n\log n)\) in all models merely from a proof dedicated to comparison-based sorting algorithms. If exploiting a bounded integer key domain or special operations is allowed, the bound can change.

## 2. Intuition of the adversary method

Imagine the algorithm asking questions about the input. The adversary answers each question so that:

- The answer is valid under the rules of the problem.
- Earlier and later answers do not contradict.
- After the answer, at least one valid input consistent with the entire history still remains.
- Whenever possible, many different inputs remain so the algorithm does not yet know the answer.

The adversary does not need to know the entire input beforehand. In the proof, the adversary can maintain a set of remaining feasible inputs and shrink that set as the algorithm asks questions.

When the algorithm stops, if two inputs producing the exact same observation history yet demanding two different outputs still remain, the algorithm cannot be correct on both. Hence the algorithm must keep asking until the history sufficiently distinguishes the relevant possibilities.

This is the meaning of deferring information: not revealing relations or properties that do not yet need to be decided, as long as all answers can still be extended into a valid input.

## 3. The adversary game model

An adversary proof typically has the components:

- **Algorithm:** chooses the next question or operation based on answers already received.
- **Adversary:** chooses the answer for the current question according to a defined strategy.
- **Proof state:** describes the inputs still consistent with the history.
- **Consistency condition:** the state always contains at least one valid input.
- **Termination condition:** determines when the algorithm has enough information to answer correctly.
- **Cost:** number of questions, comparisons, or operations forced before the termination condition is reached.

A round can be described as follows:

~~~text
state = all valid inputs
cost = 0

while algorithm has not determined the answer:
    query = algorithm.choose_query(history)
    answer = adversary.choose_consistent_answer(state, query)
    state = inputs_consistent_with(state, query, answer)
    assert state is not empty
    history.append(query, answer)
    cost += query_cost

return lower_bound(cost)
~~~

This is an argument framework, not code run on concrete data. A complete proof must describe the exact `state`, valid answers, and why the algorithm cannot yet stop.

## 4. Candidate set and observation history

Let \(U\) be the set of all valid inputs. After \(t\) questions and answers, set:

\[
S_t=\{x\in U:x\text{ is consistent with the entire history after }t\text{ questions}\}.
\]

We call \(S_t\) the remaining candidate set.

Initially:

\[
S_0=U.
\]

After each question, the adversary chooses an answer such that:

\[
\varnothing\neq S_{t+1}\subseteq S_t.
\]

If the algorithm needs to output a result \(f(x)\), it can only stop when all inputs in the candidate set give the same result:

\[
\forall x,y\in S_t,\quad f(x)=f(y).
\]

If there exist \(x,y\in S_t\) such that \(f(x)\neq f(y)\), the same history remains compatible with two different answers. A deterministic algorithm cannot pick one output that is right for both.

This condition is the foundation of many information-based lower bound proofs.

## 5. The adversary must be consistent with one fixed input

In a lower bound proof for a deterministic algorithm, the adversary is often described as if answering online. However, the adversary must not produce a sequence of answers that no input could generate.

We need to prove after every history prefix:

\[
S_t\neq\varnothing.
\]

When the algorithm stops, pick an input \(x^\star\in S_t\). All answers the adversary gave are consistent with the fixed input \(x^\star\). Thus, there exists an actual input on which the algorithm was forced to perform at least the proved number of operations.

This is the transition from an adaptive game to a valid worst-case input.

Without proving consistency, an adversary might accidentally answer \(a<b\) at one step and \(b<a\) at another. Such a contradictory history proves no lower bound for any real input.

## 6. Deferring information in the comparison model

In the comparison model, the algorithm does not directly read key values. It only asks questions such as:

\[
x_i<x_j?
\]

Each answer provides an order relation between two keys. After several comparisons, we often know only a partial order, not yet a total order.

A total order compatible with the known relations is called a linear extension of that partial order.

For example, if it is already known that:

\[
a<b,\qquad a<c,
\]

then both orders:

\[
a<b<c
\]

and:

\[
a<c<b
\]

remain consistent. The algorithm does not yet know whether \(b\) or \(c\) is larger.

The adversary defers deciding the relation between \(b\) and \(c\) until the algorithm actually compares them or other relations force that order to be determined.

## 7. Foundational example: finding the maximum element

Given \(n\) distinct elements:

\[
A=\{a_1,a_2,\ldots,a_n\}.
\]

We need to find the maximum element using pairwise comparisons.

Result:

\[
\boxed{\text{At least }n-1\text{ comparisons are needed.}}
\]

This is a tight lower bound because a tournament algorithm can find the maximum element using exactly \(n-1\) comparisons.

### 7.1. Comparison-graph argument

Create an undirected graph:

- Each element is a vertex.
- Connect two vertices if the algorithm has compared the two corresponding elements.

If the comparison graph is not yet connected, it has at least two connected components. There is no comparison between the two components, so we can shift the values of one component above or below the other component without changing any observed comparison outcome.

Therefore, if the graph is disconnected, the same comparison history remains compatible with inputs where the maximum element lies in different components. The algorithm cannot yet determine the maximum element with certainty.

To be able to determine the maximum element, the comparison graph must be connected.

A connected undirected graph on \(n\) vertices requires at least \(n-1\) edges. Each comparison creates at most one edge, so:

\[
\boxed{C(n)\geq n-1.}
\]

### 7.2. Information-deferring view

Initially each element can be the maximum element. When comparing two elements from two unrelated components, the outcome only establishes a relation between the two groups. While the components are not all connected, groups capable of containing the maximum value still remain.

The adversary can keep the relative order between mutually uncompared groups undetermined. The algorithm must establish enough links so that every element can be proved smaller than another element via comparison paths.

This is an example of an adversary deferring relations between parts of the input.

### 7.3. Why cannot we just count direct losers?

An element can be proved not to be the maximum through a chain of relations:

\[
a>b,\qquad b>c
\quad\Longrightarrow\quad a>c.
\]

Thus, not every element needs to be compared directly with the winner. Graph connectivity and transitivity of the order relation explain exactly why \(n-1\) comparisons remain a lower bound.

## 8. Example: searching in an unsorted array

Given an array of \(n\) elements and a key \(x\). The algorithm needs to determine whether \(x\) appears.

Without information about order or structure of the array, an element check only tells whether one position equals \(x\).

The adversary can answer "not equal to \(x\)" for each position the algorithm inspects, as long as at least one unchecked position capable of holding \(x\) remains.

If the algorithm stops after checking fewer than \(n\) positions and concludes \(x\) is absent, another input can place \(x\) at an unchecked position. The observation history remains identical yet the answer differs.

Therefore, to conclude \(x\) is not found, the algorithm must check all \(n\) positions in the worst case:

\[
\boxed{C_{\mathrm{search}}(n)=\Omega(n).}
\]

If \(x\) is present, the adversary can place it at the last position in the algorithm's inspection order, forcing the algorithm to perform \(n\) checks before finding it.

Linear scan uses at most \(n\) checks, so the lower bound is tight in this model.

## 9. Searching in a sorted array

If the array is sorted in ascending order, each comparison with key \(x\) can eliminate a large portion of the remaining feasible positions.

There are \(n+1\) possible insertion positions for \(x\): before the first element, between two consecutive elements, or after the last element. The algorithm needs to distinguish these positions if the task is to determine the exact insertion position.

If \(x\) is known beforehand to differ from all keys in the array, each comparison has two outcomes: \(x\) is smaller than or larger than the examined key. A binary decision tree of depth \(h\) has at most \(2^h\) leaves. Since \(n+1\) positions must be distinguished:

\[
2^h\geq n+1
\quad\Longrightarrow\quad
h\geq\log_2(n+1).
\]

If \(x\) can equal a key, a comparison has at most three outcomes: less than, equal to, or greater than. Then a ternary tree is used:

\[
3^h\geq n+1
\quad\Longrightarrow\quad
h\geq\log_3(n+1).
\]

Both give an \(\Omega(\log n)\) bound. Binary search achieves \(O(\log n)\), so the lower bound has the right asymptotic order.

If the task is only to find whether the key exists, there are only two outputs. However, the adversary can maintain a contiguous interval of positions that can still contain the key. After each comparison, it chooses the remaining branch with more positions; the number of remaining possible positions shrinks by at most a constant factor. Thus \(\Omega(\log n)\) comparisons are needed in the worst case.

## 10. Comparison sorting: the \(\Omega(n\log n)\) lower bound

Consider \(n\) distinct keys and an algorithm permitted to access key order only through pairwise key comparisons.

There are:

\[
n!
\]

different input orders. Each permutation may require a different output order according to element identities.

A correct sorting algorithm must distinguish enough cases to determine the input permutation and output the correct ascending order.

### 10.1. Comparison decision tree

We represent the algorithm by a decision tree:

- Each internal node represents a comparison.
- The left branch can be outcome \(a<b\).
- The right branch can be outcome \(a>b\).
- Each leaf represents a comparison history and a sorted outcome.

Because keys are distinct, one leaf cannot represent two different input permutations that the algorithm has not distinguished: if so, the algorithm would follow the same path in the tree and output the same order, thus erring on at least one permutation.

Therefore the tree needs at least \(n!\) leaves.

### 10.2. Counting leaves

A binary tree of maximum depth \(h\) has at most:

\[
2^h
\]

leaves. Because at least \(n!\) leaves are needed:

\[
2^h\geq n!.
\]

Taking base-2 logarithm:

\[
\boxed{h\geq\log_2(n!).}
\]

### 10.3. Using Stirling's formula

By Stirling's formula:

\[
n!\approx\sqrt{2\pi n}\left(\frac ne\right)^n.
\]

Taking the logarithm:

\[
\log_2(n!)
=n\log_2 n-(\log_2 e)n+O(\log n).
\]

Because \(\log_2 e\) is a constant:

\[
\boxed{\log_2(n!)=\Omega(n\log n).}
\]

Therefore every comparison-based sorting algorithm needs:

\[
\boxed{\Omega(n\log n)}
\]

comparisons in the worst case.

Merge sort and heapsort have an \(O(n\log n)\) upper bound, thus achieving asymptotic optimality in the comparison model.

## 11. Deferring a total order during sorting

A more direct way to view the sorting lower bound is that the adversary retains a partial order after each comparison.

For example, the algorithm has learned:

\[
a<b,\qquad c<d.
\]

Yet the relations between \(a,c\), \(a,d\), \(b,c\), and \(b,d\) are unknown. There are multiple total orders consistent with the two known relations.

Each additional comparison can eliminate some remaining possible total orders. The adversary answers so that the outcome remains consistent with at least one total order.

The algorithm can only output the result when every remaining compatible total order leads to the same sorted order.

If two different orders remain, the algorithm cannot know in what order to place the undistinguished elements.

Decision trees count all cases needing distinction; adversary arguments describe how information is revealed step by step. The two views complement each other.

## 12. How much information does each comparison provide?

A comparison between two distinct keys has two outcomes:

\[
a<b\quad\text{or}\quad a>b.
\]

Therefore, in a binary decision tree, one comparison creates at most two branches. After \(h\) comparisons, the maximum number of outcome histories is \(2^h\).

If a problem must distinguish \(M\) input cases having different outcomes, we have:

\[
2^h\geq M
\quad\Longrightarrow\quad
h\geq\log_2 M.
\]

This is the basic information principle of lower bounds in the decision model.

If a query has more than two outcomes, the maximum branching factor changes. If each query has no more than \(b\) outcomes, a tree of depth \(h\) has at most \(b^h\) leaves, so:

\[
\boxed{h\geq\log_b M.}
\]

One must use the number of outcomes possible in the real model. One must not assume every operation provides only one bit if it has multiple outcome branches.

## 13. Distinguishable outputs and number of cases to identify

In leaf-counting proofs, one must determine precisely which input cases must lead to different conclusions.

The number of inputs is not always equal to the required number of leaves. Multiple inputs can share the same required output.

For example:

- For finding the maximum element, many input permutations can have the same maximum element by identity.
- For sorting distinct keys, each permutation of input identities creates a different output order.
- For existence checking, the output is only yes or no, yet the algorithm may still need many questions to separate inputs belonging to the two groups.

Therefore, before counting leaves, one must prove whether two inputs grouped into the same leaf can share a valid common answer.

## 14. The adversary and the comparison graph

The comparison graph is a way to represent gathered information:

- Vertices are elements.
- A directed edge \(a\to b\) represents knowing \(a<b\).
- A path \(a\leadsto b\) allows deducing \(a<b\) by transitivity.

If the graph has a directed cycle, the comparison history is contradictory and cannot come from distinct keys with a total order.

A valid adversary must maintain a graph with no directed cycles. When adding a new relation, it must ensure no cycle is created.

In many proofs, the adversary can answer according to a total order currently consistent with the graph. Later, when needed, it picks another order still consistent with the already-announced relations.

This is the formalization of leaving the order between uncompared elements "undecided."

## 15. Adaptive adversary and oblivious adversary

Two common concepts:

**Adaptive adversary:** chooses the next answer or request based on the algorithm's prior actions and observations.

**Oblivious adversary (or fixed input):** chooses an input before the algorithm begins, without adjusting the input based on random choices during execution.

For deterministic algorithms, an adaptive adversary strategy can be used to construct a worst-case input if every answer is proved consistent with a fixed input.

For randomized algorithms, more care is needed. If the adversary is allowed to see the algorithm's random bits before choosing the input, that model is stronger than the case where the input is fixed before the algorithm flips coins.

One must not use a proof against a strong adaptive adversary to conclude directly about a randomized algorithm against a fixed input if the problem model does not allow the adversary to observe randomness.

## 16. Lower bounds for randomized algorithms and Yao's principle

A standard way to prove lower bounds for randomized algorithms is using Yao's minimax principle.

Idea:

1. Choose a distribution \(\mathcal D\) over valid inputs.
2. Prove every deterministic algorithm has expected cost at least \(L\) when the input is drawn from \(\mathcal D\).
3. Deduce every randomized algorithm has an input on which its expected cost over randomness is at least \(L\).

Intuitive reason: a randomized algorithm is a distribution over deterministic algorithms, corresponding to fixing random bits in advance. If every deterministic algorithm has expectation at least \(L\) under \(\mathcal D\), then the average over both inputs and random bits is also at least \(L\). Since an average over inputs cannot exceed every individual value, there must exist at least one input with expected cost over randomness at least \(L\).

This statement allows proving lower bounds for randomized algorithms without letting the adversary observe random bits during execution.

### 16.1. Conditions to keep clear

- Distribution \(\mathcal D\) must be over valid inputs.
- The bound must apply to every deterministic algorithm in the model.
- The cost considered must be the same quantity, usually expectation.
- The conclusion is the existence of a bad input for the expectation of the randomized algorithm, not necessarily that every input has that cost.

Yao's principle is a lower-bound proof principle; it is not an algorithm for directly finding a bad input.

## 17. Yao's principle example at the argument-framework level

Suppose we want to prove every randomized algorithm solving problem \(P\) has worst-case expected time at least \(L(n)\).

We find a distribution \(\mathcal D_n\) such that:

\[
\forall A_{\mathrm{det}},\quad
\mathbb E_{x\sim\mathcal D_n}[C(A_{\mathrm{det}},x)]
\geq L(n).
\]

For a randomized algorithm \(R\), fix internal randomness to a choice of deterministic algorithm \(A_r\). Then:

\[
\begin{aligned}
\mathbb E_{x\sim\mathcal D_n}
\mathbb E_r[C(R,x)]
&=\mathbb E_r
\mathbb E_{x\sim\mathcal D_n}[C(A_r,x)]\\
&\geq L(n).
\end{aligned}
\]

Hence there exists \(x^\star\) such that:

\[
\mathbb E_r[C(R,x^\star)]\geq L(n).
\]

Therefore:

\[
\boxed{
\max_x\mathbb E_r[C(R,x)]\geq L(n).
}
\]

This is the form of a worst-case expected lower bound for randomized algorithms.

## 18. Adversary for searching: keeping an unknown position

In unsorted array search, the adversary can keep an unchecked position capable of containing the target key.

After each time the algorithm checks a position:

- If the algorithm checks that position and the adversary answers "not the target key," the position is eliminated.
- Unchecked positions can still contain the key.
- If the algorithm stops while an unchecked position remains and answers "not present," the adversary places the key at that position.

To answer "not present" with certainty, the algorithm must eliminate all positions. In the worst case, \(n\) checks are required.

The adversary can be understood as deferring the key's location until the algorithm has checked all other positions.

## 19. Adversary for binary search

With a sorted array, the set of positions that can contain the key forms a contiguous interval.

Initially there are \(n+1\) possible insertion intervals. Each comparison with the middle element can eliminate a portion of the intervals.

The adversary chooses the remaining branch with more possibilities. In a binary decision tree, after \(h\) comparisons there are at most \(2^h\) leaves. To distinguish \(n+1\) positions:

\[
h\geq\log_2(n+1).
\]

Binary search chooses the midpoint to reduce the number of possibilities by roughly half each step, achieving the \(O(\log n)\) bound.

The lesson from the adversary is: it does not need to force the algorithm down one predetermined path. It only needs to always preserve a branch containing sufficiently many undistinguished cases.

## 20. Adversary and finding both min and max

Finding both the minimum and maximum elements can be solved by pairwise comparisons:

1. Compare elements in pairs.
2. The smaller element in each pair only needs to compete for min.
3. The larger element in each pair only needs to compete for max.
4. Find min in the smaller group and max in the larger group.

For even \(n\), this uses:

\[
\frac n2+\left(\frac n2-1\right)
+\left(\frac n2-1\right)
=\frac{3n}{2}-2
\]

comparisons.

The lower bound can also be proved by information counting:

- To determine min, every element except min must be proved not to be min.
- To determine max, every element except max must be proved not to be max.
- One comparison between two unclassified elements can eliminate one element from the min-candidate group and one element from the max-candidate group.

A detailed analysis by win/loss states shows the minimum number of comparisons is about \(3n/2\), specifically \(\lceil3n/2\rceil-2\) for \(n\geq2\). This example shows a lower bound may require tracking multiple kinds of information simultaneously, rather than counting just one candidate group.

## 21. Adversary state can hold multiple kinds of information

In a problem, the state to maintain does not have to be solely the set of remaining inputs. One may need:

- The set of keys not yet sufficiently compared.
- Connected components of the comparison graph.
- Position intervals where a key can lie.
- The set of configurations still consistent with answers.
- Number of elements not yet eliminated from candidate roles.
- Partial order relations or logical constraints.

A good adversary strategy chooses state so that:

1. It accurately describes the revealed information.
2. It can be updated after each operation.
3. It always maintains at least one valid input.
4. There is a progress measure that each operation changes by only a bounded amount.
5. When the algorithm stops, that measure forces the number of operations to be large.

## 22. Invariants in adversary proofs

An invariant is a statement that always holds after every round of the game.

For example:

- The candidate set is nonempty.
- The order-relation graph has no cycles.
- There are at least \(k\) unrelated components.
- An undetermined position interval still has at least \(s\) possible points.
- All given answers can be extended into a valid input.

An adversary proof usually has an inductive structure:

**Base case:** the invariant holds in the initial state.

**Inductive step:** assume the invariant holds before the next question; prove the adversary can answer so the invariant still holds.

**Termination:** when the algorithm stops, the invariant shows that some undistinguished information or disconnected components remain; hence the algorithm cannot yet stop or must have performed at least a certain number of operations.

Without stating the invariant clearly, it is hard for a reader to verify whether the adversary answers consistently.

## 23. Adversary arguments and problem reductions

Another way to prove a lower bound is reducing a problem with a known lower bound to the problem under consideration. If solving the new problem fast enables solving the old problem fast, the old problem's lower bound transfers to the new problem.

Adversary methods and reductions can be combined:

- Adversaries directly describe the information the algorithm must gather.
- Reductions turn a hard problem into a special case of the problem under consideration.

The two methods do not replace each other in all situations. Which one to choose depends on the problem structure and cost model.

## 24. Lower bounds by information bit count

If there are \(M\) outcomes to distinguish and each query has at most \(b\) outcomes, after \(h\) queries there are at most \(b^h\) histories:

\[
b^h\geq M.
\]

Therefore:

\[
\boxed{h\geq\lceil\log_b M\rceil.}
\]

This is an information lower bound. It is especially useful when:

- The problem has many distinct outputs.
- Each operation provides only a finite amount of information.
- The algorithm can be represented by a decision tree.

If a query has unbalanced outcomes or different branch probabilities, leaf count still gives a worst-case bound. To prove an average-case bound, one must analyze average depth and the probability distribution of leaves, rather than just counting leaves.

## 25. Worst-case and average-case bounds

Adversary methods usually target the worst case: the adversary chooses a valid input causing the algorithm to do a lot of work.

For average case, an input distribution or a specific probabilistic model is needed. One cannot pick a single worst-case input and conclude that average time is just as large.

Three statements to distinguish:

- **Worst-case:** \(\max_x C(A,x)\).
- **Average-case:** \(\mathbb E_{x\sim\mathcal D}[C(A,x)]\) with a clearly stated distribution \(\mathcal D\).
- **Expected over internal randomness:** \(\mathbb E_R[C(A,x,R)]\) for a fixed input \(x\).

A lower bound must specify which quantity it applies to.

## 26. Adversaries for online algorithms

In online problems, the algorithm receives requests step by step and must decide before knowing the entire future.

An adversary can choose the request sequence to make the online algorithm pay a high cost. However, the model must be specified:

- The adversary knows the algorithm yet does not know the random bits.
- The adversary is allowed to observe earlier states or decisions.
- The adversary is allowed to pick the next request after seeing the previous action.
- The adversary must fix the entire sequence before the algorithm runs.

These models have different strengths and lead to different bounds.

### 26.1. Intuitive example: rent or buy

A person needs to use a device for \(T\) days without knowing \(T\) beforehand. They can rent each day at cost 1 or buy the device at price \(B\).

An online algorithm must decide whether to rent more or buy without knowing when the demand ends.

The adversary can pick the end time so that:

- If the algorithm buys early, the demand can end right after.
- If the algorithm keeps renting long, the demand can last long enough to make rental cost large.

This is the intuition about lacking future information. A complete competitive-ratio proof must compare the algorithm's cost with the optimal cost knowing \(T\) in advance, and must clearly specify whether the adversary is allowed to pick \(T\) after observing decisions.

## 27. Adaptive adversaries must not exceed model permissions

A proof may grant the adversary the right to pick the input after seeing the algorithm's actions. That is valid in an online model or a clearly defined adaptive adversary model.

Yet if the problem assumes the input is fixed before the algorithm starts, the adversary may not change the input depending on observed random bits.

When writing a proof, state:

1. To what extent the adversary knows the algorithm.
2. Which outcomes the adversary observes.
3. Whether the adversary knows internal randomness.
4. Whether the adversary can change the input after each step or only gradually constructs one input.
5. Why the answer history still corresponds to a valid input.

This ensures the lower bound accurately reflects the model being studied.

## 28. Adversaries and randomized algorithms: example of model difference

Suppose a randomized algorithm picks an index \(j\) uniformly in an array. An adaptive adversary seeing \(j\) then puts the special element at another position. This adversary used information about the algorithm's random bits.

If the input must be fixed before \(j\) is generated, the adversary cannot do that. Thus a proof against an adaptive adversary observing randomness is not automatically a lower bound for the fixed-input model.

To handle randomized algorithms in the fixed-input model, one can:

- Use an input distribution and Yao's principle.
- Prove an expected bound for a fixed input.
- Use an adversary that observes only the history permitted in the model.

Do not mix adversary models when drawing conclusions.

## 29. Lower bounds and adaptive query count

In a decision tree, the next question can depend on answers to earlier questions. These are adaptive queries.

Tree depth is the maximum number of questions on a path. The lower bound via logarithm of leaf count is a bound on the number of questions in the worst case.

If an algorithm performs parallel queries, one round can ask multiple questions simultaneously. Then round complexity and total query complexity must be analyzed separately:

- A bound on total queries may not directly give a bound on number of rounds.
- One round has multiple non-adaptive queries within that round.
- Information from current-round outcomes affects only later rounds.

The adversary can defer information between rounds. This model is useful in parallel algorithms and oracle queries.

## 30. Adversaries and I/O cost

In the RAM model, accessing an element can be viewed as \(O(1)\). In the I/O model, reading or writing a data block has its own cost.

An adversary can construct queries forcing the algorithm to access many different blocks. To prove an I/O bound:

- Specify block size \(B\).
- Specify internal memory able to hold \(M\) elements or blocks.
- Count blocks mandatory to read/write.
- Prove the algorithm cannot know the result if it has not retrieved enough information from the relevant blocks.

A lower bound on comparison count is not automatically an I/O lower bound. One must model data transfer cost and parallel access capability across blocks.

## 31. How to construct an adversary strategy

A practical procedure:

1. Identify what kind of information the algorithm observes.
2. Identify different inputs that can require different outputs.
3. Find a compact state representing remaining possibilities.
4. Determine which questions reduce possibilities or merge components.
5. Design answers keeping the state valid and making progress as slow as possible.
6. Prove every answer can be extended to a valid input.
7. Choose an invariant maintained after each round.
8. Prove the algorithm cannot yet stop while the invariant still allows two different answers.
9. Count the minimum number of rounds before the invariant can be broken.
10. Convert the adaptive strategy into a fixed worst-case input if the model requires.

The adversary does not always need to maximize the number of remaining candidates. It can optimize another quantity, such as number of connected components, number of uneliminated elements, or number of missing bits of information.

## 32. How to write a decision tree proof

A decision tree proof usually has the structure:

1. Identify the set of distinguishable inputs the algorithm must handle.
2. Construct the tree describing the algorithm's queries.
3. Prove each leaf can represent only one group of inputs sharing the same answer.
4. Prove the minimum number of leaves is \(M\).
5. Use the maximum branching factor per node to bound leaf count by depth.
6. Solve the inequality to obtain the lower bound.

Comparison-based sorting example:

\[
2^h\geq n!
\quad\Longrightarrow\quad
h\geq\log_2(n!)
=\Omega(n\log n).
\]

The most important part is usually step 3: one must explain why two inputs requiring different outcomes cannot end at the same leaf.

## 33. How to write an adversary invariant proof

A direct adversary proof usually has the structure:

**Initial state:** describe all remaining possibilities.

**Invariant:** state the information always maintained.

**Answering strategy:** for each kind of question, specify how the adversary answers.

**Consistency:** prove a valid input still remains after the answer.

**Stopping condition:** show why the algorithm cannot yet answer while the state retains certain possibilities.

**Cost counting:** prove at least \(L(n)\) questions or operations are needed.

Example of finding max via comparison graph:

- State: graph of comparisons already performed.
- Invariant: comparison outcomes are consistent with at least one total order.
- Stopping condition: the graph must be connected to uniquely identify the component that can contain max.
- Counting: a connected graph needs at least \(n-1\) edges.

## 34. Checking consistency of an adversary

After designing a strategy, try these questions:

- Can the adversary ever produce \(a<b\) and \(b<a\)?
- Is there an order-relation cycle?
- Does a valid input still remain after every answer?
- Are there edge cases allowing the algorithm to know the answer earlier?
- Is the adversary using information the model does not permit observing?
- When the algorithm stops, do two compatible inputs with different answers actually exist?

If the answer to any of these questions is unclear, the proof needs refinement before concluding the lower bound.

## 35. A lower bound does not mean an optimal algorithm across all models

If we prove every comparison algorithm needs \(\Omega(n\log n)\) comparisons to sort distinct keys, that does not rule out algorithms with better time in another model.

For example:

- Counting sort exploits small integer key domains and uses array indexing.
- Radix sort processes digits or bit groups under assumptions on key representation.
- Bucket sort can be fast in expectation under data distribution assumptions.

These algorithms do not violate the comparison lower bound because they use extra structure or operations absent from the pure comparison model.

A lower bound is always tied to a specific computation model and input assumptions.

## 36. Distinguishing lower bounds for one operation and for an entire sequence

The adversary method can prove:

- An isolated operation requires at least \(L(n)\) steps in the worst case.
- A sequence of \(m\) operations requires at least \(L(n,m)\) steps in total.
- An online algorithm has competitive ratio at least a certain value.

One must not automatically multiply a single-operation bound by \(m\). If operations share information or state, later operations can be cheaper thanks to earlier results.

To prove a bound for an entire sequence, the adversary must maintain an invariant across the entire sequence or use an appropriate aggregate argument. Conversely, a total bound does not necessarily mean every operation is expensive.

## 37. Lower bounds and amortized analysis

Amortized analysis typically gives an upper bound on the total cost of an operation sequence:

\[
\sum_{i=1}^{m}c_i\leq A(m).
\]

The adversary method can be used to prove a lower bound:

\[
\sum_{i=1}^{m}c_i\geq L(m)
\]

for a worst-case sequence or input.

The two tools have complementary roles:

- Amortized upper bounds show how well a specific algorithm performs across the entire sequence.
- Adversary lower bounds show at least how much every algorithm in the model must spend.

If the two bounds match in asymptotic order, we have proof that the algorithm is order-optimal in the chosen model.

## 38. Complete example: comparison-based sorting lower bound

**Problem.** Sort \(n\) distinct keys in ascending order. The algorithm may only use pairwise key comparisons.

**Step 1: Number of inputs to distinguish.**

There are \(n!\) input permutations.

**Step 2: Decision tree.**

Each comparison has two outcomes, so the tree is a binary tree.

**Step 3: Number of leaves.**

Two different permutations need two different output orders. Thus each leaf can handle only one permutation:

\[
L\geq n!.
\]

**Step 4: Depth.**

If the maximum depth is \(h\), the number of leaves does not exceed \(2^h\):

\[
2^h\geq n!.
\]

**Step 5: Derive the bound.**

\[
h\geq\log_2(n!)
=\Omega(n\log n).
\]

**Conclusion.** Every comparison-based sorting algorithm requires \(\Omega(n\log n)\) comparisons in the worst case. Merge sort and heapsort achieve \(O(n\log n)\), so they are order-optimal in this model.

## 39. Complete example: finding max lower bound

**Problem.** Find the maximum element among \(n\) distinct elements using comparisons.

**Step 1: Comparison graph.**

Create a vertex for each element and an edge for each compared pair.

**Step 2: If the graph is not yet connected.**

There are at least two components with no comparison connecting them. We can choose a total order consistent with outcomes inside each component, and place one component above the other components. We can also choose another consistent order placing a different component to contain the maximum element.

These two inputs are not distinguished by the current comparison history. The algorithm cannot yet know which component contains max.

**Step 3: Necessary condition.**

The graph must be connected.

**Step 4: Counting edges.**

A connected graph on \(n\) vertices requires at least \(n-1\) edges. Each comparison creates one edge:

\[
C(n)\geq n-1.
\]

**Conclusion.** Finding max requires at least \(n-1\) comparisons. A tournament algorithm achieves this exact number of comparisons.

## 40. Common mistakes

- **Letting the adversary answer arbitrarily:** every answer must be consistent with at least one valid input.
- **Not stating the candidate set:** it becomes unclear what information the algorithm still lacks.
- **Not proving the stopping condition:** one must show why two remaining inputs demand two different outcomes.
- **Confusing input count with leaf count:** multiple inputs can demand the same result; count the cases that genuinely need to be distinguished.
- **Using the wrong branching factor:** the decision tree must reflect the possible outcomes of one query.
- **Ignoring transitivity:** in the comparison graph, path relations can provide information without direct comparisons.
- **Creating an order cycle:** the adversary cannot produce a history contradicting every total order.
- **Confusing an adaptive adversary with a fixed input:** one must prove the answer history can be extended into a fixed input.
- **Using an adversary that observes random bits for a fixed-input model:** Yao's principle or a valid adversary model is needed.
- **Deducing an average-case bound from a worst-case bound:** an input distribution must be stated when analyzing the average case.
- **Forgetting the computation model:** comparison bounds do not apply unaltered to algorithms exploiting key domains or other operations.
- **Multiplying a single-operation bound by the whole sequence:** state and information can be reused across operations.
- **Presenting only intuition:** clear invariants, inductive steps, consistency, and counting are needed.
- **Not stating the cost unit:** comparisons, RAM accesses, and I/Os are different models.

## 41. Self-check

**Question 1.** What is the adversary method used to prove?

**Answer:** It constructs consistent answers to an algorithm's queries to show the algorithm must perform at least a certain number of operations in the worst case.

**Question 2.** What does the candidate set \(S_t\) represent?

**Answer:** The set of all valid inputs still consistent with the history of questions and answers after \(t\) steps.

**Question 3.** When can a deterministic algorithm stop and answer correctly?

**Answer:** When all inputs remaining in the candidate set demand the same output.

**Question 4.** Why does finding max require at least \(n-1\) comparisons?

**Answer:** The comparison graph must be connected to determine the component that can contain max; a connected graph on \(n\) vertices requires at least \(n-1\) edges.

**Question 5.** Why does comparison-based sorting require at least \(\log_2(n!)\) comparisons in the worst case?

**Answer:** There are \(n!\) permutations to distinguish, each comparison has two outcomes, and a tree of depth \(h\) has at most \(2^h\) leaves.

**Question 6.** What does deferring information mean in the comparison model?

**Answer:** The adversary keeps multiple total orders still compatible with the answered comparisons, specifying additional relations only when the algorithm asks or when other relations force them to be deduced.

**Question 7.** Why must an adaptive adversary be checked for consistency?

**Answer:** If no valid input generates the entire sequence of answers, that strategy does not prove a real worst case.

**Question 8.** How does Yao's principle help prove lower bounds for randomized algorithms?

**Answer:** Choose an input distribution under which every deterministic algorithm has expected cost at least \(L\); from this, deduce that every randomized algorithm has an input with expected cost at least \(L\).

## Conclusion

The adversary method proves lower bounds by maintaining inputs still consistent with the observation history and answering so that the algorithm cannot conclude prematurely. Consistency is a mandatory condition: every prefix of answers must be extendable to at least one valid input. In the comparison model, known relations form a partial order; the adversary defers undetermined relations. Decision trees turn the information to distinguish into leaf counts, yielding the \(\log_b M\) bound. The max-finding and comparison-sorting examples yield bounds \(n-1\) and \(\Omega(n\log n)\), respectively. When dealing with randomized or online algorithms, one must state observation permissions and when the adversary selects the input; Yao's principle is a tool for proving expected bounds in the fixed-input model. Every final conclusion must be tied to the stated computation model, cost type, and input assumptions.
