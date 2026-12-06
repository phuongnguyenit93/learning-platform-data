# What problems does mathematics solve in computer science?

Mathematics helps computer science answer core questions: how to represent data and the relationships between them, what conditions define a valid result, why an algorithm always produces the correct result, and how required resources grow as data gets larger. Therefore, mathematics in computer science is not only used for numerical calculation. It provides a language for modeling problems, tools for reasoning, and methods for evaluating solutions.

In mathematical foundations for computer science, ideas of logic, sets, relations, functions, proofs, induction, and discrete mathematics appear throughout. They help turn an everyday description into a model precise enough to design and analyze programs.

## 1. From real-world problems to mathematical models

Computers process data according to definite structures and rules. Before choosing a data structure or writing an algorithm, we need to answer three questions:

1. **Which objects are under consideration?** For example: users, orders, cities, tasks, or characters in a string.
2. **What relationships do the objects have?** For example: a user owns an order, one city connects to another city, or one task depends on another task.
3. **What do we need to find or prove?** For example: whether an element exists or not, whether a path exists or not, which ordering is valid, or whether the algorithm always returns the correct answer.

Mathematics provides ways to describe those components. Once the model is clear, we can choose how to store data, construct an algorithm, and analyze the limits of the solution.

## 2. Representing data and structures with sets, relations, and functions

### Sets: identifying the elements of interest

A set describes a group of objects that we treat as a single unit. If `U` is the set of all users and `A` is the set of active users, then `A ⊆ U` expresses that every element of `A` belongs to `U`.

Set operations express common operations in systems:

- `A ∪ B`: elements belonging to `A` or `B`, corresponding to merging two groups.
- `A ∩ B`: elements belonging to both `A` and `B` simultaneously, corresponding to finding the intersection.
- `A \ B`: elements belonging to `A` but not to `B`, corresponding to excluding a group.
- `x ∈ A`: checking whether an object belongs to a group.

For example, a system can determine which users are allowed to access a feature by taking the intersection between the group of active users and the group with the appropriate permissions. The set model makes clear exactly who is in the result.

### Relations: describing how objects are linked

A binary relation from set `A` to set `B` is a subset of the Cartesian product `A × B`. A pair `(a, b)` belonging to the relation means that `a` has a defined link with `b`.

For example, the relation `Prerequisite` can contain the pair `(Discrete Mathematics, Algorithm Analysis)` to represent that the first course is a prerequisite for the second course. A relation between cities can represent connecting roads; a relation between users and resources can represent ownership.

Several properties of relations help classify structures:

- **Reflexive:** every element is related to itself.
- **Symmetric:** if `a` is related to `b`, then `b` is also related to `a`.
- **Transitive:** if `a` is related to `b` and `b` is related to `c`, then `a` is related to `c`.

For instance, the relation "has the same normalized identifier" can be modeled as an equivalence relation if it is reflexive, symmetric, and transitive. The relation "comes before in order" usually has transitivity and asymmetry. Recognizing these properties helps choose an appropriate structure and avoid incorrect reasoning.

### Functions: describing rule-based transformations

A function `f: A → B` assigns to each input element in `A` exactly one output value in `B`. For example, the function `normalize` takes a string and returns a normalized version; a tax calculation function takes transaction information and returns the tax amount according to a rule.

Functions help clearly describe inputs, outputs, and how transformations are composed. If `f: A → B` and `g: B → C`, the composition `g ∘ f` takes an input in `A`, applies `f` first, and then applies `g` to produce a result in `C`. This idea appears in data processing pipelines, chains of transformation steps, and API design.

### Graphs: a structured relational model

A graph `G = (V, E)` consists of a set of vertices `V` and a set of edges `E`. Vertices represent objects; edges represent relationships between objects. Edges can be directed or undirected, weighted or unweighted.

For example, software build tasks can be represented as a directed graph: if task `A` must finish before `B`, we create the edge `A → B`.

```mermaid
flowchart LR
    A[Phân tích yêu cầu] --> B[Thiết kế]
    B --> C[Lập trình]
    B --> D[Chuẩn bị kiểm thử]
    C --> E[Tích hợp]
    D --> E
```

From this model, we can ask: whether there is a dependency cycle, which tasks can run in parallel, and which execution order satisfies all constraints. Those questions are the foundation of scheduling, network analysis, and graph traversal.

## 3. Logic: expressing conditions and rules

Propositional logic handles statements that have true or false values. The operations `¬` (negation), `∧` (and), `∨` (or), `→` (implication), and `↔` (if and only if) help express program rules precisely.

Suppose the requirement is: "If an order is paid, then the order must have a payment transaction." It can be described using predicates:

\[
\forall o\; (Paid(o) \rightarrow \exists t\; TransactionOf(t,o))
\]

Where `Paid(o)` means order `o` is paid and `TransactionOf(t,o)` means transaction `t` belongs to order `o`. The formula clearly expresses that the transaction condition applies to every paid order.

Predicate logic extends expressiveness with variables, predicates, and quantifiers:

- `∀x P(x)`: every `x` in the domain under consideration satisfies `P`.
- `∃x P(x)`: there exists at least one `x` that satisfies `P`.

These ideas appear in `if` conditions, Boolean expressions, database queries, access control checks, data constraints, and software specifications. When conditions are written clearly, the development team easily spots missed cases, such as confusing "every" with "there exists at least one".

## 4. Proofs: explaining why an algorithm is correct

A program running on a few examples is not enough to conclude that it is correct for all valid inputs. Mathematical proof helps establish a general conclusion based on hypotheses and verifiable reasoning.

One way to describe correctness is using **preconditions** and **postconditions**:

- A precondition states what must be true before the algorithm runs.
- A postcondition states what result must be true after the algorithm finishes.

For example, the binary search algorithm requires the precondition that the sequence is already sorted. The postcondition is returning the position of the element if the element exists, or reporting not found if it does not exist. If the input is not sorted, the correctness argument of binary search no longer applies.

### Mathematical induction and loops

Induction is often used to prove that a statement is true for all integers in a domain, or to prove that a property is maintained across loop iterations.

Consider the algorithm to compute the sum of integers from `1` to `n`:

```text
sum = 0
for i = 1 to n:
    sum = sum + i
return sum
```

We want to prove that the result equals `n(n + 1) / 2` for `n ≥ 0`.

1. **Base case:** when `n = 0`, the loop does not run, `sum = 0`; the formula also gives `0(0 + 1) / 2 = 0`.
2. **Inductive hypothesis:** assume the sum from `1` to `n` equals `n(n + 1) / 2`.
3. **Inductive step:** when adding the number `n + 1`, the new sum is

   \[
   \frac{n(n+1)}{2} + (n+1)
   = \frac{(n+1)(n+2)}{2}.
   \]

   This is precisely the formula to be proved for `n + 1`.

Therefore, the formula is true for all `n ≥ 0`. This argument also explains why the loop adding each number sequentially produces the desired result.

In program analysis, we also use a **loop invariant**: a statement that must be true before the loop and continue to be true after each iteration. To prove it, one must show that the invariant holds at the start, is preserved across one iteration, and when the loop terminates, the invariant is sufficient to imply the postcondition. A complete proof usually must consider both the correctness of the result and whether the algorithm terminates.

## 5. Complexity: estimating resources as data grows

A correct algorithm can still be impractical if it requires too much time or memory. Complexity analysis describes how the amount of resources grows with the input size, usually denoted by `n`.

Asymptotic notation such as `O(1)`, `O(log n)`, `O(n)`, and `O(n²)` helps compare growth rates without depending on a specific machine or a single time measurement. `O(g(n))` denotes an asymptotic upper bound in the mathematical sense; in practice, people often use it to describe the worst case, but it is necessary to state clearly which case is being analyzed.

| Growth rate | Common example | Intuitive meaning |
|---|---|---|
| `O(1)` | Accessing an array element by index | Number of operations does not grow with `n` in the standard access model |
| `O(log n)` | Binary search on a sorted sequence | Each step significantly narrows the search space |
| `O(n)` | Traversing the entire list once | Work grows proportionally with the number of elements |
| `O(n log n)` | Several efficient sorting algorithms | Grows faster than linear but slower than quadratic when `n` is large |
| `O(n²)` | Comparing every pair of elements | Number of pairs grows as the square of the input size |
| `O(2^n)` | Exploring all subsets of `n` elements | Search space grows very rapidly |

For example, the following loop examines all distinct pairs of indices in a list of `n` elements:

```text
for i = 0 to n - 1:
    for j = i + 1 to n - 1:
        compare(items[i], items[j])
```

The number of pairs examined is `n(n - 1) / 2`, so the number of comparisons has growth order `O(n²)`. When `n` doubles, the main amount of work increases approximately fourfold. This may be acceptable for small data but becomes a bottleneck when data is large.

Complexity does not directly tell how many seconds a program takes to run. Actual time also depends on hardware, language, implementation, input data, and hidden constants. Asymptotic analysis helps predict trends and compare designs as input size grows.

## 6. Counting, discrete structures, and other application domains

Many computer science problems have a very large space of choices. Combinatorics helps count the number of configurations, arrangements, or subsets without enumerating every case. For example, a set of `n` elements has `2^n` subsets; this result helps recognize why an algorithm that tries every subset can become too expensive.

Several other branches of mathematics also support specialized fields:

- **Number theory and modular arithmetic:** support cryptographic algorithms and operations on integers.
- **Probability:** models randomness, sampling, reliability, and expected performance of randomized algorithms.
- **Linear algebra:** represents and transforms vectors and matrices; is an important foundation in graphics, signal processing, and machine learning.
- **Calculus and statistics:** support optimization, continuous models, inference from data, and training many machine learning models.

Thus, discrete mathematics is a particularly important foundation for understanding data structures, logic, and algorithms, but computer science also uses many other branches of mathematics depending on the type of problem.

## 7. A workflow for using mathematics to solve a problem

When encountering a new requirement, one can go through the following steps:

1. **Identify objects and scope:** what does the data consist of, what are valid inputs, and what result must be returned.
2. **Build a model:** choose an appropriate set, relation, function, graph, sequence, or structure; state assumptions clearly.
3. **Express requirements with logic:** state conditions, constraints, and edge cases.
4. **Choose an algorithm:** based on the model structure and the goal to be achieved.
5. **Reason about correctness:** prove that the algorithm satisfies the postcondition and terminates for valid inputs.
6. **Analyze resources:** estimate time and memory according to input size.
7. **Test and measure:** check the actual implementation, especially on edge cases and expected data scale.

For example, for a delivery routing problem, we model locations as vertices and routes as weighted edges. Input conditions determine the starting point, destination, and allowed routes. The pathfinding algorithm produces a route; a proof needs to clarify that the route satisfies the optimality requirement under the stated assumptions; complexity analysis helps evaluate scalability when the number of locations and routes increases.

## 8. Proofs and testing complement each other

Mathematical proof answers the question of whether an algorithm is correct according to the model and hypotheses. Testing helps detect bugs in source code, data, configuration, and assumptions misunderstood during implementation. An algorithm proved correct can still be implemented incorrectly; conversely, passing many test cases does not by itself prove the algorithm is correct for all inputs.

Similarly, complexity describes growth trends under a computation model, while actual measurement shows performance on a specific environment. Combining modeling, proofs, analysis, and testing helps evaluate solutions from both theoretical and implementation perspectives.

## Conclusion

Mathematics helps computer science represent data and relations, describe conditions, prove correctness, count choice spaces, and analyze resource growth. Logic clarifies rules; sets, relations, functions, and graphs create models; proofs and induction establish correctness; complexity analysis evaluates scalability. Mastering these tools helps learners move from merely writing programs that run to building solutions with clear models, sound justification, and analyzable behavior.
