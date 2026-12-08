# Declarative Programming and Describing Desired Results

Suppose a learning system stores lists of students, courses, and completion records. Users want to find the **names of students who have completed at least three courses**, sorted by descending course count. There are at least two approaches.

First approach: instruct the computer to loop through records, maintain counters per student, filter counters greater than or equal to three, look up names, and sort. Second approach: write a query expressing the **desired result set**, letting the database management system choose how to read tables, join records, group rows, and sort.

~~~sql
SELECT s.student_id, s.full_name, COUNT(*) AS completed_count
FROM students AS s
JOIN enrollments AS e
  ON e.student_id = s.student_id
WHERE e.status = 'COMPLETED'
GROUP BY s.student_id, s.full_name
HAVING COUNT(*) >= 3
ORDER BY completed_count DESC, s.student_id ASC;
~~~

This query does not say "loop at index i," "use a hash table or sort-merge join," or "read from disk in this order." It describes the **conditions for the result to be correct**. Meanwhile, the *database system* turns that description into an execution plan.

This is the spirit of **declarative programming**: focusing on *what must hold or be produced* rather than listing in detail *how the machine must execute step by step*. However, declarative should not be misunderstood as meaning **no algorithms**, **no state**, or **no ordering anywhere**. Algorithms still exist, yet part of the execution decision is delegated to the language, library, solver, or runtime platform.

In the **Programming Styles** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, we connect this mindset with logic, data structures, SQL, functional programming, constraint solvers, UI frameworks, operating systems, networks, and infrastructure. The goal is **knowing how to express desired outcomes as verifiable specifications**, choosing the right level of abstraction, and recognizing when execution details still matter.

## 1. Declarative and Imperative: Two Ways to Describe Work

### 1.1. Imperative Style

An imperative program typically describes what to do via state-changing steps:

~~~python
numbers = [4, 1, 8, 3, 6]
selected = []

for number in numbers:
    if number % 2 == 0:
        selected.append(number)

selected.sort()
assert selected == [4, 6, 8]
~~~

We explicitly direct:

1. Initialize the result collection.
2. Iterate sequentially over elements.
3. Check divisibility by two.
4. Append matching elements.
5. Sort the result.

Details like using a mutable list and an explicit loop appear directly in code. The result is correct if each step is written properly and preconditions hold.

### 1.2. Declarative Style

This can be expressed as an expression:

~~~python
numbers = [4, 1, 8, 3, 6]
selected = sorted(x for x in numbers if x % 2 == 0)

assert selected == [4, 6, 8]
~~~

The code describes **the elements matching a condition** and requests sorting. It does not manually manage a result list with `append`. This style is **more declarative at the expression user's level**, even though `sorted`, generators, and internal iteration are still implemented using concrete algorithms underneath.

A comprehension expression still relies on the concept of iteration; it is not a pure logic language. **Declarativeness is a property of abstraction level and expression style, not an absolute binary label for all code.**

### 1.3. A Balanced Comparison Table

| Perspective | Imperative | Declarative |
| --- | --- | --- |
| Focus | Steps and state changes | Outputs, relationships, properties, or constraints |
| What the author typically specifies | Detailed sequence, control flow, updates | Output conditions, rules, configuration, dependencies |
| Who chooses the execution plan? | Author decides many details | Platform/solver decides a larger share |
| Examples | Loops, hash table updates, sequential read/write | SQL, logic rules, set expressions, desired-state specs |
| Correctness | Depends on algorithm and conditions | Depends on both specification and how the system executes it |
| Performance | Fine-grained control over execution path | Can benefit from automatic optimization |
| Limitations | Easy to get bogged down in implementation and state details | Execution plans or side effects can be harder to control |

Neither column is inherently "more right." An underspecified declarative snippet still yields wrong results; an imperative algorithm with clear invariants remains easy to verify.

### 1.4. Distinguishing Goal from Execution Plan

Consider three levels:

~~~text
GOAL:
  Given list A, return even numbers in ascending order.

DECLARATIVE SPECIFICATION:
  Result = sort({x in A per duplicate-handling rule | x mod 2 = 0})

EXECUTION PLAN:
  Scan A -> filter even x -> build array -> run sort algorithm
~~~

In mathematical set notation, curly braces normally **do not retain duplicates**; yet an input list may allow duplicates. Thus to accurately satisfy "preserve occurrence counts," one must use a **list/multiset** or a specification accounting for multiplicity, rather than casually using a plain set.

This shows specifications must be precise enough not to omit **ordering, duplicates, and data types**.

## 2. Declarative Means Stating Correct Conditions, Not Removing Execution

### 2.1. Describing a Relationship or Condition

A mathematical model allows defining a result set:

\[
R=\{x\in A\mid P(x)\}.
\]

Here P is a **predicate** determining which elements to select. This states **the membership condition for the result**; it does not prescribe a `for` loop, search tree, or specific index.

For duplicate-free data where order does not matter, this is natural. When order and duplicates matter, the model must extend, e.g., describing a filtered sequence.

Another declarative program can state **constraints**:

\[
x+y=10,\qquad x>0,\qquad y>0,\qquad x,y\in\mathbb Z.
\]

The goal might be finding **one solution**, **all solutions**, or an **optimal solution under another criterion**. Intent must be stated: a solver cannot guess whether the user wants the smallest solution or any arbitrary one.

### 2.2. Execution Systems Still Need Algorithms

An SQL statement must be turned into physical operations by the database engine. A constraint solver still uses backtracking, constraint propagation, or optimization algorithms. A UI framework still compares rendered state, decides updates, and manipulates the environment.

General flow:

~~~text
Business requirement
        |
        v
Declarative specification
(output / relation / constraint)
        |
        v
Parser / validator / optimizer
        |
        v
Concrete execution plan
        |
        v
CPU / RAM / disk / network / external services
        |
        v
Result + specified side effects
~~~

Some systems perform aggressive optimization; others simply interpret declarative structures with fixed rules. **Writing declaratively does not guarantee the platform picks the best algorithm**; it merely opens the door for the platform to manage execution choices.

### 2.3. Criteria for Evaluating a Good Specification

A result description should answer:

- **What inputs are valid?** Types, domains, missing/null data, edge cases.
- **Which outputs are acceptable?** One or many solutions, ordering, duplicates, precision.
- **What conditions must hold?** Invariants, relationships, permission checks, constraints.
- **How are unsolvable cases handled?** Empty sets, errors, unknown status, or timeouts.
- **Are side effects permitted?** DB writes, messages, reading the clock, UI mutations.
- **What are non-functional requirements?** Latency, memory limits, consistency, and security.

"Get the best users" is insufficiently declarative if "best" is undefined. A syntactically valid SQL query can still be business-incorrect if it forgets to define **scores, time windows, or NULL handling policies**.

### 2.4. A Specification Can Permit Multiple Valid Results

Suppose we ask "find a positive integer x satisfying \(x^2>100\)." Numbers 11, 12, 13, ... are all valid. If downstream code relies on always receiving 11, the specification is missing the **smallest x** condition.

This arises frequently in constraint systems and unordered queries. **Declaring conditions does not automatically specify a unique result.** If reproducibility and ordering matter, add tie-breaking or selection rules.

## 3. SQL as a Classic Example of Declarative Programming

SQL lets you describe which rows belong in the output via relations, filtering, joins, grouping, and sorting. Authors do not choose intermediate data structures query by query.

### 3.1. Filtering and Column Projection Example

Suppose table `courses` has columns `course_id`, `title`, `level`, `is_published`:

~~~sql
SELECT course_id, title
FROM courses
WHERE level = 'BEGINNER'
  AND is_published = TRUE;
~~~

`SELECT` specifies output columns; `WHERE` states the predicate; `FROM` names the data source. The execution engine decides whether to use an index or scan the table based on statistics and plans.

We do not have to write:

~~~text
for each row in courses:
    if row.level == BEGINNER and row.is_published:
        append (row.course_id, row.title)
~~~

Both express the same filtering/projection idea abstractly, yet **SQL and pseudocode are not always identical in semantics**. SQL must account for types, NULLs, duplicates, permissions, and consistent data snapshots.

### 3.2. JOIN: Describing Relationships, Not Two Loops

To retrieve titles of courses enrolled in by student 17:

~~~sql
SELECT c.course_id, c.title
FROM courses AS c
JOIN enrollments AS e
  ON e.course_id = c.course_id
WHERE e.student_id = 17;
~~~

`JOIN` specifies how two sources relate by keys. An imperative implementation might loop through `enrollments` and look up matching courses. A DBMS, however, can choose:

- **Nested-loop join** under suitable conditions.
- **Hash join** when plan and memory allow.
- **Merge join** when inputs are suitably ordered.
- Indexes to locate matching rows instead of full table scans.

The author ensures join conditions, keys, and filters match business semantics. The optimizer often outperforms manual loops, though inaccurate statistics can still produce poor execution plans.

### 3.3. GROUP BY and HAVING: Describing Aggregation

From enrollment data, find students who completed at least three courses:

~~~sql
SELECT student_id, COUNT(*) AS completed_count
FROM enrollments
WHERE status = 'COMPLETED'
GROUP BY student_id
HAVING COUNT(*) >= 3;
~~~

**WHERE** filters input rows; **GROUP BY** groups by key; **HAVING** filters groups after aggregation. Aggregation clauses describe the output data rather than prescribing specific hashing or sorting algorithms.

A requirement for "students with 0 completed courses" needs care: starting from `enrollments` and filtering `COMPLETED` **produces no row** for students without completions. To include zero counts, start from `students` and use `LEFT JOIN` with the condition in the right place.

### 3.4. Ordering Is Part of the Requirement

Without `ORDER BY`, **you must not rely on SQL return order** as a semantic guarantee, even if several runs happen to return the same order.

~~~sql
SELECT student_id, full_name
FROM students
ORDER BY full_name ASC, student_id ASC;
~~~

Adding `student_id` as a secondary sort key makes ordering deterministic when students share names, assuming `student_id` is unique and string collation is defined. If the task only needs an unordered set, do not force sorting; `ORDER BY` adds cost.

### 3.5. SQL Is Declarative Yet Still Has Mutating Operations

SQL is not read-only:

~~~sql
UPDATE courses
SET is_published = TRUE
WHERE course_id = 42;
~~~

The statement describes **which rows to change** and target column states, yet remains an operation **with side effects**: data is modified. Hence **declarative does not mean pure or read-only**.

Transaction models, permissions, affected row counts, and concurrency control still require explicit specification.

## 4. Limitations of SQL in Expressing Results

### 4.1. SQL Commonly Uses Bag Semantics, Not Pure Sets

In pure relational algebra, results are **sets of tuples** without duplicates. Practical SQL typically allows **duplicate rows** under bag/multiset semantics. For example:

~~~sql
SELECT student_id
FROM enrollments;
~~~

A student enrolled in multiple courses appears multiple times. For unique students:

~~~sql
SELECT DISTINCT student_id
FROM enrollments;
~~~

**DISTINCT** and non-DISTINCT have different meanings. If the spec says "all enrollment entries," deduplicating is a bug; if it says "all unique students," failing to deduplicate is a bug.

### 4.2. NULL and Three-Valued Logic

If `final_score` allows NULL:

~~~sql
SELECT student_id
FROM enrollments
WHERE final_score >= 80;
~~~

Rows with `final_score=NULL` are not treated as score 0; comparisons typically yield **UNKNOWN**, and `WHERE` keeps only rows where the condition evaluates to `TRUE`.

~~~sql
SELECT student_id
FROM enrollments
WHERE final_score IS NULL;
~~~

This query has a different meaning: finding rows lacking a score value. Finding students with no enrollments at all is a **missing related rows** problem, not filtering `NULL` within existing rows.

### 4.3. LEFT JOIN and Filter Placement

To get all students along with their completed course count, including those with none:

~~~sql
SELECT s.student_id,
       s.full_name,
       COUNT(e.course_id) AS completed_count
FROM students AS s
LEFT JOIN enrollments AS e
  ON e.student_id = s.student_id
 AND e.status = 'COMPLETED'
GROUP BY s.student_id, s.full_name
ORDER BY s.student_id;
~~~

Placing `e.status='COMPLETED'` inside **ON** preserves `students` rows without completed records. `COUNT(e.course_id)` counts non-NULL `course_id` values. This assumes `e.course_id` is non-null on valid enrollments.

Moving `e.status='COMPLETED'` down to `WHERE` without handling unmatched NULLs turns the `LEFT JOIN` effectively into an inner filter dropping students with no completions. That yields **wrong results for the requirement**, despite valid SQL syntax.

### 4.4. Missing Information Must Become Part of the Specification

A declarative query remains ambiguous if we do not know:

- Can one student enroll in the same course multiple times?
- Is "completed" determined by status, score, or certificate?
- Are deleted/hidden courses counted?
- Are timestamps evaluated in UTC or learner timezone?
- How are NULL, unverified, or cancelled rows treated?
- Should we count completion events or distinct courses?

One solution uses `COUNT(DISTINCT e.course_id)` when business rules ask for unique courses. **Query syntax cannot decide business meaning on the author's behalf.**

## 5. Declarative SQL and Execution Plans: Where Does Optimization Happen?

The author describes the desired relations; the DBMS constructs an **execution plan** producing results compliant with query rules.

### 5.1. Relational Algebra and Equivalent Transformations

Operators in relational algebra include:

- **Selection** \(\sigma_P(R)\): select tuples satisfying P.
- **Projection** \(\pi_A(R)\): keep attributes A.
- **Join** \(R\bowtie S\): combine tuples matching the join relation.
- **Union**, **difference**, **product**: combine or compare relations.

In a simple set-based relational model, one can write:

\[
\sigma_{P\land Q}(R)
=
\sigma_P(\sigma_Q(R)).
\]

This equivalence holds when predicates behave as pure two-valued logic without side effects. In real SQL, one must account for NULLs, bag semantics, non-deterministic expressions, data types, and function evaluation timing. One cannot blindly apply algebraic identities to SQL containing side-effecting functions.

### 5.2. Logical Plan and Physical Plan

Example:

~~~sql
SELECT c.title
FROM courses AS c
JOIN enrollments AS e
  ON e.course_id = c.course_id
WHERE e.student_id = 17;
~~~

We can picture:

~~~text
Logical requirement:
  1. Get enrollments for student 17
  2. Match courses with same course_id
  3. Output title

Possible physical choices:
  - Scan enrollments -> look up courses via index
  - Build hash table -> hash join
  - Sort both inputs -> merge join
  - Choose join direction and parallelism
~~~

All three plans must honor query semantics, yet their costs vary widely. An optimizer estimates row counts, selectivity, memory, and I/O; it holds no magic guarantee of always picking the fastest plan on every dataset.

### 5.3. Is Performance Analysis "Anti-Declarative"?

No. When a query is slow, developers still inspect **EXPLAIN / execution plans**, indexes, statistics, and key distributions while keeping the query itself declarative.

Common issues:

- Missing suitable index causing large table scans.
- Low-selectivity filter conditions.
- Joins inflating intermediate row counts.
- `ORDER BY` sorting huge datasets.
- `COUNT(DISTINCT ...)` adding extra overhead.
- Insufficient memory causing temporary disk spills.

Declarative style **shifts** part of algorithm selection to the system, without removing the developer's responsibility to **measure and understand costs**.

### 5.4. Query Complexity Has No Single Fixed Big-O

The same `SELECT` runs differently depending on indexes, matching rows, data layout, caches, and parallelism. Concluding "JOIN is always \(O(nm)\)" or "SQL is always \(O(\log n)\)" is usually wrong because physical algorithm assumptions are missing.

State explicitly:

~~~text
Data:
  n rows in courses
  m rows in enrollments

Query:
  Find courses enrolled by a student_id

Structures:
  Presence/absence of indexes on student_id, course_id

Result:
  k matching rows

Measure:
  Time, I/O, rows read, memory, plan
~~~

Only concrete cost models and parameters enable meaningful comparisons. **Semantic correctness** and **execution efficiency** are two separate questions.

## 6. Functional Programming: Expressing Data Transformations

Functional style commonly uses **functions**, **values**, **composition**, and transformations such as `map`, `filter`, and `reduce`/fold. It shares much with declarative thinking, yet not every program using functions is purely functional or completely declarative.

### 6.1. Example: Filtering and Transforming a Score List

Given valid scores from 0 to 100, compute **squares of scores 60 and above**, preserving original order:

~~~python
scores = [72, 45, 90, 60, 30]

result = [score * score for score in scores if score >= 60]

assert result == [5184, 8100, 3600]
~~~

The expression specifies:

- For each `score` in `scores`,
- accept only `score` satisfying the condition,
- transform it to `score * score`.

It does not spell out `append`, output indices, or specific allocations, though Python still loops internally when evaluating the comprehension.

### 6.2. `map`, `filter`, and `reduce`

~~~python
from functools import reduce

scores = (72, 45, 90, 60, 30)

passing = filter(lambda s: s >= 60, scores)
squared = map(lambda s: s * s, passing)
result = tuple(squared)

assert result == (5184, 8100, 3600)

total = reduce(lambda acc, x: acc + x, result, 0)
assert total == 5184 + 8100 + 3600
~~~

Here:

- **filter** selects by a predicate.
- **map** applies a transformation to each element.
- **reduce/fold** combines elements into a single value with an accumulator operator.

If the combining operator is not mathematically associative, changing grouping order changes results. Exact integer addition is associative; finite floating-point addition can **depend on summation order** due to rounding.

### 6.3. Pure Functions Aid Reasoning, Yet `map` Alone Doesn't Guarantee Purity

~~~python
visited = []

def observe_and_square(x: int) -> int:
    visited.append(x)
    return x * x

values = list(map(observe_and_square, [2, 3]))
assert values == [4, 9]
assert visited == [2, 3]
~~~

This snippet has **side effects** because the callback mutates an external list. You cannot declare every `map`/`filter` pure just from its declarative-looking syntax.

A value-returning version:

~~~python
def square(x: int) -> int:
    return x * x

result = [square(x) for x in (2, 3)]
assert result == [4, 9]
~~~

Given identical inputs, `square` returns identical outputs without modifying observable environment. This benefits testing, caching, and substituting expressions with their values.

### 6.4. Reusing Transformation Steps

Example calculating total revenue from a list of orders:

~~~python
orders = [
    {"id": 1, "amount": 100, "status": "PAID"},
    {"id": 2, "amount": 50, "status": "PENDING"},
    {"id": 3, "amount": 200, "status": "PAID"},
]

paid_amounts = (
    order["amount"]
    for order in orders
    if order["status"] == "PAID"
)
revenue = sum(paid_amounts)

assert revenue == 300
~~~

The steps express business meaning: **count only PAID orders**, extract `amount`, and sum. The snippet does not yet validate types of each `amount`; if an `amount` were a string, summing would fail. Input contracts and validation remain necessary.

### 6.5. Computation and State Mutation Can Be Separated

A useful architecture is:

~~~text
Input data
      |
      v
Pure function validates and computes result
      |
      v
Result / new state / intended command
      |
      v
Side-effecting layer:
  save DB, write file, send message
~~~

For example, discount math can be a pure function, whereas **writing the discounted order to the DB** is a side effect requiring transactions and concurrency control. **Declarative and pure code isolate logic** without guaranteeing write success on their own.

## 7. Lazy Evaluation and Pipelines: When Does Work Actually Happen?

Some constructs let you describe a pipeline without computing results immediately. Data is processed only when a consumer pulls from it. This is a form of **lazy evaluation**.

### 7.1. Python Generator Expressions

~~~python
events = []

def double_and_log(x: int) -> int:
    events.append(x)
    return 2 * x

pipeline = (double_and_log(x) for x in [1, 2, 3])

assert events == []

first = next(pipeline)
assert first == 2
assert events == [1]

rest = list(pipeline)
assert rest == [4, 6]
assert events == [1, 2, 3]
~~~

A generator expression describes how to produce values, yet **its body does not run immediately in full**. Side effects in callbacks occur when the generator is consumed.

Thus a declarative-looking pipeline can still behave differently when:

- No consumer pulls from it, so nothing runs.
- A consumer takes only part of the data.
- Source data mutates between consumption steps.
- An exception or timeout interrupts midway.
- Side effects repeat because the pipeline is recreated.

### 7.2. An Iterator Can Be Exhausted

~~~python
numbers = (x * x for x in range(3))

assert list(numbers) == [0, 1, 4]
assert list(numbers) == []
~~~

The generator is exhausted after the first pass. It cannot be treated like an immutable list readable infinitely often. Distinguish:

- **Describing a transformation**.
- **A re-readable data source**.
- **A single-pass data stream**.

This matters greatly when processing large files, streaming HTTP responses, or event streams.

### 7.3. Evaluation Order Still Affects Outcomes

When steps are pure and independent, a system gains room to optimize or parallelize. Yet if callbacks mutate shared state, changing order, batching, or re-running changes observable outcomes.

Do not assume every declarative pipeline:

- Always runs in the same order.
- Always runs exactly once.
- Always has no side effects.
- Always uses fixed time or memory.

Read the contract of each framework and know when pipelines actually execute.

## 8. Logic Programming: Stating Facts, Rules, and Queries

In **logic programming**, authors state **facts**, **rules**, and **queries**. The system finds conclusions derivable according to logic and its execution strategy.

### 8.1. A Simple Prolog Example

Suppose we have parent–child relationships:

~~~prolog
parent(an, binh).
parent(binh, chi).
parent(binh, dung).

grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
~~~

The rule `grandparent(X,Z)` states: there exists Y such that X is parent of Y and Y is parent of Z. This describes a **true relationship**, not a manual loop managing grandparent/grandchild lists.

Query:

~~~prolog
?- grandparent(an, Who).
~~~

finds values of `Who` making the relation true, in this example `chi` and `dung`, depending on the Prolog system's ordering and execution strategy.

### 8.2. Rule Order and Search Strategy Still Matter

Standard Prolog uses **unification** and goal resolution, where goal selection and clause ordering affect runtime, solution order, and even termination.

A logic rule can be relationally sound yet an unsuitable recursive order can loop or search excessively on a concrete interpreter. Thus **logic programming does not eliminate algorithmic and termination questions**.

### 8.3. Datalog and Transitive Closure

An illustrative Datalog example:

~~~text
edge(a, b).
edge(b, c).
edge(c, d).

reachable(X, Y) :- edge(X, Y).
reachable(X, Z) :- reachable(X, Y), edge(Y, Z).
~~~

The two rules say:

1. If there is a direct edge X→Y, then Y is reachable from X.
2. If X reaches Y and there is an edge Y→Z, then X reaches Z.

From the data above, `reachable(a,d)` is derivable. A suitable Datalog engine computes the **fixed point** of rules over a finite domain under specific semantic conditions.

### 8.4. What Is Transitive Closure?

Let \(E\subseteq V\times V\) be a directed edge relation. Reachability along **paths of at least one edge** is the transitive closure \(E^+\). We want the smallest relation R satisfying:

\[
E\subseteq R,
\]

and:

\[
(x,y)\in R\land(y,z)\in E
\implies (x,z)\in R.
\]

Datalog rules describe that property. The execution engine repeatedly applies rules until no new facts are derived, rather than requiring authors to code every loop manually.

If reachability must include **zero-edge** paths from a vertex to itself, use the reflexive–transitive closure \(E^*\) or add corresponding vertex rules. The two semantics are **not identical**.

### 8.5. Negation and the Closed-World Assumption

Some logic data systems use the **closed-world assumption**: what cannot be derived from the knowledge base may be treated as false under a specific convention. Yet "not derivable" differs from "proven false" in many other logics.

For example, lacking the fact `enrolled(an,course_x)` does not prove in the real world that An never enrolled in course X, unless the data source is complete and business rules permit that assumption.

Especially with **negation**, Datalog programs may restrict stratification or choose specific fixed-point semantics. Do not blindly apply pure two-valued logic across every solver or incomplete dataset.

### 8.6. When Is Logic Programming Useful?

- Dependency graphs among software packages or tasks.
- Access-control rules with clear structure.
- Checking relationships among entities.
- Inferring graph paths and ancestor relations.
- Program analysis, rule datasets, and knowledge bases.

However, when external actions like sending email are required, logical inference and **side-effect execution** must be clearly separated. Concluding "an email should be sent" does not mean the email was delivered.

## 9. Constraint Programming: Describing Conditions Solutions Must Satisfy

In **constraint programming**, authors define variables, domains, and constraints. A **solver** finds solutions satisfying those conditions or reports none found within supported limits.

### 9.1. Scheduling Three Exams

Three subjects A, B, C must be placed into slots 1, 2, 3. Conditions:

- A and B cannot share a slot.
- B and C cannot share a slot.
- A must occur before C.

Mathematical specification:

\[
a,b,c\in\{1,2,3\},
\]

\[
a\ne b,\qquad b\ne c,\qquad a<c.
\]

Variables and constraints state **what a valid result looks like**, without prescribing the order to try slots.

One solution is \(a=1,b=3,c=2\). Check: A and B differ; B and C differ; 1 < 2. This is **not a unique solution**: e.g. \(a=1,b=2,c=3\) is also valid.

### 9.2. Illustrative Imperative Solution

Using brute force manually:

~~~python
from itertools import product

slots = (1, 2, 3)

solutions = [
    (a, b, c)
    for a, b, c in product(slots, repeat=3)
    if a != b and b != c and a < c
]

assert (1, 3, 2) in solutions
assert (1, 2, 3) in solutions
~~~

Here we manually generate all tuples and filter. With more variables, the search space grows exponentially. A solver can use **constraint propagation**, **backtracking**, **branch-and-bound**, or other techniques to prune work. Yet the solver still runs algorithms, and large problems are not guaranteed to solve quickly.

### 9.3. SAT, SMT, and Optimization

- **SAT:** Find Boolean variable assignments making a propositional formula TRUE.
- **SMT:** Adds theories like integers, reals, bit-vectors, or arrays to satisfiability checking.
- **CSP:** Constraints over finite-domain variables, such as scheduling, graph coloring, resource allocation.
- **Optimization:** Find a valid solution minimizing or maximizing an objective function.

SAT example:

\[
(x\lor y)\land(\neg x\lor z).
\]

The author writes the formula; the solver seeks a satisfying Boolean assignment. \(x=\mathrm{TRUE}, y=\mathrm{FALSE}, z=\mathrm{TRUE}\) satisfies it.

If the goal is **minimizing exam slots** or **optimizing travel cost**, stating "no conflicts" is insufficient. Add an **objective function**; otherwise any feasible solution may be returned.

### 9.4. Unsatisfiable, Timeout, and Unknown Are Three Distinct Cases

A solver can return:

~~~text
SAT / FEASIBLE:
  A solution satisfying all conditions exists.

UNSAT / INFEASIBLE:
  Proven no solution exists within the model and scope.

UNKNOWN / TIMEOUT:
  Undetermined whether a solution exists under execution limits.
~~~

Naming and guarantees depend on the solver. **Timeout does not prove unsatisfiability.** This distinction matters greatly when using declarative solvers in real-world decisions.

### 9.5. Precision Needed When Specifying Constraints

For exam scheduling, you may also need:

- Courses having multiple sections with overlapping students.
- Room seating capacities.
- Proctors unable to supervise two rooms simultaneously.
- Unavailable time slots.
- Fairness regarding rest gaps.
- Travel time between campuses.

A solver knows nothing about unstated conditions. **The system can only find good solutions for the model supplied**, not infer every real-world constraint automatically.

## 10. User Interfaces: Describing UI as a Function of State

In UI development, declarative approaches ask: "Given the current state, what **should the UI look like**?" rather than "find DOM node X, remove button A, insert button B, change color C step by step."

### 10.1. HTML and CSS Descriptions

HTML describes content structure; CSS describes presentation rules:

~~~html
<section class="course-card">
  <h2>Introduction to Computer Science</h2>
  <p>6 lessons completed</p>
</section>
~~~

~~~css
.course-card {
  border: 1px solid #aaa;
  padding: 1rem;
  border-radius: 0.75rem;
}

.course-card h2 {
  font-size: 1.25rem;
}
~~~

Authors do not encode pixel-drawing commands. The **browser** combines DOM, CSS rules, viewport size, and environment to compute styles, layout, and painting.

However, HTML/CSS do not cover all application behavior: user events, asynchronous state, and data access still require executable code.

### 10.2. State-Driven UI and Render Functions

Illustrative React example:

~~~jsx
function CourseStatus({ completed, total }) {
  if (completed === total) {
    return <p>Course completed</p>;
  }

  return (
    <p>
      Completed {completed} of {total} lessons
    </p>
  );
}
~~~

The component describes **UI output matching props**, rather than finding a `<p>` tag and mutating `textContent`. The framework handles part of updating the view when data changes.

Conceptually:

\[
UI=render(State).
\]

If `render` is a pure calculation from state, identical state yields identical UI descriptions. This benefits testing and reasoning about UIs.

### 10.3. Event Handlers Still Update State

~~~jsx
import { useState } from "react";

function Counter() {
  const [count, setCount] = useState(0);

  return (
    <button onClick={() => setCount(c => c + 1)}>
      Clicks: {count}
    </button>
  );
}
~~~

Rendering describes the button from `count`, while `onClick` **requests a state update**. Declarative UI does not eliminate events or updates; it reorganizes the relationship between state and view.

Do not directly mutate the DOM outside the framework's management and assume the framework tracks it automatically. If a component manipulates the DOM directly, it must obey the platform's lifecycle and integration rules.

### 10.4. Side Effects in UI Belong in the Right Place

A UI may need to:

- Call an API to fetch course lists.
- Register listeners.
- Measure rendered element dimensions.
- Start or stop media playback.
- Emit analytics events.

These are **side effects or environment interactions**, not pure UI descriptions. Many frameworks provide effect or lifecycle hooks for this work. Understand re-run policies, cleanup, and request cancellation to avoid duplicate requests or updating with stale state.

**Declarative UI does not guarantee freedom from race conditions or side effects.**

### 10.5. CSS Is Also a Rule System with Priority

CSS is not merely a bag of completely independent "what" statements. Outcomes depend on **cascade, specificity, inheritance, source order, and media queries**. Conflicting rules targeting one property require resolution rules.

Thus learning declarative CSS still requires understanding **execution and priority rules** to know why a layout renders as it does.

## 11. Desired-State Configuration and Reconciliation Loops

Another area using declarative specifications is **infrastructure and distributed systems management**. Operators declare a **desired state**; a controller or planner tries to drive observed reality toward that state.

### 11.1. Kubernetes Example

A YAML manifest describing a Deployment with three replicas:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: course-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: course-api
  template:
    metadata:
      labels:
        app: course-api
    spec:
      containers:
        - name: api
          image: example/course-api:v1
          ports:
            - containerPort: 8080
~~~

The manifest does not list "launch container 1 on node X; wait N seconds for container 2; run script Y if a machine dies." It declares **three desired replicas** with container specs. The controller strives to maintain the matching state per cluster resources and policies.

This is a syntactic illustration; the image name is an example placeholder, not instructions to deploy a real artifact.

### 11.2. Reconciliation: Comparing Desired and Observed State

~~~text
Desired State:
  replicas = 3

Observed State:
  running replicas = 2
        |
        v
Controller checks diff
        |
        v
Requests creating one replica
        |
        v
Observes new state
        |
        +------> repeats while diff remains
~~~

This loop still has **execution ordering and side effects**: creating or deleting resources produces real changes. The declarative aspect lies in users mainly specifying the **target state**, not every recovery step.

### 11.3. Desired Does Not Guarantee Achieved

When requesting three replicas, a cluster may run only two due to:

- Insufficient CPU/RAM or quota limits.
- Image pull failures.
- Permission or scheduler policies blocking placement.
- Pods starting yet failing health checks.
- Network or storage outages.

Therefore distinguish **desired state**, **observed state**, **ready state**, and **healthy state**. A valid declarative config file does not prove the system has achieved operational goals.

### 11.4. Infrastructure as Code

Infrastructure tools use declarative configs to describe resources and dependencies; the tool diffs current vs. target states and plans create/update/delete operations.

Mental workflow:

~~~text
Version-controlled configuration
        |
        v
Syntax and policy validation
        |
        v
Compute change plan (plan)
        |
        v
Review risks, permissions, and costs
        |
        v
Apply changes when approved
        |
        v
Monitor actual state, drift, and errors
~~~

Never "auto-apply" just because a config looks simple. Changes can destroy data, incur costs, alter networking, or cause outages; reviewing plans and operational policies is essential.

### 11.5. Drift and Reconciliation Limits

**Drift** occurs when actual state diverges from declared/managed state, e.g., someone edits a resource manually outside the workflow. Tools can detect some drift and propose remediation.

Yet not every divergence auto-heals; unmanaged resources, irreversible changes, or network partitions can prevent controllers from observing or acting. Declaring desired state demands **responsible observation and execution mechanisms**, not magic turning configs into reality.

## 12. Build Systems: Declaring Dependency Relationships

A build tool can accept declarations of **which outputs depend on which inputs**. The tool then determines a valid execution order rather than making the author script every step manually in every scenario.

### 12.1. Dependency Graph

Suppose:

~~~text
source files
     |
     v
Compile core
     |
     +------------+
     |            |
     v            v
Compile UI     Compile tests
     |            |
     +------v-----+
            |
            v
         Package
~~~

A task runs only after the prerequisites it depends on. This forms a **directed graph**; if it is a DAG, a topological order yields a valid execution sequence. Independent tasks can run in parallel.

### 12.2. Makefiles Combine Declarations and Imperative Commands

~~~make
app: main.o util.o
	cc main.o util.o -o app

main.o: main.c util.h
	cc -c main.c

util.o: util.c util.h
	cc -c util.c
~~~

Dependency lines like **`app: main.o util.o`** express required relationships before building `app`. Yet the compiler command lines are **imperative** actions carrying out the build.

Makefiles illustrate a hybrid system: **declarative dependencies** paired with procedural **artifact-building commands**. This fits naturally because the declarative abstraction chosen is the dependency graph among build targets.

### 12.3. Conditions for Correct Incremental Builds

If the tool sees unchanged inputs and existing outputs, it can skip a task. Correctness relies on **declaring all dependencies** and how the tool detects changes (timestamps, content hashes, or other rules).

If a compile step reads an undeclared hidden config file, checking only source files can miss changes and reuse stale artifacts incorrectly. **Declarative descriptions must provide complete dependency information** so the runner can reason accurately.

### 12.4. Not Every Workflow Is a Simple DAG

Pipelines with loops, asynchronous feedback, or runtime-changing conditions may need richer models than static DAGs. Treating every workflow as a simple dependency graph can omit retry semantics, timeouts, transaction compensation, and event ordering.

Declaring dependencies is powerful, yet the **model must be expressive enough** for the problem.

## 13. Schemas, Data Rules, and API Contracts

A database schema or API specification also carries declarative elements: it states **what valid data must look like**.

### 13.1. Database Constraints

~~~sql
CREATE TABLE course_progress (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    completed_lessons INTEGER NOT NULL,
    total_lessons INTEGER NOT NULL,
    CHECK (completed_lessons >= 0),
    CHECK (total_lessons >= 0),
    CHECK (completed_lessons <= total_lessons),
    PRIMARY KEY (student_id, course_id)
);
~~~

`CHECK` constraints state **business invariants** rows must satisfy, instead of scattering validation logic across every update site.

However, SQL constraints have specific NULL handling rules; here columns in `CHECK` are `NOT NULL` to avoid conditions evaluating to `UNKNOWN` on missing values. Rules involving cancelled courses, student permissions, and lesson totals from a `course` table need additional design/validation.

### 13.2. JSON Schema and Validity

A simplified schema:

~~~json
{
  "type": "object",
  "properties": {
    "student_id": { "type": "integer", "minimum": 1 },
    "course_ids": {
      "type": "array",
      "items": { "type": "integer", "minimum": 1 }
    }
  },
  "required": ["student_id", "course_ids"],
  "additionalProperties": false
}
~~~

The schema describes acceptable object shapes without scripting step-by-step validation code. Different validator libraries may use different strategies, yet must enforce the schema's meaning.

Note:

- **required** demands field presence; **nullable** is a separate condition.
- An empty array is valid because `minItems` is not set.
- Duplicate IDs in the array are allowed because `uniqueItems` is absent.
- A valid integer `course_id` does not guarantee the course actually exists.
- Rules like "only enroll in open courses" must be verified in business logic or against related data.

### 13.3. Declarations Do Not Guarantee Authorization

Type and schema declarations reject malformed data, yet do not determine **whether the caller has permission to perform the operation**. Authentication, resource-level authorization, rate limiting, and security policies are still required.

For example, a schema-valid score update must still be rejected if the caller lacks authority to write to the DB. A secure declarative system requires both **accurate constraints and policy enforcement**.

### 13.4. Contract and Implementation Are Two Layers

One can state:

~~~text
Contract:
  Input: validated list of scores
  Output: average of present scores
  Missing: do not turn into 0
  Empty: return None if no valid scores

Implementation:
  Validate input
  Filter out None values
  Sum and divide per arithmetic rules
~~~

The contract states **conditions that must hold**; the implementation states **how to compute it**. Both complement each other. A clear specification does not magically generate complete programs in all cases, yet it establishes the standard against which programs are verified.

## 14. Correctness: Sound Specification and Sound Implementation Are Two Requirements

Declarative programming encourages stating **required output conditions**, yet does not ensure the specification reflects the real problem. If the stated goal is wrong, a solver will faithfully execute the wrong goal.

### 14.1. Preconditions and Postconditions

Given an operation taking n integers and returning the maximum element, a specification must clarify the input domain:

\[
n\geq1,\qquad A=(a_1,\ldots,a_n).
\]

Output m must satisfy:

\[
m\in A
\quad\land\quad
\forall x\in A,\ x\leq m.
\]

This describes **what is true** about the result. One implementation might loop tracking `max`; another calls a library `max`; another uses aggregation.

For empty A, \(m\in A\) cannot hold. The spec must decide whether to raise an error, return Option/None, or follow another rule; never silently return 0 if 0 might not be in the data.

### 14.2. Reasoning from Specification to Algorithm

An imperative loop finding max can be proved via the invariant:

\[
m_k=\max(a_1,\ldots,a_k).
\]

Initialize `m1 = a1`; each step sets \(m_{k+1}=\max(m_k,a_{k+1})\); upon termination `mn` satisfies the postcondition.

When using a declarative expression like `max(A)`, verification shifts to the **library's contract**: what input domain does `max` accept, how does it handle ordering, NaNs, or comparison types? Shorter syntax does not remove the need to understand contracts.

### 14.3. Result Equivalence Differs from Observational Equivalence

Two programs can return identical lists yet differ in:

- Element order.
- Callback and logging invocations.
- Timing of HTTP requests.
- Failure modes and completion times.
- Persisted DB state.
- Allocated or released resources.

When replacing a loop with `map`/`filter`, or replacing one query with an optimized equivalent, ask **what kind of equivalence** is required.

If output is a set, order may not matter; if it is a log or displayed table, order may be part of the contract.

### 14.4. Desired Results Can Be Relations, Not Just Single Values

In access-control rules, one might state:

\[
Allowed(u,r)\iff
Role(u)=Instructor
\land Owns(u,r).
\]

This states user u has access to resource r iff u has role `Instructor` and owns r per the illustrative rule. Real applications may have richer policies requiring models for admins, class groups, and revoked permissions.

A logic engine returning `TRUE` for `Allowed` does not **block unauthorized writes** if an endpoint skips checking that result before writing. Both the specification and **policy enforcement point** matter.

### 14.5. Property Testing Helps Verify Specifications

A declarative spec can generate **test properties**. For filtering even numbers:

~~~python
def even_numbers(values: list[int]) -> list[int]:
    return [x for x in values if x % 2 == 0]


data = [3, 4, 4, 7, 10]
result = even_numbers(data)

assert all(x % 2 == 0 for x in result)
assert result == [4, 4, 10]
~~~

`all` checks only that every output is even; it does not prove **no even numbers were dropped** or **no extra numbers were added**. Order and multiplicity preservation per spec must also be checked. This illustrates why a few true conditions do not automatically make a **complete specification**.

## 15. Performance, Complexity, and Limits of Automatic Optimization

High-level result descriptions help engines choose good strategies, yet there is no universal rule that "declarative is faster than imperative" or vice versa.

### 15.1. Same Result, Multiple Plans

To find vertices reachable from A in a graph:

~~~text
Desired result:
  R = vertices v with a path from A to v.
~~~

Execution options include:

- BFS with adjacency lists: \(O(V+E)\) for full traversal.
- DFS with adjacency lists: \(O(V+E)\).
- BFS on a dense adjacency matrix: \(O(V^2)\) worst case.
- Datalog rule engine computing transitive closure across derivation rounds.
- A prebuilt reachability index.

Each returns the same **vertex set** yet has different initialization costs, memory usage, and update characteristics. The logical reachability formula itself **does not fix the solver's Big-O**.

### 15.2. Complexity of Declarative Expressions Depends on Primitives

~~~python
result = sorted(x for x in values if predicate(x))
~~~

Standard analysis:

- Scanning n items and evaluating `predicate(x)`: \(O(n\cdot C_P)\) where each predicate check costs \(C_P\).
- If k items are selected, comparison-based sorting typically costs \(O(k\log k)\) comparisons.
- Output memory holds k items, plus implementation-dependent overhead.

If `predicate` hits a DB or processes huge strings, you **cannot** assume \(C_P=O(1)\). If sort keys involve expensive computation, key-extraction costs per API semantics must also be included.

Thus short code does not imply low cost.

### 15.3. Common Declarative Performance Traps

- **N+1 queries:** An application loop fires one DB query per row instead of a JOIN or batch query.
- **Full-dataset aggregations:** `COUNT` or `ORDER BY` over huge sets when only a subset is needed.
- **Recursive logic deduction:** Missing domain bounds or suitable evaluation strategies.
- **Combinatorial optimization:** Solution spaces exploding rapidly in variable count.
- **Excessive UI re-renders:** One state change triggers recalculating too many elements.
- **Thrashing reconciliation:** Unstable configs or controllers continuously trying to reach an unreachable state.

The fix is usually not "abandon declarative style," but **narrowing specifications, adding data constraints, optimizing structures, profiling plans, or switching strategies**.

### 15.4. Correct Results Are Not Enough If Too Slow

A query returning the right answer in 15 seconds misses a 200 ms SLA. A solver finding the optimal schedule while exhausting RAM is unusable in production. A controller enforcing desired state by constantly deleting and recreating resources disrupts service.

**Non-functional requirements** like tail latency, throughput, memory budgets, reliability, and security must be verified alongside logical result specs.

### 15.5. When Execution Plans Need Tuning

Declarative platforms often allow:

- Adding indexes or statistics.
- Configuring partitioning and parallelism.
- Changing storage strategies.
- Setting solver timeouts.
- Assigning task priorities.
- Specifying caching and batching.

These tools **add control** without breaking the declarative model. Yet overly engine-specific hints can hinder portability across platforms.

## 16. Side Effects, Ordering, and Determinism

Declarative programming usually describes **relationships among data**. When programs write to DBs, emit messages, read clocks, or interact with users, side effects require dedicated contracts.

### 16.1. Same Result Does Not Mean Same Execution Trace

~~~python
events = []

def emit(x: int) -> int:
    events.append(x)
    return x * 2

result = list(map(emit, [1, 2, 3]))

assert result == [2, 4, 6]
assert events == [1, 2, 3]
~~~

If an optimizer assumed callbacks were pure, it might defer or split work; yet `emit` causes ordered side effects. Safe frameworks must specify **rules for side-effecting callbacks**. Never rely on an execution order unless the contract guarantees it.

### 16.2. Pure Queries and Writes Have Different Properties

A `SELECT` against fixed data can be viewed as computing a result from a data snapshot. `UPDATE`, however, mutates tables; sending an email or charging money certainly cannot be viewed as pure value computation.

Side-effect specifications should state:

- Which state is modified?
- When is it considered successful?
- On partial failure, is there a rollback?
- On retry, can duplicate effects occur?
- Which effects must be strictly ordered?

Declaring "an order must be PAID" does not mean firing a single `PAID` write and ignoring failure modes.

### 16.3. Idempotency Depends on Observation Scope

Setting `published=true` can be idempotent on the column's final value: calling twice leaves `published=true`. Yet if each call also **sends an email**, it sends two duplicate emails.

Therefore:

\[
F(F(s))=F(s)
\]

is meaningful only after defining **what effects F and state s include**. Over networks, idempotency keys, deduplication, version checks, or transactions are needed as required.

### 16.4. Concurrency and Consistency

A declarative orchestrator may run independent tasks in parallel. Yet if two tasks update the same record, race conditions or lost updates occur.

For instance, two requests read stock 10, each subtracts 3, and both write 7. The final value is 7 even though both orders succeeded, whereas after two truly successful transactions stock should be 4.

A pure function computing 7 from 10 and 3 is **individually right**. The bug lies in the **racing read–modify–write**. Transactions, conditional updates, or suitable consistency mechanisms are needed.

### 16.5. Reproducibility Requires Complete Inputs

If a pipeline depends on:

- Current wall-clock time.
- A changing database.
- A random source.
- Uncommitted row ordering.
- Library versions or environment config.

then "the same query or expression" can yield different outputs. Reproducibility requires **input snapshots/versions**, seeds and arithmetic rules, deterministic tie-breakers, or clear consistency contracts.

## 17. Debugging and Observing Declarative Systems

One challenge with declarative layers is that **source code states the goal** while detailed execution lives inside frameworks or solvers. When outputs are wrong or slow, we need to know which layer to inspect.

### 17.1. Five Layers of Debugging Questions

~~~text
1. Business intent:
   Is the goal specified accurately?
        |
        v
2. Declarative specification:
   Are the query/rules/schema/desired state right?
        |
        v
3. Execution strategy:
   What did the plan, optimizer, solver, or scheduler choose?
        |
        v
4. Runtime environment:
   What are the data, resources, network, permissions, and configs?
        |
        v
5. Observable outcome:
   What are the outputs, logs, latencies, and final state?
~~~

Seeing "clean" SQL does not prove input tables are clean; seeing valid YAML does not prove pods run; seeing a nice UI component render does not prove the backend saved data.

### 17.2. SQL: Inspect Plans and Input Data

When rows are missing:

- Check `JOIN` conditions.
- Check whether `WHERE` accidentally drops NULLs or unmatched `LEFT JOIN` rows.
- Check whether `COUNT(*)` and `COUNT(column)` were confused.
- Check whether `DISTINCT` collapsed rows unintentionally.
- Check `ORDER BY` if order is required.

When too slow: inspect `EXPLAIN`, indexes, estimated vs. actual rows, I/O metrics, and statistics. **Never rewrite a query just for speed if it alters result semantics.**

### 17.3. Solvers: Inspect Status and Constraints

If a solver reports unsatisfiable, constraints may conflict. Some tools support **unsat cores** or constraint diagnostics. If a solver times out, distinguish "not yet solved" from "proven no solution exists."

If output satisfies constraints yet surprises users, check **which objectives were left unstated** and which constraints permit multiple solutions.

### 17.4. UI: Observe Props, State, and Effects

If stale UI fails to update:

- Did state actually change?
- Did the component receive new props?
- Was data mutated in place so the framework missed the change per its rules?
- Did an older async request return after a newer one?
- Did an effect re-run unexpectedly or miss cleanup?

Observe both **application state** and **side effects**, not just the declarative view markup.

### 17.5. IaC: Plans and Observed State

If a Deployment requests three replicas yet only one is ready, check:

- Were desired replicas applied to the right resource?
- Does the controller see the resource?
- Does the scheduler have enough capacity?
- Are pods running unready or failing image pulls?
- Are permissions, networking, or storage policies blocking operation?

Syntactically valid manifests answer only the first layer; real state requires inspecting **telemetry, logs, events, and status**.

## 18. When to Choose Declarative, Imperative, or Hybrid?

### 18.1. Scenarios Favoring Declarative Style

**Data querying:** Specifying result sets, joins, filters, and aggregations that a DB engine can optimize.

**Rules/constraints:** Describing satisfaction conditions when search is complex and a suitable solver exists.

**State-driven UI:** Expressing rendered output as a function of current state instead of manual DOM edits.

**Desired-state infrastructure:** Describing target state and letting controllers reconcile over time.

**Build dependencies:** Letting tools infer task order and skip unnecessary rebuilds.

**Data pipelines:** Expressing filters, transforms, and aggregations independently of loop mechanics.

### 18.2. Scenarios Still Requiring Detailed Imperative Control

- Hardware drivers, real-time algorithms, or tightly bounded I/O handling.
- Transformations with mandatory ordered side effects.
- Specialized algorithms that declarative languages cannot express cleanly.
- Complex transaction orchestration, compensation, and network protocols.
- Low-level optimization in memory, CPU, SIMD, or custom data structures.

Even so, a real-time system can use declarative schemas for configuration, and an SQL application still handles errors imperatively. **Both styles coexist across layers.**

### 18.3. Choosing Based on Responsibility Boundaries

A division of boundaries:

| Concern | Declarative layer | What still needs implementation |
| --- | --- | --- |
| Queryable data | `SELECT`/`JOIN`/`GROUP` conditions | Indexes, transactions, connections, permissions |
| Business rules | Invariants, constraints, transition tables | Input validation, DB writes, error handling |
| UI | Render from state | Interaction, API calls, effects, lifecycle |
| Infrastructure | Resources and desired state | Controllers, monitoring, rollbacks |
| Builds | Dependencies and targets | Compilers, artifact generators |
| Optimization | Objective function and feasible domain | Solvers, limits, result verification |

Where to draw the line between declarations and explicit algorithms depends on **abstraction level and platform capabilities**. Good design optimizes for **understandability, correctness, and operability**, rather than chasing a style label.

## 19. End-to-End Scenario: Student Progress Table

To see declarative and imperative working together, we build a feature **showing how many courses each student has completed**.

### 19.1. Exact Business Requirements

The system has:

- Table `students`: `student_id` and `full_name`.
- Table `enrollments`: `student_id`, `course_id`, and `status`.
- Status `COMPLETED` means a completed enrollment.
- One student may have multiple historical records for the same `course_id`.

Requirements:

1. List **every student**, including those with zero completed courses.
2. Each student appears on **exactly one row**.
3. `completed_count` is the number of **distinct `course_id`s** with a `COMPLETED` record.
4. Sort descending by `completed_count`; break ties ascending by `student_id`.
5. If the DB cannot be read, **do not pretend the result is an empty list**.
6. Do not expose information for students the caller lacks permission to view.

This is a declarative specification of **permitted outputs**, far clearer than "show progress."

### 19.2. Illustrative Data

Table `students`:

| student_id | full_name |
| ---: | --- |
| 1 | An |
| 2 | Bình |
| 3 | Chi |

Table `enrollments`:

| student_id | course_id | status |
| ---: | ---: | --- |
| 1 | 10 | COMPLETED |
| 1 | 10 | COMPLETED |
| 1 | 11 | COMPLETED |
| 1 | 12 | IN_PROGRESS |
| 3 | 10 | COMPLETED |

Student An has three `COMPLETED` **records** yet only **two distinct completed courses**. Bình has no enrollment records; Chi has one completed course.

Expected output:

| student_id | full_name | completed_count |
| ---: | --- | ---: |
| 1 | An | 2 |
| 3 | Chi | 1 |
| 2 | Bình | 0 |

The spec must not confuse `COUNT(*)` with `COUNT(DISTINCT course_id)`, nor drop Bình for lacking enrollment records.

### 19.3. Declarative Query

~~~sql
SELECT s.student_id,
       s.full_name,
       COUNT(DISTINCT e.course_id) AS completed_count
FROM students AS s
LEFT JOIN enrollments AS e
  ON e.student_id = s.student_id
 AND e.status = 'COMPLETED'
GROUP BY s.student_id, s.full_name
ORDER BY completed_count DESC, s.student_id ASC;
~~~

Assuming `e.course_id` is non-NULL in valid records, `DISTINCT` counts each course once per group. Putting `COMPLETED` inside `LEFT JOIN`'s `ON` retains Bình; `COUNT(DISTINCT e.course_id)` evaluates to 0 when no `course_id` matches.

The query describes the result yet **does not prescribe** whether the DB uses indexes, hash aggregates, or sorts. The DB decides the plan.

### 19.4. A Reference Algorithm in Python

To verify semantics on small data, write an explicit imperative reference:

~~~python
students = [
    {"student_id": 1, "full_name": "An"},
    {"student_id": 2, "full_name": "Bình"},
    {"student_id": 3, "full_name": "Chi"},
]

enrollments = [
    {"student_id": 1, "course_id": 10, "status": "COMPLETED"},
    {"student_id": 1, "course_id": 10, "status": "COMPLETED"},
    {"student_id": 1, "course_id": 11, "status": "COMPLETED"},
    {"student_id": 1, "course_id": 12, "status": "IN_PROGRESS"},
    {"student_id": 3, "course_id": 10, "status": "COMPLETED"},
]

completed_by_student = {
    student["student_id"]: set()
    for student in students
}

for enrollment in enrollments:
    if enrollment["status"] == "COMPLETED":
        sid = enrollment["student_id"]
        completed_by_student[sid].add(enrollment["course_id"])

report = [
    (
        student["student_id"],
        student["full_name"],
        len(completed_by_student[student["student_id"]]),
    )
    for student in students
]

report.sort(key=lambda row: (-row[2], row[0]))

assert report == [
    (1, "An", 2),
    (3, "Chi", 1),
    (2, "Bình", 0),
]
~~~

This assumes every `enrollment.student_id` exists in `students`; orphan foreign keys raise errors on dict lookup. That may be desired for clean internal data; real ingestion pipelines need explicit reject/quarantine policies.

The Python snippet expresses **a concrete plan**: build a map of sets, scan enrollments, build report, sort. It serves as a test reference for SQL output without implying identical semantics across all type, NULL, or collation edge cases unless modeled explicitly.

### 19.5. Comparing Output Logic and Cost

| Factor | Declarative SQL | Reference Python |
| --- | --- | --- |
| Distinct course spec | `COUNT(DISTINCT e.course_id)` | Set of `course_id` |
| Retain students without enrollments | `LEFT JOIN` from `students` | Initialize dict for every student |
| Ordering | `ORDER BY` with tie-breaker | `sort` by `(-count, id)` |
| Execution mechanism | DBMS chooses plan | Code chooses dict, set, list, sort |
| Data source | DB tables and transactions | Data already loaded in memory |
| Risks | JOIN, NULL, plan, DB permissions | RAM, orphan records, aliasing/mutation |
| Complexity | Depends on plan and indexes | Depends on student count, enrollment count, output rows |

Both shine in their respective scopes. SQL suits data living in a DB where aggregation happens close to storage; Python suits bespoke logic, quick tests on small sets, or cross-environment reuse.

### 19.6. API and UI: Connecting Multiple Declarative Layers

If an endpoint returns:

~~~json
[
  {"student_id": 1, "full_name": "An", "completed_count": 2},
  {"student_id": 3, "full_name": "Chi", "completed_count": 1},
  {"student_id": 2, "full_name": "Bình", "completed_count": 0}
]
~~~

the UI can render the table declaratively from this data. When the DB is unreachable, the endpoint needs a structured error state; **never return `[]`** if users would misread it as zero students.

Where authorization applies, queries must filter viewable records or pass through a policy enforcement layer. Functional specs saying "all students" must be **bounded by caller permissions**.

### 19.7. What Happens When Data Changes?

Suppose a student completes a course while the query runs. Does the report reflect it? The answer depends on snapshot/transaction isolation, read timing, and consistency models.

A UI might also show stale data due to caching or an older request arriving after a newer one. Therefore, **a declarative query accurate to a snapshot** does not automatically mean users always see instantaneous live updates.

This bridges declarative style with DBMS internals, networking, concurrency, and API design.

## 20. Process for Writing a Useful Declarative Specification

**Step 1 — Write a verifiable goal sentence.** Not just "matching list," but "every student with `completed_count` counting distinct `course_id`s, including students with count 0."

**Step 2 — Specify domains and data types.** Set or list? Ordered? Duplicates allowed? Nullable or missing records possible?

**Step 3 — Separate hard constraints from soft preferences.** Hard invariants must always hold; optimization targets like low latency or short distance are secondary objectives.

**Step 4 — State relations or invariants.** E.g., "each course counts once," "each task runs only after its dependencies," "an order cannot be both CANCELLED and PAID."

**Step 5 — Decide whether multiple valid results are acceptable.** If multiple solutions exist, specify whether determinism, ordering, tie-breaking, or optimality is required.

**Step 6 — Pick the right tool.** SQL for relational data, functional pipelines for transformations, Datalog/Prolog for rules, solvers for constraints, UI frameworks for state-driven rendering, controllers for desired state.

**Step 7 — Check the spec on small examples.** Include normal, empty, duplicate, missing, unsolvable, and invalid cases; write expected outputs by hand.

**Step 8 — Define side-effect boundaries.** Does the specification merely compute a result or also mutate DBs, send messages, or provision resources? Are rollbacks or retries needed?

**Step 9 — Define consistency and timing.** Which snapshot is read? How fresh? Can data change mid-run? Does a controller guarantee eventual convergence to desired state?

**Step 10 — Review execution plans and resources.** Measure time, memory, row counts, query counts, I/O, and solver iterations. Add indexes or switch models if needed.

**Step 11 — Verify results and invariants.** Use small tests, property tests, reference implementations, and check final states and error paths; do not rely solely on no exceptions being thrown.

**Step 12 — Document limitations.** Note input domains, unsupported cases, solver bounds, performance assumptions, access controls, and side effects so others do not overgeneralize.

### 20.1. Short Specification Template

~~~text
Feature name:
Goal:
Inputs / sources:
Data types and domains:
Null / missing / empty semantics:
Desired output:
Ordering and duplicate policy:
Constraints / invariants:
Multiple solutions? If so, selection criteria:
Side effects:
Consistency / snapshot model:
Error conditions, timeouts:
Time and memory budgets:
Execution engine:
Verification / tests:
~~~

This template prevents a common failure: concise declarative code with an **unspecified data contract**, forcing the runtime to operate on unstated assumptions.

## 21. Common Misconceptions

| Misconception | Why it is wrong or incomplete | Accurate understanding |
| --- | --- | --- |
| "Declarative means no algorithms" | Solvers and runtimes still run algorithms | Authors just don't spell out all steps |
| "Declarative means no loops" | Execution may use iteration/recursion | Focus is describing outputs/relations |
| "Declarative is always pure and side-effect-free" | SQL `UPDATE`, IaC apply, UI effects mutate state | Declarativeness and purity are orthogonal axes |
| "SQL is always faster than imperative code" | Depends on query plans, indexes, data | Measure and optimize per workload |
| "Queries without `ORDER BY` keep stable order" | DBs make no order guarantees unless specified | Use `ORDER BY` and tie-breakers |
| "SQL is a mathematical set so no duplicates exist" | Default SQL usually uses bag semantics | Use `DISTINCT` only when business rules demand it |
| "`LEFT JOIN` keeps all rows regardless of `WHERE`" | `WHERE` can filter out unmatched rows | Place conditions where semantics dictate |
| "`NULL` equals 0 or empty set" | `UNKNOWN` differs from `KnownEmpty` | Document missing/null/empty contracts |
| "Declaring constraints makes a solver find a unique answer" | Multiple answers or none may exist | State selection criteria or objective functions |
| "Solver timeout proves no solution exists" | Unfinished search differs from proven infeasible | Distinguish `UNKNOWN`, `UNSAT`, `SAT` |
| "Datalog assumes source data is complete" | Negation rules and data assumptions vary | State closed-world vs. open-world semantics |
| "`map`/`filter` are always side-effect-free" | Callbacks can mutate state | Inspect callback contracts |
| "Defining a generator runs everything immediately" | Generators are lazy and single-pass | Distinguish pipeline definition from execution |
| "React render is declarative so event handlers don't mutate" | State and effects still change | Separate rendering from side effects |
| "Kubernetes `replicas=3` guarantees three ready pods" | Resource limits, image errors, schedulers can block it | Distinguish desired, observed, ready |
| "Makefiles are purely imperative" | Dependency graphs are declarative | Systems often mix paradigms |
| "Valid schema makes an API secure" | Lacks authz, referential checks, rate limits | Pair schemas with security policies |
| "Passing one example proves correctness" | May miss empty, duplicate, or missing inputs | Use specs and boundary tests |
| "Shorter code means lower complexity" | Library functions and solvers hide costs | Analyze primitives and execution plans |
| "Applying desired state achieves it immediately" | Effects can be async and fail | Monitor status, errors, and reconciliation |

## 22. Practice Exercises and Solutions

### Exercise 1 — Two Ways to Express the Same Goal

Given `[5,2,8,1,4]`, write an imperative version and a more declarative version returning even numbers in ascending order, keeping duplicates if any.

**Sample solution:**

~~~python
values = [5, 2, 8, 1, 4]

imperative = []
for x in values:
    if x % 2 == 0:
        imperative.append(x)
imperative.sort()

declarative = sorted(x for x in values if x % 2 == 0)

assert imperative == declarative == [2, 4, 8]
~~~

The second version hides list construction/iteration inside primitives. Both still run algorithms and satisfy the same spec.

### Exercise 2 — SQL and Result Ordering

Someone writes `SELECT title FROM courses WHERE level='BEGINNER'` and assumes output is always sorted by `title` because the first run happened to appear sorted. Is that right?

**Answer:** No. Without `ORDER BY`, row order is not guaranteed. If ascending title order is required, add `ORDER BY title ASC` plus a unique tie-breaker if deterministic ordering on duplicate titles is needed.

### Exercise 3 — `COUNT(*)` vs. `COUNT(DISTINCT)`

Table `enrollments` has three `COMPLETED` rows for one student with `course_id` values `[10,10,11]`. What are the completion-record count and distinct course count?

**Answer:** There are 3 records, yet only 2 distinct course IDs. Grouped `COUNT(*)` is 3; `COUNT(DISTINCT course_id)=2`. Choose based on whether **attempts** or **unique courses** are required.

### Exercise 4 — `LEFT JOIN` and Unenrolled Students

A query uses `students LEFT JOIN enrollments`, but filters with `WHERE enrollments.status='COMPLETED'`. What happens to students with zero enrollments?

**Answer:** Unmatched rows have `NULL` for `enrollments` columns; `WHERE` comparing `NULL` with `'COMPLETED'` yields `UNKNOWN`, dropping those rows. To retain students with zero completions, move the `COMPLETED` condition into `ON` and `COUNT` a non-NULL column appropriately.

### Exercise 5 — Is `map` Always Pure?

~~~python
history = []
result = list(map(lambda x: (history.append(x), x * 2)[1], [2, 3]))
~~~

Does this snippet have side effects? What are `result` and `history`?

**Answer:** Yes. The callback appends to `history`, so `history=[2,3]` and `result=[4,6]`. `map` syntax does not make a callback pure. This style is also hard to read; separate logging from calculation if needed.

### Exercise 6 — Generators and Execution Timing

~~~python
events = []
g = (events.append(x) or x for x in [1, 2])
~~~

Right after creating `g`, what is in `events`? What after `next(g)`?

**Answer:** Initially `events=[]` because the generator body has not run. After `next(g)`, `events=[1]` and the yielded value is `1` because `append` returns `None` and `or` evaluates to `x`. Further consumption appends `2`. Avoid side effects inside pipelines when platforms may defer execution.

### Exercise 7 — Logic and Paths

Given facts `edge(A,B)` and `edge(B,C)` with no direct edge `A→C`, does the rule "direct edge implies reachable; if `reachable(X,Y)` and `edge(Y,Z)` then `reachable(X,Z)`" derive `reachable(A,C)`?

**Answer:** Yes, via B, as a two-edge path. Without a reflexive rule, `reachable(A,A)` is not automatically derived merely from A being a vertex; decide whether transitive closure or reflexive–transitive closure is wanted.

### Exercise 8 — Solvers and Multiple Solutions

Given integers x,y from 1 to 3 with `x<y`, list solutions. To get the solution minimizing `x+y`, what must be added?

**Answer:** Solutions are `(1,2)`, `(1,3)`, `(2,3)`. To minimize the sum, add **objective function `minimize(x+y)`**, yielding `(1,2)`. Stating `x<y` alone does not tell the solver to optimize.

### Exercise 9 — SAT, UNSAT, and Timeout

A solver is given a 1-second timeout and returns `UNKNOWN`. Can you conclude no solution exists?

**Answer:** No. `UNKNOWN`/timeout only means no result was determined within the engine's resource limits. `UNSAT`/`INFEASIBLE` makes the stronger claim that the solver proved no solution exists under its model.

### Exercise 10 — State-Driven UI

Given state `completed=4` and `total=6`, a component renders "Completed 4 of 6 lessons." When `completed=6`, it shows "Completed." Why is this declarative?

**Answer:** The component describes UI as a function of state. The author does not script individual HTML tag edits as numbers change. Still, events updating `completed`, data fetching, and side effects must be managed cleanly.

### Exercise 11 — Desired State Differs from Observed State

A manifest requests `replicas=3`, yet cluster status reports `ready=1`. What conclusion is valid?

**Answer:** The system has not reached the desired number of ready replicas. A YAML file alone never proves the controller succeeded. Inspect scheduling, capacity, images, health checks, and events/status before diagnosing the cause.

### Exercise 12 — Build Dependencies

Target `app` depends on `core.o` and `ui.o`. Someone edits `ui.h` yet forgot to declare `ui.o` depends on `ui.h`. Why can incremental builds break?

**Answer:** The tool lacks information that `ui.o` must rebuild after `ui.h` changes. Missing dependency declarations reuse stale artifacts even though the rest of the Makefile is valid. Accurate build declarations are required for correct rebuild plans.

### Exercise 13 — Same Output, Different Side Effects

Function A returns 10; function B also returns 10 yet sends an email on every call. Can you replace B with A everywhere just because return values match?

**Answer:** No. If sending the email is required, substitution drops a necessary side effect. Equivalence must be judged by **observable behavior**, not return values alone.

### Exercise 14 — Sparse Graphs and Reachability Queries

A system stores one million vertices, each with only a few edges. To find vertices reachable from A, should you immediately build a million × million dense matrix to make declarative queries simpler?

**Answer:** Usually not, and it is memory-prohibitive. A full matrix has \(10^{12}\) entries; adjacency lists cost proportional to \(V+E\) for sparse graphs. Use BFS/DFS over adjacency lists or a rule engine with sparse storage. Evaluate query volume, indexing, build cost, and data structures.

### Exercise 15 — Is a Report Description Complete?

Is "display the best learners" enough to write a correct query?

**Answer:** Not yet. Define "best" by score, completed courses, average, or another metric; time range; handling missing scores; top-k vs. ties; tie-breaking order; and data access permissions. Declarative systems cannot guess missing business decisions.

### Exercise 16 — Testing a Filter

A function returns `[4,6]` when filtering even numbers from `[3,4,6]`. Is `assert all(x % 2 == 0 for x in output)` enough to prove correctness?

**Answer:** No. Returning `[]` vacuously satisfies `all` yet drops every result. Verify **completeness, no extraneous elements, multiplicities, and ordering** if required. Example and property tests must enforce the full specification.

### Exercise 17 — Missing Data and Reporting

Three students have completed course counts of 3, 0, and "unavailable due to DB error." Can you treat the third student as 0 to compute the report?

**Answer:** Not automatically. Zero is a **known result**, different from failed retrieval. Surface an error/unknown state or retry rather than turning unconfirmed data into empty results. Any default-filling policy must be explicitly documented with its statistical impact.

### Exercise 18 — Choosing Combined Styles

A service must (a) find `PAID` orders in a DB, (b) compute refund amounts, (c) record the refund transaction, (d) send a notification. Classify which parts suit declarative specs and which need side-effect execution.

**Hint:** (a) fits an SQL query; (b) can be a pure function calculating refund amounts per business rules; (c) is a DB write needing transactions/idempotency; (d) is a network or queue effect needing retries, tracking, and deduplication. Good architecture applies **multiple styles at appropriate responsibility boundaries**, rather than forcing the whole workflow into pure or purely declarative code.

## 23. Summary

**Declarative programming** focuses on **specifying desired outputs, true relationships, or target states**. Authors state conditions and rules, delegating part of execution selection to solvers, tools, or runtimes. **Imperative programming** highlights sequences of steps and explicit state updates. The two styles do not exclude each other; real programs commonly combine both.

SQL declares rows to query; `map`/`filter` describe transformations; Prolog/Datalog express inferential relations; solvers find solutions to constraints; UI frameworks render views from state; Kubernetes and IaC declare desired state; build tools infer execution order from dependency graphs. In every case, **algorithms and execution costs still exist**.

A good specification states **input types and domains, ordering, duplicates, NULLs, acceptable solutions, access permissions, error handling, and side effects**. Execution engines cannot invent unstated business rules. "Declarative" also never implies side-effect-free, automatically fast, unique results, or guaranteed achievement of desired state.

When designing systems, always separate three layers: **what must be true**, **which mechanism executes it**, and **how actual outcomes are verified**. This distinction underlies building software that is understandable, optimizable, testable, and reliable in operation.
