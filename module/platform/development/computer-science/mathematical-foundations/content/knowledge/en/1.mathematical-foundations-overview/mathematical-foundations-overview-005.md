# Role of logic, sets, counting, and graphs

Computer science studies how to represent information, describe behavior, and solve problems using executable procedures. To do that accurately, we need a language rigorous enough to state what is true, which objects are under consideration, how many possibilities exist, and how objects relate to one another. Logic, set theory, counting, and graph theory provide four foundational tools for those questions.

These four tools often appear together. Logic expresses conditions and correctness. Sets define object domains and group elements by properties. Counting measures the size of the space of possibilities, thereby supporting algorithm analysis and combinatorial risk assessment. Graphs model relationships between objects, such as paths, dependencies, connections, and workflows. When combining them, we can turn a real-world situation into a mathematical model, analyze the model, and explain why a solution meets the requirements.

## Learning objectives

After this lesson, learners can:

- Explain the types of questions that logic, sets, counting, and graphs help answer in computer science.
- Express conditions using propositions, logical connectives, and quantifiers; read the meaning of implication and quantifier negation correctly.
- Describe data domains using sets, apply set operations, and distinguish elements from subsets.
- Choose an appropriate counting rule to compute the number of choices, number of configurations, or size of a search space.
- Model relationships using graphs, and identify paths, cycles, connectivity, and directed acyclic graphs.
- Combine all four tools to analyze a software problem, especially problems involving validity conditions and task dependencies.

## 1. Four foundational questions when modeling a problem

When receiving a problem, before thinking about data structures or algorithms, identify four questions:

| Question | Mathematical tool | Desired outcome |
|---|---|---|
| Which conditions are true, and when is a conclusion deduced? | Logic | Clear specifications, conditions, and sound reasoning |
| Which objects belong to the scope under consideration? | Sets | Data domains, object groups, and classification |
| How many cases or configurations need to be considered? | Counting | Search space size and growth estimation |
| How do objects depend on or connect to one another? | Graphs | Relationship models, paths, orderings, and network structures |

For example, a software build system has many components. We need to know which components exist in the project (sets), what conditions make a deployment valid (logic), which component must be built before which component (graphs), and how many valid build orders exist (counting). Each tool answers one part of the problem; no single tool completely replaces the others.

## 2. Logic: expressing conditions and reasoning

Formal logic studies how to determine the truth value of statements and how to deduce conclusions from hypotheses. In programming, logic appears in conditional expressions, loops, input validation, requirement specifications, invariants, and algorithm proofs.

### 2.1. Propositions and truth values

A **proposition** is a statement that can be determined to be either true or false. Examples:

- "The number 8 is even" is a true proposition.
- "The number 9 is divisible by 2" is a false proposition.
- "Please enter a password" is a request, not a proposition.
- "Variable `x` is greater than 5" only becomes a concrete proposition after the value of `x` is determined; before that, it can be viewed as a predicate containing a variable.

In basic propositional logic, we denote propositions by \(P, Q, R\) and consider two truth values: True and False. Logical connectives allow forming compound propositions.

| Connective | Notation | Meaning |
|---|---|---|
| Negation | \(\neg P\) | "Not P"; inverts the truth value of P |
| Conjunction | \(P \land Q\) | Both P and Q are true |
| Disjunction | \(P \lor Q\) | At least one of P, Q is true; this is inclusive "or" |
| Implication | \(P \rightarrow Q\) | If P is true then Q must be true |
| Equivalence | \(P \leftrightarrow Q\) | P and Q have the same truth value |

For implication, the only case that makes the proposition false is when P is true and Q is false. If P is false, the proposition \(P \rightarrow Q\) is considered true in classical logic. This may feel unfamiliar when reading natural language, but it is very important when writing conditions and proofs.

Truth table of implication:

| P | Q | \(P \rightarrow Q\) |
|---|---|---|
| False | False | True |
| False | True | True |
| True | False | False |
| True | True | True |

For example, the statement "If the user is authenticated then the request is allowed to proceed" can be written \(Authenticated \rightarrow Allowed\). This statement requires that every authenticated case must be allowed to proceed; it does not assert that only authenticated users can be allowed to proceed. To express "allowed if and only if authenticated", we need an equivalence relation or an added reverse-direction condition.

### 2.2. Operator precedence and equivalence laws

When an expression has multiple connectives, parentheses help show intent and avoid relying on precedence conventions. For example, write `P AND (Q OR R)` explicitly if the requirement is that P must be true together with at least one of Q or R.

Some commonly used laws:

- **Double negation law:** \(\neg(\neg P) \equiv P\).
- **De Morgan's laws:** \(\neg(P \land Q) \equiv (\neg P \lor \neg Q)\), and \(\neg(P \lor Q) \equiv (\neg P \land \neg Q)\).
- **Commutative laws:** \(P \land Q \equiv Q \land P\); similarly for disjunction.
- **Distributive law:** \(P \land (Q \lor R) \equiv (P \land Q) \lor (P \land R)\).

De Morgan's laws are particularly useful when transforming negated conditions. For example, the negation of "the account is active and verified" is "the account is not active or not verified". Transforming accurately helps avoid bugs when writing `if` branches, data filters, or query conditions.

### 2.3. Predicates and quantifiers

Propositions can contain variables. An expression such as \(Active(u)\) states that user \(u\) is active. It is a **predicate**; when replacing \(u\) with a specific object in the domain under consideration, we obtain a proposition.

The two basic quantifiers are:

- \(\forall x\, P(x)\): for all x in the domain under consideration, P(x) is true.
- \(\exists x\, P(x)\): there exists at least one x in the domain under consideration such that P(x) is true.

For example, if \(U\) is the set of users:

\[
\forall u \in U,\quad Admin(u) \rightarrow HasMFA(u)
\]

means every user with admin privileges must have multi-factor authentication enabled. Meanwhile:

\[
\exists u \in U,\quad Locked(u)
\]

means there is at least one user who is currently locked.

Negating a quantifier requires flipping the quantifier and negating the predicate:

\[
\neg(\forall x\,P(x)) \equiv \exists x\,\neg P(x)
\]

\[
\neg(\exists x\,P(x)) \equiv \forall x\,\neg P(x)
\]

Therefore, the negation of "every administrator has MFA enabled" is "there is at least one administrator who does not have MFA enabled", rather than "every administrator does not have MFA enabled". This is an important distinction in compliance checks and data queries.

### 2.4. Logic in specifications and programs

A software requirement can often be separated into preconditions, action, and postconditions. For example, a money transfer operation can be described as follows:

- Precondition: the sender is authenticated, the account is active, and the balance is large enough.
- Action: deduct money from the sender's account and add money to the receiver's account.
- Postcondition: the sender's new balance decreases by exactly the transfer amount; the receiver's balance increases accordingly; total money is conserved if fees are ignored.

The precondition expression can be written:

```text
authenticated AND accountActive AND (balance >= amount) AND (amount > 0)
```

Logic also helps express **invariants**: properties that must always hold in specified states. For example, for a FIFO queue, elements must be dequeued in the order they were enqueued. For a set structure representing unique identifiers, there are no two duplicate elements under the chosen equality relation.

When verifying an algorithm, we can use reasoning of the form "if the input satisfies condition A, then after running the algorithm, the result satisfies condition B". This is the foundation of formal specification and correctness proofs. Logic tells us what we are asserting; proof methods provide ways to defend that assertion.

## 3. Sets: defining object domains and operating on data groups

A set is a well-defined collection of elements. In mathematics, an element appears only once in a set, and there is no default notion of order. We write \(x \in A\) to say x belongs to A and \(x \notin A\) to say x does not belong to A.

Example:

\[
A = \{1, 2, 3, 5\},\qquad 2 \in A,\qquad 4 \notin A
\]

A set can be listed by its elements or described by a property:

\[
E = \{n \in \mathbb{Z} \mid n \text{ is divisible by } 2\}
\]

Here, E is the set of even integers. The notation after the vertical bar is the condition for an object to be included in the set.

### 3.1. Elements, subsets, and the empty set

Three concepts to distinguish:

- \(x \in A\): x is an element of A.
- \(B \subseteq A\): every element of B belongs to A; B is a subset of A.
- \(\varnothing\): the empty set, containing no elements.

For example, if \(A = \{red, green, blue\}\), then \(red \in A\), whereas \(\{red, blue\} \subseteq A\). The set \(\{red, blue\}\) is a subset, not an element of A unless A is defined to contain that set itself as an element.

Two sets are equal when they contain the exact same elements. Listing order does not change a set: \(\{1,2,3\} = \{3,2,1\}\). The number of elements of a finite set A is called its cardinality and denoted \(|A|\).

### 3.2. Set operations

Given two sets A and B:

- **Union** \(A \cup B\): elements belonging to A or B or both.
- **Intersection** \(A \cap B\): elements belonging to both A and B simultaneously.
- **Difference** \(A \setminus B\): elements belonging to A but not to B.
- **Complement** \(A^c\): elements in the universal domain U that do not belong to A.

Suppose A is the set of users with permission to read a document and B is the set of users with permission to edit the document. Then:

- \(A \cap B\) is the group that can both read and edit.
- \(A \cup B\) is the group that has at least one of the two permissions.
- \(A \setminus B\) is the group that only has read permission among the two permissions considered.

The complement is only meaningful once the universal domain U has been defined. "Does not belong to A" must be understood as not belonging to A within a specific scope, such as all active users of the system.

### 3.3. Cartesian product and power set

The Cartesian product of A and B is the set of ordered pairs:

\[
A \times B = \{(a,b) \mid a \in A, b \in B\}
\]

If A has m elements and B has n elements, then:

\[
|A \times B| = |A|\,|B|
\]

The Cartesian product is the foundation for defining relations. A binary relation from A to B is a subset of \(A \times B\). For instance, the relation "user is granted role" is the set of valid pairs (user, role).

The power set \(\mathcal{P}(A)\) is the set consisting of all subsets of A. If A has n elements, then:

\[
|\mathcal{P}(A)| = 2^n
\]

Each element of A has two independent choices: to be included in the subset or not to be included. This result directly connects set theory with counting and explains why the number of configurations can grow very rapidly.

### 3.4. Sets in computer science

Sets appear in many familiar models:

- **Value domains:** a data type can be understood as a set of valid values. For example, an order status type may consist only of `PENDING`, `PAID`, `CANCELLED`, and `SHIPPED`.
- **Filtering and classification:** the set of active users, the set of overdue orders, or the set of shared files.
- **Deduplication:** a set data structure represents unique values under a chosen comparison rule.
- **Relations:** a relation between two domains is represented by a set of pairs belonging to the Cartesian product.
- **Graphs:** the vertex set V and edge set E determine which objects exist and how they are connected.

In programming, a `Set` structure typically supports membership testing and union, intersection, and difference operations. With a hash table, membership testing usually takes near \(O(1)\) expected time, though the worst case can be larger; with a balanced tree structure, lookup operations usually have \(O(\log n)\) complexity. The concrete data structure is the implementation, while the mathematical set is the abstract model behind it.

One should not equate mathematical sets with every data structure named "set". Some libraries preserve insertion order, some use comparison ordering, and some use custom equality rules. When modeling, it is necessary to determine what makes two elements considered equal.

## 4. Counting: measuring possibilities and search scale

Combinatorial counting answers the question of how many ways there are to form a configuration given choices and constraints. In computer science, the number of cases can determine which algorithm is feasible, the size of data to store, the number of test cases to consider, and the difficulty of a problem.

### 4.1. Addition rule and multiplication rule

**Addition rule:** if a choice is made in one of several mutually exclusive cases, the number of ways is the sum of the number of ways of each case.

If there are 4 ways to log in using method A and 3 ways to log in using method B, and each time only one method is chosen, then there are \(4 + 3 = 7\) choices.

**Multiplication rule:** if a configuration is created through multiple sequential steps and each step has a corresponding number of choices, the number of configurations is the product of the numbers of choices.

For example, a 3-decimal-digit code where each position can take values from 0 to 9 and repetition is allowed has:

\[
10 \times 10 \times 10 = 10^3 = 1000
\]

possibilities. If the code must not repeat digits, the number of possibilities is:

\[
10 \times 9 \times 8 = 720
\]

Whether repetition is allowed or not changes the result significantly.

### 4.2. Permutations and combinations

When selecting r elements from n elements, one must determine whether order matters or not.

**Ordered permutations** (selecting r distinct elements where order matters):

\[
P(n,r) = \frac{n!}{(n-r)!}
\]

**Unordered combinations**:

\[
\binom{n}{r} = \frac{n!}{r!(n-r)!}
\]

For example, selecting a team leader and a deputy leader from 5 people is an ordered problem because the two roles are different: there are \(5 \times 4 = 20\) ways. Selecting a group of 2 people from 5 people without distinguishing roles is a combination: there are \(\binom{5}{2}=10\) ways.

A common mistake is using combinations when order actually matters or using permutations when different orders do not create new configurations. Ask: if two selected elements swap positions, is the result considered different?

### 4.3. Inclusion-exclusion principle

When two groups share common elements, adding each group's size separately counts the intersection twice. For two finite sets A and B:

\[
|A \cup B| = |A| + |B| - |A \cap B|
\]

For example, 40 users enable email notifications, 25 users enable SMS notifications, and 10 users enable both. The number of users enabling at least one type is \(40 + 25 - 10 = 55\), not 65.

This principle is useful when counting data satisfying at least one of multiple conditions, counting strings containing patterns, or computing the number of configurations after excluding invalid cases.

### 4.4. Dirichlet principle (pigeonhole principle)

If n+1 objects are placed into n containers, at least one container holds two or more objects. This simple principle produces powerful arguments about duplication.

For example, if 13 files are assigned to 12 folders according to a rule that selects only one folder per file, then there must be at least one folder containing at least two files. In programming, this principle helps prove that collisions are unavoidable when the number of input values is larger than the number of identifiers that can be allocated.

### 4.5. Counting and algorithm complexity

Algorithm analysis usually begins by identifying the input size n and how the number of operations grows with n. Several common growth rates:

| Growth rate | Example of number of cases | Consequence as n grows |
|---|---|---|
| \(O(1)\) | A fixed number of operations | Does not grow with n |
| \(O(\log n)\) | Binary search on sorted data | Grows slowly |
| \(O(n)\) | Traversing each element | Grows linearly |
| \(O(n\log n)\) | Many efficient sorting algorithms | Often feasible for larger data |
| \(O(n^2)\) | Examining every pair of elements | Grows rapidly when n is large |
| \(O(2^n)\) | Examining every subset of n elements | Grows exponentially |
| \(O(n!)\) | Examining every ordering of n elements | Grows extremely rapidly |

This table describes asymptotic growth rates, not exact runtime on a specific machine. Constants, memory overhead, data distribution, and implementation details still affect actual performance.

For example, a set with n elements has \(2^n\) subsets. An algorithm that tries every subset may be reasonable for small n, but quickly becomes infeasible as n grows. Similarly, there are \(n!\) ways to order n tasks; trying all orderings is generally not a suitable strategy when n is large.

Counting thus helps answer an important design question: can every case be explored directly, or do we need to find structure to reduce the number of cases to consider? It also helps recognize when a search space grows exponentially or factorially.

## 5. Graphs: modeling relationships, connectivity, and dependencies

A graph is a mathematical structure representing objects and relationships between them. A graph is usually denoted:

\[
G = (V,E)
\]

Where V is the set of vertices and E is the set of edges. Vertices represent objects; edges represent the relationships of interest.

For example, in a computer network, vertices can be servers and edges are network connections. In a learning management system, vertices can be courses and directed edges represent prerequisites. In a social network, vertices are users and edges represent following or friendship relationships.

### 5.1. Undirected and directed graphs

In an **undirected graph**, an edge \(\{u,v\}\) represents a two-way relationship between u and v. If two computers have identical two-way connections, an undirected model may be suitable.

In a **directed graph**, an edge \((u,v)\) represents a relationship from u to v. The dependency relationship "A must finish before B" is directed: the edge \(A \rightarrow B\) does not mean \(B \rightarrow A\).

Graphs can be weighted. Edge weights can represent distance, cost, time, or capacity. It is necessary to specify the meaning and unit of weights before choosing an algorithm.

### 5.2. Degree, paths, and cycles

In an undirected graph, the **degree** of a vertex is the number of edges incident to that vertex. In a directed graph, we distinguish in-degree (number of incoming edges) and out-degree (number of outgoing edges).

A **path** is a sequence of vertices in which each consecutive pair of vertices is connected by an edge consistent with the direction of the graph. A **cycle** is a path starting and ending at the same vertex, with at least one edge.

An undirected graph is called connected if every pair of vertices has a path connecting them. For a directed graph, we must distinguish weakly connected (connected if edge directions are ignored) and strongly connected (each vertex can reach every other vertex following edge directions).

These concepts answer practical questions: can one server communicate with another server, which resources can a user access, or is a process stuck in a dependency loop.

### 5.3. Trees and directed acyclic graphs

A **tree** is a connected, acyclic undirected graph. For a tree with n vertices, the number of edges always equals \(n-1\). Trees are often used to model hierarchical structures such as directories, expression syntax, and search trees.

A **directed acyclic graph** (DAG) is a directed graph containing no directed cycles. A DAG is suitable for modeling dependent tasks, version history, processing flows, and steps in a pipeline. If a task depends directly or indirectly on itself, the model has a cycle and there cannot be an execution order satisfying all dependencies.

A linear ordering of vertices such that every edge \(u \rightarrow v\) places u before v is called a **topological order**. A DAG always has at least one topological order; a graph with a directed cycle has no topological order.

### 5.4. How graphs are represented in programs

Two common representations are adjacency lists and adjacency matrices.

| Representation | Memory | Checking whether edge u–v exists | Suitable when |
|---|---:|---:|---|
| Adjacency list | \(O(|V|+|E|)\) | Must search in u's adjacency list | Sparse graphs, needing to traverse neighbors |
| Adjacency matrix | \(O(|V|^2)\) | \(O(1)\) | Dense graphs or needing frequent edge checks |

For a directed graph, u's adjacency list stores vertices v such that there is an edge \(u \rightarrow v\). For an undirected graph, each edge usually appears in the lists of both endpoints.

Breadth-first search (BFS) and depth-first search (DFS) are two basic techniques for exploring graphs. When using an adjacency list, each algorithm can run in \(O(|V|+|E|)\) time, because each vertex and each edge is processed a finite number of times bounded by a constant. BFS is commonly used to find the path with the fewest edges in an unweighted graph; DFS is useful for detecting connected components, cycles, and processing orders.

### 5.5. Graphs and relations

A binary relation R on set V is a subset of \(V \times V\). We can construct a directed graph by treating each element of V as a vertex and each pair \((u,v) \in R\) as an edge \(u \rightarrow v\).

Through this, properties of relations can be interpreted via graphs:

- Reflexive relation: every vertex has a self-loop edge connecting to itself.
- Symmetric relation: if there is an edge \(u \rightarrow v\), then there is also an edge \(v \rightarrow u\).
- Transitive relation: if there are \(u \rightarrow v\) and \(v \rightarrow w\), then there is \(u \rightarrow w\).
- Equivalence relation: reflexive, symmetric, and transitive; it partitions the set into equivalence classes.

Not every graph problem requires examining these properties, but the connection between relations and graphs allows switching flexibly between descriptions via pairs of elements and descriptions via networks.

## 6. Combining the four tools: analyzing a dependency graph in software builds

Consider a project consisting of four components:

\[
V = \{Core, API, Web, Test\}
\]

Where API and Web require Core; Test requires both API and Web. The dependency relations are:

\[
E = \{(Core,API), (Core,Web), (API,Test), (Web,Test)\}
\]

We can represent the graph as follows:

```mermaid
flowchart TD
    Core --> API
    Core --> Web
    API --> Test
    Web --> Test
```

This model shows that Core must be built before API and Web; Test can only run after both of those components are ready.

### 6.1. Sets define the objects

Set V completely identifies the components of the project. Set E identifies the dependency relations. If a new component is added, we extend V and add the corresponding edges. This representation avoids scattering dependency descriptions across hard-to-verify prose sentences.

### 6.2. Logic defines a valid ordering

Let \(position(x)\) be the position of component x in a build order. A valid order must satisfy:

\[
\forall (u,v) \in E,\quad position(u) < position(v)
\]

This is the logical condition expressing precisely the rule "every dependent component must come after the component it depends on". If there exists an edge violating the condition, that order is invalid.

### 6.3. Graphs detect relations and cycles

The graph above is a DAG because no directed path returns to its starting vertex. Therefore, a topological order exists to build the components. If we add the edge \(Test \rightarrow Core\), we create a cycle:

\[
Core \rightarrow API \rightarrow Test \rightarrow Core
\]

Then Core must wait for Test, while Test waits for Core. No build order satisfies all dependencies. Cycle detection helps find configuration errors before running the pipeline.

### 6.4. Counting determines the number of valid orderings

Core must come first and Test must come last. API and Web can swap places, so there are exactly two valid orderings:

1. Core, API, Web, Test.
2. Core, Web, API, Test.

Counting tells us there are two arrangements, while the graph and logic prove that no other arrangement exists. If the number of independent components in the middle increases, the number of valid orderings can grow rapidly; counting the number of topological orders in general is a much harder combinatorial problem than finding just one topological order.

This example shows how to coordinate the four tools:

- Sets answer "which components are there?".
- Graphs answer "how do they depend on one another?".
- Logic answers "does an ordering satisfy all constraints?".
- Counting answers "how many orderings satisfy the constraints?".

## 7. Choosing tools by the nature of the question

| Cues in the problem | Should start with | Questions to clarify |
|---|---|---|
| "and", "or", "not", "if… then", "every", "exists" | Logic | What are the truth conditions? What is the quantifier domain? |
| "belongs to group", "element", "unique", "intersection", "remainder" | Sets | What does the object domain include? When are two elements considered equal? |
| "how many ways", "can choose", "number of cases", "all orderings" | Counting | Does order matter? Is repetition allowed? Are cases mutually exclusive? |
| "connection", "path", "dependency", "before/after", "cycle" | Graphs | What do vertices and edges represent? Are edges directed or weighted? |

In a real problem, use the right tool for each part rather than forcing the entire problem into a single model. For instance, an authorization system may need sets to describe users and roles, relations to describe permission assignments, logic to check access requests, and graphs if roles inherit from or depend on one another.

## 8. Common misconceptions

**Confusing inclusive "or" with exclusive "or".** In standard propositional logic, \(P \lor Q\) is true when P, Q, or both are true. If the requirement allows strictly one of the two, one must express the exclusion condition, such as \((P \lor Q) \land \neg(P \land Q)\).

**Reading implication as causation.** \(P \rightarrow Q\) only describes a logical constraint between two propositions, and does not itself assert that P causes Q. From "if login succeeds then the page can be viewed", one cannot deduce that login is the sole cause granting every permission to view the page.

**Confusing elements with subsets.** \(x \in A\) and \(\{x\} \subseteq A\) are two different statements. One must read the object type on each side correctly.

**Ignoring the universal domain.** Complements, quantifiers, and "every object" assertions only have clear meaning when the scope of objects under consideration is known.

**Counting without specifying order and repetition.** Before applying a formula, determine when two configurations are considered distinct and whether an element can be selected multiple times.

**Assuming graphs are always undirected.** Dependency relations, control flow, and one-way links require directed graphs. Dropping edge directions can lose important information.

**Confusing having a path with having a shortest path.** BFS finds the path with the fewest edges in an unweighted graph. With different weights, one needs an algorithm suited to the weight assumptions; one cannot assume by default that BFS gives the path with minimum total cost.

**Treating a model as the entirety of reality.** A model only retains properties relevant to the question. If resource limits, latency, access permissions, or error cases are omitted, a mathematical conclusion may be true in the model yet insufficient for the real system.

## 9. Practical modeling workflow

When applying the tools in this lesson to a new problem, one can follow this sequence:

1. **State the question to answer.** Write the desired outcome in a concrete sentence, such as "find a deployment order satisfying all dependencies".
2. **Identify the object domain.** List or describe the set of relevant objects; clarify what is out of scope.
3. **Define relations and conditions.** Use pairs of elements to describe relations; use logic to write the constraints that must be satisfied.
4. **Count when needing to assess scale.** Determine the number of choices, possibility of repetition, role of order, and overlapping cases.
5. **Choose structures or algorithms.** If relationships form a network, use graphs; if membership checks are needed, use sets; if validity decisions are needed, check logical conditions.
6. **Verify the model with examples and counterexamples.** Test edge cases, invalid cases, and a small scenario that can be checked manually.
7. **Explain limitations.** State clearly which assumptions are used and which conclusions cannot yet be deduced from the model.

This workflow bridges natural-language descriptions to mathematical models and from models to computer-based solutions. It also helps detect ambiguous requirements early, such as "valid user", "best path", or "large quantity", which need to be defined before implementation.

## 10. Connecting to other mathematical topics

Logic is the foundation of reasoning and proof. Sets provide the language to define domains, functions, and relations. Counting connects with probability, algorithm analysis, and combinatorial complexity. Graphs connect with data structures, search algorithms, optimization, and network models.

These topics also complement one another in broader areas:

- When proving an algorithm correct, we use logic to state conditions and sets to define input and output domains.
- When analyzing runtime, we use counting to estimate operation counts and graphs to understand data structures or state spaces.
- When designing databases, we use sets and relations to describe data; logic to express queries and constraints.
- When analyzing networks or workflows, we use graphs to represent connections, logic to check conditions, and counting to estimate the number of paths or configurations.

Therefore, studying these tools is not merely for memorizing notation or formulas. The goal is to recognize the mathematical structure hidden in a problem, choose an appropriate representation, and use that representation to reason on solid grounds.

## Conclusion

Logic helps state precisely what must be true; sets define the objects under consideration; counting tells how many possibilities exist; graphs describe relationships and dependencies between objects. These are foundational tools for specifying software, organizing data, analyzing algorithms, and modeling systems. When knowing how to coordinate them, learners can move from an ambiguous description to a structured, verifiable model clear enough to build a solution.
