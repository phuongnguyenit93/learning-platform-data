# Undecidable problems lie beyond optimizing running time

## Undecidable problems lie beyond optimizing running time

When analyzing algorithms, we often ask whether a program can solve a problem in \(O(n^2)\), \(O(n\log n)\), or some resource bound. Yet before asking about running time, a more fundamental question must be answered: **does there exist an algorithm that always outputs the correct answer and terminates on every valid input?**

A decidable problem is a problem that has an algorithm that always halts and answers correctly for all inputs. If no such algorithm exists, the problem is undecidable. In that case, the issue cannot be solved by finding a faster algorithm: even if allowing unbounded running time while still requiring the algorithm to terminate on every input, a general algorithm still does not exist.

The Halting Problem is the classic example. It asks whether a program terminates when run on a given input. There is no general algorithm that accurately answers this question for all programs and all inputs. This result is not merely a time lower bound; it is a limit on computability.

This lesson belongs to the chapter **Reductions and Hardness** of the module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. The module studies correctness, time, and space of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also considers lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. Distinguishing decidability from complexity helps identify the right question to solve: whether a general algorithm exists, if so how many resources are needed, and if not what scope restrictions or approximate guarantees can be used.

After this lesson, learners can:

- Model a decision problem using a formal language.
- Distinguish a decider from a recognizer.
- Explain what decidable and undecidable mean.
- State the halting problem and understand why it is undecidable.
- Follow a diagonalization proof by assuming a decider exists and constructing a contradicting program.
- Distinguish undecidable problems from problems with very large running times.
- Understand recognizable, co-recognizable, and semi-decidable concepts.
- Use many-one reductions to prove undecidability.
- Set the right reduction direction when transferring undecidability from one problem to another.
- State the meaning of Rice's theorem and distinguish semantic properties from syntactic properties.
- Identify restricted versions that are decidable.
- Explain how restricting the input domain or using static analysis handles practical problems.
- State decidability conclusions before discussing time complexity.

## 1. Decision problems and formal languages

A decision problem only requires an answer belonging to one of two possibilities, usually called YES and NO. To describe it precisely, we encode each input as a finite string over a finite alphabet \(\Sigma\).

The set of strings with a YES answer is called the language of the problem:

\[
L\subseteq\Sigma^*
\]

For an input \(x\), the question is:

\[
x\in L\;?
\]

If \(x\in L\), the answer is YES. If \(x\notin L\), the answer is NO.

### 1.1. Examples of decision problems

Some examples:

- **Path:** in graph G and two vertices s, t, is there a path from s to t?
- **Evenness:** is integer n an even number?
- **SAT:** does a Boolean formula have an assignment making it true?
- **Vertex Cover:** does graph G have a vertex cover of size at most k?
- **Halting problem:** does program P terminate on input w?

Optimization problems can often be converted into a family of decision problems. For example, instead of asking how large the smallest vertex cover is, we ask whether there is a vertex cover of size at most k.

### 1.2. Why use languages?

Languages allow stating decidability independently of how the answer interface is displayed. An algorithm solving a decision problem corresponds to a string classification procedure:

- Accept if the string belongs to L.
- Reject if the string does not belong to L.

We can use Turing machines as the standard mathematical model to define general algorithms. Common computational models such as computers with finite memory at any moment, ordinary programs, or abstract machines are equivalent in computational power when they can simulate one another under appropriate conditions.

### 1.3. Input encodings must be finite and processable

A program, Turing machine, or graph must have an encoding into a finite string. The notation \(\langle M,w\rangle\) typically represents the encoding of machine M together with input w.

A problem definition must clarify:

- How inputs are represented.
- Which strings are considered valid encodings.
- The condition for the answer to be YES.
- Expected behavior on invalid inputs.

In proofs about the halting problem, we consider valid encodings of machines and inputs. One can adopt the convention that all invalid strings are rejected; this does not change the undecidability result of the problem on valid encodings.

## 2. What is a decider?

A decider for language L is a program or computing machine satisfying all three conditions:

1. Receives a finite input string x.
2. Terminates after finitely many steps on every valid input.
3. Answers YES if and only if \(x\in L\), and NO if and only if \(x\notin L\).

If such a decider exists, L is a decidable language. If none exists, L is undecidable.

### 2.1. Two independent requirements: correctness and guaranteed halting

A program may give the right answer every time it terminates yet still not be a decider if there is an input causing it to run forever.

For example, the following algorithm takes a program P and input w:

    simulate(P, w)
    if P halts:
        return YES

If P terminates, the algorithm returns YES. If P does not terminate, the simulator also runs forever. It does not return NO in that case. Therefore this is not yet a decider for the halting problem.

A decider must have a way to terminate even when the answer is NO. That is precisely the hard part of the halting problem.

### 2.2. Definition via Turing machines

A Turing machine decides L if:

- On every \(x\in L\), the machine halts in an accepting state.
- On every \(x\notin L\), the machine halts in a rejecting state.

The machine must not run infinitely on any input.

This can be described by an output function:

\[
D(x)=
\begin{cases}
1,&x\in L\\
0,&x\notin L
\end{cases}
\]

The crucial point is that D must compute this function and halt on every x.

### 2.3. Decidable examples

The problem of checking whether a non-negative integer is divisible by 3 is decidable. We read the number representation, compute the remainder modulo 3, and return YES or NO. The number of steps is finite because the input has finite length.

The problem of checking whether a finite graph has a path from s to t is also decidable. Traverse the graph using BFS or DFS; after each vertex is visited at most once, the algorithm terminates and answers accurately.

These two examples not only have correct algorithms; they also have a finite time bound in the input size.

## 3. Recognizers and semi-decidability

Not every useful program has to answer YES and NO by terminating. In computation theory, a recognizer for L has the behavior:

- If \(x\in L\), it must terminate and accept.
- If \(x\notin L\), it may reject or run forever.

A language with a recognizer is called recognizable, recursively enumerable (RE), or semi-decidable.

### 3.1. Why is it called semi-decidable?

For inputs belonging to L, the recognizer confirms YES after finitely many steps. For inputs not belonging to L, it may never produce an answer.

Hence, a recognizer can confirm membership in the language, yet cannot necessarily confirm non-membership.

### 3.2. Example with the halting problem

We can recognize the language:

\[
HALT_{TM}=
\{\langle M,w\rangle\mid
M\text{ halts on }w\}
\]

by simulating M on w:

    RECOGNIZE-HALT(M, w):
        simulate M on w
        if simulation halts:
            accept

If M halts, the recognizer observes that event and accepts. If M runs forever, the recognizer also runs forever.

Therefore HALT_TM is recognizable, even though it is undecidable.

### 3.3. Co-recognizable

A language L is called co-recognizable if its complement:

\[
\overline{L}=\Sigma^*\setminus L
\]

is recognizable.

A recognizer for the complement can confirm that x does not belong to L. If both L and its complement are recognizable, we can run the two recognizers interleaved:

- Run one step of the recognizer for L.
- Run one step of the recognizer for the complement.
- Continue alternating.

Because every x belongs to exactly one of the two sets, one of the two recognizers will eventually accept. We halt and answer accordingly. Therefore:

\[
\boxed{
L\text{ is decidable}
\iff
L\text{ and }\overline L
\text{ are both recognizable}
}
\]

This is an important characterization of decidable languages.

### 3.4. Distinguishing three types

| Language type | If x is in L | If x is not in L |
|---|---|---|
| Decidable | Halts and accepts | Halts and rejects |
| Recognizable | Halts and accepts | May reject or run forever |
| Co-recognizable | May reject or run forever | Halts and confirms non-membership in L |

A language that is both recognizable and co-recognizable is decidable.

## 4. The Halting Problem

The halting problem asks: given a program or Turing machine M and an input w, does M halt when run on w?

Corresponding language:

\[
HALT_{TM}=
\{\langle M,w\rangle:
M\text{ halts on }w\}
\]

This question looks natural and concrete. We can simulate M on w to observe it. Yet if M does not halt, simulation can run forever. There is no general time limit sufficient to conclude that M will never halt.

### 4.1. Some cases can be answered

YES can be answered for many inputs by simulation: if the program terminates after 100 steps, we know it halts.

NO can be answered for cases where we prove the program loops infinitely, such as a loop with an always-true condition and no exit statement.

Yet there is no general procedure that always finds the correct answer for every arbitrary program and every input.

### 4.2. Undecidable does not mean no case can be solved

Many specific programs can be analyzed and determined whether they halt. The undecidability result says there does not exist a single algorithm solving all cases accurately in the general model.

Some restricted classes of programs can have decidable halting problems. For example, if a program is a deterministic finite-state machine with finitely many states and no unbounded memory, we can detect state repetition and determine whether it halts.

## 5. Proof that the halting problem is undecidable

We prove by contradiction and a diagonalization argument. The idea is to assume there exists a program H capable of deciding halting of all programs, and then construct a program D that deliberately behaves opposite to the answer H gives when asked about itself.

### 5.1. Assume a decider H exists

Suppose there exists an algorithm H receiving the encoding of program M and input w:

\[
H(\langle M,w\rangle)=
\begin{cases}
YES,&M\text{ halts on }w\\
NO,&M\text{ does not halt on }w
\end{cases}
\]

Because H is assumed to be a decider, it must:

- Answer correctly.
- Terminate on every valid encoding pair \(\langle M,w\rangle\).

We will use H to construct program D.

### 5.2. Constructing program D

D takes the encoding of a program M as input. It calls H to ask whether M halts when run on M's own encoding.

    D(M):
        answer = H(M, M)

        if answer == YES:
            loop forever
        else:
            halt

That is:

- If H says M halts on M, D runs forever.
- If H says M does not halt on M, D terminates.

D is a valid program if H exists, because D only calls H and then performs one of two simple actions.

### 5.3. Running D on D's own encoding

Consider input \(\langle D\rangle\). There are two possibilities.

**Case 1: H answers YES.**

H says that D halts when run on \(\langle D\rangle\). Yet by the definition of D, when H answers YES, D runs forever.

Thus H answered wrong.

**Case 2: H answers NO.**

H says that D does not halt when run on \(\langle D\rangle\). Yet by the definition of D, when H answers NO, D terminates.

Thus H also answered wrong.

In both cases, H cannot be correct.

### 5.4. Conclusion

The assumption that H exists leads to a contradiction. Hence there is no general decider for the halting problem:

\[
\boxed{HALT_{TM}\text{ is undecidable}}
\]

The argument does not depend on whether H runs fast or slow. It rules out the existence of any always-halting and always-correct algorithm for the entire problem.

### 5.5. Diagonalization intuition

D is crafted to do the opposite of H's prediction on a self-referential input. If H predicts D halts, D does not halt; if H predicts D does not halt, D halts.

This is a form of diagonalization argument: constructing an object lying outside the consistent classification capability of the hypothesized classifier.

Self-reference is achieved via encoding programs as data. A computer can receive source code or a description of a program as input, so a program processing its own description is valid in the computational model.

## 6. Why does increasing running time not solve the halting problem?

For a decidable problem, we can study the running-time function \(T(n)\), upper bounds, lower bounds, and classes such as P or EXPTIME. Yet for an undecidable problem, the issue arises before one can set a finite time bound for a general decider.

### 6.1. Very large time still differs from undecidable

An algorithm can run for:

\[
2^n,\quad 2^{2^n},\quad n!
\]

steps and still be a decidable algorithm, as long as it terminates on every input with a finite bound per input.

Conversely, an algorithm may run infinitely on some inputs. If there is no general way to determine when it will terminate and when it will not, the problem may be undecidable.

One should not use the phrase “too slow” to describe an undecidable problem. Slowness is a resource issue; undecidability is the non-existence of a general algorithm meeting the requirement.

### 6.2. A finite time bound assumes a terminating algorithm exists

A claim such as “the problem has an algorithm running in \(O(2^n)\)” already implies the algorithm terminates on every input of size n.

If a problem is undecidable, there cannot be a general algorithm with such a time bound, no matter how large the bound is.

### 6.3. Cannot be solved by faster hardware

Speeding up the CPU, adding memory, running in parallel, or using GPUs can make an existing algorithm run faster. These improvements do not create a decider for an inherently undecidable problem.

This limit applies to every Turing-equivalent computational model under standard assumptions, not just a limitation of a specific programming language or machine type.

## 7. Reductions to prove undecidability

An undecidability proof usually starts from a problem already known to be undecidable, and transforms its input into an input of the problem under consideration.

A many-one reduction from language A to language B is a computable function \(f\) such that:

\[
\boxed{
x\in A\iff f(x)\in B
}
\]

Function f must be computed by an algorithm that always terminates. It turns every input of A into an input of B and preserves the YES/NO answer.

Notation:

\[
A\le_m B
\]

### 7.1. Important consequence

If \(A\le_m B\) and B is decidable, then A is also decidable:

1. Receive input x of A.
2. Compute y=f(x).
3. Run the decider of B on y.
4. Return that answer.

Therefore, taking the contrapositive:

\[
\boxed{
A\le_m B
\text{ and A is undecidable}
\implies
B\text{ is undecidable}
}
\]

This is the reduction direction to remember when proving target problem B is undecidable.

### 7.2. Reduction direction is very important

To prove B is hard or undecidable, we usually reduce a problem A already known to be hard to B:

\[
A\longrightarrow B
\]

If reducing the other way:

\[
B\longrightarrow A
\]

then A being undecidable does not automatically show B is undecidable. B could be easier than A.

Rule: **the problem already known to be hard must reduce into the problem to be proved hard**.

### 7.3. A reduction is not merely a similar example

A reduction must specify clearly:

- How input x of A is transformed into f(x).
- Whether f is computable and always terminates.
- Why x is YES if and only if f(x) is YES.
- If B has a decider, how to use it to decide A.

Merely saying two problems “look similar” or “are equally hard” is not a reduction proof.

## 8. Example reduction from the halting problem

Consider the problem:

\[
ACCEPT_{TM}=
\{\langle M,w\rangle:
M\text{ accepts }w\}
\]

We want to prove ACCEPT_TM is undecidable. We can reduce from HALT_TM.

### 8.1. Constructing a new machine

For a pair \(\langle M,w\rangle\), create a machine \(M'\) acting on any input z as follows:

    M'(z):
        simulate M on w

        if M halts:
            accept

If M halts on w, M' will accept z. If M does not halt on w, M' runs forever and does not accept z.

Choose a fixed string z0. Then:

\[
\langle M,w\rangle\in HALT_{TM}
\iff
\langle M',z_0\rangle\in ACCEPT_{TM}
\]

Creating the description M' from M and w is a finite, computable transformation.

### 8.2. Conclusion from the reduction

If ACCEPT_TM were decidable, we could:

1. Receive \(\langle M,w\rangle\).
2. Construct \(\langle M',z_0\rangle\).
3. Run the decider for ACCEPT_TM.
4. Use the answer to decide HALT_TM.

This contradicts HALT_TM being undecidable. Therefore ACCEPT_TM is undecidable.

### 8.3. Significance

We do not need to redo diagonalization for every new problem. Once we have one root undecidable problem, a reduction in the right direction transfers undecidability to other problems.

## 9. Rice's Theorem: many semantic properties of programs are undecidable

Rice's Theorem is a powerful result about the limits of program analysis.

Intuitive statement: every non-trivial property that depends only on the function computed by a program, rather than on how the program is written, is undecidable for general programs.

### 9.1. Semantic properties

A semantic property speaks about the behavior or computational meaning of a program, for example:

- Does the program terminate on all inputs?
- Does the program return 0 on at least one input?
- Is the language recognized by the machine empty?
- Do two programs compute the same function?
- Does the program accept a certain string?

Two programs can have very different source code yet compute the same function. A semantic property does not change if replacing a program with another program computing the same function.

### 9.2. Non-trivial properties

A property is non-trivial if:

- At least one program has that property.
- At least one program does not have that property.

For example, “the program computes the constant 0 function” is non-trivial: some programs satisfy it and some programs do not.

The property “every program has a finite encoding” is not a non-trivial property in the program class considered, because every valid program has a finite description.

### 9.3. Statement of Rice's theorem

Let P be a set of partial computable functions. If P is non-empty and does not contain all partial computable functions, then the problem of deciding whether an arbitrary Turing machine computes a function in P is undecidable.

Another phrasing: every non-trivial semantic property of functions computed by general programs is undecidable.

The theorem does not say every question about source code is undecidable. It speaks about non-trivial semantic properties of the computed function.

### 9.4. Application examples

| Question about a program | Question type | General result |
|---|---|---|
| Does the program compute the constant 0 function? | Semantic, non-trivial | Undecidable |
| Does the program compute the same function as program Q? | Semantic | Undecidable in general |
| Is the language recognized by the program empty? | Semantic | Undecidable |
| Does the program have exactly 12 states? | Syntactic/structural | Decidable by reading the encoding |
| Does the source code contain the string while? | Syntactic | Decidable by string search |

### 9.5. Why does Rice's theorem not apply to all syntactic properties?

A syntactic property can be determined simply by looking at the program's encoding, without running the program.

For example, counting the number of states in a Turing machine description is a finite calculation. Searching whether source code contains a specific function name is also an operation on strings.

Conversely, asking whether a program ever calls a function at runtime can be a semantic question, depending on definition. One cannot classify based solely on the property's name; one must determine whether it depends on syntax or on computational behavior.

## 10. Program problems that are commonly undecidable

Many familiar questions in software development have undecidable general versions.

### 10.1. Checking whether a program halts on all inputs

Question:

> Given program P, does P terminate on all valid inputs?

This is a non-trivial semantic property of programs. By Rice's theorem, there is no general decider.

### 10.2. Checking whether a program ever outputs a certain value

Example:

> Given P, is there any input causing P to print the string SUCCESS?

This is a question about execution behavior. In a general model, it can encode the acceptance problem or halting problem and is undecidable.

### 10.3. Program equivalence

Question:

> Do two programs P and Q produce the same behavior on all inputs?

For general programs, the semantic equivalence problem is undecidable. One program can simulate another, and determining whether all their behaviors match can encode the halting problem.

### 10.4. Bug analysis and program verification

Questions like “can the program ever access out-of-bounds of an array?”, “can deadlock occur?”, or “do all execution paths preserve an invariant?” can be undecidable if the language and execution model are sufficiently general.

This does not mean no specific case can be checked. Certain classes of programs, finite models, or bounded properties can be analyzed accurately.

## 11. Limits of static analysis and practical methods

If a general property is undecidable, an analysis tool cannot simultaneously always terminate, always be exact, and handle all programs in that class. Practical tools must choose a trade-off.

### 11.1. Conservative static analysis

A tool may report “a bug may occur” even when the actual program cannot enter an error state. This is a false positive.

Or a tool may only report a bug when it finds a concrete execution path, while missing some bugs. This is a false negative.

To guarantee not missing bugs, a tool may accept reporting some warnings that do not actually occur. To guarantee every warning is a real bug, a tool may miss some cases.

### 11.2. Restricting the language or model

A problem can be made decidable by restricting:

- Programming languages without arbitrary loops or unbounded recursion.
- Variable value domains of finite size.
- Bounded number of system states.
- Bounded function call depth.
- Bounded input length.
- Bounded number of simulation steps.

When the state space is finite, all states can be traversed or cycles detected. In return, the model may not fully describe real programs.

### 11.3. Bounded model checking

A practical approach is only searching for bugs in execution paths of length at most B steps. This finite problem is usually decidable by encoding transitions into SAT/SMT formulas or traversing states.

If no bug is found within B steps, we only conclude there is no bug within the checked range. One cannot deduce the program is bug-free at all lengths without an additional proof.

### 11.4. Testing

Testing runs the program on a set of inputs. It can find counterexamples, yet cannot prove correctness on all inputs if the input domain is infinite and lacks special structure.

Testing is a useful empirical method; it does not replace a general decider for an undecidable property.

### 11.5. Formal proofs

A formal proof can confirm a specific program satisfies a specification if we construct a proof and suitable deductive system. This result does not contradict undecidability theorems: the theorems say no general automatic algorithm solves all cases, not that humans or tools cannot verify specific cases that have proofs.

## 12. Restricted versions that are decidable

A generally undecidable problem can still have decidable restricted versions.

### 12.1. Step-bounded halting problem

Given M, w, and integer B, ask whether M halts in at most B steps on w?

We simulate M for at most B steps:

- If M halts within that range, return YES.
- Otherwise, return NO to the question “halts within B steps”.

The algorithm always terminates because B is finite.

Note: NO here only means not halting within B steps. It does not mean M will never halt.

### 12.2. Finite-state machines

For a machine with finitely many states and configurations, we can simulate step by step and record seen configurations. If the machine halts, it is detected; if a configuration repeats in a deterministic system, from then on the machine will loop forever and not halt.

Since the number of configurations is finite, the checking algorithm always terminates. This result does not apply directly to Turing machines with unbounded tape memory.

### 12.3. Finite input domain

If only needing to decide a program's behavior on a listed finite set of inputs, each input can be checked. Yet the conclusion applies only to that finite set.

### 12.4. Bounded depth or resources

If a program is bounded in steps, memory, or recursion depth, states can become finite and the checking problem can become decidable. One must distinguish a bound encoded by a small integer from a case with no general bound.

## 13. Decidability and complexity classes

Complexity classes usually classify decidable problems by the amount of resources needed. They do not include all describable problems.

### 13.1. P and NP lie inside decidable problems

P consists of languages decidable by a deterministic Turing machine in polynomial time in input length.

NP consists of languages where YES answers have certificates verifiable in polynomial time, equivalent to nondeterministic Turing machines running in polynomial time.

Every language in P or NP is decidable. An undecidable problem cannot belong to P or NP under these standard definitions.

### 13.2. Decidable yet not in P

A problem can be decidable yet require superpolynomial time, such as a finite brute-force algorithm with exponential time. It is still a problem with a general algorithm.

Therefore, three concepts must be distinguished:

- **Undecidable:** no general decider exists.
- **Decidable yet hard:** a decider exists, yet resources may grow very fast.
- **Efficiently decidable:** a decider exists with resource bounds considered feasible, such as polynomial time.

### 13.3. Not every language is decidable

There are uncountably many languages over a finite alphabet, yet only countably many finite programs. Thus there are many languages that cannot be decided by any program.

This counting argument shows the existence of undecidable languages. The halting problem gives a concrete, structured example with a clear diagonalization proof.

## 14. Undecidable differs from impossible to predict accurately in practice

Theoretical results must be interpreted carefully.

- An undecidable problem can have many easy cases.
- A practical tool can solve many cases thanks to input structure.
- A heuristic algorithm can make useful predictions without an absolute correctness guarantee.
- A bounded checker can find bugs within a finite range.
- An analyzer can output an “unknown” answer or a conservative warning.

What is ruled out is a single algorithm that always terminates and answers accurately for all cases of the general problem.

### 14.1. An “unknown” result is valid in practical tools

An analysis tool can return three states:

- Proved safe.
- Bug found.
- Insufficient information to conclude.

This design is not a decider for the original property if the third state occurs, yet can be very useful in development workflows.

### 14.2. Optimization within a restricted domain

If a system only runs programs belonging to a well-defined domain, we can exploit that restriction to build an exact analysis. For example, programs processing data of a fixed maximum size can be checked by enumerating states, even if that approach can consume many resources.

The restricted domain must be stated clearly and conclusions must not be extended beyond that domain.

## 15. Procedure for recognizing and proving a problem is undecidable

When facing a new question about computability, you can follow this procedure:

1. **Define the problem.** Specify the input, YES/NO output, and encoding.
2. **Identify the termination requirement.** Does the problem require an answer for every input?
3. **Find a benchmark problem.** Check whether you can start from HALT_TM, ACCEPT_TM, or a known undecidable problem.
4. **Choose a reduction.** Usually use a many-one reduction with a computable transformation function.
5. **Choose the right direction.** Reduce the problem already known to be undecidable into the problem to be proved.
6. **Construct the transformation.** From input x of A, construct f(x) of B.
7. **Prove both directions.** Prove \(x\in A\iff f(x)\in B\).
8. **Assume the target problem is decidable.** Combine the decider with f to construct a decider for A.
9. **Derive a contradiction.** Since A is undecidable, the assumption of a decider for B is false.
10. **State the exact scope.** The result applies to the described model and input class.
11. **Look for restricted versions.** If an application needs a tool, consider bounding steps, state space, or input structure.
12. **Only then analyze resources.** If the considered version is decidable, only then ask about required time and memory.

### 15.1. Reduction proof template

A proof can be presented following the template:

> We know problem A is undecidable. Suppose B is decidable. For each input x of A, construct via a computable transformation f(x) such that:
>
> \[
> x\in A\iff f(x)\in B.
> \]
>
> Then, the decision algorithm for B combined with computing f will decide A: on input x, compute f(x), run B's decider, and answer accordingly. This contradicts A being undecidable. Thus B is undecidable.

The points usually needing the most careful proof are that f is computable and the two-way equivalence.

## 16. Self-check exercises

### Exercise 1: Definition of a decider

A program answers correctly on every input on which it terminates, yet may run forever on some inputs. Is it a decider?

**Answer:**

No. A decider must terminate on every valid input and answer both YES and NO correctly.

### Exercise 2: Recognizer

What must a recognizer for L do when the input belongs to L?

**Answer:**

It must terminate and accept. For inputs not belonging to L, it may reject or run forever.

### Exercise 3: Complement

If L and the complement of L are both recognizable, what can we conclude?

**Answer:**

L is decidable. Interleave the two recognizers; one of the two will accept on every input.

### Exercise 4: Halting problem

What does the halting problem ask?

**Answer:**

Given program M and input w, determine whether M terminates when run on w.

### Exercise 5: Diagonalization proof

In the halting problem proof, what does program D do when H says D will halt on itself?

**Answer:**

D runs forever, i.e., does the opposite of H's prediction.

### Exercise 6: Remaining case

If H says D does not halt on itself, what does D do?

**Answer:**

D terminates. H again predicted wrong.

### Exercise 7: Undecidability

Why can the halting problem not be solved by giving the computer more time?

**Answer:**

Because no general decider exists that always terminates and is correct on all inputs. Increasing resources does not create such an algorithm.

### Exercise 8: Reduction direction

To prove B is undecidable from a problem A already known to be undecidable, which direction should be proved?

**Answer:**

Prove \(A\le_m B\), i.e., reduce A into B.

### Exercise 9: Consequence of reduction

If \(A\le_m B\) and B is decidable, what happens?

**Answer:**

We can compute the transformation and then use B's decider to decide A. Therefore A is also decidable.

### Exercise 10: Rice

What kind of properties does Rice's theorem apply to?

**Answer:**

Non-trivial semantic properties of partial computable functions computed by general programs.

### Exercise 11: Syntactic properties

Is the question “does the source code contain the keyword while?” ruled out by Rice's theorem?

**Answer:**

No. This is a syntactic property, decidable by reading and searching for the string in the source code.

### Exercise 12: Step limit

Is the question “does M halt within B steps?” decidable?

**Answer:**

Yes. Simulate at most B steps and answer. NO only means not halting within B steps, not never halting.

### Exercise 13: Finite machines

Why is the halting problem of a system with finitely many configurations decidable?

**Answer:**

We simulate and record configurations. If the machine halts, it is detected; if a configuration repeats in a deterministic system, the machine will loop forever. Since the number of configurations is finite, the checking process terminates.

### Exercise 14: Distinguishing hardness

Is a problem with an \(O(2^n)\) algorithm undecidable?

**Answer:**

No. If the algorithm terminates on all inputs within that bound, the problem is still decidable, even though it may be very time-consuming.

### Exercise 15: Static analysis

A tool reports “a bug may occur” even though that execution path cannot actually happen. What is that called?

**Answer:**

That is a false positive. Tools may use conservative analysis to avoid missing bugs.

### Exercise 16: Properly scoped conclusion

If a tool checks all inputs of length at most 20 and finds no bugs, can we conclude the program is safe on all inputs?

**Answer:**

No. The conclusion applies only to the checked domain, unless there is an additional proof for all lengths.

## 17. Conclusion on undecidable problems

Decidability is the question of whether there exists an algorithm that always terminates and answers correctly on all valid inputs. This is a foundational condition prior to analyzing time or space. An algorithm that runs very slowly yet always terminates still solves a decidable problem; an undecidable problem has no general decider, regardless of how long a time we allow.

The halting problem proves this limit by a diagonalization argument: assuming a decider H exists, construct program D doing the opposite of H's prediction when D receives its own encoding. The contradiction shows H cannot exist. The halting problem remains recognizable because we can simulate and accept when the program terminates, yet we cannot always confirm non-termination cases.

Many-one reductions transfer undecidability from a known problem to a target problem when the transformation is computable and preserves the answer. Rice's theorem shows that many non-trivial semantic questions about general programs are also undecidable. In practice, one can restrict the input domain, limit the number of steps, use conservative analysis, test, or prove for individual concrete programs. These approaches are useful yet do not turn the general problem into a decidable one.

Before optimizing an algorithm, determine whether the general problem is decidable. If yes, proceed to analyze complexity and resources. If no, clearly state the restrictions, choose a finite version, or choose an appropriate guarantee level for the application's requirements.
