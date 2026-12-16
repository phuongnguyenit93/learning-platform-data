# Distinguishing Declarative Level from Abstraction Level of a Language

A language can be very close to how humans describe a problem while still requiring the author to specify every processing step. Conversely, an expression can describe relations at a very low level—such as 32-bit bitwise operations—while letting a solver find satisfying values automatically. These two observations show that **declarative level** and **abstraction level** are distinct dimensions.

When evaluating a language or code snippet, answer two separate questions:

- **Declarative level:** To what extent does the author describe desired results, relations, rules, or states? How much of execution is delegated to the engine/runtime?
- **Abstraction level:** Which implementation details must the author care about? How many details of machine, memory, data layout, communication, and operations does the language hide or replace?

The answer to the first question cannot be inferred solely from the second. A high-level language is not necessarily declarative; a declarative model does not necessarily abstract away every detail.

## 1. What Does Declarative Level Measure?

Imperative programming typically describes operations to perform and their sequence. The author directly controls many steps such as initializing variables, iterating elements, branching, mutating state, and invoking actions.

Declarative programming focuses on describing desired results, data relationships, conditions to satisfy, or target states. The engine/runtime receives that description and chooses how to execute within the semantic bounds committed by the system.

| Aspect | More Imperative | More Declarative |
|---|---|---|
| Primary content | Operations and processing sequence. | Results, relations, rules, constraints, or target state. |
| Control | Author decides many execution steps. | Engine/runtime decides many execution details. |
| How programs change | Usually modify operation sequences or algorithms. | Usually modify conditions, rules, or target descriptions. |
| Engine optimization freedom | Constrained by specified sequence and side effects. | Can be broader if the new plan preserves semantics. |

This is a spectrum, not a binary label applied uniformly to every component. A program can declare queries at the data layer while using imperative loops to process results. A lambda inside a pipeline can also introduce side effects, reducing opportunities to defer or reorder execution.

**Being declarative does not mean having no algorithms.** The engine still needs algorithms to execute queries, find solutions, infer rules, or reconcile state. The difference is that the author describes what must hold and delegates part of deciding how to achieve it to the engine.

## 2. What Does Abstraction Level Measure?

Abstraction level reflects the distance between how the author expresses the problem and underlying implementation details. A high-abstraction language typically provides concepts close to the application domain and hides details such as memory allocation, register management, data layout, or low-level communication. A lower-abstraction language requires the author to control or understand more of those details.

For example, when writing a list-processing function in Python, the author works with objects, iterators, and data structures without managing registers or memory addresses directly. When writing C with pointers, the author must pay closer attention to addresses, memory lifetimes, and data layout. When writing assembly, machine instructions and registers become direct parts of the program.

Abstraction level is not just about hardware. It also depends on the conceptual domain provided by the language:

- A business-workflow DSL can speak in terms of orders, approval conditions, and limits.
- SQL speaks in terms of tables, rows, projections, filters, joins, and groupings.
- A graphics API can speak in terms of scenes, transforms, materials, and lighting.
- C or assembly brings the author closer to data layout, memory, and machine execution.

A DSL can be very abstract with respect to the problem domain while still exposing operational details such as action ordering, timeouts, or retries. Conversely, a logic expression over bit-vectors can describe data bit-widths and operations with great precision while still letting a solver find satisfying values.

Therefore, when calling a language "high-level" or "low-level," specify which layer is the reference and by what criterion: hardware, memory management, data structures, business domain, or operational protocol.

## 3. Two Independent Axes: Example Matrix

We can place these two dimensions on two axes to avoid conflating them. The examples below indicate relative positions by usage context, not absolute rankings for entire languages.

| | Higher Declarative Level | Lower Declarative Level |
|---|---|---|
| **High Abstraction** | SQL describes result sets; CSS describes presentation; desired-state configs describe target system states. | Python or Java can use loops, branches, and state updates to implement business workflows. |
| **Lower Abstraction** | An SMT solver can accept 32-bit bit-vector constraints and find satisfying values; the author describes exact relations at a low representation level. | C manipulates pointers/memory or assembly specifies instructions and registers to execute. |

The matrix illustrates:

- Python and Java can be high-level languages, yet code using loops and state updates remains imperative.
- SQL is a high-abstraction declarative query model, even though a query can specify rich details about conditions, groupings, or result ordering.
- A constraint solver can take conditions very close to machine representation while the author still declares what must hold and lets the solver find solutions.
- C and assembly typically require controlling many implementation details and specifying concrete operations, so they rank lower on both axes in these examples.

Do not lock a language into a single cell. Java, C++, Python, and many other languages support multiple paradigms; libraries, APIs, and individual expressions can sit at different points on both axes.

## 4. Comparing the Same Problem in Two Ways of Expression

Suppose we need to calculate the total amount of paid orders. An imperative approach in Java can be written as:

~~~java
long total = 0;
for (Order order : orders) {
    if (order.isPaid()) {
        total += order.amount();
    }
}
~~~

The author specifies the accumulator variable, loop, condition, and addition operation. Java is a high-level language compared to C or assembly, yet this snippet expresses imperative processing.

A SQL query can be written as:

~~~sql
SELECT SUM(amount)
FROM orders
WHERE status = 'PAID';
~~~

The query describes the desired aggregation over orders meeting the condition. The DBMS chooses how to read data, use indexes, and compute the sum. This is declarative expression at a high abstraction level.

Both examples share roughly the same goal while dividing responsibilities differently. The Java example dictates traversal and accumulation structure; the SQL query delegates most of the execution plan to the DBMS. Still, SQL allows authors to specify many result details. Being declarative does not mean vague or imprecise.

One caveat: if a function called in the query has side effects, or aggregation logic depends on external state, the engine may lose freedom to reorder evaluation. Actual declarativeness is always bounded by semantics and the execution contract.

## 5. Languages, Syntax, and APIs Can Mix Both Styles

Do not classify a language based solely on its name or a syntactic cue. Clarify what is being examined:

1. **Language:** does the overall syntax and semantics support multiple programming paradigms?
2. **Language construct:** is an expression, statement, or code block describing a goal or controlling operations?
3. **API/library:** do calls construct a description for an engine to process, or execute actions immediately?
4. **Callback/lambda functions:** is the function body pure or side-effecting, and how does the API commit to invoking it?

Java Stream example:

~~~java
long total = orders.stream()
    .filter(order -> order.isPaid())
    .mapToLong(order -> order.amount())
    .sum();
~~~

The pipeline describes filtering and transformation operations on data. Intermediate operations are usually evaluated lazily until a terminal operation runs. This is declarative style at the pipeline level, even though Java remains a multi-paradigm language supporting imperative code.

Compare with:

~~~java
orders.stream().forEach(order -> {
    if (order.isPaid()) {
        invoiceService.issue(order);
    }
});
~~~

Here, the lambda calls a service to issue an invoice, creating external side effects. Using Stream and lambda syntax does not automatically make the behavior inside declarative. The API decides how elements are traversed, while the lambda body requests a concrete imperative action.

Likewise, one fluent call chain might merely configure settings sequentially; another might construct a query for an engine to plan. Chained syntax reflects coding style, which is insufficient to conclude declarative level.

## 6. Engine and Semantics Define Declarative Boundaries

Each declarative model has an execution mechanism and a semantic contract. To know what the engine is allowed to do, understand that contract.

| Model | What the Author Describes | What the Engine Handles |
|---|---|---|
| SQL | Required rows, columns, conditions, groups, aggregations, and result ordering. | Parsing query, choosing plan, accessing data, and executing operations. |
| Java Stream | Pipeline of filter, transform, sort, and aggregate operations. | Managing data traversal, evaluating pipeline, and parallelizing when the contract permits. |
| Logic/constraints | Facts, relations, rules, and conditions to satisfy. | Inferring, searching, propagating constraints, or finding solutions. |
| Desired state | Target system state to reach. | Observing actual state and adjusting across reconciliation loops. |
| CSS | Presentation rules and property relationships. | Computing styles, layout, and rendering per browser model. |

The engine cannot arbitrarily change meaning. A SQL optimizer can reorder joins if results remain equivalent under query semantics. A desired-state controller can pick different actions across rounds, yet must drive toward the declared state per system contract.

Sometimes the author still needs partial control over ordering. For example, SQL can use `ORDER BY` to require returned row order; pipelines can use order-preserving operations; a config can pin an exact version. That does not automatically make the model imperative. The question is whether the author is constraining the result or dictating every internal step to produce that result.

### Declarative Semantics and Engine Execution

In logic programming, a rule can express a true/false relation without directly describing a search algorithm. Yet the engine still needs strategies such as backtracking, indexing, or constraint propagation. An unsuitable search strategy can make the program slow or non-terminating in some cases, even when the logical meaning of the rules is clear.

In SQL, a query has meaning under relational semantics and SQL rules. The optimizer is permitted to choose different physical plans. In practice, side-effecting expressions, impure functions, or state dependencies can restrict transformation opportunities. Thus, understanding declarative semantics includes understanding what the engine is forbidden to change.

**Declarative style does not eliminate operational semantics.** It separates author intent from part of the execution plan, while the runtime still requires concrete algorithms, resources, and operational policies.

## 7. How to Evaluate a Language or Code Snippet

When reading technical docs or reviewing an API, evaluate the two independent axes in order.

### Determining Declarative Level

1. Which output, relation, constraint, or target state does the author describe?
2. Does the author dictate loops, branches, operation sequences, and state mutations?
3. How far is the engine allowed to choose or alter the execution plan?
4. Which side effects and state dependencies restrict optimization freedom?
5. Does the contract specify evaluation timing, ordering, parallelism, idempotency, and error handling?

### Determining Abstraction Level

1. Which details of memory, data, threads, protocols, or hardware must the author know?
2. How close are the language's concepts to the application domain?
3. Which details are hidden by the runtime, library, or platform?
4. When optimizing or debugging, must the author inspect plans, data layout, or low-level operations?
5. Against which baseline platform and audience is the abstraction level being compared?

Results can be recorded using this template:

| Subject | Declarative Level | Abstraction Level | Rationale |
|---|---|---|---|
| A Java loop summing order totals | Lower | High | Author specifies traversal, condition, and variable updates; Java hides many machine details. |
| A SQL query summing paid orders | Higher | High | Describes dataset and aggregation; DBMS plans execution. |
| SMT constraints over 32-bit bit-vectors | Higher | Lower in representation domain | Author states relations at specific bit width; solver finds satisfying values. |
| Assembly snippet adding two registers | Lower | Low | Author specifies instructions and registers directly. |

Labels in the table are relative. If a codebase combines declarative queries and imperative loops, analyze each part and describe the boundary between them rather than forcing the entire program under one label.

## 8. Why This Distinction Matters in Design and Testing

Confusing the two axes can lead to flawed technology choices or code evaluations.

- **When choosing languages:** examine the problem domain, performance needs, resource control, and how much execution planning you want to delegate to the engine. A high-level language does not automatically satisfy declarative needs.
- **When designing APIs:** clarify whether the API accepts a description or acts immediately, when evaluation happens, what the engine may optimize, and how side effects are handled.
- **When optimizing:** declarative code can create room for the engine to pick better plans, but measure execution plans and understand semantic limits. High abstraction does not guarantee high performance.
- **When testing:** verify described results or constraints, while also checking side effects, ordering, parallelism, and convergence if part of the contract.
- **When debugging:** isolate whether the bug lies in the intent description, the engine, assumptions about abstraction level, or imperative operations embedded inside.

For instance, testing a SQL query should verify result sets, aggregated values, empty data cases, and edge cases. If performance matters, inspect query plans and execution statistics. For desired-state configs, verify whether state converges, whether the controller handles drift, and whether repeated reconciliation passes remain idempotent.

## Key Takeaways

Declarative level answers **who describes the goal and who decides how to execute**. Abstraction level answers **how many implementation details the author must see and control**. The two axes are related yet distinct: a high-level language can still be used imperatively, and a declarative model can still describe very low-level representation constraints. When evaluating, state clearly the subject under review, the engine's contract, and the abstraction layer used as the baseline.
