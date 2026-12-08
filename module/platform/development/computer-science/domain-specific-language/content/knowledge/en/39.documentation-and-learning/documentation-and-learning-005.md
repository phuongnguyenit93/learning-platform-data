# Semantic Documentation

## 1. What Is Semantic Documentation?

Semantic documentation explains what a DSL (Domain-Specific Language) means and how a program behaves when analyzed or executed. It describes how syntactic constructs are interpreted, type and scope rules, expression evaluation order, operation results, error conditions, and runtime characteristics.

Syntax documentation answers the question "how is this construct written?". Semantic documentation answers "what does that construct mean, how is it evaluated, and what results are guaranteed?".

For example, a grammar might allow:

~~~text
if condition {
    approve(order)
} else {
    reject(order)
}
~~~

However, grammar alone does not tell us:

- Must condition have type Boolean, or can truthy types be used?
- Is the else branch optional?
- Is only one branch executed, or are both branches evaluated?
- What happens if condition is null?
- Can approve mutate external state?
- If approve raises an error, does the workflow continue or stop?

Semantic documentation must answer those questions with precise rules, examples, and published limits. It helps developers understand programs, DSL designers keep semantics consistent, and users know which behaviors they can rely on when upgrading versions.

## 2. Why Does a DSL Need Semantic Documentation?

A DSL can have concise syntax with fairly complex underlying behavior. If only grammar is documented, users can write syntactically valid programs while misunderstanding how they run.

Semantic documentation helps:

1. Explain the actual behavior of keywords, expressions, types, functions, and statements.
2. Distinguish guaranteed rules from implementation details.
3. Clarify compile-time errors versus runtime errors.
4. Help users predict results without reading compiler source.
5. Keep the compiler, interpreter, optimizer, and backends aligned with the same contract.
6. Support writing tests and verifying compatibility.
7. Clarify which changes are breaking changes when releasing new versions.
8. Provide accurate information for IDEs, language servers, and documentation generators.
9. Reduce accidental behavior dependent on a backend or environment.
10. Support onboarding and long-term maintenance of DSL programs.

Semantics is part of the public contract of a language. If an implementation changes behavior without updating documentation, users may hit regressions even though source still compiles.

## 3. Syntax, Semantics, and Implementation

Three concepts need to be distinguished:

| Concept | Answers Question | Example |
|---|---|---|
| Syntax | Which structures are allowed to be written? | An if expression requires a condition and a block |
| Semantics | What does a valid structure mean? | Evaluate only one branch based on the condition result |
| Implementation | How does the compiler/runtime carry it out? | AST node is compiled into a conditional jump |

Syntax is usually described using grammar, EBNF, or parser rules. Semantics is described using type rules, evaluation rules, state, and observable behavior. Implementation may use an interpreter, bytecode, native code, or a query plan.

For example, a DSL specifies:

~~~text
let total = price * quantity
~~~

The semantics may state:

- price and quantity must have types compatible with multiplication.
- The result has a type determined by type rules.
- If quantity is null, the result is null or an error according to null semantics.
- Multiplication has no side effects.

The implementation might use an integer multiply instruction or call a decimal library. That detail does not need to appear in semantic documentation if it does not affect the observable contract.

## 4. Semantic Layers

Semantic documentation can be organized across multiple layers:

### 4.1. Lexical Semantics

Explains the meaning of tokens, literals, escapes, identifiers, and comments when they affect how source is interpreted.

Examples:

- Are identifiers case-sensitive?
- Which escape sequences do strings support?
- Do numeric literals have unit suffixes?
- How are Unicode identifiers normalized?

### 4.2. Static Semantics

Static semantics covers rules checkable before a program runs:

- Name resolution.
- Scope and visibility.
- Type checking.
- Overload resolution.
- Generic constraints.
- Assignment checks.
- Static permission or capability checks if supported by the DSL.

### 4.3. Dynamic Semantics

Dynamic semantics describes behavior when a program executes:

- Evaluation order.
- Control flow.
- State mutation.
- Exceptions and error propagation.
- Concurrency and async behavior.
- I/O and side effects.
- Results of functions and operators.

### 4.4. Domain Semantics

Domain semantics explains domain-specific concepts:

- Money and currency.
- Dates, times, and business calendars.
- Order states and transitions.
- Query windows and aggregations.
- Workflow events and compensation.

A good DSL connects these layers. For instance, a Money type has static rules for units and dynamic rules for rounding during division.

## 5. Modeling DSL Semantics

One way to organize documentation is to identify the core semantic components:

- **Entities:** objects or concepts manipulated by the DSL.
- **Expressions:** constructs that produce values.
- **Statements:** control structures or actions.
- **Types:** data types and compatibility rules.
- **Environment:** scopes, variables, modules, and context.
- **State:** mutable state during execution.
- **Effects:** I/O, network, database, or side effects.
- **Errors:** error conditions and propagation rules.
- **Execution model:** interpreter, query engine, or workflow runtime at the contract level.

A simple model:

~~~text
Program
  -> declarations
  -> expressions
  -> statements
  -> environment
  -> evaluation
  -> result or error
~~~

Documentation does not need to expose compiler internals if users only need language behavior. However, definitions must be precise enough for compiler and runtime implementers to build compatible implementations.

## 6. Name Resolution and Scope Semantics

Name resolution specifies which declaration a name in source binds to.

Example:

~~~text
let threshold = 100

function check(order) {
    let threshold = 50
    return order.total > threshold
}
~~~

If the DSL uses lexical scoping, threshold inside the function refers to the local variable with value 50. Semantic documentation must explain:

- Is scope created by functions, blocks, modules, or classes?
- From what position does a declaration take effect?
- Is shadowing supported?
- How are imports prioritized relative to local declarations?
- Does hoisting exist?
- Do closures capture variables by value or by reference?
- How are private, internal, and public visibility interpreted?

### 6.1. Shadowing

Shadowing occurs when an inner declaration hides a same-named declaration in an outer scope. Documentation should include examples so users know which name resolves.

### 6.2. Hoisting and Temporal Dead Zone

If the DSL allows referencing a name before its declaration, clarify which declarations are hoisted. If disallowed, describe the error and where it is detected.

### 6.3. Closure Capture

A closure may capture a variable's value at creation time or reference a mutable binding. This difference directly affects results in loops and asynchronous callbacks.

Example:

~~~text
let handlers = []

for item in items {
    handlers.add(() => process(item))
}
~~~

Documentation must state whether item is captured per iteration or all closures share one mutable binding.

## 7. Type Semantics

Type semantics specifies which type a value belongs to, how types are compatible, and what result type an operation produces.

Example:

~~~text
let amount: Money = money(120, USD)
let count: Integer = 3
let average: Money = amount / count
~~~

Documentation must specify:

- Primitive types and domain types.
- Type inference.
- Subtyping and coercion.
- Generics and variance.
- Union, nullable, and optional types.
- Overload resolution.
- Return types and exception types.
- Runtime type checks if any.

### 7.1. Explicit Conversion and Implicit Coercion

If the DSL automatically converts Integer to Decimal, documentation must state when conversion occurs and whether precision can be lost.

Example:

~~~text
let ratio = decimal(count) / total
~~~

Explicit conversion is more visible in source and helps avoid surprising implicit coercions. If implicit coercion exists, define precedence order and ambiguous cases.

### 7.2. Overload Resolution

If multiple functions share a name, the compiler must pick the implementation matching the argument types. Documentation should explain candidate ranking, allowed conversions, and errors when multiple candidates tie.

### 7.3. Generic Constraints

Generics may require a type parameter to support a set of operations:

~~~text
function maximum<T: Comparable>(left: T, right: T): T
~~~

Documentation must explain whether constraints are checked at compile time or runtime and which types satisfy the Comparable contract.

## 8. Value Semantics and Reference Semantics

Value semantics and reference semantics determine how values are copied and shared.

Example:

~~~text
let first = Point(1, 2)
let second = first
second.x = 9
~~~

If Point has value semantics, modifying second does not necessarily change first. If Point is a reference type, both may point to the same object and the change is shared.

Documentation must state:

- Which types are immutable?
- Does assignment copy a value or a reference?
- Are collections mutable?
- Does equality compare value or identity?
- When are objects shared across closures or tasks?

These rules affect correctness, concurrency, and performance. Users should not have to guess them from syntax alone.

## 9. Evaluation Order

Evaluation order specifies the order in which expressions are computed.

Example:

~~~text
result = first() + second() * third()
~~~

Documentation must distinguish operator precedence from operand evaluation order. Precedence determines the expression tree; evaluation order determines the sequence in which side effects or errors occur.

### 9.1. Left-to-Right or Unspecified?

If the DSL guarantees left-to-right evaluation, users can rely on that order when expressions have side effects. If the order is not guaranteed, explicitly state that programs must not depend on order.

### 9.2. Short-Circuit Evaluation

For and/or operators, many DSLs evaluate the right-hand side only when needed:

~~~text
if customer != null and customer.isActive {
    approve()
}
~~~

If and short-circuits, customer.isActive is not evaluated when customer is null. If the operator evaluates both sides, this example could raise an error.

Documentation must state:

- Does short-circuiting apply?
- Can logical values be true, false, and unknown?
- Are side effects allowed in operands?
- Can operators be overloaded?

### 9.3. Conditional Evaluation

For if/else or conditional expressions, state whether only the chosen branch is evaluated or both branches are computed upfront. This affects functions with side effects, errors, and performance.

## 10. Null, Missing, and Optional Semantics

Null and missing are not necessarily the same concept:

- Null: the field is present but has an empty/null value according to the data model.
- Missing: the field does not exist in the record or document.
- Optional: a type representing presence or absence of a value.
- Undefined: an uninitialized or undefined value according to the language.

Example:

~~~text
where customer.address.city == "Hanoi"
~~~

If address can be missing, the DSL must specify whether field access raises an error, returns null, or returns unknown.

### 10.1. Three-Valued Logic

A query DSL may use three-valued logic: true, false, and unknown. When comparing null, the result may be unknown instead of true or false.

Example:

~~~text
null == 10   // unknown under three-valued logic
null != 10   // unknown
~~~

In filters, only a true predicate may keep a record; false and unknown may be excluded. Documentation must state this clearly so users understand why records with null fields do not appear.

### 10.2. Null Propagation

Some languages propagate null through operations:

~~~text
customer.address?.city
~~~

Optional access may return null if customer or address has no value. Distinguish optional access from exception handling.

## 11. Numeric Semantics

Numeric semantics specifies number representation, operations, overflow, precision, and rounding.

Common types:

- Signed or unsigned Integer.
- Decimal with precision and scale.
- Floating-point.
- BigInteger or arbitrary precision.
- Money or Quantity with units.

### 11.1. Integer Overflow

If Integer has a 32-bit limit, addition exceeding the limit may:

- Raise an error.
- Wrap around.
- Saturate at the maximum/minimum value.

This is a critical semantic difference and must be documented. Behavior should not depend arbitrarily on CPU or backend.

### 11.2. Decimal and Rounding

For division or conversion, define precision, scale, and rounding mode. For example, dividing 1.00 by 3 cannot be represented exactly with finitely many decimal digits.

Documentation can specify the default rounding mode and how to request another mode if supported.

### 11.3. Floating-Point

Floating-point has rounding and special values such as NaN, positive infinity, and negative infinity. Exact equality comparison may not be suitable for all use cases.

### 11.4. Domain Units

Money, Duration, Distance, and Percentage require unit semantics. Do not allow adding two Money values of different currencies without explicit conversion rules.

## 12. String and Unicode Semantics

Documentation must explain:

- Is a String a sequence of bytes, code points, or grapheme clusters?
- Which unit does indexing use?
- Is equality case-sensitive?
- Does comparison depend on locale?
- When is Unicode normalization applied?
- Does backend collation affect results?

For example, two strings may display identically yet have different Unicode representations. If the DSL uses binary equality, they may not compare equal.

### 12.1. String Indexing

Indexing by byte, UTF-16 code unit, or Unicode code point yields different results for characters outside the BMP. Documentation should describe the unit and out-of-bounds behavior.

### 12.2. Case Folding and Collation

Case-insensitive comparison may depend on Unicode version or locale. If the DSL wants consistent results across backends, specify the collation or require backends to support the same semantics.

## 13. Date, Time, and Timezone Semantics

Date/time is a frequent source of cross-environment discrepancies without clear rules.

Types to distinguish:

- Date: calendar date without time.
- LocalDateTime: local time without a timezone.
- Instant: a point on the timeline.
- ZonedDateTime: a point in time paired with a timezone.
- Duration: an absolute span of time.
- Period: a calendar span such as months or years.

Example:

~~~text
where createdAt >= startOfDay("Asia/Ho_Chi_Minh")
~~~

Documentation must specify:

- Default timezone.
- Daylight saving time handling.
- How local time converts to instant.
- Behavior for nonexistent or repeated times during clock shifts.
- Whether now() is sampled once or multiple times within a query.
- Calendar arithmetic such as adding one month.

Do not rely on the host server's default timezone without documenting it, because the same query could yield different results across environments.

## 14. Operator Semantics

Each operator should have its own semantic description:

| Operator | Questions to Document |
|---|---|
| +, - | Operand types, result type, overflow, and side effects |
| *, / | Precision, rounding, and division by zero |
| ==, != | Value equality or identity, null behavior |
| <, > | Comparable types and collation |
| and, or | Short-circuiting and two/three-valued logic |
| in | Membership, empty collections, and null |
| ?? | Null coalescing and evaluation order |
| ?. | Optional access and propagation |

### 14.1. Precedence and Associativity

Syntax documentation may list precedence, while semantic documentation should explain the resulting evaluation:

~~~text
a + b * c
~~~

If multiplication has higher precedence than addition, the expression is equivalent to a + (b * c). If operators share the same precedence, associativity determines grouping.

### 14.2. Operator Overloading

If the DSL allows defining operators for custom types, specify:

- Which types can overload?
- Can precedence be changed?
- Can operators have side effects?
- What contracts govern equality and ordering?
- Can the optimizer assume operators are pure?

## 15. Function Semantics and Effects

Function documentation needs to describe more than the signature:

- Input and output types.
- Preconditions.
- Postconditions.
- Exceptions or errors.
- Side effects.
- Determinism.
- Thread safety.
- I/O or network dependencies.
- Required capabilities.
- Significant costs or limits.

Example:

~~~text
/**
 * Returns the current instant from the runtime clock.
 *
 * Effect: reads clock.
 * Determinism: result may differ between executions.
 */
function now(): Instant
~~~

The now function is not pure because its result depends on the clock. The optimizer must not freely precompute or reuse results everywhere if semantics require each call to reflect current time.

### 15.1. Pure Functions

A pure function returns the same result for the same inputs and mutates no observable state. It is easier to cache, test, and optimize.

### 15.2. Side-Effecting Functions

Functions may write to a database, send messages, or call services. Documentation must state capabilities and retry semantics. If a function is called again, side effects may repeat.

### 15.3. Error Contracts

A function may return an error value, throw an exception, or emit a diagnostic. Documentation should explain error types, triggering conditions, and how callers handle them.

## 16. Control-Flow Semantics

Control flow describes how a program transitions from one statement to another.

Common constructs:

- if/else.
- match or switch.
- for/while.
- break/continue.
- return.
- exception handling.
- defer/finally.
- async/await.

Documentation must clarify:

- Are loop conditions evaluated before or after the body?
- Does break exit the nearest loop or a specific label?
- Does finally run on return or exception?
- Does return inside a closure exit the outer function?
- Do exceptions unwind the stack?
- Are there recursion or loop limits?

Example:

~~~text
for item in items {
    if item.invalid {
        continue
    }
    process(item)
}
~~~

Semantics must state that continue jumps to the next iteration and skips the remainder of the body.

## 17. Exception and Error Semantics

Semantic documentation must distinguish:

- Syntax error: source violates grammar.
- Static semantic error: invalid name or type.
- Runtime error: error during execution.
- Domain error: violation of business rules.
- External error: external dependency or service failure.
- Cancellation/timeout: execution halted by policy.

Example:

~~~text
try {
    charge(payment)
} catch PaymentDeclined as error {
    markOrderPending()
} finally {
    releaseTemporaryResources()
}
~~~

Documentation should state whether exception matching is by exact type or hierarchy, catch ordering, propagation, finally behavior, and whether exceptions can be altered by optimizers or async boundaries.

### 17.1. Error Values vs. Exceptions

A DSL may use a Result type instead of exceptions. Users then need to know whether errors propagate via return values or halt evaluation.

### 17.2. Error Propagation

For operators or pipelines, specify whether a failure in one step halts the entire pipeline or turns into an error item.

### 17.3. Source Locations

Runtime errors should link back to source spans or generated source maps. Documentation can describe what location info is provided, but should not promise exact line/column numbers if code transformations lose mapping.

## 18. Concurrency and Asynchronous Semantics

If the DSL supports tasks or async operations, describe:

- When are tasks scheduled?
- Does await block a thread or suspend a coroutine?
- Is completion order guaranteed?
- How is shared state synchronized?
- Is cancellation cooperative?
- How do exceptions from child tasks propagate to parents?
- Are tasks structured within scopes?

Example:

~~~text
let customerTask = async loadCustomer(customerId)
let orderTask = async loadOrders(customerId)

let customer = await customerTask
let orders = await orderTask
~~~

If the two tasks are independent, the runtime may run them in parallel. Documentation must distinguish concurrency from parallel execution; not every async operation runs on a separate core.

### 18.1. Memory Visibility

If multiple tasks share mutable state, specify synchronization and memory visibility rules or require using provided primitives. Users should not rely on unguaranteed thread ordering.

### 18.2. Cancellation

Cancellation may only send a stop request; external functions might continue if they do not support cancellation. Documentation must describe limits and side effects that may already have occurred.

## 19. Query DSL Semantics

If the DSL includes data querying, semantic documentation must clarify:

- Source and snapshot semantics.
- Null/missing logic in filters.
- Projections and aliases.
- Join cardinality.
- Ordering and tie-breaking.
- Grouping and aggregate behavior.
- Pagination.
- Window functions.
- Backend portability.
- Authorization and policy filtering.

Example:

~~~text
from Orders
where total > threshold
order by createdAt descending
limit 20
~~~

Clarify whether result order is deterministic, how null fields are sorted, and whether limit applies after ordering or before. A declarative DSL may allow an optimizer to change the execution plan while preserving contract results.

### 19.1. Aggregation

count, sum, average, min, and max must define:

- Are nulls ignored?
- Does an empty collection return 0, null, or an error?
- What are numeric precision and overflow behavior?
- Is the result deterministic under parallel execution?

### 19.2. Joins

Documentation must describe inner, left, semi, or cross joins if supported, including duplicates and null keys.

### 19.3. Consistency

Queries across multiple sources may not read from the same snapshot. If the DSL does not guarantee transactional or snapshot consistency, state that limitation.

## 20. Workflow DSL Semantics

For workflow DSLs, documentation must describe state machines and orchestration rules:

- When is a step activated?
- When are transition conditions evaluated?
- Do parallel branches complete by all, any, or quorum?
- Do retries preserve the same inputs and idempotency keys?
- Which state does a timeout transition the instance to?
- In what order does compensation run?
- How are late events handled?
- How do workflow versions affect running instances?

Example:

~~~text
workflow approveOrder {
    step validate {
        call order.validate()
    }

    step review {
        wait for approval
        timeout 2 days
    }

    step confirm {
        call order.confirm()
    }
}
~~~

Documentation must state that review completes only when a valid approval event arrives before the deadline; if expired, the workflow moves to the timeout path. Simply looking at the wait syntax cannot reveal those rules.

## 21. Transaction and Consistency Semantics

A DSL may manipulate data inside transactions or orchestrate multiple services. Distinguish:

- Atomicity of a single database transaction.
- Data consistency.
- Isolation levels.
- Durability.
- Sagas and compensation.
- Eventual consistency.

Example:

~~~text
transaction {
    update Account set balance = balance - amount
    update Ledger add debitEntry
}
~~~

If both updates belong to one database transaction, they can commit or roll back together according to the transaction contract. If a third step calls a payment service outside the database, it is not automatically part of that transaction.

Documentation must explain transaction boundaries, nested transaction behavior, timeouts, and uncertain commit failures.

## 22. Security Semantics

DSL semantics also includes permissions and limits:

- Where is the principal determined?
- On which sources, rows, and fields are policies enforced?
- Which functions require capabilities?
- Do queries have timeouts or cost budgets?
- When are secrets resolved?
- Which resources does sandboxed execution restrict?

Example:

~~~text
from Orders
where status == APPROVED
select orderId, total
~~~

Documentation must state that the query engine can automatically apply a tenant filter from the authenticated context. Users cannot bypass security filters by editing the query.

Do not describe permissions as merely a UI option. Security semantics must specify enforcement points and behavior when the policy service is unavailable.

## 23. Determinism and Portability

Some semantics may depend on the environment:

- Locale.
- Timezone.
- Random source.
- Clock.
- Database collation.
- Backend numeric types.
- Parallel execution order.
- External API responses.

Documentation must distinguish:

- Behavior guaranteed identical across all backends.
- Behavior guaranteed only within a single dialect.
- Unspecified or environment-dependent behavior.

If an operation is non-deterministic, state the reason and optimization/caching restrictions. For example, now() can vary between runs; queries without order by may return records in an unguaranteed order.

## 24. How to Present a Semantic Rule

A semantic rule should have a consistent structure so readers can find needed information.

Suggested template:

~~~text
Rule name:
  Short description:
  Applies to:
  Preconditions:
  Evaluation:
  Result:
  Errors:
  Side effects:
  Guarantees:
  Limitations:
  Examples:
  Related rules:
~~~

Example for the and operator:

**Name:** Logical AND

**Applies to:** Two expressions of type Boolean or types convertible by the DSL.

**Evaluation:** The left side is evaluated first. If the left side is false, the right side is not evaluated.

**Result:** true when both sides are true; false when at least one side is false; unknown if neither side is false and one side is unknown under three-valued logic.

**Errors:** Errors raised while evaluating the left side are propagated; errors on the right side do not occur if the right side is short-circuited.

**Limitations:** Do not use this operator to guarantee side-effect ordering outside published evaluation rules.

### 24.1. Rules Need Contrasting Examples

For semantics prone to misunderstanding, provide examples for:

- Valid cases.
- Invalid cases.
- Boundary values.
- Null or missing.
- Side effects or errors.
- Differences across versions if any.

### 24.2. Explicitly State What Is Not Guaranteed

Good documentation states not only guarantees, but also what is unspecified or implementation-defined. For example, record order without order by may not be guaranteed.

## 25. Formal Semantics and Formality Level

Not every DSL needs a full mathematical specification. However, when semantics are complex or multiple implementations must remain compatible, formalization helps eliminate ambiguity.

Ways to describe semantics:

- Operational semantics: describes state transition steps during evaluation.
- Denotational semantics: maps program constructs to mathematical meanings.
- Axiomatic semantics: describes preconditions and postconditions.
- Type rules: describe when an expression has a valid type.
- State transition systems: describe workflows or protocols.

### 25.1. Operational Rules

An evaluation rule can be expressed as:

~~~text
if condition evaluates to true:
    evaluate thenBranch
otherwise:
    evaluate elseBranch
~~~

For formal specifications, judgment notation can be used:

\[
\langle e, \sigma \rangle \Downarrow \langle v, \sigma' \rangle
\]

Where e is the expression, sigma is the state before evaluation, v is the result, and sigma' is the state after evaluation. This notation is useful when precise side effects or state transitions must be described.

### 25.2. Type Rules

A type rule can state:

\[
\frac{\Gamma \vdash e_1 : \text{Integer} \qquad
      \Gamma \vdash e_2 : \text{Integer}}
     {\Gamma \vdash e_1 + e_2 : \text{Integer}}
\]

Gamma represents the type environment. This rule states that if both operands have type Integer, the addition expression has type Integer, within the conditions of the language specification.

### 25.3. When Is Formalization Needed?

Formal semantics is useful when:

- A DSL has multiple implementations.
- An optimizer performs complex transformations.
- The language has concurrency or transaction semantics.
- Proofs or equivalence checks are required.
- Users need strong behavioral guarantees.

For small DSLs, examples and precise prose may suffice. Do not use formal notation merely to make documentation look complex if the target audience does not need it.

## 26. Executable Semantic Examples

Examples in documentation should be verified with the corresponding compiler or runtime. An example labeled runnable needs:

- Language version.
- Required modules or dependencies.
- Input fixtures.
- Expected output or expected error.
- Runtime configuration if needed.

Example:

~~~text
let amount = money(120, USD)
let quantity = 3
let unitPrice = amount / quantity
print(unitPrice)
~~~

Documentation must state the rounding mode and expected output if the example illustrates numeric semantics. If results depend on runtime configuration, that configuration must be included.

### 26.1. Example Tests

CI can run examples to verify:

- Source parses.
- Type checking succeeds.
- Output matches expected result.
- Expected errors actually occur.
- Examples remain valid for the specified language version.

Illustrative examples that cannot run should also be clearly marked as pseudocode or fragments.

### 26.2. Boundary Examples

Include examples for boundary values such as:

- Empty collections.
- Null fields.
- Integer overflow.
- Division by zero.
- Dates at timezone boundaries.
- Queries returning no records.
- Workflow events arriving after a deadline.

Boundary examples help users understand semantics where discrepancies are most likely.

## 27. Semantic Documentation and Conformance Tests

Conformance tests verify whether an implementation complies with published semantics.

A test case may include:

~~~yaml
id: logical-and-short-circuit-01
languageVersion: 3
source: |
  false and fail("should not execute")
expected:
  result: false
~~~

The test suite should cover:

- Grammar and static semantics.
- Type compatibility.
- Evaluation order.
- Null behavior.
- Numeric and string semantics.
- Error propagation.
- Side effects.
- Query semantics.
- Workflow state transitions.
- Backend portability.
- Optimization equivalence.

### 27.1. Specification Tests

Test cases should be tagged with semantic rule IDs so it is clear which rule is being tested. When a rule changes, reviewers can see which tests and docs need updates.

### 27.2. Differential Tests

If both an interpreter and a compiled backend exist, run the same tests on both and compare results. This detects divergence between execution modes.

### 27.3. Property-Based Tests

Check general properties such as parse/format preserving semantics or optimizers not changing results. Property tests complement concrete examples rather than replacing specification-based test cases.

## 28. Auto-Generated Semantic Documentation

Parts of semantic documentation can be generated from:

- Symbol models and type information.
- Function signatures and effect metadata.
- Schemas and constraints.
- Annotations or documentation tags.
- Operator registries.
- Query capability registries.
- Workflow state models.
- Conformance test metadata.

For example, a function registry can provide:

~~~text
Function: calculateTax
Signature: (Order) -> Money
Effect: Pure
Deterministic: Yes
Throws: InvalidOrder
~~~

Generators can produce API reference tables. However, business explanations such as rounding rules or tax calculation timing usually require domain specialists to author and review.

### 28.1. Sources of Truth

Each rule needs an authoritative source:

- Grammar for syntax.
- Type checker or language specification for static semantics.
- Runtime contract for dynamic behavior.
- Schema registry for fields and constraints.
- Domain owners for business rules.

Do not infer semantics solely from current implementation if that behavior has not been publicly committed. An implementation may contain accidental behavior or bugs.

### 28.2. Generated vs. Authored Content

Generated content suits names, kinds, signatures, types, source locations, and structured capabilities. Authored content suits rationale, business examples, limits, and explanations not easily derived from metadata.

Both parts should be combined via a document model with traceability to source rules or symbols.

## 29. Semantic Documentation in IDEs and Language Servers

Semantic documentation can be integrated into developer tooling:

- Hover displays type, signature, and behavior summary.
- Completion displays function and operator descriptions.
- Go to Definition navigates to semantic rules.
- Diagnostics link to the violated rule.
- Outline shows symbols and containers.
- Quick documentation opens the full explanation.

Hover example:

~~~text
calculateTax(order: Order): Money

Calculates tax using the order currency.
Pure function. Does not modify the order.
Throws InvalidOrder when required fields are missing.
~~~

Hover text should be concise, while full documentation can contain detailed semantics, examples, and links.

A language server must not expose private metadata or documentation if the caller lacks permission to view it. Documentation may contain internal details about services or schemas.

## 30. Versioning and Compatibility of Semantics

Semantics is a versioned contract. Grammar changes are not always breaking; conversely, changing an operator's behavior can be breaking even though source still parses.

Examples of potentially breaking changes:

- Changing null comparison from unknown to false.
- Changing default rounding mode.
- Changing evaluation order.
- Changing overflow behavior.
- Changing default timezone.
- Changing retry or transaction semantics.
- Changing overload resolution.

Release notes should describe:

- Which semantic rule changed.
- Behavior before and after.
- Affected source or data.
- Migration or compatibility options.
- Which version introduces the change.

### 30.1. Language Version

A compiler can support multiple language versions. Source must declare its version so behavior does not silently change when the compiler upgrades.

### 30.2. Deprecation

If legacy semantics will be removed, emit warnings and provide a new way to write the code. Do not change behavior immediately in a patch release when users rely on the old contract.

### 30.3. Backend Conformance

If the same DSL runs on multiple backends, each backend must comply with core semantics or publish capabilities/dialects. Do not allow the same query to return different results without documented explanation.

## 31. Traceability Between Documentation, Implementation, and Tests

Each semantic rule can have a stable ID:

~~~text
SEM-EXPR-AND-001
SEM-TYPE-NULL-002
SEM-NUM-OVERFLOW-003
SEM-QUERY-ORDER-004
SEM-WORKFLOW-TIMEOUT-005
~~~

IDs can link:

- Documentation pages.
- Grammar or type rules.
- Compiler/runtime implementations.
- Conformance tests.
- Release notes.
- Issues or decision records.

Example:

| Rule ID | Documentation | Implementation area | Test |
|---|---|---|---|
| SEM-EXPR-AND-001 | Logical AND | Expression evaluator | and-short-circuit |
| SEM-NUM-OVERFLOW-003 | Integer arithmetic | Numeric runtime | int-overflow |
| SEM-QUERY-ORDER-004 | Ordering | Query planner | stable-order |

Traceability helps identify which rules and tests are affected when an implementation changes.

## 32. Organizing a Semantic Documentation Set

A structure may include:

~~~text
language-reference/
  overview.md
  lexical-semantics.md
  names-and-scope.md
  type-system.md
  expressions.md
  evaluation-order.md
  values-and-collections.md
  errors-and-effects.md
  concurrency.md
  query-semantics.md
  workflow-semantics.md
  security-semantics.md
  portability.md
  version-compatibility.md
~~~

For small DSLs, sections can live in a single document. For large DSLs, splitting by topic helps users search quickly and lets owners manage individual areas.

Each page should include:

- Scope and language version.
- Terminology used.
- Rule IDs if applicable.
- Rules and guarantees.
- Valid and invalid examples.
- Errors and boundary cases.
- Links to syntax, APIs, and tests.
- Semantic change history.

## 33. Writing Clear Semantic Documentation

Authoring principles:

1. Use consistent terminology and define terms before using them.
2. Distinguish guaranteed, default, unspecified, and implementation-defined behavior.
3. State applicability conditions for each rule.
4. Use small examples focused on one semantic rule.
5. Add boundary cases for rules prone to misinterpretation.
6. Document error behavior and side effects.
7. State versions or dialects when behavior differs.
8. Avoid describing implementation details as guarantees unless committed.
9. Link rules to runnable tests.
10. Write for target users while maintaining technical accuracy.

### 33.1. Use Precise Wording

Words like "always", "never", "may", "must", and "unspecified" have distinct meanings. Saying "the engine may optimize" should not be read as a guarantee that the optimizer always performs it.

### 33.2. Distinguish Errors from Valid Results

If division by zero raises an error, documentation must state the error type and when it is detected. If it returns infinity under floating-point semantics, that is a valid result of that type.

### 33.3. Avoid Ambiguous Examples

Examples depending on host timezone, locale, or unspecified data are hard to reproduce. Specify context or use concrete fixtures.

## 34. Common Mistakes When Writing Semantic Documentation

### Describing Only Grammar

Readers know how to write code but not how the program behaves. Add evaluation, type, error, and state behavior.

### Mixing Implementation with Specification

An internal detail gets mistaken for a guarantee. Separate public contracts from how the compiler/runtime implements them.

### Omitting Null and Boundary Cases

Users infer behavior from intuition or another backend. Define null, missing, empty collections, and overflow.

### Not Documenting Evaluation Order

Side effects or exceptions occur unexpectedly. Document evaluation order and short-circuiting.

### Ignoring Side Effects and Determinism

Optimizers or retries can alter behavior. Document effects, purity, and determinism.

### Unverified Examples

Outdated or non-compiling examples erode credibility. Tag versions and run example tests.

### Not Versioning Semantics

Users do not know which behavior applies to the current compiler. Attach language versions and migration notes.

### Not Linking Tests

Documentation and implementation can drift apart. Tie semantic rules to conformance tests.

### Overly Broad Guarantees

Claiming "the same query always returns the same result" even though the query depends on time or external state. State the exact conditions of guarantees.

## 35. Process for Building Semantic Documentation

A practical process:

1. **Inventory language constructs.** Expressions, statements, types, functions, queries, and workflow constructs.
2. **Define static semantics.** Scope, name resolution, types, overloads, and constraints.
3. **Define dynamic semantics.** Evaluation order, state, errors, effects, and concurrency.
4. **Define domain rules.** Money, time, query, workflow, and schema behavior.
5. **Separate guarantees from implementation.** Document guaranteed behavior and unspecified parts.
6. **Create semantic rule IDs.** For important rules and rules likely to evolve.
7. **Write examples.** Include normal, boundary, invalid, and error cases.
8. **Link implementations.** Identify responsible compiler/runtime components.
9. **Create conformance tests.** Verify implementations follow the rules.
10. **Integrate tooling.** Hover, diagnostics, and cross-references.
11. **Version.** Attach language versions and migration notes.
12. **Maintain traceability.** Update docs, tests, and release notes alongside semantic changes.

## 36. End-to-End Example: Semantic Documentation for the AND Operator

Suppose the DSL supports three-valued logic and short-circuit evaluation.

Source:

~~~text
if customer != null and customer.isActive {
    approve(customer)
}
~~~

Semantic rules:

**SEM-EXPR-AND-001 — Evaluation order**

- Evaluate the left operand first.
- If the left operand is false, do not evaluate the right operand.
- If the left operand is true, evaluate the right operand.
- If the left operand is unknown, evaluate the right operand to determine the result according to the truth table.

**SEM-EXPR-AND-002 — Result**

| Left | Right | Result |
|---|---|---|
| false | any | false |
| true | true | true |
| true | false | false |
| true | unknown | unknown |
| unknown | false | false |
| unknown | true | unknown |
| unknown | unknown | unknown |

**SEM-EXPR-AND-003 — Error propagation**

- Errors raised while evaluating the left operand are propagated.
- The right operand is not evaluated if the left operand is false.
- Errors in the right operand only occur when the right operand is evaluated.

Conformance tests:

~~~text
false and fail("not evaluated")
=> false

true and true
=> true

unknown and false
=> false
~~~

IDE hover can display:

~~~text
and — logical conjunction

Uses three-valued logic and evaluates left to right.
The right operand is skipped when the left operand is false.
See SEM-EXPR-AND-001 and SEM-EXPR-AND-002.
~~~

From a single semantic rule, the system can produce concise documentation, runnable tests, and links to implementation. When semantics change, rule IDs help the team locate the exact docs and tests that require updates.

## 37. Conclusion

Semantic documentation explains the guaranteed behavior of a DSL: how names resolve, how types are compatible, in what order expressions evaluate, how null and errors are handled, what side effects functions have, and which rules queries or workflows follow. It complements grammar by describing what a program means rather than merely how it is written.

A solid documentation set separates static semantics, dynamic semantics, and implementation; states guarantees alongside limits; uses verifiable examples; versions rules; and links documentation to the compiler/runtime and conformance tests. For complex areas, formal semantics or state transition models reduce ambiguity, though the level of formality should fit the readers and the DSL's needs.

When documentation, implementation, and tests all reference stable semantic rules, teams can modify compilers or optimizers while preserving the language contract. Users also gain a reliable basis to predict what programs will do, how boundary cases are handled, and how version changes may affect them.
