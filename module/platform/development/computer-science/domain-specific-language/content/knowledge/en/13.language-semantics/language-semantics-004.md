# Operational Semantics

In a Domain-Specific Language (DSL), syntax prescribes how a program is written, whereas semantics determines what the program means. A well-grounded approach to describing semantics in computer science is **operational semantics**. This method explains the meaning of a program by describing the steps an abstract machine performs when executing the program.

Rather than merely stating that an expression "evaluates to 12" or a rule "permits shipping", operational semantics specifies the initial state, the operation performed, the next state, and the conditions for the process to continue or terminate. Consequently, DSL designers can precisely specify how expressions are evaluated, variables are updated, conditions are checked, rules are triggered, events are emitted, and errors are handled.

Operational semantics is particularly useful when a DSL involves expressions, statements, control flow, state, or effects on external systems. It also helps development teams build interpreters, runtimes, test suites, and documentation with a shared understanding of language behavior.

## 1. What Is Operational Semantics?

**Operational semantics** describes the meaning of a program through its progression within an abstract execution system. The program is treated as a structure undergoing execution; each execution step can transform the program structure, the memory state, or both.

For example, consider a simple expression DSL:

```text
so_luong * don_gia + phi_giao_hang
```

Operational semantics must determine:

1. Where `so_luong`, `don_gia`, and `phi_giao_hang` are looked up.
2. How each name's value is retrieved.
3. Whether multiplication is performed before addition.
4. Whether the types and units of operands are compatible.
5. Whether the operation produces a new value or mutates any state.
6. What happens if a variable is missing, types mismatch, or an arithmetic error occurs.

If `so_luong = 2`, `don_gia = 100000 VND/unit`, and `phi_giao_hang = 15000 VND`, the result may be `215000 VND`, provided the DSL defines currency multiplication and addition that way. An operational description clarifies the process that produces the result rather than simply giving a sample output.

### 1.1. Abstract Machine

Operational semantics typically assumes an **abstract machine**. This is not necessarily a physical CPU or an implemented virtual machine. It is a simplified model containing the components needed to explain the DSL's behavior.

An abstract machine may include:

- The program or expression currently being evaluated.
- A name environment mapping variable names to values or storage locations.
- An abstract store holding mutable state.
- A call stack or control context if the DSL has functions.
- A set of domain functions the program is permitted to invoke.
- An event system or business state if the DSL describes workflows.
- Error rules and termination conditions.

The abstract machine only needs to be rich enough to define behaviors observable by DSL users. If the DSL has no mutable variables, a store may not be needed. If the DSL only declares constraints, the machine may need only a data model and an expression evaluator.

### 1.2. Meaning Described via Execution Steps

An operational step can be written with a state-transition arrow:

```text
initial_state  ->  next_state
```

For example, in an imperative DSL:

```text
x = 2 + 3
```

may proceed through the abstract steps:

```text
x = 2 + 3
    -> x = 5
    -> memory state has x = 5
```

Each arrow represents a transition permitted by the semantics. Rules must be explicit enough that two implementations conforming to the same specification cannot independently choose differing behaviors.

## 2. Why Does a DSL Need Operational Semantics?

A DSL can have concise, readable syntax yet remain ambiguous in behavior. Operational semantics supplies an exact specification for both the runtime and users.

### 2.1. Defining Execution Behavior

Operational semantics answers questions such as:

- In what order are expressions evaluated?
- Does `AND` short-circuit?
- Which scope's variable does an assignment statement modify?
- Is a rule applied once or repeatedly while its condition holds?
- When multiple rules are satisfied simultaneously, which runs first?
- When a step fails, does the program halt or continue?

These decisions can directly impact business outcomes.

### 2.2. Clarifying the Semantics of Domain Constructs

DSLs often feature domain operations such as `tinh_phi`, `phe_duyet`, `chuyen_trang_thai`, `phan_bo_tai_nguyen`, or `ap_dung_chinh_sach`. Operational semantics can specify the data read, preconditions, produced effects, and return values of each operation.

For instance, `chuyen_trang_thai don_hang den DA_GIAO` might only be valid once the order has been handed over and delivery confirmation exists. Semantics must state the validation step and state transformation clearly.

### 2.3. Providing a Foundation for Interpreters and Runtimes

An interpreter needs to know how to evaluate each AST node. If the semantic specification is vague, different developers may implement the evaluator differently. Operational descriptions supply concrete rules as a basis for implementation.

### 2.4. Supporting Testing and Debugging

When semantics is described using steps and conditions, teams can write tests for individual rules, inspect before-and-after states, and pinpoint the first step that diverges from expected output.

### 2.5. Distinguishing Valid and Invalid Behavior

Operational semantics can define precisely when a program makes progress, when it raises an error, when it gets stuck, or when it terminates normally. This is vital for DSLs authorized to modify data or processes.

## 3. Execution Configurations and Formal Notation

To describe operational semantics, we first define a **configuration**. A configuration holds enough components to represent the current state of the program.

### 3.1. Simple Configurations

For a DSL with only pure expressions, a configuration may simply be the expression being evaluated:

```text
<e>
```

Where `e` is an expression. A transition from one expression to another is denoted:

```text
e -> e'
```

Read as "expression `e` takes one step and becomes expression `e'`".

### 3.2. Configurations with Environment and Store

For a DSL with variables, a configuration can be written:

```text
<c, env, store>
```

Where:

- `c` is the statement or expression currently executing.
- `env` maps variable names to locations or values.
- `store` maps storage locations to current values.

If the DSL does not distinguish names from storage locations, `env` and `store` can be merged into a single simple mapping. Separating them is useful when modeling reassignable variables, references, or nested scopes.

### 3.3. Transition Relation

An execution step is represented by the relation:

```text
<c, env, store> -> <c', env', store'>
```

This states that the current configuration transitions to the next configuration. The prime (`'`) denotes the subsequent version of the corresponding component; it is not a derivative.

If an execution takes multiple steps, we can write:

```text
S0 -> S1 -> S2 -> ... -> Sn
```

`S0` is the initial configuration and `Sn` is the final configuration if the process terminates.

### 3.4. Judgments

A **semantic judgment** is a formal statement about a program or configuration. For example:

```text
env, store |- e : T
```

Read as "in environment `env` and store `store`, expression `e` has type `T`". This is a typing judgment, typically part of static semantics or a type system.

A big-step evaluation judgment can be written:

```text
<e, env, store> ⇓ <v, store'>
```

Read as "expression `e`, in the initial environment and store, evaluates to value `v` and resulting store `store'`".

Notation varies across documents. What matters is defining the meaning of every symbol clearly before using it.

## 4. Inference Rules

Operational semantics is commonly presented using **inference rules**. Each rule has premises above a horizontal bar and a conclusion below it.

General form example:

```text
Premise 1    Premise 2    ...    Premise n
-------------------------------------------
                Conclusion
```

If all premises hold, the conclusion may be derived. A rule not only states the result but also specifies the conditions under which that result is valid.

### 4.1. Rule for Literals

A numeric literal evaluates to its own value:

```text
---------------------------  (E-Number)
<n, env, store> ⇓ <n, store>
```

This rule states that a numeric value `n` requires no environment lookup and leaves the store unchanged.

### 4.2. Rule for Variables

Suppose `env(x) = l` and `store(l) = v`, where `l` is the storage location of variable `x`. Then:

```text
env(x) = l       store(l) = v
--------------------------------  (E-Variable)
<x, env, store> ⇓ <v, store>
```

The rule requires the variable name to be bound to a valid location and that location to hold a value. Otherwise, semantics must define a reference error or uninitialized-variable error.

### 4.3. Rule for Addition

Suppose both operands evaluate to numbers and addition is supported:

```text
<e1, env, store> ⇓ <n1, store1>
<e2, env, store1> ⇓ <n2, store2>
-------------------------------------------  (E-Add)
<e1 + e2, env, store> ⇓ <n1 + n2, store2>
```

This rule illustrates evaluating the left operand first, then evaluating the right operand in the store updated by the left side. If the DSL only allows pure expressions, `store1` and `store2` equal `store`.

For domain types such as `Money`, addition also requires that both values share the same currency or have an explicit conversion rule. Type constraints may be enforced statically or checked at runtime.

### 4.4. Premises and Applicability Conditions

A rule must state sufficient conditions to avoid undefined behavior. For example, division requires a non-zero denominator. If the condition is not met, a dedicated error rule can be provided:

```text
<e1, env, store> ⇓ <n1, store1>
<e2, env, store1> ⇓ <0, store2>
-------------------------------------------  (E-DivideByZero)
<e1 / e2, env, store> ⇓ <error(DIVIDE_BY_ZERO), store2>
```

This is an illustrative notation. A DSL can also use exceptions, a `Result` type, or immediate execution halt on error.

## 5. Big-Step Semantics

**Big-step semantics** (also called natural semantics) describes the relationship between the initial program and its final result. Instead of recording every intermediate step, it focuses on the question: what value or state does this program evaluate to?

### 5.1. Evaluation Notation

For expressions, one can write:

```text
<e, env, store> ⇓ <v, store'>
```

Where `⇓` denotes complete evaluation. For a pure expression that does not mutate state, the notation can be shortened to:

```text
e ⇓ v
```

### 5.2. Example Evaluating an Arithmetic Expression

Suppose a DSL has the expression `2 + 3 * 4`, and multiplication has higher precedence than addition. Big-step rules can yield:

```text
3 * 4 ⇓ 12
2 + 12 ⇓ 14
```

The overall expression result is `14`. A big-step description does not necessarily depict syntactic substitution steps, though a derivation tree can be drawn to show how sub-rules were applied.

### 5.3. Rules for Conditionals

For an `if` statement, the two basic big-step rules are:

```text
<b, env, store> ⇓ <true, store1>
<c1, env, store1> ⇓ <result, store2>
------------------------------------------------  (S-IfTrue)
<if b then c1 else c2, env, store> ⇓ <result, store2>
```

```text
<b, env, store> ⇓ <false, store1>
<c2, env, store1> ⇓ <result, store2>
------------------------------------------------  (S-IfFalse)
<if b then c1 else c2, env, store> ⇓ <result, store2>
```

The two rules state that only the selected branch is executed. If `b` does not return a valid Boolean or returns `unknown`, the DSL needs a separate rule.

### 5.4. Advantages of Big-Step

- Easy to present the final outcome of an expression or statement.
- Well suited to DSLs with relatively simple expression evaluation and rules.
- Clearly expresses the relationship between inputs, results, and post-execution state.
- Closely mirrors how recursive evaluators are written.

### 5.5. Limitations of Big-Step

Big-step typically hides intermediate states. If a loop never terminates, there is no successful big-step derivation describing it. When a program runs forever or gets stuck, simple big-step semantics may fail to show how far it progressed.

Big-step can also obscure when side effects happen, function call ordering, or how an error arises mid-step. When those details matter, small-step is usually a better fit.

## 6. Small-Step Semantics

**Small-step semantics** describes how a program progresses one small step at a time. Each step modifies part of the expression or configuration. This approach is also called structural operational semantics (SOS) when transition rules are defined over syntactic structure.

### 6.1. Step Transition Notation

For pure expressions:

```text
e -> e'
```

For stateful programs:

```text
<c, store> -> <c', store'>
```

A sequence of steps is denoted:

```text
S0 -> S1 -> S2 -> ...
```

Each arrow is a single small step permitted by a rule.

### 6.2. Basic Computation Rules

For example, adding two literals can be reduced:

```text
2 + 3 -> 5
```

With nested expressions:

```text
2 + (3 * 4)
-> 2 + 12
-> 14
```

Small-step clearly shows that multiplication reduces before addition completes.

### 6.3. Left-to-Right Evaluation Rules

If the DSL specifies evaluating the left operand first, we can define:

```text
e1 -> e1'
-------------------------  (E-AddLeft)
e1 + e2 -> e1' + e2
```

Only once the left side is a value `v1` may the right side reduce:

```text
e2 -> e2'
-------------------------  (E-AddRight)
v1 + e2 -> v1 + e2'
```

Finally, when both sides are numbers:

```text
n1 + n2 -> n3
-------------------------  (E-AddCompute)
```

Where `n3` is the addition result defined over the corresponding numeric type.

### 6.4. Final States and Stuck States

A configuration is a **final state** if no further steps are needed or possible and it represents a valid result.

A **stuck state** is a configuration that is not a valid result yet has no defined transition. For example, if a DSL forbids adding a Boolean and a number and lacks an error rule, the expression `true + 2` can become stuck.

A sound specification should avoid unintended stuck states. It can either define explicit type error rules or guarantee that all statically checked programs can never reach an ill-typed configuration.

### 6.5. Advantages of Small-Step

- Exposes intermediate states and execution order.
- Suitable for loops, recursion, control flow, and side effects.
- Can describe non-terminating or stuck programs.
- Useful for debuggers, traces, and step-by-step testing.
- Helps analyze evaluation order and interactions between statements.

### 6.6. Limitations of Small-Step

The number of rules can be larger than in big-step. A simple expression needs multiple rules to describe every evaluation position. Specifications can therefore grow long and harder to read when the DSL has many constructs.

## 7. Comparing Big-Step and Small-Step

The two styles complement each other. A DSL does not have to pick only one; big-step can describe pure expressions while small-step describes state or side effects.

| Criterion | Big-step | Small-step |
|---|---|---|
| Primary focus | Final result | Individual state transition steps |
| Common notation | `⇓` | `->` or `→` |
| Intermediate states | Usually not shown | Shown directly |
| Infinite loops | Hard to describe progression | Can describe infinite transition sequences |
| Mid-step errors | May be folded into error result | Can pinpoint the exact failing step |
| Specification length | Usually shorter | Usually more detailed |
| Applications | Expression evaluation, pure rules | Stateful runtimes, control flow, and effects |

For example, with `x = 1; x = x + 1`, big-step can describe the final state `x = 2`. Small-step can show first that the variable is initialized to `1` and then updated to `2`.

## 8. Environment, Store, and State

DSLs with variables or mutable objects require a state model. Operational semantics must state clearly how names are resolved and where values are stored.

### 8.1. Environment

The environment (`env`) maps variable names to values or storage locations. Example:

```text
env = {
    "so_luong" -> location_1,
    "don_gia"  -> location_2
}
```

Environments can be nested to support local and global scopes. During name lookup, the runtime searches the current scope and may continue to parent scopes per scoping rules.

### 8.2. Store

The store maps storage locations to values:

```text
store = {
    location_1 -> 2,
    location_2 -> Money(100000, VND)
}
```

When a variable is reassigned, the environment can preserve the name-to-location mapping while the store updates the value at that location. This separation helps model references and mutable variables.

### 8.3. Variable Scope

The DSL must determine the lifetime and visibility of variables:

- Program-wide or module-wide.
- Within a function.
- Within a statement block.
- Within a single execution.
- Across a long-running workflow session.

Scoping rules govern name lookup, variable shadowing, and when values are reclaimed.

### 8.4. Assignment and State Updates

For statement `x = e`, the runtime evaluates `e` first and then updates the storage location of `x`.

Pseudocode:

```text
evaluate e in env and store -> value v and store1
resolve x in env -> location l
store2 = store1 updated with l -> v
result = store2
```

The specification must state what happens if `x` is undeclared, is a read-only property, or if the type of `v` does not match.

## 9. Operational Semantics of Statements

Expressions produce values; statements typically control state or execution order. An imperative DSL needs rules for each statement type.

### 9.1. Empty Statement

An empty statement does not change state:

```text
<skip, store> -> <done, store>
```

The names `skip` and `done` are merely illustrative symbols.

### 9.2. Assignment

For `x = e`, evaluate `e` first, then update `x`. If the expression has side effects, this ordering must be documented.

### 9.3. Sequencing

For `c1; c2`, the runtime executes `c1` first. Only after `c1` completes normally does `c2` proceed.

```text
<c1, store> -> <c1', store1>
--------------------------------  (S-SequenceStep)
<c1; c2, store> -> <c1'; c2, store1>
```

When `c1` finishes:

```text
<done; c2, store> -> <c2, store>
```

If `c1` raises an error or cancels, the DSL must define whether `c2` executes. Normally, an unrecovered error terminates the statement sequence.

### 9.4. Conditionals

For `if`, only the branch corresponding to the condition value executes. If the condition evaluates to `unknown`, an additional rule or an indeterminate-condition error is needed.

### 9.5. Loops

For `while b do c`, if `b` is true, execute `c` and re-evaluate `b`; if false, exit the loop.

```text
while true do c
-> c; while true do c
```

This is a conceptual unfolding. When a DSL permits loops, the runtime needs resource limits or cancellation mechanisms to prevent unintended infinite execution.

### 9.6. Functions and Calls

Function-call semantics must define how arguments are evaluated, parameter scopes are created, function bodies execute, return values are handled, and the caller's environment is restored.

If the DSL supports recursive functions, stack limits or corresponding execution safeguards must be specified. If functions invoke external services, how errors and side effects propagate must be defined.

## 10. Operational Semantics for Domain Data Types

DSLs often feature domain types such as money, distance, time, weight, status, or identifiers. Operations on them must be defined according to domain meaning.

### 10.1. Currency

Adding two monetary values is usually valid only when they share the same currency code:

```text
Money(100000, VND) + Money(20000, VND)
    -> Money(120000, VND)
```

If currency codes differ, the DSL may report a type error or require a conversion specifying an explicit exchange rate and timestamp. You should not blindly add two numbers and keep an arbitrary currency code.

### 10.2. Units of Measure

Distances can be normalized to a base unit before comparison:

```text
5 km -> 5000 m
5000 m == 5 km -> true
```

Operations must preserve dimensionality. `5 km + 2 kg` is invalid even if both are stored numerically.

### 10.3. Time

For dates and times, define time zones, calendars, precision, and duration arithmetic. `DateTime + Duration` can yield a new instant, while `DateTime - DateTime` can yield a `Duration`.

Month or year arithmetic does not always correspond to a fixed number of days. For example, adding one month to the end of a month requires explicit calendar rules.

### 10.4. Statuses and Enums

Enum values can normally be compared for equality/inequality. Ordering such as `PENDING < APPROVED` should be permitted only if the domain model explicitly defines that ordering. Identifier names or declaration order do not automatically imply business ordering.

### 10.5. Object References

Comparing two references may check identity rather than content equality. The DSL must specify whether `==` on objects checks identity or structural equality.

## 11. Operational Semantics for Declarative and Rule DSLs

Not every DSL executes statements sequentially. Declarative DSLs typically describe desired states or constraints; the runtime determines how to evaluate, verify, or translate those descriptions into actions.

### 11.1. Constraint Evaluation

A constraint such as:

```text
may_chu.cpu >= 4
```

can be evaluated over a resource model. The outcome is `true`, `false`, `unknown`, or an error if the property is invalid, depending on DSL semantics.

### 11.2. Semantics of Conditional Rules

A rule may take the form:

```text
rule mien_phi_giao_hang {
    when don_hang.tong_tien >= 500000 VND
    then ap_dung_mien_phi
}
```

The runtime must define:

- Is the rule evaluated over a single object or an entire dataset?
- Is the condition evaluated once or whenever data changes?
- Does the action execute immediately or merely produce a decision?
- Can a rule fire multiple times or only once?
- If multiple rules trigger simultaneously, how is order or priority determined?
- When an action modifies data, are rules re-evaluated?

### 11.3. Rule Engines and Inference Loops

A rule engine may run a cycle:

1. Read the current data state.
2. Find rules whose conditions are satisfied.
3. Build the agenda of pending rule activations.
4. Select a rule according to a priority strategy.
5. Execute or propose the action.
6. Update state and re-evaluate if needed.
7. Halt when no matching rules remain or a termination condition is reached.

This is a stateful operational model. The specification must prevent infinite re-triggering, define ordering, and resolve conflicts.

### 11.4. Declarative Infrastructure DSLs

For DSLs describing desired state, the runtime can compare the declared configuration against actual state and generate a plan to create, update, or delete resources. Semantics must distinguish **computing a plan** from **applying a plan**.

For example, `server.count = 3` means three servers are desired. The runtime does not necessarily provision three servers while parsing; it can generate a plan and await confirmation before applying it.

## 12. Side Effects and Environment Interaction

A DSL program can read data, write data, call services, send notifications, or alter external state. These behaviors are side effects and must be described in operational semantics.

### 12.1. Pure Functions vs. Effectful Functions

Pure functions depend solely on their parameters and return a result without modifying external state. Effectful functions can read or write external systems.

Examples:

- `tinh_tong(a, b)` can be a pure function.
- `ghi_nhat_ky(event)` writes logs.
- `gui_email(address, content)` sends emails.
- `cap_nhat_ton_kho(sku, amount)` updates inventory data.

Semantics must state which functions are callable, what permissions are required, and how errors propagate.

### 12.2. Separating Evaluation from Action Application

For policy DSLs, a safe design evaluates first to produce a decision, then lets the host application apply that decision via its own workflow.

```text
DSL program + input data
           |
           v
    Evaluate rules
           |
           v
  Decision / Action Plan
           |
           v
Check permissions and state
           |
           v
     Apply effects
```

This separation supports dry runs, previews, and decision verification before persisting data.

### 12.3. Transactions and Rollback

If a rule makes multiple changes, the DSL or host must define atomicity. For instance, updating order status and deducting inventory may need to succeed together.

Not all external services participate in the same transaction. For distributed actions, the host application may need compensation mechanisms or workflows when one step succeeds and another fails.

### 12.4. Determinism

A program is deterministic if the same program and same input state always yield the same behavior/result under the defined model. Reading the system clock, random numbers, network data, or unstable ordering can cause results to vary.

If the DSL permits non-deterministic sources, they should be placed in the execution context or clearly specified in the semantics. This aids testing, reproducibility, and auditing.

## 13. Error and Exception Semantics

Operational semantics must define what happens when a step cannot complete normally.

### 13.1. Error Categories

- Syntax error: the program is rejected by the parser.
- Reference error: a name or object does not exist.
- Type error: operands are incompatible.
- Domain error: an invariant or business rule is violated.
- Execution error: division by zero, exceeded limit, or invalid condition.
- Integration error: an external service does not respond or returns malformed data.
- Permission error: the program is not authorized to perform the operation.
- Infrastructure error: out of memory, timeout, or interrupted process.

### 13.2. Exceptions as an Operational Outcome

Evaluation results can be modeled in two forms:

```text
Normal(value, state)
Error(errorInfo, state)
```

Sequential rules must then clarify whether the next statement runs if the first returns `Error`. For unrecoverable errors, remaining statements are typically skipped.

### 13.3. Recoverable Error Handling

A DSL may support `try/catch` constructs, `Result` values, or error-handling branches. You must define which error types are catchable, which are uncatchable, and whether post-error state remains valid.

### 13.4. Partial Failure

For DSLs executing multiple actions, earlier actions may succeed before a later one fails. Semantics must indicate which state is retained, which operations are rolled back, and whether the return value marks partial success.

## 14. Time and Event Semantics

Workflow or scheduling DSLs often depend on time and events. Operational semantics must specify how events mutate state and trigger rules.

### 14.1. Events

Events represent facts that have occurred, such as `DonHangDaThanhToan`, `KienHangDaBanGiao`, or `PipelineFailed`. The runtime can ingest events, update the model, and evaluate relevant rules.

### 14.2. Instants and Durations

An expression `now + 24 hours` requires knowing where `now` comes from, which time zone is used, and what the duration unit means. When using real time, inject a clock into the context so tests can supply fixed timestamps.

### 14.3. Timeouts and Deadlines

A DSL may state that a step must finish before a deadline. The runtime must define the start anchor, how elapsed time is measured, behavior when the deadline is missed, and how system pauses are handled.

### 14.4. Duplicate Events and Arrival Order

In distributed systems, events can arrive duplicated or out of order. If the DSL processes event streams, specify deduplication, ordering keys, time windows, and late-event handling.

## 15. Concurrency and Non-Determinism

Some DSLs allow multiple tasks or rules to execute concurrently. When they do, execution order can affect outcomes.

### 15.1. Sequential Execution

In a sequential model, steps run in a defined order. This is simple, predictable, and often appropriate for small DSLs.

### 15.2. Parallel Execution

If two tasks are independent, the runtime can run them concurrently. However, if they read or write shared state, synchronization and conflict resolution rules are required.

### 15.3. Race Conditions

A race condition occurs when the result depends on the interleaving order of concurrent operations. For example, two rules both reading stock quantity `1` and reserving one unit can result in negative stock.

Semantics must prescribe locks, transactions, priority ordering, or appropriate conflict-handling mechanisms.

### 15.4. Determinism in Concurrent Environments

A runtime can permit parallel execution while still guaranteeing deterministic results for independent tasks. If ordering affects outcomes, the specification must either mandate an ordering or explicitly allow multiple valid outcomes.

## 16. Operational Semantics vs. Other Semantic Approaches

Operational semantics is one of several ways to define language meaning. It can be combined with denotational and axiomatic semantics.

### 16.1. Denotational Semantics

Denotational semantics maps language constructs to mathematical objects representing their meaning. For example, an expression can be mapped to a function from environment to value.

Its strength lies in describing meaning abstractly and supporting mathematical reasoning. It focuses less on individual machine execution steps.

### 16.2. Axiomatic Semantics

Axiomatic semantics describes programs through logical assertions about pre- and post-execution states. A common form is the Hoare triple:

```text
{P} C {Q}
```

Read as: if precondition `P` holds and statement `C` terminates normally, then postcondition `Q` holds.

Example:

```text
{x = 2}
x = x + 3
{x = 5}
```

### 16.3. Comparison

| Approach | Focus | Primary Question |
|---|---|---|
| Operational | Execution steps | How does the program progress? |
| Denotational | Mathematical object representing meaning | Which function or value does the program correspond to? |
| Axiomatic | Pre/post logical assertions | Which properties does the program guarantee? |

These approaches are not mutually exclusive. Operational semantics can define behavior, Hoare logic can prove a rule preserves invariants, and denotational semantics can study equivalence.

## 17. From Operational Semantics to an Interpreter

An interpreter can be built directly from operational rules. Each AST node type is evaluated by a corresponding function or handler branch.

### 17.1. Expression Evaluator

Pseudocode:

```java
Value evaluate(Expression expression, Environment env) {
    return switch (expression) {
        case NumberLiteral n -> new NumberValue(n.value());
        case VariableReference v -> env.lookup(v.name());
        case BinaryExpression b -> {
            Value left = evaluate(b.left(), env);
            Value right = evaluate(b.right(), env);
            yield applyOperator(b.operator(), left, right);
        }
    };
}
```

This is a simplified example. If the DSL defines short-circuiting for `AND` or `OR`, the evaluator must not unconditionally evaluate both operands as shown above. It must evaluate the left side first and evaluate the right side only when needed.

### 17.2. Statement Executor

A statement interpreter can return a new state:

```java
ExecutionState execute(Statement statement, ExecutionState state) {
    if (statement instanceof Assignment assignment) {
        Value value = evaluate(assignment.expression(), state.environment());
        return state.withUpdatedVariable(assignment.name(), value);
    }

    if (statement instanceof Sequence sequence) {
        ExecutionState next = execute(sequence.first(), state);
        return execute(sequence.second(), next);
    }

    throw new EvaluationException("Unsupported statement");
}
```

In a real implementation, you must also model error results, `return`, `break`, `continue`, side effects, resource limits, and source locations.

### 17.3. Big-Step or Small-Step When Implementing?

A recursive evaluator resembles big-step: it takes a node and returns the final result. A virtual machine or step-by-step debugger resembles small-step: it holds the current configuration and performs one transition at a time.

Runtime architectures can use both. For example, pure expressions are evaluated recursively while a workflow engine uses a state machine to orchestrate long-running steps.

### 17.4. Preserving Source Code Mappings

AST nodes should retain source spans so runtime errors point to the exact expression or statement. If programs compile to bytecode, a source map from instructions back to AST nodes or source positions is needed.

## 18. Testing Operational Semantics

A semantic specification must be translated into executable test cases. Each operational rule should have examples demonstrating both applicability conditions and outcomes.

### 18.1. Testing Individual Rules

For each expression or statement kind, test:

- Basic valid cases.
- Edge cases.
- Incompatible types.
- Missing or `unknown` data.
- Evaluation errors.
- Before and after states.

### 18.2. Testing Step Sequences

With small-step, intermediate states can be verified directly. Example:

```text
<x = 2 + 3, store0>
-> <x = 5, store0>
-> <done, store1>
```

Where `store1` holds `x = 5`.

### 18.3. Testing Equivalence of Big-Step and Small-Step

For normally terminating programs, verify that big-step and small-step yield the same final result. This helps uncover discrepancies between two specifications or two implementation modules.

### 18.4. Testing Invariants

If the DSL has invariants, verify that every valid transition preserves them or only allows transitions to invariant-satisfying states. For example, inventory quantity must never become negative after a reservation operation.

### 18.5. Testing Errors and Side Effects

Verify that extension functions are invoked only when conditions allow, actions do not execute during dry runs, and mid-sequence errors adhere to halt or rollback policies.

### 18.6. Testing Determinism and Concurrency

Re-run the same program with the same context to verify stable outputs. For parallel tasks, test permitted interleavings and ensure no out-of-spec states arise.

## 19. End-to-End Example: Operational Semantics of a Shipping Fee DSL

Suppose a DSL allows declaring free-shipping rules and fee calculations:

```text
policy giao_hang_chuan {
    free_when tong_tien >= 500000 VND
    base_fee = 30000 VND
    fee_per_km = 5000 VND/km
}
```

The runtime receives order data:

```text
order = {
    tong_tien: 650000 VND,
    khoang_cach: 8 km
}
```

### 19.1. Determining Initial State

The context can be modeled as:

```text
env = {
    tong_tien -> loc_1,
    khoang_cach -> loc_2
}

store = {
    loc_1 -> Money(650000, VND),
    loc_2 -> Distance(8, km)
}
```

### 19.2. Evaluating the Free-Shipping Condition

Expression:

```text
tong_tien >= 500000 VND
```

Evaluated by looking up `tong_tien`, constructing the currency literal, and applying the comparison. Because `650000 >= 500000`, the result is `true`.

### 19.3. Selecting the Policy Branch

Policy semantics can specify:

```text
if free_when then shipping_fee = 0
else shipping_fee = base_fee + distance * fee_per_km
```

When the condition holds, the runtime takes the free-shipping branch and skips computing the other branch if the DSL specifies short-circuit conditional branch evaluation.

### 19.4. Result

```text
Decision {
    order_id: DH102,
    shipping_fee: 0 VND,
    reason: FREE_THRESHOLD_MET
}
```

The result above assumes the free-shipping policy applies to the entire shipping fee. If the business still charges remote-area surcharges or heavy-item surcharges, semantics must describe application order and exceptions. That cannot be deduced solely from the `free_when` syntax.

### 19.5. When the Condition Is False

If the order total is `400000 VND`, the free-shipping condition returns `false`. The runtime evaluates:

```text
base_fee + distance * fee_per_km
= 30000 + 8 * 5000
= 70000 VND
```

The runtime returns a fee of `70000 VND`. The specification must also cover rounding, fee caps, distance units, and handling when `khoang_cach` is absent.

## 20. Principles for Writing Operational Semantic Specifications

A useful specification should be both precise and actionable for implementation and testing.

### 20.1. Define Configurations

State clearly the program, environment, store, context, domain data, and which parts belong to execution state.

### 20.2. Define All Result Forms

Distinguish normal termination, return values, errors, cancellations, timeouts, `unknown` states, and partial effects if supported by the DSL.

### 20.3. Specify Evaluation Order

State operand order, short-circuiting, statement ordering, rule priority, and behavior when multiple tasks apply simultaneously.

### 20.4. Define Domain Types and Operations

Each operator and domain function needs a type contract, applicability conditions, results, and errors. Units, time zones, enums, and identifiers must have unambiguous meaning.

### 20.5. Describe Side Effects

Specify which data is read or written, which permissions are required, whether transactions are atomic, and what happens if a step fails.

### 20.6. Avoid Undefined Behavior

If a case is unsupported, define an error or rejection behavior. Do not leave it to the runtime's ad-hoc implementation details.

### 20.7. Use Verifiable Examples

Each rule should include example inputs, initial configuration, results or state-transition sequences, and error cases. Examples should cover edge cases, not just happy paths.

## 21. Common Mistakes

### 21.1. Describing Only Results and Omitting State

For DSLs with variables or side effects, final outputs do not reveal intermediate states or operation order. Describe the environment, store, or state machine whenever they affect behavior.

### 21.2. Failing to Define Evaluation Order

Two evaluators may invoke functions in different orders and produce different side effects. Publish evaluation order and short-circuiting rules.

### 21.3. Confusing Errors with False

An unmet condition, unknown data, and an evaluation error are distinct cases. Do not automatically coerce all of them to `false`.

### 21.4. Ignoring Final States vs. Stuck States

A program with no remaining transitions has not necessarily terminated successfully. Specifications must distinguish final states from stuck states.

### 21.5. Executing External Actions During Evaluation

Doing so hinders dry runs, rollbacks, and testing. For policy DSLs, separate decisions from the effect-application step.

### 21.6. Leaving Multiple Matching Rules Undefined

A rule engine can activate multiple rules at once. Define priorities, ordering, or conflict-resolution policies.

### 21.7. Using Unrepresentative Examples

One correct fee calculation does not prove all cases work. Test thresholds, different units, missing data, service failures, and exceptions.

### 21.8. Letting Specification and Interpreter Drift Apart

If runtime code changes without updating documentation, users and implementers develop conflicting mental models. Conformance test suites should tie directly to operational rules.

## 22. Key Terms to Remember

| Term | Meaning |
|---|---|
| Operational Semantics | Describing program meaning through execution steps |
| Abstract Machine | An abstract machine model used to formalize program execution |
| Configuration | The current state of the program and execution environment |
| Transition Relation | A relation describing how one configuration transitions to another |
| Inference Rule | A deduction rule with premises and a conclusion |
| Big-step Semantics | Describing the relation from a program to its final result |
| Small-step Semantics | Describing individual progression steps of a program |
| Structural Operational Semantics (SOS) | Operational semantics defined over syntactic structure |
| Environment | Mapping variable names to values or storage locations |
| Store | Mapping storage locations to current values |
| Final State | A configuration that has terminated in a valid manner |
| Stuck State | A configuration that is not a valid result and has no defined transition |
| Side Effect | An observable effect beyond the returned value |
| Determinism | The property that the same inputs and state yield the same behavior/outcome per specification |
| Hoare Triple | The form `{P} C {Q}` describing pre- and postconditions of a statement |
| Denotational Semantics | Describing meaning by mapping programs to mathematical objects |
| Axiomatic Semantics | Describing correctness via logical assertions |

Operational semantics provides a systematic way to express how a DSL actually works. By specifying configurations, inference rules, evaluation order, state, effects, and errors, development teams can turn language descriptions into an explicit execution contract. That contract forms the foundation for building a runtime that is consistent, testable, and explainable to domain users.
