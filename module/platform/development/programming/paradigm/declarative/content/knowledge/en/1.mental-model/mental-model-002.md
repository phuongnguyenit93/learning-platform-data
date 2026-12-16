# From Sequences of Execution Steps to Describing Desired Results

Programming is often pictured as writing out step-by-step instructions for a computer to execute: read data, loop over each element, check conditions, update variables, and return a result. That is the **imperative** (*imperative*) approach: the program describes a sequence of actions and how state changes.

Declarative programming (*declarative programming*) starts with a different question: **what result is needed, or which rules must always hold true?** The author describes the data to retrieve, the relations to satisfy, the constraints to preserve, or the desired state. A language, library, or engine interprets that description and decides an appropriate execution strategy.

This is a shift in where responsibility sits. The author focuses on the meaning and conditions of the result; the execution system takes responsibility for choosing many operational details such as traversal order, how data is combined, query plans, or how actual state is brought to the desired state. The computer still has to execute concrete steps. They are simply hidden behind a higher-level descriptive model.

## 1. Two Ways of Expressing the Same Requirement

Suppose we need to retrieve a list of active customers whose total spend is at or above a certain threshold.

With an imperative style, the program describes how to traverse and build the result:

```java
List<Customer> selected = new ArrayList<>();

for (Customer customer : customers) {
    if (customer.isActive()
            && customer.getTotalSpend() >= threshold) {
        selected.add(customer);
    }
}
```

A reader can trace the sequence: create an empty list, iterate over each customer, check two conditions, and append matching customers.

With Java Stream, the same requirement can be expressed as a pipeline:

```java
List<Customer> selected = customers.stream()
    .filter(Customer::isActive)
    .filter(customer -> customer.getTotalSpend() >= threshold)
    .toList();
```

The code states the transformations to apply to the data stream: keep active customers, keep those meeting the threshold, and collect the result into a list. The author does not manually write the loop or element insertion.

In SQL, the same intent can be described as a query:

```sql
SELECT customer_id
FROM customers
WHERE active = TRUE
  AND total_spend >= :threshold;
```

The query specifies the set of rows satisfying the condition. The database management system may choose to scan the table, use an index, or combine different access paths depending on the data and estimated cost.

These three examples are not at the exact same level of declarativeness. SQL describes the relation to retrieve; Stream describes a transformation pipeline; the Java loop describes control flow quite explicitly. However, they solve the same requirement. Notably, **the more declarative the description, the more execution decisions the author delegates to the system**, within the semantic boundaries defined by the API or language.

## 2. What Is a "Desired Result" Described With?

A good declarative description typically states one or more of the following components:

- **Result or state:** the set of rows to query, output structure, resources that must exist, or configuration to apply.
- **Conditions:** criteria the result must satisfy, such as order status being `PAID` or delivery time falling within a range.
- **Relations:** how entities connect to each other, such as customers having orders, employees assigned to shifts, or one node depending on another.
- **Constraints:** rules that must not be violated, such as each shift having only one assignee, two conflicting tasks not being scheduled at the same time, or total budget not exceeding a limit.
- **Optimization objectives:** when multiple valid results exist, criteria to choose a better one, such as minimizing cost, time, or number of changes.

Not every problem needs all components. A simple filter query may only need conditions. A scheduling problem often needs variables, relations, constraints, and sometimes an optimization objective.

For example, the request "schedule three tasks" is still quite vague. A description can make the requirement concrete as follows:

1. Each task must be assigned a time slot.
2. Two tasks using the same equipment must not overlap in time.
3. Task A must finish before task B starts.
4. Total waiting time between tasks should be minimized.

The first three items define valid solutions. The last is the objective for choosing among valid solutions. If only the objective is stated without constraints, the engine might find a seemingly optimal plan that fails to meet real-world needs.

## 3. Common Forms of Declarative Programming

Declarative programming is a family of approaches, not the name of a single syntax. The technologies below illustrate different ways of describing intent.

| Approach | What the Author Describes | What the Execution System Handles |
|---|---|---|
| SQL and relational model | Datasets, joins, filtering, grouping, and conditions | Query planning, index selection, join ordering, and query execution |
| Java Stream | Pipeline of filtering, mapping, sorting, or aggregation operations | Traversing and composing operations according to Stream API semantics |
| Logic programming | Facts, rules, and questions to prove | Inference, solution search, and variable binding |
| Constraint programming | Value domains, conditions to satisfy, and optimization objective if any | Finding solutions or proving unsatisfiability in the given model |
| DSLs and declarative configuration | Structures or rules in a specific business domain | Interpreting structures according to DSL or tool semantics |
| Desired-state configuration | Target system state to reach | Comparing current state with target state and reconciling differences |

### 3.1. SQL: Describing Data to Retrieve

SQL allows describing query results using relational operations. For example, finding customers with at least three paid orders:

```sql
SELECT customer_id
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 3;
```

The query specifies the input dataset, filter condition, grouping, and condition applied to each group. It does not require the author to specify which table to read first, what loop structure to use, or how to store intermediate results.

The database management system parses the query and builds an execution plan. Two different plans can still return the same result under SQL semantics. Therefore, when deterministic output order is needed, it must be stated explicitly with `ORDER BY`; one should not rely on the incidental order of a particular run.

### 3.2. Java Stream: Describing Transformation Pipelines

The Stream API allows chaining operations on a data source:

```java
List<String> names = customers.stream()
    .filter(Customer::isActive)
    .map(Customer::getName)
    .sorted()
    .toList();
```

Intermediate operations such as `filter` and `map` are typically evaluated *lazily*: they describe the pipeline and are only triggered when a terminal operation such as `toList`, `count`, or `forEach` is called. This allows the API to fuse operations during traversal.

Streams can run sequentially or in parallel. However, simply calling `parallel()` does not automatically make a program faster. Splitting overhead, merging results, data size, and operation characteristics all affect performance. Functions passed into the pipeline should also avoid depending on invocation order or mutating shared state; such side effects can make results unpredictable, especially during parallel execution.

Stream has a declarative style at the level of describing transformations, yet it still sits inside a multi-paradigm language. Java allows mixing Stream with loops, conditional statements, and operations with side effects. Thus, a single API or syntax alone does not automatically make an entire program declarative.

### 3.3. Logic Programming: Describing Facts and Rules

In logic programming, a program is built from facts and rules. Instead of writing step-by-step instructions to find a relationship, the author describes how that relationship is derived.

A Prolog-style syntax example:

```prolog
parent(anna, ben).
parent(ben, chi).

ancestor(X, Y) :- parent(X, Y).
ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).
```

The first two lines are facts about parent-child relationships. The next two rules define the ancestor relationship: one person is a direct ancestor of another, or is an ancestor of someone who has a parent relationship with that person. When querying `ancestor(anna, Y)`, the engine finds values of `Y` that satisfy the rules.

The author focuses on logical relationships. The engine is responsible for search and inference according to the language's mechanism. With complex rule sets, search order, recursion, cycles, and the size of the inference space still need consideration.

### 3.4. Constraint Programming: Describing Value Domains and Conditions

In a constraint problem, the author declares variables, value domains, and conditions that a solution must satisfy. For example, two integers `x` and `y` must sum to 10 while `x` is greater than `y`:

```text
x, y are integers
0 <= x <= 10
0 <= y <= 10
x + y = 10
x > y
```

A solver can find a solution such as `x = 6`, `y = 4`, or enumerate qualifying solutions as required. If the problem has multiple solutions, the constraints define the solution set rather than necessarily identifying a unique solution. To select a solution by preference, an objective function must also be declared, such as minimizing cost.

This is a useful mindset for scheduling, assignment, routing, resource allocation, and problems requiring multiple simultaneous conditions to be satisfied.

### 3.5. DSLs and Desired-State Configuration

A domain-specific language (*domain-specific language*, DSL) provides syntax tailored to a domain. SQL, query languages, infrastructure configurations, and many workflow description languages can all be DSLs. However, **DSL is not synonymous with declarative**: a DSL can describe a sequence of steps, or it can describe states and rules. Its semantics must be inspected to classify it, rather than looking solely at concise formatting or YAML structure.

For example, an excerpt in a desired-state configuration might describe that an application needs to run with three replicas:

```yaml
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
```

In a control model like Kubernetes, a controller observes the current state, compares it against the desired configuration, and performs the changes needed to move the system closer to the target state. If a replica is lost, the controller can create a replacement replica. The operator declares the desired count; the controller decides the specific actions within its scope of responsibility.

This is the **desired state** model. It typically comes with a *reconciliation loop*: observe, compare, adjust, then observe again. Actual state may not match immediately after submitting a configuration; the system needs time to converge. A desired-state description can also cause real changes to external resources, so permissions, scope, and the impact of each application still need to be controlled.

## 4. How Does an Engine Turn a Description into Action?

A declarative program does not run by itself. There must be a component that understands the description and executes it: a database management system, Stream library, solver, DSL interpreter, or controller. Each kind of engine has its own process, which can be visualized through the following general stages:

```mermaid
flowchart TD
    A[Description of results and constraints] --> B[Syntax and semantic analysis]
    B --> C[Modeling or planning]
    C --> D[Optimization within semantic bounds]
    D --> E[Execution or state reconciliation]
    E --> F[Observable result and state]
```

1. **Syntax and semantic analysis:** checking whether the description is valid, whether table or field names exist, whether data types are compatible, and whether constraints can be interpreted.
2. **Modeling or planning:** translating the description into an internal representation. For SQL, that might be a query tree and logical plan; for a solver, a model of variables and constraints; for a controller, information about the target state to compare against.
3. **Optimization:** selecting an execution strategy with suitable cost while preserving guaranteed semantics. A database may pick indexes or table join order; a solver may apply search and pruning techniques; the Stream runtime composes operations according to the API contract.
4. **Execution or reconciliation:** running the plan, finding solutions, transforming streams, or adjusting resources. Some engines complete in a single run; some desired-state systems reconcile continuously over long periods.
5. **Returning results and observability:** providing output data, solutions, status, or errors. Logs, metrics, query plans, and reconciliation status help operators understand what the system did.

This is a conceptual model for thinking; not every engine has exactly five steps or the same kind of optimization. For instance, SQL typically plans before running a query; a desired-state controller may repeat observation and adjustment many times.

### Semantics Bounds the Engine's Optimization Rights

An engine is allowed to choose an execution strategy only when that choice still honors the language or API contract. For example, a database can reorder joins if the result under query semantics is preserved. But if the query requests sorting via `ORDER BY`, the engine must return data in the stated order.

Similarly, Stream can fuse traversal steps, yet it cannot arbitrarily skip an operation that matters to the result. In a constraint problem, the solver must find a solution satisfying all declared conditions. With desired state, the controller needs to progress toward the target state within system policies and capacity.

Therefore, the clearer a declarative description is about conditions and semantics, the stronger the basis the engine has to optimize safely. If the author relies on an unguaranteed behavior, such as SQL row order without `ORDER BY`, results may change when data or execution plans change.

## 5. Benefits and Limitations of the Declarative Approach

**Focus on business meaning.** A query or set of constraints can be closer to how users describe requirements than a chain of loops and variable updates. Readers can easily verify which conditions determine the outcome.

**Giving the engine room to optimize.** When the description does not lock down a specific algorithm, the engine can choose indexes, data join order, search strategies, or work distribution suited to actual conditions.

**Reducing repetitive control code.** Authors do not have to reimplement common mechanisms such as data filtering, grouping, inference, or state reconciliation when the platform provides them.

However, declarativeness also has limitations that must be clearly understood:

- **Execution cost can be hard to see.** A short query can still scan large amounts of data or perform an expensive join. Inspecting query plans, measuring latency, and checking indexes remain necessary when performance matters.
- **Behavior depends on engine semantics.** One must understand how `NULL` is handled in SQL, ordering in Stream, inference rules in a logic language, or reconciliation policies of a controller.
- **Not every detail can be delegated to the engine.** When the algorithm, operation sequence, or resource management is a core requirement, imperative code can be clearer and easier to control.
- **Side effects still exist.** An SQL `UPDATE`, a pipeline calling an external service, or applying an infrastructure configuration can all mutate real state. "Declarative" does not mean "side-effect-free".
- **Non-determinism or instability can appear.** Parallel execution, concurrent data changes, equivalent solutions, or reconciliation loops can cause the timing and order of observed results to vary. If the application needs a specific choice, selection criteria and proper concurrency handling must be declared.

Thus, there is no rule that declarative is always better than imperative. The right approach depends on whether the problem can be expressed clearly in terms of results, relations, and constraints, as well as the level of execution control the system needs.

## 6. Testing and Evaluating a Declarative Description

Because declarative code delegates execution to an engine, testing should focus on the description's contract and observable behavior.

### Verifying Result Correctness

- Prepare datasets representing normal cases, empty inputs, boundary values, and invalid inputs.
- Compare actual results against expected results or a set of properties that must hold.
- For queries, also test duplicates, missing values, and filter conditions. If order matters, verify that the query declares `ORDER BY`.
- For solvers, verify every returned solution satisfies all constraints; also test unsatisfiable cases and cases with multiple solutions.
- For desired state, verify that the system converges to the target state, handles drift, and does not create changes outside the expected scope.

### Verifying Stability and Performance

- Measure with near-realistic data sizes and across different load levels.
- Inspect execution plans or engine observability tools when cost exceeds expectations.
- For parallel processing, verify correctness when execution order changes and avoid sharing state that can be mutated concurrently.
- For reconciliation loops, verify idempotency, transient error handling, and behavior when the target state changes mid-execution.

### Verifying Side Effects

Identify clearly what resources the description reads, writes, creates, deletes, or mutates. For high-impact operations, use a staging environment, least-privilege permissions, previews, or apply plans if supported by the platform. Test repeatability: does reapplying the same description cause unintended changes?

A helpful review question is: **if the engine changes its execution plan while still honoring semantics, will the program still produce the correct result?** If the answer is no, the code may be relying on an unguaranteed implementation detail.

## 7. Choosing the Balance Between Declarative and Imperative

Favor a declarative description when the requirement is primarily to:

- Select, filter, combine, or aggregate data.
- State relations and rules to derive information.
- Find one or more options satisfying a set of constraints.
- Describe a structure or target state for an engine to manage.

Imperative code is often appropriate when you need to:

- Precisely control step order and processing branches.
- Implement a specialized algorithm not supported by a declarative engine.
- Manage resource lifecycles or handle side effects through a specific procedure.
- React event by event with intermediate state that needs explicit control.

In practice, the two approaches are often combined. An application may use SQL to query data, Stream to transform results, a solver to build schedules, and imperative code to call services or handle errors. A good boundary is one where each part expresses the kind of decision it is responsible for.

## 8. Checklist When Reading or Writing Declarative Code

1. What is the desired result, state, or solution set?
2. Which conditions, relations, and constraints define a valid result?
3. Is a specific optimization criterion or result ordering required?
4. Which engine interprets the description, and what do its semantics guarantee?
5. Which execution details is the engine permitted to choose on its own?
6. What side effects can the description cause, and on which resources?
7. How can results, edge cases, performance, and idempotency be tested?

Once these questions can be answered, we can shift from thinking "which step must the machine perform next?" to "what must be true after the system finishes processing?". That is the core mental model of declarative programming: describing results and rules clearly, then letting the engine execute within defined semantic bounds.
