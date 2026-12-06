# Objects, structures, relations, and transformations in mathematical models

In **Computer Science Mathematical Foundations**, we use mathematics to describe the data, states, and rules of a problem before designing an algorithm or program. A mathematical model is typically built from four components: the **objects** to consider, the **structures** that organize them, the **relations** that describe how they connect, and the **transformations** that describe how they change.

Mastering these four components helps us turn a real-world situation into clear notation, check assumptions, reason about correctness, and build a foundation for algorithm analysis. They also connect directly to the topics of logic, sets, relations, functions, proofs, and discrete mathematics in the curriculum.

## 1. Mathematical objects and domains

A **mathematical object** is an abstract entity that a model is concerned with. Depending on the problem, an object can be an integer, a character string, a user, a task, a graph vertex, a machine state, or another set. We do not need to keep every detail of the real world; we only keep the properties that affect the question being solved.

A **domain** is the set of valid values for a type of object. For example:

- \(\mathbb{N}\) can represent counts or durations measured in discrete units.
- \(\mathbb{Z}\) represents integers, including negative numbers, zero, and positive numbers.
- \(V\) can be the set of vertices in a graph.
- \(S\) can be the set of all valid states of a system.

Conventions for \(\mathbb{N}\) can vary across references: some include \(0\), while others start at \(1\). When a conclusion depends on this convention, it should be stated explicitly right in the model.

The notation \(x \in A\) indicates that \(x\) is an element of set \(A\). The notation \(A \subseteq B\) indicates that every element of \(A\) also belongs to \(B\). The Cartesian product \(A \times B\) is the set of ordered pairs \((a,b)\) with \(a \in A\) and \(b \in B\).

For example, if \(A=\{1,2\}\) and \(B=\{x,y\}\), then:

\[
A \times B = \{(1,x),(1,y),(2,x),(2,y)\}.
\]

The Cartesian product is the foundation for defining relations between domains. Order within a pair matters: saying \((a,b)\in R\) does not automatically mean \((b,a)\in R\).

### Properties and predicates

An object is often described by properties. In mathematical language, a property can be represented by a **predicate**, which is an expression that takes a true or false value.

For example, over the integer domain, the predicate \(Even(n)\) means "\(n\) is an even number" and can be defined as:

\[
Even(n) \iff \exists k \in \mathbb{Z}: n=2k.
\]

The predicate \(Positive(n)\) can be defined as \(n>0\). When modeling, it is necessary to specify the domain to which the variable belongs; the condition \(n>0\) has different meanings if \(n\) is an integer, a real number, or another ordered data type.

## 2. Mathematical structures

A **mathematical structure** organizes objects using specific relations, operations, or rules. The same set of elements can carry many different structures, depending on what we want to study.

For instance, the set \(\mathbb{Z}\) can be examined with the order relation \(\leq\), with the addition operation \(+\), or with both. A set of elements by itself does not specify these rules; a structure is determined by the additional components and the properties they must satisfy.

To present a model in this lesson, we use the general notation:

\[
\mathcal{M}=(\mathcal{D},\mathcal{R},\mathcal{F},\mathcal{A})
\]

Where:

- \(\mathcal{D}\) is the object domains.
- \(\mathcal{R}\) is the relations on or between those domains.
- \(\mathcal{F}\) is the functions and operations.
- \(\mathcal{A}\) is the axioms, conditions, and assumptions that the model must satisfy.

This is a convenient mnemonic for modeling, not a single mandatory notation template for all branches of mathematics. A specific model may not need all four components or may add constants, data types, and other rules.

### Example: algebraic structures

A binary operation on set \(A\) is a function of the form:

\[
* : A \times A \rightarrow A.
\]

Because the result still belongs to \(A\), the operation is **closed** on that set. Depending on the accompanying axioms, we obtain familiar algebraic structures:

| Structure | Components and key properties | Example |
|---|---|---|
| Semigroup | A set with a closed, associative operation | Character strings with concatenation |
| Monoid | A semigroup with an identity element | Character strings with concatenation and the empty string |
| Group | A monoid in which every element has an inverse | Integers with addition |

Associativity has the form \((a*b)*c=a*(b*c)\). An identity element \(e\) satisfies \(e*a=a*e=a\). The inverse of \(a\) is an element \(a^{-1}\) satisfying \(a*a^{-1}=a^{-1}*a=e\). For integers under addition, the identity element is \(0\) and the inverse of \(a\) is \(-a\).

These axioms allow reasoning about the operation without having to check each value individually. In programming, the associativity of string concatenation allows changing how concatenations are grouped without changing the result; closure ensures the result of an operation remains within the chosen domain type.

## 3. Relations between objects

A **binary relation** from set \(A\) to set \(B\) is a subset of the Cartesian product:

\[
R \subseteq A \times B.
\]

We write \(aRb\) or \((a,b)\in R\) when \(a\) has relation \(R\) with \(b\). If \(A=B\), the relation is called a relation on \(A\).

For example, let \(Student\) be the set of students and \(Course\) be the set of courses. The relation \(Enrolls\) can be defined as follows:

\[
Enrolls \subseteq Student \times Course.
\]

\((s,c)\in Enrolls\) means student \(s\) enrolls in course \(c\). A student can enroll in multiple courses and a course can have multiple students. Therefore, this is a many-to-many relation, not necessarily a function.

### Common properties of relations

For a relation \(R\) on set \(A\), we often check the following properties:

| Property | Definition |
|---|---|
| Reflexive | \(\forall a\in A,\ aRa\) |
| Irreflexive | \(\forall a\in A,\ \neg(aRa)\) |
| Symmetric | \(aRb\Rightarrow bRa\) for all \(a,b\in A\) |
| Antisymmetric | \(aRb\land bRa\Rightarrow a=b\) |
| Transitive | \(aRb\land bRc\Rightarrow aRc\) |

Two important kinds of relations are:

- **Equivalence relation** is reflexive, symmetric, and transitive. It partitions a set into equivalence classes; elements in the same class are considered equivalent according to the chosen criterion. For example, on integers, the relation "has the same remainder when divided by 3" is an equivalence relation.
- **Partial order relation** is reflexive, antisymmetric, and transitive. For example, the relation \(\subseteq\) on sets is a partial order. Not every pair of sets is comparable under the inclusion relation.

A strict order is usually described by an irreflexive and transitive relation. For example, \(<\) on integers is a strict order.

### Graphs are a way to represent relations

A directed graph can be defined as a pair:

\[
G=(V,E),\qquad E\subseteq V\times V,
\]

where \(V\) is the set of vertices and \(E\) is the set of directed edges. An edge \((u,v)\) denotes a link from \(u\) to \(v\). For an undirected graph, edges are usually treated as unordered pairs; if ordered pairs are used for storage, we need a convention to represent both directions.

For example, a task dependency graph can use an edge \((u,v)\) to say that task \(v\) can only start after \(u\) finishes. The direct edge relation does not necessarily have transitivity. However, the relation "there is a path from \(u\) to \(v\)" is the reachability relation; in a directed acyclic graph, reachability between distinct vertices forms a strict order.

## 4. Functions, operations, and transformations

A **function** from \(A\) to \(B\) is a rule assigning to each element \(a\in A\) exactly one value in \(B\):

\[
f:A\rightarrow B.
\]

\(A\) is the domain, \(B\) is the codomain, and the set of values actually produced is the image of the function:

\[
Im(f)=\{f(a)\mid a\in A\}\subseteq B.
\]

For a total function, every element in the domain must have a result. If only some inputs have a result, we are describing a **partial function**; for example, division \(a/b\) with integer inputs and output in \(\mathbb{Q}\) is undefined when \(b=0\). When working with programs, one must distinguish the case where a function has no valid result from the case where a function returns a special value such as `null` or `None`.

Three properties are commonly used to describe functions:

- **Injective:** two different inputs cannot give the same output. \(f(a_1)=f(a_2)\Rightarrow a_1=a_2\).
- **Surjective:** every element of the codomain is the image of at least one input. \(\forall b\in B,\ \exists a\in A:f(a)=b\).
- **Bijective:** both injective and surjective. In that case, the function has an inverse function \(f^{-1}:B\rightarrow A\).

One should not conclude a function is surjective just because it can produce many values; the entire declared codomain must be considered. For example, the function \(f:\mathbb{Z}\rightarrow\mathbb{Z}\) with \(f(n)=n+1\) is bijective, whereas the function \(g:\mathbb{Z}\rightarrow\mathbb{Z}\) with \(g(n)=n^2\) is neither injective nor surjective.

### Operations are functions with appropriately chosen domains and codomains

A binary operation \(*:A\times A\rightarrow A\) is a specific case of a function. Integer addition is the function \(+ : \mathbb{Z}\times\mathbb{Z}\rightarrow\mathbb{Z}\). Taking the first element of a pair can be the function \(first:A\times B\rightarrow A\).

A function can also transform an entire data structure. For example, a sorting function takes a list of numbers and returns a list containing the same elements in ascending order. If both the domain and codomain are the set of valid lists, this is a transformation on the list domain.

### Composition and the identity function

If \(f:A\rightarrow B\) and \(g:B\rightarrow C\), we can compose the two functions:

\[
(g\circ f):A\rightarrow C,\qquad (g\circ f)(a)=g(f(a)).
\]

The identity function on \(A\) is \(id_A:A\rightarrow A\) with \(id_A(a)=a\). It leaves every element unchanged and serves as the identity element for function composition when domain types match:

\[
f\circ id_A=f,\qquad id_B\circ f=f.
\]

Composition helps describe a multi-step process using small transformations. It also allows analyzing each step to prove the correctness of the entire process.

## 5. State models and state transition rules

In computer science, a system is often described by a **state space** \(S\). Each element \(s\in S\) represents a valid state of the system.

If each current state uniquely determines the next state, we can model the transition step using a function:

\[
T:S\rightarrow S.
\]

If from a state there are multiple valid next steps, a more suitable model is a state transition relation:

\[
\rightarrow\ \subseteq S\times S.
\]

The notation \(s\rightarrow s'\) means the system can transition from \(s\) to \(s'\). This is a natural way to describe systems with multiple choices, execution schedules, or nondeterministic behavior.

### Example: scheduling dependent tasks

Suppose there are four tasks \(V=\{A,B,C,D\}\) and dependencies:

\[
E=\{(A,B),(A,C),(B,D),(C,D)\}.
\]

The convention \((u,v)\in E\) means \(v\) needs \(u\) to finish first. Then `A` must finish before `B` and `C`; `D` requires both `B` and `C` to finish. We model the state by the set \(C\subseteq V\), where \(C\) contains the completed tasks.

The state transition relation is defined as:

\[
C\rightarrow C\cup\{v\}
\]

if \(v\notin C\) and all direct prerequisites of \(v\) belong to \(C\). For instance, from the empty state \(\varnothing\), only `A` can be completed. After `A` finishes, either `B` or `C` can be chosen. `D` only becomes valid after both `B` and `C` finish.

A code snippet illustrates how valid steps are generated:

```python
dependencies = {
    "A": set(),
    "B": {"A"},
    "C": {"A"},
    "D": {"B", "C"},
}

completed = set()

while len(completed) < len(dependencies):
    ready = sorted(
        task
        for task, prerequisites in dependencies.items()
        if task not in completed and prerequisites <= completed
    )

    if not ready:
        raise ValueError("Không còn công việc hợp lệ; có thể tồn tại chu trình")

    next_task = ready[0]  # Chính sách chọn để kết quả chạy có tính xác định
    completed.add(next_task)
    print(next_task)
```

Here, `dependencies` represents the dependency relation, `completed` is the current state, and the condition `prerequisites <= completed` checks prerequisites. Choosing the first element after sorting is a deterministic policy for illustration; the state transition relation model allows both `B` and `C` to be chosen after `A`.

We can state an **invariant** of the model: a task is only in \(C\) after all of its direct prerequisites are already in \(C\). To prove the invariant, check the initial state and prove that each transition step preserves the condition. If the dependency graph has no cycles, there always exists at least one uncompleted task whose prerequisites are all completed; therefore, execution can continue until all tasks are finished.

This example shows a real-world problem described using multiple mathematical components: the set of objects is the tasks, the graph forms the structure, edges are the dependency relation, the set of finished tasks is the state, and the state transition relation describes the execution process.

## 6. From real-world problems to mathematical models

When building a model, one can follow this sequence:

1. **Identify the question to answer.** Clearly state whether you need to check a condition, find a path, classify objects, or describe change.
2. **Choose objects and domains.** Determine which objects variables represent, which value types are allowed, and their scope.
3. **Declare the structure.** Choose a set, sequence, tree, graph, order, or algebraic structure matching how the data is organized.
4. **Define relations.** Explicitly state when a pair belongs to a relation; check needed properties such as symmetry, transitivity, or antisymmetry.
5. **Define functions and transformations.** Record the domain, codomain, validity conditions, and the meaning of results.
6. **State axioms and constraints.** Distinguish what is assumed from what needs to be proved. For example, "the graph has no cycles" is an input assumption if the system requires the user to provide a DAG; it is a conclusion to be proved if the algorithm's task is to check that property.
7. **Test the model.** Try edge cases, empty cases, duplicate data, invalid values, and counterexamples that could falsify assumptions.

A good model must be precise enough to reason with and simple enough to solve the question. Dropping a property that does not affect the question usually makes the model easier to understand. Dropping a constraint that determines the outcome can cause the model to yield wrong conclusions.

## 7. Misconceptions to avoid

| Misconception | How to distinguish |
|---|---|
| Equating objects with structure | The set of elements tells what we have; relations and operations tell how elements are organized and combined. |
| Treating every relation as a function | A relation can pair one element with multiple elements or with none; a total function must assign exactly one output to each input. |
| Confusing codomain with image | The codomain is declared in advance; the image consists only of values the function actually produces. |
| Thinking direct edges are always transitive | An edge \((u,v)\) and an edge \((v,w)\) do not necessarily imply a direct edge \((u,w)\). It is the reachability relation that considers concatenated paths. |
| Ignoring conditions of definition | Division by zero, accessing a nonexistent key, or invalid state transitions must be described explicitly. |
| Using examples in place of proof | Examples help check and explain; a few true cases do not prove a statement holds for all elements in the domain. |

## 8. Self-check

**Question 1.** Given \(A=\{1,2,3\}\) and relation \(R=\{(1,1),(2,2),(3,3),(1,2),(2,1)\}\). Is this relation reflexive? Is it symmetric? Is it transitive?

**Hint:** The relation has all three `(a,a)` pairs, so it is reflexive. The pair `(1,2)` goes together with `(2,1)`, so the part involving these two elements is symmetric; the remaining pairs also cause no violation, so the relation is symmetric. However, from `(2,1)` and `(1,2)` we need `(2,2)`, and that pair is already present; checking the remaining combinations also shows the relation is transitive. Therefore, this is an equivalence relation.

**Question 2.** For \(f:\mathbb{Z}\rightarrow\mathbb{Z}\), \(f(n)=2n\), is the function injective? Is it surjective?

**Hint:** If \(2n_1=2n_2\), then \(n_1=n_2\), so the function is injective. The function is not surjective on \(\mathbb{Z}\) because no odd integer is the image of an integer.

**Question 3.** In a dependency graph, if there are edges \((A,B)\) and \((B,C)\), must there be an edge \((A,C)\)?

**Hint:** No. The two edges indicate there is a dependency path from `A` through `B` to `C`; they do not automatically create a direct edge. The reachability relation can record that `C` depends indirectly on `A`.

**Question 4.** When should a system's transition step be described by a function, and when should a relation be used?

**Hint:** Use a function when each state has exactly one next state under the rule being considered. Use a relation when a state can have multiple transition choices or no valid transition step.

## 9. Connecting to upcoming topics

Objects and domains rely on set language. Predicates and axioms connect models with propositional logic and predicate logic. Equivalence relations, orders, and graphs form the foundation for many discrete mathematics problems. Functions and composition help describe algorithms as chains of transformations. State invariants are a tool for proving correctness; functions describing step counts or resource amounts by input size form the basis for analyzing algorithm growth.

When reading or designing an algorithm, try identifying: which domain the data belongs to, which structure organizes the data, which relation represents constraints, and which transformation produces the next state. Answering those four questions will help move from a natural description to a mathematical model that can be verified and proved.
