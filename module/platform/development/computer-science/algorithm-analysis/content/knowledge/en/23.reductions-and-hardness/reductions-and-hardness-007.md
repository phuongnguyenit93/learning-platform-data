# Complexity classes P, NP, and polynomial-time verifiers with certificates

Complexity theory classifies problems according to the amount of resources required to solve them as input size grows. Two foundational classes are **P** and **NP**. The class P consists of decision problems solvable by a deterministic algorithm in polynomial time. The class NP consists of decision problems for which every YES answer can be verified in polynomial time when given an appropriate certificate.

A practical way to understand NP is: if the answer to the problem is YES, there may exist a short piece of evidence allowing a fast verifier to confirm that answer. The certificate does not need to help us find the solution; it only needs to be sufficient to check a proposed solution. For NO answers, the definition of NP does not require that a similarly short certificate exist to confirm that no solution exists.

For a language \(L\), we have:

\[
L\in P
\]

if there exists a deterministic Turing machine deciding \(L\) in polynomial time in the input length. We have:

\[
L\in NP
\]

if there exists a verifier \(V(x,c)\) running in polynomial time and a polynomial bounding the certificate length, such that:

\[
\boxed{
x\in L
\iff
\exists c,\ |c|\leq p(|x|):
V(x,c)=1.
}
\]

Here \(x\) is the input, \(c\) is the certificate, \(p\) is a polynomial, and \(V\) returns accept or reject.

This lesson belongs to **Computer Science Algorithm Analysis**, focusing on analyzing correctness, time, and space of algorithms, while situating lower bounds and hard problems within the context of computational models. We will determine how to measure input size, define P and NP, construct verifiers, examine examples of SAT, CLIQUE, and paths, and then analyze the relationship between the two classes along with the open question of whether \(P\) equals \(NP\).

After this lesson, you can:

- Distinguish decision problems from optimization problems.
- Explain why complexity is measured in terms of input encoding length.
- State the definition of class P using polynomial time.
- State the definition of NP using certificates and polynomial-time verifiers.
- Distinguish certificate verification correctness from finding a certificate.
- Prove a problem belongs to NP by specifying the certificate, verifier, and both directions of correctness.
- Explain how nondeterministic Turing machines characterize NP.
- Construct verifiers for SAT, CLIQUE, and path problems.
- Prove \(P\subseteq NP\).
- Identify statements not yet known regarding the relationship between \(P\) and \(NP\).
- Conceptually distinguish NP from NP-hard, NP-complete, and coNP.
- Avoid common mistakes when reasoning about certificates and polynomial time.

## 1. Decision problems and input size

P and NP are defined primarily for **decision problems**. A decision problem takes an input and answers YES or NO.

Examples:

- Does graph \(G\) have a path from \(s\) to \(t\) of length at most \(K\)?
- Does Boolean formula \(F\) have an assignment making the formula true?
- Does graph \(G\) have a clique containing at least \(k\) vertices?
- Is there a subset of numbers summing to \(K\)?

We can represent a decision problem by a language \(L\), the set of strings encoding those inputs whose answer is YES:

\[
L=\{x\mid x\text{ is a YES instance of the problem}\}.
\]

An algorithm deciding \(L\) must accept exactly the strings in \(L\) and reject every string not in \(L\).

### Input length

Notation:

\[
n=|x|
\]

is the number of symbols or bits in the encoding of input \(x\). Time complexity is measured in \(n\), not necessarily in the numerical values of the numbers appearing in the input.

For example, an integer \(N\) written in binary requires about:

\[
\lfloor\log_2 N\rfloor+1
\]

bits. An algorithm running in \(O(N)\) is not polynomial in the encoding length \(\log N\). If \(N\) can be very large relative to the number of bits used to represent it, \(O(N)\) can be exponential time in the input size.

### Why does encoding matter?

The same object can have multiple encodings. When analyzing complexity, one must state or implicitly use a standard and reasonable encoding. Standard encodings usually must allow reading, checking, and converting between one another at polynomial cost.

For a graph with \(V\) vertices and \(E\) edges:

- An adjacency list has size proportional to \(V+E\), plus the cost of encoding vertex labels.
- An adjacency matrix has size proportional to \(V^2\).
- A certificate listing vertices or edges must also be counted in terms of the number of bits needed to write it.

When saying a verifier runs in polynomial time, that polynomial is measured in the total encoding length of the input and certificate, or by a clearly stated polynomial bound on the input length.

## 2. Polynomial time and the class P

The class **P** (polynomial time) is the set of decision problems solvable by a deterministic algorithm in polynomial time.

A problem \(L\) belongs to P if there exists an algorithm \(A\) and a constant \(k\) such that for every input \(x\):

\[
T_A(|x|)=O(|x|^k).
\]

One can generally use a polynomial \(p(n)\) to bound the time:

\[
T_A(n)\leq p(n).
\]

### What is a deterministic algorithm?

In a deterministic model, at each step, the current state and symbol being read uniquely determine the next step. The same input always produces the same computation.

For example, finding shortest paths via Dijkstra with non-negative weights, sorting via mergesort, and checking connectivity via BFS all have polynomial-time algorithms in standard representation sizes.

### Some problems in P

| Decision problem | Algorithm idea | Typical time bound |
|---|---|---:|
| Checking a path in a graph | BFS or DFS | \(O(V+E)\) |
| Testing whether a number is prime | Primality testing algorithm polynomial in bit count | Polynomial in \(\log N\) |
| Sorting then checking an element at a requested position | Sorting | \(O(n\log n)\) comparisons |
| Finding a minimum spanning tree of weight at most \(K\) | Kruskal or Prim | Polynomial |
| Checking perfect matching in a bipartite graph | Polynomial-time matching algorithm | Polynomial |

An algorithm with time \(O(n^{100})\) is still polynomial by definition. In practice, a high degree and large constants may render it unusable, yet the classification P only concerns polynomiality and sets no specific practical threshold.

### P is a class of problems, not a single algorithm

When saying a problem belongs to P, we assert that there exists at least one deterministic algorithm running in polynomial time. That does not mean every algorithm solving the problem is fast. A brute-force implementation can take exponential time even though the problem still belongs to P because a better algorithm exists.

## 3. Certificates and verifiers

A **certificate** (or witness) is additional information that helps confirm that the input belongs to the language under consideration.

A **verifier** receives the input \(x\) and certificate \(c\), then accepts or rejects:

\[
V(x,c)\in\{0,1\}.
\]

Where:

- \(V(x,c)=1\): the certificate is accepted.
- \(V(x,c)=0\): the certificate fails to prove the input is YES.

To prove \(L\in NP\), there must exist a polynomial-time verifier and a polynomial \(p\) such that:

\[
\boxed{
x\in L
\iff
\exists c,\ |c|\leq p(|x|),\ V(x,c)=1.
}
\]

This condition has two directions and both are important.

### Completeness

If \(x\) is a YES input, there must exist at least one valid certificate causing the verifier to accept:

\[
x\in L
\Rightarrow
\exists c:V(x,c)=1.
\]

The verifier must not miss all valid certificates of a YES input.

### Soundness

If the verifier accepts a certificate, the input must genuinely be YES:

\[
V(x,c)=1
\Rightarrow
x\in L.
\]

There must be no fake certificate that makes the verifier accept a NO input.

### Certificates must have polynomial length

If a certificate can be arbitrarily long or require \(2^{|x|}\) bits, verifying quickly after receiving the certificate is not enough to prove the problem belongs to NP. The definition requires the existence of a certificate whose length is bounded by a polynomial in the input size.

For example, for the clique problem, the certificate only needs to list at most \(V\) vertices. We do not need to list every subset of the graph.

### Verifiers do not need to find certificates

The definition of NP does not require the verifier to find \(c\) itself. It only receives a candidate and verifies that candidate. Finding a certificate can be vastly harder than verifying a certificate already provided.

## 4. Procedure for proving a problem belongs to NP

When wanting to prove a decision problem \(L\) belongs to NP, describe four components:

1. **Input:** an instance \(x\) and encoding size \(n=|x|\).
2. **Certificate:** information \(c\) that a YES input can provide.
3. **Verifier:** algorithm \(V(x,c)\) that checks the certificate.
4. **Proof and cost:** prove completeness, soundness, polynomial certificate length, and polynomial verification time.

### Argument template

“Given instance \(x\), choose certificate \(c\) to be a candidate structure. The verifier checks that \(c\) has valid format, satisfies the constraints of the problem, and has objective value reaching the required threshold. If \(x\) is YES then a valid solution exists that can serve as \(c\), so the verifier accepts. Conversely, if the verifier accepts \(c\), the checks guarantee \(c\) is a valid solution, so \(x\) is YES. The certificate has polynomial length and all checks run in polynomial time; therefore \(L\in NP\).”

### Checking certificate length

Do not only count the number of items in the certificate. One must also count the number of bits to encode each item. For example, a list of \(k\) integers may require \(O(k\log M)\) bits if each number lies in the range up to \(M\).

If a certificate lists vertices of a graph, each vertex can be encoded using \(O(\log V)\) bits. A list of at most \(V\) vertices requires \(O(V\log V)\) bits, which is polynomial in the graph representation size.

## 5. Example 1 — SAT and satisfying assignments

The SAT problem takes a Boolean formula \(F\) and asks whether there exists an assignment of TRUE/FALSE values to the variables making \(F\) true.

Example:

\[
F=(x_1\lor\neg x_2)\land(x_2\lor x_3).
\]

A certificate can be the assignment:

\[
c=(x_1=1,\ x_2=0,\ x_3=1).
\]

The verifier substitutes the values into the formula and evaluates each Boolean operation.

### Verifier

~~~text
VERIFY-SAT(F, assignment):
    if assignment does not assign every variable:
        reject

    evaluate every literal under assignment
    evaluate every clause and connective

    if F evaluates to TRUE:
        accept
    else:
        reject
~~~

For a formula of size \(n\), an assignment needs at most one bit per variable, so certificate length is \(O(n)\). Evaluating the formula can be done in \(O(n)\) time under standard formula representations.

### Proof

- If \(F\) is satisfiable, there exists an assignment making \(F\) true. Providing that assignment, the verifier accepts.
- If the verifier accepts, it has evaluated \(F\) to TRUE under the provided assignment. Therefore \(F\) is satisfiable.

The certificate has polynomial length and verification is polynomial-time. Hence:

\[
\boxed{SAT\in NP.}
\]

This argument only proves SAT belongs to NP. It does not prove SAT belongs to P or does not belong to P.

## 6. Example 2 — CLIQUE

Given an undirected graph \(G=(V,E)\) and an integer \(k\). The CLIQUE problem asks whether there exists a subset \(S\subseteq V\) of at least \(k\) vertices such that every pair of distinct vertices in \(S\) is connected by an edge.

Such a set is called a clique.

### Certificate

The certificate is a list of \(k\) vertices:

\[
c=(v_1,v_2,\ldots,v_k).
\]

### Verifier

~~~text
VERIFY-CLIQUE(G, k, certificate):
    check that certificate contains k distinct vertices
    check that every listed vertex belongs to V

    for every pair i < j:
        if edge (v_i, v_j) is not in E:
            reject

    accept
~~~

There are \(\binom{k}{2}=O(k^2)\) pairs to check. With an adjacency matrix, each edge check is \(O(1)\). With an adjacency list, one can use a lookup structure or sorting/marking to run in polynomial total time. The certificate has \(k\leq V\) vertices, needing \(O(k\log V)\) bits.

### Proof

- If \(G\) has a clique of size at least \(k\), take any \(k\) vertices in the clique as the certificate. Every pair has an edge, so the verifier accepts.
- If the verifier accepts, the list has \(k\) distinct vertices and every pair is adjacent. They form a clique of size \(k\), so the input is YES.

It follows that:

\[
\boxed{CLIQUE\in NP.}
\]

The verifier only confirms a proposed clique. It does not need to find a clique in the graph.

## 7. Example 3 — Bounded-length path

Given a graph \(G=(V,E)\), two vertices \(s,t\), and an integer \(K\). The problem asks whether there exists a path from \(s\) to \(t\) using at most \(K\) edges.

### Certificate

The certificate is a sequence of vertices:

\[
c=(v_0,v_1,\ldots,v_\ell)
\]

with \(v_0=s\), \(v_\ell=t\), and \(\ell\leq K\).

If the problem requires a simple path, the certificate also must not repeat vertices. If only a walk is required, repeated vertices may be allowed; with a very large binary-encoded \(K\), we can still pick a simple path whenever a path exists, so the certificate can be bounded to at most \(V\) vertices in a finite unweighted graph.

### Verifier

~~~text
VERIFY-BOUNDED-PATH(G, s, t, K, path):
    check first(path) == s
    check last(path) == t
    check number_of_edges(path) <= K

    for each consecutive pair (u, v) in path:
        if (u, v) is not an edge of G:
            reject

    if a simple path is required:
        reject if a vertex is repeated

    accept
~~~

The certificate has polynomial length: a simple path has at most \(V-1\) edges. The verifier traverses the sequence and looks up edges in polynomial time.

### Proof

- If there exists a path satisfying the bound, the certificate lists the vertices in order along the path; the verifier accepts.
- If the verifier accepts, every consecutive pair is a valid edge, start and end vertices match, and the edge count does not exceed \(K\). Therefore the required path exists.

Thus this decision problem belongs to NP. The unweighted path case with bound \(K\) can also be solved directly by BFS, so in fact it even belongs to P. A problem having polynomial-time certificates does not necessarily have to be hard.

## 8. Certificates for decision versions of optimization problems

Many natural algorithmic problems are optimization problems: finding the best, smallest, or largest solution. P and NP are defined directly for decision problems, so one typically considers a corresponding decision version.

For example, the optimization Traveling Salesperson Problem (TSP) asks to find a Hamiltonian cycle with the smallest total weight. The decision version asks:

“Is there a Hamiltonian cycle with total weight at most \(K\)?”

### Certificate for decision TSP

The certificate is an ordering visiting all cities, such as:

\[
(v_1,v_2,\ldots,v_n).
\]

The verifier:

- Confirms each city appears exactly once.
- Checks that there are edges between consecutive cities and an edge returning to the starting point.
- Sums the edge weights.
- Checks that the sum does not exceed \(K\).

If weights are encoded with a finite number of bits, adding and comparing these numbers can still be performed in polynomial time in the total encoding length.

Therefore, the decision version of TSP belongs to NP.

### Verifying a solution and proving optimality differ

A tour with cost at most \(K\) is a certificate for a YES answer of the decision version. However, if asked to prove a tour is absolutely optimal, merely presenting the tour is not enough. One must also prove no better tour exists.

An NP verifier only needs a certificate for a YES answer. There is no general requirement that every NO answer must also have a short, quickly verifiable certificate.

## 9. Nondeterministic Turing machines and the equivalent view of NP

There is another classical definition of NP: the class of decision problems solvable by a nondeterministic Turing machine in polynomial time.

A nondeterministic machine can have multiple choices at a single step. We picture the computation process as a tree consisting of many branches.

The machine accepts the input if **at least one branch** ends in an accepting state. The machine rejects if all branches reject or do not accept.

### Two phases: guess and check

One can picture a nondeterministic machine solving an NP problem in two phases:

1. Guess a certificate \(c\) of polynomial length.
2. Run the deterministic verifier \(V(x,c)\) in polynomial time.

If there exists at least one certificate causing the verifier to accept, there is a guessing branch leading to acceptance. If no valid certificate exists, all branches reject.

### Why are the two definitions equivalent?

If there is a polynomial-time verifier, a nondeterministic machine can guess a polynomial-length certificate and then run the verifier. Total time on each branch is polynomial.

Conversely, if a nondeterministic machine runs in polynomial time, an accepting computation branch can be described by the sequence of choices at nondeterministic steps. This choice sequence has polynomial length and serves as the certificate. A deterministic verifier simulates that branch and confirms it accepts.

Hence, the two descriptions define the exact same class NP.

### Do not confuse “nondeterministic” with randomized

A nondeterministic machine does not pick a branch probabilistically and hope to hit a good branch. The acceptance condition is that there exists at least one accepting branch. This is a theoretical computational concept, distinct from randomized algorithms with a probability of success.

A randomized algorithm may pick a good branch with small or large probability; a nondeterministic machine only requires that the branch exist.

## 10. Why is \(P\subseteq NP\)?

Every problem in P also belongs to NP.

Suppose \(L\in P\). Then there exists a deterministic algorithm \(A(x)\) running in polynomial time and answering YES or NO correctly.

We construct a verifier \(V\) as follows:

~~~text
VERIFY-L(x, certificate):
    ignore certificate
    run deterministic algorithm A(x)

    if A accepts:
        accept
    else:
        reject
~~~

The verifier needs no meaningful certificate; an empty certificate can be used. It runs in polynomial time because it only simulates \(A\).

- If \(x\in L\), algorithm \(A\) accepts, so the verifier accepts with the empty certificate.
- If \(x\notin L\), algorithm \(A\) rejects, so no certificate makes the verifier accept.

Therefore:

\[
\boxed{P\subseteq NP.}
\]

This does not tell us whether the two classes are equal.

## 11. Does \(P\) equal \(NP\)?

The famous question:

\[
\boxed{P\stackrel{?}{=}NP}
\]

asks whether every problem whose certificate can be verified in polynomial time simultaneously has an algorithm finding a solution in polynomial time.

Two possibilities:

- If \(P=NP\), every problem in NP has a deterministic polynomial-time algorithm.
- If \(P\neq NP\), there exists at least one problem in NP not belonging to P.

To date, this question remains unsolved.

### Why is the question important?

Many optimization and search problems have decision versions in NP. If \(P=NP\), in principle we could solve these decision problems in polynomial time; under suitable conditions, decision queries could be used to recover solutions.

If \(P\neq NP\), there will be problems whose solutions can be checked quickly yet have no deterministic polynomial-time algorithm for all inputs.

### Fast verification does not mean fast search

Someone can present a tour, a satisfying assignment, or a clique. We check that candidate in polynomial time. Yet finding the candidate from scratch may require examining a vast number of possibilities.

This is the core gap that the \(P\) versus \(NP\) question seeks to clarify.

## 12. NP, NP-hard, and NP-complete

These terms are related but not synonymous.

### NP

A decision problem belongs to NP if it has polynomial-length certificates and a deterministic polynomial-time verifier.

### NP-hard

A problem is NP-hard if every problem in NP can reduce to it under the polynomial-time reduction type under consideration. An NP-hard problem need not belong to NP; it may not even be a decision problem or may lack a polynomially verifiable certificate.

### NP-complete

A decision problem is NP-complete if:

1. It belongs to NP.
2. It is NP-hard.

Thus, NP-complete problems are those that both have certificates verifiable in polynomial time and represent the hardness of all of NP under polynomial-time reductions.

### Significance of an NP-complete problem

If a polynomial-time algorithm is found for one NP-complete problem, every problem in NP has a polynomial-time algorithm via reductions. Then \(P=NP\).

Conversely, if one proves an NP-complete problem does not belong to P, we deduce \(P\neq NP\).

### Comparison table

| Class | Meaning |
|---|---|
| P | Solvable in polynomial time by a deterministic algorithm |
| NP | YES certificates are verifiable in polynomial time |
| NP-hard | Every NP problem polynomial-time reduces to this problem |
| NP-complete | Both in NP and NP-hard |
| coNP | Problems whose complement belongs to NP |

Relationships among some classes remain unknown. One should not infer that NP-hard means “cannot be solved fast”; the term describes reducibility and relative hardness, and does not by itself prove a superpolynomial lower bound.

## 13. Why does a certificate for YES not automatically create a certificate for NO?

The definition of NP requires:

\[
x\in L
\iff
\exists c:V(x,c)=1.
\]

If \(x\notin L\), this only states that no certificate exists that is accepted by the verifier. It does not provide a short certificate proving that non-existence.

The class coNP describes problems whose complements belong to NP. A problem \(L\) belongs to coNP if there is a polynomial-time verifier for NO instances of \(L\), under the corresponding formulation.

### Intuitive example

- SAT asks whether a satisfying assignment exists. A satisfying assignment is a YES certificate.
- UNSAT asks whether a formula is unsatisfiable. Checking any single assignment cannot prove a formula is unsatisfiable; a different form of proof is needed.

SAT belongs to NP. UNSAT belongs to coNP by definition because the complement of UNSAT is SAT. It is unknown whether NP equals coNP; this is another open question.

### Do not infer from “no certificate found yet”

An algorithm that tries many assignments without finding a satisfying assignment does not prove the formula is unsatisfiable. Perhaps it simply has not tried the right assignment. To confirm NO in an NP problem, one needs an argument or certificate suitable for coNP, if available.

## 14. A verifier can run in polynomial time yet still be impractical

The definition of polynomial time is an asymptotic classification. It does not guarantee that the verifier has small constants, low memory, or is easy to implement.

For example, a verifier taking \(O(n^{20})\) time is still polynomial yet may be unusable on large data. Conversely, a search algorithm taking \(O(2^n)\) time may run well on small or specially structured inputs.

When evaluating a verifier, consider:

- Certificate length.
- Cost of reading and parsing the certificate.
- Number of constraint checks.
- Arithmetic cost in terms of bit length.
- Auxiliary memory.
- Ability to detect invalid certificates early.

### Long certificate but fast check?

If a certificate is exponential in the input length, it does not satisfy the standard NP definition. The verifier might run in polynomial time in the total length of \(x,c\), yet that total could already be exponential in \(|x|\). Therefore, the polynomial length bound on the certificate is an independent and mandatory condition.

## 15. From a verifier to a search algorithm

A verifier receives an existing certificate. A search algorithm must generate a certificate.

For an NP problem, we can try every certificate of length at most \(p(n)\). If each bit of the certificate has two possibilities, the number of candidates can reach:

\[
2^{p(n)}.
\]

Each candidate is verified in polynomial time, yet total brute-force time can be exponential.

This is a generic algorithm for finding certificates, though it does not prove that every NP problem requires exponential time. A clever algorithm may exploit structure to avoid trying all candidates.

### SAT example

With \(n\) Boolean variables, there are \(2^n\) assignments. We can:

1. Enumerate each assignment.
2. Evaluate the formula.
3. Stop when a satisfying assignment is found.

Each assignment is checked quickly, yet the number of assignments can be \(2^n\). SAT belongs to NP because a certificate is an assignment, not because the brute-force algorithm runs in polynomial time.

### Search and verification are related problems

A search problem requires returning a solution if one exists. The decision version asks whether a solution exists. In many structured problems, if a polynomial-time decision solver for suitable sub-queries exists, one can construct a solution by asking multiple decision questions. However, this requires proof for each problem and counting the number of queries.

## 16. Steps to prove a problem belongs to P or NP

### When proving membership in P

- Clearly specify the input and encoding.
- Describe a deterministic algorithm solving YES/NO.
- Prove the algorithm is correct for both YES and NO cases.
- Count time in terms of encoding length.
- Prove the time bound is polynomial.

### When proving membership in NP

- Specify the certificate for YES inputs.
- Prove the certificate length is polynomially bounded.
- Describe the deterministic verifier.
- Prove completeness: every YES input has an accepted certificate.
- Prove soundness: the verifier only accepts certificates for YES inputs.
- Count verification time in terms of total input and certificate size.
- Check that arithmetic operations have polynomial cost in bit count.

### Quick verification checklist

| Question | If the answer is “no” |
|---|---|
| Is the problem formulated as a YES/NO decision? | Need to specify an appropriate decision version |
| Does the certificate have polynomial length? | Not yet proved to belong to NP |
| Does the verifier run in polynomial time? | Not yet proved to belong to NP |
| Does every YES input have a certificate? | Missing completeness |
| Does an accepted certificate guarantee a YES input? | Missing soundness |
| Does the decision algorithm run in polynomial time? | Not yet proved to belong to P |

## 17. Common mistakes

**Saying NP means “non-polynomial”.** NP means nondeterministic polynomial time, equivalent to having polynomially verifiable certificates. No definition states that every NP problem cannot be solved in polynomial time.

**Equating NP with hard problems.** P lies inside NP. A problem can belong to both P and NP.

**Thinking the verifier must find the certificate.** The verifier only confirms a provided certificate. Finding a certificate is a different task.

**Not bounding certificate length.** Quickly checking an exponentially long string is not enough to prove membership in NP.

**Proving only one direction.** Both completeness and soundness are required for the equivalence condition to hold.

**Checking only some constraints.** The certificate must be verified as a valid solution for the entire problem.

**Forgetting the bit size of integers.** Addition, multiplication, and comparison of large numbers must be accounted for in encoding length if using the bit model.

**Thinking a YES certificate also confirms NO.** Non-existence of an accepted certificate is a statement about all candidates, not a short NO certificate.

**Confusing nondeterministic machines with randomized machines.** A nondeterministic machine accepts if there is one accepting branch; a randomized machine has a probability distribution over runs.

**Assuming every optimization problem is automatically an NP problem.** One must consider a decision version or define an appropriate model for function/optimization problems.

**Concluding \(P=NP\) or \(P\neq NP\) from examples.** A specific problem having a verifier or fast algorithm does not settle the general question.

**Equating NP-hard with NP-complete.** NP-complete must be both in NP and NP-hard. NP-hard is not required to have a polynomial-time verifier.

## 18. Self-check exercises

### Exercise 1 — Definition of P

When does a decision problem belong to P?

**Answer:** When there exists a deterministic algorithm solving every input in polynomial time with respect to the input encoding length.

### Exercise 2 — Definition of NP

When does a decision problem belong to NP from the certificate perspective?

**Answer:** When there exist polynomial-length certificates and a deterministic polynomial-time verifier such that an input is YES if and only if an accepted certificate exists.

### Exercise 3 — Two conditions of a verifier

What do completeness and soundness mean?

**Answer:** Completeness ensures a YES input has at least one accepted certificate. Soundness ensures an accepted certificate cannot turn a NO input into YES.

### Exercise 4 — SAT

What is a natural certificate for SAT and how is it verified?

**Answer:** A truth assignment for all variables. Substitute the assignment into the formula and evaluate the formula in polynomial time.

### Exercise 5 — CLIQUE

What is a certificate for CLIQUE with parameter \(k\)?

**Answer:** A list of \(k\) distinct vertices. The verifier checks that every pair in the list is connected by an edge.

### Exercise 6 — Path

What is a certificate for the problem of having a path from \(s\) to \(t\) of length at most \(K\)?

**Answer:** A sequence of vertices starting at \(s\), ending at \(t\), with at most \(K\) edges; the verifier checks each edge and the length.

### Exercise 7 — Relationship between P and NP

Why is \(P\subseteq NP\)?

**Answer:** The verifier can ignore the certificate and run the problem's polynomial-time algorithm. An empty certificate can be used.

### Exercise 8 — Nondeterministic machine

When does a nondeterministic machine accept an input?

**Answer:** When at least one computation branch ends in an accepting state.

### Exercise 9 — Certificate length

A verifier runs in polynomial time in \(|x|+|c|\), yet the certificate can have length \(2^{|x|}\). Is this enough to prove the problem belongs to NP?

**Answer:** No. Certificate length must be bounded by a polynomial in \(|x|\).

### Exercise 10 — Search and verification

Why can checking a SAT assignment be fast while finding an assignment can still take exponential time?

**Answer:** Checking only evaluates a given assignment; searching may have to examine an exponential number of assignments.

### Exercise 11 — NP-complete

What conditions must an NP-complete problem satisfy?

**Answer:** The problem belongs to NP and every problem in NP polynomial-time reduces to it; equivalently, it is NP-hard and belongs to NP.

### Exercise 12 — Proving NO

Does a SAT certificate that fails to satisfy the formula prove the formula is UNSAT?

**Answer:** No. It only shows one specific assignment does not satisfy it. Proving UNSAT requires ruling out all assignments or having an appropriate form of proof.

## 19. Lesson completion criteria

You have mastered complexity classes P, NP, and certificate-based verifiers when you can:

- Define a decision problem as a language over encoded strings.
- Measure input size by encoding length, including large integers.
- State P in terms of deterministic polynomial-time algorithms.
- State NP in terms of polynomial certificates and polynomial-time verifiers.
- Fully explain both directions of the certificate condition.
- Construct verifiers for SAT, CLIQUE, and path problems.
- Distinguish verifying a solution from searching for a solution.
- Explain the equivalence between certificates and nondeterministic Turing machines.
- Prove \(P\subseteq NP\).
- Distinguish NP, NP-hard, NP-complete, and coNP.
- Explain why a YES certificate does not automatically prove NO.
- Correctly state the unresolved status of the \(P\) versus \(NP\) question.

P and NP classify the solvability and verifiability of decision problems in polynomial time. P requires a deterministic algorithm that finds the answer quickly; NP requires that a YES answer can be confirmed quickly once a short certificate is available. A verifier is not a searcher, and a YES certificate does not automatically provide evidence for NO. When proving a problem belongs to NP, explicitly state the certificate, length bound, verification algorithm, completeness, soundness, and cost in encoding length.