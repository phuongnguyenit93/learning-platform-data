# Pre-Execution Type Checking, Constraints, and Semantic Errors

A DSL can parse successfully yet still describe an invalid computation. For example, the expression `total + "abc"` may be syntactically valid if the grammar allows adding two expressions, yet type-invalid if `total` is a monetary amount. Similarly, `customer.age` may exist as a field yet cannot be added to a date; a `between` function may receive the wrong number of arguments; a variable may be referenced out of scope; or a query may request an aggregate in a disallowed position.

Therefore, a DSL needs a pre-execution checking phase. After the parser constructs an AST, the compiler or engine must resolve names, determine types, verify operator/function signatures, apply domain constraints, and confirm the structure is meaningful in context. Only when mandatory checks succeed does the engine build an execution plan or allow execution.

This is how a DSL string becomes a reliable specification. The parser answers "does this structure match the grammar?"; the type checker answers "are the components type-compatible?"; the semantic validator answers "is this expression valid under DSL and business rules?". The three questions are related but do not replace one another.

## 1. From Valid Syntax to Meaningful Expressions

Suppose an order-filtering DSL has these fields:

| Field | Type |
|---|---|
| `status` | `OrderStatus` |
| `total` | `Money<VND>` |
| `createdAt` | `Instant` |
| `customerName` | `String` |
| `lineCount` | `Integer` |

A valid expression:

~~~text
status = PAID AND total > 500000 VND
~~~

A type-invalid expression:

~~~text
createdAt > "yesterday"
~~~

A syntactically valid expression referencing a non-existent field:

~~~text
customer.fullNmae = "Lan"
~~~

An expression that is piece-wise type-valid yet semantically invalid:

~~~text
SUM(total) > 500000
~~~

If the DSL permits aggregates only in `HAVING` or in a projection after `GROUP BY`, using `SUM` in `WHERE` is invalid even though both `SUM` and `total` are numeric.

A complete checking pipeline typically consists of:

~~~text
Source text
    |
    v
Lexer / Parser
    |
    v
AST (syntax tree)
    |
    v
Name resolution
    |
    v
Type checking / inference
    |
    v
Constraint and semantic validation
    |
    v
Planning / optimization
    |
    v
Execution
~~~

Steps may be organized differently across implementations, but responsibility boundaries must stay clear so errors are caught at the right stage.

## 2. Distinguishing Syntax Errors from Semantic Errors

A **syntax error** occurs when the token sequence does not match the grammar:

~~~text
status = AND total > 100
~~~

After the equals sign, the parser expects an expression but encounters `AND`. The parser cannot construct a complete AST for this expression.

A **semantic error** occurs when the structure parses cleanly yet its meaning is invalid:

~~~text
total CONTAINS "abc"
~~~

The parser can recognize `CONTAINS` as a valid operator. However, if `total` has type `Money` and `CONTAINS` only supports `String` or `Collection`, the type checker must reject it.

Common semantic errors include:

- Non-existent field, variable, or function name.
- Field exists but is not permitted in the current context.
- Type-incompatible operands.
- Wrong number of arguments.
- No unique overload found.
- Using an aggregate in a disallowed clause.
- Using a variable outside its lexical scope.
- Violating constraints such as inverted ranges or negative limits.
- Using a function unsupported on the target backend.

Error messages should distinguish the two groups. If the parser reports "unexpected token", the user needs to fix syntax; if the type checker reports "expected Money<VND>, found String", the user needs to fix types or operations.

## 3. The AST Is the Input to Semantic Analysis

Parsers typically produce an AST rather than executing directly. Example:

~~~text
total > 500000 AND status = PAID
~~~

Conceptual AST:

~~~text
And
├── GreaterThan
│   ├── Property("total")
│   └── NumberLiteral(500000)
└── Equal
    ├── Property("status")
    └── EnumLiteral("PAID")
~~~

At this stage, `Property("total")` may still be just a name written in source. The AST does not necessarily know which field it is, what type it has, or whether it may be accessed in the current context.

Subsequent steps attach additional information:

- Symbol resolution links names to field/variable/function definitions.
- Type checking determines the type of each node.
- Semantic validation checks rules that cannot be expressed by types alone.
- Source spans ensure every error points back to its exact position in the original DSL.

Some implementations keep the AST immutable and produce a separate typed AST; others annotate nodes with metadata or maintain parallel symbol/type tables. What matters is not losing structure or source locations across stages.

## 4. Name Resolution and Symbol Tables

Name resolution turns names in the DSL into references to concrete symbols. A symbol can be:

- An entity or record field.
- A local variable declared with `let`.
- A loop variable in `exists` or `map`.
- A function or operator.
- An enum constant.
- A parameter passed by the caller.
- An alias declared in a query.

A symbol table stores definitions visible within a scope. Example:

~~~text
Global scope
  Order.status       : OrderStatus
  Order.total        : Money<VND>
  Order.createdAt    : Instant
  PAID               : OrderStatus

Local scope of EXISTS line
  line.quantity      : Integer
  line.productCode   : String
~~~

Given the expression:

~~~text
EXISTS line IN order.lines WHERE line.quantity > 0
~~~

Inside the `WHERE` part, the name `line` is bound to a local variable with the element type of `order.lines`. Outside the `EXISTS` expression, `line` is no longer valid.

If the same name appears in multiple scopes, the DSL needs clear shadowing rules. Shadowing can be forbidden to reduce confusion, or local variables can be allowed to shadow outer variables as long as resolution rules are consistent.

## 5. Distinguishing Non-Existent Names from Forbidden Names

These two cases differ:

- Unknown field: the schema has no such field.
- Forbidden field: the field exists, but current policy forbids the DSL from accessing it.

For example, an entity has `internalRiskScore`, while the public user-facing DSL only exposes `status`, `total`, and `createdAt`. If a user writes `internalRiskScore > 80`, the engine should report that the field is unavailable in the DSL context or a policy access error.

Do not use full Java reflection to automatically expose every field on an object. That can leak internal fields, lazy relations, secrets, or methods with side effects. Use a schema/metamodel allowlist as the symbol source for the DSL.

## 6. Type Checking Validates the Type of Every Expression

The type checker determines the result type of each AST node and verifies that operands are compatible with the operator.

Example operator signatures:

| Operator | Left operand | Right operand | Result |
|---|---|---|---|
| `AND` | `Boolean` | `Boolean` | `Boolean` |
| `OR` | `Boolean` | `Boolean` | `Boolean` |
| `NOT` | `Boolean` | — | `Boolean` |
| `=` | `T` | compatible `T` | `Boolean` |
| `>` | `Comparable<T>` | compatible `T` | `Boolean` |
| `+` | `Numeric` | compatible `Numeric` | `Numeric` |
| `CONTAINS` | `String` | `String` | `Boolean` |
| `IN` | `T` | `Collection<T>` | `Boolean` |

The table illustrates only a basic type set. A real DSL must specify conversions, generics, nullability, units, and concrete overloads.

Example:

~~~text
total > 500000
~~~

If `total` has type `Money<VND>`, the literal `500000` can be contextually inferred as `Money<VND>` only if the DSL defines such a unit/default-currency rule. Otherwise, write explicitly:

~~~text
total > money(500000, "VND")
~~~

Do not let the engine guess currency units from locale or environment, as the same expression could yield different results.

## 7. Static Typing, Dynamic Typing, and Type Inference

A DSL can take one of three approaches:

**Static typing:** types are determined before execution. Type errors are rejected during the compile/validation phase. For example, `total + "abc"` is disallowed.

**Dynamic typing:** value types are checked when expressions are evaluated. This is more flexible, but some errors surface only at runtime and may depend on specific data.

**Type inference:** authors do not need to annotate types everywhere; the compiler infers them from literals, field schemas, function signatures, and context.

DSL example:

~~~text
let amount = order.total * 2
in amount > money(100000, "VND")
~~~

The type checker can infer that `amount` has type `Money<VND>` if `Money × Integer` is defined to return `Money` with the same currency.

Inference does not mean "guessing any type." When a type cannot be uniquely determined, the engine should require an annotation or report ambiguity.

## 8. Numeric Promotion and Conversions Need Rules

Numeric types often have multiple conversions:

- `Integer` to `Decimal` can be a safe widening conversion.
- `Decimal` to `Integer` can lose the fractional part.
- `Long` to `Integer` can overflow.
- `Money<VND>` should not automatically compare with `Money<USD>`.
- `Duration` should not add directly to `String`.

A DSL should define a conversion matrix:

| Source type | Target type | Policy |
|---|---|---|
| `Integer` | `Decimal` | Allow widening |
| `Integer` | `Long` | Allow widening |
| `Decimal` | `Integer` | Forbid implicit; require explicit cast if needed |
| `Money<VND>` | `Money<VND>` | Allow compatible operations |
| `Money<VND>` | `Money<USD>` | Forbid without explicit exchange rate and conversion time |
| `String` | `Date` | Parse only via explicit function |

Overly broad implicit coercion makes data bugs hard to spot. If a conversion can lose information or depends on locale, timezone, rounding mode, or exchange rate, require an explicit expression and additional checks.

## 9. Function Signatures and Overload Resolution

Functions need typed signatures:

~~~text
contains : String × String -> Boolean
contains : Collection<T> × T -> Boolean
dateAdd  : LocalDate × Period -> LocalDate
round    : Decimal × Integer -> Decimal
~~~

When encountering:

~~~text
contains(tags, "urgent")
~~~

The type checker checks whether `tags` is `Collection<String>` and selects the matching overload.

If two overloads are equally suitable after conversions, the result is ambiguity. Do not pick the first implementation in the registry, because plugin loading order is not a reliable language rule.

Beyond parameter and return types, function metadata can include:

- Minimum/maximum arity.
- Pure vs. side-effecting.
- Deterministic vs. context-dependent.
- Cacheable or not.
- Which backends support it.
- Null policy.
- Cost or input limits.

This metadata affects optimization and execution planning, not just type checking.

## 10. Generic Types and Collection Element Types

A collection must preserve its element type:

~~~text
order.lines : List<OrderLine>
line.quantity : Integer
line.productCode : String
~~~

If the type checker only knows `order.lines` is a `Collection` without knowing its element type, it cannot validate `line.quantity`.

With a generic function:

~~~text
first : List<T> -> Optional<T>
~~~

When calling `first(order.lines)`, type variable `T` is inferred as `OrderLine`; the result is `Optional<OrderLine>`.

The DSL must specify variance if it supports subtyping. Without a clear variance model, passing `Collection<SubType>` to a function expecting `Collection<BaseType>` can cause bugs or unsafe casts.

## 11. Nullability Is Part of the Type System

A field can be nullable or non-null:

~~~text
customer.email : String?
order.total     : Money<VND>
~~~

The `?` notation here illustrates a nullable type. If `email` can be null, the expression:

~~~text
customer.email CONTAINS "@example.com"
~~~

needs explicit semantics:

- Reject at compile time because a null check is required first.
- Return `UNKNOWN` under three-valued logic.
- Use a safe operator or `coalesce`.

Example:

~~~text
customer.email IS NOT NULL
AND customer.email CONTAINS "@example.com"
~~~

Under short-circuit `AND` in a specific evaluator, the second branch may only be evaluated when the first is true. However, SQL optimizers do not guarantee Java-style short-circuit evaluation order; thus a SQL renderer must generate null-safe expressions rather than relying on order.

Optional/missing in a schema is also not synonymous with nullable. A field may be omitted from a payload yet required to be `String` if present; or a field may be required to appear yet allowed to be `null`. The type system and schema need to express these two axes separately.

## 12. Unit Types Prevent Seemingly Valid but Domain-Invalid Operations

Some types share numeric representations yet are not interchangeable:

- `Money<VND>` and `Money<USD>`.
- `Duration` and `Distance`.
- `Celsius` and `Kelvin`.
- `Percentage` and `Decimal` ratio.
- `Quantity` and `UnitPrice`.

Example:

~~~text
shippingDistance + deliveryDuration
~~~

Both operands may be stored as numbers, yet addition makes no sense. If the DSL uses plain `Decimal` for everything, this bug slips through.

Branded types, generic type parameters, or domain types can preserve units. Some DSLs also support unit annotations on the schema. When lowering to a SQL backend, the renderer needs physical types and unit metadata to generate valid operations.

## 13. Constraint Checking Complements Type Checking

Type checking answers whether an expression uses the right kinds of data. Constraint checking verifies additional bounds and relationships:

- `pageSize` must be between 1 and 100.
- `startDate` must precede `endDate`.
- `discount` must not exceed `subtotal`.
- Collection must not contain duplicate elements.
- Interval must have `start` less than `end`.
- Function timeout must not exceed the allowed budget.
- Query must have a tenant scope.

A value of type `Integer` can still be `-5` when `pageSize` requires positive numbers. An `Interval` holding two `Instant` values can still have its endpoints inverted. These are value-domain errors, not type errors.

Constraints can be checked statically if values are literals or derivable; if they depend on runtime data, they must be checked before the corresponding action.

## 14. Checking Literals and Constant Folding

The compiler can evaluate pure expressions consisting only of constants before execution:

~~~text
pageSize = 20 * 5
~~~

If multiplication is pure and free of overflow under DSL semantics, the compiler can fold it to `100`.

If the maximum `pageSize` limit is 100, the expression is valid. If it is:

~~~text
pageSize = 20 * 10
~~~

the compiler can catch that `200` exceeds the constraint before running the query.

Do not constant-fold expressions with side effects or that depend on the clock, randomness, locale, or mutable context. Also preserve exact overflow/precision semantics; never compute using a different numeric type and produce results differing from runtime.

## 15. Cross-Field Constraints and Structural Constraints

Some rules cannot be checked per field in isolation:

~~~text
startDate < endDate
minPrice <= maxPrice
currency == settlementCurrency
discount <= subtotal
~~~

These are cross-field constraints. The semantic validator needs access to resolved symbols and checked types to verify relationships.

Some constraints also depend on structure:

- Aggregates may appear only in `HAVING` or valid projections.
- `ORDER BY` may only reference selected fields in certain dialects/contexts.
- Paginated queries need a deterministic sort order.
- `EXISTS` predicates must return Boolean.
- `let` bindings must not reference themselves if the DSL does not support recursion.
- Variables must not be used out of scope.

These rules are usually better checked on the typed AST rather than by scanning the raw string.

## 16. Context-Dependent Semantic Checking

The same expression may be valid in one context and invalid in another.

Examples:

| Context | Expression | Result |
|---|---|---|
| `WHERE` | `total > 100` | Valid |
| `WHERE` | `SUM(total) > 100` | Invalid if aggregates are forbidden in `WHERE` |
| `HAVING` | `SUM(total) > 100` | Valid after `GROUP BY` |
| `ORDER BY` | `createdAt DESC` | Valid if field is in query scope |
| Scalar expression | `customer.orders` | May be invalid if relation is not exposed |

The semantic validator must know the current clause, query scope, aggregate context, and backend capabilities.

Do not check nodes in isolation only. A well-typed expression can still be placed in an invalid position within the overall structure.

## 17. Static Validation vs. Runtime Validation

Not every constraint can be checked prior to execution. We can divide them:

| Check category | Timing | Examples |
|---|---|---|
| Lexical/syntax | Parse time | Tokens, parentheses, grammar |
| Name resolution | Compile time | Whether fields/functions/variables exist |
| Type checking | Compile time | `Money` cannot be added to `Date` |
| Static constraints | Compile time | Negative literal limit, inverted constant interval |
| Context validation | Compile/planning time | Aggregate in wrong clause, missing backend capability |
| Dynamic input validation | Before execute | Runtime parameter out of range |
| Data-dependent validation | When reading data or in transaction | Inventory, credit limits, current state |
| Execution checks | Runtime | Timeout, cancellation, resource budget |

The goal is to push errors as early as possible while still having sufficient data to validate accurately.

Do not pretend database state can be checked at compile time if that state can change. For instance, "product in stock" is a runtime condition requiring appropriate concurrency control/transactions.

## 18. Distinguishing Compile-Time Constraints from Business Invariants

The DSL can verify:

- `amount` has type `Money<VND>`.
- `quantity` is a positive number per the schema.
- The operator is supported.
- `userFilter` does not access forbidden fields.

However, the DSL cannot rely solely on type checking to guarantee:

- the customer still has credit limit at checkout time.
- inventory has not been claimed by another transaction.
- the user still holds permission to access the resource at execution time.
- the workflow state still allows transitioning to the next step.

These conditions must be verified in the application/domain layer and typically require transactions, locks, optimistic versioning, or suitable concurrency mechanisms.

A valid specification does not guarantee that all runtime data will satisfy business conditions at execution time.

## 19. Typed ASTs Reduce Errors at the Execution Stage

After type checking, the engine can construct a typed AST:

~~~text
GreaterThan<Boolean>
├── Property<Money<VND>>("total")
└── Literal<Money<VND>>(500000 VND)
~~~

In practice, the comparison node returns `Boolean`; both operands share type `Money<VND>`. A typed AST spares the evaluator and renderer from guessing types from field names or literal strings.

An execution plan can retain:

- Resolved nodes.
- Operand and result types.
- Bound parameters or parameter slots.
- Required capabilities.
- Policy/tenant scope.
- Resource budget.
- Source spans for error tracing.

A typed AST does not eliminate runtime errors, but it narrows down structural/type errors that can be caught upfront.

## 20. Simple Type Checker Example

The Java pseudocode below illustrates checking the `AND` operator:

~~~java
Type checkBinary(BinaryExpr expr, TypeEnvironment env) {
    Type left = infer(expr.left(), env);
    Type right = infer(expr.right(), env);

    if (expr.operator() == AND) {
        if (left != BOOLEAN || right != BOOLEAN) {
            throw typeError(
                expr.sourceSpan(),
                "AND requires Boolean operands",
                left,
                right
            );
        }
        return BOOLEAN;
    }

    // Other operators have their own rules.
    return checkOtherOperator(expr, left, right);
}
~~~

This is illustrative pseudocode, not a complete implementation. `TypeEnvironment` provides resolved symbols; `infer` returns the type of child nodes; `typeError` builds a diagnostic with a source span. A production compiler should return structured results instead of throwing exceptions for every user error.

## 21. Checking Function Calls

For a function call:

~~~text
dateAdd(createdAt, 3)
~~~

If the signature is:

~~~text
dateAdd : Instant × Duration -> Instant
~~~

then the second argument has type `Integer` and is invalid. You can require:

~~~text
dateAdd(createdAt, duration("3 days"))
~~~

Or define an overload:

~~~text
dateAdd : Instant × IntegerDays -> Instant
~~~

The type checker must verify that the function exists, arity matches, each argument is compatible, and the return type fits the context. If the function is only supported on one backend, the planning phase must confirm the target backend before execution.

## 22. Error Accumulation vs. Fail-Fast

There are two error-reporting strategies:

**Fail-fast:** stop immediately upon the first error. Suitable when analysis cannot safely continue or an error destroys AST structure.

**Error accumulation:** continue checking independent parts to report multiple errors in one pass. Suitable for forms, configs, and DSLs where users need to fix multiple fields.

DSL example:

~~~text
total CONTAINS "x"
AND unknownField = 1
AND createdAt > "tomorrow"
~~~

The engine can report three independent errors:

1. `CONTAINS` does not support `Money`.
2. `unknownField` does not exist.
3. `createdAt` is `Instant`, but the literal is `String`.

To accumulate safely, the checker needs an internal error type or unknown/error type to avoid generating cascades of follow-on errors. When a node's type cannot be determined, mark it with `Error` type and continue checking other branches.

Do not report spurious dependent errors like "AND requires Boolean" when an operand already failed earlier; diagnostics should prioritize root errors.

## 23. Diagnostics Need Enough Context to Fix Errors

A good diagnostic should include:

- A stable error code.
- Severity: `error`, `warning`, or `info`.
- Source span: line, column, start/end offsets.
- Concise message stating the problem clearly.
- Expected type and actual type when relevant.
- Related symbol/function/operator.
- A fix hint if one can be determined safely.

Example:

~~~text
E-TYPE-014: Operator CONTAINS is not defined for Money<VND>.
  at query.dsl:4:12
  expression: total CONTAINS "500"
  expected: String or Collection<T>
  actual: Money<VND>
  hint: Use a numeric comparison or convert a display value explicitly.
~~~

Messages can be localized by locale, while error codes and structured fields should remain stable for IDEs, API clients, and tests.

Never return just `"invalid expression"`. Also never expose internal stack traces or sensitive schema details to unauthorized users.

## 24. Warnings Differ from Errors

Not every issue needs to block execution:

| Level | Example | Action |
|---|---|---|
| Error | Type mismatch, missing field, unsupported operator | Block execution |
| Warning | Query may scan many rows, conversion loses precision | May allow execution per policy |
| Info | A condition was simplified or a function is deprecated | Inform |

A system can configure certain warnings as errors in production or under strict policies. However, severity levels must be consistent and testable in CI.

Do not use warnings to bypass security errors or core type errors. If tenant scope is missing or a function is disallowed, reject it.

## 25. Backend Capabilities Are Part of Semantic Validation

A DSL may support an `overlaps` function in its in-memory evaluator, while the current database dialect has no direct translation.

When compiling for a SQL backend, the engine must verify:

- Does the operator have a renderer?
- Do data types map to database types?
- Are null semantics equivalent?
- Can the function be pushed down to the database?
- Is an in-memory fallback needed?
- Is the fallback bounded in row count and resources?

Do not let parsing/type-checking succeed only to silently drop unsupported conditions at runtime. The planning phase should report `UnsupportedFeature` before sending a query unless a verified rewrite/fallback exists.

## 26. Checking Security and Capabilities Before Execution

A DSL filter must not be allowed to access arbitrary fields or invoke arbitrary JVM functions. Semantic validation must check:

- Is the field on the context's allowlist?
- Does the caller have permission to use sensitive fields?
- Is the function granted the current capability?
- Does the query include the mandatory tenant predicate?
- Can reflection, files, network, or raw SQL be invoked?
- Does the AST exceed depth/node-count limits?
- Are there functions with prohibited cost or side effects?

Authorization can depend on the principal and runtime data, so distinguish static policy checks from per-resource permission checks at execution time. Successful DSL compilation does not replace authorization.

## 27. Resource Constraints and Query Budgets

A syntactically valid and well-typed expression can still be too expensive:

- A regex can trigger catastrophic backtracking.
- A collection literal can be excessively large.
- Nested `EXISTS` or function recursion can be too deep.
- A query lacking selective predicates can scan the entire table.
- A function can call external services or consume excessive CPU.

The engine should enforce budgets:

- Limits on source size and AST node count.
- Limits on nesting depth.
- Limits on argument counts and collection items.
- Timeouts for compilation and execution.
- Query timeouts or row limits.
- Function allowlists and complexity estimates.
- Prohibiting user DSLs from picking arbitrary classes/methods.

Static complexity checks can estimate cost, but runtime still needs timeouts/cancellation and backend-side limits.

## 28. Execution Gate: Do Not Run When Compile Errors Exist

A compiler API might return:

~~~java
CompilationResult result = compiler.compile(source, schema, context);

if (!result.hasErrors()) {
    ExecutionPlan plan = planner.create(result.typedAst(), backend);
    return executor.execute(plan, parameters);
}

return validationResponse(result.diagnostics());
~~~

This is an illustrative model. The principle is that compilation/validation must yield an explicit result; execution accepts only a typed AST or validated plan. Do not let the executor re-parse source on its own and ignore prior diagnostics.

If parameters exist only at runtime, bind and validate them before sending the query. If conditions depend on database state, check them within an appropriate transaction or synchronization mechanism.

## 29. Revalidation When Context or Schema Changes

A DSL expression may be compiled today and executed later. In the meantime:

- A schema field may change type.
- A function registry may change version.
- Backend capabilities may change.
- Caller permissions may be revoked.
- The language version may be upgraded.

Do not reuse an old compiled plan indefinitely if these dependencies can change. Attach the schema version, language version, extension registry fingerprint, and backend version to the compiled artifact. On mismatch, the engine must recompile or reject with a clear error.

Sensitive authorization should be verified against the principal and resource at execution time, not merely cached from compile time.

## 30. Testing the Type Checker and Semantic Validator

A test suite should cover:

| Group | Test cases |
|---|---|
| Name resolution | Existing fields, typos, aliases, scopes, shadowing |
| Operator typing | Valid types, invalid types, nullable operands |
| Function typing | Arity, overloads, ambiguity, return types |
| Numeric/unit | Widening, overflow, precision, currency mismatch |
| Constraints | Min/max, ranges, cross-field, cardinality |
| Context | Aggregates in `WHERE`/`HAVING`, sort scope, `EXISTS` |
| Nullability | Missing, null, optional, `UNKNOWN` |
| Backend | Missing capability, dialect mismatch, fallback |
| Security | Fields/functions outside allowlist, tenant scope |
| Diagnostics | Error codes, source spans, expected/actual |
| Recovery | Multiple independent errors, no cascade noise |
| Execution gate | Compile errors produce no side effects or dispatched queries |

Unit tests check individual rules; integration tests confirm compiler and backend cooperate properly; property-based tests can generate many type and expression combinations to find edge cases.

## 31. Common Design Mistakes

- Treating successful parsing as meaning the expression is valid.
- Checking types only at runtime when they could be caught earlier.
- Using reflection to expose all fields.
- Failing to distinguish unknown fields from forbidden fields.
- Allowing implicit conversions that lose precision or change units.
- Ignoring nullability and missing semantics.
- Checking individual nodes while ignoring clause context.
- Allowing aggregates in invalid positions.
- Using internal exceptions instead of structured diagnostics for user errors.
- Stopping at the first error when independent errors can be accumulated.
- Emitting cascading errors from a node already typed as `Error`.
- Allowing execution even when the backend lacks an operator implementation.
- Neglecting resource budgets and capability checks.
- Caching typed plans without tracking schema/registry versions.
- Letting execution start before compile errors are resolved.

## 32. Pre-Execution Checklist for a DSL Expression

Before creating an execution plan or invoking a backend, verify:

1. Has the source parsed into a valid AST?
2. Have all field, variable, alias, and function names been resolved?
3. Are scopes and shadowing valid?
4. Do operators/functions have valid arity and operand types?
5. Are conversions safe and documented?
6. Are nullability, missing, and unit semantics clear?
7. Have literal, range, and cross-field constraints been checked?
8. Is the expression in a valid context such as `WHERE`, `HAVING`, projection, or `ORDER BY`?
9. Does the backend accurately support every node?
10. Are fields/functions within capability and authorization policies?
11. Is the AST within resource budgets?
12. Do diagnostics carry source spans and stable error codes?
13. Does the compiled artifact match current schema/language/extension versions?
14. Have runtime parameters been bound and validated?
15. Are data-dependent conditions checked within an appropriate transaction?

Pre-execution type checking, constraints, and semantic error detection transform a DSL from a syntactic string into a trustworthy specification. The parser validates structure; name resolution identifies symbols; the type checker verifies operands and results; the semantic validator checks context, domain constraints, capabilities, and policies; and the planner prepares execution. When these stages are separated with clear diagnostics, the engine can reject invalid expressions before causing side effects while retaining necessary runtime checks for data and state known only at run time.
