# Relationships Between Declarative, Functional, Logic, and Constraint Programming

## 1. Four Concepts Answering Different Questions

Declarative programming focuses on describing **the desired result, the rules that must be satisfied, or the desired state**. The program author states what is true or must be achieved; the execution engine is responsible for selecting an appropriate computation strategy within the scope of semantics permitted by the language.

Functional programming, logic programming, and constraint programming are closely related to this approach, yet they are not four interchangeable names. They emphasize different facets:

- **Declarative** asks: *What result or state do we want?*
- **Functional** asks: *With which functions can we express data transformations, and how do we compose them?*
- **Logic** asks: *Which facts and rules allow inferring a conclusion?*
- **Constraint** asks: *Which conditions must hold simultaneously, and which solutions satisfy them?*

These approaches can appear together within a single system. An SQL query is declarative; expressions used to filter and transform data in the query can be functional in style; a rule system can infer facts; and a constraint solver can find a configuration satisfying conditions produced by the rule system.

## 2. Declarative Is a Way of Describing, Not a Single Algorithm

In an imperative program, the author usually describes a sequence of operations: initialize variables, iterate elements, check conditions, update state, and return a result. With a declarative style, the author states conditions or transformations at a higher conceptual level, delegating most of the execution strategy to an engine.

For example, a requirement to get the names of paid orders can be written in SQL:

```sql
SELECT customer_name
FROM orders
WHERE payment_status = 'PAID';
```

The query describes the result set to retrieve. It does not specify which loop to read each row with, which index to use, or whether to run the filter before or after another internal operation. The database management system parses the query, checks types and permissions, builds an execution plan, and may choose data access paths based on statistics and indexes.

The same requirement can be expressed imperatively:

```java
List<String> names = new ArrayList<>();
for (Order order : orders) {
    if ("PAID".equals(order.paymentStatus())) {
        names.add(order.customerName());
    }
}
```

The loop explicitly states how to traverse and accumulate the result. SQL lets the engine decide many of those details. However, declarative does not mean the program has no execution mechanism. Every result still must be computed with concrete algorithms and resources; the difference lies in which layer selects that algorithm and how many details the author controls.

The boundary is also not absolute. SQL has expressions, functions, joins, and sort order. An imperative program can invoke a declarative library. A DSL can allow a few control directives. Therefore, declarative and imperative are best viewed as two ends of a spectrum regarding the degree of control over execution.

## 3. Functional Programming: Declaring Transformations by Composing Functions

Functional programming views computation as the application and composition of functions. Common traits include first-class functions, higher-order functions, immutable data, pure functions, and limiting mutable state. Not every functional language enforces all of these traits, and a multi-paradigm language like Java can support functional style alongside imperative style.

A Java Stream example expressing the same requirement of filtering orders and extracting customer names:

```java
List<String> names = orders.stream()
    .filter(order -> "PAID".equals(order.paymentStatus()))
    .map(Order::customerName)
    .toList();
```

`filter` describes the condition for retaining elements; `map` describes converting each order into a customer name; `toList` requests collecting the result into a list. The chain of operations states **the transformations to apply**, while the Stream API manages data traversal according to its contract.

This style is often considered more declarative than an explicit loop because readers focus on conditions and transformations. However, functional programming is not completely synonymous with declarative programming:

- A function can contain loops, variable updates, or calls with side effects. Putting code inside a function does not automatically make it declarative.
- Some functional programs still prescribe a very specific computation order, such as chained I/O actions or a recursive algorithm with an explicit strategy.
- Pure functions and immutable data reduce dependence on external state, making code easier to reason about and optimize; yet they do not by themselves dictate the entire execution plan.

The relationship can be understood as follows: **functional programming provides tools to build composable expressions and transformations; declarative programming is the practice of using such expressions to describe what to compute rather than controlling every step**. The two concepts frequently overlap, yet are not identical.

## 4. Logic Programming: Declaring Facts and Inference Rules

Logic programming represents knowledge using facts and rules. The program states true relationships; the logic engine tries to prove a query from those relationships.

A Prolog-style example:

```prolog
parent(mai, an).
parent(an, binh).

grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
```

The first two lines declare facts about parent relationships. The `grandparent` rule states that X is a grandparent of Z if there exists Y such that X is a parent of Y and Y is a parent of Z. The query `grandparent(mai, binh)` asks the engine to find proof for that relationship.

What makes this declarative is that the program describes relationships and rules for deriving new relationships, rather than manually writing a family-tree traversal procedure for each question. The engine may use unification, search and backtracking, or other evaluation techniques depending on the language and system.

However, logic style does not guarantee that all operational details disappear. In traditional Prolog, goal order within a rule and clause order can significantly impact search, performance, and even whether the program terminates. Constructs like cut or I/O also alter search behavior or introduce side effects. Thus, authors still need to understand the engine's evaluation strategy when designing real programs.

Logic programming fits especially well when a problem is naturally expressed as relationships, business rules, reasoning over knowledge graphs, or querying derived data. It differs from the functional style in emphasis: instead of primarily composing value transformations, a logic program focuses on proving relationships from a set of facts and rules.

## 5. Constraint Programming: Describing Conditions to Find Solutions

Constraint programming models a problem using variables, value domains, and conditions that must be satisfied. The author does not need to specify every step of trying values; a solver finds solutions using techniques such as constraint propagation, branching, and search.

Suppose we need to schedule three tasks A, B, and C. Each task has a start hour that is an integer from 0 to 8. A lasts 2 hours, B lasts 3 hours, and C lasts 1 hour. A must finish before B starts; C must not overlap in time with A. The model can be described with the following conditions:

```text
startA, startB, startC ∈ {0, 1, ..., 8}
startB >= startA + 2
startC + 1 <= startA OR startC >= startA + 2
```

The expressions define valid domains and relationships. The solver is responsible for finding satisfying values, or concluding no solution exists in the given model. If optimization is needed, we can add an objective function, such as minimizing the latest finish time or minimizing total wait time.

This is a different form of expression from an algorithm that loops through each hour and checks every condition manually. The solver can deduce from constraints to prune early any values that cannot form a solution. Even so, performance still depends on modeling choices, value domains, search strategies, and solver quality. An under-constrained model may return solutions invalid under business intent; a model with conflicting constraints may have no solution.

Constraint programming is often useful for scheduling, assignment, routing, resource allocation, configuration, and combinatorial problems. Its emphasis is **specifying the valid solution space**, whereas logic programming emphasizes **inferring relationships and proving queries**. Some systems combine both by letting rules generate constraints or having a solver assist inference.

## 6. Comparing Roles and How Engines Execute

| Approach | What Is Described | Typical Question | Common Execution Mechanism |
| --- | --- | --- | --- |
| Declarative | Results, conditions, or desired state | What needs to be true? | Engine parses specification and selects an execution plan |
| Functional | Composable functions and transformations | How does this data transform into that data? | Applying and composing functions; may optimize expressions per semantics |
| Logic | Facts, relations, and rules | What can be inferred from known knowledge? | Unification, search, backtracking, or fixed-point evaluation |
| Constraint | Variables, value domains, and validity conditions | Which solutions satisfy all conditions? | Constraint propagation, branching, and solution search |

This table describes common focal points rather than mutually exclusive boundaries. Declarative is a broad umbrella regarding how specifications are written; functional, logic, and constraint are computational models that can be used to build declarative programs.

### The Engine Bridges Specification and Result

A declarative specification is only useful when there is a mechanism to interpret it. An engine typically performs several tasks, though exact names and ordering vary by platform:

1. **Parsing and validation:** reading syntax, checking types, names, permissions, or model validity.
2. **Planning:** turning the specification into an executable plan or intermediate representation.
3. **Optimization:** selecting operation order, indexes, search strategy, parallelization, or redundant computation elimination when semantics permit.
4. **Execution:** running the plan, accessing data, inferring facts, or finding solutions.
5. **Returning results and observability:** providing results, errors, statistics, or traces for operators to evaluate.

For example, a database may swap join order or pick a different index while preserving query meaning. A Stream engine may defer intermediate operations until a terminal operation is reached. A logic engine may choose goal evaluation order. A solver may choose the next variable to branch on. These choices belong to execution strategy; they must preserve the semantics the program committed to.

Not every optimization is always valid. An engine may change a plan only when observable results still conform to the language contract. If an expression has side effects or order dependencies, the optimization space can shrink because reordering could change behavior.

## 7. DSLs and Desired-State Configuration

A domain-specific language (DSL) provides syntax tailored to a group of problems. An SQL query, routing rules, build expressions, and configuration files can all serve as DSLs. A DSL can adopt a declarative style when it lets users describe policies, relations, or target states in a language smaller than a general-purpose programming language.

In infrastructure management systems, a desired-state configuration might state that a service needs three running replicas. A controller observes actual state, compares it against desired state, and executes the actions needed to bring the system toward the target state. This cycle is often called reconciliation (reconciling and converging state).

```yaml
service:
  name: checkout
  replicas: 3
```

The configuration snippet states the target state. Another component must interpret the configuration and produce actions such as creating, replacing, or adjusting resources. Therefore, the declarative layer and execution layer have different responsibilities: the declarer states the target; the controller decides and executes the steps to converge.

For this approach to be reliable, one must care about idempotency, convergence capability, handling drift, partial failures, and repeated actions. For instance, if the controller restarts midway, the next run must resume from observed state without creating duplicate resources. A configuration file by itself does not guarantee the system reaches the desired state; that depends on the controller, access permissions, underlying resources, and error handling.

## 8. When Approaches Combine in One System

Consider a service assigning orders to delivery couriers:

- SQL queries pending orders and courier information.
- Pure functions normalize data, compute distance scores, or filter eligible couriers.
- Logic rules express policies such as a courier must belong to the order's service zone.
- A constraint solver assigns couriers so none exceed capacity limits and total cost is minimized.
- A controller or workflow records assignments and synchronizes state with related systems.

Each model solves a natural part of the problem. There is no need to force an entire system into a single style. What matters is defining boundaries between specification, computation, and side effects while keeping data contracts between parts clear.

## 9. Testing, Performance, and Side Effects

Declarativeness does not eliminate the need for testing. It shifts testing focus from internal step-by-step mechanics to specification semantics and engine behavior.

- **Result checks:** verify that queries return the right dataset, rules infer the right relations, or solvers only return solutions satisfying all conditions.
- **Boundary checks:** test empty data, duplicate values, missing data, empty solution spaces, and cases with multiple solutions.
- **Property checks:** express invariants that must hold, such as every assignment obeying capacity limits; test varied inputs to look for violations.
- **Plan and performance checks:** inspect query plans, evaluation counts, search-space sizes, memory, and latency. Correct results can still be too slow or too resource-intensive.
- **Side-effect checks:** identify which operations write data, make network calls, send notifications, or mutate resources; test mid-flight failures and reruns to confirm the system recovers safely.

In particular, be cautious of hidden side effects in functions, user-defined functions, rules, or callbacks. An expression looking like a pure calculation might read the clock, call an external service, or write logs. When an engine reorders, defers, or parallelizes execution, undeclared dependencies can lead to unpredictable outcomes. Good design separates pure computation, state reads, and side-effecting parts, and relies only on ordering guarantees the platform truly provides.

## 10. How to Choose the Right Model

When designing software, these questions can help select a representation:

1. If the problem mainly asks which data to retrieve or which state to reach, consider SQL, a declarative DSL, or desired-state configuration.
2. If the problem mainly transforms datasets through composable steps, consider a functional style with pure functions and immutable data.
3. If the problem is naturally described with facts, relations, and inference rules, consider logic programming or a rule engine.
4. If the problem needs to find a configuration satisfying multiple simultaneous conditions, consider constraint modeling and a solver.
5. If external systems need to be modified, clearly identify the component responsible for execution, error handling, retries, and guaranteeing idempotency.

No single option is always best. Consider the natural fit of the model, readability, engine capability, operational cost, observability, testability, and required level of control. A good declarative model helps readers understand the problem's validity conditions; a good engine turns that specification into efficient outcomes; and a good design makes clear where side effects reside.

## Conclusion

Declarative programming is a way of describing results, rules, or desired state at an appropriate level of abstraction. Functional programming provides ways to compose transformations; logic programming describes facts and inference rules; constraint programming describes solution domains and validity conditions. They often overlap and can collaborate in the same application.

To use them effectively, developers must understand both sides: what the specification says, and how the engine executes and optimizes it. Semantics must be tested, performance evaluated, and side effects clarified to ensure results stay correct when data, execution plans, or system state change.
