# Extensibility with New Operators or Constructs

A DSL often begins with a small expression set: literals, field names, comparison operators, `AND`/`OR`, and a few built-in functions. As needs grow, the language may require new operators such as `overlaps`, `contains`, or `matches`, or new constructs such as `exists`, `let`, `group`, pipeline stages, or scoped conditional blocks.

Adding a symbol to the grammar is not enough to extend a DSL. A new element must have syntax recognized by the lexer/parser, an AST node representation, type rules, evaluation semantics, backend compilation mappings, error messages, resource limits, and a version compatibility strategy. If only the parser understands the syntax while the evaluator or SQL renderer does not, the DSL may parse successfully yet fail to execute or produce incorrect results.

Good extensible design preserves an end-to-end contract from text to execution. DSL authors need to know which types the new operator accepts, its precedence, how it handles `null`, and whether the current backend supports it. The engine needs sufficient metadata to validate, optimize, and interpret expressions consistently.

## 1. Extending a DSL Means Extending the Language Contract

Suppose a booking query DSL currently supports:

~~~text
bookings where status = CONFIRMED
  and customerId = "C-100"
~~~

Users want to find bookings whose time slots intersect a requested interval. We can add an infix `overlaps` operator:

~~~text
bookings where slot overlaps [2026-12-10T09:00:00Z, 2026-12-10T10:00:00Z)
~~~

This operator is not just a new keyword. The contract must answer:

- What type does `slot` have? Must it be `Interval`?
- Is the right-hand side an interval literal or any expression returning `Interval`?
- Can intervals be empty or have inverted endpoints?
- Are two intervals touching only at a boundary considered overlapping?
- If an endpoint is `null`, is the result `false`, `unknown`, or an error?
- Which rules does the in-memory evaluator apply?
- Which database condition does the SQL renderer produce?
- Do other backends support this operator?
- Where are type errors or invalid intervals reported?

Without unified answers to these questions, the same DSL can yield different results across Java collections, SQL databases, or search backends.

## 2. Distinguishing New Operators from New Constructs

An **operator** typically combines one or more operands into an expression. It can be:

- Infix: placed between two operands, e.g., `A overlaps B`.
- Prefix: placed before an operand, e.g., `NOT A` or `-x`.
- Postfix: placed after an operand, e.g., `value IS NULL`.
- Function-like: called in function form, e.g., `overlaps(A, B)`.

Operators usually require rules for arity, operand types, result type, precedence, and associativity.

A **new construct** changes how expressions are structured or introduces an evaluation scope. Examples:

- `exists line in order.lines where line.quantity > 0`
- `let total = price * quantity in total > limit`
- `group orders by customerId`
- pipeline stages such as `select`, `expand`, or `aggregate`
- multi-branch `match`/`case` blocks

New constructs generally require new grammar productions, AST nodes, scoping or binding rules, new visitors/evaluators, and support across every backend.

Not every new operation requires new syntax. If a calculation can be expressed as a function call under the existing grammar, registering a new function is usually simpler and poses less compatibility risk than adding a keyword or infix operator.

## 3. Extension Pipeline from Text to Result

A DSL with its own parser typically passes through these stages:

~~~text
DSL source
    |
    v
Lexer / tokenizer
    |
    v
Parser
    |
    v
AST
    |
    v
Name resolution and type checking
    |
    v
Semantic validation
    |
    v
Planner / optimizer
    |
    +------> In-memory evaluator
    |
    +------> SQL renderer
    |
    +------> Other backend
~~~

When adding an operator or construct, identify exactly which stages change:

| Stage | Extension questions |
|---|---|
| Lexer | Does the new token collide with existing identifiers or tokens? |
| Parser | Does the new grammar rule cause ambiguity or shift precedence? |
| AST | Is there a suitable node holding structure and source locations? |
| Type checker | Do operands have valid types and arity? |
| Semantic validation | Are domain constraints or scoping rules checked? |
| Optimizer | Are there semantics-preserving transformations for the new node? |
| Evaluator | How is in-memory evaluation defined? |
| Renderer | Can backends translate this node faithfully? |
| Diagnostics | Do errors pinpoint the right token, operand, or source span? |
| Tooling | Do formatters, editor completion, syntax highlighting, and docs recognize the extension? |

An extension is complete only when all supported backends and tools handle it under the same contract.

## 4. First Check Whether New Syntax Is Actually Necessary

Three common extension paths:

1. **Add a function:** uses existing call syntax, e.g., `overlaps(slot, requestedRange)`.
2. **Add an operator:** adds a token and infix/prefix/postfix rules, e.g., `slot overlaps requestedRange`.
3. **Add a construct:** adds new grammar and AST nodes, e.g., `exists line in lines where predicate`.

Functions are usually easiest to add because the parser already handles function names and argument lists. Operators make a DSL concise and closer to domain phrasing, yet require handling precedence and associativity. New constructs are the most expressive yet touch the most stages because they alter scope, bindings, and evaluation rules.

A practical rule: add dedicated syntax only when it clarifies domain intent substantially or unlocks capabilities that ordinary functions struggle to express. Do not add keywords just to save a few characters.

## 5. Define the Operator Contract Before Modifying the Parser

Before writing code, specify the operator in a contract table:

| Property | Example for `overlaps` |
|---|---|
| Stable ID | `core.interval.overlaps` |
| Token | `overlaps` |
| Form | Infix, two operands |
| Left type | `Interval` |
| Right type | `Interval` |
| Result type | `Boolean` |
| Precedence | Same group as comparison operators |
| Associativity | Non-associative |
| Null policy | `UNKNOWN` or error per schema |
| Purity | Pure |
| Determinism | Deterministic |
| Backends | In-memory and supported SQL dialects |
| Version | 1 |

This definition is the language contract. Parser, type checker, evaluator, renderer, formatter, and documentation must all read from the same metadata or a single source of truth.

Never have precedence set to 40 in the parser while the formatter assumes 30, or have the evaluator treat `null` as `false` while the SQL renderer produces `UNKNOWN`. Divergences across components are far harder to diagnose than isolated syntax bugs.

## 6. Example: `overlaps` Operator for Time Intervals

Define `Interval` as a finite half-open interval:

~~~text
[start, end)
~~~

The `start` endpoint is inclusive; the `end` endpoint is exclusive. A valid `Interval` must have `start` strictly less than `end`. This rule ensures adjacent intervals do not overlap:

~~~text
[09:00, 10:00) and [10:00, 11:00)
~~~

These two intervals touch only at `10:00`, sharing no common instant.

For two valid intervals A and B, they overlap when:

~~~text
A.start < B.end AND B.start < A.end
~~~

Examples:

~~~text
A = [09:00, 10:00)
B = [09:30, 10:30)
overlaps(A, B) = true
~~~

~~~text
A = [09:00, 10:00)
B = [10:00, 11:00)
overlaps(A, B) = false
~~~

Endpoint rules must be written in the specification. If a DSL merely says two intervals "overlap" without defining closed/open boundaries, backends may implement differing semantics.

## 7. Extending Grammar Under Control

A simple grammar can be written in EBNF:

~~~text
expression   ::= orExpr
orExpr       ::= andExpr ("OR" andExpr)*
andExpr      ::= comparison ("AND" comparison)*
comparison   ::= additive (comparisonOp additive)?
comparisonOp ::= "=" | "!=" | ">" | ">=" | "<" | "<=" | "OVERLAPS"
additive     ::= multiplicative (("+" | "-") multiplicative)*
multiplicative ::= primary (("*" | "/") primary)*
primary      ::= literal
               | identifier
               | functionCall
               | "(" expression ")"
               | intervalLiteral

functionCall ::= identifier "(" argumentList? ")"
argumentList ::= expression ("," expression)*
~~~

Here `OVERLAPS` is placed in the comparison group. Real grammars may be richer, yet stratifying expressions keeps precedence clear and makes the parser easier to extend.

When adding an `exists` construct, the grammar might require:

~~~text
primary ::= ... | existsExpr
existsExpr ::= "EXISTS" identifier "IN" expression "WHERE" expression
~~~

This construct also requires binding the `identifier` variable to collection elements, scoped strictly within its `WHERE` expression.

## 8. Lexer: New Tokens Can Collide with Existing Names

Suppose the DSL allows a field named `overlap`. If the lexer eagerly turns any prefix matching `overlap` into a keyword, an identifier like `overlapCount` could be tokenized incorrectly.

Strategies:

- Use keywords with strict token boundaries, matching only when the entire identifier equals `overlaps`.
- Use contextual keywords: treat a token as a keyword only within specific grammar positions.
- Use a dedicated operator symbol if unambiguous, balancing readability.
- Use function call syntax to avoid expanding the keyword set.

The lexer must also define longest-match for multi-character tokens. If the DSL has `>` and `>=`, the lexer must match `>=` as one token before matching `>`. For word-based operators, define case sensitivity and Unicode identifier rules.

Before introducing a new token, scan legacy programs for matching identifiers. A word that used to be a valid field name could become a keyword and break parsing of old sources.

## 9. Precedence and Associativity Must Remain Stable

Precedence determines which operator binds tighter; associativity determines how operators at the same precedence level group.

Example:

~~~text
a + b * c
~~~

If `*` has higher precedence than `+`, the corresponding AST is:

~~~text
Add
├── a
└── Multiply
    ├── b
    └── c
~~~

For any new operator, specify its exact level. If `overlaps` is a comparison, place it with `=`, `<`, `>`. Never give a natural comparison operator higher precedence than `AND` or `OR`.

Associativity must also be explicit:

- Left-associative: `a - b - c` groups as `(a - b) - c`.
- Right-associative: `a ^ b ^ c` can group as `a ^ (b ^ c)`.
- Non-associative: `a < b < c` is rejected or requires writing two comparisons joined by `AND`.

For `overlaps`, non-associative is usually chosen. The expression `A overlaps B overlaps C` has no clear meaning unless Boolean values are defined as valid operands for another `overlaps`.

Changing the precedence of an existing operator can silently alter the AST of legacy programs without raising a parse error. That makes it a severe breaking change, never a minor internal tweak.

## 10. Parsers Should Build an AST, Not Execute Tokens Eagerly

The parser should transform text into a structured representation of meaning:

~~~text
BinaryExpression
  operator: OVERLAPS
  left:
    PropertyReference("slot")
  right:
    IntervalLiteral
      start: InstantLiteral(...)
      end: InstantLiteral(...)
~~~

The AST preserves:

- Node kind and operator ID.
- Operands in their proper positions.
- Literal or reference kinds.
- Source spans for error reporting.
- Extension version or namespace when needed.

Never query databases or invoke callbacks while the parser reads tokens. Parsing determines syntactic structure; name resolution, type checking, planning, and evaluation happen later. Separating stages improves error localization and lets the same AST execute across backends.

## 11. Extending the AST: Closed Hierarchy or Extension Node?

A Java AST can use a sealed interface:

~~~java
sealed interface Expr
    permits LiteralExpr, PropertyExpr, BinaryExpr, FunctionCallExpr {}
~~~

The advantage of a closed hierarchy is exhaustive `switch` checking by the compiler across every node type. Adding a new node requires updating the `permits` clause and relevant visitors/renderers. This fits well when the core team controls the node set.

If external plugins must supply nodes, use an open interface or a general extension node:

~~~java
interface Expr {
    SourceSpan sourceSpan();
}

record ExtensionExpr(
    String extensionId,
    List<Expr> operands,
    SourceSpan sourceSpan
) implements Expr {}
~~~

The engine looks up `extensionId` in a registry to find its handler. This allows extending without changing sealed hierarchies for each plugin, though it trades away some compile-time exhaustiveness checks. Runtime must verify the extension exists, arity matches, and the backend supports the node.

Neither model suits every DSL. Closed ASTs prioritize control and exhaustiveness; open ASTs prioritize plugin extensibility. A hybrid of a closed core AST plus one controlled extension node can balance both needs.

## 12. Type Checking Must Validate Operands and Return Types

The `overlaps` operator is valid only when both operands are `Interval`, yielding `Boolean`. This must be rejected:

~~~text
customerName overlaps 10
~~~

The type checker must know each expression's type and the operator's signature:

~~~text
overlaps : Interval × Interval -> Boolean
~~~

Other operators may be overloaded:

~~~text
contains : String × String -> Boolean
contains : Collection<T> × T -> Boolean
~~~

If overloading is permitted, the resolver must select a unique implementation using operand types, conversions, and priority rules. If multiple overloads match equally, report ambiguity rather than picking arbitrarily.

The type checker must also handle generics, nullable types, numeric widening, unit conversions, and temporal types if supported by the DSL. Avoid overly permissive implicit casts that let invalid expressions pass.

## 13. Implementation Contract for an Operator

An extension can implement an interface similar to:

~~~java
import java.util.List;

interface OperatorExtension {
    OperatorDescriptor descriptor();

    TypeCheckResult check(
        List<ExpressionType> operandTypes,
        TypeEnvironment environment);

    Value evaluate(
        List<Value> operands,
        EvaluationContext context);

    SqlFragment render(
        List<SqlExpression> operands,
        SqlRenderContext context);
}
~~~

This is an illustrative API. A production implementation must also specify:

- Arity and operand types.
- Result type.
- Precedence and associativity if the parser uses dynamic metadata.
- `Null`/missing semantics.
- Purity, determinism, and cacheability.
- Supported backends/capabilities.
- Cost bounds or input size limits.
- Error codes and source spans.
- Extension contract version.

Not every extension must implement both an evaluator and a renderer for every backend. However, the engine must know which backends support it. If the SQL renderer does not support `overlaps`, return a clear compile/planning error or use a verified fallback—never silently emit wrong SQL.

## 14. Semantics Must Be Consistent Across Backends

For half-open intervals, an in-memory evaluator can compute:

~~~java
boolean overlaps(Interval a, Interval b) {
    return a.start().isBefore(b.end())
        && b.start().isBefore(a.end());
}
~~~

The SQL renderer can generate:

~~~sql
booking_start < ?
AND ? < booking_end
~~~

For a requested interval `[requestStart, requestEnd)`, the bound parameters are `requestEnd` and `requestStart`, respectively. Both backends must treat boundaries and empty intervals identically.

If an interval has a null endpoint, adopt a consistent policy:

- Reject at validation time because `Interval` requires both endpoints.
- Treat `null` as unbounded on that side and define the matching formula.
- Use `UNKNOWN` and preserve three-valued logic like SQL.

Never let the Java evaluator treat `null` as `false` while the SQL renderer yields `UNKNOWN` without explicit documentation and tests. When a DSL requires portability, pick common semantics and only use backends capable of executing them faithfully.

## 15. SQL Renderers Must Preserve Parameters and Data Types

A renderer must not return a raw SQL string detached from values. A well-designed render result typically contains:

~~~text
SQL fragment:
  booking_start < ?
  AND ? < booking_end

Parameters:
  1. requestEnd   : TIMESTAMP
  2. requestStart : TIMESTAMP
~~~

Parameter values and types stay bundled with the fragment so the engine can bind them safely. Identifiers like table and column names must come from the metamodel or allowlist, never directly from DSL input.

Some databases have native range types and built-in overlap operators; others require two comparisons. Dialect-specific renderers can optimize generation while preserving published semantics.

If a backend lacks exact support for an operator, the engine can:

1. Reject compilation with an `UnsupportedFeature` error.
2. Apply a verified equivalent rewrite.
3. Offload part of the evaluation in memory if data volume and performance limits permit.

Never silently drop a condition or substitute an approximate operation.

## 16. Adding Functions Is Usually Easier Than Adding Infix Operators

If you only need to extend available operations, register a function:

~~~text
overlaps(slot, requestedRange)
~~~

The parser already handles function calls, so precedence and tokenizer rules remain untouched. The function registry stores:

- Name and namespace.
- Arity.
- Parameter types and return type.
- Null policy.
- Evaluator.
- Renderer or backend capability.
- Version and access permissions.

Function calls are particularly helpful for plugins. However, function names also need namespaces to prevent collisions, such as `core.overlaps` or `booking.overlaps`. Never let plugins silently override core functions.

If the DSL prefers infix syntax for readability, an infix operator can act as syntactic sugar lowering to the same AST node or function ID—for instance, `slot overlaps range` can map to a `CallExpr` or `OperatorExpr` with ID `core.interval.overlaps`.

## 17. Extending with `exists` Requires Scope Handling

An `exists` construct can look like:

~~~text
orders where exists line in lines
    where line.quantity > 0
~~~

The variable `line` is meaningful only inside the nested expression after `where`. The parser must build a node holding the collection expression and predicate expression; the type checker must introduce `line` into a local scope bound to the collection's element type.

Conceptual AST:

~~~text
ExistsExpression
  variable: line
  source:
    PropertyReference("lines")
  predicate:
    GreaterThan
      PropertyReference("line.quantity")
      NumberLiteral(0)
~~~

Upon leaving the `exists` expression, `line` is no longer in scope. Any reference to `line` outside that block must be rejected.

This is where constructs differ from simple binary operators. `exists` requires lexical scope, name resolution, variable binding, and quantifier semantics. In SQL rendering, it typically becomes a correlated `EXISTS` subquery; in memory, it iterates the collection and stops upon finding the first matching element.

## 18. New Constructs Require Updating Visitors and Every Backend

Adding `ExistsExpression` requires auditing:

- Parser creates the node and preserves source spans.
- Type checker verifies `source` is a collection and `predicate` is `Boolean`.
- Scope resolver binds the local loop variable.
- In-memory evaluator implements existential quantification.
- SQL renderer emits a correlated `EXISTS` subquery.
- Optimizer transforms only while preserving scope and semantics.
- Formatter prints valid syntax back out.
- Debugger/AST inspector displays bound variables and source spans.
- AST serializer/deserializer supports versioning if ASTs are persisted or transmitted.

A visitor missing a branch for the new node might throw runtime errors or silently skip it. With a closed AST, the compiler can flag non-exhaustive switches. With an open AST, the registry must validate handler presence at load or compile time.

Never add a node solely in the parser and let downstream components fall back to a default handler. A silent no-op default is dangerous if it causes a filter condition to be ignored without error.

## 19. Construct Contracts Must Define Scope and Evaluation Strategy

For a construct like `let`:

~~~text
let total = price * quantity in total > 500000
~~~

you must specify:

- Does `total` exist solely inside the `in` clause?
- Is `price * quantity` evaluated once or each time `total` is referenced?
- Is binding lazy or eager?
- Can `total` shadow a field of the same name?
- Can the binding expression reference outer bindings?
- Are recursive bindings permitted?

For `exists`:

- Is the collection evaluated once or multiple times?
- Does the predicate short-circuit on the first match?
- Is a `null` collection treated as empty, `unknown`, or an error?
- Does the local variable shadow outer names?

These rules belong to semantics and cannot be deduced from syntax alone. Document them in the DSL specification and write tests for each rule.

## 20. Extension Registries and Namespaces

If multiple modules can contribute extensions, the registry needs strict rules:

~~~text
core.equals
core.contains
booking.overlaps
analytics.percentile
~~~

The registry should:

- Use stable, namespaced IDs.
- Reject duplicate IDs rather than silently overwriting.
- Track versions and backend capabilities.
- Validate before compiling queries.
- Be frozen or snapshotted for a given execution session.
- Never alter semantics between parse time and execution time.

If the extension registry changes after an AST is built, the AST could be interpreted differently than at compile time. Attach extension versions or a registry fingerprint to compiled specifications to catch mismatches.

Never dynamically load arbitrary plugins from incoming requests. Plugins execute code in-process and require trusted deployment workflows, signature checks, dependency auditing, versioning, and permission controls.

## 21. Extensions Must Declare Purity, Determinism, and Side Effects

Optimizers can reorder, combine, cache, or prune expressions when metadata allows. Extensions must therefore publish execution properties:

| Property | Meaning |
|---|---|
| Pure | Modifies no external state |
| Deterministic | Identical inputs/context yield identical results |
| Side-effecting | Causes observable effects beyond its return value |
| Context-dependent | Depends on clock, locale, principal, or environment |
| Cacheable | Results can be cached under a defined key and context |
| Parallel-safe | Safe to evaluate concurrently |

A function reading `currentTime` is non-deterministic across time. A function sending email is side-effecting. A function reading tenant context is context-dependent and affects security.

Never mark an extension as pure merely to help the optimizer. False metadata causes the engine to re-evaluate or prune expressions, altering observable behavior. Keep side effects outside condition and query predicates.

## 22. Security and Permission Bounds on Extensions

A DSL may allow end users or tenants to author expressions. Extensions must never receive broader privileges than the language requires:

- Expose only allowlisted fields and functions.
- Disallow reflection, arbitrary class loading, or arbitrary filesystem access.
- Disallow raw SQL fragments from user input.
- Bound AST depth, node count, literal sizes, and function call counts.
- Enforce timeouts or budgets on expensive expressions.
- Restrict functions that can read sensitive data.
- Enforce authorization on the server rather than trusting client-supplied predicates.

If plugins contain untrusted code, running inside the same JVM does not provide a secure sandbox. Use process/container isolation or capability-restricted runtimes with explicit data-exchange protocols.

## 23. Diagnostics Must Pinpoint the Faulty Syntax or Semantics

A solid extension reports actionable diagnostics:

| Error | Diagnostic should report |
|---|---|
| Unrecognized token | Token location and valid operators in context |
| Wrong operand type | Actual type and expected signature |
| Wrong arity | Argument count received vs. required |
| Ambiguous precedence | Hint to add parentheses or clarify grouping |
| Unregistered extension | Missing ID and version |
| Unsupported backend | Backend, node, and available alternatives |
| Scope error | Undeclared or out-of-scope variable |
| Invalid domain value | Field, bounds, and source span |

The AST should carry source spans from lexer/parser so evaluator or renderer errors still trace back to the original DSL position. Dropping source locations leaves users with opaque internal errors in long expressions.

## 24. Backward Compatibility When Adding Operators or Constructs

An extension can break existing programs even without removing old syntax:

- A word that was previously an identifier becomes a keyword.
- A new operator alters how the lexer tokenizes input.
- New precedence changes the AST of existing expressions.
- A new overload renders an existing call ambiguous.
- Null or type-conversion semantics change.
- A formatter prints expressions in new syntax that older parsers cannot read.

Risk-reduction strategies:

1. Prefer contextual keywords over global keywords where appropriate.
2. Add function calls before adding infix syntax.
3. Never alter published precedence without incrementing the language version.
4. Namespace non-core extensions.
5. Preserve legacy semantics for expressions parsed under older versions.
6. Provide migration tools when syntax changes.
7. Run tests against a corpus of real-world expressions before release.

If the DSL persists expressions in databases or sends them across services, store the language version and required extension versions alongside them. Storing bare text without versions risks reinterpreting legacy expressions after upgrades.

## 25. Language Version vs. Extension Version

Distinguish between:

- **Language version:** core grammar and semantics of the DSL.
- **Extension ID:** stable name of the operator/function/construct.
- **Extension version:** contract version of the extension.
- **Backend version/capability:** capabilities of a specific renderer or evaluator.

Example metadata:

~~~json
{
  "languageVersion": "2",
  "extensions": {
    "booking.interval": "1.1"
  },
  "expression": "slot overlaps requestedRange"
}
~~~

During compilation, the engine verifies compatible language and extension versions. If a required extension is absent, fail clearly instead of falling back to a similarly named implementation.

Not every patch release needs a language version bump. However, changing precedence, null semantics, scoping, or observable behavior of published operators generally requires versioning or an explicit migration mechanism.

## 26. Should Plugins Define Custom Precedence?

Dynamic precedence lets plugins register operators with custom priority levels. This is flexible yet makes grammar depend on whichever plugins are currently installed. The same DSL text could parse into different ASTs across environments with different registries.

Options:

- **Fixed precedence table:** new operators must slot into predefined levels; easier to predict and keep compatible.
- **Namespaced function syntax:** plugins add functions without modifying grammar; easiest to extend.
- **Versioned operator table:** each language version freezes its operator and precedence set.
- **Runtime plugin precedence:** maximum flexibility, requiring registry fingerprints, conflict checks, and synchronized tooling.

For DSLs used in long-lived APIs, configurations, or policies, fixed precedence or function syntax is far easier to operate. Use dynamic precedence only when users genuinely need it and full version management is in place.

## 27. Testing Extensions Across Every Layer

Do not test only that the parser accepts the new token. Test the full contract:

1. **Lexer tests:** new tokens do not break legacy identifiers or tokens.
2. **Parser tests:** grammar, precedence, associativity, and parentheses produce the right AST.
3. **AST tests:** nodes retain operands, extension ID, and source spans.
4. **Type tests:** valid types pass; wrong arity/operands are rejected.
5. **Semantic tests:** `null`, empty, boundaries, and invalid ranges follow policy.
6. **Evaluator tests:** outcomes match the reference implementation.
7. **Renderer tests:** generated SQL/target code has valid structure and bound parameters.
8. **Cross-backend tests:** identical expressions yield equivalent outcomes across supported backends.
9. **Optimizer tests:** rewrites preserve semantics.
10. **Compatibility tests:** legacy expression corpora still parse and yield historical outcomes.
11. **Security tests:** non-allowlisted extensions or capability escalations are blocked.
12. **Resource tests:** overly deep or expensive expressions are bounded.

For `overlaps`, test overlapping intervals, disjoint intervals, boundary-touching intervals, empty intervals, `start > end`, and `null` endpoints. If a SQL renderer exists, run integration tests against a real database to confirm semantics match the in-memory evaluator.

## 28. Property-Based and Differential Testing

Property-based testing can generate valid intervals and check algebraic laws:

- `overlaps(A, B)` equals `overlaps(B, A)`.
- `overlaps(A, A)` is true for non-empty intervals.
- Adjacent intervals under the half-open rule do not overlap.
- Results remain unchanged under equivalent parenthesization.

Differential testing compares multiple backends on identical data:

~~~text
Expression
   |
   +--> In-memory evaluator --> Result A
   |
   +--> SQL renderer --------> Database --> Result B

Assert Result A == Result B
~~~

If results diverge, check null semantics, collation, timezones, precision, type coercion, and dialect differences. Never assume SQL and Java share identical semantics just because the source expression looks identical.

## 29. Safe Extension Rollout

A controlled rollout workflow:

1. Write the syntax and semantics specification.
2. Introduce the extension behind an experimental mode or feature flag.
3. Run the compatibility corpus and backend test suites.
4. Emit clear diagnostics when an environment does not yet support the extension.
5. Enable for a pilot user group or a specific language version.
6. Monitor parse failures, unsupported feature errors, and execution failures.
7. Promote to general availability only when all required backends fully support it.
8. Maintain a migration or rollback plan if the extension affects persisted expressions.

If expressions are stored long-term, never enable a new extension in production in a way that causes instances during a rolling deployment to interpret the same string differently. Synchronize language/extension registries or embed versions in each specification.

## 30. Common Design Mistakes

- Adding a token to the lexer without implementing semantics in the evaluator.
- Adding an AST node while forgetting the SQL renderer or optimizer.
- Leaving precedence and associativity undefined.
- Introducing keywords that break legacy identifiers.
- Allowing plugins to override core operators.
- Permitting ambiguous overloads without resolution rules.
- Leaving `null`, missing, empty, and boundary semantics unspecified.
- Marking side-effecting functions as pure or deterministic.
- Letting extensions access arbitrary reflection, SQL, or filesystem APIs.
- Dropping source spans, leaving diagnostics unreadable.
- Changing legacy semantics without incrementing the language version.
- Testing only parse success instead of verifying backend results.
- Using an approximate fallback when a backend does not support an operator.
- Omitting AST depth and execution cost limits.

## 31. Extension Design Checklist

Before shipping a new operator or construct, confirm:

1. Which domain need does the extension solve, and would an existing function suffice?
2. Are syntax, tokens, grammar, and source spans defined?
3. Are precedence, associativity, and overload resolution clear?
4. Does the AST node retain operands, scope, and metadata?
5. How does the type checker validate arity and types?
6. Are `null`, missing, empty, conversion, and boundary semantics consistent?
7. Have the evaluator and all required backends implemented it?
8. Are purity, determinism, side effects, and parallel safety declared?
9. Can the optimizer rewrite this node while preserving results?
10. Does the registry enforce namespaces, versions, and collision policies?
11. Are security capabilities and resource limits enforced?
12. Do diagnostics pinpoint exact locations and causes?
13. Have formatters, editor tooling, docs, and code generators been updated?
14. Do legacy expressions still parse and return identical outcomes?
15. Are cross-backend tests and rollout/rollback plans in place?

DSL extensibility is more than adding a keyword or symbol. A new operator needs a type signature and semantics; a new construct needs grammar, AST nodes, scope rules, and evaluation rules; and both require end-to-end support across parsers, validators, optimizers, and backends. With an explicit contract, stable versioning, strict capability bounds, and differential test suites, a DSL can evolve alongside domain needs while preserving predictability, optimizability, and compatibility for existing expressions.
