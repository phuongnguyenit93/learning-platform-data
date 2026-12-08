# Documenting Semantics

## 1. What Is DSL Semantics?

A Domain-Specific Language (*DSL*) provides syntax allowing users to express concepts and actions in a specific domain. The grammar specifies whether a piece of text is structurally well-formed; **semantics** explains what that valid text means and how the system must process it.

**Documenting semantics** is the systematic description of the meaning of DSL constructs, their usage conditions, results, side effects, errors, and the rules every implementation must obey. This documentation acts as a contract among language designers, DSL authors, runtime implementers, and supporting tools such as editors, validators, compilers, or interpreters.

Example of a pricing DSL:

~~~text
price = item.unitPrice * item.quantity
if customer.tier == "GOLD" then
    discount = price * 0.10
end
total = price - discount
~~~

The grammar can confirm that multiplication, comparison, conditional statements, and assignments are syntactically valid. Yet grammar alone cannot answer:

- What type does multiplying money by quantity return?
- Is string comparison case-sensitive?
- Does the condition use short-circuit evaluation?
- What happens if `customer` does not exist or `tier` is `null`?
- What default value does an unassigned `discount` have?
- Does pricing mutate order data or only compute a temporary result?
- When an expression errors, does the runtime halt immediately or collect multiple errors?

These are semantic questions. If undocumented, users may interpret the same expression differently, and different implementations may produce inconsistent outcomes.

## 2. Distinguishing Syntax, Semantics, and Implementation

These three concepts are related yet address distinct questions.

| Layer | Core Question | Example |
|---|---|---|
| Syntax | Which textual structures are accepted? | An assignment statement has the form `name = expression` |
| Semantics | What does a valid construct express? | An assignment evaluates the expression and updates the variable in the current environment |
| Implementation | How does the system realize the semantics? | An interpreter uses an in-memory variable table; a compiler emits bytecode |

For example, the DSL specifies that the `+` operator on integers means arithmetic addition. One implementation may use CPU addition, while another may use bytecode or expression optimization. As long as observable outcomes and behaviors satisfy the specification, all implementations are valid.

Semantic documentation should describe behavior observable from the DSL user's perspective. Do not elevate internal details—such as class names, package layouts, or optimization algorithms—into language rules unless they directly impact outcomes or are published as part of an API.

## 3. Why Document Semantics?

A clear semantic specification delivers multiple benefits:

- **Reduces ambiguity:** authors know precisely what every expression, statement, and configuration means.
- **Maintains consistency across implementations:** interpreters, compilers, validators, and other tools share a behavioral standard.
- **Supports learning and adoption:** users can look up how constructs behave without reading runtime source code.
- **Provides a basis for testing:** each semantic rule can become examples and conformance test cases.
- **Facilitates upgrades:** teams can evaluate how semantic changes affect legacy DSL documents.
- **Aids debugging:** users and operators share a common understanding of outcomes, errors, and side effects.
- **Decouples the contract from implementation technology:** teams can swap parsers, runtimes, or host languages while preserving published behavior.

If a DSL is only a prototype, the team can start with brief descriptions and examples. Once a DSL serves multiple teams, stores long-lived data, or runs across multiple runtimes, a stricter specification is needed.

## 4. What a Semantic Specification Should Include

Depending on DSL scope, the document may cover:

1. Goals, scope, and target audience.
2. Conceptual model and terminology.
3. Data types and values.
4. Meaning of each expression and operator.
5. Meaning of each statement, declaration, and control structure.
6. Evaluation rules, execution order, and scoping.
7. Type conversion, `null`, and default value rules.
8. State, environment, and side effects.
9. Errors, exceptions, and handling mechanisms.
10. Access permissions and execution limits.
11. Examples with expected outcomes.
12. Compatibility, versioning, and semantic change rules.
13. Reference test suite or conformance suite.

Not every DSL needs every section. A static configuration DSL can focus on values, relationships, and validation. A workflow or rule DSL needs thorough coverage of execution order, state, retries, timeouts, and side effects.

## 5. Starting with the Conceptual Model and Terminology

### 5.1. Define Domain Concepts

Before writing the meaning of each syntax element, identify core domain concepts. For example, an order DSL might include:

- `Customer`: customer.
- `Product`: product.
- `Order`: order.
- `OrderLine`: order line item.
- `Money`: monetary value.
- `Discount`: discount amount.
- `OrderStatus`: order status.

Terms must have stable definitions. If documentation alternates between "order", "purchase", and "transaction" for the same concept, readers struggle to tell whether rules apply to the same entity.

### 5.2. Build a Glossary

A glossary aligns readers on a shared vocabulary:

| Term | Definition | Notes |
|---|---|---|
| Rule | A rule comprising a condition and an action | Can be evaluated against a context |
| Context | The set of data and capabilities supplied when evaluating a rule | Not synonymous with global variables |
| Evaluation | The process of computing an expression's value | May be pure or have side effects |
| Validation | Checking structure and validity conditions | Does not necessarily execute actions |
| Diagnostic | Information describing an error or warning | Has code, severity, and location |
| Runtime | The component executing DSL programs | May be an interpreter or engine |

Define each term once and use it consistently throughout the specification.

### 5.3. Distinguish Keywords from Domain Concepts

A keyword such as `when` is a syntactic token. A "condition" is the domain or language concept that the keyword expresses. Documentation must clarify both: how the construct is written and how the condition is evaluated.

## 6. Describing the Semantics of Individual DSL Constructs

A practical approach is using the same documentation template for every construct. For example, for a conditional statement:

### 6.1. Construct Documentation Template

**Name:** Conditional statement `if`.

**Syntax:**

~~~text
if BooleanExpression then
    Statement*
else
    Statement*
end
~~~

**Meaning:** Evaluates the condition expression. If true, executes the `then` branch; if false, executes the `else` branch. If no `else` branch exists, executes no statements when the condition is false.

**Validity conditions:**

- The condition expression must have type `Boolean`.
- Inner statements must be valid within the current scope.
- Each branch must terminate according to the DSL's block rules.

**Evaluation order:**

1. Evaluate the condition expression exactly once.
2. Select one branch based on the result.
3. Execute statements in the selected branch sequentially from top to bottom.
4. Skip the other branch.

**Result:** The statement produces no return value; it may mutate state if inner statements have side effects.

**Errors:** If the condition evaluates to a non-Boolean type, raise a type error before executing any branch. If evaluating the condition raises a runtime error, propagate the error per the DSL's error policy.

**Example:**

~~~text
if order.total >= 1000000 then
    discount = 0.10
else
    discount = 0
end
~~~

Using the same template, writers can document operators, function calls, declarations, rules, workflow steps, and configurations.

### 6.2. Operator Table Template

| Property | Content to Describe |
|---|---|
| Symbol | How the operator is written |
| Arity | Unary, binary, or multi-operand |
| Supported types | Valid input types |
| Result | Output type and value domain |
| Evaluation order | Left-first, right-first, or another rule |
| Side effects | Whether it mutates state or calls services |
| Errors | Error conditions and error types |
| Examples | Inputs and expected outputs |

Template-driven specifications help readers compare constructs and keep implementers from overlooking important details.

## 7. Approaches to Formalizing Semantics

Not every DSL requires mathematical notation. Nevertheless, knowing formalization methods helps choose the appropriate level of precision.

### 7.1. Operational Semantics

Operational semantics describes how a program executes via steps or state transitions. It answers "when this construct runs, what is the next state?".

For example, let the execution environment be denoted `σ`, mapping variable names to values. An assignment statement:

~~~text
x = e
~~~

can be described by the rule:

~~~text
⟨e, σ⟩ ⇓ v
────────────────────────────
⟨x = e, σ⟩ → σ[x ↦ v]
~~~

Meaning:

1. Evaluate expression `e` in environment `σ` to obtain value `v`.
2. Produce a new state where `x` is bound to `v`.
3. All other variables remain unchanged.

Notation is just one way to describe this. A real specification must define `σ`, value domains, errors, and undeclared variable handling.

Operational semantics is useful for DSLs where execution order matters, such as expression languages, workflows, scripting, or rules with side effects.

### 7.2. Denotational Semantics

Denotational semantics maps a DSL construct to a mathematical meaning or an abstract value domain.

For example, arithmetic expressions can map to functions from environment to value:

~~~text
⟦expression⟧ : Environment → Value
~~~

For variables:

~~~text
⟦x⟧(ρ) = ρ(x)
~~~

For addition:

~~~text
⟦e1 + e2⟧(ρ) = ⟦e1⟧(ρ) + ⟦e2⟧(ρ)
~~~

Where `ρ` is the environment mapping variable names to values. In languages with errors, the function can return a result type such as `Result<Value, Error>` rather than just `Value`.

This approach is useful for defining expression meanings independently of specific execution algorithms.

### 7.3. Axiomatic Semantics

Axiomatic semantics describes behavior via logical preconditions and postconditions around an operation, commonly using Hoare triples:

~~~text
{P} C {Q}
~~~

Where:

- `P` is the precondition before running.
- `C` is the statement or program.
- `Q` is the postcondition that holds afterward if the operation terminates under the specification's assumptions.

Example:

~~~text
{x >= 0} x = x + 1 {x > 0}
~~~

This specification states that if `x` is non-negative before assignment, then after assigning `x + 1`, `x` is positive.

Axiomatic semantics is suitable for documenting invariants, critical domain operations, permissions, and safety conditions.

### 7.4. Structured Prose Descriptions

For many business DSLs, prose combined with tables, examples, and expected outcomes suffices. What matters is concrete prose, avoiding vague phrases like "the system handles appropriately" or "values are calculated as usual".

Instead, state order, types, conditions, results, and errors explicitly. Formal notation should be used when it eliminates ambiguity, not to decorate documentation.

## 8. Documenting Environments and Evaluation Models

An expression's meaning does not depend solely on its text; it also depends on its evaluation environment.

### 8.1. Environment

An environment maps identifiers to values or symbols. Example:

~~~text
customer.age = 25
order.total = 1200000
discountRate = 0.10
~~~

A context may supply `customer`, `order`, and `discountRate`. The specification must state:

- Which names are pre-populated?
- Can users declare additional variables?
- Is variable scope module-level, rule-level, block-level, or execution-level?
- Do undeclared variables cause an error or take a default value?
- Can variables be overwritten?
- Are identifiers case-sensitive?

### 8.2. Store and State

For DSLs with mutable variables, one can distinguish environment and store:

- Environment maps names to locations or bindings.
- Store maps locations to current values.

This distinction helps when modeling references, closures, or mutable variables. Simple DSLs can merge both into a single variable table, yet documentation still needs to clarify observable behavior.

### 8.3. Context and Capabilities

In business DSLs, the context may contain both data and permitted operations:

~~~text
context:
    customer: Customer
    order: Order
    services:
        inventory: InventoryService
        mailer: MailService
~~~

Documentation must distinguish readable data from callable capabilities. For example, a rule may read `order.total`, whereas only certain roles may call `mailer.send`. This serves as both semantics and a security contract.

### 8.4. Default Values

If the DSL allows omitting properties, specify default values and when they apply clearly.

Example:

~~~text
task "backup" {
    command = "backup-data"
}
~~~

If `timeout` is omitted, it might default to 30 seconds, unlimited, or a value inherited from the project. These choices directly change behavior and must be published explicitly.

## 9. Semantics of Data Types and Type Conversions

### 9.1. Primitive and Domain Types

Documentation must define supported DSL types, such as:

| Type | Meaning | Example |
|---|---|---|
| `Boolean` | True/false value | `true`, `false` |
| `Integer` | Whole number | `42` |
| `Decimal` | Exact decimal per DSL rules | `12.50` |
| `String` | Character string | `"hello"` |
| `Date` | Calendar date | `2026-11-15` |
| `DateTime` | Timestamp with explicit time-zone rules | `2026-11-15T10:00:00Z` |
| `Duration` | Time span | `5 minutes` |
| `Money` | Monetary amount and currency unit | `100000 VND` |
| `List` | Ordered collection of values | `[1, 2, 3]` |

Domain types like `Money`, `EmailAddress`, and `OrderStatus` may carry extra rules beyond base types.

### 9.2. Type Checking

Documentation should specify which types operators and functions accept.

Example:

| Expression | Valid? | Reason |
|---|---|---|
| `3 + 4` | Yes | Adds two integers |
| `"a" + "b"` | Per specification | May be string concatenation if supported by the DSL |
| `3 + "4"` | Usually no | Incompatible types without coercion |
| `true and false` | Yes | Logical operator accepts `Boolean` |
| `order.total > 0` | Yes if `total` is numeric or `Money` supporting comparison | Depends on domain type |

Do not force users to reverse-engineer the type system from the implementation. Document input types, output types, and error rules.

### 9.3. Coercion and Conversion

If the DSL supports *implicit coercion*, specify:

- Which type pairs can convert.
- Whether conversion loses data.
- Whether conversion depends on locale.
- Whether failed conversion raises an error or returns `null`.
- Precedence order when multiple conversions apply.

For instance, converting `Integer` to `Decimal` can be safe; converting `Decimal` to `Integer` may need rounding rules or reject fractional parts. Converting `String` to `Date` needs an explicit format independent of the host machine's locale.

### 9.4. Null, Missing, and Optional

These three states are not always identical:

- **Missing:** the field is absent from the document.
- **Null:** the field is present with value `null`.
- **Optional:** the type or schema permits absence of a value.

The specification must clarify accessing missing fields, comparing against `null`, applying defaults, and `null` propagation across expressions. If the DSL has an optional type, describe unwrapping and presence checks.

## 10. Evaluation Order and Expression Properties

### 10.1. Precedence and Associativity

Expression semantics depends on operator grouping. Example:

~~~text
2 + 3 * 4
~~~

typically means `2 + (3 * 4)` because multiplication has higher precedence than addition.

Specifications should include a precedence and associativity table:

| Level | Operators | Associativity |
|---:|---|---|
| Highest | `()` | Grouping |
| 1 | `*`, `/` | Left |
| 2 | `+`, `-` | Left |
| 3 | `<`, `<=`, `>`, `>=` | Per specification |
| 4 | `==`, `!=` | Per specification |
| 5 | `and` | Left or per Boolean rules |
| 6 | `or` | Left or per Boolean rules |

Exact precedence must match the DSL's grammar and specification. If comparisons do not chain, explicitly state whether `a < b < c` is rejected or has a special meaning.

### 10.2. Evaluation Order

For multi-operand expressions, define evaluation order. For example, does `f() + g()` invoke `f` before `g`? If both functions have side effects, outcomes can depend on order.

Common choices:

- Left-to-right evaluation.
- Right-to-left evaluation.
- Unspecified order if expressions are pure and no difference is observable.

For business DSLs with service calls or actions, specify an explicit order.

### 10.3. Short-Circuit Evaluation

For Boolean `and` and `or`, the DSL can use short-circuit evaluation:

- `false and e2`: do not evaluate `e2`.
- `true or e2`: do not evaluate `e2`.

This matters when `e2` can fail or produce side effects. Example:

~~~text
customer != null and customer.age >= 18
~~~

If `and` short-circuits, the right side is skipped when `customer` is `null`. If the DSL does not guarantee short-circuiting, the expression above may be unsafe.

### 10.4. Pure Expressions and Side Effects

A *pure expression* depends only on inputs and returns a result without mutating observable state. An expression with side effects can write data, send notifications, call services, or mutate context.

Documentation must state which constructs are pure and which have side effects. This affects optimization, caching, repeated evaluation, and parallel execution.

## 11. Semantics of Statements, Rules, and Workflows

### 11.1. Assignment Statements

For the syntax:

~~~text
name = expression
~~~

define:

- Is the expression evaluated before or after resolving the target variable?
- Must the variable be declared beforehand?
- Does assignment create a new variable or only update an existing one?
- Must the result type be compatible with the variable type?
- If expression evaluation fails, does the target variable keep its prior value?
- Does assignment return a value?

### 11.2. Conditional Rules and Actions

Example:

~~~text
rule "vip-discount" {
    when customer.tier == "GOLD"
    then applyDiscount(10)
}
~~~

Documentation must specify:

- Is the rule evaluated once or multiple times?
- Is the condition evaluated against a data snapshot or live state?
- If the condition holds, how many times is the action called?
- In what order do multiple rules execute?
- If an action fails, do remaining rules continue?
- Can one rule mutate data used by subsequent rules?
- Are there priority, grouping, or stop-after-first-rule mechanisms?

If the DSL supports `priority`, define ordering when two rules share the same priority and whether declaration order matters.

### 11.3. Workflows

Workflows typically involve states and transitions. Specifications should describe:

- Initial state.
- Start and end conditions.
- Rules for selecting transitions.
- Behavior when multiple transitions are simultaneously valid.
- Timeouts, retries, and cancellation.
- Error handling and compensation.
- How state is persisted to resume after process interruption.

Example:

~~~text
workflow "order-fulfillment" {
    start validateOrder
    then reserveInventory
    then capturePayment
    then shipOrder
    onError compensateReservation
}
~~~

If `capturePayment` fails after inventory has been reserved, the workflow may need to invoke compensation to release stock. This behavior must be documented clearly because ordering and side effects are part of workflow semantics.

## 12. Errors and Error Handling

Specifications must classify errors by phase and clarify which errors are recoverable.

| Error Type | Example | Phase |
|---|---|---|
| Lexical error | Invalid character | Lexing |
| Syntax error | Missing closing delimiter or token | Parsing |
| Type error | Adding string and number when unsupported | Static semantic analysis |
| Name resolution error | Undeclared identifier | Semantic analysis |
| Constraint violation | Quantity equals zero | Model validation or runtime |
| Runtime error | Division by zero, timeout | Execution |
| External failure | API or database unavailable | Runtime integration |
| Permission error | Capability not granted | Validation or runtime |

Documentation should specify:

- Does an error halt the entire program or only the current rule?
- Are prior changes rolled back?
- Can the operation be retried, and is retrying safe?
- Do diagnostics have stable error codes?
- Can execution continue after an error?
- Can users handle errors using constructs inside the DSL?

Do not collapse all errors into a generic `"execution failed"` message. Every error needs enough context for users to understand the cause and remediation.

## 13. Time, Currency, and Determinism

Certain domains have easily overlooked rules that strongly affect results.

### 13.1. Dates, Times, and Time Zones

If the DSL handles schedules or deadlines, define:

- Is `Date` a calendar date without a time zone?
- Does `DateTime` represent a UTC instant or a local date-time?
- Where does the default time zone come from?
- How are nonexistent or ambiguous instants handled during daylight saving transitions?
- Is date formatting locale-dependent?

The same DSL document should not produce different results simply because it runs on machines with different time zones or locales, unless that behavior is intentionally documented.

### 13.2. Currency and Rounding

For `Money`, specify:

- Is the value stored as `Decimal` or another numeric type?
- Is the currency code attached to the value or taken from context?
- How are two amounts in different currencies added?
- Precision and decimal places.
- Rounding rules at each step versus only upon final output.
- Order of applying taxes and discounts.

For example, rounding per line item and summing can differ from summing all lines and rounding once. The specification must state the exact policy the runtime must follow.

### 13.3. Determinism

A DSL program is deterministic if identical inputs and specified environments produce identical observable outcomes.

Sources of non-determinism can include:

- Current time.
- Random numbers.
- Mutable external data.
- Unguaranteed collection iteration order.
- Rules running in parallel.
- Arrival order of events from external systems.

If the DSL permits these factors, describe how they are supplied or controlled—for example passing clocks and random seeds via context, specifying collection ordering, or explicitly documenting non-deterministic operations.

## 14. Side Effects, Permissions, and Execution Limits

Semantics must state not only what an expression returns, but also what it can do.

### 14.1. Classifying Side Effects

| Effect | Example | Questions to Document |
|---|---|---|
| Data read | `customer.balance` | Is data read from a snapshot or latest state? |
| Data write | `order.status = "PAID"` | Are transactions and rollbacks supported? |
| Service call | `sendEmail(...)` | How do timeouts, retries, and errors behave? |
| Event emission | `emit OrderPlaced` | When is the event sent and is delivery guaranteed? |
| Time read | `now()` | Where do the clock and time zone come from? |
| Randomness | `random()` | Is there a seed to reproduce results? |

### 14.2. Capability Model

A secure DSL can grant each execution an explicit capability set. For example, a rule may be allowed to read orders and inventory, yet forbidden from deleting accounts or accessing the filesystem arbitrarily.

Documentation should describe:

- List of available capabilities.
- Default permissions.
- How permissions are granted or revoked.
- Errors when calling an unauthorized capability.
- Permission checks at validation time and execution time.
- Audit logging for sensitive actions.

### 14.3. Resource Limits

For user-authored DSLs, publish limits such as:

- Maximum execution time.
- Maximum steps or loop iterations.
- Recursion depth.
- Memory or data size.
- Service call count.
- Output size.

Limits may vary by runtime configuration, yet documentation must specify default values and how the system responds when limits are exceeded.

## 15. Complete Semantic Specification Example for One Construct

Consider the `coalesce` function, returning the first non-null value.

**Name:** `coalesce`.

**Syntax:**

~~~text
coalesce(expression1, expression2, ...)
~~~

**Argument count:** At least one argument.

**Types:**

- Arguments must have compatible types.
- Result has the common type of the arguments after applying type inference rules.
- If the DSL has optional types, the result may be non-optional if at least one branch is guaranteed non-null; this depends on type-system policy.

**Semantics:**

1. Evaluate arguments from left to right.
2. Return the first non-null value.
3. Do not evaluate remaining arguments once a valid value is found.
4. If all arguments are `null`, return `null` or raise an error per published policy.

**Side effects:** Arguments may contain side-effecting expressions if permitted by the DSL. Due to short-circuit evaluation, trailing arguments may not execute.

**Example:**

~~~text
displayName = coalesce(customer.nickname, customer.fullName, "Guest")
~~~

If `nickname` is `null` and `fullName` is `"An Nguyen"`, the result is `"An Nguyen"`; the literal `"Guest"` is not evaluated since an earlier argument succeeded.

This example shows that writing only "`coalesce` returns the first non-null value" is insufficient. Documentation must cover evaluation order, short-circuiting, result types, and the all-null case.

## 16. Example Documenting Semantics for a Rule DSL

Suppose the DSL supports:

~~~text
rule "large-order" priority 10 {
    when order.total >= 1000000
    then applyDiscount(order, 0.05)
}
~~~

An excerpt of the specification might state:

### 16.1. Rule Declaration

- Every rule has a unique name within its module.
- `priority` is an integer; larger values are evaluated first.
- If `priority` is omitted, the default value is `0`.
- Rules with equal priority evaluate in module declaration order.
- Rules may not reference contexts outside the granted list.

### 16.2. Conditions

- The expression after `when` must return `Boolean`.
- The condition is evaluated once per rule evaluation pass.
- If the condition is `false`, the action is not executed.
- If the condition raises a runtime error, the rule transitions to `failed` and the engine applies the module's error policy.

### 16.3. Actions

- `applyDiscount` must be registered in the runtime's capabilities.
- Percentage values must fall within specified bounds.
- Actions are invoked only when the condition is `true`.
- If the order update fails, the engine must return a diagnostic and roll back according to the configured transaction policy.

### 16.4. Ordering Between Rules

If one rule mutates data read by a subsequent rule, the specification must clarify whether the subsequent rule reads data before or after the change. If the engine uses a snapshot, all rules see the same initial state. If the engine uses sequential state, later rules observe updates from earlier ones. These two models can produce different results.

### 16.5. Expected Outcomes

With `order.total` equal to `1,200,000` and capability `applyDiscount` granted, the condition is `true` and the action runs. With `order.total` equal to `500,000`, the action does not run. If the capability is missing, the engine reports a permission error per published rules.

An example with concrete inputs and outputs helps readers understand how rules interact.

## 17. Examples and Expected Result Tables

Good examples demonstrate success, boundary, and error cases.

| Input | Environment Conditions | Expected Result |
|---|---|---|
| `3 + 4` | Integers | `7` |
| `3 + "4"` | No number-string coercion | Type error |
| `false and expensiveCheck()` | `and` short-circuits | `expensiveCheck` not called |
| `coalesce(null, "A")` | `null` supported | `"A"` |
| `order.total > 0` | `total` is `Money` with matching context currency | `Boolean` |
| `unknownField` | No binding | Name resolution error |
| `sendEmail(...)` | Capability `mailer` not granted | Permission error |

Every example must state its environment and assumptions. When results depend on data types, state, or capabilities, never show snippets without describing the context.

## 18. Documenting Errors and Diagnostics

A structured diagnostic typically includes:

- Stable error code.
- Error category and severity.
- Source location.
- Related construct or symbol.
- Root cause.
- Fix hint if available.

Example:

~~~text
rules.dsl:8:12: error DSL-TYPE-004
Expected Boolean condition after 'when', but found Decimal.
Use a comparison or a Boolean expression.
~~~

Documentation must clarify whether error codes stay stable across versions, whether warnings block execution, and whether the runtime can return multiple diagnostics in one pass.

Error messages should not merely echo internal class names or exceptions. DSL authors need explanations phrased in the terminology of the language.

## 19. Organizing Semantic Documentation for Readers

Good documentation serves multiple reader groups:

| Audience | What They Need |
|---|---|
| DSL newcomers | Concepts, short examples, basic rules |
| Rule/workflow authors | Construct meanings, execution order, errors, and side effects |
| DSL integrators | Data types, contexts, APIs, capabilities, and runtime contracts |
| Compiler/interpreter builders | Exact evaluation rules, type rules, and conformance cases |
| Operators | Limits, errors, retries, logging, and determinism |
| Language maintainers | Versioning, compatibility, and changelog |

Documentation can be structured into:

1. **Language overview:** goals, target audience, conceptual model.
2. **Syntax reference:** grammar, keywords, and constructs.
3. **Semantic reference:** meanings of expressions, statements, types, and actions.
4. **Runtime model:** context, state, execution order, errors, and capabilities.
5. **Examples and recipes:** business scenarios with inputs and outputs.
6. **Compatibility guide:** versioning, changes, and migrations.

Do not mix introductory tutorials with full formal specifications in one long section. Beginners need task-oriented examples and explanations; implementers need exact, searchable rules.

## 20. Testing the Semantic Specification

Semantic documentation should be tied to tests so examples are not merely illustrative.

### 20.1. Executable Examples

Whenever possible, store examples alongside inputs and expected outputs so CI runs them directly via the interpreter or compiler. When the runtime changes, executable examples catch divergence from documentation early.

### 20.2. Conformance Tests

A conformance suite verifies whether an implementation obeys the specification. Every important semantic rule should include:

- Valid cases.
- Invalid cases.
- Boundary values.
- Error cases.
- Post-execution results and state.
- Observable side effects if any.

When multiple implementations exist, the same test suite can run against all of them to surface discrepancies.

### 20.3. Golden Tests

Golden tests store inputs and expected outputs such as return values, diagnostics, event logs, or final state. When the specification changes, the team reviews diffs before updating golden outputs.

### 20.4. Testing Determinism

For constructs declared deterministic, running identical inputs and contexts must yield equivalent results. When time, randomness, or external data are involved, tests should pin clocks, seeds, or mock dependencies.

### 20.5. Execution Traces and Explanations

For rule or workflow DSLs, an execution trace can record:

- Which rules were evaluated.
- What results conditions produced.
- Which branch was selected.
- Which actions were invoked.
- Which states mutated.
- Which errors occurred.

Traces verify user mental models and help explain why the DSL produced a given outcome.

## 21. Versioning and Semantic Changes

Semantic changes can break DSL programs even when the grammar does not change.

For instance, a new version changes `and` from full evaluation of both operands to short-circuiting. Syntax remains identical, yet expressions with side effects can produce different outcomes. That is a semantic change and must be published.

### 21.1. Semantic Versioning for Languages

A versioning policy can be applied to the DSL:

- **Patch:** fix implementation bugs while preserving specified behavior.
- **Minor:** add new constructs or capabilities in a backward-compatible way.
- **Major:** alter or remove behavior in ways that can make legacy documents behave differently.

Not every project needs strict SemVer, yet clear rules are required for versioning the language, runtime, and domain libraries.

### 21.2. Compatibility Policy

Documentation must specify:

- Which DSL versions each runtime version supports.
- How long legacy syntax remains supported.
- Which changes count as breaking changes.
- When deprecation warnings appear.
- Whether migration tools are available.
- How documents without a declared version are handled.

### 21.3. Recording Semantic Decisions

When the team modifies a rule, record the decision along with rationale and impact. Example:

~~~text
Decision: Logical AND uses short-circuit evaluation.
Reason: Avoid evaluating the right operand when the left operand is false.
Compatibility impact: Expressions with side effects in the right operand may execute fewer operations.
Version: DSL 2.0
~~~

Decision records help maintainers understand why rules were chosen and evaluate future impacts.

## 22. Common Mistakes When Documenting Semantics

1. **Documenting only syntax:** users know how to write code yet do not know what expressions mean.
2. **Using vague wording:** phrases like "usually", "system-dependent", or "handled appropriately" fail to define behavior.
3. **Omitting evaluation order:** two implementations can produce different outcomes when expressions have side effects.
4. **Leaving types and `null` unspecified:** errors surface only when the runtime encounters real data.
5. **Omitting error behavior:** users do not know whether errors halt execution, roll back, or allow continuing.
6. **Conflating validation with execution:** validating a model does not mean actions have been executed.
7. **Omitting default values:** configurations with missing fields behave unpredictably.
8. **Failing to define capabilities:** the DSL may inadvertently grant excessive permissions.
9. **Examples lacking context:** readers do not know input data or type assumptions.
10. **Documentation drifting from runtime:** unexecuted, untested examples gradually become inaccurate.
11. **Failing to manage changes:** silent semantic shifts break saved rules and workflows.
12. **Over-coupling specs to implementation:** internal refactors invalidate docs even when user behavior stays identical.

## 23. Process for Documenting Semantics for a DSL

You can proceed through the following steps:

1. **Define scope:** list the constructs, types, operations, and domain entities the DSL supports.
2. **Build a glossary:** align terminology and concepts.
3. **Catalog constructs:** every keyword, operator, declaration, function, and control structure needs an entry.
4. **Define types and values:** state value domains, `null`, missing fields, conversions, and defaults.
5. **Specify the evaluation model:** environment, scope, evaluation order, state, and side effects.
6. **Define errors and permissions:** error categories, rollbacks, retries, capabilities, and resource limits.
7. **Choose formality level:** structured prose, rule tables, operational/denotational/axiomatic semantics, or a combination.
8. **Write examples with outcomes:** document inputs, context, outputs, state, and diagnostics.
9. **Link to tests:** convert critical rules into conformance tests and executable examples.
10. **Manage versions:** record changes, compatibility, and migrations.
11. **Review across roles:** DSL users, runtime implementers, and operators must share the same contract.

A construct should be considered fully specified only when readers can determine how to write it, its validity conditions, meaning, result type, evaluation order, side effects, and error handling without guessing from source code.

## 24. Conclusion

Documenting semantics defines the meaning and behavior of DSL constructs once they are syntactically valid. It explains data types, evaluation rules, execution order, state, side effects, errors, permissions, and environmental conditions. Documentation may use structured prose, tables, examples, formal rules, or a combination suited to language complexity.

A strong semantic specification serves as a searchable, verifiable contract between DSL users and implementations. When linked with executable examples, conformance tests, and a versioning policy, documentation keeps tooling consistent, minimizes misunderstandings, and enables the DSL to evolve while maintaining reliable behavior.
