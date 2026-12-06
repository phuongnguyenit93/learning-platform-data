# Roadmap from reading notation to proving and modeling

Mathematics in computer science helps us accurately describe data, relationships between objects, algorithm behavior, and why a program works correctly. In the **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS** module, you will go from reading a simple expression to reasoning about correctness, analyzing growth rates, and modeling problems with mathematical structures.

This lesson is the learning map for the **Mathematical Foundations Map** chapter. The topics of logic, sets, relations, functions, proofs, induction, and discrete mathematics are arranged in dependency order: understand the language first, identify structures next, and only then use them for proving and modeling.

After completing the roadmap, you should be able to:

- Read notation and clearly identify variables, domains, conditions, and conclusions of a proposition.
- Turn verbal descriptions into suitable sets, relations, functions, or discrete structures.
- Choose proof methods, construct counterexamples, and use induction for appropriate propositions.
- Describe inputs, outputs, and constraints of a problem, and reason about solution correctness.
- Explain algorithm growth rates using asymptotic notation at a level appropriate to the computation model.

## Roadmap overview

```mermaid
flowchart TD
    A[Đọc ký hiệu và mệnh đề] --> B[Nhận diện tập hợp, quan hệ, hàm]
    B --> C[Chọn phương pháp chứng minh]
    C --> D[Quy nạp và lập luận về cấu trúc]
    D --> E[Mô hình hóa bài toán máy tính]
    E --> F[Kiểm tra tính đúng đắn và độ tăng trưởng]
    F --> G[Diễn giải kết quả và xem lại giả định]
```

These steps complement one another. For instance, to prove an algorithm processes every element in a dataset, one must first understand the dataset and input conditions; to prove a loop is always correct, we need to express the state as a proposition; to analyze cost, we must specify the input size and the operations being counted.

## 1. Reading mathematical language before computing

A mathematical expression is a rule-governed descriptive sentence. When encountering an expression, do not rush to calculate. Identify four factors: the object being spoken about, the domain to which the object belongs, the conditions that must be satisfied, and what is being asserted.

### Notations to recognize

| Notation | How to read | Common meaning |
|---|---|---|
| `x ∈ A` | x belongs to A | x is an element of set A |
| `A ⊆ B` | A is a subset of B | Every element of A also belongs to B |
| `A ∪ B` | A union B | Elements belonging to A or B or both |
| `A ∩ B` | A intersection B | Elements belonging to both A and B simultaneously |
| `∅` | empty set | The set with no elements |
| `A × B` | Cartesian product | The set of ordered pairs `(a, b)` |
| `∀x` | for all x | The proposition must hold for all objects in the domain under consideration |
| `∃x` | there exists x | There is at least one object making the proposition true |
| `P ⇒ Q` | P implies Q | If P is true then Q must be true |
| `P ⇔ Q` | P if and only if Q | P and Q imply each other |
| `f : A → B` | f from A to B | A function taking inputs in A and producing outputs in B |
| `|A|` | cardinality of A | The number of elements of A when A is finite |

Value domains are very important. The sentence `∀n, n + 1 > n` is only unambiguous when knowing which domain `n` belongs to and how comparison is understood. In basic examples, we usually write `∀n ∈ ℤ` or `∀n ∈ ℕ` explicitly to avoid ambiguity.

### Distinguishing condition and conclusion

Consider the proposition:

\[
\forall n \in \mathbb{Z},\quad n \text{ even} \Rightarrow n^2 \text{ even}.
\]

The condition is "n is even"; the conclusion is "n squared is even". The proposition does not assert the reverse direction merely via the symbol `⇒`. To assert two statements are equivalent, both directions must be proved and `⇔` must be used.

Quantifiers also cannot be swapped arbitrarily. The two sentences below have different meanings:

- `∀x ∈ A, ∃y ∈ B: R(x,y)`: for each x, a suitable y can be chosen; y is allowed to vary with x.
- `∃y ∈ B, ∀x ∈ A: R(x,y)`: there is one y chosen beforehand and shared, suitable for all x.

When reading a definition or problem prompt, circle the domain of each variable, underline quantifiers, and rewrite the sentence in your own words. This is a way to detect errors early caused by misunderstanding the scope of a proposition.

## 2. Identifying the mathematical structure of a problem

After understanding the wording, ask which objects the problem speaks about and how they relate to one another. Common basic structures include sets, relations, functions, sequences, and graphs.

### Sets: identifying what is under consideration

Sets group objects that share the same role in a model. For example, in a sales system, one can define:

\[
U = \{\text{users}\},\qquad O = \{\text{orders}\}.
\]

Union, intersection, difference, and complement operations help express filtering or grouping data. If `A` is the set of logged-in users and `B` is the set of users with orders, then `A ∩ B` is the group of users satisfying both conditions simultaneously.

### Relations: describing how objects are linked

A relation from A to B is a subset of the Cartesian product `A × B`. If `R ⊆ A × B`, a pair `(a,b) ∈ R` means a has relation R with b.

For example, the relation `places ⊆ U × O` represents users placing orders. One user can be related to many orders; one order in the model can be linked to one user. Properties such as reflexivity, symmetry, antisymmetry, and transitivity help classify relations. Equivalence relations partition a set into equivalence classes; order relations help represent ordering or dependencies.

### Functions: describing assigning outputs to inputs

A function `f : A → B` assigns to each input element in A exactly one output in B. One must distinguish:

- **Domain:** the inputs allowed to be passed into the function.
- **Codomain:** the declared set B where outputs reside.
- **Image/range:** the outputs that actually occur, a subset of B.

An injective function does not assign the same output to two different inputs; a surjective function reaches every element of the codomain; a bijective function is both injective and surjective. These concepts are useful when checking mappings between identifiers, records, states, or data domains.

### Sequences and graphs: representing order and connection structure

A sequence is an ordered list, often used to describe data by position or by time step. A graph consists of a set of vertices and a set of edges, used to model networks, paths, task dependencies, or links between entities. Directed graphs are suitable when relationships have direction, such as task A having to finish before task B.

A useful practical rule is to choose the simplest structure that still preserves the necessary information. If you only need to know whether an element belongs to a group, a set may suffice. If you need to record who connects to whom, use a relation or graph. If each input must yield one definite result, model with a function.

## 3. Turning propositions into a proof

A proof is a chain of reasoning showing that the conclusion must necessarily be true when the hypotheses are true. A concrete example or test run can help us form a conjecture, but by itself does not prove a proposition true for all inputs.

Before writing a proof, clarify:

1. **Hypotheses:** what is permitted to be used?
2. **Conclusion:** what exactly needs to be proved?
3. **Domain:** over which set do the variables range?
4. **Relevant definitions:** which concepts can be expanded into concrete conditions?

### Commonly used methods

- **Direct proof:** start from hypotheses, use definitions and known results to deduce the conclusion.
- **Proof by contrapositive:** to prove `P ⇒ Q`, prove the equivalent proposition `¬Q ⇒ ¬P`.
- **Proof by contradiction:** assume the conclusion is false and then deduce a contradiction with hypotheses or a known result.
- **Splitting into cases:** partition the domain under consideration into cases covering all possibilities, then prove each case.
- **Two-way proof:** to prove `P ⇔ Q`, prove `P ⇒ Q` and `Q ⇒ P` separately.
- **Counterexample:** to refute a proposition of the form "every x satisfies P(x)", simply find one x in the domain that makes P(x) false.

For example, to refute the sentence "every prime number is odd", the number 2 is a counterexample: 2 is prime yet not odd. A valid counterexample must satisfy the domain and hypotheses of the very proposition being tested.

Do not skip checking quantifiers. For a "there exists x" proposition, one satisfying object is enough to prove it. For a "for all x" proposition, there must be an argument applicable to the entire domain; testing a few values does not substitute for a proof.

## 4. Using induction to prove propositions over integers

Mathematical induction suits indexed propositions, usually propositions that need to be proved true for all integers from a starting point onward. The idea is to verify the starting point and prove that truth transfers from one step to the next.

For a proposition `P(n)`, basic induction has two parts:

1. **Base case:** prove `P(n₀)` is true at the starting value.
2. **Inductive step:** assume `P(k)` is true for an arbitrary k in the appropriate domain, then use that hypothesis to prove `P(k+1)`.

When both parts hold, we conclude `P(n)` is true for all `n ≥ n₀` in the integer domain under consideration. The inductive hypothesis may only be used for the deduction step; what needs to be proved at `k+1` must not be assumed to already hold.

### Example: sum of the first positive integers

We want to prove:

\[
1 + 2 + \cdots + n = \frac{n(n+1)}{2},\qquad n \geq 1.
\]

Let `P(n)` be the equality above.

**Base case:** for `n = 1`, the left-hand side equals 1 and the right-hand side equals `1(1+1)/2 = 1`. Therefore `P(1)` is true.

**Inductive step:** assume `P(k)` is true, that is:

\[
1 + 2 + \cdots + k = \frac{k(k+1)}{2}.
\]

When adding the number `k+1` to the sum, we have:

\[
\begin{aligned}
1 + 2 + \cdots + k + (k+1)
&= \frac{k(k+1)}{2} + (k+1) \\
&= \frac{(k+1)(k+2)}{2}.
\end{aligned}
\]

This is precisely the required formula at `n = k+1`, so `P(k+1)` is true. By the principle of induction, the formula holds for all `n ≥ 1`.

Strong induction is a variant allowing us to assume all propositions prior to step k are true in order to prove the next step. Structural induction applies to recursively constructed objects, such as syntax trees or binary trees. When learning a form of induction, clearly identify the structure being constructed and its base cases.

## 5. From mathematical structures to computer problem models

A mathematical model is a selective description: keeping the features that affect the question to solve and temporarily omitting irrelevant details. A good model must state assumptions clearly; if assumptions change, conclusions may change accordingly.

A model can be built in the following sequence:

1. **Identify the question:** what needs to be decided, computed, searched, or checked?
2. **Identify objects:** what kinds of elements does the data consist of? Use sets to state data domains.
3. **Identify links and transformations:** use relations to describe connections, and use functions to describe mappings or results.
4. **State constraints:** input validity conditions, size limits, uniqueness, or orderings to maintain.
5. **Define inputs and outputs:** explicitly write what the algorithm receives and what it must return.
6. **Choose a solution method and reason:** describe the algorithm, prove it meets the specification, then analyze cost by input size.

For example, for the problem of computing the sum `1 + 2 + ... + n`, the model can be described with input as an integer `n ≥ 1` and output as the function:

\[
S(n) = \sum_{i=1}^{n} i.
\]

We can implement it with a loop:

```text
sum = 0
for i = 1 to n:
    sum = sum + i
return sum
```

To argue the loop is correct, use an invariant: after processing the first `k` elements, `sum = 1 + 2 + ... + k`. Initially `k = 0`, the empty sum equals 0, so the invariant holds. Each iteration adds `k+1`, so the invariant continues to hold for the next step. When the loop ends at `k = n`, the returned value is the desired sum.

The loop performs a number of additions proportional to n, so time grows linearly `O(n)` in a model counting additions at constant cost. From the proved formula, we can also compute `n(n+1)/2` with a fixed number of arithmetic operations, commonly described as `O(1)` in a fixed-width integer model. For integers of arbitrary bit length, multiplication cost and result size also grow with n; in that case, a more detailed cost model is needed. Asymptotic notation is always tied to how input is measured and assumptions about operations.

This example shows three questions that must be answered separately yet are related: whether the algorithm answers correctly, why it is correct, and how required resources grow as input grows.

## 6. A learning cycle for each topic

For each new concept, follow the same cycle to turn reading definitions into usable skill:

| Step | Action to take | Sign of understanding |
|---|---|---|
| Read | Rewrite the definition in words and identify the domain | Do not confuse variables, quantifiers, or conditions |
| Recognize | Create examples and non-satisfying cases | Distinguish valid examples and counterexamples |
| Represent | Turn a small situation into notation or structures | Choose the right set, relation, or function |
| Reason | Write steps deducing the conclusion | Each step is justified from hypotheses, definitions, or prior results |
| Apply | Connect the model to data or algorithms | State assumptions, correctness, and cost quantities |

A reference study schedule can be divided into five stages:

- **Stage 1 – Language:** propositional logic, predicates, quantifiers, sets, and reading notation.
- **Stage 2 – Structures:** set operations, Cartesian products, relations, functions, sequences, and graphs.
- **Stage 3 – Proofs:** direct proof, contrapositive, contradiction, case analysis, and counterexamples.
- **Stage 4 – Induction:** basic induction, strong induction, structural induction, and loop invariants.
- **Stage 5 – Modeling:** representing problems, proving correctness, counting, and analyzing algorithm growth.

There is no need to memorize notation in isolation. Always tie each symbol to a practical question: which set is under consideration, which relation must be preserved, which function turns input into output, and which conditions guarantee a correct result.

## 7. Self-check before moving to the next topic

You are ready when you can answer the following questions on your own without relying on guessing notation:

1. In `∀x ∈ A, ∃y ∈ B: R(x,y)`, which variable is chosen depending on which variable? How does this sentence differ from `∃y ∈ B, ∀x ∈ A: R(x,y)`?
2. If you need to describe pairs of users and orders that are linked together, why is a relation `R ⊆ U × O` suitable?
3. To prove `P ⇔ Q`, which directions of reasoning must be completed?
4. Why is one true example not enough to prove a proposition with the quantifier "for all", whereas one counterexample is enough to refute it?
5. What are the two mandatory parts of an inductive proof, and where is the inductive hypothesis used?
6. When analyzing an algorithm as `O(n)`, what quantity must n represent and what assumptions are being made about operation cost?

**Synthesis exercise:** A system has a set of tasks `T` and a dependency relation `D ⊆ T × T`, where `(a,b) ∈ D` means b can only start after a finishes. Describe in words the meaning of a path in the dependency graph; state the condition for an execution schedule to have no dependency cycle; then propose a representation and an algorithm to check a valid execution order. When solving, clearly state the vertex set, directed edges, inputs, outputs, and data assumptions.

If you cannot answer a question yet, return to the exact knowledge layer that question requires: notation and quantifiers, mathematical data structures, proof methods, induction, or algorithmic models. The most important progress is being able to explain why a model and an argument fit, rather than just memorizing formula names.
