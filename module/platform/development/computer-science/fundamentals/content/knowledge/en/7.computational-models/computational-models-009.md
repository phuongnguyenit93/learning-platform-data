# Distinguishing Generally Unsolvable Problems from Resource-Intensive Problems

## 1. Two Very Different Limits of Computation

Imagine two requirements:

1. "Given a set of thousands of delivery stops, find the shortest tour visiting every stop and returning to the origin."
2. "Given the source code of any program and any input data, always answer accurately whether that program halts or runs forever."

Both can make a programmer feel "the computer cannot solve this." Yet their root causes differ fundamentally.

For the tour problem on a finite set of stops with well-defined costs, we can **enumerate every valid tour**, compute its cost, and pick the shortest one. Brute-force search might take an enormous amount of time, yet **in theory it terminates** and gives the exact answer.

By contrast, the **Halting Problem** in the second requirement has no general algorithm that can always answer "halts / does not halt" rightly and terminate on **all** programs and **all** inputs, in standard models of computation such as Turing machines. This is a **limit on computability**, not merely a lack of faster hardware or better algorithms.

Two foundational questions must be kept separate:

- **Computability and decidability:** does a general algorithm exist that solves the problem accurately for all valid inputs and halts in finite time?
- **Complexity and tractability:** if an algorithm exists, how rapidly do required time and memory grow with input size?

This lesson belongs to the **Models of Computation** chapter of computer science fundamentals. It connects logic, algorithms, data structures, and complexity to how software runs on CPUs, operating systems, networks, and databases. The goal is to understand the **boundaries of algorithms** before choosing an implementation approach.

## 2. To Compare Properly, State the Problem Precisely

A **computational problem** is a requirement specifying the output to compute from valid inputs. We must state the **input domain**, **output type**, and **conditions for an answer to be considered correct**.

Examples:

| Requirement | Input domain | Desired output |
| --- | --- | --- |
| Find maximum | Non-empty finite sequence of integers with defined representation | A maximum element |
| Check path existence | Finite graph, two vertices `s`, `t` | Yes/no whether a path from `s` to `t` exists |
| Decide SAT | Finite Boolean formula | Yes/no whether an assignment makes the formula true |
| Find shortest traveling tour | Finite graph with defined integer weights | A valid tour of minimum total weight |
| General halting problem | Any program code and its input | Whether the program halts or not |

Without specifying the input domain, two people might use the same problem name while actually solving **two different problems**.

For example, "does the program halt?" might ask only about programs **with no loops and no recursion**, or about **every program in a language expressive enough to simulate Turing machines**. The first case is analyzable in an appropriate finite model; the general case is undecidable.

### 2.1. Decision Problems vs. Search Problems

A **decision problem** requires a **Yes/No** answer. Example: "Is there a tour visiting all cities with total cost at most `B`?"

A **search problem** asks to find an object meeting a condition. Example: "Produce a tour with cost at most `B`, if one exists."

An **optimization problem** asks for the best solution, e.g., "a tour with minimum cost."

This distinction helps because complexity classes **P, NP, NP-complete** are defined natively for **decision problems**. To analyze an optimization problem, one typically studies its corresponding decision version or uses complexity notions tailored for search/optimization.

### 2.2. Encoding Inputs as Finite Strings

In classical computation theory, inputs are typically encoded as **finite strings over a finite alphabet**, such as bit strings. The `n` in complexity analysis usually refers to **the length of the encoded input**, not automatically the largest numeric value appearing in the data.

For instance, integer `N` in binary needs roughly \(\lfloor\log_2 N\rfloor+1\) bits for `N>0`. Thus an algorithm taking `O(N)` steps can actually be **exponential time in the number of bits of N**.

Finite inputs do not automatically make finding a solution easy: inputs can be arbitrarily long and programs can take unbounded amounts of time.

## 3. What Does a General Algorithm Mean?

An **algorithm** in the theoretical sense is a computational method with well-defined steps executable within a specified model of computation.

For a **decision algorithm**, the strongest requirement is typically:

1. Accept every input belonging to the defined domain.
2. **Always terminate** after finitely many steps on every such input.
3. Answer **accurately** Yes or No per specification.

An algorithm meeting all three conditions is called a **decider** for the problem.

Some programs are **right whenever they answer**, yet may never finish on some inputs. Such programs are not deciders for the general problem.

### 3.1. "Not Found Yet" Does Not Mean "Does Not Exist"

Consider a program testing natural numbers sequentially to find `x` satisfying predicate `P(x)`:

~~~text
x := 0
loop:
    if P(x) is true:
        return x
    x := x + 1
~~~

If a witness exists and each check `P(x)` terminates, the program eventually finds it. Yet if **no witness exists**, the loop runs forever. Testing a billion values without finding a witness does not prove **no** witness exists.

In general problems, the difference between:

- **Having a way to confirm Yes when evidence is found**, and
- **Having a way to always adjudicate Yes or No in finite time**

is a crucial boundary.

### 3.2. Do Not Equate "Astronomical Time" with "Undecidable"

A program might run far too long, and a search might inspect more cases than atoms in the universe, yet if an algorithm exists that halts accurately on all inputs, the problem remains **theoretically decidable**.

Conversely, if a problem is **undecidable**, increasing time or memory budgets while still demanding a general always-correct, always-halting algorithm will **not** overcome the logical barrier.

## 4. Models of Computation and the Church–Turing Thesis

To speak rigorously about what is "computable," we need a formal model of a **computational method**.

A classic model is the **Turing machine**: a finite-state control unit that can read, write, and move along an abstract symbol tape. This machine idealizes computation into discrete steps with memory expandable as needed.

Other models such as **recursive functions**, **lambda calculus**, and many general programming systems express the exact same class of computable functions under standard interpretations. The **Church–Turing thesis** states that functions computable by an intuitive effective method belong to the class computable by Turing machines.

Two reminders:

- This is a **thesis linking an intuitive concept to a formal model**, not a theorem provable solely from the Turing machine definition.
- "Undecidable" results are proven **within a model**; they apply broadly because standard general models of computation have equivalent power for computability under suitable assumptions.

A Turing machine does not accurately model CPU caches, network latency, or disk performance. It is a **model for studying computability and fundamental limits**, whereas real cost analysis requires accounting for architecture and runtime environment.

### 4.1. Finite Systems vs. Arbitrary-Length Inputs

Physical computers have finite RAM and finite time. Theory examines algorithms able to handle inputs of **arbitrary length**, even though each individual input is finite.

If we fix a **finite** set of inputs and each already has a fixed Yes/No answer, mathematically all answers can be encoded in a finite lookup table. Yet that table might be infeasible to construct and gives no algorithm for **all input sizes**. Theoretical limits appear when requiring a **uniform, general** method for an entire unbounded family of inputs.

## 5. "Decidable," "Recognizable," "Undecidable"

In decision problems over finite strings, we often treat inputs with answer Yes as a **formal language** `L`.

### 5.1. Decidable Problems

A problem is **decidable** if an algorithm exists that terminates and returns accurate Yes/No for **all** inputs.

For instance, given a finite graph and two vertices, BFS decides whether a path exists between them. With `V` vertices and `E` edges, BFS takes `O(V+E)` time under the standard adjacency-list representation, ignoring detailed encoding costs.

### 5.2. Recognizable Problems

A language `L` is called **Turing-recognizable** (also **semi-decidable**, or **recursively enumerable** in classical terminology) if a program exists such that:

- On inputs in `L`: **definitely halts and accepts**.
- On inputs not in `L`: may halt and reject, **or run forever**.

This condition is weaker than decidable. A program running a simulation until seeing a "Yes" signal can recognize Yes cases yet cannot conclude No after any arbitrary timeout.

Every decidable problem is recognizable, yet **not** every recognizable problem is decidable.

### 5.3. When Both Yes and No Are Recognizable

A fundamental result states:

> A language `L` is decidable **if and only if** both `L` and its complement are recognizable.

The key direction: given a program recognizing Yes and another recognizing No, we can **interleave simulation step by step** between them. Because every input belongs to exactly one of the two sets, one recognizer will eventually accept; we then answer accordingly.

We must not run the first recognizer to completion before starting the second, because the first might loop forever. **Dovetailing** ensures progress on both branches.

### 5.4. Power Comparison Table

| Problem type | On Yes inputs | On No inputs | Guarantees general decider? |
| --- | --- | --- | --- |
| Decidable | Halts, answers Yes | Halts, answers No | **Yes** |
| Recognizable yet undecidable | Has a recognizer halting on Yes | Recognizer may loop forever on No | **No** |
| Unrecognizable | No recognizer meets criteria across all Yes cases | No general recognition guarantee | **No** |

"Undecidable" **does not mean no individual instance can be solved**; specific inputs can still have their outcomes determined by reasoning or execution.

## 6. The Halting Problem: Classic Example of General Undecidability

The **Halting Problem** asks:

> Given a description of a sufficiently general program `P` and an input `x`, does `P(x)` eventually halt?

We denote the set of halting pairs as:

\[
HALT=\{\langle P,x\rangle\mid P\text{ halts on input }x\}.
\]

The notation \(\langle P,x\rangle\) encodes a **program and input data** pair as a finite string so a machine can process it.

### 6.1. Why Testing Execution Alone Cannot Decide It

We can simulate `P(x)`:

- If it halts, we observe it and conclude **Yes**.
- If it has not halted after 1 second, 1 hour, or a quadrillion steps, we still do not know whether it **is about to halt** or **will never halt**.

Thus simple simulation **recognizes** pairs in `HALT`, yet cannot answer No in general.

### 6.2. Undecidability Proof via Diagonalization

Suppose for contradiction that a perfect algorithm `H(program, input)` exists:

- `H` **always halts**.
- `H` returns `True` when `program` halts on `input`.
- `H` returns `False` when it runs forever.

Use `H` to construct a program `D` behaving "contrary to prediction":

~~~python
# PSEUDOCODE: H is assumed to exist, not a real Python function.
def D(program_code):
    if H(program_code, program_code):
        while True:
            pass
    else:
        return "halted"
~~~

In the theoretical model, `D` is a valid program with a finite description code, call it `d`. Consider **program D itself on input d**, i.e., `D(d)`.

- **Case 1:** `H(d,d) = True`. `H` predicts `D(d)` halts. By `D`'s definition, it enters an infinite loop and **does not halt**. Prediction is wrong.
- **Case 2:** `H(d,d) = False`. `H` predicts `D(d)` does not halt. By `D`'s definition, it enters the `else` branch and **halts**. Prediction is also wrong.

Both possibilities contradict the assumption that `H` is always right. Hence **no general decider** like `H` exists for all programs and all inputs.

The essence of the proof is **self-reference through program code** contradicting the "always right, always halts" requirement. It does not depend on slow CPUs or huge datasets.

### 6.3. Scope Limits of the Conclusion

The theorem does **not** say:

- We cannot know whether a specific program halts.
- We cannot prove every loop halts in any language.
- We cannot design tools catching certain loop bugs.
- Every code-analysis problem is unsolvable.

For example, we can determine a typical `for i in range(10)` loop finishes if its body causes no non-termination, or prove a recursive function decreases on a non-negative quantity. Only demanding **a sound and complete analyzer for all general programs** is ruled out by the theorem.

## 7. Running Within T Steps Is a Different Problem

Instead of asking "does the program **ever** halt?", ask:

> "Does program `P(x)` halt within **at most T simulation steps**?"

Call this problem `HALT_WITHIN(P,x,T)`. When `T` is a finite non-negative integer and the simulation model can execute step by step, we have an algorithm:

~~~text
sim = initial_state(P, x)
if sim is already in halting state:
    return Yes

repeat T times:
    sim = execute_one_step(sim)
    if sim is in halting state:
        return Yes

return No
~~~

This algorithm **always terminates**, so the step-bounded problem is **decidable**.

What changed?

- Output No means only **"did not halt within T steps,"** not **"never halts."**
- If `T` is very large, simulating `T` steps can still be extremely resource-intensive.
- When `T` is entered in binary, its numerical value can be exponential in the number of bits used to write it.

The general halting problem being forbidden **does not mean** finite time-bounded variants are unsolvable.

## 8. Reductions: Translating One Problem into Another

**Reduction** is a technique transforming an input of problem `A` into an input of problem `B` so that solving `B` helps solve `A`.

Illustration:

~~~text
Input A
   |
   v
Transform by computable rule f
   |
   v
Input B ----> Solver B ----> Answer B
                                |
                                v
                        Infer Answer A
~~~

### 8.1. Using Reductions to Prove Undecidability

For decision problems, a **computable many-one reduction** from `A` to `B` has the form:

\[
x\in A \iff f(x)\in B,
\]

where `f` is computable and always terminates.

Write `A ≤ₘ B`. If `A` is already known **undecidable** and `A ≤ₘ B`, then `B` is also **undecidable**: if a decider for `B` existed, we could compute `f(x)` and call that decider to decide `A`, a contradiction.

**Direction of reasoning is vital:** to prove `B` is undecidable, you must reduce a problem **already known to be hard/undecidable** into `B`, not merely reduce `B` into another undecidable problem.

### 8.2. Example Reduction from the Halting Problem

Consider the problem:

> Given program `P` and input `x`, does the program eventually **print the string "OK"**?

Call this problem `PRINT_OK`. Suppose a general decider exists for `PRINT_OK`. For any `P,x`, construct program `Q`:

~~~text
Q():
    simulate P(x)
    if P(x) halts:
        print "OK"
        halt
~~~

If `P(x)` halts, `Q` prints "OK." If `P(x)` does not halt, `Q` never prints "OK." Therefore:

\[
\langle P,x\rangle\in HALT
\iff
Q\in PRINT\_OK.
\]

A decider for `PRINT_OK` would decide `HALT`, which is impossible. Thus `PRINT_OK` is also undecidable in that general programming model.

Transforming the description `P,x` into code `Q` is a finite, computable construction step. The proof does not need to execute `P(x)` to construct `Q`.

### 8.3. Rice's Theorem as an Orientation

A deeper result, **Rice's theorem**, states that **non-trivial semantic properties** of the partial function computed by a program are undecidable over general program descriptions.

"Semantic property" refers to **behavior / the computed function**, rather than syntactic form. "Non-trivial" means at least one program satisfies it and at least one does not. For instance, general requirements about whether a program produces a certain output can fall under this; checking "does the source code contain the keyword `while`?" is a **syntactic** question decidable by finite text scanning.

Do not use Rice's theorem to claim every question about programs is impossible, nor apply it mechanically to restricted languages lacking the same computational power.

## 9. Resource-Intensive Problems Still Have Halting Algorithms

Turning to an example **solvable in general**, yet expensive.

Given a finite sequence of non-negative integers and a target `T`, the decision version of **Subset Sum** asks:

> Can we choose a **subset of positions** whose selected numbers sum to exactly `T`?

With `n` elements, each has two choices: included or excluded. There are:

\[
2^n
\]

subsets by **position**.

A brute-force algorithm can iterate over every subset, compute its sum, and compare with `T`. Because the number of subsets is finite, the algorithm **always terminates** and decides accurately, even though `2^n` grows rapidly.

### 9.1. Python Code Illustrating Brute Force

~~~python
from itertools import combinations

def subset_sum_bruteforce(nums: list[int], target: int) -> bool:
    n = len(nums)
    for k in range(n + 1):
        for idxs in combinations(range(n), k):
            if sum(nums[i] for i in idxs) == target:
                return True
    return False

print(subset_sum_bruteforce([3, 7, 11], 10))  # True
print(subset_sum_bruteforce([3, 7, 11], 12))  # False
~~~

The program examines every subset size, with each subset uniquely represented by index combinations. Correct because if a subset summing to target exists, it is visited; if none is found after scanning all, none exists.

In the worst case, summing from scratch per subset takes up to `O(n2^n)` basic arithmetic operations. Incremental sum updates or other techniques can reduce per-subset cost, yet the number of subsets remains `2^n`.

### 9.2. Explosion as n Increases

| n | Number of subsets `2^n` |
| ---: | ---: |
| 10 | 1,024 |
| 20 | 1,048,576 |
| 30 | 1,073,741,824 |
| 40 | 1,099,511,627,776 |
| 50 | 1,125,899,906,842,624 |
| 60 | 1,152,921,504,606,846,976 |

Even if an ideal system checked `10^8` cases per second, checking `2^{60}` cases alone would take roughly **365 years**. This merely divides check count by a fixed rate, excluding real per-check, data transfer, or storage costs.

**Meaning:** a decidable algorithm can still be **infeasible within available time and resources**.

## 10. Complexity: Time, Space, and Input Size

**Time complexity** describes how many computational steps are needed as input size grows; **space complexity** describes how much additional memory is needed.

Big-O notation gives an **asymptotic upper bound**:

\[
T(n)=O(f(n))
\]

meaning positive constants `c` and `n₀` exist such that `T(n) ≤ c f(n)` for all `n≥n₀` in the chosen model.

Big-O **does not directly measure seconds**, nor give exact constants, data structures, I/O latency, parallelism, or input characteristics. An `O(n\log n)` algorithm can be slower than an `O(n^2)` algorithm over a small range of `n` due to constants and execution environment.

| Growth | Illustrative example | Rough interpretation |
| --- | --- | --- |
| `O(1)` | Array access by index | Constant cost in an appropriate model |
| `O(\log n)` | Binary search on sorted array | Step count grows slowly |
| `O(n)` | Single pass over array | Linear growth |
| `O(n\log n)` | Merge sort | Typically feasible on large datasets |
| `O(n^2)` | Pairwise comparison | Grows faster than linear |
| `O(2^n)` | Enumerating all subsets | Exponential blowup in n |
| `O(n!)` | Enumerating all permutations | Grows faster than exponential for large n |

Points to separate:

- **Decidable** is about having a halting algorithm for all inputs; it does not require a small Big-O.
- **Having an exponential algorithm** does not prove a problem **cannot** have a better polynomial algorithm.
- **Worst-case complexity** can differ from average-case or empirical runtime on specific data distributions.
- **An `O(f(n))` upper bound** for one algorithm is not proof that every algorithm requires at least `f(n)` steps.

### 10.1. Input Size Must Follow Encoding

Consider an algorithm taking `O(T)` steps where `T` is an integer given in binary. If `T=2^{100}`, the representation of `T` is only about 101 bits, yet executing `T` steps is colossal.

Hence algorithms polynomial in the **numeric value** of a parameter are not necessarily polynomial in the **bit length of the input**. This is the origin of the term **pseudo-polynomial**.

### 10.2. Computability and Feasibility Are Related Yet Distinct

For a decidable problem whose known algorithm is very slow, we can look for:

- Better algorithms for **all inputs**.
- Efficient algorithms for **special cases**.
- **Approximation** or **heuristic** results if allowed by the problem.
- Parallel processing and resource allocation.
- Changes to data models, constraints, or output requirements.

Yet none of those turn a problem **proven undecidable** into a decidable one **for all inputs in the same model** while keeping the same specification.

## 11. Class P: Decision Problems with Polynomial-Time Algorithms

**P** is the class of decision problems solvable by a deterministic Turing machine in **polynomial time** in the input length.

A problem is in P if an algorithm exists with time bounded by a polynomial like `O(n)`, `O(n^2)`, or `O(n^5)` in the standard model. "Polynomial" is an **asymptotic** classification: an `O(n^{100})` algorithm is technically polynomial yet likely unusable on real data.

Examples of decision problems in P:

- **Connectivity / reachability** between two vertices in a finite graph.
- **Cycle detection** in a finite graph using appropriate algorithms.
- **Is there a path from s to t with total weight at most B?** When weights suit a polynomial-time shortest-path problem without issues like negative cycles making costs unbounded, appropriate shortest-path algorithms apply.
- **Checking whether a string matches a regular expression under finite-automaton semantics** via automaton simulation; this is not identical to every extended feature of all real regex engines.

For these problems, algorithms may traverse many states yet exploit structure so they **do not have to enumerate every candidate answer**.

### 11.1. Being in P Does Not Mean Cheap in Every Scenario

A problem in P can still face practical limits:

- Data too large to fit in RAM.
- Data on disk or remote servers, slowed by I/O or network.
- Large hidden constants in the algorithm.
- Implementations using arbitrary-precision integers or long strings.
- Algorithms that are polynomial yet high-degree.

**P is generally the theoretical benchmark for "tractable,"** not a performance promise for a specific program.

## 12. Class NP: Yes Solutions Verifiable Quickly

**NP** is the class of decision problems where for every input with answer **Yes**, there exists a **certificate/witness** of polynomial length that can be **verified valid in polynomial time**.

The standard equivalent definition is having a **nondeterministic** Turing machine solve the problem in polynomial time. For beginners, the **certificate-verification** view is usually easier to grasp.

Example:

> Given a graph and number `B`, does a tour exist visiting every vertex once, returning to the start vertex, with total cost at most `B`?

A **certificate** is the ordered list of vertices of a tour. We check:

1. Each vertex appears the required number of times.
2. Consecutive edges and the return edge exist.
3. Total cost does not exceed `B`.

Verification runs in polynomial time in input size under a suitable finite weight encoding. Thus this decision problem lies in NP.

Yet it may still be very hard to **find** a valid certificate for large inputs.

### 12.1. NP Does Not Mean "Non-Polynomial"

**NP** stands for **Nondeterministic Polynomial time**, not "Non-Polynomial."

Every problem in P is also in NP:

\[
P\subseteq NP.
\]

The question **does P equal NP?** remains a famous open problem. We **have no proof** that all NP problems have polynomial-time algorithms, nor **have we proven** that at least one NP problem lies outside P.

### 12.2. Why Being in NP Does Not Mean Fast to Solve

Checking a proposed solution can be fast, whereas we do not know how to **find** one fast in general.

For example, in scheduling with many constraints, a concrete schedule can be checked quickly: each shift has enough staff, no time conflicts, work-hour limits respected. Yet **finding a valid schedule** may require trying many configurations and involve complex structure.

Avoid inferring that anything "quickly checkable" in an informal sense belongs to NP. Exact conditions include **polynomial-length certificates**, **polynomial-time verification algorithms**, and a **decision-problem specification**.

## 13. SAT: Decidable Yet Hard in General

**SAT (Boolean Satisfiability Problem)** asks:

> Given a finite propositional logic formula, is there a True/False assignment to its variables making the entire formula true?

Example:

\[
F=(a\lor b)\land(\neg a\lor c)\land(\neg b\lor\neg c).
\]

With three Boolean variables `a,b,c`, there are `2^3=8` assignments. We can try all 8 cases and evaluate `F`, so SAT is **decidable**. Specifically, `a=True`, `b=False`, `c=True` makes all three clauses true; `F` is satisfiable. Meanwhile `a∧¬a` cannot be true under any assignment.

### 13.1. Brute Force Is a Correct Decider

~~~python
from itertools import product

def sat_bruteforce(variable_count: int, evaluate_formula) -> bool:
    """evaluate_formula takes a Boolean tuple and returns True/False."""
    for bits in product([False, True], repeat=variable_count):
        if evaluate_formula(bits):
            return True
    return False

def example(bits):
    a, b, c = bits
    return (a or b) and ((not a) or c) and ((not b) or (not c))

print(sat_bruteforce(3, example))  # True
~~~

With `n` variables, there are `2^n` assignments. The algorithm always answers accurately after finitely many steps if the formula is finite and evaluation terminates per assignment. Hence SAT cannot be called **undecidable**.

SAT is **NP-complete**: both in NP and at least as hard as every problem in NP under polynomial-time reductions. If SAT had a polynomial-time algorithm for all inputs, then `P=NP`. Whether that holds is unknown.

**Do not infer "SAT definitely requires exponential time" solely from the existence of exponential brute force.** Proving no polynomial algorithm exists requires a far deeper result, still unproven.

### 13.2. Special Cases: 2-SAT and 3-SAT

If a formula is in conjunctive normal form (CNF) and each clause has **at most two literals**, we get **2-SAT**, which has polynomial-time algorithms, e.g., via implication graphs and strongly connected components.

**3-SAT**, with at most three literals per clause, is **NP-complete**. A difference purely in structural constraints can dramatically change theoretical hardness.

This is a key principle: **changing the allowed input domain** can yield a much easier problem even when the output question remains Yes/No.

## 14. NP-hard and NP-complete: Neither Means Impossible

### 14.1. NP-hard

A problem `B` is **NP-hard** when every problem in NP reduces to `B` via an appropriate polynomial-time reduction. In other words, solving `B` in polynomial time would solve every problem in NP in polynomial time.

**NP-hard does not require `B` to be in NP.** Optimization problems, non-decision search tasks, or problems outside NP can be analyzed under this hardness notion with well-defined reductions.

### 14.2. NP-complete

A decision problem `B` is **NP-complete** when:

1. `B∈NP`: a certificate for a Yes answer can be verified in polynomial time.
2. `B` is NP-hard.

Classic examples: SAT, 3-SAT, CLIQUE (is there a set of `k` mutually adjacent vertices?), VERTEX COVER (is there a set of at most `k` vertices covering every edge?), and decision versions of many combinatorial problems.

**Every NP-complete problem is decidable:** one can enumerate all polynomially bounded certificates and verify each one. The solution may be slow yet always terminates.

### 14.3. Reduction Direction When Proving Hardness

To prove a new problem `B` is NP-hard, we usually choose a known NP-hard problem `A` and construct:

\[
A\le_p B,
\]

meaning we transform **input A into input B** in polynomial time while preserving the Yes/No answer.

**Example:** `CLIQUE(G,k)` asks whether `k` vertices form a clique in simple undirected graph `G`. `INDEPENDENT_SET(G,k)` asks whether `k` vertices have no edges between any pair.

Take the complement graph \(\overline G\): distinct vertices have an edge in \(\overline G\) if and only if they have no edge in `G`. Then:

\[
CLIQUE(G,k)\iff INDEPENDENT\_SET(\overline G,k).
\]

Building the complement graph takes polynomial time. Thus an Independent Set solver can solve Clique after one transformation.

**Direction of reasoning:** to prove `B` is at least as hard as `A`, reduce `A` **to `B`**, not merely `B` to `A`.

### 14.4. Are P and NP-complete Disjoint?

We know for sure:

\[
P\subseteq NP.
\]

Whether `P=NP` or `P≠NP` remains unsolved. If `P=NP`, every NP-complete problem is also in P; if `P≠NP`, no NP-complete problem is in P.

"NP-complete" does not mean the problem has been **proven** outside P. The name denotes being **hardest within NP under polynomial reductions**, along with dependence on the open question `P?=NP`.

## 15. Larger Complexity Classes and Proven Separations

Beyond P and NP, there are:

- **PSPACE:** decision problems solvable by a deterministic Turing machine using **polynomial space** in input length.
- **EXPTIME:** decision problems solvable by a deterministic Turing machine in **time `2^{p(n)}`** for some polynomial `p`.

Standard inclusions:

\[
P\subseteq NP\subseteq PSPACE\subseteq EXPTIME.
\]

Not all inclusions above are proven strict. However, the **time hierarchy theorem** proves:

\[
P\subsetneq EXPTIME.
\]

Thus, unlike P vs. NP, we **already know** decidable problems exist that are **not in P**. This is a concrete example of an intrinsic efficiency limit in the theoretical model while the problem still **has a halting algorithm**.

### 15.1. TQBF: Quantified Boolean Formulas

The **TQBF** problem asks whether a Boolean formula with "for all" and "there exists" quantifiers is true.

Example:

\[
\forall x\ \exists y:\ (x\lor y)\land(\neg x\lor\neg y).
\]

For each `x`, choosing `y=¬x` makes the formula true.

A finite formula has finitely many Boolean variables, so in principle values can be tried according to quantifier order to decide the answer. General TQBF is **PSPACE-complete**, a decidable example with richer structure than SAT.

### 15.2. Separating What Is Proven from What Is Open

| Statement | Status of knowledge |
| --- | --- |
| General halting problem is undecidable | Proven |
| SAT is decidable | Proven |
| SAT is NP-complete | Proven |
| P is contained in NP | Proven |
| P differs from NP | Unproven |
| P differs from EXPTIME | Proven |
| All NP-complete problems lack polynomial algorithms | Unproven, equivalent to conjecture `P≠NP` |

The phrases "no fast algorithm is known" and "proven that no fast algorithm exists" cannot be used interchangeably.

## 16. Dynamic Programming: An Example of a Pseudo-Polynomial Algorithm

Consider **Subset Sum** with non-negative integers and target `T≥0`. Instead of testing `2^n` subsets, we can use **dynamic programming** over sum values.

Let `dp[s]` mean "is there a subset of processed elements summing to `s`?", for `0≤s≤T`. Initially `dp[0]=True` since the empty subset sums to 0. For each element `x`, update indices from high to low to avoid reusing the same element:

~~~python
def subset_sum_nonnegative(nums: list[int], target: int) -> bool:
    if target < 0 or any(x < 0 for x in nums):
        raise ValueError("Require non-negative nums and non-negative target")

    dp = [False] * (target + 1)
    dp[0] = True

    for x in nums:
        for s in range(target, x - 1, -1):
            dp[s] = dp[s] or dp[s - x]

    return dp[target]

print(subset_sum_nonnegative([3, 7, 11], 10))  # True
print(subset_sum_nonnegative([3, 7, 11], 12))  # False
~~~

Complexity in Boolean operations is roughly `O(nT)` and space is `O(T)`. When `T` is small, this algorithm is very practical. Yet when `T` is encoded in binary, representation length is only about `log₂T` bits: `O(nT)` is **not polynomial in the bit size of the input**.

This algorithm is called **pseudo-polynomial**. It shows an NP-complete problem can still have efficient algorithms on data domains with specific numeric bounds.

If `T=0`, the function above returns `True` via the empty subset. If selecting **at least one element** is required, the specification or state must be adjusted.

## 17. Optimization in Practice: Exact, Approximation, Heuristic

If the goal is the shortest tour through 100 stops, demanding **absolute optimality** can be prohibitively expensive. Changing the goal to "find a good enough tour within a time limit" creates a different practical problem.

| Approach | Guarantee to understand |
| --- | --- |
| Exact algorithm | Returns optimal answer if completed; may take huge time |
| Approximation algorithm | Has a quality bound under stated problem assumptions |
| Heuristic | Finds seemingly good solutions without general optimality guarantees |
| Branch and bound | Prunes regions unable to improve best known bound |
| Parameterized DP | Effective when a structural parameter is small |
| SAT/SMT/ILP solver | Encodes constraints and leverages diverse solving techniques |

For **metric TSP**, where distances obey the triangle inequality, approximation algorithms with specific quality guarantees exist. One must not apply that guarantee to **all TSP variants** with arbitrary weights.

### 17.1. A Time Limit Cannot Decide Infeasibility

Let a solver run for 30 seconds:

- **Found a valid solution:** proved **feasible**.
- **Found an optimal solution with a suitable certificate:** can conclude **optimal**.
- **Found nothing when time expires:** usually only conclude **undetermined**, unless an independent **infeasibility proof** exists.
- **Found a good solution without proving optimality:** report **current solution** and optimality gap if a reliable bound exists.

Within the same time budget, **failing to find a solution** differs completely from **proving no solution exists**.

## 18. Code Analysis Tools: Why Still Useful Despite Impossibility Theorems

Tools such as type checkers, static analyzers, model checkers, test frameworks, provers, and debuggers deliver many accurate conclusions. The halting problem's limits do not negate their usefulness.

Tools can:

1. **Restrict the class of programs** checked, e.g., finite-state systems.
2. **Bound the number of steps** or explored states.
3. **Use sound abstractions** to analyze large behavior sets via simpler models.
4. **Require invariants, pre/postconditions, and helper proofs** supplied by developers.
5. **Allow reporting uncertain** when evidence is insufficient.
6. **Use dynamic testing** on runnable inputs.

### 18.1. Sound Analyzers with False Alarms

If an analyzer aims to "report safe only when bug X is guaranteed absent in the model," it may have to report "possible bug" on actually safe programs because it lacks sufficient proof.

This is a trade-off among **soundness of guaranteed conclusions**, **completeness of conclusions**, and **always-finishing analysis**. For general undecidable properties, one cannot demand a decider that is simultaneously sound, always halting, and completely answers Yes/No on all programs.

### 18.2. Finite-State Systems

In a **finite** transition system, reachable states can be explored to check many properties. If the program is completely **deterministic**, has no changing external inputs, and has finitely many states, repeating an exact internal state reveals the system will cycle under the same transition rules.

This is a **bounded domain**, posing no contradiction with the undecidability of the general halting problem.

## 19. Application Performance: CPU, I/O, and Network Are Separate Issues

A program can fail to return results for many reasons. Analyzing computation models prevents labeling something "impossible" when it is actually an implementation bug or resource bottleneck.

### 19.1. Slow Database Queries

An API scanning millions of rows may be slow due to index design, query plans, disk reads, or lock contention. This is an **algorithm, data structure, and systems** issue, improvable through empirical profiling.

### 19.2. Configuration Explosion

A system with 30 independent toggle flags has:

\[
2^{30}=1\,073\,741\,824
\]

configurations. Exhaustive testing is theoretically possible, yet runtime budget may fall short. SAT/SMT methods, pairwise testing, constraint exploitation, and sampling can help depending on requirements; they do not erase the full configuration count.

### 19.3. Timeouts Do Not Prove Infinite Execution

An HTTP request not finishing within 5 seconds may stem from networking, disk, locks, CPU overload, a slow algorithm, or a buggy loop. **A timeout only proves non-completion within the deadline**, not whether it would eventually halt.

A tool can replace "does the program ever halt?" with "does it halt within 10,000 steps?" and always answer the new question rightly. Yet that **changes the specification**, like `HALT_WITHIN`, rather than solving the general halting problem.

## 20. Quick Classification Table of Scenarios

| Scenario | Has a general decider? | Notes |
| --- | --- | --- |
| Path between two vertices in a finite graph | Yes | Efficient via BFS/DFS |
| SAT on finite Boolean formulas | Yes | NP-complete; unknown whether a general polynomial algorithm exists |
| TSP on finite points with defined weights | Yes | Exact optimization may be resource-prohibitive |
| Subset Sum on finite integers | Yes | Has brute force, special-case, and pseudo-polynomial algorithms |
| Simulate a program for at most T steps | Yes | T may be huge; No only means did not halt within T steps |
| Halting problem for all general programs | **No** | Undecidable |
| Does an arbitrary program eventually print "OK"? | **No** | Reducible from the halting problem |
| Safety property check on a finite-state machine | Yes, for defined model and property | Can suffer state-space explosion |
| API service timed out | Not yet a clearly specified problem | Requires logs, traces, metrics, and root-cause hypotheses |

## 21. Common Misconceptions

**"No fast algorithm exists yet means none can exist."** False. This confuses **unknown** with **proven non-existent**. For SAT/NP-complete problems, `P≠NP` remains unproven.

**"Running too long means the problem is undecidable."** False. Decidable algorithms can still run very slowly; timeouts are merely observation bounds.

**"A solution checks fast, so it must be fast to find."** Does not follow. This is the central boundary of NP.

**"NP stands for Non-Polynomial."** False. NP is *Nondeterministic Polynomial time* and includes P.

**"NP-hard means undecidable."** False. Many NP-hard problems are decidable via finite brute-force search.

**"Brute force is exponential, so no polynomial algorithm exists."** Unfounded: one slow algorithm is not a lower bound for all algorithms.

**"Passing thousands of test inputs proves general correctness."** Wrong. Finite testing checks only the tested cases.

**"Undecidable means no individual case can be solved."** False. Termination can be proven for a specific program or a restricted class of programs.

**"Adding massive resources solves the halting problem."** False for a general decider that is always right and always halts in standard models.

**"On timeout, we can return False as the decider's answer."** Only if the actual question is "did it halt within T steps?" If the question is "does it ever halt?", return unknown instead of an unfounded No.

## 22. Case Study Exercises: Classify Before Choosing an Algorithm

### Exercise 1. Searching a Finite List

**Prompt:** We have a list of one million integers sorted ascending. Need to answer whether it contains number `x`. Which kind of problem is this?

**Analysis:** Finite list, Yes/No answer. We can scan sequentially or use **binary search**. In a constant-time array-access model, binary search takes `O(log n)` time, so the problem is decidable with an efficient algorithm.

**Lesson:** Large data does not mean impossible; data structures and sortedness determine the algorithm.

### Exercise 2. 50 On/Off Switches

**Prompt:** A system has 50 Boolean switches; every configuration can be checked valid in linear time in switch count. If trying all configurations, how many cases exist? Is the system "undecidable"?

**Solution:** There are:

\[
2^{50}=1\,125\,899\,906\,842\,624
\]

configurations. Because configurations are finite and checking each terminates, deciding **whether a valid configuration exists** remains decidable. Brute force, however, can be resource-prohibitive.

### Exercise 3. Detecting Non-Terminating Programs

**Prompt:** A tool takes arbitrary programs and must return "will never halt" or "eventually halts," always accurately on all inputs. Can it be built?

**Solution:** No, if the language/programs are general enough to simulate Turing machines. This restates the **undecidable halting problem**. Test runners and timeouts do not satisfy "always right, always terminates."

### Exercise 4. Checking Within One Million Steps

**Prompt:** Change the requirement to "does the program halt within at most one million simulation steps?" Can this be solved generally?

**Solution:** Yes. Simulate up to one million steps under the specified model and answer. "No" only means it did not halt **within this threshold**, not that it runs forever.

### Exercise 5. Is SAT Impossible?

**Prompt:** A Boolean formula has 100 variables. Brute-forcing `2^{100}` assignments may be infeasible. So is SAT undecidable?

**Solution:** **No.** SAT is **decidable** because every input has finitely many variables and assignments. SAT is **NP-complete**, not proven undecidable. Whether general SAT has a polynomial algorithm is unknown.

### Exercise 6. Solution Certificates and NP

**Prompt:** A work schedule has been generated. Checking that it staffs every shift, has no time overlaps, and respects work-hour caps takes polynomial time in schedule size. What does that show?

**Solution:** If all constraints and certificates encode in polynomial size in the input and verify in polynomial time, it supports placing the **decision version ("does a valid schedule exist?")** in NP. It **does not prove** schedules can be found in polynomial time, nor is it enough for NP-complete. Proving NP-complete also requires proving **NP-hard**.

### Exercise 7. Which Reduction Direction?

**Prompt:** Given problem `A` is undecidable and a computable reduction `A≤ₘB` exists. What do we conclude about `B`?

**Solution:** `B` is **undecidable**. If `B` had a decider, computing the reduction then calling that decider would decide `A`, a contradiction. The same cannot be concluded from `B≤ₘA` alone.

### Exercise 8. Fast When the Target Is Small

**Prompt:** An algorithm solves Subset Sum in `O(nT)`, where `T` is the target sum. Can we call this polynomial time in input size?

**Solution:** **Not necessarily**. If `T` is encoded in binary, it takes roughly `log₂T` bits to represent. `O(nT)` is **pseudo-polynomial**, great when `T` is small yet not polynomial in bit length in general.

### Exercise 9. Proving a Problem Is Outside P

**Prompt:** Someone says "I only found an `O(2^n)` algorithm for problem X, so X is not in P." Is this argument valid?

**Solution:** **No.** Knowing one exponential algorithm only proves the problem has **a solution** with that time bound. An undiscovered polynomial algorithm might exist. Proving outside P requires an appropriate **lower-bound / complexity** argument, not the absence of a known fast solution.

### Exercise 10. Safety Properties on Finite-State Machines

**Prompt:** A machine has exactly 50 internal states, deterministic transitions, and receives no further input after startup. Can we decide whether it reaches an error state?

**Solution:** Yes. Simulate until reaching an error state, halting state, or revisiting a previously seen state. Revisiting a state in a closed deterministic system means future steps cycle identically. With only 50 states, deciding error reachability finishes in finitely many steps. Even for **nondeterministic** systems, exploring the finite state graph decides reachability.

**Lesson:** Restricting the domain to a finite system can make a problem decidable, yet states can explode as components increase.

### Exercise 11. Catching Bugs via Testing

**Prompt:** A tool runs a function on 10,000 inputs and sees no errors. Can it assert the function works on all inputs?

**Solution:** No, unless those 10,000 inputs literally cover **the entire input domain** in a finite model and every relevant execution path was checked properly. If the domain is infinite or untested behaviors exist, results only show the tested cases exhibited no errors.

### Exercise 12. Good Solution vs. Optimal Solution

**Prompt:** A route optimizer finds a 135 km tour in 5 seconds and hits its time limit. Can it declare this the shortest tour?

**Solution:** Not yet, unless it has an **optimality proof** or an exact lower bound matching 135 km in the problem model. Having a valid tour only proves **at least one** tour of cost 135 km exists. The solver should report `FEASIBLE` or equivalent if the proof is incomplete.

## 23. Decision Workflow When Facing a New Problem

Before picking an algorithm or buying more servers, analyze in order:

1. **Specify inputs and outputs.** What is a right result? Is it a decision, search, optimization, or simulation problem?
2. **Identify the model.** Is data a finite string, finite graph, or arbitrary program? Is the language generally computable? How are numbers encoded?
3. **Separate "does an algorithm exist?" from "how long does it take?".** Do not start with Big-O before knowing whether the general requirement is decidable.
4. **Find a halting algorithm or argue bounds.** On finite domains, brute force can prove decidability. On general program behavior, check for ties to the halting problem or reductions from undecidable problems.
5. **If decidable, analyze complexity.** What measures input size `n`? What upper/lower bounds are known? Does special structure cut costs?
6. **Pick a realistic target.** Need an exact optimal answer, feasible solution, approximation bound, or answer within a deadline?
7. **Design outputs with clear statuses.** Distinguish `YES`, `NO`, `UNKNOWN`, `TIMEOUT`, `FEASIBLE`, and `OPTIMAL` where appropriate. Never conflate "not found" with "does not exist."
8. **Measure costs by execution layer.** CPU, RAM, I/O, network, database transactions, and algorithmic cost can differ.
9. **Check solutions and limits.** Use proofs when universal guarantees are needed; use tests and benchmarks to verify real-data implementations.
10. **Document assumptions and conclusion scope.** Does the tool apply to all programs, a restricted language, or only tested data? Does the outcome depend on resources or timeouts?

### Quick Identification Diagram

~~~text
                Clearly specified problem
                            |
                            v
         Does an always-halting, right algorithm exist?
                       /          \
                      /            \
              Proven Yes         Proven No
                  |                  |
                  v                  v
         Analyze complexity     Undecidable
                  |             in stated model
           +------+------+
           |             |
       Feasible      Current solution
       solution      too resource-heavy
           |             |
           v             v
       Implement     Seek special structure,
       and measure   better algorithms,
                     approximations, or change specs

       If evidence is insufficient on a branch:
               CONCLUDE UNKNOWN
~~~

In particular, **"unknown whether a polynomial algorithm exists"** must never be arbitrarily placed in the "proven none exists" branch. Intellectual honesty about our state of knowledge is part of computer science thinking.

## 24. Key Terms to Remember

| Term | Brief meaning |
| --- | --- |
| **Computability** | Studying what can be computed by algorithmic models |
| **Decidable** | Having a decider that always halts and answers Yes/No rightly on all inputs |
| **Undecidable** | Lacking such a general decider in the specified model |
| **Turing-recognizable** | Having an algorithm accepting all Yes cases; No cases may run forever |
| **Halting Problem** | Asking whether an arbitrary program halts on an arbitrary input; undecidable in general |
| **Reduction** | Problem transformation transferring solvability or hardness from one problem to another |
| **Big-O** | Asymptotic upper bound on resource usage as a function of input size |
| **P** | Decision problems having deterministic polynomial-time algorithms |
| **NP** | Decision problems whose Yes certificates are verifiable in polynomial time |
| **NP-hard** | At least as hard as every problem in NP under suitable polynomial reductions |
| **NP-complete** | Both in NP and NP-hard |
| **PSPACE** | Solvable in polynomial space |
| **EXPTIME** | Solvable in exponential time `2^{poly(n)}` |
| **Pseudo-polynomial** | Polynomial in numeric data values yet potentially non-polynomial in bit length |
| **Exact algorithm** | Algorithm finding the exact/optimal solution per specification when finished |
| **Approximation algorithm** | Algorithm yielding solutions with quality guarantees under stated assumptions |
| **Heuristic** | Practical solution-finding approach without general optimality guarantees |

## 25. Three Takeaways When Studying Models of Computation

**First, "generally unsolvable" is a strong mathematical statement.** It requires a clear specification and a proof, typically diagonalization for the halting problem or a reduction from a known undecidable problem. Lacking resources, timeouts, and not yet finding an algorithm are not such proofs.

**Second, "too resource-intensive" still lies in the decidable realm.** SAT, finite TSP, and enumerating all subsets have exact halting algorithms; the challenge is the growth rate of steps, memory, and cases to check. Classes P, NP, NP-complete, PSPACE, and EXPTIME help evaluate these limits in theoretical models.

**Third, software solutions must carry result contracts.** Where exact solutions exist, we can prove and test. Where only heuristics, timeouts, or approximate analyses apply, clearly communicate **what was found, what remains unknown, and within what scope guarantees hold**. That is the foundation for designing trustworthy algorithms, services, and data systems.
