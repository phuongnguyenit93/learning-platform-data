# Roles of Interpreter, Compiler, and Inference Engine

In declarative programming, the author describes data, results, relations, rules, constraints, or a desired state. An engine must read that description, understand its meaning, and perform the corresponding work. Depending on the technology, the engine may interpret expressions, compile them into an intermediate representation, optimize an execution plan, infer conclusions, or continuously reconcile system state.

The three concepts **interpreter**, **compiler**, and **inference engine** often appear together in the same system while serving different roles:

- An interpreter evaluates a program representation or an execution plan.
- A compiler transforms a description at one level of abstraction into another representation for checking, optimization, or execution.
- An inference engine applies facts and rules to find conclusions that match a query.

They are not three mutually exclusive choices. A system may parse and compile rules first and then use an inference engine for reasoning; a DSL may be interpreted directly or compiled to bytecode; a database may optimize a query into a physical plan and then use an executor to run that plan.

## 1. Viewing the End-to-End Path from Declaration to Result

A declarative program typically passes through multiple layers. Exact layer names and boundaries vary by technology, but the diagram below helps locate the role of each component.

~~~mermaid
flowchart TD
    A["Source declaration: SQL, rules, DSL, configuration"] --> B["Parsing"]
    B --> C["AST or syntactic representation"]
    C --> D["Semantic and type checking"]
    D --> E["Intermediate representation"]
    E --> F["Normalization and optimization"]
    F --> G["Execution plan or executable code"]
    G --> H["Interpreter, runtime, or executor"]
    G --> I["Inference engine or solver"]
    H --> J["Results or side effects"]
    I --> J
    J --> K["Observation, testing, and feedback"]
~~~

This is a conceptual map, not a mandatory pipeline for every product. A small interpreter may go straight from an AST to a result. An inference engine may receive preloaded facts and rules. A controller may read decoded configuration and proceed directly to a reconciliation loop. A large system may involve multiple compilation stages and multiple different runtimes.

Four questions can be used to understand an engine:

1. **What input does it take?** Query text, a syntax tree, bytecode, a set of facts, a constraint model, or a state configuration?
2. **What does it transform or infer?** Parsing, type checking, plan optimization, rule application, or solution search?
3. **What does it produce?** A plan, executable code, a set of conclusions, a solution, a result set, or actions that change the system?
4. **What is observed and controlled?** Execution time, memory, errors, correctness, transactions, and side effects?

## 2. Compiler: Transforming a Description into a More Suitable Form

A compiler takes a source-level representation and transforms it into another representation. The input may be a programming language, SQL, a DSL expression, or a rule set. The output may be machine code, bytecode, a normalized syntax tree, an intermediate representation (IR), a query plan, or a data format that a runtime can process.

### 2.1. Common Tasks

A compiler may perform the following tasks:

- **Parsing:** checking whether the input string conforms to the grammar and building a syntactic structure.
- **Semantic analysis:** checking names, types, variable scopes, function signatures, and semantic rules.
- **Normalization:** converting multiple equivalent ways of writing something into a unified form for easier processing.
- **Intermediate representation generation:** turning the source structure into an AST, IR, or another logical model.
- **Optimization:** eliminating redundant computations, pushing filter conditions down earlier, simplifying expressions, or choosing a more efficient representation.
- **Code or plan generation:** producing machine code, bytecode, other source code, or an execution plan for an engine.

Not every compiler performs every step. An SQL processor may focus on generating and optimizing a query plan; a general-purpose language compiler may generate machine code; a small DSL may only turn expressions into a type-checked AST.

### 2.2. Why Intermediate Representations Matter

A source representation is usually convenient for humans, whereas a runtime needs a clear structure to process. For example, the query:

~~~sql
SELECT customer_id
FROM orders
WHERE status = 'PAID'
  AND total_amount > 1000000;
~~~

Describes the customer IDs taken from order rows that satisfy two conditions; if a customer has multiple matching orders, the SQL result may contain that ID multiple times because the query does not use DISTINCT. The SQL processor may produce a logical plan consisting of filtering and projection. The optimizer may normalize expressions and use statistics and indexes to choose a physical plan. The executor then runs physical operators such as scan, filter, and projection.

~~~mermaid
flowchart LR
    A["Source SQL"] --> B["Logical plan"]
    B --> C["Optimizer"]
    C --> D["Physical plan"]
    D --> E["Executor"]
    E --> F["Result rows"]
~~~

A logical plan states what operations are needed at the logical level. A physical plan describes the concrete way to carry them out, such as a table scan versus an index scan, or a hash join versus a nested-loop join. Two different physical plans can produce the same logical result while having different costs.

### 2.3. Compilation Is Not Synonymous with Execution

Compilation typically produces something executable, but the compiler does not necessarily run that program. A runtime, virtual machine, executor, or external system handles execution.

This is especially important in declarative programming: a compiler may turn a description into a plan, yet an engine must still evaluate data, infer conclusions, or carry out actions. Having a compiler does not eliminate the role of the runtime.

## 3. Interpreter: Evaluating Representations and Coordinating Execution

An interpreter takes a parsed representation or an intermediate code form and evaluates it. Depending on the design, an interpreter may walk the AST directly, read bytecode, or coordinate a plan composed of multiple operators.

### 3.1. Two Common Ways of Organizing an Interpreter

**AST interpretation:** the interpreter traverses the syntax tree and executes the meaning of each node. For example, a conditional expression DSL may have comparison nodes, AND nodes, and field reference nodes. The interpreter takes input data, evaluates each node, and returns true or false.

**Bytecode or IR interpretation:** a compiler translates the program into simpler intermediate instructions. A virtual machine reads each instruction and updates the stack, registers, or execution state. This separates source syntax from the runtime and can make it possible to implement multiple languages on the same virtual machine.

### 3.2. Example of a Rule DSL

Suppose an application has a simple DSL to determine whether a customer receives a discount:

~~~text
customer.tier == "gold" AND order.total >= 1000000
~~~

An interpreter can:

1. Read the expression's AST.
2. Look up the values of customer.tier and order.total in the current context.
3. Evaluate the first comparison.
4. Evaluate the second comparison if needed.
5. Combine the results according to the AND rule.
6. Return the condition result to the business processing layer.

If the expression is evaluated repeatedly, the system can cache the AST or compile the expression to bytecode to reduce overhead. Even then, the semantics of the condition remain defined by the DSL.

### 3.3. Interpreters Are Not Inherently Slow

Interpreters are often described as flexible but slower than compilers. This is only a tendency in certain architectures, not an absolute law. Performance depends on representation, optimization, caching, runtime, data, and function call overhead. An interpreter can optimize expressions, cache parse results, or use a JIT to compile hot paths.

Conversely, compiled code can also run slowly if the algorithm, data structures, or execution plan are unsuitable. When evaluating performance, measure actual behavior rather than inferring from the label "compiled" or "interpreted".

## 4. Inference Engine: Applying Facts and Rules to Find Conclusions

An inference engine takes a set of facts, rules, and usually a query. It finds conclusions supported by those facts and rules. This is the core component of logic programming and certain rule-based systems.

### 4.1. Fact, Rule, and Query

- **Fact:** a provided event or relation, such as parent(mai, an).
- **Rule:** a clause stating what relation can be inferred when other conditions hold.
- **Query:** a question asking the engine to find satisfying values or conclusions.
- **Predicate:** the name of a relation together with its argument list, for example parent(X, Y).
- **Variable:** a symbol representing an unknown value.

A Datalog-style example:

~~~prolog
edge(a, b).
edge(b, c).
edge(c, d).

reachable(X, Y) :- edge(X, Y).
reachable(X, Z) :- edge(X, Y), reachable(Y, Z).

?- reachable(a, Who).
~~~

The facts describe the edges of a graph. The first rule states that a direct edge is also a reachable relation. The second rule states that if there is an edge from X to Y and Y reaches Z, then X reaches Z. The final query asks for the vertices reachable from a. The example illustrates logical semantics; actual syntax and evaluation order depend on the engine.

### 4.2. Unification and Matching

**Unification** is the process of finding variable assignments so that two expressions or two relations are compatible. When the engine considers a rule, it must find values that make the rule's condition part match known facts or existing conclusions.

For example, given the fact parent(mai, an) and the pattern parent(X, Y), the engine can assign X = mai and Y = an. That assignment is then used to check the rest of the rule or derive a new conclusion.

Some rule systems use pattern matching between condition patterns and event data. For systems with many facts and many rules, the engine may use index structures or a matching network such as RETE to avoid re-matching all data after every change.

### 4.3. Forward Chaining and Backward Chaining

Two common inference strategies are:

| Strategy | Starting Point | How It Works | Suitable When |
|---|---|---|---|
| Forward chaining | From known facts | Fires rules whose conditions are satisfied, produces new facts, and continues | Event data arrives continuously and related conclusions must be kept up to date |
| Backward chaining | From a goal or query | Finds rules that can prove the goal, then traces back the conditions that need proving | There is a specific query and only what is needed to answer it should be computed |

For example, an authorization system may use forward chaining to update derived permissions when a membership relation changes. A Prolog-style logic query typically uses backward chaining to prove a goal from facts and rules.

These are two common strategies, not the entirety of reasoning algorithms. An engine may combine multiple strategies or organize evaluation under a different model.

### 4.4. Fixed Point and Recursion

In positive Datalog over a finite domain, the engine can apply rules repeatedly to add new facts until no new conclusions remain. That stable set of facts is a **fixed point** of inference.

General idea:

1. Start from the initial facts.
2. Find rules whose conditions hold.
3. Derive new conclusions.
4. Add the new conclusions to the fact set.
5. Repeat until no new conclusions are produced.

With recursive rules, the engine needs to control iteration and avoid redundant reprocessing. Some engines use semi-naive evaluation to focus on new facts generated in the previous round. When negation, external functions, or richer constructs are present, termination conditions and result semantics can be more complex; one cannot assume every logic program terminates.

### 4.5. Inference Engine vs. Constraint Solver

An inference engine focuses on deriving conclusions from facts and rules. A constraint solver focuses on finding variable assignments that satisfy all constraints simultaneously.

For example:

- Asking "Is An a descendant of Mai?" is a relational inference question.
- Asking "Can 12 employees be scheduled into 6 shifts with no overlapping schedules?" is a constraint satisfaction problem.

A solver may also perform constraint propagation to deduce which domain values are no longer feasible. However, its goal and computation model differ from deriving relations from facts and rules. A large system may combine both.

## 5. Three Distinct Roles That Can Work Together

| Component | Core Question | Typical Inputs | Direct Output |
|---|---|---|---|
| Compiler | Which representation should the description be converted to for checking, optimization, or execution? | Source, AST, rules, query | Normalized AST, IR, bytecode, machine code, or plan |
| Interpreter/runtime | How should this representation be evaluated? | AST, bytecode, IR, or execution plan | Values, data streams, operation results, or actions |
| Inference engine | Which conclusions follow from the facts and rules? | Facts, rules, query | Bindings, conclusions, or a new set of facts |
| Constraint solver | Is there a variable assignment satisfying the conditions? | Variables, domains, constraints, objective | One or more solutions, infeasible status, or unknown |
| Controller/reconciler | What needs to be done so actual state converges toward desired state? | Desired state and observed state | Corrective actions together with new state |

These components can be arranged into a chain. For example, a policy DSL may have a compiler that converts expressions into IR, an interpreter that evaluates IR per transaction, and an inference engine that supplies membership relations derived from organizational data. If the policy also requires resource allocation, a constraint solver can solve the assignment problem.

Do not call every execution component an interpreter, or call every algorithm that automatically produces results an inference engine. Base the distinction on the inputs, transformations, and outputs that the component is responsible for.

## 6. Seeing the Engine's Role Across Declarative Families

### 6.1. SQL: Compiler-Like Planner and Query Executor

In SQL, the database management system typically parses the query, validates table/column names and types, builds a logical plan, optimizes it, and selects a physical plan. The executor runs the operators and returns result rows.

The compiler and optimizer may be separated into multiple modules or reside together in the query processor. The executor may run physical operators using an iterator model, vectorized execution, or custom generated code. Therefore, saying SQL is "compiled" only describes part of the path; one must examine how the specific engine executes plans.

The key artifact to inspect is the query plan. It shows how the engine chooses scans, joins, sorts, or aggregations. If a query is slow, examine estimated versus actual row counts, indexes, joins, and per-operator costs before guessing at SQL edits.

### 6.2. Java Stream: Java Compiler and Pipeline Runtime

The Java compiler compiles Java code and lambdas into bytecode according to the language specification and Java version. At runtime, the JVM executes the bytecode; the JIT compiler may compile hot code paths to machine code.

The Java Stream API adds a pipeline model. Intermediate operations such as filter and map are typically declared upfront; a terminal operation such as count, collect, or reduce triggers data traversal. The Stream runtime coordinates the processing steps, while lambdas supply the behavior for each operation.

Thus multiple layers participate: the Java compiler compiles the program, the JVM runtime executes bytecode, the JIT may optimize hot code, and the Stream runtime orchestrates the pipeline. A Stream pipeline should not be confused with an inference engine: it transforms and aggregates elements according to supplied functions rather than deriving facts from a set of logic rules.

### 6.3. Logic and Rule Engines: Inference Engine

In Prolog or Datalog, a parser reads facts, rules, and queries; the system may normalize or compile them into internal structures. The inference engine then performs unification, matching, search, chaining, or fixed-point evaluation depending on the model.

A business rule engine may use a production-rules model: when facts match a condition, a rule fires and may produce results or trigger actions. This business use of rules can differ significantly from pure logic semantics. One must check precedence mechanisms, firing order, potential looping, and side effects of each rule.

### 6.4. Constraints: Modeling, Propagation, and Search

The user declares variables, domains, constraints, and sometimes an objective function. The solver builds internal structures, propagates constraints to narrow domains, and then searches over remaining feasible assignments.

A solver can return one solution, multiple solutions, prove infeasibility, or report that no conclusion was found within resource limits. Distinguish **infeasible** (the model has no solution) from **unknown/timeout** (undetermined within the allowed time).

### 6.5. DSL: Choosing Interpretation or Compilation

A DSL does not dictate how it is executed. A small DSL may be interpreted directly from an AST. A larger DSL may compile to IR or bytecode. A query DSL may be translated into a query plan; a policy DSL may be translated into expression trees or rules for an inference engine.

When designing a DSL, clearly specify:

- Valid syntax and how errors are reported.
- Data types, name scopes, and expression semantics.
- Checking time: at configuration load time, compile time, or runtime.
- Target representation and the runtime responsible for execution.
- Data access permissions and side effects allowed by the DSL.

### 6.6. Desired State: Controller and Reconciliation Loop

In desired-state configuration, the user describes the target state. A controller reads the configuration, validates it, observes the actual state, and computes actions to reduce the difference. The controller repeats this cycle because actual state can change after the previous pass.

A controller is not necessarily a compiler or an inference engine. It is the component coordinating a feedback loop. Inside the controller, it may still use a parser, validator, solver, or rule engine. Actions such as creating, updating, and deleting resources must be designed to be safe on retry and observable.

## 7. End-to-End Example: From Policy to Result

Suppose a store has a policy: gold-tier customers receive a 10% discount if the order reaches at least one million VND; gold tier is inferred from historical total spending.

Responsibilities can be separated as follows:

1. **Data source:** stores orders and customer information.
2. **Query:** SQL computes total spending per customer.
3. **Inference:** a rule engine applies rules to conclude whether a customer has gold tier.
4. **Expression evaluation:** an interpreter or runtime evaluates the order condition and discount rate.
5. **Transaction execution:** the application computes the final price and persists the result in an appropriate transaction.

An illustrative rule snippet:

~~~prolog
gold_customer(Customer) :-
    total_spent(Customer, Amount),
    Amount >= 10000000.
~~~

An illustrative policy expression snippet:

~~~text
gold_customer(customer)
AND order.total >= 1000000
THEN discount_rate = 0.10
~~~

These two snippets illustrate the idea, not the standard syntax of a specific engine. The inference part determines customer eligibility from data; the policy evaluation part uses that conclusion to decide the discount rate. Mixing everything into one indistinguishable block of code makes testing and changing the policy harder.

When designing a real system, clarify when total spending data is updated, at what point the transaction reads the data, which rule takes precedence if policies overlap, and whether applying the discount can be safely repeated.

## 8. Optimization: What Do Compiler, Interpreter, and Inference Engine Optimize?

Each component has its own optimization goals:

| Component | Optimization Examples | Condition That Must Hold |
|---|---|---|
| Compiler | Constant folding, dead-code elimination, IR normalization | Preserve observable semantics |
| Query optimizer | Join reordering, index scan selection, predicate pushdown | Return results matching query semantics |
| Interpreter/runtime | AST caching, parse result caching, reduced allocations, JIT | Do not alter guaranteed results or behavior |
| Inference engine | Fact indexing, shared pattern matching, semi-naive evaluation | Neither miss valid conclusions nor derive invalid ones |
| Constraint solver | Stronger propagation, variable-selection heuristics, branch pruning | Only prune branches proven unable to yield a valid solution |
| Controller | Skip actions when resource already matches, batch changes, controlled retry | Drive state toward target safely and repeatably |

Optimization must respect semantics. For example, reordering two pure filters can be safe in many cases; reordering operations with side effects can change behavior. An inference engine may pick a different rule order if the semantics guarantee the same set of conclusions, whereas a business rule engine may have an observable firing order. In that case, reordering is no longer a harmless internal change.

For a solver, heuristics can change the time to find a solution or which first solution is returned. If any solution is acceptable, this may be fine; if an optimal solution is required, the engine must either prove optimality or clearly report search limits.

## 9. Testing and Debugging at the Right Layer

When a result is wrong, do not look only at the declaration lines. Identify which layer introduced the discrepancy.

| Layer | Diagnostic Question | Useful Evidence |
|---|---|---|
| Syntax | Was the input parsed correctly? | Parser error, AST |
| Semantics | Do names, types, and conditions mean what was intended? | Type error, validation result, normalized expression |
| Compilation/optimization | Does the IR or plan preserve the intended meaning? | IR, logical plan, physical plan |
| Execution | Did the runtime evaluate data and operators accurately? | Trace, logs, profiler, intermediate results |
| Inference | Which facts and rules produced the conclusion? | Explanation trace, rule activation, proof or binding |
| Constraint solving | Why is there or isn't there a solution? | Solver status, constraint conflict, search statistics |
| State reconciliation | Why did the controller issue an action? | Desired state, observed state, diff, and reconciliation log |

A useful test suite should include:

- **Syntax tests:** valid and invalid inputs are recognized accurately.
- **Semantic tests:** types, names, scopes, and boundary conditions are handled properly.
- **Equivalence tests:** forms intended to be equivalent yield the same observable result.
- **Rule tests:** required conclusions are derived and disallowed conclusions are not inferred.
- **Solver tests:** feasible, multiple-solution, infeasible, and timeout cases.
- **Side-effect tests:** verify data or resources change only according to the defined policy.
- **Repeatability tests:** rerun with the same input to verify idempotency where required.

For an inference engine, a right answer is not enough if you cannot explain which facts and rules produced it. An explanation trace or proof helps developers trace the provenance of a conclusion. For a controller, knowing desired state, observed state, and chosen actions is essential to understand why the system keeps issuing changes.

## 10. Learning and Practice Roadmap

You can progress from program structure to specialized engines in order:

### Stage 1: Understand Parser, AST, and Semantics

Write a small arithmetic or conditional expression. Observe the parser building an AST, then evaluate the tree yourself using a simple interpreter. Test syntactically invalid input and syntactically valid but ill-typed input to distinguish the two error categories.

**Goal:** understand why source text must be parsed into structure before execution.

### Stage 2: Understand Compiler and Intermediate Representation

Take an expression and translate its AST into a simple IR. Perform a safe optimization such as constant folding, then compare results before and after optimization.

**Goal:** understand how a compiler transforms representations and must preserve semantics.

### Stage 3: Read Query Plans and Runtime Behavior

Write a few SQL queries with filters, joins, and aggregations. Inspect logical and physical plans if the DBMS supports them; change data or indexes and compare the plans.

**Goal:** distinguish query intent from how the executor carries it out.

### Stage 4: Build a Set of Facts and Rules

Describe membership, management, and access-permission relations. Write rules deriving transitive relations, then issue queries to retrieve conclusions. Add new data and observe forward or backward chaining if supported by the engine.

**Goal:** understand matching, unification, recursion, and conclusion provenance.

### Stage 5: Try a Constraint Solver

Model a small shift-scheduling problem with variables, domains, and constraints. Create feasible, infeasible, and multi-solution cases. Try changing heuristics or time limits if the solver allows it.

**Goal:** distinguish relational inference from solution search and understand solver result statuses.

### Stage 6: Read a Real-World DSL or Controller

Study a DSL in a familiar domain. Identify its parser, validator, compiler, or interpreter. For desired state, trace a change from target configuration through diff to reconciliation action.

**Goal:** accurately identify the role of each component in a complete system.

## 11. Choosing an Execution Approach for a System

When building a declarative system, choosing an interpreter, compiler, or inference engine should be based on the kind of work involved.

- Use an **interpreter** when you need flexible expression evaluation, small syntax, fast feedback on configuration load, or easy extensibility of behavior.
- Use a **compiler** when you need early checking, normalization, optimization, targeting an existing runtime, or lower overhead on repeated execution.
- Use an **inference engine** when the problem has facts, rules, derived relations, and queries that require proving or finding conclusions.
- Use a **constraint solver** when the problem needs variable assignments satisfying multiple conditions or optimizing a criterion.
- Use a **controller** when you must maintain a target state in an environment that can constantly change.

Many real systems combine these approaches. For instance, a compiler checks and translates a policy DSL into IR; an interpreter evaluates the IR; an inference engine supplies derived relations; a solver solves an allocation problem; a controller maintains the workers needed to process work. Clear boundaries make it possible to test each part, observe costs, and pinpoint the source of bugs.

When learning a new technology, trace the path of a concrete declaration: where it is parsed, what representation it turns into, which component optimizes it, who executes or infers it, and how results are observed. That is the most practical way to understand the roles of interpreter, compiler, and inference engine in declarative programming.
