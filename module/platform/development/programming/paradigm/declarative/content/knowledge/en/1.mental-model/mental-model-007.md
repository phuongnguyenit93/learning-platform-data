# Distinguishing Declarative Style, Declarative Languages, and Declarative-Looking APIs

## Objectives

After this lesson, you will be able to:

- Distinguish between **declarative style** (*declarative style*), **declarative language** (*declarative language*), and **declarative-looking API** (*declarative-looking API*).
- Explain why a code snippet can be written in a declarative style even though the host language remains multi-paradigm.
- Recognize when an API genuinely delegates execution decisions to an engine, and when it merely hides a sequential chain of commands behind clean syntax.
- Evaluate the implications for optimization, execution order, side effects, testing, and maintainability.

## 1. Three Concepts Answering Three Different Questions

The word "declarative" is often used to describe several things: how a piece of code is written, a property of a language, or the design of a library. These three usages are related, yet not synonymous.

| Concept | Question to Answer | Scope |
|---|---|---|
| **Declarative style** | Which result, rule, or condition is the code explicitly stating? | Mode of expression within a code snippet |
| **Declarative language** | How does the language define syntax and semantics for authors to describe problems? | The entire language and execution model |
| **Declarative-looking API** | Does the library interface let users describe intent, or still require step-by-step control? | Contract of an API within a host language |

Their relationship can be pictured as follows:

```text
Host language
   |
   +-- Code snippets written in a declarative style
   |
   +-- Embedded API / DSL that may carry a declarative style
   |
   +-- Other snippets may still carry an imperative style

Declarative language
   |
   +-- Has its own syntax and semantics to describe queries,
       relations, constraints, or desired state
   |
   +-- Often delegates execution strategy selection to an engine
```

These are overlapping perspectives. A general-purpose language like Java can contain declarative snippets. An API written in Java can create a small DSL. A declarative language can still provide procedural extensions.

Therefore, one should not conclude "this is a declarative language" simply because a snippet has a readable chain of method calls; nor should one conclude "this is imperative" solely because it appears in a language traditionally viewed as imperative.

## 2. Declarative Style: How a Code Snippet Expresses Intent

Declarative style focuses on **what needs to be achieved**, **conditions that must be satisfied**, or **relations between data**. The author describes fewer details about each step the machine must run.

For example, given a list of users, we want to retrieve the names of active users and sort those names:

```java
List<String> names = users.stream()
    .filter(User::isActive)
    .map(User::name)
    .sorted()
    .toList();
```

The snippet describes a data processing pipeline:

1. Keep active users.
2. Convert each user to their name.
3. Sort the names.
4. Collect the result into a list.

The author does not manually manage loop indexes, accumulator variables, or adding individual elements to a result list. The Stream API handles pipeline orchestration.

The same goal can be written imperatively:

```java
List<String> names = new ArrayList<>();

for (User user : users) {
    if (user.isActive()) {
        names.add(user.name());
    }
}

Collections.sort(names);
```

The second approach lays out the intermediate state-updating steps more explicitly: create a list, traverse elements, check a condition, append data, then sort.

Both snippets aim for the same result yet place emphasis differently:

- The declarative style emphasizes **transformations over data**.
- The imperative style emphasizes **a sequence of operations producing the result**.

This is a difference in a snippet's expressive style. It is not enough to classify the entire Java language as a declarative language. Java is a multi-paradigm language; authors can combine object-oriented, imperative, functional, and declarative-style APIs within the same program.

### Declarative Style Does Not Mean There Is No Order

In a Stream pipeline, the order of transformations carries meaning. For instance, filtering before mapping generally differs from mapping before filtering if the filter condition depends on the data type or value at each stage.

Similarly, in SQL, keyword order in a query obeys SQL syntax and semantics, yet the order in which clauses are written is not a directive telling the database to execute physical operations strictly in that exact order.

We must distinguish:

- **Semantic order**: ordering or relationships prescribed by the language/API contract that can affect the result.
- **Physical execution order**: the sequence the engine actually uses to read data, invoke functions, partition work, or write results.

A declarative style typically gives the engine freedom to choose more physical details. It does not erase all rules regarding order.

## 3. Declarative Language: Syntax, Semantics, and Engine

A declarative language has a system of syntax and semantics that lets users describe queries, relations, constraints, rules, or desired state. The execution system — often called the **engine** — interprets that description and decides how to find or produce the result.

What matters is not whether the language has few keywords or looks concise. What matters is the **semantic contract**: what may the user assume about the result, and what is the engine allowed to decide on its own about how to execute?

### 3.1. SQL: Describing the Result Set to Query

Example:

```sql
SELECT customer_id, SUM(amount) AS total
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(amount) > 1000000;
```

The query describes the result set: total value of paid orders per customer, retaining only groups with a total exceeding a threshold.

The author does not specify:

- Whether to read the table via sequential scan or index scan.
- Whether to combine data via hash join or nested-loop join.
- How to distribute work across threads or servers.
- Whether to materialize intermediate results in memory or stream them.

The database management system's query optimizer can pick an execution plan based on statistics, indexes, cost estimates, and configuration. The same query can be executed using different plans while still adhering to SQL semantics.

There is an easily overlooked detail: **query results have no guaranteed order without ORDER BY**. The fact that the engine happens to return rows in the same order across a few runs does not constitute an ordering guarantee.

SQL is a language with strong declarative traits, yet the SQL ecosystem also includes procedural extensions, functions, triggers, and control-flow constructs. A system can combine declarative descriptions with imperative snippets.

### 3.2. Logic: Describing Facts and Inference Rules

In logic programming, the author declares facts and rules. The engine infers answers by finding ways to satisfy the query against those rules.

A Prolog-syntax example:

```prolog
parent(alice, bob).
parent(bob, carol).

ancestor(X, Y) :- parent(X, Y).
ancestor(X, Y) :- parent(X, Z), ancestor(Z, Y).
```

Two rules define the ancestor relationship:

- A person is a direct ancestor if they are the parent of the other person.
- A person is an indirect ancestor if they are the parent of someone who is an ancestor of the other person.

The query:

```prolog
?- ancestor(alice, Who).
```

asks the engine to find matching values for Who. The author describes relationships; the engine performs unification, search, and backtracking according to the system's mechanism.

However, one should not infer that rule order or goal order is always meaningless. In Prolog, ordering can affect performance and search behavior; constructs such as cut can also restrict backtracking. The declarative nature of the logic model does not make every control detail vanish.

### 3.3. Constraint: Describing Value Domains and Validity Conditions

In constraint problems, the author declares variables, value domains, and conditions that a solution must satisfy.

For example, finding two integers x and y such that:

```text
0 <= x <= 10
0 <= y <= 10
x + y = 10
x < y
```

The author does not need to manually write loops trying every pair of values, checking each condition, and stopping when a solution is found. A constraint solver takes the model and finds one or more assignments satisfying the constraints.

If multiple solutions exist, the specific result may depend on search strategy, optimization objective, seed, or solver configuration. If no solution exists, the solver may report the model as unsatisfiable. Therefore, one must clearly understand what the solver API guarantees regarding completeness, optimality, and time limits.

### 3.4. Desired State: Describing the State That Needs to Exist

In an orchestration system like Kubernetes, a manifest can describe that an application needs three replicas:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: example/web:1.0
```

The operator describes the desired state. The controller observes current state, compares it with the desired state, and performs the changes needed to bring the system closer to the target. This comparison and adjustment process is often called **reconciliation**.

Here three layers should be separated:

1. **YAML** is a data representation format.
2. **The Kubernetes API** defines the structure and meaning of objects submitted to the system.
3. **The Controller** executes the reconciliation loop to bring actual state closer to desired state.

YAML itself does not create declarativeness. A YAML file can merely be ordinary configuration data; declarativeness comes from the API model and how the engine/controller interprets that data.

The desired-state approach also does not mean every change happens instantaneously. Actual state may converge gradually depending on resources, errors, permissions, and controller activity.

## 4. Declarative-Looking APIs: Look at the Contract, Not Just Syntax

An API is an interface that a library or service exposes for other programs to use. An API can be designed so callers describe what they want to achieve, and the library selects the execution strategy. Such an API can support a declarative style.

However, many APIs only **look declarative** because they use method chaining, builders, lambdas, or object-shaped configuration. Readable syntax does not by itself prove that the user is declaring a result rather than driving steps.

### 4.1. Method Chaining Is Not Automatically Declarative

Example:

```java
client.request()
    .header("Authorization", token)
    .timeout(Duration.ofSeconds(3))
    .send();
```

The snippet is concise and readable, yet the caller is still sequentially configuring an object and then instructing it to send. The operations header, timeout, and send are API calls; their call order and side effects can be a critical part of the contract.

This is a **fluent API** — an API allowing chained calls for more natural expression. A fluent API is a syntactic design trait; it is not synonymous with a declarative API.

An API can use fluent syntax while remaining imperative. Conversely, an API does not require method chaining to allow declarative expression.

### 4.2. Query APIs: Callers Describe Transformations

Java Stream example:

```java
List<Order> result = orders.stream()
    .filter(order -> order.total() > 1_000_000)
    .map(Order::toSummary)
    .toList();
```

The caller describes transformations on a dataset. The Stream API manages element traversal and applies transformations according to defined semantics.

Intermediate operations such as filter and map construct the pipeline; terminal operations such as toList trigger processing. This is an API supporting a declarative style inside a multi-paradigm host language.

Even so, the Stream API still has concrete rules on ordering, state, parallelism, and side effects. For instance, one should not rely on side effects in an intermediate transformation to update external state, since optimizations may cause that side behavior not to run as expected. Prefer pure transformations and use appropriate terminal operations for intentional side effects.

### 4.3. UI APIs: Describing the Desired Interface

In React, components typically describe UI based on props and state:

```jsx
function Greeting({ user }) {
  return <h1>Hello, {user.name}</h1>;
}
```

The component describes the UI tree to render at that moment. React manages updating the DOM when data changes.

The JSX snippet is not merely shorter syntax for a sequence of DOM commands. It sits within a programming model: UI is treated as a result of props and state, while the framework manages the update process.

However, not every call in a React application is declarative. Event handlers, external API interactions, and resource management can still contain imperative steps. An application typically mixes multiple styles.

### 4.4. Embedded DSLs Are Not Necessarily Standalone Languages

Some APIs create an **embedded DSL** (*embedded domain-specific language*): a small language dedicated to a business domain, expressed using the host language's syntax.

For example, a query builder might let you write:

```java
query.from("orders")
    .where("status").is("PAID")
    .groupBy("customer_id")
    .select(sum("amount"));
```

This chain of calls resembles a small query language. Yet to classify it accurately, one must check:

- Does the query builder construct a query description for an engine to execute later, or does each call immediately trigger side effects?
- Do the transformations have stable semantics, or do they depend on the builder's internal mutable state?
- Does the engine have the authority to optimize, reorder, or pick an execution plan?
- Which call order is guaranteed by the API contract?

A DSL is a domain-specific language. **A DSL is not inherently declarative**: a DSL can describe results, or it can be a specialized sequence of commands.

## 5. Comparing the Three Concepts Through Examples

| Example | Style of the Code Snippet | Is It a Declarative Language? | Role of the API/Engine |
|---|---|---|---|
| SQL SELECT statement | Declarative | SQL has declarative semantics for queries | DBMS parses, optimizes, and executes the query |
| Java Stream pipeline | Often carries a declarative style | Java is a multi-paradigm language | Stream API orchestrates the pipeline per its contract |
| Prolog rules | Declarative under the logic model | Prolog is a logic programming language | Engine performs inference, unification, and search |
| Constraint model | Declarative constraints | Language/API depends on solver system | Solver finds assignments satisfying conditions |
| Kubernetes manifest | Declarative desired state | YAML itself is not a desired-state language | API server and controller interpret and reconcile state |
| Request builder chain | May simply be fluent/imperative | Host language determines | API may execute configuration operations sequentially |
| React component | Often carries a declarative UI style | JavaScript/TypeScript remains multi-paradigm | React manages the UI update process |

This table shows the need to classify at the right level. For example, Java Stream can be declarative in style and an API supporting declarativeness, yet that does not turn Java into a pure declarative language. A Kubernetes manifest can be a desired-state description, yet YAML should not be called an engine or declarative language based solely on file extension.

## 6. How to Check Whether an API Is Truly Declarative or Only Looks Declarative

When evaluating an API, read its contract and observe runtime behavior. The following questions can be used:

### 6.1. What Does the Caller Describe?

- Does the caller provide **results, conditions, rules, or desired state**?
- Or does the caller invoke operations one by one to mutate state and drive execution progress?

If each step must be managed manually, the API leans imperative. If the goal can be described and the engine chooses how to achieve it, the API has stronger declarative characteristics.

### 6.2. Who Decides the Execution Strategy?

Check whether the library or engine can:

- Choose a query plan.
- Optimize or fuse transformations.
- Run work in parallel when semantics allow.
- Automatically reconcile current state against desired state.
- Find solutions using its own search strategy.

If the caller must write the algorithm manually and control step-by-step order, the API is delegating fewer decisions to the engine.

### 6.3. What Order Is Guaranteed?

Read the documentation to know whether call order, result order, and side-effect order are guaranteed. Do not infer guarantees from incidental ordering observed in a single run.

For example:

- SQL needs ORDER BY when row order is a business requirement.
- Stream has encounter-order rules and operations that preserve or discard ordering.
- A builder may require calling build before send.
- A desired-state controller may converge across multiple loops instead of completing in a single synchronous operation.

### 6.4. Can Side Effects Be Repeated, Skipped, or Reordered?

This is a crucial question when the engine has authority to optimize or parallelize.

If a callback writes files, sends emails, updates global variables, or calls external services, verify clearly how many times and under what conditions the API guarantees the callback runs. A pure data transformation is generally easier to optimize and test than an operation with hidden side effects.

In reconciliation systems, the same desired state may be processed many times. Therefore, adjustment operations typically need to be safe when repeated (*idempotent*) or have side-effect controls.

### 6.5. Where Does Semantics Come From?

A configuration file, an embedded DSL, and a builder API can all look descriptive. Identify which component truly defines meaning:

- Grammar and specification of the language.
- API contract of the library.
- Schema of the resource.
- Engine, solver, or controller interpreting the description.
- Conventions built by the application itself.

Without knowing who defines semantics, we cannot accurately conclude the degree of declarativeness.

## 7. Common Misconceptions

**"Having a method chain means it is declarative."** False. Method chaining only describes API call ergonomics. Calls may still sequentially mutate state and produce side effects.

**"Writing fewer steps means it is declarative."** False. A helper function can hide many imperative steps inside. What matters is whether the user describes a goal or drives a procedure.

**"Declarative means there is no order."** False. Semantics can still prescribe ordering. What is typically reduced is requiring the user to specify physical execution order.

**"The engine can execute however it wants."** False. The engine only has freedom within the boundaries of semantics and the contract. It must not alter observable results in a way that violates the specification.

**"Declarative is always faster or automatically parallel."** False. The engine gets more room to optimize, yet plan quality depends on data, statistics, configuration, algorithms, and resource limits.

**"Declarative has no side effects."** False. SQL can mutate data; controllers can create or delete resources; declarative APIs can trigger external activity. Declarativeness does not automatically remove side effects.

**"YAML or JSON are declarative languages."** That cannot be concluded solely from format. YAML and JSON primarily represent data structures. Declarative meaning depends on the schema, API, and engine consuming that data.

**"A language can belong to only one paradigm."** False. Modern languages typically support multiple styles. A program can combine query descriptions, functional transformations, imperative loops, and object-oriented operations.

## 8. Consequences for Design, Optimization, and Testing

Correctly distinguishing the three concepts helps clarify what to test and which assumptions to avoid.

### 8.1. When Designing an API

An API aiming to support a declarative style should clarify its domain model and let users express goals with data or expressions that have stable semantics.

Helpful principles:

- **Separate description from execution**: construct the query or configuration first, execute in a clear step.
- **Clarify ordering contracts**: specify which operations may be reordered and which must preserve order.
- **Limit hidden side effects**: keep data transformations pure where possible; place side effects at recognizable boundaries.
- **Define defaults and conflicts clearly**: avoid having the same description yield unpredictable results due to implicit defaults.
- **Provide validation or preview steps**: validation, explain plans, or dry-runs help catch issues before real execution.
- **Report domain-level errors**: point out unsatisfied conditions, conflicting configurations, or invalid resources.

There is no need to turn every API into a declarative one. For workflows with mandatory business step order, an imperative API can be clearer and more accurate.

### 8.2. When Optimizing

Declarativeness can open more optimization space because the engine understands the goal or relationships between transformations. However, optimization authority is always bounded by semantics.

- For SQL, inspect indexes, statistics, and query plans; do not rely on a fixed physical plan if the DBMS does not guarantee it.
- For Stream, examine traversal counts, stateful intermediate operations, allocation overhead, and parallel execution conditions.
- For constraint solvers, pick suitable models and variable domains; measure solve time and understand solver limits.
- For desired state, track drift between actual and desired state, convergence time, controller errors, and idempotency.

A concise description does not guarantee efficient execution. Measurement on representative data and environments is required.

### 8.3. When Testing

Testing should stick to the observable contract:

| System | What to Test | Assumptions to Avoid |
|---|---|---|
| SQL | Row sets, values, constraints, and ordering when ORDER BY is present | Default row order or execution plans staying fixed |
| Stream | Pipeline output, empty cases, boundary data, and guaranteed parallel behavior | Intermediate callbacks always running exactly once |
| Logic/constraint | Valid solutions, unsatisfiable cases, rule correctness, and optimization objectives | The solver always picking the same solution if not guaranteed by contract |
| Desired state | Validation, post-reconciliation state, repeatability, and drift handling | Submitting configuration once means state has already converged |
| Builder API | Final state, validation errors, and operation order guaranteed by docs | Fluent shape means operations have no side effects |

For APIs capable of optimizing or parallelizing, favor testing results and invariants rather than internal details outside the contract. When call order or call count is a business requirement, test it directly and confirm the API actually guarantees it.

## 9. A Quick Classification Workflow at Work

When encountering a new technology or code snippet, walk through this process:

1. **Identify what is being classified**: a code snippet, an entire language, or an API?
2. **Read what the user must provide**: goals, rules, constraints, or step-by-step operations?
3. **Locate the execution component**: library, query planner, interpreter, solver, or controller?
4. **Read the contract on ordering and side effects**: what may the engine optimize, and what must it preserve?
5. **Check how errors and results are represented**: syntax errors, constraint errors, unsatisfiability, state conflicts, or runtime errors?
6. **State conclusions at the right level**: e.g. "this is a declarative-style snippet in Java using the Stream API", rather than saying "Java is a declarative language".

Level-accurate phrasing makes technical communication more precise and avoids debates rooted purely in terminology.

## Conclusion

The three concepts differ in level of analysis:

- **Declarative style** describes how a code snippet expresses results or rules.
- **Declarative language** has syntax and semantics designed to describe queries, relations, constraints, or state; an engine interprets that description.
- **Declarative-looking API** is a library interface that may help users express intent declaratively, though one must inspect the execution contract to know its true degree of declarativeness.

When evaluating, ask what the author is describing, who chooses the execution strategy, which ordering is guaranteed, and how side effects are managed. Those questions are more informative than looking merely at syntax or technology names.
