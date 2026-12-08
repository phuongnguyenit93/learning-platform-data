# Dynamic Semantics

## 1. What Is Dynamic Semantics?

In a Domain-Specific Language (DSL), syntax specifies which constructs users are permitted to write. Semantics specifies what those constructs mean. **Dynamic semantics** describes what happens when a DSL program or specification is executed: how values are computed, how state changes, which operations are performed, and what results are produced.

For example, a policy DSL might allow writing:

~~~text
discount "Gold member"
  when customer.tier == GOLD
   and order.total >= 2000000 VND
  then apply 10 percent
~~~

Syntax tells us that a policy has a name, a condition, and an action. Dynamic semantics must answer concrete questions:

- When is the policy evaluated?
- Where do `customer.tier` and `order.total` come from?
- In what order are the two conditions evaluated?
- If the first condition is false, is the second condition evaluated?
- What happens if the order total is missing or uses the wrong currency?
- If both conditions are true, how is the discount calculated and applied?
- Does applying the discount mutate the order's state?
- If persisting the result fails, how does the system handle it?

A DSL can parse cleanly yet still have undefined or inconsistently implemented dynamic semantics. For instance, two backends receiving the same expression but handling `null`, time, or evaluation order differently can produce different results. Therefore, dynamic semantics must be clearly specified and verified in the execution environment.

## 2. Distinguishing Dynamic Semantics from Syntax and Static Semantics

These three layers are commonly considered separately:

| Layer | Key Question | Example |
|---|---|---|
| Syntax | Is this construct written according to the grammar? | Missing `then` keyword or parentheses |
| Static semantics | Is the construct valid under types, names, scope, and pre-execution rules? | Comparing `Money` with `Duration` |
| Dynamic semantics | At runtime, what does the construct do and what result does it produce? | Evaluating the condition and applying the discount |

Consider the expression:

~~~text
order.total >= 2000000 VND
~~~

- The parser verifies that the expression conforms to the grammar.
- The semantic analyzer checks that `order.total` has a currency type and that the unit is compatible with `VND`.
- The runtime retrieves the order total from the context, performs the comparison, and returns a `Boolean` result or an error according to the DSL contract.

Static checks catch many errors before execution, but they cannot always know actual runtime data values. A property may have a valid `Money` type yet have no value at runtime. Conversely, dynamic semantics should not have to guess things that can be determined with certainty during the static phase.

## 3. Identifying the DSL's Unit of Execution

Before describing dynamic rules, it is necessary to determine what the runtime executes. Depending on the DSL, that unit may be:

- An expression evaluated against a context.
- A rule checked against an object.
- A policy consisting of a condition and an action.
- A workflow consisting of steps and states.
- A configuration file loaded to drive an application.
- A query executed against a data source.
- A resource declaration translated into deployment operations.

Not every DSL is a general-purpose programming language. A declarative policy DSL might lack loops, variables, or user-defined functions. Nevertheless, it still has dynamic semantics: the runtime must determine how to evaluate policies, combine results, and produce the corresponding effects.

### 3.1 Separating Specification from Runtime

A typical architecture comprises the following components:

~~~text
DSL source
    |
    v
Lexer / Parser
    |
    v
AST / IR
    |
    v
Static validation
    |
    v
Runtime / Evaluator
    |
    +--> Environment / Context
    |
    +--> State
    |
    +--> Services / Effects
    |
    v
Result / State transition / Output
~~~

The AST or IR represents the user's intent. The runtime supplies the data and rules to interpret that intent. Separating these two parts allows a specification to be validated, stored, evaluated, or executed across different contexts.

## 4. Environment and Context at Execution Time

An expression often needs external data to produce a result. The **environment** or **evaluation context** is the set of information the runtime provides during evaluation.

Example:

~~~text
discount = order.total * 10 percent
~~~

The expression needs to know `order.total`. If the DSL can reference `customer.tier`, the current date, or store configuration, those values must also be supplied.

A context may include:

- Input values of the transaction or request.
- Bound variables and parameters.
- Accessible domain objects.
- A clock or evaluation timestamp.
- Runtime configuration and policy version.
- Callable services.
- User identity or execution permissions.

Java model example:

~~~java
record EvaluationContext(
    Order order,
    Customer customer,
    Clock clock,
    String policyVersion
) {}
~~~

This is an illustrative model. A real context should contain only the data and capabilities the DSL requires. You should not pass an entire application container or an object with arbitrary access to all services if a policy only needs to read a few properties.

### 4.1 Name and Value Lookup

When the runtime encounters an identifier such as `order.total`, it needs to determine:

1. Whether the name was already resolved during the static phase.
2. Which object the property belongs to.
3. Whether the current context provides that object.
4. Whether the value exists and has the appropriate type.
5. Whether access permissions allow reading that value.

If name resolution has produced symbol references, the runtime can use the resolved identifier instead of repeatedly looking up name strings. This reduces typo-related bugs and clarifies scoping.

### 4.2 Missing Values and Null

Dynamic semantics needs to distinguish:

- A present and valid value.
- A `null` value.
- An unprovided property.
- An object not found.
- A value unreadable due to a data source error.

These states may require different handling. For example, `customer.middleName` may validly be `null`, whereas a missing `order.total` may be a data error. You should not automatically turn all such cases into `false` or `zero`.

## 5. Environment, State, and Configuration

In languages with mutable variables or changing state, the runtime must describe not only current values but also how values are stored and updated.

A general model:

- **Environment** maps names or symbols to storage locations.
- **Store** maps storage locations to current values.

Notation:

\[
\rho : Name \rightarrow Location
\]

\[
\sigma : Location \rightarrow Value
\]

The environment tells which location a name `x` refers to; the store tells what value that location currently holds. In an immutable declarative DSL, an environment mapping names directly to values may suffice without a mutable store.

### 5.1 Example with Variables

Suppose a DSL allows:

~~~text
let base = 100
let tax = 10
let total = base + tax
~~~

The runtime can:

1. Evaluate expression `100` and bind the value to `base`.
2. Evaluate expression `10` and bind the value to `tax`.
3. Look up `base` and `tax`.
4. Compute the sum.
5. Bind the value `110` to `total`.

If the DSL permits reassignment:

~~~text
let count = 1
count = count + 1
~~~

the runtime must determine whether assignment updates an existing location or creates a new binding, the variable's scope, and how undeclared variables are handled.

### 5.2 Nested Scopes

With nested blocks:

~~~text
let rate = 5
scope {
  let rate = 10
  apply rate
}
apply rate
~~~

The DSL must define shadowing rules. If the inner block creates a new binding, the `apply` inside the block uses `10`; the `apply` outside uses `5`. If shadowing is forbidden, the second declaration must raise an error. This is a static semantics rule combined with runtime lookup behavior.

### 5.3 When Configuration Is Read

A configuration value may be read when:

- Loading the DSL file.
- Initializing the runtime.
- Starting a request.
- Evaluating each expression.

The read timing affects whether configuration changes take effect immediately or only on subsequent executions. Snapshot or live-reload policies should be documented so results are predictable.

## 6. Expression Evaluation Rules

Dynamic semantics must define how each kind of expression is evaluated. For example, with arithmetic:

~~~text
1 + 2 * 3
~~~

If multiplication has higher precedence than addition, the result is `7`. If the runtime evaluates left-to-right without considering precedence, the result could become `9`. Being parseable is not enough to determine computation; semantics must define grouping and evaluation order.

### 6.1 Literals

Literals typically evaluate to their corresponding values:

~~~text
42
"ACTIVE"
true
~~~

The runtime constructs values of type `Integer`, `String`, or `Boolean` as defined by the DSL. For money, date, or duration literals, the runtime must construct the specified domain types.

### 6.2 Identifiers

Identifiers are evaluated by looking them up in the environment or context:

~~~text
order.total
~~~

The result depends on the `order` object of the current execution. If there is no binding or no access permission, the runtime returns a structured error per the contract.

### 6.3 Binary Operators

For the expression:

~~~text
left + right
~~~

Semantics must define:

- Evaluation order of the two operands.
- Which types are permitted for addition.
- Whether implicit type conversion occurs.
- What type the result has.
- Behavior on overflow or invalid values.
- Whether evaluation produces side effects.

### 6.4 Logical Operators and Short-Circuiting

With `AND`:

~~~text
conditionA and conditionB
~~~

The DSL may specify short-circuiting: if `conditionA` is `false`, `conditionB` is not evaluated because the overall result is already determined to be `false`.

With `OR`, if `conditionA` is `true`, `conditionB` may be skipped.

Short-circuiting matters when the second expression is expensive, accesses data, or can error. If the DSL wants pure, side-effect-free expressions, order should still be defined so results remain consistent.

### 6.5 Function and Service Calls

A function call expression:

~~~text
is_eligible(customer)
~~~

The runtime must determine which function is called, how arguments are evaluated, what permissions are required, and how error results propagate. If the DSL only allows a registered set of functions, the function name must be resolved and validated before execution.

Identifiers in a DSL should not automatically become arbitrary method calls on Java objects. Use a registry or controlled API to define the capabilities the DSL is allowed to invoke.

## 7. Evaluation Order

Evaluation order can alter results when expressions have side effects, errors, or access mutable data.

Example:

~~~text
check_balance(account) and reserve_funds(account)
~~~

If the DSL evaluates left-to-right with short-circuiting, `reserve_funds` only runs when `check_balance` returns `true`. If the order is undefined, two runtimes may behave differently.

Decisions to make:

- Are operands evaluated left-to-right or by another rule?
- Do `AND`/`OR` short-circuit?
- Are function arguments evaluated before or during the call?
- Can an expression be evaluated multiple times?
- Is the runtime allowed to reorder expressions for optimization?
- Are expressions with side effects forbidden inside conditions?

For declarative DSLs, a safe choice is pure condition expressions whose results are determined by the context without mutating state. Actions with side effects should be represented separately.

## 8. Semantics of Statements and Control Structures

If the DSL has statements, sequential execution behavior must be defined.

### 8.1 Sequence

~~~text
step A
step B
step C
~~~

Sequential semantics normally executes `A`, then `B`, then `C`. It is necessary to specify what happens if `A` fails: stop immediately, branch to an error handler, retry, or proceed to `B`.

### 8.2 Conditional

~~~text
if condition
  then actionA
  else actionB
~~~

The runtime evaluates `condition`, then executes one branch based on the result. If `condition` is indeterminate or raises an error, the DSL must specify whether that produces an error, takes a default branch, or enters a distinct state.

### 8.3 Repetition

If the DSL supports loops:

~~~text
repeat 3 times
  notify customer
~~~

You must define the iteration count, ordering, behavior when an iteration fails, and resource limits. Infinite loops should not be permitted unless the runtime enforces bounding mechanisms.

### 8.4 Return, Break, and Continue

If the DSL includes flow-control statements, their scope of effect must be specified:

- Does `return` exit a rule, a function, or the entire workflow?
- Does `break` exit the nearest loop or a named block?
- How does `continue` advance to the next iteration?
- Is the statement valid outside its corresponding construct?

Some scoping conditions can be checked statically; runtime behavior must be defined in dynamic semantics.

## 9. Dynamic Semantics of Rules and Policies

Many business DSLs are declarative rule or policy languages. They do not necessarily have assignment statements or loops, yet still need evaluation rules.

Suppose:

~~~text
rule "Gold discount"
  when customer.tier == GOLD
   and order.total >= 2000000 VND
  then discount 10 percent
~~~

Semantics must define:

1. Is the rule evaluated over a single customer/order or a dataset?
2. Is each rule evaluated once or multiple times?
3. If multiple rules match, are all executed or only one?
4. Is priority determined by a `priority` field, file order, or another algorithm?
5. Is the action executed immediately or does it only produce a proposal?
6. If an action fails, are preceding actions rolled back?
7. Is the result stored together with the version of the rule applied?

### 9.1 Does a Rule Return a Result or Trigger an Effect?

Rules can be designed along two approaches:

- **Pure evaluation:** returns outcomes such as `eligible`, `discount amount`, or `reason` without modifying external systems.
- **Effectful execution:** sends notifications, updates orders, or creates transactions.

Separating the two steps often makes systems easier to test and control:

~~~text
evaluate(policy, context)
        |
        v
Decision / Proposed actions
        |
        v
authorize and execute
        |
        v
new state / effects
~~~

The evaluation outcome can be reviewed or checked for authorization before real actions are executed.

### 9.2 Multiple Matching Rules

If two rules both apply, the DSL must specify:

- Execute both or only one?
- Is there a priority order?
- Can results be combined?
- Can one rule exclude another?
- What happens if two actions conflict?

For example, a 10% discount rule and a 100,000 VND discount rule match simultaneously. The runtime needs to know whether to stack both discounts, pick the larger one, or apply a precedence policy. This decision cannot be inferred from grammar alone.

## 10. State Semantics and State Transitions

Some DSLs describe workflows, state machines, or business processes. In those cases, dynamic semantics centers on how the system transitions from one state to another.

Example:

~~~text
workflow "Order approval"
  state Draft
  state Submitted
  state Approved
  state Rejected

  transition Draft -> Submitted
    when submit_requested

  transition Submitted -> Approved
    when manager_approved

  transition Submitted -> Rejected
    when manager_rejected
~~~

Semantics must determine:

- The initial state.
- Events or conditions that trigger transitions.
- Which transitions are valid from each state.
- Whether multiple transitions can be satisfied simultaneously.
- What actions occur on entering or leaving a state.
- What happens when events arrive out of order.
- Whether state is persisted durably.

### 10.1 Transition as a Function

State transitions can be modeled as:

\[
\delta : State \times Event \rightarrow State
\]

Here \(\delta\) takes the current state and an event, returning the next state. If an event is invalid, the function may return an error or an explicit rejection outcome.

Example:

~~~text
delta(Draft, SubmitRequested) = Submitted
delta(Submitted, ManagerApproved) = Approved
delta(Submitted, ManagerRejected) = Rejected
~~~

A complex workflow may require adding context, guard conditions, and effects:

\[
\delta(State, Event, Context) \rightarrow (State', Effects)
\]

This separates the transition decision from external side-effect execution.

### 10.2 State Invariants

Semantics must preserve invariants. For example:

- A cancelled order cannot be approved.
- A completed transaction cannot be marked completed a second time.
- A workflow cannot transition to an undeclared state.

Invariants can be checked before and after each transition. If violated, the runtime must reject the change or transition to a defined error-handling mechanism.

## 11. Side Effects and Effects

A program can read data, write data, call services, send notifications, or create resources. These actions are **side effects**.

Example:

~~~text
then
  reserve inventory
  charge payment
  send confirmation
~~~

Dynamic semantics must describe:

- Order of actions.
- Conditions for executing each action.
- How results are passed between steps.
- Which actions can be retried.
- Which actions cannot be undone.
- How failures at any step are handled.

### 11.1 Separating Pure Expressions and Actions

A pure expression only computes a result from its inputs without altering external state. Example:

~~~text
order.total >= 2000000 VND
~~~

An action with side effects might be:

~~~text
send_email(customer.email)
~~~

Separating the two makes the runtime predictable and easy to test. Conditions can be evaluated multiple times without causing extra effects; actions are only invoked at the designated execution step.

### 11.2 Effect Model

A DSL can represent actions as data rather than executing them immediately:

~~~text
Decision:
  eligible = true
  effects = [
    ApplyDiscount(10 percent),
    AddAuditEntry("Gold policy matched")
  ]
~~~

The host application receives the list of effects, checks permissions, and executes them. This establishes a clear boundary between decision and impact. It also facilitates logging, reviewing, or running simulations before applying changes.

### 11.3 Retry and Idempotency

If an action calls an external service, a timeout does not reveal whether the service already performed the operation. Retrying can cause duplicate effects.

Semantics must specify:

- Which actions are allowed to retry.
- Whether there are retry limits and backoff intervals.
- Whether idempotency keys are used.
- How ambiguous outcomes are handled.
- Whether transaction IDs are recorded for reconciliation.

Retry should not be defined as a naive loop without considering the impact of the operation.

## 12. Error and Exception Semantics

A runtime must distinguish business outcomes from execution errors.

Examples:

- Not eligible for promotion: normal business outcome.
- Missing required property: data or context error.
- Division by zero: computation error unless the DSL defines another result.
- Service unreachable: infrastructure error.
- User lacks permission: authorization error or rejection under the contract.

A result model can be represented as:

~~~java
sealed interface EvaluationResult {
    record Success(Value value) implements EvaluationResult {}
    record Rejected(String reason) implements EvaluationResult {}
    record Failure(Diagnostic diagnostic) implements EvaluationResult {}
}
~~~

The above is an illustrative modeling approach. One must decide which errors are returned, which throw exceptions, and which are recoverable.

### 12.1 Fail-Fast and Error Accumulation

For an expression whose value is needed to continue, the runtime may stop immediately upon encountering an error. For a validator checking multiple independent fields, it may collect multiple errors and return them together.

The two strategies should not be mixed without explicit rules. Users need to know whether the runtime will continue evaluating conditions after an error or halt the entire policy.

### 12.2 Error Propagation

If a child function fails, the error may:

- Propagate up to the parent expression.
- Be caught and converted into a business outcome.
- Branch to an error path.
- Be recorded while the workflow transitions to a `Failed` state.

Catch scope and error transformation are part of dynamic semantics. Avoid swallowing errors and returning `false`, as doing so can turn a system failure into an incorrect business decision.

## 13. Transactions and Atomicity

A policy may perform multiple mutations that need to be treated as a single transactional unit.

Example:

~~~text
transaction:
  reserve inventory
  create order
  record payment
~~~

If `record payment` fails after inventory was reserved and the order was created, the system must specify whether to:

- Roll back all rollback-capable changes.
- Retain intermediate state for further processing.
- Issue compensating actions to undo the business effect.
- Flag the workflow for operator intervention.

### 13.1 Atomicity Within a Transaction

Inside a database transaction, operations can commit together or roll back on failure. However, a transaction does not automatically cover emails, payment APIs, or external services.

### 13.2 Saga and Compensation

For distributed workflows, a saga can be used: each step has a corresponding compensating action if a later step fails.

~~~text
reserve inventory
    |
    v
create order
    |
    v
charge payment
    |
    +--> success: complete
    |
    +--> failure: cancel order
                   release inventory
~~~

A workflow DSL must describe ordering, conditions, and compensating actions if the runtime is expected to execute this model. One must not assume every side effect can roll back like a database.

## 14. Time Semantics

Many business rules depend on time:

~~~text
promotion is active when
  now >= starts_at
  and now < ends_at
~~~

Dynamic semantics must define where `now` comes from and at what point it is fixed.

Questions to answer:

- Use absolute instants or local date-times?
- Which time zone applies?
- Does the interval include start and end boundaries?
- Is the clock read once for the entire policy or each time `now` is encountered?
- When replaying an old decision, use the current time or the event time?

### 14.1 Injecting the Clock

Do not call the system clock directly in multiple places if reproducible results are needed. Pass a `Clock` into the context:

~~~java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-12-15T10:00:00Z"),
    ZoneOffset.UTC
);
~~~

Tests can freeze the clock to verify exact start dates, end dates, and boundary timestamps.

### 14.2 Event Time and Processing Time

In event-processing systems:

- **Event time** is when the event actually occurred according to the event data.
- **Processing time** is when the runtime processes the event.

The two times can differ due to network latency or late-arriving data. The DSL must specify which time governs time-based conditions, especially for deadlines, policy validity windows, and late-event handling.

## 15. Concurrency Semantics and Event Ordering

If multiple requests or events are processed concurrently, results can depend on the order of state updates.

For instance, two requests simultaneously check a promo code with one remaining use. If both read the remaining count before either writes an update, the system may apply the promo beyond its limit.

Semantics must determine:

- Is a policy evaluated against a snapshot or the latest state?
- Are transitions serialized?
- When two events update the same object simultaneously, which event takes precedence?
- Is version control or optimistic locking enforced?
- Are duplicate events detected?
- Does the outcome guarantee ordering or only eventual consistency?

### 15.1 Determinism

An evaluation is deterministic if the same program, same context, and same relevant state yield the same result.

Determinism facilitates:

- Easier testing.
- Reproducing bugs from logs.
- Comparing results across backends.
- Auditing past decisions.

If the runtime depends on randomness, clocks, networking, or external state, those dependencies should be passed via context or recorded so runs can be reproduced.

### 15.2 Race Conditions

If an expression reads state and then acts based on that state, another request may modify the data between the two steps. Transactions, locks, version checks, or an appropriate protocol must be used to protect invariants.

A DSL can express intent, but the runtime and storage system must enforce the corresponding synchronization mechanisms. Race conditions cannot be solved by syntax alone.

## 16. Traces and Result Explainability

Users often need to know why a rule was applied or rejected. The runtime can generate an execution trace recording key steps:

~~~text
Rule: Gold member discount
  customer.tier == GOLD
    actual: GOLD
    result: true

  order.total >= 2000000 VND
    actual: 2500000 VND
    result: true

  action: apply 10 percent
  outcome: eligible
~~~

A trace may include:

- The evaluated rule or policy.
- The specification version.
- Permitted input values recorded.
- Step-by-step conditions and results.
- Proposed or executed actions.
- Timestamp and correlation ID.
- Errors or warnings.

Sensitive values should not all be logged unconditionally. Depending on audit and privacy requirements, logs may record only statuses, masked values, or decision reasons.

### 16.1 A Trace Is Not Semantics

A trace helps observe a single execution; it does not replace a semantic definition. If evaluation order or error handling is unspecified, logs merely show what the current implementation happened to do.

## 17. Formal Models for Describing Dynamic Semantics

There are multiple ways to describe semantics. Three commonly cited approaches are operational semantics, denotational semantics, and axiomatic semantics.

### 17.1 Operational Semantics

Operational semantics describes how a program progresses through execution steps. It closely mirrors how an interpreter or runtime is built.

**Big-step semantics** describes the relation from an initial expression to its final result:

\[
\langle e, \sigma \rangle \Downarrow v
\]

This reads: expression \(e\), when run in state \(\sigma\), evaluates to value \(v\).

Example addition rule:

\[
\frac{
  \langle e_1,\sigma\rangle \Downarrow v_1
  \qquad
  \langle e_2,\sigma\rangle \Downarrow v_2
}{
  \langle e_1 + e_2,\sigma\rangle \Downarrow v_1 + v_2
}
\]

The rule states that if the two operands evaluate to \(v_1\) and \(v_2\), the addition expression evaluates to their sum.

**Small-step semantics** describes each individual transition step:

\[
e \rightarrow e'
\]

Example:

~~~text
(1 + 2) * 3
    -> 3 * 3
    -> 9
~~~

Small-step is useful when you need to describe evaluation order, intermediate states, loops, or errors at a specific step.

### 17.2 Denotational Semantics

Denotational semantics maps a language construct to a mathematical object representing its meaning.

Example:

\[
\llbracket e \rrbracket : Environment \rightarrow Value
\]

The notation \(\llbracket e \rrbracket\) denotes the meaning of expression \(e\). Given an environment, it returns the corresponding value.

For stateful expressions, the mapping type can be extended to accept a store and return both a value and a new store:

\[
\llbracket e \rrbracket : Environment \times Store
\rightarrow Value \times Store
\]

Denotational semantics helps express meaning abstractly, with minimal coupling to how the runtime is implemented.

### 17.3 Axiomatic Semantics

Axiomatic semantics describes program correctness using assertions before and after execution. A familiar notation is the Hoare triple:

\[
\{P\}\ C\ \{Q\}
\]

Where:

- \(P\) is the precondition before execution.
- \(C\) is the statement or program.
- \(Q\) is the postcondition after execution, assuming the program terminates as specified.

Example:

~~~text
{balance >= 100}
withdraw(100)
{balance = old(balance) - 100}
~~~

This model is useful when a DSL describes operations that must guarantee invariants, permissions, or pre/postconditions.

### 17.4 Choosing the Right Level of Formality

Not every DSL needs a complete mathematical specification. For a small DSL, rule tables and examples may suffice to align behavior. For DSLs governing finance, distributed workflows, or multiple backends, formal specifications prevent differing interpretations and support proving key properties.

## 18. Complete Example: Evaluating and Executing a Discount Policy

Consider the DSL:

~~~text
policy "Gold discount"
  when customer.tier == GOLD
   and order.total >= 2000000 VND
  then discount 10 percent
~~~

### 18.1 Inputs

Context:

~~~text
customer.tier = GOLD
order.total = 2500000 VND
evaluation_time = 2026-12-15T10:00:00Z
~~~

### 18.2 Static Analysis

Before execution, the system confirms:

- `customer.tier` is a valid property.
- `GOLD` belongs to type `CustomerTier`.
- `order.total` has type `Money`.
- Literal `2000000 VND` has type `Money` with the same currency unit.
- Percentage `10` is within policy bounds.
- Action `discount` is valid in a policy context.

### 18.3 Dynamic Evaluation

1. Runtime receives the context.
2. Evaluates `customer.tier == GOLD`, yielding `true`.
3. Since the first operand is `true`, proceeds to evaluate `order.total >= 2000000 VND`.
4. Actual value is `2500000 VND`, yielding `true`.
5. Overall condition is `true`.
6. Runtime generates a proposal for a 10% discount.

If the discount base is the entire order total, the illustrative result is `250000 VND`. However, the calculation base rule must be defined in the domain; it cannot be inferred from syntax alone.

### 18.4 Executing Effects

The application can verify permissions and limits before applying:

~~~text
Evaluation result:
  eligible = true
  proposed_discount = 250000 VND

Execution:
  validate discount limit
  apply discount to order
  record policy version
  append audit event
~~~

If writing the audit step fails, the runtime must have a clear policy: roll back the change, retry, or flag for reconciliation. This belongs to the dynamic semantics of the action, not syntactic detail.

### 18.5 Ineligible Case

If `customer.tier` is `SILVER`, the first condition is `false`. With short-circuit `AND`, the runtime does not need to evaluate the order total condition. The result might be:

~~~text
eligible = false
reason = "CUSTOMER_TIER_NOT_ELIGIBLE"
~~~

If the DSL requires collecting all unmet reasons, the runtime can evaluate both conditions instead of short-circuiting. These two policies differ and must be chosen explicitly.

## 19. Testing Dynamic Semantics

Runtime testing should be grounded in confirmed rules and reproducible contexts.

### 19.1 Testing Values and Conditions

For each operator and rule, cover:

- True cases.
- False cases.
- Exact boundary values.
- Missing or `null` values.
- Invalid data types if they can slip past static validation.
- Boundary values against domain limits.

### 19.2 Testing Evaluation Order

Use expressions with observable call counts or error side effects to confirm short-circuiting:

~~~text
false and expensive_check()
true or expensive_check()
~~~

If semantics specifies short-circuiting, `expensive_check` must not be called in either example above.

### 19.3 Testing State

For workflows or DSLs with assignments:

- Verify initial state.
- Verify valid transitions.
- Reject invalid transitions.
- Verify invariants before and after.
- Verify behavior when two events compete.

### 19.4 Testing Side Effects

Use fake services or transaction tests to verify:

- The right actions are called.
- Action ordering is correct.
- Actions are not called when conditions are false.
- Retries do not cause duplicate effects.
- Errors propagate or compensate according to policy.

### 19.5 Testing Determinism

Re-run the same program with the same context, clock, and data snapshot and compare outputs. If results differ, identify hidden dependencies such as randomness, shared state, or system time.

## 20. Common Mistakes

### Specifying Grammar Without Specifying Behavior

A DSL statement may parse while leaving evaluation order, data sources, or outcomes unclear.

**Fix:** For each construct, write example inputs, context, execution trace, and expected outputs.

### Letting Backends Decide Semantics

Java, SQL, and JavaScript can differ on `null`, numbers, and time.

**Fix:** Define shared semantics at the DSL or IR level, then run equivalence tests across backends.

### Mixing Conditions with Side Effects

A condition expression that calls services or modifies data can produce unpredictable results when evaluated multiple times.

**Fix:** Separate pure evaluation from execution effects.

### Treating Every Non-Match as False

Missing data, service failures, and ineligibility are distinct situations.

**Fix:** Use structured results and diagnostics.

### Relying on Hidden Time or State

A runtime reading the system clock or mutable data without recording it can make decisions non-reproducible.

**Fix:** Inject clock, snapshots, and dependencies into the context; record necessary data versions.

### Leaving Multiple-Rule Matches Undefined

Outcomes may accidentally depend on file order or arbitrary traversal order.

**Fix:** Explicitly define priority, combination, exclusion, and conflict resolution.

### Assuming Side Effects Can Roll Back

External emails or APIs cannot be undone like changes inside a database transaction.

**Fix:** Define transaction boundaries, idempotency, and compensation.

## 21. Process for Specifying Dynamic Semantics

When designing a new DSL construct, you can follow these steps:

1. **State the purpose:** is the construct for computing, deciding, transitioning state, or executing an action?
2. **Define the context:** what data, variables, time, and services are accessible?
3. **Define evaluation:** input values, order, and result of each expression.
4. **Define state:** does it mutate variables, workflows, or domain data?
5. **Define effects:** which external operations are allowed and in what order?
6. **Define errors:** distinguish business rejections, invalid data, and infrastructure errors.
7. **Define determinism:** which dependencies must be pinned or recorded?
8. **Define contention:** how are concurrency, duplicate events, and late-arriving data handled?
9. **Write execution examples:** provide context, trace, and expected outcomes.
10. **Test the runtime:** verify normal, boundary, error, and side-effect cases.

A good specification should be validated by both domain experts and developers. Domain experts confirm that decisions and effects match policy; developers confirm that the runtime can execute consistently and be tested.

## 22. Self-Check Questions

1. Distinguish syntax, static semantics, and dynamic semantics.
2. What information does an environment or evaluation context supply to the runtime?
3. Distinguish a `null` value, a missing property, and a data-read error.
4. Why can evaluation order affect results?
5. How does short-circuiting work for `AND` and `OR`?
6. Distinguish pure evaluation from execution with side effects.
7. What must workflow semantics define regarding state transitions?
8. Why can retries cause duplicate effects and how does idempotency help?
9. Distinguish event time and processing time.
10. How do operational semantics, denotational semantics, and axiomatic semantics describe behavior?
11. Why are traces and policy versions needed to explain decisions?
12. List the tests needed to verify the dynamic semantics of a DSL.

Dynamic semantics is the behavioral contract when a DSL runs. When this contract clearly defines context, evaluation order, state, effects, errors, and results, the runtime can be implemented consistently and users can predict what will happen with their specifications.
