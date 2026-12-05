# Randomized algorithms against oblivious versus adaptive adversaries

In online algorithm analysis, input appears incrementally over time. The algorithm must make decisions while knowing only the part of the input that has arrived, whereas future requests are not yet revealed. A randomized algorithm uses internal random bits to choose among multiple valid actions. Its outcome can therefore differ between two runs on the same request sequence.

To evaluate such an algorithm fairly, we must state clearly who generates the request sequence and what that sequence creator knows. An **oblivious adversary** chooses the entire input sequence before the algorithm's random bits are flipped. An **adaptive adversary** can observe the history that has unfolded, including the algorithm's public decisions, and then choose the next request based on that history. A stronger model may let the adversary know even the current random choice before deciding the request; this is an assumption that must be stated separately because it can eliminate the benefit of randomization.

This distinction directly affects expected guarantees. With an oblivious adversary, the input sequence is fixed and the expectation is taken solely over the algorithm's random bits. With an adaptive adversary, the input sequence can depend on the randomized decisions already revealed; we must analyze both the algorithm's randomness and the adversary's request-selection strategy together.

This lesson belongs to the **Computer Science Algorithm Analysis** course, where we evaluate correctness, time, memory, and algorithm quality by input scale. We will build adversary models, write expected competitive guarantees, compare adversary observation levels, analyze an online resource-selection example, and introduce Yao's principle for proving lower bounds for randomized algorithms.

After this lesson, you can:

- Distinguish an online algorithm from an algorithm knowing the entire input in advance.
- Explain the role of internal random bits in an algorithm.
- Define an oblivious adversary and an adaptive adversary.
- Distinguish an adversary seeing only public history from an adversary knowing unused random bits.
- Write an expected competitive guarantee for a fixed input sequence.
- Analyze how a request sequence changes when an adversary adapts to prior decisions.
- Compare expected cost, worst-case cost, and high-probability guarantees.
- Use examples to recognize when randomization provides an advantage.
- Describe Yao's principle and the procedure of using an input distribution to prove a lower bound.
- State the adversary model clearly when reporting algorithm analysis results.

## 1. Online algorithms and sources of randomness

An online algorithm processes requests in order of appearance. When receiving the \(t\)-th request, the algorithm knows:

- Requests that have arrived from the start up to time \(t\).
- The current state produced by prior decisions.
- Other public information permitted by the model.

The algorithm does not know future requests, unless the problem specifies forecast information or additional advice.

### Online decisions

For example, a storage system has finite cache capacity. When a data page is requested:

- If the page is in the cache, the system serves it immediately.
- If the page is not present, the system must load the page.
- If the cache is already full, the system must choose which page to evict.

The eviction decision affects the cost of subsequent requests. The algorithm must decide based on the current state without knowing for sure which page will be requested next.

### Internal randomization

A randomized algorithm can use random bits to:

- Choose a representative element.
- Distribute requests across servers.
- Choose a page or item to evict.
- Break ties among choices.
- Shuffle processing order.
- Choose a data structure or algorithm branch.

Let \(R\) be the entire source of internal randomness. When fixing input \(\sigma\), the run outcome can be written:

\[
A(\sigma;R).
\]

The running cost is a random variable:

\[
C_A(\sigma;R).
\]

The expectation over the algorithm's randomness is:

\[
\mathbb{E}_R[C_A(\sigma;R)].
\]

This notation makes clear that the input is held fixed, while random bits may vary.

### Algorithm randomness and input randomness

These two sources of randomness are different:

- **Randomized algorithm:** the input can be fixed, and the algorithm itself flips random bits.
- **Random input:** the algorithm can be completely deterministic, yet the input sequence is drawn from a probability distribution.

An average-case analysis over random data is not automatically a randomized-algorithm analysis. When both sources are present, it must be clearly stated which source the expectation is taken over:

\[
\mathbb{E}_{\sigma,R}[C_A(\sigma;R)].
\]

If the input is generated independently of the algorithm's random bits, the input distribution and internal random distribution can be analyzed separately and then combined.

## 2. Adversaries in online analysis

An adversary is a model used to describe how request sequences are generated. An adversary is not necessarily a real person; it can be a mathematical rule choosing inputs to make the algorithm as expensive as possible.

An analysis result is meaningful only when stating clearly what the adversary is allowed to observe and at what time it decides.

### Oblivious adversary

An oblivious adversary chooses the entire input sequence before the algorithm flips its random bits.

Call that sequence \(\sigma\). The adversary can know the algorithm, know the random distribution, and choose the hardest sequence for the algorithm in general. However, it does not know the outcome of the specific random flips that will occur in the run.

For a fixed \(\sigma\), we evaluate:

\[
\mathbb{E}_R[C_A(\sigma;R)].
\]

Important point: an oblivious adversary does not mean choosing inputs naively or randomly. It can choose the worst-case sequence, provided that decision does not depend on the outcomes of random bits not yet used by the algorithm in the run under consideration.

### Adaptive adversary

An adaptive adversary chooses the next request based on the observed history. History may include:

- Requests already sent.
- Public actions of the algorithm.
- State or outcomes that the system exposes.
- Hits, misses, data loads, or evictions that have occurred.

Denote \(h_t\) as the history before the \(t\)-th request. The adversary strategy can choose:

\[
\sigma_t=f(h_t).
\]

Because the algorithm's prior random decisions can appear in \(h_t\), the generated request sequence can depend on internal randomness.

### Adaptive but nonanticipating adversary

In the model commonly used for online algorithms, the adversary can observe what the algorithm has exposed and choose the next request, yet does not know in advance the independent random bits that the algorithm has not yet flipped.

This is a **nonanticipating** model in the sense that the adversary cannot predict future random choices. The algorithm can still retain an advantage through fresh bits drawn independently after the current request has been chosen.

### Adversary knowing the current random bit

A stronger model allows the adversary to know the outcome of the algorithm's random choice before choosing the corresponding request. Then, it can deliberately choose an input disadvantageous to the exact action just chosen.

If an algorithm picks a random action to hide its decision from the adversary, assuming the adversary sees that random bit removes the concealment. Many randomized guarantees no longer hold in this strong model.

Because the term adaptive adversary is sometimes used with different observation levels in the literature, when presenting a theorem describe the specific observation rights instead of just writing the label adaptive.

## 3. Comparison table of adversary models

| Model | Request selection timing | Can use prior decision history? | Knows future random bits? |
|---|---|---|---|
| Oblivious | Fixes entire sequence before the run | Does not adapt to the run's history | No |
| Adaptive, nonanticipating | Chooses each request based on public history | Yes | No |
| Knowing current choice | Chooses request after seeing current random action | Yes, including just-revealed action | Model may assume knowing relevant choice before request is finalized |

The more information and later input-selection power the adversary has, the harder the guarantee problem is for the algorithm.

### What needs to be fixed in the model

A complete description should answer:

1. Does the adversary know the algorithm's code or only its interface?
2. Does the adversary know the algorithm's probability distribution?
3. At what time does the adversary see public decisions?
4. Does the adversary see random bits before the algorithm uses them?
5. Can the adversary alter already-sent requests or only choose new requests?
6. Does the adversary have limits on time, memory, or number of observations?

One must not deduce a guarantee for a stronger model from a theorem proved only for a weaker model.

## 4. Expected competitive guarantees against an oblivious adversary

In competitive analysis, we compare the cost of an online algorithm with the cost of an optimal offline algorithm knowing the entire request sequence.

Let:

- \(A\) be a randomized online algorithm.
- \(\sigma\) be a fixed request sequence.
- \(C_A(\sigma;R)\) be the cost of A with randomness source \(R\).
- \(OPT(\sigma)\) be the optimal offline cost on the same sequence.

Against an oblivious adversary, an expected competitive guarantee has the form:

\[
\boxed{
\mathbb{E}_R[C_A(\sigma;R)]
\le \rho\,OPT(\sigma)+\beta
}
\]

for all fixed sequences \(\sigma\).

Where:

- \(\rho\) is the competitive factor.
- \(\beta\) is an additive constant, often used to handle startup costs or small cases.
- Expectation is taken only over the algorithm's random bits because \(\sigma\) has already been fixed.

If \(\beta=0\), the inequality states that the expected cost does not exceed \(\rho\) times the optimal offline cost.

### Meaning of the quantifier "for all sequences"

The guarantee does not mean the algorithm runs well on a favorably chosen average sequence. It must hold for every sequence \(\sigma\) that an oblivious adversary can choose.

The adversary can choose the sequence after studying the algorithm and its random distribution, yet before knowing the specific coin flips. Therefore, the analysis must still consider the worst-case input.

### Do not confuse expectation with every single run

The inequality above does not assert that every run has cost smaller than \(\rho OPT+\beta\). Some runs can be more expensive, as long as the average over randomness satisfies the guarantee.

If the application needs to bound the risk of an individual run, a probabilistic guarantee is additionally required, such as:

\[
\Pr_R\left[
C_A(\sigma;R)\le K
\right]\ge1-\delta.
\]

An expected guarantee and a high-probability guarantee are two different kinds of results.

## 5. Guarantees when the adversary is adaptive

With an adaptive adversary, the request sequence is no longer necessarily fixed before random decisions. Let the adversary's strategy be denoted \(\mathcal{B}\), and the generated sequence be:

\[
\sigma=\sigma(\mathcal{B},R).
\]

This sequence can depend on the public decision history, so both the cost and the input sequence itself are random variables.

A form of expected guarantee that may be required is:

\[
\boxed{
\mathbb{E}_{R,\mathcal{B}}[C_A]
\le
\rho\,
\mathbb{E}_{R,\mathcal{B}}[OPT(\sigma)]
+\beta
}
\]

for all adversary strategies \(\mathcal{B}\) belonging to the specified model.

One must read the definition of each problem carefully: some sources use expectation of the ratio, some use ratio of expectations, and some compare against an adversary with the same observation rights. These definitions are not automatically equivalent.

### Why is the analysis harder?

With a fixed sequence, we can consider one input and take expectation over random bits. With an adaptive adversary:

- Prior decisions can change the next request.
- The algorithm's state and the distribution of the next request can depend on each other.
- Events in different rounds are not necessarily independent.
- One cannot replace an adaptive random sequence with an arbitrary fixed sequence without proving that replacement step is valid.

A commonly used analysis method is to consider history \(h_t\), condition on that history, and then compute the conditional expectation of cost at the next step.

### Conditional expectation

If \(X_t\) is the cost at step \(t\), we have:

\[
\mathbb{E}[X_t]
=
\mathbb{E}\left[
\mathbb{E}[X_t\mid h_t]
\right].
\]

We can prove that for every valid history \(h_t\), the expected cost at the next step is bounded by some quantity. Then take the outer expectation and sum across steps.

This method is useful because it allows the adversary to adapt to the past while keeping new random bits independent of the known history.

## 6. One-step example: choosing a location before a request arrives

Consider a service with two locations A and B. Before the next request is announced, the system must place a hot replica at one location. Then, a request arrives from A or B:

- If the hot replica is at the requested location, service cost is 1.
- If at the other location, cost is 2 because data must be transferred.

The online algorithm does not know the request in advance. The optimal offline algorithm knows the request and can place the replica at the right location, so:

\[
OPT=1.
\]

### Randomized algorithm

The algorithm chooses A or B with equal probability:

\[
\Pr[\text{choose A}]=\Pr[\text{choose B}]=\frac12.
\]

### Oblivious adversary

The adversary fixes the request to be A before the algorithm flips a coin.

- With probability \(1/2\), the algorithm chooses A and pays cost 1.
- With probability \(1/2\), the algorithm chooses B and pays cost 2.

Expectation:

\[
\mathbb{E}[C_A]
=
\frac12\cdot1+\frac12\cdot2
=
\frac32.
\]

If the adversary fixes B, the expected result is still \(3/2\). Therefore, in this model, an oblivious adversary cannot use specific random outcomes to always force the system to pay cost 2.

The expected competitive factor of the example is:

\[
\frac{\mathbb{E}[C_A]}{OPT}
=
\frac{3/2}{1}
=
\frac32.
\]

### Adversary seeing the current choice

If the adversary is allowed to see the chosen location before sending the request, it always sends the request to the other location. Then, the algorithm pays cost 2 with probability 1:

\[
\mathbb{E}[C_A]=2.
\]

The ratio relative to optimum is 2.

The example shows that the same algorithm can have different guarantees when the adversary's observation rights change. This is a simple game to illustrate the model; in a real online problem, the exact arrival time of the request and the time the decision is made public must be determined.

## 7. Multi-round example: adversary adapting to history

Suppose a system has two servers and an algorithm assigns incoming requests to a server. Each subsequent request can change the current load. The algorithm uses randomness to select one of the low-load servers.

An oblivious adversary must fix the entire request sequence before the run. It can choose a sequence creating hard-to-balance loads, yet cannot modify the \((t+1)\)-th request after seeing the exact server the algorithm chose at step \(t\).

An adaptive adversary can observe public assignment decisions. It chooses the next request to exploit the load state just formed. For example, it can send a large request to the server currently having high load if the system's rules force that request onto that server.

To prove a guarantee against this adversary, we need to model:

- The load state after each step.
- The information observable by the adversary.
- The algorithm's choice distribution conditioned on state.
- How the adversary chooses the next request.
- The cost of each request and the optimal offline cost on the actual sequence.

It is not sufficient to analyze each step as if requests were independent if the adversary can create correlations between new requests and old state.

## 8. When does randomization help?

Randomization can help when a deterministic algorithm is easily exploited by an input sequence tailored specifically to its decision rule.

### Breaking predictable patterns

A deterministic algorithm may always pick the same element when there are multiple equivalent choices. An adversary knowing this rule can craft inputs making that choice continually disadvantageous. Choosing randomly among candidates makes specific actions harder to predict.

### Avoiding fixed bad cases

Some randomized algorithms have good expectation on every fixed input sequence, even though each sequence can still produce an expensive run. An oblivious adversary cannot tailor the sequence to specific random outcomes, so it cannot always pick the disadvantageous branch after observing the flipped bit.

### Not automatically protecting against a strong adversary

If a random decision is made public before the adversary chooses a request, the adversary can react to that decision. Randomization only creates an advantage when there is genuine uncertainty for the adversary in the model.

### Randomization does not replace correctness

Every outcome producible by random bits must satisfy the correctness conditions required by the problem. If the algorithm is only correct with high probability, the error probability and error-control method must be stated.

## 9. Expected cost, worst-case cost, and high probability

A randomized algorithm can be evaluated in multiple ways. An expected result must not be used to claim that the algorithm always has low cost.

### Expected cost

\[
\mathbb{E}[C_A(\sigma;R)].
\]

This is the average cost across runs on the same fixed sequence \(\sigma\). Some runs can far exceed the average value.

### Worst-case cost over random bits

\[
\max_R C_A(\sigma;R).
\]

This quantity considers the most expensive outcome that can occur while holding the input fixed. It is usually much stronger than expectation and may not be useful if very bad outcomes have tiny probability.

### High-probability guarantee

A guarantee of the form:

\[
\Pr_R[C_A(\sigma;R)\le K(n)]\ge1-\delta
\]

states that cost does not exceed \(K(n)\) with probability at least \(1-\delta\). Here \(n\) denotes input size, while \(\delta\) is the allowable failure probability.

Markov's, Chebyshev's, Chernoff bounds, or other concentration tools may be needed to convert expectations into probability guarantees, depending on independence and distribution conditions.

### Comparison table

| Result type | What is guaranteed | What is not guaranteed |
|---|---|---|
| Expectation | Average cost | Every run is good |
| Worst-case over random bits | Every valid random outcome | May be overly conservative |
| High probability | Good cost with probability at least \(1-\delta\) | Still has outlier probability |
| Average over inputs | Performance under a data distribution | Performance on all sequences |

In reports, state clearly whether expectation is taken over random bits, over input distribution, or both.

## 10. Analysis via history and conditional expectation

For an adaptive adversary, an important tool is conditioning on history.

Let \(H_t\) be all public information before the algorithm processes the \(t\)-th request. The algorithm chooses action \(A_t\) using a fresh random source \(R_t\). The adversary chooses request \(X_t\) based on \(H_t\), under the nonanticipating model.

After \(X_t\) is chosen, the algorithm uses \(R_t\) to decide and the history is updated.

### Information sequence

~~~text
H_t: lịch sử đã công khai
       |
       v
Đối thủ chọn X_t dựa trên H_t
       |
       v
Thuật toán dùng R_t độc lập để chọn A_t
       |
       v
Phát sinh chi phí C_t và cập nhật trạng thái
       |
       v
H_{t+1}: lịch sử mới được công khai
~~~

In this model, the adversary can choose requests based on the past yet does not know the new random bit \(R_t\) before choosing \(X_t\).

### Conditional inequality

If it is proved for every valid history:

\[
\mathbb{E}[C_t\mid H_t]\le b_t(H_t),
\]

then taking expectation on both sides:

\[
\mathbb{E}[C_t]\le\mathbb{E}[b_t(H_t)].
\]

Summing over \(t=1,\ldots,n\):

\[
\mathbb{E}\left[\sum_{t=1}^{n}C_t\right]
\le
\sum_{t=1}^{n}\mathbb{E}[b_t(H_t)].
\]

This is how a per-step guarantee is converted into a total-cost guarantee. If \(b_t\) is a constant \(b\), we obtain bound \(nb\).

### Why not assume steps are independent?

The adversary can choose a new request based on history. Therefore, \(X_t\) and \(X_{t+1}\) can be dependent. However, if \(R_t\) is a fresh bit independent of history before being used, we can still compute conditional expectation given \(H_t\).

Independence conditions must be stated accurately. If the algorithm reuses old bits or the randomness source leaks, the conditional argument may no longer hold as expected.

## 11. Yao's principle: using random inputs to prove lower bounds

Yao's principle is an important tool for proving that no randomized algorithm can beat a certain lower bound in the oblivious adversary model.

The idea is to convert the question:

"How good is a randomized algorithm on the worst-case sequence?"

into the question:

"Is there an input distribution that makes every deterministic algorithm have high expected cost?"

If an input distribution hard for every deterministic algorithm is found, we can deduce a lower bound for randomized algorithms against an oblivious adversary.

### Finite cost matrix

Suppose there are:

- A set of deterministic algorithms \(D_1,\ldots,D_k\).
- A set of inputs \(\sigma_1,\ldots,\sigma_m\).
- Cost \(C_{ij}\) when deterministic algorithm \(D_i\) processes input \(\sigma_j\).

A randomized algorithm can be viewed as selecting a deterministic algorithm according to a probability distribution over choices \(D_i\), corresponding to fixing all random bits in advance.

An oblivious adversary chooses an input column or a distribution over columns. Expected cost is a linear function of the algorithm's distribution and the input distribution.

In a finite two-player game, the minimax principle allows swapping the order of optimization between the algorithm's distribution and the input distribution under appropriate assumptions. This is the foundation of Yao's principle.

### Intuitive statement

If we find a distribution \(D\) over input sequences such that every deterministic online algorithm has expected cost at least \(L\) when input is drawn from \(D\), then every randomized algorithm also has a fixed sequence on which its expected cost is at least at the corresponding level.

The input is drawn from distribution \(D\) independently of the algorithm's random bits. Therefore, this is a lower bound against an oblivious adversary.

### Note on the competitive ratio

When proving a lower bound for the competitive ratio, one cannot always take an absolute cost lower bound and divide arbitrarily. One must choose an objective function matching the competitive definition, such as cost normalized by \(OPT(\sigma)\) when \(OPT(\sigma)>0\), or consider cost minus \(\rho OPT(\sigma)\) to prove a given factor \(\rho\) cannot be achieved.

The input distribution must be chosen so that comparison with the offline optimum remains valid on sequences in the support of the distribution.

## 12. Procedure for applying Yao's principle

A Yao-style proof typically has the steps:

1. **Choose an input family:** identify a suitably structured set of request sequences.
2. **Construct a distribution:** assign probabilities to sequences independently of the algorithm's random bits.
3. **Consider an arbitrary deterministic algorithm:** do not assume any specific algorithm.
4. **Compute expected cost:** take expectation over the chosen input distribution.
5. **Prove a uniform lower bound:** show every deterministic algorithm has expected cost at least \(L\).
6. **Transfer to randomized algorithms:** use minimax/Yao's principle to deduce the corresponding lower bound.
7. **Verify the model:** ensure the adversary is oblivious and the objective function matches the competitive definition in use.

### Why is the "every deterministic algorithm" step crucial?

If only one specific deterministic algorithm is analyzed, the result says nothing about other deterministic algorithms. A randomized algorithm can be a probabilistic combination of many deterministic strategies. The lower bound must apply to every deterministic strategy in the considered set.

### Why must the distribution be independent of random bits?

If the input distribution is chosen after observing current random outcomes, we have moved to a stronger adaptive adversary model. The standard minimax argument for an oblivious adversary cannot be applied verbatim to that situation.

## 13. Small matrix example for Yao

Consider two deterministic algorithms \(D_A,D_B\) and two inputs \(\sigma_A,\sigma_B\). Costs are given by the table:

| Algorithm | \(\sigma_A\) | \(\sigma_B\) |
|---|---:|---:|
| \(D_A\) | 1 | 3 |
| \(D_B\) | 3 | 1 |

If the adversary knows which deterministic algorithm is chosen, it picks the input making cost equal to 3.

A randomized algorithm chooses \(D_A\) or \(D_B\) with probability \(1/2\). If the adversary fixes \(\sigma_A\) beforehand, expected cost is:

\[
\frac12\cdot1+\frac12\cdot3=2.
\]

If the adversary fixes \(\sigma_B\), expected cost also equals 2.

Thus, a balanced random mixture avoids having a fixed input always force the algorithm to pay cost 3. However, if the adversary can observe the choice \(D_A\) or \(D_B\) before selecting the input, it will pick the column causing cost 3.

This table illustrates game structure and the role of information ordering. It is not by itself a proof of a competitive ratio for a real problem; doing that requires defining \(OPT\), the set of valid sequences, and the complete objective function.

## 14. Comparing deterministic and randomized algorithms

| Aspect | Deterministic algorithm | Randomized algorithm |
|---|---|---|
| Decision on same history | Fixed | May vary with random bits |
| Worst-case analysis | Considers worst input sequence | May consider both input and random bits |
| Expectation | Possibly only over input distribution | May be over random bits, input, or both |
| Adversary | Can exploit fixed rules | Adversary model determines benefit of randomness |
| Reproducibility | Usually easy to reproduce | Requires fixing seed or saving randomness source |
| Guarantee | Usually deterministic for all valid inputs | May be expectation or high probability |

Randomization does not automatically make an algorithm better. It can reduce expected cost against a certain class of adversaries, yet can increase coordination overhead, make results harder to reproduce, or create probability of bad cases.

## 15. How to read a theorem about randomized algorithms

When encountering the statement "algorithm A has expected competitive factor \(\rho\)", check the following points:

- **Adversary:** oblivious, nonanticipating adaptive, or fully informed?
- **Target of expectation:** algorithm's random bits, random input, or both?
- **Comparison function:** does \(OPT\) know the entire sequence or have the same information limit?
- **Cost:** measures service count, loads, time, memory, or weighted cost?
- **Additive constant:** is \(\beta\) present or not?
- **Probability:** average guarantee or probability at least \(1-\delta\)?
- **Input:** all sequences, fixed-length sequences, or sequences satisfying special conditions?
- **Randomness source:** are flips independent and kept secret as assumed?

A theorem holds only in the model in which it was proved. One must not turn a competitive factor against an oblivious adversary into a guarantee against every adaptive adversary without an additional proof.

## 16. Designing algorithms robust against adaptive adversaries

When a system must face an adversary able to observe history, several design principles are useful.

### Keep unused randomness secret

If the algorithm must rely on fresh random bits, do not expose the seed or generator state before the relevant decision is executed. If the adversary knows the entire seed, it can predict future actions.

### Draw fresh randomness at the right time

A bit drawn early and exposed prematurely can be exploited by the adversary. In some models, drawing an independent bit right before the decision helps preserve unpredictability.

### Limit information leakage

Public outputs, response times, load status, and error messages can reveal information about internal choices. Adversary analysis should examine actual observation channels, not just formal return values.

### Do not rely on false independence assumptions

If the adversary adjusts inputs based on prior behavior, requests can be correlated. The algorithm must be analyzed via conditioning or an appropriate probabilistic model, not by assuming requests are independent without basis.

### Measure actual costs

Randomization can increase memory accesses, scatter data, or cause uneven load. When deploying, measure time, load imbalance, memory, and stability on sequences representative of the adversary model.

## 17. Common mistakes

**Calling every bad input an adaptive adversary.** A bad sequence fixed before the random bits still belongs to the oblivious adversary model.

**Assuming an oblivious adversary does not know the algorithm.** The adversary can know the algorithm and its random distribution; it simply cannot adjust the sequence based on specific random outcomes of the run.

**Applying oblivious-adversary guarantees to adaptive adversaries.** History observation rights can make the request sequence depend on prior random decisions.

**Failing to distinguish adaptive and fully informed.** An adversary seeing past actions does not necessarily know future random bits. Observation timing must be stated.

**Confusing random input with randomized algorithm.** The two sources of randomness differ and produce different expectations.

**Assuming expectation is a bound for every run.** An algorithm with small expectation can still have some very expensive runs.

**Forgetting the optimal offline cost.** Competitive ratio requires comparing against \(OPT\) on the exact request sequence that arose.

**Applying Yao while checking only one deterministic algorithm.** The bound must be proved for every deterministic algorithm in the considered class.

**Choosing an input distribution depending on the algorithm's random bits.** This changes the adversary model and breaks the standard Yao argument.

**Ignoring information ordering.** Who knows what and at what time can determine the analysis outcome.

**Failing to distinguish ratio of expectations from expectation of ratios.** The two quantities can differ, especially when the input sequence and \(OPT\) are random variables.

## 18. Self-check exercises

### Exercise 1 — Oblivious adversary

The adversary chooses the entire request sequence before the algorithm flips random bits. Which model is this?

**Answer:** Oblivious adversary.

### Exercise 2 — Adaptive adversary

The adversary observes public actions in the previous round and only then chooses the request for the next round. Which model is this?

**Answer:** Adaptive adversary. If it does not know future random bits, this is the nonanticipating adaptive model.

### Exercise 3 — Expected guarantee

For a fixed sequence \(\sigma\), write the form of an expected competitive guarantee.

**Answer:**

\[
\mathbb{E}_R[C_A(\sigma;R)]
\le \rho OPT(\sigma)+\beta.
\]

### Exercise 4 — Source of expectation

If a deterministic algorithm runs on randomly drawn input, over what source is the expectation taken?

**Answer:** Over the input distribution. The algorithm has no internal random bits in this model.

### Exercise 5 — Location-selection example

The algorithm randomly chooses A or B with equal probability. Cost for the right location is 1, wrong location is 2. The adversary fixes A before the algorithm flips the coin. What is the expected cost?

**Answer:**

\[
\frac12\cdot1+\frac12\cdot2=\frac32.
\]

### Exercise 6 — Adversary seeing the action

In the example above, the adversary sees the chosen location and then sends the request to the other location. What is the cost?

**Answer:** \(2\) with probability 1.

### Exercise 7 — High-probability guarantee

Does a small expected guarantee mean every run has small cost?

**Answer:** No. A probabilistic inequality or worst-case bound over random bits is additionally required.

### Exercise 8 — Yao

To use Yao's principle to prove a lower bound for randomized algorithms, what object do we typically construct?

**Answer:** A distribution over input sequences independent of the algorithm's random bits, and then prove every deterministic algorithm has sufficiently large expected cost under that distribution.

### Exercise 9 — Conditional expectation

Why is history-based analysis \(H_t\) useful against an adaptive adversary?

**Answer:** Because it allows analyzing the next decision conditioned on observed history, while fresh random bits can still be independent of history by assumption.

### Exercise 10 — Adversary model

A theorem only proves a guarantee against an oblivious adversary. Can we conclude that guarantee holds against every adaptive adversary?

**Answer:** No. A separate proof is needed for the adaptive model with the stated observation rights.

## 19. Lesson completion criteria

You have mastered randomized algorithms against oblivious versus adaptive adversaries when you can:

- Describe the information an online algorithm knows at each step.
- Distinguish an algorithm's random bits from a random input distribution.
- Define an adversary that fixes the entire sequence before the run.
- Define an adversary that chooses requests based on public history.
- Distinguish a nonanticipating adversary from an adversary knowing the current random choice.
- Write an expected competitive guarantee for a fixed sequence.
- Explain why an adaptive sequence can correlate with prior random decisions.
- Use conditional expectation to analyze step by step.
- State correctly the limits and usage of Yao's principle.
- Distinguish expected, worst-case, and high-probability guarantees.
- Clearly state the adversary model and expectation variables in an analysis result.

Randomization is meaningful only relative to the information the adversary is allowed to observe. An oblivious adversary must choose the sequence before knowing specific random outcomes; an adaptive adversary can leverage public history to adjust subsequent requests. When analyzing, establish the information ordering first, and only then choose the appropriate expectation, competitive, or Yao tool.
