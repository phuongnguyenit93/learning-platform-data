# Transition Systems and How to Describe a Computation

A program can be described by its source code, yet source code does not directly answer questions such as: **What situation is the computer in right now? What step can happen next? After how many steps does the program halt? Why is the final result correct?** A transition system is the mathematical model used to answer these questions.

For example, a counter going from 0 to 3 passes through states 0, 1, 2, 3; a network request moves through awaiting connection, exchanging data, and closing connection; a sorting program repeatedly transforms memory until the list is ordered. Very different phenomena can all be described using **states**, **transition rules**, and **execution traces**.

In the **Models of Computation** chapter of computer science fundamentals, this perspective connects computational thinking and logic to algorithms, data structures, complexity, abstract machines, and how programs run on operating systems, networks, and databases. The goal of this lesson is to understand a computation as a **rule-governed process of changing configurations**, rather than merely an arithmetic operation.

## 1. Computation as a State-Transformation Process

In ordinary mathematics, we can write the function:

\[
f(n)=1+2+\cdots+n=\frac{n(n+1)}2,\qquad n\in\mathbb N.
\]

The expression specifies the **input and result**, but it does not describe the steps a concrete program takes to compute the result. The same function can be computed using a loop, a direct formula, or divide-and-conquer. They may yield the same output while differing in step count, memory usage, and failure behavior.

One way to model a program is to break it down into:

- **State:** the information currently held that is needed to decide the next step.
- **Transition:** the rule determining how one state transforms into another.
- **Initial state:** the configuration at the start with the input data.
- **Terminal or accepting state:** the configuration used to determine whether computation is complete or input is accepted.
- **Execution trace:** the sequence of states or transition steps over the model's logical time.

Example of counting from 0 to 3:

~~~text
State:           0       1       2       3
                  \-----> \-----> \----->
Rule:            If x < 3, replace x with x + 1
Start:           x = 0
End:             x = 3
Trace:           0 -> 1 -> 2 -> 3
~~~

This is a **discrete** model: time is divided into logical steps, and each step does not necessarily take the same number of microseconds on a real machine. One step can represent an assignment, a machine instruction, a transaction, or a protocol event, depending on the abstraction level.

**A computation is not synonymous with a value:** the output is what we observe at the end; a *computational process* encompasses intermediate states, conditional branches, iteration steps, and the possibility of non-termination.

## 2. Formal Definition of a Transition System

A simple **unlabelled transition system** can be defined as a triple:

\[
\mathcal T=(S,I,\longrightarrow)
\]

where:

- \(S\) is the set of possible states.
- \(I\subseteq S\) is the set of initial states; in a computation with a fixed input, there is usually a single initial state.
- \(\longrightarrow\subseteq S\times S\) is the transition relation. The notation \(s\longrightarrow t\) means the system can transition from \(s\) to \(t\) in one step.

This definition does not require every state to have a next step, nor does it require a unique next step. If we want to describe the **action** causing a transition, we can use a labelled relation:

\[
\longrightarrow\ \subseteq S\times Act\times S,
\qquad s\xrightarrow{a}t,
\]

where \(a\in Act\) may be an assignment, sending a message, receiving data, or a user event. Some textbooks use a 4-tuple or 5-tuple adding observation labels and terminal states; different notations do not change the core idea.

### 2.1. Counter Model Example

Let:

\[
S=\{0,1,2,3\},\quad I=\{0\},
\]

and the transition relation:

\[
\longrightarrow=\{(0,1),(1,2),(2,3)\}.
\]

We have \(0\to1\to2\to3\). In this model, 3 has no next state.

A **terminal/dead-end state** is a state with no outgoing transitions. However, care is needed: not every state with no outgoing transitions represents "successful termination." A program can get stuck due to an error, or a system can fall into deadlock. If we need to distinguish successful completion, error termination, and getting stuck, we add **outcome labels** or a set of valid terminal states \(F\subseteq S\).

For example, we can define \(F=\{3\}\). Then 3 is marked as successful termination. A separate error state like ERROR can be a terminal state yet **not** belong to \(F\).

### 2.2. Multi-Step Relation and Reachability

The notation \(s\to^*t\) means there is a sequence of **zero or more** steps from \(s\) to \(t\); this is the **reflexive-transitive closure** of the transition relation. The notation \(s\to^+t\) is commonly used for **one or more** steps.

\[
s\to^*t
\iff
\exists k\geq0,\ s=s_0\to s_1\to\cdots\to s_k=t.
\]

When \(k=0\), every state reaches itself in zero steps. From the counter example:

- \(0\to^*0\), because zero steps are needed.
- \(0\to^*2\), because \(0\to1\to2\).
- \(0\to^*3\), because there are three steps.
- \(3\not\to^*0\), because there is no rule going backward.

**Reachability** is the question: "From an initial state, is there a sequence of transitions leading to a target state?" Reachability is fundamental to program analysis, bug finding, protocol state exploration, and system testing.

### 2.3. Finite vs. Infinite State Spaces

If \(S\) has finitely many elements, the system is called **finite-state**. The bounded 0–3 counter example is finite. If a state contains unbounded integers, a stack, or memory that can grow arbitrarily, the state set is typically **infinite**, even when the source code is only a few lines long.

A physical computer with finite memory has a finite—though huge—number of physical configurations. When studying algorithms, we often idealize integers and memory as unbounded for general analysis; in real deployment, RAM limits, overflow, and resource constraints must be considered.

## 3. What Must a Program's Configuration Contain?

We cannot fully describe a program using only a single variable's value if subsequent behavior also depends on the **instruction position**, **other variables**, or **inputs**.

A typical model uses a configuration:

\[
c=(pc,\sigma,\iota,\omega)
\]

where:

- \(pc\) (*program counter*) indicates the instruction position or control label about to execute.
- \(\sigma\) (*store/environment*) is a mapping from variable names or memory addresses to values.
- \(\iota\) describes the remaining input or fixed input data.
- \(\omega\) is the output produced so far; this can be omitted in purely computational problems.

If a component does not affect the behavior under observation, it can be omitted from the model. Conversely, **information that changes possible transitions must not be omitted**. For example, two states sharing \(x=5\) but having different \(pc\) values can lead to completely different next steps.

### 3.1. Distinguishing States and Events

- "Connected" is a state.
- "Receive ACK packet" is an event/action.
- "Waiting for query" is a state.
- "Receive query result" is an event.
- "Counter equals 4" is a state.
- "Increment counter by 1" is a state transition.

In a labelled transition system, events are recorded on **edges** rather than necessarily being part of vertices. If an event's contents matter later, its effect must be stored in the new state.

### 3.2. Concrete vs. Abstract State

The concrete state of a process may contain CPU registers, memory bytes, stack pointers, and file descriptor tables. However, to analyze the rule "cannot withdraw money when balance is insufficient," a simple model might only need:

\[
(\text{balance},\text{requestedAmount},\text{phase}).
\]

A high abstraction level reduces the number of cases to examine, though it may miss bugs caused by concurrency, write ordering, timeouts, or overflow. To verify a property, enough information must be retained to distinguish states affecting that property.

## 4. Step-by-Step Description of an Algorithm: Summing from 1 to n

Consider the computation:

\[
f(n)=\sum_{k=1}^{n}k,\quad n\in\mathbb N_0.
\]

A program might be:

~~~python
def sum_first_n(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")

    total = 0
    i = 1
    while i <= n:
        total += i
        i += 1
    return total
~~~

We will turn this code snippet into a **small-step** transition system, where each step represents a modeled control operation.

### 4.1. Choosing Configurations and Instruction Labels

For a fixed input \(n\geq0\), set:

\[
c=(pc,i,t,n),
\]

where \(t\) is the running total. The control labels are:

| Label | Meaning |
| --- | --- |
| L0 | Initialize \(i=1,t=0\) |
| L1 | Check condition \(i\leq n\) |
| L2 | Add \(i\) to total \(t\) |
| L3 | Increment \(i\) by 1 |
| L4 | Terminate and return \(t\) |

The initial state is \((L0,\bot,\bot,n)\), where \(\bot\) denotes an uninitialized value that **must not be read** before instruction L0. The successful terminal set consists of configurations with \(pc=L4\) reached by the program under the rules below.

### 4.2. Defining the Transition Rules

For \(n\geq0\):

\[
\begin{aligned}
(L0,\bot,\bot,n)&\to(L1,1,0,n),\\
(L1,i,t,n)&\to(L2,i,t,n)&&\text{when }i\leq n,\\
(L1,i,t,n)&\to(L4,i,t,n)&&\text{when }i>n,\\
(L2,i,t,n)&\to(L3,i,t+i,n),\\
(L3,i,t,n)&\to(L1,i+1,t,n).
\end{aligned}
\]

There is no rule leaving L4. In this model, state L1 picks **exactly one branch** because the conditions \(i\leq n\) and \(i>n\) are mutually exclusive. When \(n\) is fixed, each reachable state has at most one next step, so the computation is **deterministic**.

### 4.3. Execution Trace for n = 3

~~~text
(L0, -, -, 3)     start
    |
    v
(L1, 1, 0, 3)     check 1 <= 3: true
    |
    v
(L2, 1, 0, 3)     t <- t + i
    |
    v
(L3, 1, 1, 3)     i <- i + 1
    |
    v
(L1, 2, 1, 3)     check 2 <= 3: true
    |
    v
(L2, 2, 1, 3)
    |
    v
(L3, 2, 3, 3)
    |
    v
(L1, 3, 3, 3)     check 3 <= 3: true
    |
    v
(L2, 3, 3, 3)
    |
    v
(L3, 3, 6, 3)
    |
    v
(L1, 4, 6, 3)     check 4 <= 3: false
    |
    v
(L4, 4, 6, 3)     halt, return 6
~~~

The trace shows **how** 6 is computed, not merely that \(f(3)=6\). Each line is a configuration; each arrow applies a rule. The result is the value \(t=6\) in the terminal configuration.

If \(n=0\), the program initializes \(i=1,t=0\), checks \(1\leq0\) (false), and halts with 0. This is an **edge case** that must be preserved in the model, not just examples with \(n>0\).

### 4.4. Computation as an Input-to-Output Mapping

We can define a program's semantics by its final result:

\[
\llbracket P\rrbracket(n)=t
\quad\text{if}\quad
c_{\mathrm{init}}(n)\to^*c_{\mathrm{final}}
\text{ and } \operatorname{output}(c_{\mathrm{final}})=t.
\]

If a program runs forever or enters an error state with no valid result, the output mapping may be **undefined** on that input. Thus, a general program typically represents a **partial function**, unless we prove it terminates with a valid result across the entire specified input domain.

We must distinguish **which function a program computes** (final output) from **how the program computes it** (intermediate steps, resources, events). Two programs can produce the exact same result on every valid input while having very different internal transition systems.

## 5. Correctness of Computation: Invariants and Induction

An execution trace for \(n=3\) proves the program gives the right result **on that example**, not for all \(n\geq0\). Transition systems let us state and prove a proposition that holds at **every reachable state at a program point**.

### 5.1. Loop Invariant

Each time we reach label L1 of the summation program, we expect:

\[
\mathcal I(i,t,n):
\quad
1\leq i\leq n+1
\ \land\
t=\sum_{k=1}^{i-1}k
=\frac{(i-1)i}{2}.
\]

This is an **invariant at loop header L1**, not a condition that must hold at all labels. After L2, the sum has already added \(i\) while the index has not incremented yet; the formula above may not hold at label L3. Choosing the right **observation point** is essential when proving invariants.

Proof by induction on the number of returns to L1:

**Base case:** After initialization, the state is \((L1,1,0,n)\). We have \(1\leq1\leq n+1\) because \(n\geq0\), and \(t=0=\sum_{k=1}^{0}k\).

**Inductive step:** Suppose at L1 we have \(1\leq i\leq n\) and \(t=\sum_{k=1}^{i-1}k\). The program goes through L2 and L3 to return to L1 with:

\[
i'=i+1,\qquad
t'=t+i=\sum_{k=1}^{i}k.
\]

Since \(i\leq n\), it follows that \(i'\leq n+1\). Therefore \(\mathcal I(i',t',n)\) still holds.

**Upon termination:** At L1, if \(i>n\), combining the invariant \(i\leq n+1\) with integrality yields \(i=n+1\). Hence:

\[
t=\sum_{k=1}^{i-1}k
=\sum_{k=1}^{n}k
=\frac{n(n+1)}2.
\]

Thus, **if the program halts via the termination branch**, it produces the correct result. This is the **partial correctness** part.

### 5.2. Proving Termination

An invariant alone does not guarantee the loop will not run forever. To prove termination, we use a non-negative **ranking function / loop variant** that strictly decreases on every continuing iteration.

At L1, when \(i\leq n\), set:

\[
V(i)=n-i+1\in\mathbb N_{>0}.
\]

After one execution of the loop body, \(i'=i+1\), so:

\[
V(i')=n-(i+1)+1=V(i)-1.
\]

There cannot be an infinite strictly decreasing sequence of non-negative integers. Therefore, the loop must exit. Combining **partial correctness** with **termination** yields **total correctness** for all \(n\geq0\) in a non-overflowing integer model.

The runtime performs exactly \(n\) iterations; under a model where one addition and one comparison have constant cost, time is \(O(n)\) and auxiliary memory for \(i,t,n\) is \(O(1)\) *data cells*. If we analyze bit cost for arbitrary-precision integers, values grow to order \(n^2\), so storage and addition costs are no longer constant in the **number of bits**. In fixed-width integer environments, overflow can break the proof and requires input-bound checks.

### 5.3. Preconditions and Postconditions

We can summarize a correctness requirement using a Hoare triple:

\[
\{\,n\geq0\,\}\ P\ \{\,t=n(n+1)/2\,\}.
\]

By standard convention, a Hoare triple by itself expresses **partial correctness**: if the program starts in a state satisfying the precondition and terminates normally, the postcondition is guaranteed. To assert that it always terminates, an additional termination proof or a total-correctness logic convention is required.

If the input is \(n<0\), the Python program above raises an exception. We must describe that behavior with a separate condition; we must not extend the conclusion "returns \(n(n+1)/2\)" to inputs outside the specified domain.

## 6. Small-Step and Big-Step Semantics

In programming language theory, a program can be described at multiple levels of detail.

### 6.1. Small-Step Operational Semantics

Small-step semantics writes:

\[
\langle e,\sigma\rangle\to\langle e',\sigma'\rangle
\]

to express **a single computation step** from expression/command \(e\) and store \(\sigma\) to a new expression/command \(e'\) and store \(\sigma'\). This is the right foundation when tracking evaluation order, exceptions, side effects, or concurrency.

For example, with a simple arithmetic expression:

~~~text
(1 + 2) * 3
     |
     v
   3 * 3
     |
     v
      9
~~~

We are choosing arithmetic reduction rules. For an assignment command, a step can update the memory state:

\[
\langle x:=5,\sigma\rangle
\to
\langle skip,\sigma[x\mapsto5]\rangle.
\]

Here, \(skip\) means no operations remain in that command; \(\sigma[x\mapsto5]\) is a store identical to \(\sigma\) except variable \(x\)'s value is updated to 5. We are **idealizing** assignment as an atomic operation; in multithreaded environments or distributed memory, real operation atomicity must be re-examined.

### 6.2. Big-Step Semantics

Big-step semantics summarizes an expression/program evaluating all the way to its result:

\[
\langle e,\sigma\rangle\Downarrow v
\]

or, for a command that modifies memory:

\[
\langle c,\sigma\rangle\Downarrow\sigma'.
\]

It gives **the result after the entire process**, without listing each intermediate configuration. For the expression above, we can write:

\[
\langle(1+2)\times3,\sigma\rangle\Downarrow9.
\]

Big-step is concise and natural when studying final results of terminating programs. However, in basic big-step axiom systems, a non-terminating computation and a stuck computation both typically **lack a result derivation**; distinguishing them requires adding appropriate semantic rules. Small-step is more convenient for observing infinite traces, deadlocks, and interleavings among processes.

### 6.3. Two Descriptions That Do Not Contradict

For languages and rules defined compatibly, we can prove that the big-step result corresponds to the final value obtained from a valid terminating small-step trace. However, not every small-step and big-step model naturally agree if error handling, non-termination, output, or contention differ.

An orientation table:

| Perspective | Primary question | When useful |
| --- | --- | --- |
| **Mathematical function** \(f(n)\) | Which input gives which output? | Output specification |
| **Big-step** | What result does a completed program yield? | Expression evaluation, result proofs |
| **Small-step** | How does each step transform the configuration? | Traces, evaluation order, concurrency, errors |
| **Abstract machine** | Through which instructions are control and memory updated? | Comparing computation models, interpreter design |
| **Labelled transition system** | Which actions/events trigger transitions? | Protocols, asynchronous tasks, reactive systems |

## 7. Determinism, Nondeterminism, and Differences Among Traces

A transition system is called **deterministic** when every state has at most one next state under the transition relation (for the chosen unlabelled model). It is **nondeterministic** if multiple distinct transitions can occur from one state.

Example:

~~~text
         +----> A ----> C
         |
START --+
         |
         +----> B ----> C
~~~

From START there are two choices, so there are at least two distinct traces. This does not necessarily mean the program is "random." **Nondeterminism** is a way to represent multiple possibilities or factors left unspecified by the model: the scheduling order of two threads, which network event arrives first or second, or abstract choices in an algorithm.

### 7.1. Existential vs. Universal Reachability

Two different questions:

- **Does there exist a trace** reaching an error state? This is finding a counterexample to safety.
- **Do all traces** terminate successfully? This is a much stronger requirement.

A nondeterministic system can have **both a succeeding trace and a failing trace** at the same time. If testing exercises only one succeeding trace, we have not proven safety for all possibilities.

### 7.2. Concurrent Shared-Variable Update Example

Two threads A and B both increment a shared variable \(x\) by one, but the operation is split into **read**, **add in local variable**, and **write**:

~~~text
Initially: x = 0

Thread A: read x into a; a = a + 1; write a to x
Thread B: read x into b; b = b + 1; write b to x
~~~

A safe schedule:

~~~text
A reads x=0 -> a=0
A adds -> a=1
A writes x=1
B reads x=1 -> b=1
B adds -> b=2
B writes x=2
Result: x=2
~~~

A lost-update schedule:

~~~text
A reads x=0 -> a=0
B reads x=0 -> b=0
A adds -> a=1
B adds -> b=1
A writes x=1
B writes x=1
Result: x=1
~~~

If the system state is \((pc_A,pc_B,x,a,b)\), each step chooses to advance one operation of A or B. The transition system has multiple possibilities because the **scheduler** can pick different threads. This example illustrates a **lost update** bug when the three operations are not executed atomically together.

One fix is using an atomic update mechanism or appropriate synchronization (such as a mutex lock or a DB transaction with concurrency control). When the specification requires "after two increments, \(x=2\)," the model must consider **all permitted schedules**, not only favorable schedules.

### 7.3. External Events and Branching

For a network service, the WAITING state may receive a response, receive an error message, or time out:

~~~text
                  receive success
 WAITING ----------------------------> DONE
    |
    | timeout
    v
  RETRY
    |
    | retries exhausted
    v
  FAILED
~~~

If the state also stores retry count and request ID, we can describe transition rules more precisely. We must distinguish a **timeout** from a **guaranteed failed transaction**: the server may have already processed the request before the response was lost. A complete model may need server-side state and an idempotency mechanism to avoid performing the operation twice.

## 8. Finite Automata: Transition Systems Reading Input Symbols

A **deterministic finite automaton (DFA)** is an important example of a labelled transition system. It is commonly defined by:

\[
M=(Q,\Sigma,\delta,q_0,F),
\]

where:

- \(Q\) is a finite set of states.
- \(\Sigma\) is a finite input alphabet.
- \(\delta:Q\times\Sigma\to Q\) is the transition function.
- \(q_0\in Q\) is the start state.
- \(F\subseteq Q\) is the set of accepting states.

A DFA reads an input sequence of symbols; for each symbol, it uses \(\delta\) to transition states. **A DFA accepts a string when, after consuming all input, the current state belongs to \(F\).**

### 8.1. Example: Checking an Even Number of 1 Bits

Consider inputs consisting only of characters 0 and 1. Create two states:

- \(E\): an **even** number of 1 bits has been read.
- \(O\): an **odd** number of 1 bits has been read.

Initially no symbols have been read, so the number of 1 bits is 0 (even), hence \(q_0=E\). The accepting state set is \(F=\{E\}\).

| Current state | Read 0 | Read 1 |
| --- | --- | --- |
| \(E\) | \(E\) | \(O\) |
| \(O\) | \(O\) | \(E\) |

~~~text
       read 1               read 1
   E  ------->  O  ----------------> E
   ^             ^
   | read 0      | read 0
   +-- loop E    +-- loop O

E: even, start and accepting
O: odd, non-accepting
~~~

For the string 1011:

~~~text
Input:         1       0       1       1
State:     E -> O  ->  O  ->  E  ->  O
Result: O is not in F => reject
~~~

For the string 1010, we go \(E\to O\to O\to E\to E\): accept because there are two 1 bits. **An accepting state is not a terminal state**: \(E\) still has outgoing transitions when symbols remain to be read. Acceptance also depends on **having reached the end of input**, so if we want to use an unlabelled transition system to fully describe reading, the configuration must at least include \((q,\text{remaining input})\) or the reading position.

### 8.2. What Can and Cannot a DFA Express?

A DFA has a finite number of states and no unbounded memory such as a stack. It is suitable for finite-state string pattern matching, keywords, simple protocols, and some lexical analyzers. However, a DFA cannot recognize the language:

\[
L=\{0^n1^n\mid n\geq0\}
\]

when \(n\) is unbounded, because it must remember the count of 0s read in order to verify the exact count of 1s. A **pushdown automaton** with a stack is more appropriate for this kind of nested counting. The limit of the model comes from the **allowed memory structure**, not merely from how states are drawn.

That a DFA uses finite states does not mean every transition system is a DFA: a transition system is a broader concept that may include integer data, memory, unlabelled transitions, or multiple concurrent components.

## 9. Different Models of Computation and Expressive Power

Transition systems serve as a **descriptive framework**: choosing different state structures and transition rules yields various models of computation with differing capabilities.

| Model | What does the state contain? | Used to study what? |
| --- | --- | --- |
| **DFA** | Finite control state, reading symbol by symbol | Regular language recognition, pattern matching |
| **Pushdown automaton (PDA)** | Control state and a stack | Nested syntax, context-free languages |
| **Turing machine** | Control state, tape memory, read/write head position | General computability and limits of what is computable |
| **Register machine** | Program counter and registers | Describing algorithms via instructions and abstract memory |
| **Program semantics** | Current command, variables, heap, call stack | Execution and program verification |
| **Protocol labelled transition system** | Communication state and send/receive events | Interaction sequences, timeouts, safety conditions |
| **Product system of multiple processes** | Product of individual states, shared memory, and channels | Concurrency, deadlock, race conditions |

One model is not automatically "better" than another for every purpose. A DFA is appropriate and easy to check when only regular string recognition is needed; a Turing machine can model general computation, but analyzing its properties is often harder.

### 9.1. How Is a Turing Machine a Transition System?

A single-tape Turing machine (in basic form) has:

- A finite set of control states \(Q\).
- A tape alphabet \(\Gamma\), including a blank symbol.
- A tape assumed to be extendable without bound.
- One read/write head that can move left or right.
- Transition rules depending on the control state and the symbol being read.

A configuration can be described by:

\[
c=(q,\text{tape contents},\text{head position}).
\]

A transition step modifies the symbol at the current cell, moves the read/write head, and updates the control state. Data resides not just in finitely many control states, but also on the **tape**; hence the set of configurations can be infinite.

Conceptual rule example:

~~~text
If in state q0 and reading bit 0:
    write bit 1 to the current cell
    move head right
    transition to q1
~~~

Turing machines are well suited for discussing **computable functions**, equivalence among general models of computation, and problems that cannot be solved by an always-correct, always-halting algorithm.

### 9.2. Not Every Question About Traces Is Decidable

The **halting problem** asks: given an arbitrary program and input, does the program halt? For a general model of computation such as Turing machines, there is no algorithm that decides the right answer for **all** program–input pairs. This is a mathematical limit, not because current computers are not fast enough.

That does not mean we cannot prove termination for **a specific program**. The invariant and ranking function in Section 5 prove that the summation loop always halts on \(n\geq0\). The limit lies in the **impossibility of a universal tool that decides completely for all arbitrary programs**.

### 9.3. Models with the Same Output Still Differ in Cost

In computability studies, idealized unbounded memory is often allowed and each abstract machine instruction step is given uniform cost. In practice, operating on a huge integer does not cost the same as adding two 32-bit integers; reading from cache also differs from reading from disk or over a network.

Thus, when comparing complexity one must state the **cost model**: does each addition have fixed cost or cost proportional to bit length? Is memory random-access or sequential? Are there multiple processors or one? Transition systems describe *the exact steps*; a cost model adds information about *how much each step costs*.

## 10. Properties to Verify on Transition Systems

A transition system can be used not only for simulation, but also to **state and check requirements**. Two major categories are **safety** and **liveness**.

### 10.1. Safety: "Nothing Bad Happens"

Safety states that no finite trace prefix can appear proving the system violated a rule. Examples:

- No two tasks hold an exclusive lock at the same time.
- Inventory is non-negative.
- No payout is issued to an unverified user.
- No transition goes directly from CANCELLED back to CONFIRMED if prohibited by rule.

If we let \(Bad\subseteq S\) be the set of error states, a simple requirement is:

\[
\forall s_0\in I,\quad
\neg\exists b\in Bad:\ s_0\to^*b.
\]

That means **no bad state is reachable from an initial state**. To refute the requirement, one only needs to find a single trace from an initial state to an error state. This is a **counterexample** that developers can reproduce and fix.

In Linear Temporal Logic (LTL), if proposition \(bad\) marks error states, the corresponding requirement can be written \(G\neg bad\), meaning "at every point along the trace, bad does not occur," with well-defined conventions for extending or handling finite traces.

### 10.2. Liveness: "Something Good Eventually Happens"

**Liveness** states that the system does not indefinitely postpone a required event. Example:

> For every request accepted for processing, a response or an error notification must eventually be produced.

In LTL, the idea can be expressed as:

\[
G(\text{requestAccepted}\Rightarrow F\,\text{response})
\]

where \(G\) means "always" and \(F\) means "eventually." This is an **idealized requirement**: if the network can drop packets forever, a process can be paused indefinitely, or the sender stops operating, the system cannot guarantee a response without additional assumptions.

Scheduler or environment **fairness** must be specified if we want to deduce from "a step is always enabled" that "that step is eventually taken." Without fairness assumptions, a nondeterministic model could always favor one task and starve another.

### 10.3. Deadlock, Livelock, and Starvation

Three distinct phenomena:

- **Deadlock:** Processes wait on each other's conditions or resources and cannot make progress. In a model, the joint state may have no valid transitions even though tasks are unfinished.
- **Livelock:** The system keeps transitioning states continuously without getting closer to its goal; for instance, two tasks continually yield to each other without completing any work.
- **Starvation:** A task may keep waiting indefinitely because other tasks are always given priority, even though the overall system makes progress.

A state with no outgoing edges is not necessarily deadlock: it might be the valid **DONE** state. One must clearly specify the terminal state set and progress conditions to distinguish "finished" from "stuck."

### 10.4. Termination and Success Are Not the Same

A program can halt in an ERROR state; another program can run forever without encountering data errors; another program can be non-terminating yet continually serve requests as a service. Therefore, the question "does the system halt?" depends on **the kind of system**:

- For an algorithm computing a result, halting with the right result is usually the goal.
- For a network server, remaining in a serving state indefinitely is normal; a more reasonable requirement is violating no safety property and handling every valid request according to policy.
- For a DB transaction, commit, rollback, or indeterminate outcomes upon connection loss must be defined to avoid false conclusions.

## 11. Finding a Trace to a State via Graph Traversal

For a **finite transition system with explicitly enumerated edges**, reachability can be solved using BFS or DFS. BFS also finds a shortest trace by **edge count** when every step has equal weight. This is a direct example of turning a semantic problem into a graph algorithm.

### 11.1. Task State Example

~~~text
NEW -> READY -> RUNNING -> DONE
             \     |
              \    v
               --> ERROR
RUNNING -> WAITING -> READY
~~~

The arrows are possible transitions. A task can fail while waiting or executing; a WAITING task can return to READY. If states consist only of phase names, this model **does not yet store run counts, resources, wait reasons, or task data**. It is an abstract model sufficient to analyze certain phase-transition possibilities, not yet enough to prove all operating system requirements.

### 11.2. Finding a Path to a Target State

~~~python
from collections import deque


def find_trace(
    edges: dict[str, list[str]],
    start: str,
    target: str,
) -> list[str] | None:
    queue = deque([start])
    previous: dict[str, str | None] = {start: None}

    while queue:
        state = queue.popleft()
        if state == target:
            trace = []
            while state is not None:
                trace.append(state)
                state = previous[state]
            return list(reversed(trace))

        for next_state in edges.get(state, []):
            if next_state not in previous:
                previous[next_state] = state
                queue.append(next_state)

    return None


edges = {
    "NEW": ["READY"],
    "READY": ["RUNNING", "ERROR"],
    "RUNNING": ["DONE", "WAITING", "ERROR"],
    "WAITING": ["READY"],
    "DONE": [],
    "ERROR": [],
}

trace = find_trace(edges, "NEW", "ERROR")
assert trace is not None
assert trace[0] == "NEW" and trace[-1] == "ERROR"
assert len(trace) == 3  # NEW -> READY -> ERROR.
~~~

The algorithm keeps a set of seen states to avoid looping endlessly on the cycle READY → RUNNING → WAITING → READY. With \(V\) states and \(E\) edges in a finite graph, BFS takes \(O(|V|+|E|)\) time and \(O(|V|)\) space for the queue and predecessor table (excluding input graph storage).

**Limitation:** If the state space is infinite or rule-generated, full traversal is infeasible. Finding a trace to ERROR proves a bug **within the model**. Finding no ERROR in a **fully explored finite graph** lets us conclude ERROR is unreachable in that graph; we must not immediately infer the real software is bug-free if the model omitted behaviors.

### 11.3. Generating Traces from Programs via Testing

One way to check a model is to log configurations at meaningful points in a program and compare them against allowed rules. For instance, logging the order state sequence **CREATED → PAID → SHIPPED**, and catching an invalid trace **CREATED → SHIPPED** if payment never occurred.

However, logs do not automatically reflect absolute execution order in distributed systems. Clocks across machines can drift, events can be written late, and messages can arrive out of order. When causal ordering must be checked, correlation IDs, sequence numbers, transaction IDs, or proper event-recording mechanisms may be needed.

## 12. State-Space Explosion and the Art of Abstraction

A model may be small in each individual component yet huge when combined:

- \(k\) components, each with 2 independent states ⇒ up to \(2^k\) combined configurations.
- One 32-bit variable has \(2^{32}\) possible values, even before considering the program counter.
- Two threads with many steps create many different **interleavings**.
- In-flight messages, queues, shared data, and timeouts can cause the configuration count to grow rapidly.

This phenomenon is called **state-space explosion**. It is not always possible to enumerate every state for direct verification.

### 12.1. Reducing Detail While Preserving Properties of Interest

If we need to verify "whether an account has permission," thousands of users can be abstracted into two classes: AUTHORIZED and UNAUTHORIZED. If we need to verify race conditions, enough detail must be kept to distinguish concurrent reads/writes, rather than collapsing all operations into an unwarranted atomic step.

Several common techniques:

- **Abstraction:** Group many concrete states into one abstract state based on the property under consideration.
- **Symmetry reduction:** Exploit similar components that can be swapped without changing the property.
- **Partial-order reduction:** Omit equivalent interleavings when operations are provably independent.
- **Bounded exploration:** Explore only up to a fixed step count, object count, or data limit; results hold only within the bound.
- **Symbolic model checking:** Represent sets of states and transitions with formulas or symbolic structures rather than enumerating individual configurations.

### 12.2. Avoiding Wrong Conclusions from Abstract Models

An **over-approximation** model may include behaviors that cannot actually occur in the concrete system. If we verify that *no error state* exists in a properly constructed over-approximation, the safety conclusion transfers to the real system under the appropriate abstraction relation. However, an error trace in that model might be a **spurious counterexample** requiring refinement.

Conversely, a model containing only **a subset of possible traces** (under-approximation) can uncover real bugs when traces are faithfully simulated, but finding no bugs in a restricted sample **does not prove the whole system is safe**.

Therefore, a model must not only be easy to understand; it must clearly document **what it retains and what it omits**, along with the relationship between conclusions drawn from the model and the system being modeled.

## 13. Connections to Operating Systems, Networks, and Databases

Transition systems are not merely theoretical tools. They help design the behavior of systems where a single isolated action cannot explain the full outcome.

### 13.1. Process Lifecycle and OS Scheduler

A simplified educational model of a process:

~~~text
          assign CPU
 READY -----------------> RUNNING
   ^                        |
   |                        | wait for I/O
   |                        v
   +----- I/O done ------ WAITING
   ^
   |
   +---------- RUNNING preempted from CPU

RUNNING -----------------> TERMINATED
          finished
~~~

Events like "CPU assigned," "time slice expired," "I/O requested," and "I/O completed" can be **edge labels**. In a real operating system, there are many more states and rules depending on the process/thread model and scheduling mechanism.

This model helps answer:

- Why can a process be **READY** yet not **RUNNING**?
- Does a process in **WAITING** continually burn CPU or wait for an event?
- Which rule moves a process from RUNNING back to READY?
- Can two processes be RUNNING at once? The answer depends on CPU core count and model abstraction level.

If we only store READY/RUNNING labels, we cannot deduce fairness or response time. Analyzing starvation requires adding information about priorities, the scheduler, wait times, or fairness rules.

### 13.2. Network Protocols as State Machines

A service can use a minimal communication model:

~~~text
DISCONNECTED --connect--> CONNECTING
CONNECTING   --success--> CONNECTED
CONNECTING   --timeout--> FAILED
CONNECTED    --close----> CLOSED
CONNECTED    --network-error--> FAILED
~~~

Here, **timeout failure is a specified transition** and need not make the system "nondeterministic." However, this compact model does not capture full TCP states or every retry policy. If we need to verify exactly-once message delivery, we must also represent message IDs, duplication possibility, buffers, sender, and receiver.

A joint state for both sides might be:

\[
(\text{clientState},\text{serverState},
\text{messagesInFlight},\text{retryCount}).
\]

If **messagesInFlight** is omitted, one might accidentally infer that a sent message is received immediately by the other side, whereas a network has latency, packet loss, and duplicate delivery. This shows how **choosing the configuration determines descriptive power**.

### 13.3. Database Transactions and Business Invariants

Suppose an ordering system allows an order to go from CREATED to CONFIRMED, and then to SHIPPED; or from CREATED to CANCELLED:

~~~text
 CREATED --valid payment--> CONFIRMED --shipped--> SHIPPED
    |
    +--------cancel order---------> CANCELLED
~~~

Safety requirements: **a cancelled order must never automatically transition to shipped**, and **an order may only be confirmed once payment has been verified according to business rules**.

Storing only the order's state variable is insufficient if rules also depend on payment, inventory, and concurrent transactions. Then the abstract state might be:

\[
s=(\text{orderPhase},\text{paymentStatus},
\text{stockAvailable},\text{version}).
\]

A confirmation transition rule might require a **guard**:

\[
\text{orderPhase}=\mathrm{CREATED}
\ \land\
\text{paymentStatus}=\mathrm{VERIFIED}
\ \land\
\text{stockAvailable}>0.
\]

If the guard holds, a consistent operation can update orderPhase and the corresponding stock count. In real deployment, one must clearly specify the **atomicity** level of updates, DB constraints, transactions, and how external services are handled (payment need not lie within the same DB transaction). Two concurrent requests can break a separate check-then-write, even if a single-process model looks correct.

### 13.4. From Models to Logs and Monitoring

We can attach an ID to each entity (order, session, task) and log important transitions along with data version, timestamp, and outcome. If a monitor detects an illegal transition, the system can alert for investigation.

However, a log missing events or recorded out of order can produce a trace that does not match actual execution. We must distinguish **theoretical traces**, **observed traces**, and **confirmed data history**. For distributed systems, causal ordering and log-source consistency are sometimes more important than sorting events by timestamp.

## 14. Process for Building a Transition System for a New Problem

**Step 1 — State the goal.** Do we need to compute a result, recognize a string, orchestrate a task, or maintain a service? What are the inputs, outputs, or acceptance criteria?

**Step 2 — Define boundaries and assumptions.** Which actors belong to the system and which conditions belong to the environment? Are timing, concurrency, network faults, and overflow considered? Do not arbitrarily assume "every operation is atomic" if the problem does not allow it.

**Step 3 — Choose sufficiently informative states.** Write out the configuration and explain each component. If two configurations carry the same retained information yet require different behavior, the model may be missing a component.

**Step 4 — Set initial and outcome states.** Specify the input domain, initial state set, success states, error states, and how results are observed. Distinguish states with no outgoing transitions from accepting states.

**Step 5 — List transition rules and guards.** Each rule should specify: from which state, which condition permits the transition, which data changes, to which state, and any side effects. If labelled, clarify the corresponding event or command.

**Step 6 — Test small traces and edge cases.** Check empty input, zero values, retries, partial failures, error paths, and cycles. For computational programs, test inputs whose results can be calculated by hand.

**Step 7 — State properties to maintain.** Write invariants (safety), termination or liveness conditions, access-control rules, resource bounds, and expected outputs.

**Step 8 — Prove or explore.** Use induction and ranking functions for loops; BFS/DFS or model checking for finite systems; analyze nondeterminism, fairness, and unfavorable traces when concurrency exists.

**Step 9 — Map back to the real program.** Define which code or system operation corresponds to each theoretical step. Verify assumptions about atomicity, numeric types, durability, timeouts, and data mutations.

**Step 10 — Update the model when requirements change.** Add necessary events, error states, or data; re-verify invariants. A model suited to an earlier version may no longer hold when retries, caching, multiple processes, or new states are added.

## 15. Common Misconceptions

| Misconception | Why it is inaccurate | Correct understanding |
| --- | --- | --- |
| "State is just variable values" | Instruction position, input data, output, or memory can dictate the next step | State must hold enough information to determine transitions |
| "A transition always takes one unit of real time" | A step is a logical unit chosen by the model | Analyzing time requires a cost model or clock |
| "No outgoing edge means success" | It could be an error or deadlock | Distinguish valid terminal states from stuck states |
| "A nondeterministic system means the program uses random numbers" | Nondeterminism can model scheduling, environment, or abstraction | Multiple possible transitions do not equate to randomness |
| "One correct trace proves the program is correct" | Other inputs or schedules may fail | Must prove over the input domain and all relevant traces |
| "An invariant true at the loop header must hold after every line" | The invariant may only be maintained at point L1 | Specify observation points and prove preservation across one iteration |
| "Having an invariant means the program will halt" | An invariant does not rule out infinite loops | Additionally prove termination using a ranking function or progress argument |
| "A DFA accepts immediately upon entering an accepting state" | Remaining input symbols may change the state | For a DFA, decide only after reading the entire string |
| "Finding no bugs means bugs cannot exist" | Traversal might miss states, traces, or use a flawed model | State exploration scope and model fidelity clearly |
| "A stronger model is always better" | Complex models increase proof and testing cost | Choose an abstraction level just sufficient for the question being asked |

## 16. Exercises and Guided Solutions

### Exercise 1 — Describing a Countdown Computation

Let \(S=\{0,1,2,3\}\), initial state 3, rule \(x\to x-1\) when \(x>0\), and terminal state 0. Write the transition relation and the trace from the start.

**Answer:** The relation consists of \((3,2),(2,1),(1,0)\). The trace is \(3\to2\to1\to0\). There are three steps, ending at 0. Every state has at most one outgoing step, so the system is deterministic.

### Exercise 2 — Finding a Loop Invariant

A program starts with \(x=0\), \(y=10\), and loops while \(x<10\): increment \(x\) by 1 then decrement \(y\) by 1. Find an invariant at the loop header and prove termination.

**Hint:** \(x+y=10\) and \(0\leq x\leq10\). After one iteration, \(x'=x+1\), \(y'=y-1\), so the sum stays 10. The ranking function \(V=10-x\) is a non-negative integer that decreases by 1 after each iteration executing the loop body. The program halts when \(x=10,y=0\).

### Exercise 3 — Reachability and Safety

A system has edges:

~~~text
START -> READY
READY -> DONE
READY -> ERROR
DONE  -> (no outgoing edges)
ERROR -> (no outgoing edges)
~~~

Set \(I=\{START\}\), \(Bad=\{ERROR\}\). Does the system guarantee "never reaches ERROR"?

**Answer:** No. The trace \(START\to READY\to ERROR\) is a counterexample. The existence of the trace \(START\to READY\to DONE\) does not eliminate the possibility of reaching ERROR.

### Exercise 4 — Binary String Reading Model

Use the DFA in Section 8 to check the empty string, 111, and 1100.

**Answer:** The empty string is accepted because we start in \(E\) with 0 `1` bits read. String 111 has three `1` bits, so it ends in \(O\) and is rejected. String 1100 has two `1` bits, so it ends in \(E\) and is accepted. To determine the outcome, one must wait until **the entire string is read**.

### Exercise 5 — Finding an Interleaving Bug

Two independent threads both perform "read \(x\), add 1, write back." Initially \(x=5\). Give a schedule where the final value is 6 instead of 7.

**Hint:** A reads 5; B reads 5; A adds to get 6; B adds to get 6; A writes 6; B writes 6. Both threads "executed an increment," yet the result suffers a **lost update** due to missing atomicity. Locks, atomic operations, or appropriate transactions can be used.

### Exercise 6 — Designing an Order State Machine

Requirement: an order starts in CREATED; if payment is verified it goes to CONFIRMED; the user may cancel only before CONFIRMED; after shipping it goes to SHIPPED. Identify the states, transition labels, permitted terminal states, and at least two invariants to check.

**Suggested answer:** One can use states CREATED, CONFIRMED, SHIPPED, CANCELLED; transition CREATED → CONFIRMED requires condition paymentVerified; CREATED → CANCELLED upon valid cancellation request; CONFIRMED → SHIPPED upon shipping confirmation. Invariant 1: there is no path from CANCELLED to SHIPPED. Invariant 2: CONFIRMED cannot be reached via a valid transition unless paymentVerified is true. Verifying invariant 2 requires putting paymentVerified in the **state** or clearly defining the guard on the labelled transition; merely drawing four phase boxes is not enough.

### Exercise 7 — Distinguishing Big-Step and Small-Step

Given expression \((2+3)\times4\). Write a small-step trace following the rule of evaluating addition first, then state the big-step result.

**Answer:** Trace \((2+3)\times4 \to 5\times4 \to20\). Big-step writes \(\langle(2+3)\times4,\sigma\rangle\Downarrow20\), assuming standard integer addition and multiplication.

### Exercise 8 — Limits of Finite Exploration

A counting system starts at 0, with rule \(x\to x+1\) for all natural numbers. If we explore up to depth 100 steps without seeing an error state, can we assert an error never occurs?

**Answer:** No. The system has infinitely many states, and an error could appear only at \(x=101\) or larger. Bounded exploration provides evidence within the explored range. Proving an error never occurs requires an invariant argument or a verification technique capable of covering all relevant states.

## 17. Summary and Further Learning

A **transition system** describes a computation via components \(S\), \(I\), and relation \(\to\), optionally augmented with action labels and terminal states. A **configuration** tells where the program is and what data it holds; a **trace** shows which steps it went through; **reachability** and invariants help ask which states can or cannot occur.

At the program level, **small-step** describes intermediate transformations, whereas **big-step** summarizes the final result when computation completes. Proving **partial correctness** relies on invariants and postconditions; proving **termination** requires an additional progress argument. With multithreading and nondeterministic environments, **multiple traces** must be considered rather than a single favorable path.

From counters, loops, and DFAs to Turing machines, different models let us study computability and its limits. In practice, the same mindset is used to design process lifecycles, network protocols, and database transactions, forcing us to specify what is atomic, what can fail, which resources are bounded, and which properties must be guaranteed.

**Most important habit:** before asserting "the program is correct," ask **what the state consists of, which transitions are allowed, which traces can occur, and what evidence guarantees the result**. That is the bridge between mathematical logic, algorithms, and engineering reliable computer systems.
