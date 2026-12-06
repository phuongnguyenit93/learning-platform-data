# Role of the adversary and the order of input selection versus random choices

The analysis of an algorithm can change significantly depending on how the input is chosen and when the algorithm receives its random choices. A deterministic algorithm is usually evaluated on the worst-case input. For a randomized algorithm, one must state clearly whether the adversary must commit the input before knowing the random outcomes or is allowed to observe choices during execution and then decide the next request.

Three models are commonly confused:

- The input is chosen from a random distribution, while the algorithm may be completely deterministic.
- The input is fixed beforehand, while the algorithm flips coins or chooses randomly during execution.
- An adversary chooses the input or request sequence, either before execution or adaptively based on what is observed.

The order of decisions determines the exact expectation being computed and the level of guarantee the algorithm can provide. This lesson models those orders, distinguishes oblivious adversaries from adaptive adversaries, explains the random-order input model, and then presents Yao's minimax principle to prove lower bounds for randomized algorithms.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish a deterministic algorithm from a randomized algorithm.
- Identify whether randomness comes from the input, the algorithm, or the adversary.
- Write correctly the worst-case cost, average-case cost, and expected cost of a randomized algorithm.
- Explain that an adversary choosing the input before the algorithm flips coins is an oblivious adversary.
- Distinguish an adaptive adversary from an adversary knowing the entire random seed in advance.
- Describe the random-order input model and the model's assumptions.
- Compare shuffling the input with randomizing internal decisions of the algorithm.
- Analyze two ways to achieve good expectation for Quicksort.
- State and prove the basic lower-bound form of Yao's principle.
- Choose an adversary model appropriate to the application and interpret the scope of results accurately.

## 2. Cost model and sources of randomness

Let \(x\) be an input, \(r\) be the sequence of random outcomes of the algorithm, and \(A\) be the algorithm. Denote:

\[
C(A,x,r)
\]

as the actual cost when running algorithm \(A\) on input \(x\) with random outcomes \(r\).

The cost can be:

- Number of comparisons.
- Number of writes or element moves.
- Number of data structure operations.
- Running time in a specified machine model.
- Number of requests, communication rounds, or I/O units.

If the algorithm is deterministic, there is no variable \(r\), so the cost depends only on the input:

\[
C(A,x).
\]

If the algorithm is randomized, the same input can lead to runs with different costs. The expectation over the algorithm's random choices is:

\[
E_r[C(A,x,r)].
\]

To express cost, we must specify clearly which quantity is being averaged over.

### 2.1. Three common sources of randomness

**Randomness from the input.** The input is drawn from a distribution \(D\). The algorithm may be deterministic. Then:

\[
E_{x\sim D}[C(A,x)].
\]

**Randomness from the algorithm.** The input \(x\) is fixed, yet the algorithm chooses a pivot, samples, picks a branch, or makes a random decision. Then:

\[
E_r[C(A,x,r)].
\]

**Randomness from both sides.** Both the input and the algorithm have random elements. If the two sources are independent, the expectation can be written:

\[
E_{x\sim D,r}[C(A,x,r)].
\]

If they are dependent, the joint distribution or appropriate conditional expectation must be used. One cannot assume two sources are independent merely because they are generated in two different places.

### 2.2. Why must the source of randomness be stated?

The same figure \(O(n\log n)\) can describe different guarantees:

- Average over a specific input distribution.
- Expectation over the algorithm's coin flips for each fixed input.
- Expectation over both input and algorithm.
- A bound holding with high probability over a source of randomness.

An average result over an input distribution does not automatically guarantee good performance on every input. An expectation result over the algorithm's coins on each fixed input has stronger meaning against an adversary choosing the input before the algorithm runs.

## 3. Deterministic algorithms and worst-case-input adversary

For a deterministic algorithm \(A\), the cost on input \(x\) is fixed. Worst-case analysis considers the input with the largest cost:

\[
T_{\mathrm{worst}}(n)
=
\max_{x\in\mathcal X_n} C(A,x),
\]

where \(\mathcal X_n\) is the set of valid inputs of size \(n\).

One can imagine an adversary who knows the algorithm and picks an input causing the largest cost. The adversary does not need to intervene while the algorithm runs; it only needs to pick the input before execution.

### 3.1. Example: Quicksort choosing the first element as pivot

Consider deterministic Quicksort that always chooses the first element of the segment as the pivot. If the input is already sorted in ascending order and keys are distinct, the pivot each time is the smallest element of the segment.

Partitioning produces an empty segment and a segment with \(n-1\) remaining elements. The number of comparisons satisfies the recurrence:

\[
T(n)=T(n-1)+\Theta(n).
\]

Expanding:

\[
T(n)=\Theta(n+(n-1)+\cdots+1)
=\Theta(n^2).
\]

The adversary can choose ascending or descending order depending on the pivot selection rule, creating similar skewed partitions.

### 3.2. The adversary does not need to know the future of the algorithm

For a deterministic algorithm, the entire behavior is determined by the input. A worst-case input can be computed in advance by analyzing the algorithm.

In this model, there is no question of whether the adversary sees the coins, because the algorithm flips no coins. The question of when the adversary chooses the input becomes important when the algorithm uses randomness or when requests are supplied step by step.

## 4. Average-case analysis over an input distribution

Average-case analysis does not mean averaging over all inputs with equal weight in every situation. It requires a specific probability distribution.

Let \(D_n\) be a distribution over the set of inputs of size \(n\). For a deterministic algorithm \(A\), the average cost is:

\[
T_{\mathrm{avg}}(n)
=
E_{x\sim D_n}[C(A,x)].
\]

The distribution \(D_n\) is part of the problem's assumptions. It can describe:

- A uniform random permutation.
- Data sampled from a real-world source.
- Independent keys under a specified distribution.
- An input model provided by the application.

### 4.1. Example: linear search

Suppose an array has \(n\) elements and the target key is guaranteed to appear exactly once. Linear search checks from left to right.

If the key's position is chosen uniformly among the \(n\) positions, the number of checks \(X\) is uniformly distributed on \(1,2,\ldots,n\). Therefore:

\[
E[X]
=
\frac{1+2+\cdots+n}{n}
=
\frac{n+1}{2}.
\]

If the key is absent, the algorithm must check all \(n\) elements. If the probability that the key is absent is \(q\), while when present its position is uniform, the expectation is:

\[
E[X]
=
q n+(1-q)\frac{n+1}{2}.
\]

The result changes with the input distribution. One cannot give a single average figure without stating assumptions about the key's position or possibility of absence.

### 4.2. Average does not replace worst-case

An algorithm with small average cost can still have rare but very expensive inputs. If the application can receive inputs controlled by a malicious user, the assumed average distribution may not represent real data.

Average-case analysis is useful when the distribution is well-founded. If an adversary is allowed to choose arbitrary inputs, a worst-case model or an appropriate adversary model is needed.

## 5. Randomized algorithms on fixed inputs

A randomized algorithm uses internal choices to vary its behavior. In the common model, the adversary chooses the input before the algorithm generates random numbers.

For a fixed input \(x\), the expected cost is:

\[
T_A(x)=E_r[C(A,x,r)].
\]

If we want a guarantee for every input of size \(n\), we consider:

\[
\boxed{
T_{\mathrm{rand,worst}}(n)
=
\max_{x\in\mathcal X_n}
E_r[C(A,x,r)].
}
\]

The order of operations is crucial: first take the expectation over the algorithm's randomness for each input, then take the maximum over inputs.

This is a worst-case-over-inputs expected guarantee. It differs from taking an average simultaneously over an input distribution and over the algorithm's coins.

### 5.1. Example: Quicksort choosing a random pivot

Quicksort can choose a pivot uniformly at random within the segment being processed. For a fixed input with distinct keys, every key is equally likely to be chosen as the first pivot.

A pair of keys with ranks \(i<j\) is compared if one of the two keys is the first pivot chosen in the key range from \(i\) to \(j\). Since the range has \(j-i+1\) keys:

\[
P(\text{compare }i,j)=\frac{2}{j-i+1}.
\]

Using the sum of indicator variables for pairs of keys, the expected number of comparisons is:

\[
E[C]
=
2(n+1)H_n-4n
=
\Theta(n\log n).
\]

This expected bound holds for every fixed input order, provided pivot choices are truly independent and uniform according to the described model.

An individual run can still have very skewed partitions and \(\Theta(n^2)\) cost. The expected result does not eliminate every bad run; it bounds the average over random choices for each fixed input.

## 6. Oblivious adversary

An oblivious adversary must commit the entire input or request sequence before knowing the algorithm's random outcomes.

The adversary may:

- Know the algorithm's code and how the algorithm uses randomness.
- Know the distribution of the random choices.
- Choose the hardest input according to its knowledge.
- Not observe specific coin-flip outcomes before locking in the input.

In this model, input \(x\) is fixed before sampling \(r\). The guarantee of a randomized algorithm usually has the form:

\[
\max_x E_r[C(A,x,r)].
\]

An oblivious adversary can still choose a worst-case input for the algorithm. What the adversary cannot do is alter the input based on newly revealed random outcomes.

### 6.1. Why can randomization help?

If a deterministic algorithm always makes the same decision for the same state, an adversary can find an input that exploits that decision.

If the algorithm chooses randomly, the adversary does not know the specific decision in advance when it must commit the input. For a fixed input, the algorithm can have many different execution paths, and the expectation over those paths can be well-bounded.

Randomization does not automatically guarantee good performance. One must prove that the distribution of random choices reduces the probability of expensive execution paths.

### 6.2. The adversary may still choose the input after knowing the algorithm

Oblivious does not mean the adversary is completely ignorant of the algorithm. The adversary can study the algorithm, know the pivot selection rule, know the random distribution, and pick a very hard fixed input.

The only restriction is that the adversary cannot observe specific random outcomes and then change the input based on those outcomes.

## 7. Adaptive adversary

An adaptive adversary can observe part of the execution history and then choose the next action or request based on what has been seen.

This model commonly appears in:

- Online algorithms receiving requests over time.
- Interactive protocols.
- Systems serving user requests.
- Data structures where subsequent operations depend on the current state.
- Security models where an attacker observes system responses.

An adaptive adversary does not necessarily know all future coins. In the standard online model, the adversary observes only the history already revealed and selects the next request based on that history.

### 7.1. Observable history

Let \(h_t\) be the observable history after \(t\) steps. An adaptive adversary strategy can choose the next request:

\[
x_{t+1}=g(h_t),
\]

where \(g\) is the adversary's rule.

If the algorithm just flipped a coin and made the outcome public, that outcome may lie in \(h_t\). The adversary can use this information to choose the next request.

Then the input is no longer a complete sequence locked in from the start. It is constructed gradually while the algorithm runs.

For a specified adversary strategy \(g\), the request sequence \(\sigma_g\) is formed from the history and revealed random outcomes. The quantity to examine has the form:

\[
E_r[C(A,\sigma_g(r),r)].
\]

If we want a guarantee against every strategy in the allowed adversary class, we take the maximum or supremum over \(g\). The key requirement is describing clearly what history \(g\) is permitted to observe.

### 7.2. An adversary knowing the entire seed is a stronger model

Two forms must be distinguished:

- **Adaptive on history:** the adversary knows only random choices or actions already revealed.
- **Knowing the entire seed in advance:** the adversary knows all random outcomes the algorithm will use, even outcomes that have not yet occurred.

The second form is much stronger. If an algorithm relies on keeping future choices secret, an adversary knowing the entire seed can break that benefit.

These two models should not be merged into one. When a theorem says “adaptive adversary”, read the exact definition of the information the adversary is allowed to observe.

If the adversary knows the entire random sequence \(r\) before choosing a static input, the worst-case cost under this model has the form:

\[
E_r\left[\max_{x\in\mathcal X}C(A,x,r)\right].
\]

This expression differs from the oblivious adversary:

\[
\max_{x\in\mathcal X}E_r[C(A,x,r)].
\]

Because for each \(r\), the maximum is at least the value at any fixed input, we have:

\[
E_r\left[\max_x C(A,x,r)\right]
\ge
\max_x E_r[C(A,x,r)].
\]

This clearly shows the information advantage of an adversary knowing the seed beforehand: the adversary can pick a tailored input for each random sequence.

### 7.3. An adaptive adversary can exploit new information

Suppose a system randomly selects one of several servers and then announces the chosen server. If the sender of the next request is allowed to observe the server and pick a request designed to load that server, the request sequence depends on the earlier random outcome.

An analysis assuming only a request sequence fixed from the start does not automatically apply to this model. One must re-prove against an adaptive adversary strategy or use a random mechanism where revealed information does not help the adversary create large cost.

## 8. Order of input selection and random choices

The models can be described by the order of decisions.

### 8.1. Oblivious adversary

1. The algorithm is announced.
2. The adversary chooses and commits input \(x\).
3. The algorithm generates random outcomes \(r\).
4. The algorithm runs on \(x\) with \(r\).

The adversary knows the algorithm yet does not know the specific random outcomes when choosing \(x\).

### 8.2. Online adaptive adversary

1. The algorithm is announced.
2. The algorithm starts and may generate random choices.
3. Part of the behavior or random outcomes is revealed.
4. The adversary observes the history and chooses the next request.
5. The process continues until completion.

The input is formed as a sequence depending on the history. Analysis must consider every allowed adversary strategy.

### 8.3. Adversary knowing the seed in advance

1. The algorithm is announced.
2. The random seed is chosen.
3. The adversary knows the seed or the entire random sequence.
4. The adversary chooses an input to exploit that exact sequence.
5. The algorithm runs.

This is a stronger model than the standard oblivious adversary. An expectation guarantee on each fixed input is insufficient to protect against an adversary permitted to choose the input after knowing the entire seed.

### 8.4. Random-order input

1. A set of elements or multiset of data is specified.
2. A random permutation of that set is generated.
3. The algorithm receives the elements in the shuffled order.
4. The algorithm processes this order.

This is an input distribution model. It is not the same as the algorithm choosing random pivots itself, even though the two models can lead to similar expectation analyses.

## 9. Random-order input model

In the random-order model, the set of elements is held fixed while the arrival order is a random permutation, usually uniform.

Let \(S\) be the input set or multiset and \(\Pi(S)\) be a random permutation. For a deterministic algorithm \(A\), the expected cost is:

\[
E_{\pi}[C(A,\pi(S))].
\]

The adversary may choose the set \(S\), yet may not choose the final order after knowing the shuffle outcome.

This model is suitable when data ordering is produced by a trustworthy random source, or when a system genuinely shuffles data before the algorithm processes it.

### 9.1. Example: deterministic Quicksort on a random permutation

Consider Quicksort that always chooses the first element as the pivot. If the input is sorted in ascending order, the algorithm can run in \(\Theta(n^2)\).

Yet if the key set is fixed and the input order is a uniform permutation, the first element is equally likely to have any rank. After partitioning, the relative order within each subsegment also has randomness consistent with the model.

Therefore the expected number of comparisons is \(\Theta(n\log n)\).

This result comes from the random input order, not from Quicksort flipping coins itself.

### 9.2. Conditions of the uniform permutation model

The uniform permutation result cannot be used if data has a biased order. Examples:

- Data is appended over time and is often already nearly sorted.
- Records are grouped by customer or partition.
- The system always places newest data first.
- An external source can intentionally sort the input.

If the application has such structures, one must model the actual distribution or use an algorithm with an appropriate worst-case guarantee.

### 9.3. Cost of shuffling

If an arbitrary input needs to be turned into a random permutation, the system must perform a shuffling step. That step has time cost and may require auxiliary memory.

When evaluating the whole system, total cost must include:

\[
T_{\mathrm{total}}
=
T_{\mathrm{shuffle}}+T_{\mathrm{algorithm}}.
\]

One should not report the cost of the post-shuffle algorithm as if the shuffling step were free, unless data is already supplied randomly by an external source.

## 10. Two ways to achieve good expectation for Quicksort

Quicksort clearly shows the difference between randomness from the input and randomness from the algorithm.

| Model | Input | Pivot | Source of randomness |
|---|---|---|---|
| Deterministic Quicksort on random input | Uniform permutation of fixed key set | First element of segment | Input order |
| Randomized Quicksort on fixed input | Arbitrary yet fixed order | Chosen uniformly in segment | Algorithm |

In both cases, the first pivot rank in a segment can be treated as uniform over the keys of the segment. Pairwise key analysis leads to expected comparison count \(\Theta(n\log n)\).

However, the guarantees apply to different models:

- With random input, the result averages over permutations.
- With random pivot, the result averages over the algorithm's coins for each fixed input.

If an adversary can choose the input order after knowing all pivot choices, the second model is no longer a standard oblivious adversary.

## 11. Yao's minimax principle

Yao's principle is an important tool for proving lower bounds for randomized algorithms. The idea is that instead of analyzing every randomized algorithm directly, we choose a hard distribution over inputs and prove that every deterministic algorithm has large expected cost under that distribution.

### 11.1. Finite model

Suppose:

- \(\mathcal X\) is a finite set of inputs.
- \(\mathcal D\) is the set of valid deterministic algorithms.
- \(C(d,x)\) is the cost of deterministic algorithm \(d\) on input \(x\).
- A randomized algorithm is equivalent to sampling a deterministic algorithm from a distribution over \(\mathcal D\), for instance by fixing the entire random seed.

For an input distribution \(\mu\), the expected cost of deterministic algorithm \(d\) is:

\[
E_{x\sim\mu}[C(d,x)].
\]

The best deterministic algorithm for distribution \(\mu\) has cost:

\[
\min_{d\in\mathcal D}E_{x\sim\mu}[C(d,x)].
\]

### 11.2. Lower-bound form of Yao's principle

For a cost-minimization problem, Yao's principle gives the inequality:

\[
\boxed{
\min_{A\ \mathrm{randomized}}
\max_{x\in\mathcal X}
E_r[C(A,x,r)]
\ge
\max_{\mu}
\min_{d\in\mathcal D}
E_{x\sim\mu}[C(d,x)].
}
\]

The left-hand side is the worst-case-over-inputs expected cost of the best randomized algorithm.

The right-hand side is the value of the hardest input distribution: choose distribution \(\mu\), and see how well the best deterministic algorithm can perform on that distribution.

If we find a distribution \(\mu\) such that every deterministic algorithm has expected cost at least \(L\), then every randomized algorithm has worst-case expected cost at least \(L\).

The form of Yao here considers an input drawn from distribution \(\mu\) independently of the algorithm's random choices, i.e., the oblivious adversary model. One cannot automatically use the same inequality to conclude for an adaptive online adversary; when the input is generated from observed history, a lower-bound model and theorem suited to that interactive game are needed.

### 11.3. Proof of the idea

Fix an input distribution \(\mu\) and a randomized algorithm \(A\).

We have:

\[
\max_x E_r[C(A,x,r)]
\ge
E_{x\sim\mu}E_r[C(A,x,r)].
\]

The right-hand side is the average cost of the randomized algorithm when the input is drawn according to \(\mu\).

A randomized algorithm can be viewed as a distribution over deterministic algorithms \(d\), each corresponding to a random outcome or a fixed seed. Therefore:

\[
E_{x\sim\mu}E_r[C(A,x,r)]
=
E_{d\sim A}E_{x\sim\mu}[C(d,x)].
\]

The average of a set of values is no smaller than the minimum value in that set:

\[
E_{d\sim A}E_{x\sim\mu}[C(d,x)]
\ge
\min_{d\in\mathcal D}E_{x\sim\mu}[C(d,x)].
\]

Combining:

\[
\max_x E_r[C(A,x,r)]
\ge
\min_{d\in\mathcal D}E_{x\sim\mu}[C(d,x)].
\]

The inequality holds for every randomized algorithm \(A\) and every distribution \(\mu\). Taking the minimum over \(A\) and then the maximum over \(\mu\) yields the stated lower-bound form.

### 11.4. Using Yao in proof practice

A proof via Yao usually has the steps:

1. Choose a distribution \(\mu\) over valid inputs.
2. Describe the distribution explicitly, not just vaguely saying inputs are “hard”.
3. Consider an arbitrary deterministic algorithm.
4. Prove the expected cost of that algorithm under \(\mu\) is at least \(L\).
5. Since the deterministic algorithm was chosen arbitrarily, the bound holds for every deterministic algorithm.
6. Apply Yao to conclude every randomized algorithm has worst-case expected cost at least \(L\) in the corresponding adversary model.

The hard part usually lies in step 4: one must choose a distribution that makes every deterministic strategy struggle, not just make one specific algorithm run slowly.

## 12. Intuitive example for Yao: searching in an unknown location

Suppose there are \(n\) locations and exactly one location contains the target. An algorithm must check locations one by one, checking one location at a time. If it finds the target, it stops.

Choose the uniform input distribution: the location containing the target is one of the \(n\) locations with probability \(1/n\).

For a deterministic algorithm that does not recheck locations, the inspection order is a fixed permutation. If the target is at the \(k\)-th inspected location, the algorithm uses \(k\) checks.

Because the target location is uniform:

\[
E[C]
=
\frac1n\sum_{k=1}^{n}k
=
\frac{n+1}{2}.
\]

Every deterministic inspection order has the same expectation under this uniform distribution. Therefore, the best deterministic algorithm also needs \((n+1)/2\) expected checks.

By Yao, every randomized algorithm has worst-case expected cost at least \((n+1)/2\) in this search model. Randomizing the inspection order cannot lower the bound because the adversary can choose the target location before the algorithm runs.

This example shows how an input distribution can prove that randomization does not help overcome a lower bound that already holds for all deterministic algorithms under that distribution.

## 13. Distinguishing Yao from ordinary average-case analysis

Average-case analysis usually starts from a specific algorithm and computes its expected cost under an input distribution.

Yao reverses the direction of reasoning:

- We choose an input distribution.
- We prove even the best deterministic algorithm cannot have expectation lower than a bound.
- From there we deduce a lower bound for all randomized algorithms in the corresponding model.

| Average-case analysis | Yao's principle |
|---|---|
| Choose an algorithm and compute expectation | Choose an input distribution to prove a limit for all algorithms |
| Usually aims to evaluate performance | Usually aims to prove lower bounds |
| May examine only one specific algorithm | Must consider an arbitrary deterministic algorithm |
| Distribution usually comes from application or model | Distribution is designed to make the problem hard |
| Does not automatically prove lower bounds for randomized algorithms | Gives randomized lower bounds via the distributional deterministic problem |

Yao does not say every randomized algorithm has cost equal to the right-hand side value. The inequality provides a lower bound. To prove optimality, one also needs an algorithm achieving the matching upper bound.

## 14. Choosing an adversary model in applications

No single adversary model fits every system.

### 14.1. Data submitted by the user before processing

If a user submits an entire file and then the system runs the algorithm, the oblivious adversary model is usually a reasonable starting point. The sender may know the algorithm yet does not yet know undisclosed internal random choices.

If the sender can send multiple requests and observe responses after each request, an adaptive model may be more appropriate.

### 14.2. Online services

For a service receiving requests continuously, the adversary may observe response times, public state, or revealed decisions and then choose the next request.

An analysis based on a request sequence fixed from the start may be insufficient. One must specify what the adversary can observe, which requests it can send, and whether there are rate limits.

### 14.3. Hashing systems

A random hash function can distribute keys well if keys are chosen before the adversary knows the specific hash function. If the adversary knows the chosen hash function and then generates keys, it can find keys that hash to the same slot.

Therefore, distinguish:

- Keys are committed before choosing the hash function.
- The hash function is chosen secretly after keys are fixed.
- The adversary observes the hash function and then chooses keys.
- The adversary can send keys gradually and observe collision chain lengths.

These models can lead to different guarantees. Choosing a hash function randomly does not automatically protect against an adversary who knows the specific hash function in advance.

### 14.4. Systems with a data shuffling step

If the system shuffles data using a trustworthy random number generator before processing, the random-order model may be appropriate.

If the adversary can predict the seed or control the shuffling algorithm, the uniform permutation assumption may no longer hold.

## 15. Summary table of models

| Model | Who chooses the input? | When does randomness occur? | Quantity commonly analyzed |
|---|---|---|---|
| Deterministic worst-case | Adversary chooses hardest input | None | \(\max_x C(A,x)\) |
| Average-case over input | Input from distribution \(D\) | Before running | \(E_{x\sim D}[C(A,x)]\) |
| Randomized, oblivious adversary | Adversary commits \(x\) beforehand | Algorithm flips coins afterward | \(\max_x E_r[C(A,x,r)]\) |
| Random order | Dataset fixed, order shuffled | After set chosen, before processing | \(E_\pi[C(A,\pi(S))]\) |
| Adaptive adversary | Chooses requests based on observed history | During execution | Expectation over adversary strategy and coins |
| Adversary knowing seed in advance | Chooses input after knowing all randomness | Seed revealed beforehand | Stronger bound, depends on leakage model |

The expressions in the table are schematic. For online algorithms or adaptive adversaries, strategies and history must be modeled more precisely instead of using a static input variable.

## 16. Common mistakes

- **Not specifying who chooses the input.** Specify whether the input is fixed, random, or chosen by an adversary.
- **Confusing random input with randomized algorithm.** One samples data; the other samples internal decisions.
- **Taking expectation and maximum in the wrong order.** The usual guarantee is the maximum over inputs of the expectation over coins, not the expectation of an input chosen after knowing the coins.
- **Thinking an oblivious adversary does not know the algorithm.** The adversary can know the algorithm and random distribution, just not see specific outcomes before committing the input.
- **Calling every adaptive adversary one that knows the entire seed.** Online adversaries usually see only revealed history, not future coins.
- **Using the uniform permutation model for data with biased order.** There must be justification for the uniform shuffling assumption.
- **Ignoring the cost of shuffling.** If the system shuffles itself, that step also consumes time and memory.
- **Using expectation to claim every run is fast.** Expectation is not a worst-case bound for an individual run.
- **Applying Yao without choosing a concrete distribution.** One must specify the hard distribution and prove a bound for all deterministic algorithms.
- **Analyzing only one deterministic algorithm when using Yao.** The core step is a bound holding for every valid deterministic algorithm.
- **Confusing Yao's lower bound with an upper bound for randomized algorithms.** Yao gives a lower bound; a specific algorithm must be analyzed to obtain an upper bound.
- **Ignoring what information the adversary observes.** In interactive systems, describe the public history accurately.
- **Assuming the random seed is always secret.** If the adversary knows or predicts the seed, guarantees can change.

## 17. Self-check exercises

### Exercise 1: Choosing input before coins

A randomized algorithm receives a complete array. The user must submit the array before the algorithm chooses pivots. Which adversary model is appropriate?

**Solution.** Oblivious adversary: the array is committed before the algorithm generates pivot choices. One can analyze \(\max_x E_r[C(A,x,r)]\).

### Exercise 2: Choosing requests based on responses

A service receives requests step by step. The sender observes the response to the previous request and then chooses the next request. Which model is this?

**Solution.** Adaptive adversary on observable history. The request sequence depends on responses and revealed behavior.

### Exercise 3: Random input analysis

A deterministic algorithm processes a uniform permutation of a fixed key set. Over which source of randomness is the expectation taken?

**Solution.** Expectation is taken over the random input order. The algorithm does not need internal coins.

### Exercise 4: Randomized Quicksort analysis

The input is fixed, and the pivot is chosen uniformly in each segment. Which cost expresses the worst-case-over-inputs expected guarantee?

**Solution.**

\[
\max_x E_r[C(A,x,r)].
\]

For Quicksort choosing uniform pivots, the expected number of comparisons is \(O(n\log n)\) for every fixed input with distinct keys.

### Exercise 5: Yao's lower bound

To use Yao to prove every randomized algorithm has expected cost at least \(L\), what must be proven?

**Solution.** Find a distribution \(\mu\) over inputs such that every valid deterministic algorithm has expected cost at least \(L\) under \(\mu\). Then randomized algorithms also have worst-case-over-inputs cost at least \(L\).

### Exercise 6: Knowing the seed

An adversary knows the algorithm's entire seed before choosing the input. Can the oblivious adversary guarantee be applied directly?

**Solution.** No. The adversary already knows the specific random outcomes and can choose an input to exploit them. This is a stronger model than the standard oblivious adversary assumption.

### Exercise 7: Shuffling cost

An algorithm costs \(O(n\log n)\) when the input is a random permutation, yet the system must shuffle the array itself before running. How should the total cost be described?

**Solution.** The shuffling cost must be added to the algorithm cost:

\[
T_{\mathrm{total}}=T_{\mathrm{shuffle}}+T_{\mathrm{algorithm}}.
\]

If shuffling takes \(O(n)\), the total is still \(O(n\log n)\), yet the shuffling step is not treated as free.

### Exercise 8: Average-case analysis and worst-case bound

An algorithm has expected cost \(O(n)\) under a uniform input distribution. Can we conclude the worst-case cost is \(O(n)\)?

**Solution.** No. Some inputs can have much larger cost. The result applies only to the expectation under the stated distribution.

## 18. Workflow for choosing a model before proving

Before writing a probabilistic analysis, answer in order:

1. What is the set of valid inputs?
2. Who controls the input content?
3. Is the input chosen once or generated gradually by requests?
4. Does the input have a probability distribution? If so, which distribution?
5. Does the algorithm use internal randomness?
6. Are random choices kept secret or revealed?
7. Does the adversary know the algorithm, know the distribution, or also know the seed?
8. Can the adversary observe history and change subsequent requests?
9. Is the cost to bound an expectation, worst-case, or high-probability bound?
10. If using Yao, which hard distribution will be used to lower-bound every deterministic algorithm?

A proof has meaning only within the defined model. Changing the order of input selection and random choices can completely change the set of strategies the adversary is allowed to use.

## 19. Conclusion

Probabilistic analysis of algorithms depends on the source of randomness and the order of decisions. With random inputs, we take expectation over the data distribution. With a randomized algorithm and fixed input, we take expectation over internal choices and then consider the worst-case input. With an oblivious adversary, the input is committed before random outcomes are known. With an adaptive adversary, the next request can depend on observed history.

The random-order model assumes the dataset is fixed while its arrival order is random. This model differs from the algorithm choosing pivots itself, even though the two approaches can produce the same distribution of partition structures in certain algorithms like Quicksort.

Yao's principle provides a way to prove lower bounds for randomized algorithms: find an input distribution on which every deterministic algorithm has large expected cost. When analyzing, state clearly what the adversary knows, what it chooses, and when; at the same time distinguish expectation from guarantees for individual runs.
