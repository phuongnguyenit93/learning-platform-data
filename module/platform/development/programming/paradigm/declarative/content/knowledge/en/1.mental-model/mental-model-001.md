# What Is Declarative Programming and What Does the Author Specify?

Declarative programming (*declarative programming*) is an approach to building programs by describing **the desired result, the rules that must be satisfied, or the desired state**. The author focuses on defining the meaning and conditions of the problem; a language, library, or engine decides the concrete execution strategy within the scope of the semantics it supports.

For example, when querying data, we can ask for "the total amount of paid orders per customer". We do not need to describe which file to open first, how to iterate through each row, which variable to accumulate into, or which sorting algorithm to use. The query describes the result set to be retrieved; the database management system chooses a plan to produce that result.

The core idea is not writing fewer lines. It is **putting the problem specification at the center and delegating execution orchestration to an appropriate mechanism**. That mechanism may be a query optimizer, a library runtime, a logic inference engine, a constraint solver, or a state controller.

## 1. Distinguishing What to Achieve from the Steps to Achieve It

A program typically must answer two groups of questions:

- **What needs to be true?** Which data is selected? What shape does the result have? Which rules must be satisfied? What state does the system need to reach?
- **How should it be executed?** In what order is data traversed? Which data structures are used? How is work divided across threads? What strategy is used to explore possibilities?

Imperative programming (*imperative programming*) typically expresses an explicit sequence of operations and control flow. Declarative programming typically expresses conditions, relations, or a target state. These are two ways of organizing thought, not two strictly separated boxes. A program can use SQL to declare a query and then use an imperative loop to process the results; a declarative library can also expose certain points that allow users to control how it runs.

Consider the same requirement: retrieve the names of customers who have paid orders, remove duplicate names, and sort them alphabetically.

An imperative style describes each step:

```java
Set<String> names = new TreeSet<>();

for (Order order : orders) {
    if (order.isPaid()) {
        names.add(order.customerName());
    }
}

List<String> result = new ArrayList<>(names);
```

The snippet explicitly states how to traverse the list, inspect each order, and use an ordered set to remove duplicates. A more declarative style describes a chain of transformations:

```java
List<String> result = orders.stream()
    .filter(Order::isPaid)
    .map(Order::customerName)
    .distinct()
    .sorted()
    .toList();
```

The pipeline specifies filtering, mapping, deduplicating, and sorting. The Java Stream runtime handles orchestrating the operations. Intermediate operations such as `filter`, `map`, `distinct`, and `sorted` form the pipeline; processing typically begins when a terminal operation such as `toList()` is invoked.

Both snippets have a similar goal, so one should not conclude that one style is always better. The imperative snippet exposes how data structures are used. The pipeline highlights the meaning of each transformation step. The choice depends on complexity, control requirements, readability, and the semantics that must be guaranteed.

## 2. What Does the Author Specify?

A good declarative specification needs to express enough information for the engine to understand the problem while avoiding unnecessary coupling to a specific algorithm. Depending on the application domain, a specification typically includes the following components.

### 2.1. Input Scope and Relevant Data

The author defines what data the system is allowed to consider: which tables, which element collections, which events, which variables, or which resources. If the input scope is unclear, the same rule can yield different results.

For instance, asking to "calculate revenue" is not clear enough. Revenue for which time period? Using created, delivered, or paid orders? Are refunded orders included? The specification must clarify the data scope and business definitions before the engine executes.

### 2.2. Result or Target State

The specification states what shape and meaning the output needs to have. It may be a set of records, a transformed list, a solution for variables, or a configuration that the system needs to reach.

For example, a query may request one row per customer along with the total value of paid orders. A deployment configuration may request that an application have three running replicas. These two requirements come from different domains, yet both describe what needs to be achieved rather than listing every operation to get there.

### 2.3. Conditions, Rules, and Relations

This part describes when data or a solution is considered valid. Conditions can be filters, relationships between entities, business rules, or logical expressions.

For example:

```sql
SELECT customer_id, SUM(amount) AS total_paid
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(amount) >= 1000000
ORDER BY total_paid DESC;
```

The query describes orders with status `PAID`, grouped by customer, keeping only groups with a total amount of at least one million, and sorting the results by total amount in descending order. It does not specify whether the database must scan the table, use an index, or combine data partitions using a particular algorithm.

### 2.4. Constraints and Invariants

Constraints define boundaries that a valid result must obey. An invariant is a condition that must always hold within the defined scope. For example, product quantity must be non-negative; a shift schedule must not assign one person to two overlapping shifts; total budget allocation must not exceed the allowed budget.

In a constraint problem, we can describe variable domains and conditions between variables:

```text
Variable x is an integer from 0 to 9.
Variable y is an integer from 0 to 9.
x + y = 10.
x < y.
```

This is an illustrative specification, not the syntax of a specific library. The author does not specify whether to try `x = 0` first or `x = 1` first. The solver finds an assignment that satisfies the constraints. There may be multiple solutions; there may also be no solution if the conditions conflict.

### 2.5. Observable Requirements: Ordering, Uniqueness, and Consistency

Not every execution detail needs to be stated, but requirements that affect the result must be specified clearly. For instance:

- If output order matters, specify the sorting criteria and how ties are handled.
- If each entity may appear only once, state the deduplication rule and define what makes two entities duplicates.
- If a single solution is required, add distinguishing conditions or a solution selection rule.
- If the result must be consistent at a point in time, specify the transaction boundary or data version to read.
- If time, time zone, locale, or rounding rules affect the result, state those conventions clearly.

For example, in SQL, if a query has no `ORDER BY`, the database makes no guarantee about the order of returned rows. The fact that data happens to appear in the same order across several runs does not make that order part of the specification.

### 2.6. Scope of Impact and Side Effects

The specification also needs to state whether the program only computes to return a result or is allowed to mutate external state. A typical `SELECT` query reads data; an update command can modify records. A pipeline transforming an in-memory list may have no side effects; an operation sending notifications or writing files does.

When there are external effects, it is necessary to specify which targets are modified, the conditions for modification, when changes are applied, and the behavior on failure or repeated runs. Requirements such as transactions, *idempotency*, and recoverability are often an important part of an operational specification.

## 3. The Same Declarative Thinking Across Domains

Declarative programming is not tied to a single syntax or technology. This way of thinking can be recognized across many ecosystems.

### SQL: Describing Relational Result Sets

With SQL, the author states the relevant tables and columns, filter conditions, joins, grouping, aggregations, and sorting requirements. The database management system analyzes the query, chooses a plan, and executes it.

For example, the same query can be executed by scanning a table or leveraging an index. The query author usually does not need to specify individual physical operations. The optimizer can change the plan when statistics or data change, as long as it still respects the semantics of the query.

### Java Stream: Describing Data Transformation Pipelines

Java Stream allows composing operations such as filtering, mapping, limiting, sorting, and grouping. The author expresses the desired result through a pipeline; the library orchestrates traversal and applies the operations.

However, Stream does not make all code inside it automatically declarative or safe. Lambdas can contain side effects; relying on execution order or mutating shared state can make a program hard to reason about, especially during parallel processing. Stateless and side-effect-free transformations are generally easier to reason about.

### Logic Programming: Describing Facts and Inference Rules

In logic programming, the author declares facts and rules to infer relationships. A Prolog-style example:

```prolog
parent(mai, an).
parent(an, binh).

grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).

?- grandparent(mai, Who).
```

The first lines state facts; the `grandparent` rule describes a relation inferred from two `parent` relations. The query asks to find the person `Who` satisfying that relation. The inference engine uses mechanisms such as unification and search to find solutions. This approach focuses on valid relations rather than manually implementing loops to traverse a relation tree.

### Constraint Programming: Describing Solution Domains and Conditions

In scheduling, assignment, or resource optimization problems, the author declares variables, value domains, and constraints. The solver finds one or more value assignments that meet the requirements. If optimization is needed, the specification can add an objective function, such as minimizing total cost or balancing workload.

An important point to remember is that "satisfying constraints" and "optimizing an objective" are two distinct requirements. A valid solution is not necessarily the best solution; the specification must state an optimization objective if the problem requires it.

### DSLs and Desired-State Configuration: Describing the Desired State

A *domain-specific language* (DSL) uses concepts and syntax suited to a domain. A deployment configuration might state that a service needs three replicas of an application version. The platform controller observes the current state, compares it against the desired state, and performs the changes needed to move the system toward that state.

Mock example:

```yaml
service:
  name: web
  image: example/web:v2
  replicas: 3
```

The YAML snippet above only illustrates the desired-state idea, not a complete manifest for a specific platform. It declares the service name, image version, and desired replica count. The controller is responsible for creating, replacing, or restarting resources when the actual state drifts from the requirement.

Systems of this type typically operate using a *reconciliation* loop. Therefore, the desired state is not necessarily reached immediately; the system takes time and may need to retry when errors occur or resources are not yet ready.

## 4. What Does the Engine Do After Receiving a Specification?

Declarative does not mean there are no algorithms. Algorithms still exist, but they usually reside in the engine or library. Depending on the technology, the process may include the following activities:

1. **Parsing and validation:** reading syntax, checking types, names, schemas, and validity conditions.
2. **Modeling the problem:** translating a query into a relational representation, a pipeline into a chain of operations, rules into an inference structure, or a configuration into a state model.
3. **Planning or solving:** choosing the order and method to execute operations, selecting a search strategy, or determining the required changes.
4. **Execution or reconciliation:** reading and transforming data, inferring results, finding solutions, or adjusting resources.
5. **Returning results and exposing effects:** returning a result set, reporting no solution, or recording applied changes.

This is a conceptual model for thinking, not a claim that every engine has exactly five stages or runs in the same order. An SQL optimizer, the Java Stream runtime, a constraint solver, and a deployment controller have very different internal mechanisms.

The specification author delegates part of the execution decisions to the engine. In return, the author must understand the language's guarantees: what is preserved, what is not guaranteed, and when results can change.

## 5. Why Must a Specification Be Clear Enough?

An engine can only obey what the language and specification actually prescribe. If the author omits an important condition, the engine may produce a syntactically valid result that does not match business intent.

**Missing filter condition:** "Calculate this month's revenue" does not state how to handle cancelled, refunded, or partially paid orders.

**Missing ordering:** "Get the first ten results" does not define which ten results if there is no stable sorting criterion.

**Missing solution selection rule:** a solver may return any solution out of many valid ones, depending on its search strategy.

**Missing effect-handling rule:** a task may send a notification twice if rerun after a connection loss without a deduplication mechanism.

Therefore, good declarative code is not simply as short as possible. It is a specification that states all conditions meaningful to the result and observable behavior while letting the engine choose execution details the user does not need to control.

## 6. Testing a Declarative Program

Because the focus lies on results and rules, testing should verify those directly:

- **Input/output example checks:** given a known dataset, does the result match the requirement?
- **Invariant checks:** do all results satisfy business conditions, such as no overlapping shift assignments?
- **Boundary checks:** how are empty data, a single element, boundary values, duplicate data, missing values, or invalid values handled?
- **Determinism checks:** when the same input is required to produce the same result, is there any dependence on unguaranteed ordering, system time, or external state?
- **Side-effect checks:** does the program modify only permitted resources? Does rerunning it cause unintended changes?
- **Performance and plan checks:** as data grows, does the engine choose an appropriate plan? Can we inspect query plans or execution metrics to find bottlenecks?

Testing for correct results is not enough to prove a program will always run fast or safely when external effects are involved. Operational characteristics relevant to real-world requirements must also be verified.

## 7. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| Declarative means there are no algorithms. | Algorithms are executed by the engine or library; the author does not necessarily specify every step. |
| Declarative is always shorter than imperative. | A specification can be long if many rules, constraints, or edge cases need to be stated explicitly. |
| Simply using a DSL or YAML produces a good declarative program. | Syntax is only the medium; what matters is the meaning of the specification and the execution mechanism behind it. |
| The engine always chooses the most optimal execution path. | The engine selects a plan within the limits of its algorithms, statistics, and supported optimization objectives; performance still needs measurement. |
| Ordering and side effects do not matter. | Ordering must be stated explicitly if it affects the result, and side effects must be controlled if the program mutates external state. |
| Declarative and imperative are mutually exclusive. | They are often combined within the same system at different layers. |

## 8. How to Self-Check a Specification

When reading or writing a piece of code, a query, or a configuration file, try answering these questions:

1. What is the final result or state to be achieved?
2. What is the data scope and what are the relevant inputs?
3. Which conditions, rules, and invariants define a valid result?
4. Are there requirements on ordering, uniqueness, consistency, or optimization?
5. What external effects is the engine permitted to produce?
6. Which parts are decided by the specification, and which parts are delegated to the engine?
7. Which examples or properties can be used to test the results and constraints?

If the answers focus on results, relations, rules, constraints, or desired state while traversal, scheduling, or orchestration is delegated to the engine, we are using declarative thinking. If specific operations and execution order must be prescribed step by step, that part is imperative. A real-world system usually combines both.

## Conclusion

Declarative programming is a way of expressing a problem through desired results and the conditions that define valid outcomes. The author is responsible for accurately describing the input scope, output, rules, constraints, observable requirements, and permitted effects. The engine takes responsibility for choosing the execution strategy within the semantic limits of that technology.

Understanding this boundary lets us read SQL, Java Stream, logic programs, constraint models, and desired-state configurations through the same question: **what does the specification say must be true, and which part of the execution is delegated to the engine?**
