# Computability, Decidability, and Undecidable Problems

> **Chapter:** Models of Computation  
> **Scope:** Distinguishing problems computable by algorithms, decidable problems, one-sided recognizable problems, and undecidable problems. Examining the halting problem proof, reductions, and practical limits of testing and program analysis.

Suppose you build a source-code inspection tool. A user asks:

> "For **any program** and **any input**, can the tool always return the right answer on whether that program terminates or runs forever?"

We can test-run the program, monitor CPU usage, set a timeout, or inspect the source code. Those approaches are useful in practice, yet does a **general algorithm** exist that always terminates and always answers accurately for every program?

**No.** Computer science proves this limit through the **halting problem**. This is not a flaw of a specific compiler or computer: the limitation lies directly within the capabilities of general models of computation.

From this question, we must distinguish three levels:

1. **Can it be solved by an algorithm?** This is the question of *computability*.
2. **Does an algorithm exist that always gives the right answer and halts?** This is the question of *decidability* for yes/no problems.
3. **If an algorithm exists, how many resources are required?** This is the question of *complexity* and *feasibility*.

One cannot conclude a problem is "uncomputable" merely because a current program is too slow; nor can one conclude every problem is solvable merely because computers keep getting faster.

## 1. Learning Objectives

After this lesson, you can:

- State a decision problem in terms of inputs and **Yes/No** answers.
- Explain the difference between a **decider** and a **recognizer**.
- Distinguish **decidable**, **recognizable yet undecidable**, and **unrecognizable** problems under a defined model.
- Present the proof by contradiction of the halting problem using self-reference / diagonalization.
- Explain the correct direction of a **reduction** when proving a new problem is undecidable.
- Distinguish "undecidable" from "too time-consuming," "no algorithm found yet," and "fails on a few malformed inputs."
- Apply theoretical limits to static analyzers, testing, software verification, and finite-state systems.

## 2. First, State the Problem Precisely

The question "can a computer solve this problem?" is too vague without specifying:

| Component | Question | Example |
| --- | --- | --- |
| **Input** | What data does the machine receive, in what encoding? | Description of a finite graph together with two vertices `s` and `t`. |
| **Output** | What value, object, or answer must be returned? | "Is there a path from `s` to `t`?" |
| **Valid input domain** | Which cases must be handled? | All properly encoded finite graphs. |
| **Correctness condition** | When is an output considered accurate? | Return "Yes" precisely when a path exists. |
| **Halting requirement** | Must it always answer after finitely many steps? | A decider must halt on every valid input. |
| **Model of computation** | Which operations and resources are permitted? | Turing machine, ordinary algorithm, or a bounded finite model. |

A **decision problem** is a problem requiring one of two answers: **Yes** or **No**. Examples:

- "Is integer \(n\) prime?"
- "Does graph \(G\) have a path from \(s\) to \(t\)?"
- "Does program \(P\), when run on input \(x\), halt?"

A search problem such as "find a path" relates to the decision problem "does a path exist," yet the two specifications are not identical. When proving decidability, first formulate the exact **Yes/No question**.

### 2.1. Encoding Inputs as Finite Strings

To study algorithms, we assume inputs such as numbers, graphs, or programs are encoded as **finite strings** over a finite alphabet, such as bit strings.

Let \(\Sigma^*\) denote the set of all finite strings over alphabet \(\Sigma\). A decision problem can be viewed as a set:

\[
L \subseteq \Sigma^*.
\]

We call \(L\) a **formal language**: a string \(x\) in \(L\) means the right answer for instance \(x\) is **Yes**; \(x\notin L\) means **No**.

For example, if \(L_{\mathrm{prime}}\) is the set of encodings of prime numbers:

\[
\text{“17”}\in L_{\mathrm{prime}},\qquad
\text{“18”}\notin L_{\mathrm{prime}}.
\]

We must agree on the encoding and how malformed inputs are treated. In theory, invalid inputs may be assigned to the "No" side or the problem may be stated over a valid domain. One must not silently change the domain when comparing two results.

### 2.2. A Problem and a Specific Program Are Different Things

A path-finding program might contain a bug or enter an infinite loop. That **does not prove** the path-finding problem is undecidable: another program can easily exist that always halts and answers correctly.

Conversely, an analysis program might answer accurately for millions of tested cases. That **does not prove** an algorithm exists that is always right for *every* possible input. Statements about computability concern **the existence of an algorithm for the entire problem class**, not just the quality of one software artifact today.

## 3. Models of Computation: Why Do We Need a Mathematical "Machine"?

To prove what **can** or **cannot** be computed, we need a model precise enough to define what an algorithm is.

| Model | Basic idea | Example capability / purpose |
| --- | --- | --- |
| **Finite automaton** | Has finitely many states and transitions according to input symbols. | Recognizes regular languages, e.g., strings ending in `01`. |
| **Pushdown automaton** | Has finite control plus a stack. | Recognizes nested structures in context-free languages. |
| **Turing machine** | Finite control, read/write head, and tape extendable infinitely in the ideal model. | Models general computation and studies algorithmic limits. |
| **RAM model / abstract program** | Describes instructions, variables, operations, and memory access. | Analyzes algorithms and complexity under specified conditions. |

The Turing machine is a central model because its definition is simple enough for proofs yet expressive enough to simulate ordinary computational procedures under ideal conditions.

### 3.1. How Does a Turing Machine Work?

A simple Turing machine model includes:

- A **tape** divided into cells holding symbols.
- A **read/write head** positioned over one cell, able to read, write, and move.
- A **finite set of control states**.
- **Transition rules** specifying the next action from current state and read symbol.
- **Halting states** (such as accept or reject).

The machine starts from a configuration encoding the input. It applies transition rules one by one; the process may **halt** or **continue forever**.

```mermaid
flowchart LR
    I["Finite input"] --> M["Computing machine"]
    M --> A["Halt: accept"]
    M --> R["Halt: reject"]
    M --> L["Does not halt"]
```

The diagram distinguishes three **behavioral outcomes**. "Does not halt" is not an outcome a program observes by waiting long enough; it is a mathematical property of an infinite process.

### 3.2. Infinite Memory Is a Model Assumption

Physical computers have finite RAM and finite operating time. A Turing machine allows the tape to expand as needed to study **all input sizes** and the limits of algorithms in general.

The conclusion "there is no general algorithm for the halting problem" concerns **general models of computation whose inputs and resources are not fixed to a preset finite bound**. If all states, memory size, inputs, and resources are fixed, we get **a different finite problem** analyzable by state traversal, though its cost may still be astronomical.

Do not use this distinction to claim a physical machine can solve the general halting problem: a finite machine cannot store or process programs of arbitrary size at once.

### 3.3. Church–Turing Thesis

The **Church–Turing thesis** states that functions computable by an intuitive mechanical, finitely describable procedure can be computed by a Turing machine.

This is a **thesis about the link between an intuitive notion and a formal model**, not a pure mathematical theorem proved from a single formal definition of "every conceivable way to compute." Many classical general computation models—such as lambda calculus and suitable recursive functions—have the same expressive power regarding *computability*.

"Same expressive power" does not mean they use the same number of steps or the same memory. Two programs can compute the same function yet differ hugely in performance.

## 4. Deciders, Recognizers, and Key Distinctions

Consider a decision problem \(L\subseteq\Sigma^*\).

### 4.1. Decider

A **decider** for \(L\) is an algorithm that:

1. Accepts any input \(x\) in the specified domain.
2. **Always halts** after finitely many steps.
3. Returns **Yes** precisely when \(x\in L\), and **No** precisely when \(x\notin L\).

If such a decider exists, \(L\) is called **decidable** (also *recursive* in some texts).

### 4.2. Recognizer

A **recognizer** for \(L\) only needs to:

1. If \(x\in L\), eventually **halt and accept**.
2. If \(x\notin L\), either **halt and reject**, or **run forever without halting**.

If such a recognizer exists, \(L\) is called **recognizable** (*Turing-recognizable*, *recursively enumerable*, or *semi-decidable*).

| Case | Decider | Recognizer |
| --- | --- | --- |
| Input belongs to \(L\) | Halts and returns **Yes**. | Halts and accepts. |
| Input does not belong to \(L\) | Halts and returns **No**. | May reject or never halt. |
| Guaranteed answer for **all** inputs | **Yes**. | **Not necessarily**. |

**Every decidable problem is recognizable**, because a decider automatically recognizes the "Yes" instances. The converse does not hold.

### 4.3. "No Result Seen Yet" Does Not Equal "No"

Suppose a tool simulates program \(P(x)\):

- If it sees \(P\) **halt**, the tool has evidence for "Yes."
- If it has simulated 10 million steps without halting, we only know it **did not halt within 10 million steps**.
- We cannot conclude with certainty that it **will never halt**.

This is the boundary between **one-sided recognition** and **two-sided decision**. Raising the simulation step limit does not turn a recognizer into a general decider.

## 5. Examples of Decidable Problems

Before turning to undecidable problems, let us inspect problems for which an always-halting algorithm can be built.

### 5.1. Primality Testing

Given an integer \(n\), answer whether \(n\) is prime. A simple method:

1. If \(n<2\), return "No."
2. Test integer divisors \(d\) from 2 up to \(\lfloor\sqrt n\rfloor\).
3. If any divisor divides evenly, return "No"; otherwise, return "Yes."

The trial-division loop takes finitely many steps for every integer input and yields the right result; therefore the problem is decidable. This is not the fastest algorithm for huge integers, yet **decidability** does not require optimality.

### 5.2. Path Existence in a Finite Graph

Input is a finite graph \(G=(V,E)\) and two vertices \(s,t\). Question: is there a path from \(s\) to \(t\)?

We can use **breadth-first search (BFS)** or **depth-first search (DFS)**. Each vertex is marked visited, so the algorithm does not loop forever on cycles in the graph.

```python
from collections import deque


def co_duong_di(do_thi: dict[str, list[str]],
                bat_dau: str, dich: str) -> bool:
    """Decide whether a path exists in a finite graph."""
    hang_doi = deque([bat_dau])
    da_tham = {bat_dau}

    while hang_doi:
        dinh = hang_doi.popleft()
        if dinh == dich:
            return True

        for ke in do_thi.get(dinh, []):
            if ke not in da_tham:
                da_tham.add(ke)
                hang_doi.append(ke)

    return False


do_thi = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["A"],  # Cycle C -> A.
    "D": [],
}

assert co_duong_di(do_thi, "A", "D") is True
assert co_duong_di(do_thi, "D", "A") is False
```

If the input has finitely many vertices, each vertex is enqueued only the first time it is unvisited. Thus the number of steps is finite and the program always terminates. Key invariant: every vertex in `da_tham` has a path from `bat_dau` via examined edges; if `dich` is found, "Yes" is accurate.

The snippet uses `dict` and adjacency lists; in a real system, valid inputs must be specified, along with whether target or neighbor vertices without explicit keys are allowed. Those conventions do not change the termination principle on finite graphs.

### 5.3. Other Examples

| Problem | Why does a decider exist? |
| --- | --- |
| Is a string accepted by a deterministic finite automaton (*DFA*)? | Simulate state across each symbol; finite input guarantees termination. |
| Are two integers equal? | Finite comparison over input representations. |
| Is a finite array sorted non-decreasingly? | Check adjacent pairs, at most \(n-1\) pairs. |
| Does a finite graph have a path from \(s\) to \(t\)? | BFS/DFS marking visited vertices. |
| Is a finite propositional logic formula satisfiable (*SAT*)? | Can test all finitely many \(2^n\) assignments; cost may be high yet algorithm halts. |

**Common thread:** we know a procedure handling **every** valid input, halting and returning the right answer. A slow algorithm still suffices to prove decidability.

## 6. The Halting Problem: Precise Statement

Given:

- \(P\): source code or description of a program in a general model of computation.
- \(x\): a valid input for the program.

Ask: **When running \(P\) on \(x\), does \(P\) halt after finitely many steps?**

Notation:

\[
\mathrm{HALT}=\{\langle P,x\rangle\mid P
\text{ halts when run on input }x\}.
\]

The notation \(\langle P,x\rangle\) encodes a **program and input pair** as a finite string. This is possible because both source code and inputs are represented as finite symbol sequences.

Distinguish three outcomes when running:

1. \(P(x)\) **halts and returns a successful result**.
2. \(P(x)\) **halts and reports a failure/error**.
3. \(P(x)\) **never halts**.

The halting problem asks **whether it halts**, so both cases 1 and 2 belong to the **Yes** side. Accepting, rejecting, throwing a terminating exception, or printing a value does not change the core question.

### 6.1. HALT Is Recognizable

A recognizer for HALT is conceptually simple:

```text
NHAN_BIET_DUNG(P, x):
    simulate P running on x step by step
    if simulation sees P halt:
        return YES
    if P never halts:
        keep simulating forever
```

If \(P(x)\) halts, simulation eventually reaches the halting step and returns "Yes." If \(P(x)\) does not halt, the recognizer also runs forever. This satisfies the definition of **recognizable**, not **decider**.

A timer cannot substitute for returning "No": a program halting at step \(10^{100}\) still halts, even if a checker only runs for a few seconds.

## 7. Proving HALT Is Undecidable by Contradiction

We will prove no algorithm exists that always halts and accurately answers whether **every program** halts on **every input**.

### Step 1 — Assume a Perfect Decider Exists

Suppose there is a program `H(P, x)` meeting all three conditions:

1. Accepts the description of **any** program `P` and input `x` in scope.
2. **Always halts**.
3. Returns `True` when `P(x)` halts; returns `False` when `P(x)` does not halt.

This is an assumption for contradiction, **not source code of a real tool**.

### Step 2 — Construct a Program That Deliberately Defies the Prediction

Create a program `D` taking a program code `p` as input:

```text
D(p):
    if H(p, p) returns True:  # p will halt when run on p itself
        loop forever
    else:                      # H(p, p) returns False
        halt immediately
```

Because `H` is assumed to always finish, `D` can take `H`'s answer and do the **opposite** of the prediction:

- If `H` says "will halt," `D` runs forever.
- If `H` says "will not halt," `D` halts.

### Step 3 — Feed D Its Own Code

Program code is finite data, so we can pass `D`'s description into `D` as an input:

```text
D(D)
```

This creates two cases:

| Prediction of `H(D, D)` | Action of `D(D)` | Conclusion |
| --- | --- | --- |
| `True`: predicts D halts | By definition, D **loops forever**. | Prediction is **wrong**. |
| `False`: predicts D does not halt | By definition, D **halts immediately**. | Prediction is **wrong**. |

Both cases contradict the assumption that `H` always answers rightly. Hence no decider `H` can exist as assumed.

\[
\boxed{\mathrm{HALT}\text{ is an undecidable problem.}}
\]

### 7.1. Why Is This Not an Engineering Bug in H?

The proof **does not depend** on `H`'s internal structure, speed, or code quality. We assumed `H` was perfect by definition and derived a logical contradiction. Any candidate `H` claiming to decide every case accurately fails at least one of the three requirements.

This is an example of **diagonalization** and **self-reference**: treating an algorithm's description as input data, then constructing an instance that deliberately contradicts the prediction about itself.

### 7.2. Scope of the Conclusion

The proof says there is **no universal decider for all programs and inputs** in a model expressive enough for general computation.

It does **not** say:

- We cannot know whether **any** specific program halts.
- We cannot prove simple loops terminate.
- Static checkers and program verification are useless.
- Every long or complex program is unanalyzable.

Many special classes of programs can be analyzed accurately. For instance, a loop with a non-negative integer counter decreasing by 1 each iteration terminates if nothing alters that rule; for a finite-state machine whose full state space is known, cycles and reachability can be checked.

The limitation arises from demanding **coverage of all general programs**, regardless of complexity.

## 8. Recognizable Yet Undecidable

We now have two results:

1. \(\mathrm{HALT}\) is **recognizable** by simulation: if a program halts, we eventually detect it.
2. \(\mathrm{HALT}\) is **undecidable**: no always-halting algorithm returns accurate "Yes/No" for all cases.

Thus HALT is the canonical example of a problem that is:

\[
\boxed{\text{Recognizable yet undecidable.}}
\]

To understand more deeply, consider the **complement** of HALT:

\[
\overline{\mathrm{HALT}}
=\{\langle P,x\rangle\mid P(x)\text{ does not halt}\}.
\]

The complement asks about **non-halting** cases. No recognizer is guaranteed to halt/accept on **all** non-halting cases while never falsely accepting a halting case.

### 8.1. Why Is the Complement of HALT Unrecognizable?

An important theorem:

> A language \(L\) is **decidable if and only if** both \(L\) and its complement \(\overline L\) are **recognizable**.

**Forward direction:** given a decider for \(L\), use its "Yes/No" output to build recognizers for both \(L\) and its complement.

**Reverse direction:** suppose there is a recognizer \(R_L\) for \(L\) and \(R_{\overline L}\) for its complement. Given \(x\), **interleave simulation** one step at a time:

```text
QUYET_DINH(x):
    initialize two simulations R_L(x) and R_notL(x)
    loop:
        execute one step of R_L
        if R_L accepts: return YES
        execute one step of R_notL
        if R_notL accepts: return NO
```

Every input belongs to **exactly one** of the two sets. The corresponding recognizer will eventually accept, so the interleaved procedure **always halts**. That gives a decider.

If the complement of HALT were also recognizable, the theorem above would make HALT decidable—contradicting the proof in Section 7. Thus the complement of HALT is **unrecognizable**.

### 8.2. Three Cases Not to Collapse Together

| Problem class | Has an always-halting decider? | Has a "Yes"-side recognizer? | Example |
| --- | :---: | :---: | --- |
| **Decidable** | Yes | Yes | Path existence in a finite graph. |
| **Recognizable, undecidable** | No | Yes | The HALT problem. |
| **Unrecognizable** | No | No | Complement of HALT. |

"Unrecognizable" does not mean *some* individual instances cannot be recognized. It means **no single recognizer exists that is accurate across the entire set of "Yes" instances**.

## 9. Reductions: Translating One Problem into Another

How do we know a new problem is undecidable when we cannot prove it from scratch? A central tool is **reduction**.

Idea: if we know problem \(A\) is hard in the sense of being **undecidable**, and we could solve \(A\) using an algorithm for \(B\), then the existence of a decider for \(B\) would imply a decider for \(A\). That contradicts the known result.

### 9.1. Computable Mapping Reduction

For decision problems \(A\) and \(B\), we write:

\[
A\le_m B
\]

if there exists an **always-halting computable function** \(f\) such that for every \(x\):

\[
\boxed{x\in A\iff f(x)\in B.}
\]

In other words, \(f\) translates an input of \(A\) into an input of \(B\) **while preserving the Yes/No answer**.

```mermaid
flowchart LR
    X["Input x of A"] --> F["Computable transform f"]
    F --> Y["Input f(x) of B"]
    Y --> H["Assumed decider for B"]
    H --> K["Answer for A"]
```

If a decider for \(B\) existed, we could simply compute \(f(x)\) and query that decider, constructing a decider for \(A\).

Therefore:

\[
\boxed{A\text{ is undecidable and }A\le_m B
\ \Longrightarrow\ B\text{ is undecidable}.}
\]

**Direction of reduction is crucial.** To prove \(B\) undecidable from a known hard problem \(A\), we must build a reduction **from \(A\) to \(B\)**. Building \(B\le_m A\) alone does not give the desired conclusion.

### 9.2. Example: Does a Program Ever Accept an Input?

Consider the problem:

\[
\mathrm{ACCEPT}=
\{\langle P,x\rangle\mid P\text{ accepts }x\}.
\]

We want to prove ACCEPT is undecidable, using the known problem HALT.

For each pair \(\langle P,x\rangle\) of HALT, construct a new program \(Q\):

```text
Q(y):
    ignore y
    simulate P(x)
    if P(x) halts for any reason:
        ACCEPT
    if P(x) does not halt:
        keep simulating forever
```

**Constructing the description of program Q** from code \(P,x\) is a finite, always-terminating syntactic transformation; we do not run \(P(x)\) while constructing `Q`.

Fix a constant input \(y_0\), such as the empty string. Then:

\[
\langle P,x\rangle\in\mathrm{HALT}
\iff
\langle Q,y_0\rangle\in\mathrm{ACCEPT}.
\]

If `P(x)` halts, `Q(y_0)` eventually accepts; if `P(x)` does not halt, `Q(y_0)` never accepts. Hence we have:

\[
\mathrm{HALT}\le_m\mathrm{ACCEPT}.
\]

If a decider for ACCEPT existed, combining it with this transformation would yield a decider for HALT. That is impossible, so **ACCEPT is also undecidable**.

### 9.3. Steps Required When Writing a Reduction Proof

1. **Choose a source problem** already known to be undecidable.
2. **Build a transformation function** from source inputs to target inputs, describing why this function always halts.
3. **Prove both directions**: the source input is "Yes" if and only if the target input is "Yes."
4. **Assume a target decider exists** and compose it with the transformation to get a source decider.
5. **Conclude a contradiction** with the source problem's undecidability.

A vague transformation idea, or one holding only on a few examples, is not yet a mathematical reduction.

## 10. Rice's Theorem: Limits When Asking About Program Behavior

Another key result is **Rice's theorem**. Stated simply:

> In a general Turing-equivalent programming model, every **non-trivial semantic** property of the partial computable function computed by a program is undecidable.

We must understand both conditions accurately:

- **Semantic:** the property depends on the behavior/function the program computes, not merely formatting or source-code syntax.
- **Non-trivial:** at least one program has the property and at least one program lacks it; it is neither universally true nor universally false for all programs.

Questions in the spirit of Rice's theorem include:

- "Does this program accept **at least one** input?"
- "Does the computed partial function ever return the value 1?"
- "Does this program compute **the same partial function** as a given reference program?"

For general programs under appropriate semantic specifications, no decider works correctly across all programs for these non-trivial properties.

**Do not apply Rice's theorem mechanically to every question about source code.** For example:

- "Does the source code contain the string `while`?" is a **syntactic** property checkable on finite text.
- "Does the program have exactly 120 lines of code?" is a decidable syntactic question.
- "Does a program using at most a given finite step count reach an error state?" can be checked via bounded simulation.

Rice's theorem does not claim all program analysis is impossible; it marks the limit of algorithms that are **simultaneously completely accurate, universal, and always-halting** for the stated semantic properties.

## 11. Undecidable Differs from Computationally Hard

One of the biggest misconceptions is treating "unsolvable in practical time" as synonymous with "undecidable."

| Concept | Meaning | Example |
| --- | --- | --- |
| **Decidable** | An algorithm exists that always returns accurate Yes/No after finitely many steps. | Checking primality of an integer. |
| **Resource-intensive** | An algorithm exists yet may demand huge time/memory. | Trying all assignments of SAT with many variables. |
| **Undecidable** | No algorithm exists that always halts and answers rightly for all inputs of the problem. | General HALT. |
| **Optimal complexity unknown** | Science has not yet established lower bounds or optimal algorithms in the model. | Certain open questions on complexity classes. |
| **Underspecified** | Rules are insufficient to define a unique answer. | "Is the system smart enough?" without criteria. |

### 11.1. SAT Is Decidable Despite Expensive Brute Force

**SAT** asks whether any true/false assignment makes a finite propositional logic formula true. With \(n\) variables, a simple algorithm can test all \(2^n\) assignments, evaluate each, and return "Yes/No."

Because the number of assignments is finite, the algorithm **always halts**, so SAT is **decidable**. For large \(n\), \(2^n\) may be far too big for brute force. That is a **complexity** issue, not undecidability.

SAT is also **NP-complete**, a notion about difficulty in polynomial-time computation, **distinct** from "undecidable." The famous question \(P\stackrel{?}=NP\) remains open in complexity theory; one should not claim it is proven that every NP-complete problem necessarily requires exponential worst-case time.

### 11.2. An Algorithm Can Be Correct Yet Impractical

Suppose a problem has an \(O(2^n)\) algorithm, and \(n=100\). The number of cases can reach \(2^{100}\), far beyond the practical capacity of real systems. That does not destroy mathematical **decidability**, since each finite input still has finitely many cases.

Conversely, general HALT cannot be solved by buying a faster CPU or adding RAM: the barrier is not a speed threshold, it is the **non-existence of a general decider**.

## 12. When Theoretical Limits Meet Real Systems

Discovering a problem is undecidable does not mean giving up. Instead, designers must decide **which practical guarantees can be offered**.

### 12.1. Step Limits and Three-Valued Outcomes

A program checker can simulate at most \(K\) steps:

```text
KIEM_TRA_CO_GIOI_HAN(P, x, K):
    simulate P(x) for at most K steps
    if P halts within that budget:
        return HALTED
    if still not halted after K steps:
        return UNKNOWN
```

With finite \(K\) and each simulation step executable, this procedure **always finishes**. Yet it does not decide HALT: `UNKNOWN` only means "not seen halting within the examined budget."

| Result | What can be asserted | What must not be asserted |
| --- | --- | --- |
| `HALTED` | Observed a valid terminating step in simulation. | Does not automatically guarantee business-logic correctness. |
| `UNKNOWN` | Did not observe termination within \(K\) steps. | Cannot conclude with certainty the program never halts. |

A system might also return `SIMULATION_ERROR` if input is invalid or the simulator fails; this error must be kept distinct from the analyzed program's halting property.

### 12.2. Static Analysis: Soundness, Conservatism, and Warnings

**Static analysis** examines a program without running it on every real input. Tools can detect:

- Variables potentially used before initialization.
- Paths risking out-of-bounds array access.
- Data type errors.
- Certain non-terminating loops or unreachable code.
- Certain security risks per defined rules.

For general undecidable semantic properties, tools typically trade off: **restricting the program class**, **reporting unknown**, or **accepting false alarms** under a conservative analysis policy.

For example, to avoid missing an out-of-bounds access, an analyzer may warn wherever an error **could potentially** happen, even if every real run is safe. Such a warning does not necessarily prove a bug exists; it shows the tool **lacks sufficient proof to rule out** the possibility.

Terms to distinguish:

- **False positive:** the tool flags a risk where no bug exists within the reference scope.
- **False negative:** the tool misses reporting a bug that actually exists within the reference scope.
- **Unknown:** the tool declines to issue a definitive conclusion due to missing information or analysis bounds.

Depending on its goal, a tool may prioritize zero missed bugs or low false alarms. Any tool claiming "safety" must state **which model and assumptions its safety proof relies upon**.

### 12.3. Proving Termination for Structured Loop Classes

For a loop:

```python
def dem_nguoc(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")

    while n > 0:
        n -= 1

    return n
```

We can use the **ranking function** \(r(n)=n\):

1. Upon entering the loop, \(r(n)\) is a **non-negative** integer.
2. After each iteration, \(r(n)\) **decreases by at least 1**.
3. There is no infinite strictly decreasing sequence of non-negative integers.

Hence the loop terminates. This is a **proof for a specific class of programs**, which does not contradict the undecidability of general HALT.

### 12.4. Long-Running Service Systems

An HTTP server running for days is designed to **wait for and process requests continuously**. Not self-terminating is not necessarily a bug.

Rather than asking "does the whole server halt?", more useful criteria are:

- Does every valid request receive a response within a set time limit?
- If the database is unresponsive, do calls time out, cancel, or return clear errors?
- If a task waits indefinitely, are monitoring and cancellation mechanisms present?
- If duplicate events arrive, is business data protected?

Specifying the right question determines **the right verification method**. An intentionally continuous system can fully satisfy its requirements.

## 13. When Restricting the Domain, a Problem Can Become Decidable

Many generally undecidable problems have **restricted versions** that are decidable.

### 13.1. Finite-State Transition Systems

Suppose a protocol has:

- \(N\) total states, explicitly enumerated.
- Transition relations between states clearly described.
- A set of initial states and a set of error states.

We ask: **Can an error state be reached from an initial state?**

This is **reachability** on a finite graph. BFS/DFS with a visited set solves it and always terminates.

```mermaid
flowchart LR
    S["Start"] --> A["Waiting"]
    A --> B["Authenticated"]
    A --> E["Error"]
    B --> C["Completed"]
    B --> A
```

The finite diagram has a cycle `B → A → B`, yet BFS still halts because it never endlessly revisits a processed state.

### 13.2. Why Can Model Checking Still Be Very Hard?

Suppose a system has \(n\) independent Boolean flags. There are up to:

\[
2^n
\]

flag value combinations. At \(n=50\), combinations already exceed one quadrillion. Although the state space is **finite**, exhaustive traversal may exceed practical resources.

This is called **state-space explosion**. Techniques like abstraction, partial-order reduction, symbolic verification, and model decomposition help cut costs, yet each requires explaining its guarantee level and assumptions.

**Decidability** only guarantees a mathematically halting algorithm exists. It **does not guarantee** that algorithm runs within real system time and memory budgets.

### 13.3. Checking up to a Fixed Depth

If we inspect only transition sequences of length at most \(K\), we get another finite problem. Outcomes:

- **Error path within \(K\) steps:** a concrete counterexample has been found.
- **No error path within \(K\) steps:** no bug found within the searched bound; one cannot automatically infer the model is safe at all lengths.

Proving global safety may require invariants, inductive reasoning, or full finite state-space exploration. That is the difference between **bounded model checking** and universal conclusions across all behaviors.

## 14. Computable Functions vs. Decidable Problems

Decision problems have only two outcomes: Yes/No. In programming, however, we also want to compute values such as sums, shortest paths, or matching records.

### 14.1. Computable Functions

A function \(f\) is **computable** in the considered model if there exists an algorithm that, for any input \(x\) in its domain, halts and outputs exactly \(f(x)\). For a **total function**, the domain is the entire specified input set; for a **partial function**, some inputs may lack a defined output value.

Example:

\[
f(n)=n^2
\]

is computable over the integers: a program multiplies \(n\) by itself and returns the result.

In some models, a program represents a partial function by **not halting** on inputs outside its domain. One must distinguish a **mathematically undefined function** from a program crashing due to an implementation bug; that is a modeling choice, not two concepts that are identical in every language.

### 14.2. Connection to Decision Problems

Given a decider \(D(x)\) for set \(L\), we can compute its **characteristic function**:

\[
\chi_L(x)=
\begin{cases}
1 & \text{if }x\in L,\\
0 & \text{if }x\notin L.
\end{cases}
\]

Since \(D\) always halts and answers rightly, \(\chi_L\) is a total computable function. Conversely, if \(\chi_L\) is computable by an always-halting algorithm, we obtain a decider for \(L\).

Hence:

\[
\boxed{L\text{ is decidable}\iff\chi_L\text{ is total and computable}.}
\]

This bridges **studying Yes/No problems** and **computability of functions**.

## 15. Limits and Misconceptions to Avoid

| Common misconception | Accurate interpretation |
| --- | --- |
| "Faster computers will solve general HALT." | The undecidability proof does not depend on the speed of any specific machine. |
| "Not halting for 1 hour means it never halts." | Only concludes **did not halt within the observed time**. |
| "My program hit an infinite loop, so the problem is undecidable." | A bug in one algorithm does not prove no correct algorithm exists. |
| "Recognizable means always returning Yes/No." | A recognizer may fail to halt when the answer is No. |
| "Having a recognizer for HALT lets us conclude every non-halting case." | A recognizer only guarantees confirming **halting** cases. |
| "Undecidable means no instance can ever be solved." | Many individual instances or restricted program classes remain accurately analyzable. |
| "SAT is hard, so it is also undecidable." | SAT is decidable; complexity is a separate issue. |
| "Reducing B to HALT suffices to show B is undecidable." | To use HALT as the source, one must show **HALT reduces to B**. |
| "Checking all finite cases means it works for all programs." | A fixed bound describes only a narrow domain; general problems allow arbitrary input sizes. |
| "Rice's theorem bans all code inspection tools." | Rice applies to **non-trivial semantic** properties of general programs; syntactic or bounded-domain properties can be decidable. |
| "No algorithm has been found yet, so none exists." | Asserting undecidability requires a **proof** under the model and specification. |

## 16. Practice Exercises with Guided Solutions

### Exercise 1 — Classifying Problems

Classify each question as **decidable**, **generally undecidable**, or **insufficient information to classify**:

1. Is an integer \(n\) prime?
2. Does a finite graph have a path between two vertices?
3. Does an arbitrary program halt on an arbitrary input?
4. Is a test suite "good enough"?
5. Is a propositional logic formula with 40 variables satisfiable?

**Suggested answers:**

1. Decidable: trial division up to \(\sqrt n\) is a halting algorithm, albeit suboptimal.
2. Decidable: BFS/DFS on a finite graph.
3. Undecidable **in the general case**: this is HALT.
4. Insufficient information: "good enough" must be defined as a concrete checking criterion.
5. Decidable: one can test \(2^{40}\) assignments; the problem may be resource-heavy yet finite.

### Exercise 2 — One-Sided Recognition

A program tests every positive integer \(k\) sequentially to find \(k\) satisfying property \(P(k)\). If found, it halts and prints \(k\); if not found, it loops forever.

Is this program already a decider for "there exists \(k\) satisfying \(P(k)\)"?

**Suggested answer:** Not yet. If \(P(k)\) is checkable for each \(k\) and a solution exists, sequential search eventually finds it, so the algorithm **recognizes the Yes side**. If no solution exists, it may never halt. One cannot conclude the general statement is undecidable from this implementation alone; another algorithm might decide it depending on \(P\).

### Exercise 3 — Spotting Faulty Timeout Reasoning

Tool A simulates a program for 100,000 steps; if not halted, it returns `"NEVER_HALTS"`. Can this tool serve as an exact decider for HALT?

**Suggested answer:** No. A program might halt at step 100,001 or later. An appropriate status upon exhausting the budget is `"UNKNOWN"` or "no halt observed within 100,000 steps."

### Exercise 4 — Proving the Complement of HALT Is Unrecognizable

Suppose a recognizer exists for \(\overline{\mathrm{HALT}}\). Show how to combine it with a recognizer for HALT to decide HALT.

**Suggested answer:** Simulate both recognizers **interleaved** step by step on the same input. If the HALT recognizer accepts, return Yes; if the complement recognizer accepts, return No. One of the two must accept in finitely many steps because the input belongs to exactly one set. That yields a decider for HALT, contradicting the proved theorem.

### Exercise 5 — Direction of Reduction

You know problem \(A\) is undecidable and want to prove \(B\) is undecidable. Must you construct \(A\le_m B\) or \(B\le_m A\)?

**Answer:** Construct \(A\le_m B\): if a decider for \(B\) existed, we could **transform A's input into B** and use it to decide \(A\), leading to a contradiction. A reduction in the reverse direction is insufficient for the conclusion.

### Exercise 6 — Are Imperfect Code Analyzers Useful?

A tool warns "this loop **might** not terminate." Some flagged loops can actually be proven to terminate. Is the tool useless?

**Suggested answer:** No. The tool may use a **conservative** strategy to avoid missing real risks while accepting false positives. Evaluate the accuracy of the guarantee the tool states: "might," "definitely," "unknown," and "safe under which model" carry distinct meanings.

### Exercise 7 — Finite Domains and Decidability

A protocol model has 120 explicit states, finite transitions, and two states marked as errors. Can we decide whether an error state is reachable?

**Suggested answer:** Yes. Use BFS/DFS from the start state, marking at most 120 states, and check whether an error state is encountered. If the real implementation adds unbounded variables or unmodeled external behavior, this conclusion applies only to **the given finite model**.

### Exercise 8 — Distinguishing Correctness from Termination

An algorithm returns `"YES"` once it finds a path from \(s\) to \(t\), but if no path exists it keeps trying random walks forever. Is it a decider for the path problem?

**Suggested answer:** No, because it fails to guarantee termination on No inputs. Nonetheless, path existence on finite graphs **remains decidable** via BFS/DFS. This shows decidability is a property of **the problem**, not identical to the behavior of one specific implementation.

## 17. Checklist Before Concluding Whether a Problem Is Solvable

When facing a new problem, check step by step:

1. **Specify inputs and outputs clearly.** Is it Yes/No, searching for a witness, or computing a value?
2. **Choose the model of computation.** Are we considering general programs or a bounded finite class?
3. **Define termination requirements.** Is an accurate answer required in finitely many steps for **every** valid input?
4. **Find a decider if possible.** Demonstrate both correctness and why the algorithm halts.
5. **If you only know how to verify Yes instances,** check whether it is a recognizer rather than a decider.
6. **If undecidability is suspected,** see if it can be proven via contradiction, diagonalization, or reduction from a known problem.
7. **Check reduction direction and computability of the transform.** Every input transformation must terminate and preserve the answer.
8. **Separate theoretical questions from execution cost.** A decidable problem may still be prohibitively expensive.
9. **When building practical tools,** clearly report Yes/No/Unknown, time limits, and assumptions.
10. **Re-evaluate scope.** A restricted version, such as a finite state graph, may be decidable even when the general version lacks a decider.

## 18. Summary

Computability studies what an algorithm can accomplish within an exact model. For decision problems, remember three core ideas:

- **Decidable:** an algorithm exists that **always halts** and returns accurate Yes/No for all valid inputs.
- **Recognizable:** an algorithm exists that eventually confirms valid Yes cases accurately, yet may **never halt** on No cases.
- **Undecidable:** no universal decider exists, regardless of how fast a computer is or how much memory it has in the idealized model under study.

The halting problem \(\mathrm{HALT}\) is **recognizable yet undecidable**. The proof uses a hypothetical halting predictor and a self-referential program that deliberately acts against the prediction. **Reductions** transfer undecidability from a known problem to another. Rice's theorem reveals broader limits on deciding non-trivial semantic properties of general programs.

In practice, engineers still build valuable tools by **restricting program classes**, **proving specific cases**, **setting analysis budgets**, **using "unknown" outcomes when appropriate**, and **exhaustively verifying finite models**. Whenever someone claims a program "is always right," "always halts," or "is impossible," ask: **"For which entire input class? Under which model? Is there a proof or only tests? And how is feasibility evaluated separately?"**
