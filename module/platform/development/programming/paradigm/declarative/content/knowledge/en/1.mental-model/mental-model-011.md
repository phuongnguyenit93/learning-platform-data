# Terminology Map and Learning Path Across Representative Problem Families

Declarative programming is a way of expressing a result, relation, condition, or desired state for an execution engine to interpret and run. The author focuses on describing **what needs to be true**; the engine decides the computation strategy or the steps required to achieve it.

It is a family of approaches, not a single language or syntax. SQL, Java Stream, logic languages, constraint solvers, DSLs, and desired-state configurations look different on the surface, yet share a focus on describing intent. Each family suits a specific class of problems and relies on its own execution mechanism.

This article builds a terminology map to recognize those families, explains how engines process declarative descriptions, and proposes a learning path progressing from data querying to inference, constraint optimization, and system state management.

## 1. Shared Mental Model

Distinguish two questions:

- **What result or condition is required?** This is the declarative part.
- **Which steps must be executed to obtain that result?** This is the procedural or execution-plan part.

For example, the requirement "retrieve paid orders with a total exceeding one million VND, group by customer, and calculate totals" describes the result to receive. In SQL, we write filter conditions and grouping; the database management system chooses how to read indexes, join tables, and aggregate data. We do not need to prescribe the order of each physical operation.

The overall processing loop can be pictured as follows:

~~~mermaid
flowchart TD
    A["Problem and goal"] --> B["Declaration: query, rules, constraints, or target state"]
    B --> C["Engine interprets and validates"]
    C --> D["Planning, inference, solving, or state reconciliation"]
    D --> E["Result or execution actions"]
    E --> F["Verify result and side effects"]
    F -->|Adjust declaration if needed| B
~~~

This is a conceptual diagram; not every technology executes all steps in the exact same order. SQL typically has a parser, optimizer, and query executor. A constraint solver may propagate value domains and then search for solutions. A desired-state controller observes the system, compares actual state with target state, and repeats adjustments.

The key point is that **declarativeness does not make the engine disappear**. The engine still has to perform the work; the programmer transfers part of the execution decisions to the engine.

## 2. Terminology Map

| Term | Meaning | Identifying Question |
|---|---|---|
| Declaration | Describing a result, relation, condition, or state to achieve | What do we want to be true? |
| Imperative procedure | Describing concrete steps and execution sequence | Which step-by-step actions must we perform? |
| Semantics | Rules defining the meaning of a declaration and valid results | What does this declaration actually mean? |
| DSL (domain-specific language) | A language designed for a specific problem domain | Which syntax expresses this domain most naturally? |
| Query | Describing data to retrieve or relational transformations | Which result set satisfies the conditions? |
| Rule | Describing a relation derivable from other relations | From known facts, what can be inferred? |
| Constraint | A condition that a solution must satisfy | Which options are permitted? |
| Objective | A criterion to rank or optimize valid solutions | Among valid solutions, which one is best? |
| Engine | The component interpreting and processing declarations | Who performs the computation? |
| Query planner/optimizer | Component selecting and optimizing a query plan | Is there a less expensive way to execute the query? |
| Solver | Component finding values satisfying constraints | Does a solution exist, and which solution qualifies? |
| Reconciliation loop | Cycle of observing, comparing, and moving actual state closer to target state | Has the system reached the desired state yet? |
| Side effect | Changes outside the return value, such as writing data or making network calls | Does the declaration or called function mutate the external world? |
| Idempotence | Repeating an operation with the same input produces no unintended additional changes | Does rerunning drift the system further? |
| Convergence | Iterative process progressing toward a stable state satisfying the goal | After reconciliation passes, is the system approaching target state? |

A DSL is not inherently declarative. A DSL can describe queries, rules, or configurations, yet it can also contain sequential commands. Similarly, a Java Stream program has a declarative style at the pipeline level while still using lambdas to invoke ordinary Java code. One must inspect semantics and how the engine executes, not just syntax.

## 3. Six Representative Problem Families

### 3.1. Data Querying: SQL and the Relational Model

SQL fits when data is represented as relations (typically tables) and the problem requires filtering, joining, grouping, aggregating, or transforming those relations.

~~~sql
SELECT customer_id, SUM(total_amount) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(total_amount) > 1000000
ORDER BY revenue DESC;
~~~

The query describes the result set to retrieve. The database management system may choose table scans, index usage, different join orders, or different aggregation algorithms, provided query semantics remain intact.

Concepts to learn:

- **Relation**: a data relation; in practical SQL typically presented as a table.
- **Selection/filter**: retaining rows satisfying conditions.
- **Projection**: choosing required columns.
- **Join**: combining relations based on conditions.
- **Aggregation/grouping**: grouping data and computing sum, count, average, or other values.
- **Query plan**: the physical plan the engine uses to execute the query.
- **Index**: a structure aiding data lookup that can change execution cost without changing logical results.

Two important notes:

1. Row order is not guaranteed if the query lacks **ORDER BY**. Do not rely on incidental ordering returned by the engine.
2. Practical SQL involves nuances around **NULL**, three-valued logic, data types, and transactions. Understanding a query at the intent level is the first step; understanding exact semantics prevents data bugs.

### 3.2. In-Program Dataset Transformation: Java Stream

Java Stream expresses a data-processing pipeline: take a source, apply intermediate transformations, and end with a consuming or aggregating operation.

~~~java
long count = orders.stream()
    .filter(order -> order.isPaid())
    .filter(order -> order.totalAmount() > 1_000_000)
    .count();
~~~

The pipeline states the filter conditions to retain and the aggregation to compute. Operations like **filter**, **map**, and **flatMap** are typically intermediate operations; they execute when a terminal operation like **count**, **collect**, or **reduce** is invoked.

Concepts to learn:

- **Source**: origin creating the stream, such as a collection or array.
- **Intermediate operation**: transformation building the next stage of the pipeline.
- **Terminal operation**: operation ending the pipeline and triggering processing.
- **Lazy evaluation**: deferring execution until a terminal operation is reached.
- **Reduction**: combining multiple elements into a single result.
- **Parallel stream**: letting the engine process in parallel when conditions suit.

Java Stream is hybrid in nature. The pipeline structure describes a chain of transformations, yet lambdas inside remain Java code and can contain side effects. Favor lambdas that do not mutate external state, avoiding business-significant logging, modifying shared variables, or writing to databases from intermediate operations. With parallel streams, pay particular attention to reduction associativity, processing order, and shared state.

SQL and Java Stream can express similar filtering, mapping, and aggregation operations. The difference is that SQL generally lets a DBMS optimize over relations and storage; Java Stream generally processes data already inside the application process.

### 3.3. Inference from Facts and Rules: Logic Programming

Logic programming describes facts, rules, and queries. The engine determines whether a conclusion can be derived from the declared facts and rules.

Datalog-style pseudocode example:

~~~prolog
parent(mai, an).
parent(an, binh).

ancestor(X, Y) :- parent(X, Y).
ancestor(X, Z) :- parent(X, Y), ancestor(Y, Z).

?- ancestor(mai, Who).
~~~

The first two lines declare parent-child facts. Two rules define direct and indirect ancestor relations. The final query asks the engine to find values of **Who** satisfying the relation. Syntax and handling of recursion or negation can vary across logic systems; the snippet illustrates the concept rather than guaranteeing runnable syntax on every engine.

Concepts to learn:

- **Fact**: a provided fact.
- **Rule**: a rule inferring new relations from existing relations.
- **Predicate**: a named relation taking arguments.
- **Unification**: finding variable bindings so expressions or relations match.
- **Inference**: the process of deriving conclusions.
- **Recursion**: rules able to reference the relation defined by the rules themselves.

This family suits dependency relations, access control, relation graphs, lineage tracing, and reasoning from rule sets. As you go deeper, understand data domains, how the engine handles recursion and negation, and result completeness.

### 3.4. Finding Options Satisfying Conditions: Constraint Programming

Constraint programming describes variables, value domains, and conditions a solution must satisfy. The engine finds one or more valid value assignments.

Scheduling problem example:

- Each shift must be assigned to one employee.
- One employee cannot work two overlapping shifts.
- Each shift must have enough staff.
- Each employee's total shifts must not exceed a limit.
- If optimization is needed, prefer fair shift distribution or minimize shift swaps.

We can model this using these components:

| Component | Example in the Scheduling Problem |
|---|---|
| Variables | Employee assigned to each shift |
| Value domains | List of qualified employees |
| Hard constraints | No overlapping shifts; enough staff per shift |
| Soft constraints | Limit consecutive night shifts |
| Objective function | Minimize shift-count variance across employees |

Distinguish **finding a solution** from **optimizing a solution**. A model may only request finding any plan satisfying all hard constraints. Adding an objective function prompts the solver to find the best plan according to the defined criterion, within algorithmic and time limits. If no solution exists, identify which constraints conflict or which domains are too narrow.

Concepts to learn include variables, domains, hard/soft constraints, constraint propagation, search, feasibility, and optimization. This family fits scheduling, assignment, packing, routing, and resource allocation.

### 3.5. Specialized Languages: DSLs

A DSL is a language whose syntax and concepts are designed for a specific domain. Examples include query languages, pricing-rule languages, UI configuration languages, or infrastructure-description languages.

A declarative DSL might let users write:

~~~text
discount when customer.tier == "gold"
  and order.total >= 1000000
  then rate = 0.10
~~~

This is an illustrative example, not the syntax of a specific product. The intent is describing discount eligibility conditions and the discount rate. The sales-domain engine interprets the expression according to business rules.

DSLs narrow expressive scope, bring configuration closer to domain language, and can let non-programmers edit rules. In exchange, the DSL designer must define syntax, data types, semantics, error messages, versioning, and testing approaches. A DSL can be declarative or imperative; the label "DSL" only speaks to language scope, not programming style.

### 3.6. Declaring Target State: Desired-State Configuration

In operational systems, users commonly describe the desired state, such as a service needing three running replicas and using a specific application version.

~~~yaml
service:
  name: billing
  replicas: 3
  image: billing:2.4
~~~

The configuration snippet merely illustrates a desired-state model. A controller can observe actual state, compare it against target configuration, create or adjust resources, and observe again. If a replica stops, the controller can create a replacement to bring the system back toward the declared state.

The reconciliation loop typically follows this pattern:

1. Read desired state.
2. Observe actual state.
3. Compute the difference.
4. Execute actions to close the gap.
5. Re-observe and repeat.

This family ties to the concepts **controller**, **reconciliation**, **drift** (the gap between actual and target state), **idempotence**, and **convergence**. Because the controller can run repeatedly, actions must be designed to repeat safely. The process must also handle transient errors, unavailable resources, and unexpected changes.

Desired state is particularly useful when managing infrastructure, deploying applications, configuring clusters, and operating long-lived services. It carries real side effects because the engine can create, modify, or delete external resources.

## 4. Comparing the Problem Families

| Problem Family | What We Declare | What Does the Engine Usually Do? | Suitable Examples | What to Watch Out For |
|---|---|---|---|---|
| SQL/relational | Row sets, columns, and result conditions | Plans and executes queries | Revenue reports, filtering, and joining data | Row order, **NULL**, transactions, query cost |
| Java Stream | Transformation and aggregation pipelines | Evaluates pipeline upon terminal operation | Filtering, mapping, and aggregating collections | Side-effecting lambdas, parallel streams, ordering |
| Logic | Facts, rules, and questions | Matches variables, infers, and finds conclusions | Ancestor relations, permissions, dependencies | Recursion, negation, and engine semantics |
| Constraint | Variables, domains, and validity conditions | Propagates constraints and searches for solutions | Scheduling, assignment, allocation | Under-constrained or conflicting models, solve time |
| DSL | Expressions in a domain's language | Parses and interprets per DSL semantics | Pricing rules, policies, specialized queries | Readable syntax hiding ambiguous semantics |
| Desired state | Target state of the system | Observes, compares, applies changes, and repeats | Infrastructure deployment, configuration, operations | Drift, retries, idempotency, side effects |

These families should not be ranked on a scale of "more declarative" or "better". They solve different kinds of problems. SQL is natural for relational queries; solvers fit finding value assignments satisfying many conditions; controllers fit maintaining the state of a changing system.

## 5. How Do Engines Execute Declarations?

Engines vary across families, yet a few common questions help read and understand them:

**How is input interpreted?** The engine parses syntax, checks types, or validates declaration structure. A syntactically valid expression is not necessarily semantically valid.

**What plan does the engine build?** A database creates a query plan; the Stream runtime organizes a pipeline; a logic engine chooses an inference path; a solver chooses propagation and search strategies; a controller determines actions required to reduce state drift.

**How much freedom does the engine have to optimize?** The engine can reorder operations if results preserve semantics. However, side effects, observable order, non-determinism, or time constraints can restrict optimization authority.

**How is the result determined?** Some systems return a result set, some find one solution, some optimize a solution, and some continuously adjust state. Do not assume all of them behave as pure functions taking input and returning output.

**How are errors and side effects managed?** Queries can fail on types or permissions; solvers can report no solution; controllers can hit errors creating resources. Know which errors are returned, which are retried, and what state changed before failure occurred.

An effective way to learn is tracing the same declaration through four layers: user-written syntax, declaration semantics, engine-chosen plan, and observable outcome. This prevents confusing "code that looks declarative" with "actual system behavior".

## 6. Suggested Learning Path

The path below moves from problems with easily observable results to problems involving inference, search, and side effects. You can follow this order or jump straight to the family closest to your work.

### Stage 1: Identifying Intent and Semantics

Pick a small problem, write the requirement in natural language, and distinguish:

- Are inputs data, facts, variables, or current state?
- Are outputs a result set, conclusion, solution, or system state?
- Which conditions must strictly hold true?
- What is permitted to change during execution?

**Exercise:** describe the requirement "find customers with at least three paid orders" without writing code yet. Specify exact conditions, results, and edge cases.

### Stage 2: Learning SQL to Understand Declarations Over Data

Practice **SELECT**, **WHERE**, **JOIN**, **GROUP BY**, **HAVING**, aggregate expressions, and **ORDER BY**. Then inspect query plans to see the difference between a logical query and how the engine reads data.

**Target outcome:** able to write queries meeting requirements, explain why result ordering needs **ORDER BY**, and read basic execution plans.

### Stage 3: Learning Java Stream to Understand Pipelines

Practice **filter**, **map**, **flatMap**, **distinct**, **sorted**, **reduce**, **collect**, and terminal operations. Compare pipelines with equivalent loops. Observe when pipelines execute and check whether lambdas have side effects.

**Target outcome:** knowing how to choose readable pipelines, avoid mutating shared state, and recognize when parallel execution can alter ordering or performance.

### Stage 4: Learning Logic to Understand Inference

Create a small set of facts about people, relationships, and permissions. Write rules deriving transitive relations, then pose queries to verify conclusions. Try adding data and observing how result sets change.

**Target outcome:** distinguishing fact, rule, and query; explaining from which premises a conclusion was derived.

### Stage 5: Learning Constraints to Understand Solution Search

Model an assignment problem with few variables and small domains. Start with hard constraints, check satisfiability, then add an objective function or soft constraints. Intentionally create a conflicting pair of conditions to observe an unsatisfiable result.

**Target outcome:** translating requirements into variables, value domains, constraints, and objectives; distinguishing "no solution exists" from "no solution found within the configured limit".

### Stage 6: Learning DSLs and Desired State to Understand Declarations in Systems

Read a real DSL in a familiar domain. Identify which part is syntax, which is semantics, and which component interprets it. Next, declare a simple target state and monitor the reconciliation loop when actual state is altered.

**Target outcome:** able to explain why a DSL does not automatically dictate programming style; describing how a controller detects drift and brings a system to target state.

### Stage 7: Connecting Families Through an Integrated Problem

Use an order management problem as an example:

1. Use SQL to query paid orders.
2. Use Java Stream to transform a set of orders inside the application.
3. Use logic rules to infer eligible customers from business relationships.
4. Use constraints to assign orders to warehouses or couriers within capacity limits.
5. Use a DSL to describe priority policies.
6. Use desired state to declare the number of workers or resources needed to process the queue.

The goal is not forcing every piece into the same technology. Choose the mode of expression matching each piece's nature and define boundaries between engines.

## 7. Testing and Evaluating Declarative Programs

Testing declarative programs requires verifying both results and assumptions about how the engine operates.

| What to Test | How to Test |
|---|---|
| Correct results | Use small datasets with clear expected results |
| Boundary conditions | Test empty data, missing values, duplicates, domain limits, and abnormal inputs |
| Semantics | Verify **NULL**, ordering, recursion, negation, or technology-specific precedence rules |
| Invariants | Confirm conditions that must always hold after processing |
| Idempotency | Rerun the same declaration and check for unintended changes |
| Observability | Record query plans, inference outcomes, solver status, or reconciliation history |
| Side effects | Identify which resources, data, or services may be modified |

For queries and pipelines, use small test datasets to compare results against independently computed answers. For logic, check both true conclusions and conclusions that must not be inferred. For constraints, check satisfiable, multi-solution, and unsatisfiable cases. For desired state, check initial runs, repeated runs, and scenarios where actual state drifts.

When evaluating performance, measure on data and conditions close to reality. A short declaration does not guarantee fast execution; cost also depends on data size, indexes, inference complexity, search space, parallel strategy, and reconciliation frequency.

## 8. Choosing the Right Problem Family

Start from the shape of the problem:

- Tabular data needing filtering/joining/aggregation: start with SQL.
- A collection of elements in an application needing filtering/mapping/grouping: consider Java Stream.
- Known facts needing to infer relations or conclusions: consider logic programming.
- Multiple variable assignments needing to satisfy many conditions: consider constraint programming.
- Domain users needing to express policies in custom syntax: consider designing or using a DSL.
- Maintaining infrastructure or services in a stable state over time: consider desired-state configuration and reconciliation.

In practice, one system can combine multiple families. For instance, an application uses SQL to fetch data, Java Stream to format results, a rule engine to apply policies, and a controller to maintain resources. What is essential is clearly defining each component's data and responsibilities while avoiding defining the same business rule differently in multiple places.

## 9. Self-Check for Understanding

You have grasped the map when you can answer these questions yourself:

1. Why can SQL describe results without specifying table-reading order?
2. Why can Java Stream both exhibit a declarative style and contain procedural code?
3. How do fact, rule, and query differ in logic programming?
4. How do hard constraints differ from an objective function?
5. Why is DSL not synonymous with declarative programming?
6. Why does a controller need to repeat desired-state reconciliation?
7. For each family, what is the engine allowed to optimize and what constrains it?
8. Which side effects need to be tested or observed?

If you can explain these questions with a small example of your own, you have a solid foundation for studying each technology deeply. Whenever moving to a new family, always investigate three things first: **the semantics of the declaration, the engine's execution mechanism, and how to verify the results**.
