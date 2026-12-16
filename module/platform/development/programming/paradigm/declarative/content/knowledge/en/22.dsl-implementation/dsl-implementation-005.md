# Normalizing Specifications into an Intermediate Representation

In **Declarative Programming**, users describe the desired result, condition, or state. A DSL (Domain-Specific Language) provides syntax suited to the business domain for authoring those descriptions. However, the syntax written by humans is often not the best form for validation, optimization, or execution.

For example, the following two expressions may describe the same set of customers:

~~~text
customer.active AND customer.country = "VN"
customer.country == "VN" && customer.active == true
~~~

They use different symbols yet can carry the same meaning if the DSL defines `AND` and `&&` as aliases, `=` and `==` as aliases, and a standalone Boolean field as equivalent to that field being `TRUE`. If every backend had to understand every syntactic variant directly, analysis and execution logic would be duplicated. The solution is to lower specifications into an **Intermediate Representation (IR)** with explicit structure, data types, and semantics.

An IR establishes a boundary between the source language and the execution engine. The parser handles syntax; the semantic analyzer checks names and types; normalization passes transform the expression tree while preserving meaning; and backend lowering translates the IR to SQL, Java predicates, a rule engine, or another execution target.

## 1. Why Do We Need an Intermediate Representation?

A DSL often offers multiple ways to write the same intent. It can also evolve over time: adding operators, data types, domain functions, or new backends. Coupling the parser directly to each backend causes every change to ripple across many components.

An IR solves these problems:

- **Decoupling syntax from semantics:** operator names or notation can change while core meaning remains stable.
- **Pre-execution checking:** catch non-existent fields, incompatible types, disallowed functions, or domain-invalid expressions.
- **Normalize once:** all backends receive the same validated model.
- **Controlled optimization:** eliminate redundant conditions, merge expressions, and precompute constants when transformations preserve semantics.
- **Multi-backend support:** one specification can translate into SQL, a Java predicate, or another execution plan.
- **Easier testing:** test the parser, type checker, normalization, and backends independently.
- **Observability and explainability:** retain node provenance to report errors at DSL source locations.

Do not view an IR as merely a DTO holding an expression string. A useful IR explicitly represents nodes, data types, operators, nullability, field references, and the semantic rules backends need to know.

## 2. Pipeline from DSL to Execution

A typical pipeline consists of these stages:

~~~mermaid
flowchart TD
    A[DSL source text] --> B[Lexer and parser]
    B --> C[Source AST]
    C --> D[Name and type resolution]
    D --> E[Typed IR]
    E --> F[Normalization passes]
    F --> G[Canonical IR]
    G --> H[Semantic validation and limits]
    H --> I[Backend lowering]
    I --> J[SQL / Java predicate / Rule engine]
    J --> K[Execute and observe]
~~~

Each stage has a distinct responsibility:

| Stage | Input | Output | Question to answer |
|---|---|---|---|
| Lexing/parsing | DSL string | Syntax AST | Does the statement follow the grammar? |
| Name resolution | AST and schema | Resolved references | Which field is `customer.country`? |
| Type checking | Resolved AST | Typed AST/IR | Is comparing both sides valid? |
| Lowering to core IR | Typed AST | Core nodes | Which canonical node set can represent this? |
| Normalization | Typed IR | Normalized IR | Can it be simplified without changing meaning? |
| Validation | Normalized IR | Accepted IR | Does it exceed limits or use forbidden features? |
| Backend lowering | Canonical IR | SQL/bytecode/plan | Does the backend support these semantics? |
| Execution | Plan and data | Result | Does execution run accurately and observably? |

Not every system needs separate services or modules. For a small DSL, the stages can reside in a single library. What matters is keeping responsibility boundaries clear rather than mixing syntax, type checking, optimization, and execution in the same function.

## 3. From Source Syntax to AST

Suppose a DSL lets users describe customer conditions:

~~~text
customer.active AND
(
    customer.country = "VN"
    OR customer.tier IN ["GOLD", "PLATINUM"]
)
~~~

The parser constructs a syntax tree (Abstract Syntax Tree - AST). The tree reflects expression structure without necessarily keeping every formatting detail such as spaces or redundant parentheses:

~~~text
And
├── Field(customer.active)
└── Or
    ├── Equal
    │   ├── Field(customer.country)
    │   └── String("VN")
    └── In
        ├── Field(customer.tier)
        └── List("GOLD", "PLATINUM")
~~~

The AST can also retain source locations (source spans) for error reporting:

~~~java
record SourceSpan(
    int startOffset,
    int endOffset,
    int line,
    int column
) {}
~~~

An AST node can hold the span of the entire expression or individual spans for tokens. When the semantic analyzer detects a non-existent field, the system can pinpoint the exact field name and location in the DSL.

### The AST Is Not the Final IR

The AST primarily answers "which syntactic structure did the author write?". It may still contain:

- Unresolved field names as strings.
- Unchecked function names.
- Untyped literals.
- Syntactic shorthands like `BETWEEN`, `NOT IN`, or operator aliases.
- Parenthesis groupings and parser-only nodes.

The backend should not have to resolve these details itself. The AST is the input to semantic analysis and lowering.

## 4. Name Resolution and Type Checking

After parsing, the system must determine which entity each name in the DSL references. For instance, `customer.country` must be looked up in the schema or domain model:

| Name in DSL | Resolved information |
|---|---|
| `customer.active` | Field ID `customer.active`, type `Boolean`, non-nullable |
| `customer.country` | Field ID `customer.country`, type `String`, nullable |
| `customer.tier` | Field ID `customer.tier`, type `Enum`, nullable |
| `"VN"` | `String` literal |
| `3` | `Integer` literal or numeric type per DSL rules |

Name resolution avoids relying on raw field strings in the backend. The IR can use a stable field ID or a symbol bound to the schema.

### Type Checking

The semantic analyzer verifies expressions are valid with respect to data types:

- `Boolean` fields can be used with `AND`/`OR`.
- `String` fields can be compared with `String` literals.
- `Date` fields should not be compared with arbitrary strings unless an explicit parsing rule exists.
- `Enum` fields accept only values from the defined enum domain.
- `IN` requires collection elements to be compatible with the left-hand side's type.
- Functions must have known signatures, return types, and null policies.

Valid examples:

~~~text
customer.country = "VN"
customer.orderCount >= 3
customer.createdAt >= date("2026-01-01")
~~~

Examples to reject if the DSL defines no type conversions:

~~~text
customer.orderCount = "three"
customer.createdAt > "next Monday"
customer.active CONTAINS "yes"
~~~

Do not coerce every value to `String` to avoid type errors. Implicit coercion can alter meaning, break backends, or prevent queries from using indexes. If conversion is needed, represent an explicit cast in the IR and specify conversion rules, precision, and failure behavior.

### Typed IR

After resolving names and types, nodes can carry enough information that the backend never needs to guess:

~~~java
enum DataType {
    BOOLEAN, INTEGER, DECIMAL, STRING, DATE, TIMESTAMP, ENUM
}

record FieldRef(
    String fieldId,
    DataType type,
    boolean nullable
) {}

record TypedLiteral(
    Object value,
    DataType type
) {}
~~~

In a production implementation, `Object value` should be replaced by a typed literal model or immutable value objects for safer serialization and type checking. For example, `Decimal` must preserve precision/scale, `Timestamp` must specify timezone semantics, and `Enum` must carry domain identifiers.

## 5. Designing the Core IR Node Set

An IR should have fewer nodes than the DSL syntax. Multiple notations can lower to the same core node.

Java 17 model example:

~~~java
sealed interface Expr
    permits PredicateExpr, ValueExpr {}

sealed interface PredicateExpr extends Expr
    permits And, Or, Not, Compare, IsNull, InSet, TruthLiteral {}

sealed interface ValueExpr extends Expr
    permits FieldValue, LiteralValue, CastValue {}

record And(List<PredicateExpr> terms) implements PredicateExpr {}
record Or(List<PredicateExpr> terms) implements PredicateExpr {}
record Not(PredicateExpr term) implements PredicateExpr {}

record Compare(
    CompareOp operator,
    ValueExpr left,
    ValueExpr right
) implements PredicateExpr {}

record IsNull(ValueExpr value, boolean negated)
    implements PredicateExpr {}

record InSet(
    ValueExpr value,
    List<LiteralValue> values,
    boolean negated
) implements PredicateExpr {}

record TruthLiteral(Truth value) implements PredicateExpr {}

record FieldValue(FieldRef field) implements ValueExpr {}
record LiteralValue(TypedLiteral literal) implements ValueExpr {}
record CastValue(ValueExpr value, DataType targetType)
    implements ValueExpr {}

enum CompareOp { EQ, NE, LT, LE, GT, GE }
enum Truth { TRUE, FALSE, UNKNOWN }
~~~

This is an illustrative model. In a real system, add validation for node lists, nullability, source metadata, function calls, parameters, and schema versions.

Key design decisions:

- Separate predicates from value expressions: `customer.country` is a value, while `customer.country = "VN"` is a predicate.
- Use enums for operators instead of storing arbitrary strings.
- Store data types and nullability on field references.
- Represent `IS NULL` explicitly rather than turning it into `= null`.
- Represent `IN` with clear semantics for empty lists and `null` elements.
- Keep nodes immutable so multiple passes can safely read and construct new trees.

### The IR Should Not Depend on a Single Backend's Syntax

Do not embed SQL strings such as `customer.country = ?` directly inside IR nodes. If the IR contains SQL, it is no longer a neutral boundary between the DSL and backends. Store expression structure, field IDs, types, and operators; let each backend generate placeholders, quote identifiers, and bind parameters.

## 6. Normalization Differs from Parsing and Type Checking

**Normalization** transforms valid expressions into a more consistent form. It does not turn a type-invalid expression into a valid one, nor does it replace permission checks.

For example, consider these expressions:

~~~text
(A AND B) AND TRUE
A AND (B AND TRUE)
TRUE AND B AND A
~~~

In pure Boolean logic, they can be normalized into the same structure:

~~~text
AND(A, B)
~~~

Normalization helps:

- Check whether two specifications are structurally equivalent.
- Produce stable cache keys.
- Avoid redundant work in backends.
- Simplify testing transformation rules.
- Reduce the number of expression shapes the optimizer must handle.

Normalization must preserve the DSL's defined semantics. If the DSL has semantics different from SQL, you cannot arbitrarily apply SQL-based rules or vice versa.

## 7. Common Normalization Transformations

Passes should be small, named, and have clear preconditions. Do not build a monolithic `normalize()` function containing dozens of rules that cannot be tested individually.

### 7.1. Lowering Aliases to Canonical Operators

A DSL may accept multiple notations:

~~~text
customer.active == true
customer.active = TRUE
~~~

If the grammar specifies `==` and `=` are synonymous, the parser or lowering can normalize both to `Compare(EQ, ...)`. Boolean literals should become Boolean-typed nodes rather than `"true"` strings.

Canonical operator names must be defined in the DSL contract. Never treat two operators as identical merely because their symbols look similar.

### 7.2. Flattening Associative Nodes

`AND` and `OR` are associative in Boolean logic and in SQL three-valued logic. Trees can be flattened:

~~~text
AND(A, AND(B, C))
       ↓
AND(A, B, C)

OR(A, OR(B, C))
       ↓
OR(A, B, C)
~~~

List nodes reduce tree depth and simplify downstream passes. If a list has a single element, replace the `AND`/`OR` node with that element; if empty, use the operation's identity element. These algebraic transformations assume pure predicates with no observable side effects; if the DSL allows effectful functions, preserve the published evaluation semantics and restrict passes accordingly.

### 7.3. Eliminating Identities

In Boolean predicates:

- `AND(A, TRUE)` simplifies to `A`.
- `OR(A, FALSE)` simplifies to `A`.

If an `AND` node has multiple children, remove all `TRUE` elements; if an `OR` has multiple children, remove all `FALSE` elements.

### 7.4. Reducing Absorbing Elements

In Boolean logic:

- `AND(A, FALSE)` is always `FALSE`.
- `OR(A, TRUE)` is always `TRUE`.

In SQL three-valued logic, both absorbing rules still hold: `FALSE AND UNKNOWN` is `FALSE`; `TRUE OR UNKNOWN` is `TRUE`. However, constant folding must strictly follow the truth table declared by the IR.

### 7.5. Eliminating Double Negation

~~~text
NOT(NOT(A)) -> A
~~~

This rule holds in both Boolean and three-valued logic because double negation returns the original value. When specialized negated nodes exist such as `IS NOT NULL`, lower them to dedicated nodes so backends emit clean SQL.

### 7.6. Folding Literals and Constants

Expressions containing only literals can be precomputed:

~~~text
3 >= 2       -> TRUE
"VN" = "VN"  -> TRUE
NOT(FALSE)   -> TRUE
~~~

Fold only when types and semantics are fixed. For `Decimal`, never use imprecise floating-point arithmetic if the business domain requires exact decimals. For dates/times, never fold expressions depending on the current timezone if no timezone is fixed.

### 7.7. Normalizing Comparison Orientation

Literals can be moved to the right-hand side by flipping the operator:

~~~text
3 < customer.orderCount
        ↓
customer.orderCount > 3
~~~

The mapping must be exact:

| Original expression | Canonical form |
|---|---|
| `3 < x` | `x > 3` |
| `3 <= x` | `x >= 3` |
| `3 > x` | `x < 3` |
| `3 >= x` | `x <= 3` |
| `3 = x` | `x = 3` |

Do not flip comparisons if the operation has asymmetric semantics such as collation, asymmetric types, or non-commutative conversions.

### 7.8. Deduplicating Identical Terms

For pure, deterministic predicates, duplicate terms can be removed:

~~~text
AND(A, A, B) -> AND(A, B)
OR(A, A, B)  -> OR(A, B)
~~~

Do this only when the nodes share identical semantics, types, collation, null handling, and parameter bindings. Two fields with the same display name belonging to different tenants, schemas, or data sources are not the same node.

## 8. Ordering Nodes and Canonical Representation

A normalized IR may still have multiple child orderings:

~~~text
AND(country = "VN", active = TRUE)
AND(active = TRUE, country = "VN")
~~~

Because `AND` is commutative, a **canonical form** can give both expressions a stable serialization, for example by sorting by node type, field ID, operator, and normalized literal representation.

A canonical form is useful for:

- Hash/cache keys.
- Detecting duplicate specifications.
- Snapshot comparisons in tests.
- Storing audits and diffs across specification versions.
- Reusing compiled plans.

However, you do not always want to reorder execution order for every node. Canonicalize order only when expressions are pure, deterministic, and the operation is genuinely commutative. If the DSL allows impure functions, nondeterminism, or observable evaluation cost/limits, reordering can change behavior or errors.

A safe design can keep both:

- `executionTerms`: node order preserved per evaluation policy.
- `canonicalKey`: stably sorted form for comparison and caching.

Do not treat the sorted serialization order as a promise that the database will evaluate conditions in that order. The SQL optimizer is free to pick its execution plan; applications must not rely on SQL short-circuiting to guard potentially failing expressions.

## 9. Distinguishing No-Filter from Predicate `TRUE`

A common pitfall is "no filter." It is not always identical to an always-true predicate.

For instance, a query builder may receive an optional filter:

~~~text
countryFilter = absent
~~~

This means no country condition is added to the query. Meanwhile:

~~~text
country = "VN" OR TRUE
~~~

is a tautological logical expression. Replacing no-filter with `TRUE` and feeding it into an `OR` can drop every restriction in the query.

Represent absence at a separate input/query-specification layer:

~~~java
sealed interface FilterInput
    permits NoFilter, PresentFilter {}

record NoFilter() implements FilterInput {}

record PresentFilter(PredicateExpr predicate)
    implements FilterInput {}
~~~

When combining an optional filter group with `AND`, keep only `PresentFilter`s and fold with the `TRUE` identity. When building a choice group with `OR`, fold with the `FALSE` identity if the contract says an empty choice set matches nothing. If an empty optional `OR` group means "omit the entire group," remove the group from the query specification rather than building an empty `OR`. `NoFilter` is not an arbitrary predicate node to combine with every operator.

For authorization, an empty allowed-resource list must become `FALSE`/deny or an error per contract. Never convert it to `NoFilter`, as doing so could unintentionally widen access.

## 10. `NULL` and Three-Valued Logic Must Be Preserved in the IR

SQL uses three-valued logic: `TRUE`, `FALSE`, and `UNKNOWN`. Comparisons with `NULL` typically yield `UNKNOWN`:

~~~sql
NULL = 'VN'       -- UNKNOWN
NULL <> 'VN'      -- UNKNOWN
NOT (NULL = 'VN') -- UNKNOWN
~~~

If the IR uses only two-valued Booleans while a backend generates SQL, constant folding can go wrong. For example, in two-valued Booleans, `A OR NOT A` is always `TRUE`. If `A` is `UNKNOWN` in SQL, `A OR NOT A` remains `UNKNOWN`.

There are two design paths:

1. **IR with SQL three-valued semantics:** represent `TRUE`/`FALSE`/`UNKNOWN` and use the SQL truth table when folding.
2. **DSL with two-valued Boolean semantics:** explicitly define how `NULL` is handled, e.g., every nullable comparison lowers to a two-valued predicate with explicit null rules.

Never let semantics change implicitly across backends. If the same DSL runs on Java predicates and SQL, both backends must produce matching results per contract or explicitly declare incompatible semantics.

### Example `AND`/`OR` Truth Table

| A | B | A AND B | A OR B |
|---|---|---|---|
| `TRUE` | `TRUE` | `TRUE` | `TRUE` |
| `TRUE` | `FALSE` | `FALSE` | `TRUE` |
| `TRUE` | `UNKNOWN` | `UNKNOWN` | `TRUE` |
| `FALSE` | `TRUE` | `FALSE` | `TRUE` |
| `FALSE` | `FALSE` | `FALSE` | `FALSE` |
| `FALSE` | `UNKNOWN` | `FALSE` | `UNKNOWN` |
| `UNKNOWN` | `TRUE` | `UNKNOWN` | `TRUE` |
| `UNKNOWN` | `FALSE` | `FALSE` | `UNKNOWN` |
| `UNKNOWN` | `UNKNOWN` | `UNKNOWN` | `UNKNOWN` |

`NOT UNKNOWN = UNKNOWN`. These tables are the basis for testing constant-folding passes and expression transformations.

### `IS NULL` Is Not `= NULL`

The IR should have an `IsNull(value, negated)` node to represent null checks. When lowering to SQL:

- `IsNull(x, false)` becomes `x IS NULL`.
- `IsNull(x, true)` becomes `x IS NOT NULL`.

Never lower `x IS NULL` to `x = NULL`, because the latter yields `UNKNOWN` in SQL.

### `IN` with Empty Sets and `NULL` Elements

`x IN []` can normalize to `FALSE` under empty-set semantics. `x NOT IN []` can become `TRUE`. However, if the set contains a `NULL` element, SQL may return `UNKNOWN` for unmatched values. The IR must preserve `null` membership in the set or reject it per contract; never silently strip `null` elements.

In particular, if an empty list means "granted no permissions," the result is `FALSE`. If an absent optional filter means "add no predicate," it must be removed from the query specification before creating an `IN` node.

## 11. Literal Normalization and Type Rules

A canonical representation needs stable literal representations:

| Type | What must be fixed |
|---|---|
| `Integer` | Value range and overflow |
| `Decimal` | Precision, scale, rounding mode |
| `String` | Unicode normalization, case sensitivity, collation |
| `Date` | Calendar and format |
| `Timestamp` | Timezone, instant vs. local date-time |
| `Enum` | Stable symbol, independent of display label |
| `Boolean` | Two-valued only vs. nullable/`UNKNOWN` |

For example, `1`, `1.0`, and `1.00` may share the same numeric value yet differ in precision/scale. If the business domain treats them as equivalent, the canonicalizer should convert them to the canonical form for the target type. If precision is meaningful, do not erase the difference.

For `String`, do not automatically lowercase or trim unless the DSL specifies it. `"VN"` and `"vn"` may differ under collation. With Unicode, two visually identical strings can have different encodings; if normalization is needed, the rule must be part of the DSL contract.

For dates/times, a date literal like `2026-01-01` differs from a timestamp `2026-01-01T00:00:00Z`. Never attach the host machine's local timezone unless a default timezone is explicitly published.

## 12. Checking Backend Capabilities Before Lowering

Not every backend supports the same set of nodes. For example:

- SQL can support comparisons, `IN`, `LIKE`, `IS NULL`, and certain functions.
- Java predicates can execute Java code, though performance must be considered for large datasets.
- Rule engines can support forward chaining or pattern matching that SQL lacks.
- A policy backend may restrict functions and operators for safety.

Before lowering, a backend capability checker must confirm:

- Are the nodes and operators supported?
- Can data types map accurately?
- Are null semantics compatible?
- Are functions allowed and implemented?
- Are limits on parameter count, tree depth, and `IN` size respected?
- Is query splitting or an alternative strategy needed?

If a backend cannot preserve semantics, reject with a clear source location and reason. Never silently drop an unsupported condition or replace it with an approximate expression.

## 13. Lowering IR to Backends

Once the IR is validated and normalized, the backend converts each node into an executable form.

### SQL Backend

IR example:

~~~text
AND(
  EQ(Field(customer.country: STRING), Param(0: STRING)),
  EQ(Field(customer.active: BOOLEAN), TRUE)
)
~~~

Can lower to:

~~~sql
WHERE customer.country = ?
  AND customer.active = ?
~~~

Values are passed via parameter binding. Field identifiers must come from the resolved schema and be dialect-quoted if needed. Never concatenate user-entered field names or literals directly into SQL.

The backend is responsible for:

- Generating dialect-appropriate placeholders.
- Binding parameters with the right types.
- Quoting allowlisted identifiers.
- Mapping `Boolean`, `Decimal`, timestamps, and enums accurately.
- Inserting parentheses to preserve precedence.
- Handling large `IN` clauses within database limits.
- Building execution plans or query metadata if required.

### Java Predicate Backend

A `Compare` node can compile to a lambda or predicate object. If the IR preserves three-valued semantics, the Java evaluator should return `Truth` (`TRUE`/`FALSE`/`UNKNOWN`) and keep only `TRUE` records at the filter boundary. If the DSL defines two-valued Boolean semantics, the evaluator can return `boolean` after applying the published null policy. The backend must fix this rule to avoid diverging unexpectedly from SQL. For large datasets, do not pull all records into the JVM just to evaluate a predicate if the database can filter efficiently.

### Rule Engine Backend

The IR can translate into rule facts, conditions, or patterns. If the rule engine has its own semantics for conflict resolution, agendas, or forward chaining, define an equivalent mapping. A simple filter predicate is not automatically equivalent to a rule that can assert new facts or trigger actions.

## 14. Keeping a Source Map and Explaining Results

Normalization can delete, merge, or synthesize nodes. If only the canonical IR is kept, the system may lose track of where transformed nodes came from in the original DSL.

One approach is storing source metadata outside the nodes:

~~~java
record NodeId(long value) {}

record SourceMap(
    Map<NodeId, List<SourceSpan>> origins
) {}
~~~

For example, `AND(A, TRUE)` simplifies to `A`; node `A` retains its own source span, while diagnostic metadata can note that `TRUE` also participated in the normalized expression. When multiple nodes merge, a single IR node can link to multiple source spans.

Source maps are useful when:

- The backend reports an unsupported field or operator.
- A query plan exceeds limits.
- An expression was eliminated during normalization.
- Users want to see "why this record matched."
- Auditing requires tracing back to the original specification.

Do not include source spans in canonical cache keys if formatting positions do not affect semantics. Two identical expressions on different lines can share a plan while diagnostics retain their separate origins.

## 15. Post-Normalization Validation

A type-valid IR can still be unsafe or too expensive. Before lowering, verify:

- Maximum tree depth and node count.
- `IN` set size.
- Function call count and estimated cost.
- Fields permitted in the current context.
- Operators within the allowlist.
- Whether functions are deterministic/pure.
- Mandatory tenant scopes or authorization predicates.
- Compatibility of data types and schema version.

Validation must run after passes that can construct new structures. A buggy normalization pass could create invalid nodes even when the input AST was valid.

### Resource Limits

User-supplied DSLs can produce very deep expressions or huge literal sets. The system should enforce limits:

| Resource | Example limits to define |
|---|---|
| DSL length | Maximum character count |
| AST/IR nodes | Maximum node count |
| Nesting depth | Maximum parentheses and nested node depth |
| `IN` values | Maximum element count |
| Function calls | Call budget and permitted function list |
| Compilation time | Analysis and lowering deadline |
| Query complexity | Maximum joins, subqueries, or patterns |

Exact numbers depend on the system and database. What matters is checking limits early, returning understandable errors, and preventing process resource exhaustion.

## 16. Canonical IR, Hashing, and Caching

When equivalent specifications normalize to the same form, the system can compute a hash from canonical serialization:

~~~text
canonical bytes
    -> stable hash
    -> cache lookup
    -> compiled plan
~~~

For a stable hash:

- Use stable node types and operator IDs.
- Use field IDs instead of display labels.
- Serialize literals in canonical types and formats.
- Sort children of commutative operations when permitted.
- Specify `null`, `Decimal`, `Timestamp`, and `Enum` encodings unambiguously.
- Include IR version and schema version in cache identity.

Cache keys may also require backend dialect/version, collation, timezone policy, and capabilities affecting semantics. If a query depends on tenant, role, or authorization scope, ensure the cache never reuses plans/results across contexts in a way that leaks data.

Distinguish:

- **Plan cache:** stores compiled structure, possibly with parameterized literals.
- **Result cache:** stores result data, requiring parameters and relevant security context.

An identical canonical hash does not by itself prove two requests may share results. Cache correctness always depends on all semantic factors.

## 17. Pass Ordering and Repeatability

Normalization passes should have a deterministic order and be as close to idempotent as possible:

~~~text
Resolve names
    -> Type check
    -> Lower aliases to core operators
    -> Insert explicit casts
    -> Flatten AND/OR
    -> Fold constants
    -> Remove identity/absorbing nodes
    -> Simplify NOT and comparisons
    -> Deduplicate safe pure terms
    -> Build canonical key
    -> Validate backend capabilities
~~~

For instance, types must be resolved before constant-folding addition or literal comparisons. Null semantics must be known before simplifying `IN`, `NOT IN`, or negations. Purity/determinism must be known before reordering or deduplicating.

A good pass should:

- Have clear inputs and outputs.
- Never mutate input trees if the IR is shared.
- Have unit tests for each rule.
- Record changes for debugging when needed.
- Never depend on hidden state or the current clock.
- Be repeatable without altering results once normal form is reached.

If a pass changes structure on every run, cache keys and snapshot tests become unstable. Define explicit precedence and canonical criteria.

## 18. Testing Normalization

Do not just test one sample input and compare output strings. Test the properties of transformations.

### Rule-Specific Tests

~~~java
@Test
void removesTrueFromAnd() {
    PredicateExpr input = and(active(), truth(Truth.TRUE));

    PredicateExpr normalized = normalize(input);

    assertEquals(active(), normalized);
}

@Test
void emptyAndUsesTrueIdentity() {
    PredicateExpr normalized = normalize(new And(List.of()));

    assertEquals(truth(Truth.TRUE), normalized);
}

@Test
void emptyOrUsesFalseIdentity() {
    PredicateExpr normalized = normalize(new Or(List.of()));

    assertEquals(truth(Truth.FALSE), normalized);
}
~~~

These are illustrative tests assuming `and`, `active`, and `truth` construct immutable IR nodes. Real tests should compare typed IR structures rather than implementation-dependent `toString()`.

### Property-Based Testing

Generate many expression trees and verify:

- Running normalization twice yields the same result: `N(N(x)) = N(x)`.
- Post-normalization nodes still satisfy type invariants.
- Evaluating the tree before and after normalization yields identical results across generated datasets.
- Canonical serialization is stable for semantically identical expressions.
- Flattening does not change results.
- Removing identities does not change results.

If the IR uses SQL three-valued logic, generators must emit `NULL` as well, and the reference evaluator must use `TRUE`/`FALSE`/`UNKNOWN`, not merely two-valued Booleans.

### Differential Testing Across Backends

With a small dataset, run the same canonical IR through a reference evaluator and the SQL backend, then compare results per contract:

1. Generate valid IR.
2. Create data with typical values, `null`, numeric boundaries, and enums.
3. Evaluate with the reference evaluator.
4. Lower to parameterized SQL and execute against a test database.
5. Compare returned ID sets.

This testing catches discrepancies in `NULL`, collation, timezone, decimals, and empty `IN` sets between the evaluator and the database. Where backend semantics have permitted differences, tests should explicitly document the incompatible region rather than forcing results to match.

## 19. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Backends parsing DSL themselves | Duplicated, inconsistent syntax logic | Parse once into AST/IR |
| Using SQL strings as IR | Locks system to one backend; hard to type-check | Use structured nodes |
| Normalizing before type resolution | Incorrect constant folding or conversions | Resolve and type-check first |
| Coercing everything to `String` | Loses precision and semantics | Preserve explicit types |
| Treating `NULL` as `FALSE` | Wrong SQL results | Use three-valued logic or explicit null policy |
| Treating `absent` as `TRUE` everywhere | `OR` can become match-all | Represent no-filter outside predicates |
| Silently dropping `null` elements in `IN` | Changes semantics | Reject or preserve `null` per contract |
| Reordering all nodes | Alters behavior of impure functions | Reorder only pure/deterministic expressions |
| Deduplicating by display string | Merges different fields or types | Compare typed nodes and field identities |
| Omitting a source map | Hard to explain post-normalization errors | Track node origins across passes |
| Caching solely by DSL string | Risks stale schema, dialect, or permissions | Key caches by canonical IR and required context |
| Backends ignoring unsupported nodes | Returns wrong results silently | Check capabilities and reject clearly |
| No depth/size limits | CPU or memory exhaustion | Enforce limits before compile and execute |

## 20. End-to-End Example: From DSL to SQL

Suppose a user writes:

~~~text
customer.active = TRUE
AND (customer.country = "VN" OR TRUE)
AND customer.orderCount >= 3
~~~

### Step 1: Parse

The parser produces an AST with `AND` at the root, the first two children being equality and the `OR` group, and the last node being greater-than-or-equal.

### Step 2: Resolve and Type-Check

- `customer.active` resolves to a Boolean field.
- `customer.country` resolves to a nullable `String`.
- `customer.orderCount` resolves to an `Integer`.
- `TRUE` is a Boolean literal.
- `"VN"` is a String literal.
- `3` is an Integer literal.
- All operators are type-compatible.

### Step 3: Lower to Typed IR

~~~text
And[
  Compare(EQ, Field(active: BOOLEAN), Bool(TRUE)),
  Or[
    Compare(EQ, Field(country: STRING?), String("VN")),
    TruthLiteral(TRUE)
  ],
  Compare(GE, Field(orderCount: INTEGER), Integer(3))
]
~~~

The `?` indicates a nullable field.

### Step 4: Normalize

`OR(country = "VN", TRUE)` is always `TRUE` under SQL three-valued logic because `TRUE OR UNKNOWN` is still `TRUE`. Next, `TRUE` is the identity for `AND`, so the node simplifies to:

~~~text
And[
  Compare(EQ, Field(active: BOOLEAN), Bool(TRUE)),
  Compare(GE, Field(orderCount: INTEGER), Integer(3))
]
~~~

Simplification removed only the tautological `OR` branch; the `active` and `orderCount` conditions remain intact. Therefore, the result is equivalent to a query containing just those two conditions.

### Step 5: Lower to SQL

~~~sql
WHERE customer.active = ?
  AND customer.order_count >= ?
~~~

Parameter bindings:

| Position | Value | Type |
|---|---|---|
| 1 | `TRUE` | `BOOLEAN` |
| 2 | `3` | `INTEGER` |

The backend does not need to re-parse field names or guess types. It uses resolved field mappings and type-checked literals.

### Step 6: Store Metadata and Observe

The canonical IR can be hashed to reuse plans. The source map retains the original positions of conditions for logging and explanation. Execution metrics record compilation time, query time, row count returned, and backend version. Never log sensitive literals if data policies forbid it.

## 21. When Not to Over-Normalize?

Not every expression should be flattened into a single tree or fully reordered. Certain information is worth preserving:

- Evaluation order specified by the DSL when expressions are impure.
- Source grouping for diagnostics or explanations.
- User-defined aliases for display.
- Provenance showing which policy a condition came from.
- Hints or annotations needed by a backend outside Boolean logic.
- Version and schema info used to interpret literals.

Metadata can reside in a side table or node wrappers while the core predicate is normalized. The goal is a representation that is easy to validate and execute, not erasing all source context.

If the DSL allows only pure, deterministic predicates, normalization can be more aggressive. If the DSL permits functions reading the current time, randomness, external lookups, or user-defined functions, mark volatility and restrict transformations accordingly.

## 22. Connection to Declarative Programming

The IR is where a specification is represented independently of execution strategy. The DSL author declares the conditions to satisfy; the parser and semantic analyzer turn it into a typed model; normalization yields a consistent form; and the backend picks an appropriate execution strategy.

| Layer | What is described | Responsible component |
|---|---|---|
| DSL | Intent and rules in domain terms | User / DSL designer |
| AST | Source syntactic structure | Parser |
| Typed IR | Meaning, types, and resolved references | Semantic analyzer |
| Canonical IR | Simplified standard form | Normalization passes |
| Execution plan | How to execute on a specific backend | Backend compiler/optimizer |
| Runtime | Results over real data | Database, JVM, or rule engine |

Separating these layers lets the DSL evolve without forcing every backend to understand every syntactic variation. More importantly, specification semantics are checked before execution, and optimizations are applied only when they preserve the committed meaning.

## 23. Self-Check Questions

Design a DSL for promotion-eligibility conditions:

~~~text
customer.active
AND customer.country = "VN"
AND (
    customer.tier IN ["GOLD", "PLATINUM"]
    OR customer.orderCount >= 5
)
~~~

Describe:

- The AST produced by the parser.
- How fields and literals resolve against the schema.
- Which nodes the Typed IR needs.
- The normalization steps and their execution order.
- How empty `AND`/`OR`, `TRUE`/`FALSE`, and no-filter are handled.
- Semantics for nullable fields and `NULL` comparisons.
- Canonical serialization rules and cache keys.
- A source map for explaining post-normalization errors.
- How to check that the backend supports all nodes and data types.
- How to lower to parameterized SQL.
- Tests for empty collections, `NULL`, constant folding, and normalization idempotence.

Then explain:

- Why is an AST insufficient for a backend to execute safely?
- Why must type checking precede constant folding?
- When is it safe to flatten, reorder, or deduplicate `AND`/`OR`?
- Why does no-filter differ from predicate `TRUE`?
- How do you maintain equivalence between a Java evaluator and a SQL backend?
- When must a backend reject a node instead of ignoring it?
- Why does a canonical hash require the schema version and backend semantics?

A well-designed IR makes a specification structured, typed, and verifiable. It enables controlled normalization and optimization while preserving traceability from initial intent down to the final execution statement or plan.
