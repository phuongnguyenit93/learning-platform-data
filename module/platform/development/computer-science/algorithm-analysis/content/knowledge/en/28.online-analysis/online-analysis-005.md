# Adversary arguments for deterministic online algorithms

*Chapter: Online Analysis*

An online algorithm must make decisions as data arrives incrementally, while not yet knowing the entire future requests. An offline algorithm can know the entire request sequence in advance and choose the best way to process the whole sequence. Therefore, to evaluate an online algorithm, we typically compare its cost with the optimal offline cost on the same input sequence.

**The adversary method** constructs disadvantageous request sequences to prove that an online algorithm must pay a certain cost. For a deterministic algorithm, the adversary can observe the current state and decisions, and then choose the next request to put the algorithm in a difficult position. Because the algorithm has no randomness, this process produces a specific sequence that can be fixed in advance after simulating the algorithm.

A classic example is the ski rental problem. Renting has a daily cost, buying has a fixed cost, yet the algorithm does not know in advance when demand will end. The strategy of renting until total rent equals the purchase price and then buying achieves competitive ratio 2; an adversary also proves that no deterministic algorithm can have a ratio smaller than 2 in the standard model.

This lesson belongs to module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. The module studies correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. Adversary analysis adds a method for proving lower bounds for online algorithms when making decisions without future information.

## 1. Online and offline algorithms

A request sequence is denoted:

\[
\sigma=(r_1,r_2,\ldots,r_m).
\]

An online algorithm receives the requests in order. When processing \(r_i\), it is only allowed to use:

- The requests \(r_1,\ldots,r_i\) that have appeared.
- The internal state produced from previous decisions.
- Fixed information of the problem, such as memory capacity or purchase price.

It must not use \(r_{i+1},\ldots,r_m\) if those requests have not yet arrived.

An offline algorithm knows the entire \(\sigma\) before deciding. Denote:

\[
\operatorname{OPT}(\sigma)
\]

as the minimum cost of a valid offline algorithm on that exact sequence.

When comparing online against OPT, the two algorithms must obey the same feasibility rules, the same initial state, and the same cost model. The main difference is that OPT knows the future in advance.

## 2. Cost and competitive ratio

For a minimization problem, let:

- \(C_A(\sigma)\): cost of online algorithm \(A\) on sequence \(\sigma\).
- \(\operatorname{OPT}(\sigma)\): optimal offline cost on the same sequence.

Algorithm \(A\) is \(\rho\)-competitive if there exists a constant \(\beta\ge0\), independent of the request sequence, such that:

\[
\boxed{
C_A(\sigma)\le
\rho\,\operatorname{OPT}(\sigma)+\beta
}
\]

for all valid sequences \(\sigma\).

Where:

- \(\rho\) is the competitive ratio.
- \(\beta\) is an additive constant to handle startup costs or small cases.
- The goal is to find \(\rho\) as small as possible.

If \(\beta=0\), we have a strict ratio guarantee. In asymptotic analysis, an additive constant is often accepted because it does not grow with sequence length.

For maximization problems, the direction of the inequality is adjusted. An equivalent formulation is requiring the online algorithm's value to be no less than \(1/\rho\) times the optimal value, possibly with an appropriate additive/subtractive constant.

The competitive ratio is a worst-case guarantee over all sequences, not an average ratio on an empirical dataset.

## 3. What does the adversary do?

An adversary is a way to model the selection of disadvantageous request sequences. The adversary is not necessarily a separate program; it is a tool in a proof.

An adversary typically:

1. Tracks the current state of the online algorithm.
2. Examines the choices the algorithm has made.
3. Chooses the next request that exposes a weakness of that state.
4. Repeats until obtaining a sequence with high online cost.
5. Analyzes an offline strategy knowing the entire sequence to upper-bound OPT.
6. Compares online cost with OPT to deduce a lower bound.

The adversary must choose valid requests according to the problem. It must not use requests outside the input domain or alter the past after the algorithm has processed it.

To prove a lower bound, we want to construct a sequence on which the online algorithm is forced to pay a lot, while OPT has a significantly cheaper way to handle it.

## 4. Why can the adversary adapt to a deterministic algorithm?

An adaptive adversary can choose the next request based on the current state or the decision just observed.

For example, the adversary can:

- Request a page not currently in the cache.
- Extend rental demand right when the algorithm decides to buy.
- Send the next job to the machine currently having the least free resources.

For a deterministic algorithm, if the algorithm's code or decision rule is known, the adversary can simulate it. Each determined state leads to a determined next request. The entire process therefore generates a specific sequence:

\[
\sigma_A=(r_1,r_2,\ldots,r_m).
\]

Once simulated, this sequence can be viewed as a fixed input to prove that algorithm \(A\) has high cost on at least one valid sequence.

This point is especially useful for lower bounds against all deterministic algorithms: we do not need a single sequence that defeats all algorithms; we only need to show that for each deterministic algorithm \(A\), there exists a sequence \(\sigma_A\) giving it a large cost ratio.

## 5. Adaptive adversaries and fixed adversaries

Two common descriptions:

| Adversary type | How the sequence is chosen |
|---|---|
| Adaptive adversary | Chooses the next request based on observed behavior |
| Oblivious adversary | Fixes the entire sequence before the algorithm runs |

For deterministic algorithms, a sequence generated by an adaptive adversary can be simulated in advance because all reactions of the algorithm are deterministic. Therefore, using an adaptive adversary in a lower-bound proof for deterministic algorithms still typically yields a valid fixed sequence.

For randomized algorithms, this distinction matters more: a fixed adversary does not know random outcomes during a run, whereas an adaptive adversary can observe emerging behavior. The two models can give different competitive ratios. This lesson focuses on deterministic algorithms, so results must not be transferred between the two models without proof.

## 6. Proof template using an adversary

A lower-bound proof typically has the structure:

**Step 1 — Fix the algorithm.** Consider an arbitrary deterministic online algorithm \(A\).

**Step 2 — Describe the adversary.** Specify how to choose the next request from \(A\)'s state.

**Step 3 — Prove validity.** Every generated request belongs to the problem's input domain.

**Step 4 — Bound online cost.** Prove \(C_A(\sigma_A)\) is at least some quantity \(L\).

**Step 5 — Bound OPT.** Present a feasible offline strategy with cost at most \(U\), whence:

\[
\operatorname{OPT}(\sigma_A)\le U.
\]

**Step 6 — Compare.** Deduce:

\[
\frac{C_A(\sigma_A)}
{\operatorname{OPT}(\sigma_A)}
\ge\frac LU
\]

when OPT is positive.

**Step 7 — Conclusion.** Because \(A\) is arbitrary, every deterministic algorithm has a worst-case ratio of at least \(L/U\) in the model under consideration.

When there is an additive constant \(\beta\), one must prove the inequality for sufficiently large sequences or repeat the adversary structure so that the \(\beta\) term does not obscure the ratio factor.

## 7. Main example: the ski rental problem

A person needs to use equipment for an unknown period of time. There are two options:

- Rent at cost 1 per unit of time.
- Buy the equipment at fixed cost \(B>0\), and use it for free afterward.

Let \(T\) be the total time demand exists. \(T\) is only known when demand ends.

The online algorithm must decide when to buy. If it buys too early, it may have paid the purchase price even though demand ends right afterward. If it buys too late, it may spend a lot on rent.

The optimal offline cost knowing \(T\) in advance:

\[
\boxed{\operatorname{OPT}(T)=\min\{T,B\}.}
\]

If \(T\le B\), renting the whole way is cheaper than or equal to buying. If \(T>B\), buying from the start costs \(B\), cheaper than renting the whole way.

## 8. Deterministic algorithm achieving competitive ratio 2

Consider the threshold strategy:

1. Rent for the first \(B\) units of time.
2. If demand ends before or right at time \(B\), do not buy.
3. If demand still continues after time \(B\), buy the equipment.

Pseudocode:

~~~text
ski_rental(B, demand):
    rented = 0
    while demand continues and rented < B:
        rent for one time unit
        rented = rented + 1

    if demand continues:
        buy the equipment
~~~

Analyze by two cases.

**Case 1: \(T\le B\).**

The algorithm only rents:

\[
C_A(T)=T.
\]

OPT also rents:

\[
\operatorname{OPT}(T)=T.
\]

The ratio equals 1.

**Case 2: \(T>B\).**

The algorithm pays \(B\) in rent and then \(B\) to buy:

\[
C_A(T)=B+B=2B.
\]

OPT buys immediately:

\[
\operatorname{OPT}(T)=B.
\]

Ratio:

\[
\frac{C_A(T)}{\operatorname{OPT}(T)}
=\frac{2B}{B}=2.
\]

Therefore:

\[
\boxed{C_A(T)\le2\,\operatorname{OPT}(T)}
\]

for all \(T\). The algorithm is 2-competitive.

## 9. Adversary proving the lower bound of 2

We prove no deterministic algorithm can achieve a competitive ratio smaller than 2 in the standard continuous ski rental model.

Consider an arbitrary deterministic algorithm. Because the algorithm cannot observe the ending time before it occurs, its purchase decision corresponds to a time threshold \(\tau\): if demand still exists at time \(\tau\), it buys. If it never buys, we consider that separately.

The adversary chooses demand to end right after time \(\tau\), i.e.:

\[
T=\tau+\varepsilon
\]

with \(\varepsilon>0\) very small. Online has rented for \(\tau\) units of time and paid an extra \(B\) to buy:

\[
C_A(T)=\tau+B.
\]

Consider two cases.

**If \(\tau\le B\).**

When \(\varepsilon\) is sufficiently small and \(\tau<B\), OPT still only rents:

\[
\operatorname{OPT}(T)=\tau+\varepsilon.
\]

The ratio approaches:

\[
\lim_{\varepsilon\to0^+}
\frac{B+\tau}{\tau+\varepsilon}
=1+\frac B\tau
\ge2.
\]

If \(\tau=B\), OPT buys at cost \(B\), while online rented \(B\) and bought for another \(B\), so the ratio equals 2.

**If \(\tau>B\).**

OPT buys immediately at cost \(B\). Online rented \(\tau\) and then bought:

\[
\frac{C_A(T)}{\operatorname{OPT}(T)}
=\frac{B+\tau}{B}
=1+\frac{\tau}{B}
>2.
\]

**If the algorithm never buys.**

The adversary chooses \(T>2B\). Online pays \(T\) in rent, while OPT buys at price \(B\), so:

\[
\frac{C_A(T)}{\operatorname{OPT}(T)}
=\frac TB>2.
\]

In all cases, there exists a demand duration making the algorithm's cost ratio at least 2 (or arbitrarily close to 2 in the case using \(\varepsilon\)). Because the deterministic algorithm was chosen arbitrarily, we have the lower bound:

\[
\boxed{\rho_{\mathrm{det}}\ge2.}
\]

Combining with the threshold algorithm in the previous section:

\[
\boxed{\rho_{\mathrm{det}}^*=2.}
\]

This is an example where an algorithm matches the lower bound proved by an adversary, so the optimal competitive ratio of the class of deterministic algorithms is determined exactly.

## 10. Intuition of the adversary in ski rental

The adversary exploits the lack of information about the ending time:

- If the algorithm buys early, the adversary ends demand right after the purchase. Renting would be cheaper for that short sequence.
- If the algorithm waits long, the adversary extends demand. OPT, knowing in advance, buys from the start, whereas online has already lost a lot of money on rent.

No deterministic purchase time avoids both kinds of situations. The threshold \(B\) balances the two risks and achieves ratio 2.

This is an important thinking pattern of the adversary method: create two types of futures that are indistinguishable at decision time, and then choose the future that makes the cost of the current decision disadvantageous.

## 11. Adversary and lower bound for paging

In the paging problem, a cache holds at most \(k\) pages. A request for a page not in the cache causes a page fault and requires loading the page.

The online algorithm does not know which page will be requested next. The adversary can choose a page not currently in the cache to force the algorithm to fault. When analyzing by phases, the adversary tries to create groups of requests forcing the online algorithm to replace pages frequently.

In the standard paging model with a \(k\)-page cache, any deterministic paging algorithm has a competitive ratio of at least \(k\) in the general case; marking algorithms achieve the \(k\)-competitive bound. This result requires a full phase proof and standard assumptions on cache, pages, and fault cost.

The paging example shows that the adversary can exploit the algorithm's storage state. Ski rental exploits purchase timing; paging exploits cache contents. Both rely on the fact that the algorithm must decide before knowing the next request.

## 12. The adversary does not need to know what OPT does

In a lower bound, the adversary typically only needs to:

1. Construct a sequence making online pay a large cost.
2. Exhibit a feasible offline strategy with small cost.

We do not necessarily have to fully describe OPT's optimal schedule. If a feasible offline strategy with cost \(U\) is found, then:

\[
\operatorname{OPT}(\sigma)\le U.
\]

When online has cost at least \(L\), we deduce:

\[
\frac{C_A(\sigma)}{\operatorname{OPT}(\sigma)}
\ge\frac LU.
\]

This is very useful because computing OPT exactly is often hard. An upper bound on OPT suffices to prove the online ratio is no smaller than a value.

## 13. Adversary method for upper bounds

Adversaries are often introduced to prove lower bounds, but analyzing the competitive ratio of a specific algorithm still requires an upper bound:

\[
C_A(\sigma)\le\rho\,\operatorname{OPT}(\sigma)+\beta.
\]

This inequality must be proved for all valid sequences, not just sequences generated by a specific adversary.

Some commonly used techniques:

- **Potential method:** define a potential \(\Phi\) to allocate current cost and future cost.
- **Charging argument:** assign online costs to operations or cost units of OPT.
- **Phase analysis:** split the sequence into structured segments and compare how often online/OPT pay costs in each segment.
- **Invariant:** maintain a relation between the online state and a reference state.

In ski rental, one can prove directly by splitting into \(T\le B\) and \(T>B\). For more complex problems, potential or charging arguments often yield cleaner upper bounds.

## 14. Additive constants and short sequences

The definition of competitive ratio typically allows:

\[
C_A(\sigma)\le\rho\,\operatorname{OPT}(\sigma)+\beta.
\]

The constant \(\beta\) can absorb:

- Cache initialization cost.
- Some initial page faults.
- Data structure setup cost.
- Fixed discrepancies on very short sequences.

\(\beta\) must not depend on sequence length or unbounded input values; otherwise it is no longer an additive constant by definition.

When proving an asymptotic lower bound, one can repeat the adversary structure many times so the proportional cost grows with the number of repetitions, while a fixed additive constant becomes negligible.

## 15. Correctness of adversarial sequences

An adversary proof must check:

1. Is every generated request valid?
2. Does the online algorithm truly not know future requests at decision time?
3. Does the adversary use information that the model does not allow observing?
4. Is the final sequence completely determined?
5. Is the online cost counted accurately according to the problem rules?
6. Is the comparison offline strategy feasible on that exact sequence?
7. Are additive constants handled properly?

If the adversary chooses a request based on the online state, it must explain why that is valid under the declared adversary type. For deterministic algorithms, we can simulate to obtain a fixed sequence; for randomized algorithms, this argument needs to be re-examined.

## 16. How strong is the adversary?

A lower bound depends on the adversary model:

- An adversary knowing only the initial state may be weaker than an adversary allowed to observe every decision.
- An adversary knowing the entire internal state may be stronger than an adversary seeing only external actions.
- An adversary allowed to stop the sequence at any moment can exploit purchase or page-replacement decisions.
- An adversary restricted in sequence length or request distribution may not achieve the same bound.

When stating results, it must be clearly stated what information the adversary is allowed to observe and by what rules it chooses requests. A lower bound in a strong adversary model does not automatically apply to an environment with weaker assumptions or a fixed input distribution.

## 17. Deterministic online and randomized online

A deterministic algorithm always makes the same decision when receiving the same request history. A randomized algorithm also uses random choices.

For deterministic algorithms:

- The adversary can simulate behavior and build a specific disadvantageous sequence.
- The competitive ratio is typically worst-case over sequences.

For randomized algorithms, one must state:

- Expected cost or high-probability guarantee.
- Oblivious or adaptive adversary.
- Whether the adversary observes random outcomes.

One cannot directly apply a lower bound for deterministic algorithms to randomized algorithms without checking the model. A randomized algorithm may avoid a disadvantageous sequence chosen adaptively against a deterministic decision, depending on the problem and adversary model.

## 18. When is the adversary method useful?

This method is particularly useful when:

- Input arrives over time and decisions cannot be undone.
- The algorithm must choose resources before knowing the next demand.
- Cache or memory has limited capacity.
- Jobs must be assigned to machines before knowing the total load.
- Buy/rent or resource on/off costs trade off over time.
- One wants to prove that no deterministic algorithm achieves a better competitive ratio.

Common problems include ski rental, paging/caching, online scheduling, online matching, list update, and sequential request-serving systems.

## 19. Limitations of the method

The adversary method does not automatically give us a good algorithm. It typically proves a limit that every algorithm in a class must suffer.

A lower bound may not be tight:

- The adversary may not have exploited all information yet.
- The upper bound on OPT may be too loose.
- The adversarial sequence may only prove a factor smaller than the true optimal value.
- The model may ignore input distributions or available forecast information.

If an algorithm's upper bound is \(\rho\) and the lower bound for all algorithms is \(\lambda\), we only know:

\[
\lambda\le\rho_{\mathrm{opt}}\le\rho.
\]

Only when the two bounds coincide is the optimal competitive ratio in that model determined.

## 20. Common mistakes

| Error | Why it is wrong | How to fix |
|---|---|---|
| Comparing online against an arbitrary offline strategy and calling it OPT | That strategy may not be optimal | Use \(\operatorname{OPT}\) or prove a valid upper bound on OPT |
| Letting the adversary modify already-processed requests | Violates the online sequence model | Only choose future requests |
| Not stating the adversary type | Bounds may depend on adaptive/oblivious | Declare observation rights and choice timing |
| Only making online expensive without bounding OPT | No competitive ratio yet | Construct a feasible offline strategy as a benchmark |
| Using one sequence for one algorithm to conclude for all algorithms | That sequence might not defeat another algorithm | Fix an arbitrary algorithm and construct a corresponding sequence |
| Dropping the additive constant | Short sequences can make the inequality false | Use \(\beta\) or handle small cases separately |
| Treating a lower bound as an upper bound | Proving one cannot do better does not give an algorithm achieving the bound | Add an algorithm and upper-bound analysis |
| Applying a deterministic argument to randomized algorithms | Random behavior changes valid adversarial sequences | State the adversary model and guarantee type |
| Confusing total cost with per-request cost | Can distort the competitive ratio | Clearly define cost function and sequence scope |
| Omitting the initial state | Online and OPT may incur different startup costs | Use the same initial state or account for costs separately |

## 21. Proof procedure using the adversary method

When needing to prove a lower bound for a deterministic online algorithm:

1. **Describe the problem.** Identify the request sequence, online decisions, and cost function.
2. **Define OPT.** Specify precisely its right to know the future and the same constraints as online.
3. **Fix a deterministic algorithm \(A\).** Do not assume a specific strategy if the goal is a lower bound for all algorithms.
4. **Choose the adversary model.** State which states or decisions the adversary is allowed to observe.
5. **Construct the request-generation rule.** Use an invariant or choices that make online incur cost.
6. **Prove the sequence is valid.** Do not alter the past or use out-of-model information.
7. **Lower-bound online cost.** Find \(L\) such that \(C_A(\sigma)\ge L\).
8. **Upper-bound OPT.** Exhibit an offline strategy with cost \(U\).
9. **Compare.** Deduce a ratio of at least \(L/U\), handling additive constants if needed.
10. **Generalize.** Because \(A\) is arbitrary, conclude for the entire class of deterministic algorithms.
11. **Find an algorithm matching the bound.** If aiming to prove optimality, build an algorithm with competitive ratio no greater than the lower bound.
12. **State assumptions.** Clearly specify input domain, initial state, adversary type, and cost model.

## 22. Self-check exercises

### Exercise 1

An online algorithm processes requests in order without knowing future requests. How does OPT differ from it?

**Answer:** OPT knows the entire request sequence in advance yet must still obey the same feasibility constraints and initial state.

### Exercise 2

For a minimization problem, what form does the \(\rho\)-competitive definition take?

**Answer:**

\[
C_A(\sigma)\le\rho\,\operatorname{OPT}(\sigma)+\beta
\]

for all valid sequences, where \(\beta\) is a sequence-independent constant.

### Exercise 3

In ski rental, the algorithm rents for \(B\) units of time and then buys if demand continues. What is the competitive ratio?

**Answer:** 2. If \(T\le B\), online equals OPT; if \(T>B\), online pays \(2B\) and OPT pays \(B\).

### Exercise 4

Why does the adversary choose the ending duration right after the purchase threshold of a ski rental algorithm?

**Answer:** If the algorithm buys early, short demand wastes the purchase money; if it buys late, prolonged demand makes paid rent plus purchase price exceed OPT significantly.

### Exercise 5

For a deterministic algorithm, why can an adaptively generated sequence still be used as a fixed input in a lower bound?

**Answer:** Simulating a deterministic algorithm makes all reactions and requests chosen by the adversary deterministic. After simulation, a specific sequence is obtained.

### Exercise 6

Prove online costs at least \(L\) and exhibit an offline strategy costing at most \(U\). What ratio bound is deduced?

**Answer:** Because \(\operatorname{OPT}\le U\), we have \(C_A/\operatorname{OPT}\ge L/U\) when costs are positive.

### Exercise 7

If a \(\rho\)-competitive algorithm and a lower bound \(\lambda\) for all deterministic algorithms are found, when is the optimal ratio known?

**Answer:** When \(\lambda=\rho\), the two bounds match and determine the optimal competitive ratio in the stated model.

## 23. Conclusion

The adversary method proves limits of online algorithms by constructing disadvantageous request sequences. For minimization problems, we compare online cost with OPT on the same sequence and typically prove:

\[
C_A(\sigma)\le\rho\,\operatorname{OPT}(\sigma)+\beta
\]

for an upper bound, or construct a sequence making the cost ratio reach at least a certain value for a lower bound. For deterministic algorithms, the adversary can simulate decisions to produce a specific sequence; the lower bound then applies to each fixed algorithm.

Ski rental fully illustrates balancing two unfavorable futures: buying after \(B\) units of rent achieves ratio 2, while the adversary stops demand right after the purchase threshold to prove no deterministic algorithm is better in the standard model. A correct proof must clearly state the adversary's rights, sequence validity, online cost, the offline strategy used to bound OPT, and how additive constants are handled. When an algorithm's upper bound matches the adversary's lower bound, we obtain the optimal competitive ratio for the class of algorithms and model under consideration.
