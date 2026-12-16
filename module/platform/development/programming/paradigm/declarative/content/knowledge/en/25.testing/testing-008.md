# Testing Parsers, Semantic Validation, and Standalone Execution Engines

A declarative DSL typically passes through several layers before producing an outcome: source text is parsed into an AST, the AST undergoes semantic validation, and an engine evaluates or compiles the specification for execution. Testing only the final output makes it hard to tell whether a bug lives in the grammar, type checking, optimizer, or backend.

Therefore, each boundary should be tested separately:

1. **Parser:** valid text yields the expected structure; invalid text yields clear diagnostics.
2. **Semantic validation:** syntactically valid ASTs referencing invalid fields, mismatched types, or broken rules must be rejected.
3. **Execution engine:** valid ASTs evaluate according to defined semantics, independently of any specific database or backend.

Each layer needs explicit contracts and dedicated tests. Afterward, integration tests verify that the layers compose properly. This structure catches bugs close to their origin, keeps tests fast and reliable, and allows swapping parsers or backends while preserving DSL semantics.

## 1. Architecture Under Test

A typical pipeline:

~~~text
DSL source text
      |
      v
Lexer / Parser
      |
      v
AST
      |
      v
Semantic Validator
      |
      v
Validated Specification
      |
      v
Planner / Optimizer
      |
      v
Execution Engine
      |
      v
Result / Diagnostic
~~~

Each layer has distinct inputs, outputs, and error classes:

| Layer | Input | Output | Errors to Test |
|---|---|---|---|
| Lexer | Characters | Tokens | Invalid characters, unclosed literals, bad escapes |
| Parser | Tokens | AST | Missing tokens, grammar errors, precedence |
| Semantic validator | AST + schema/context | Validated AST or diagnostics | Nonexistent fields, type mismatches, scope, permissions |
| Planner/optimizer | Validated AST | Plan or rewritten AST | Transformations failing to preserve semantics |
| Evaluator/compiler | AST or plan | Values or backend representation | Wrong operations, nulls, parameter binding |
| Executor | Plan + runtime context | Results and side effects | I/O, transactions, retries, cancellation |

Not every DSL has a separate lexer, optimizer, or compiler. Even in simpler architectures, identify equivalent test boundaries.

## 2. Choosing a Small DSL as a Running Example

Suppose a DSL expresses order-filtering conditions:

~~~text
status == "PAID" AND total > 1000
~~~

Simplified grammar:

~~~text
expression   := orExpression
orExpression := andExpression ("OR" andExpression)*
andExpression := unaryExpression ("AND" unaryExpression)*
unaryExpression := "NOT" unaryExpression | comparison
comparison   := primary (("==" | ">" | "<") primary | "IS" "NULL")?
primary      := IDENTIFIER | NUMBER | STRING | "true" | "false"
              | "(" expression ")"
~~~

This grammar assigns NOT higher precedence than AND, and AND higher precedence than OR by nesting rules in that order. Parentheses allow explicit grouping. This is an illustrative grammar; a production DSL would also define nulls, functions, lists, escapes, comments, and supported operators.

Example input:

~~~text
status == "PAID" AND total > 1000
~~~

Expected AST:

~~~text
And
├── EqualTo
│   ├── FieldRef("status")
│   └── StringLiteral("PAID")
└── GreaterThan
    ├── FieldRef("total")
    └── NumberLiteral(1000)
~~~

Parser tests must verify the tree structure, not just that parsing the string throws no exception.

## 3. Separating the Parser from Semantic Validation

The parser answers: does the text conform to the grammar and form an AST?

The semantic validator answers: does that AST make sense within the current schema and context?

Example:

~~~text
unknownField == "X"
~~~

This expression can be completely valid syntactically. The parser should construct FieldRef("unknownField"). The validator determines that the field does not exist in the schema.

Similarly:

~~~text
total == "high"
~~~

The parser can build EqualTo between a numeric field reference and a StringLiteral. The validator determines the two types are incompatible.

If the parser looks up schemas or queries the database to check fields, the two layers become tangled. That makes the parser harder to reuse, harder to test, and harder to separate syntax errors from domain errors.

## 4. Designing a Parser Test Corpus

A test corpus is a clearly categorized collection of inputs:

- Simple valid expressions.
- Deeply nested expressions.
- Operators with precedence.
- Parentheses overriding grouping.
- String, number, boolean, and null literals if supported by the DSL.
- Whitespace, newlines, comments.
- Unicode identifiers if allowed by the grammar.
- Invalid inputs at every token position.
- Empty or whitespace-only inputs.
- Overly long or overly deep inputs.

Store each case with a descriptive name, source text, and expected AST/diagnostic. Test corpora can be reused across multiple parser implementations or grammar versions.

Example case table:

| Category | Input | Expected Outcome |
|---|---|---|
| Literal | true | BooleanLiteral(true) |
| Equality | status == "PAID" | EqualTo(FieldRef, StringLiteral) |
| Grouping | (A OR B) AND C | And(Or(A,B),C) |
| Precedence | A OR B AND C | Or(A,And(B,C)) |
| Invalid | status == | Diagnostic for missing expression |
| Invalid | (A AND B | Diagnostic for missing closing parenthesis |
| Invalid | A B | Diagnostic for unexpected trailing token |

## 5. Unit Tests for Valid Parsing

Example using JUnit 5:

~~~java
class ParserTest {
    private final Parser parser = new Parser();

    @Test
    void parsesEqualityAndConjunction() {
        Expr actual = parser.parse(
            "status == \"PAID\" AND total > 1000"
        );

        Expr expected = new And(List.of(
            new EqualTo(
                new FieldRef("status"),
                new StringLiteral("PAID")
            ),
            new GreaterThan(
                new FieldRef("total"),
                new NumberLiteral(1000)
            )
        ));

        assertEquals(expected, actual);
    }
}
~~~

This example assumes immutable record ASTs where equals() checks structural equality. If AST nodes are regular classes, compare node types and children using assertion helpers or AST matchers.

Do not write only:

~~~java
assertNotNull(parser.parse(source));
~~~

That assertion proves only that the parser returned an object. It will not catch wrong AND/OR grouping or literals attached to the wrong field.

## 6. Testing Precedence and Associativity

Precedence determines which operators bind tighter. Associativity determines grouping when operators of equal precedence appear consecutively.

For example, if AND has higher precedence than OR:

~~~text
A OR B AND C
~~~

the AST must equal:

~~~text
Or(A, And(B, C))
~~~

For equal-precedence operators, a grammar may specify left-associativity:

~~~text
A - B - C
~~~

groups as:

~~~text
Subtract(Subtract(A, B), C)
~~~

Do not infer grouping from pretty-printer string output. Inspect the AST directly. Test both unparenthesized and parenthesized expressions to catch wrong precedence or dropped grouping.

## 7. Testing Parentheses and Nested Expressions

Cases to include:

~~~text
A AND (B OR C)
(A AND B) OR C
((A))
NOT (A OR B)
~~~

Test:

- Balanced opening/closing parentheses.
- Multi-level nested parentheses.
- Empty parentheses.
- Missing closing parenthesis at end of input.
- Extra closing parentheses.
- Invalid tokens following parentheses.
- AST grouping matches source structure.

Enforce nesting depth limits. A recursive parser can hit StackOverflowError on inputs with tens of thousands of nested parentheses; limit tests must ensure the parser returns a controlled error instead of crashing the thread.

## 8. Testing the Lexer and Literals

If the DSL uses a dedicated lexer, test tokenization independently of the parser:

| Source | Expected Tokens |
|---|---|
| total >= 100 | IDENTIFIER, GREATER_EQUAL, NUMBER |
| "paid" | STRING |
| AND | KEYWORD_AND |
| (status) | LEFT_PAREN, IDENTIFIER, RIGHT_PAREN |
| 1.25 | NUMBER |

Also test:

- Strings with escaped quotes.
- Trailing backslash at end of string.
- Unicode and surrogate pairs.
- Negative numbers, decimals, and exponents if supported by grammar.
- Integer or decimal overflow.
- Identifiers matching keywords.
- Comments and whitespace.
- Unterminated tokens or forbidden control characters.

The lexer should preserve source spans (offset, line, column) so the parser and validator report exact error positions. Location tests must cover multi-line inputs and Unicode characters, because byte offsets, code point offsets, and UTF-16 code unit offsets differ.

## 9. Testing Syntax Errors and Diagnostics

Error tests should check more than exception class:

- Error code or category.
- Offending token position.
- Expected token(s).
- Actual token encountered.
- Source span.
- Stable message sufficient for users to fix the issue.
- Whether the parser halts cleanly or recovers to report multiple errors.

Example:

~~~java
@Test
void reportsMissingRightOperand() {
    ParseException error = assertThrows(
        ParseException.class,
        () -> parser.parse("total >")
    );

    assertEquals("EXPECTED_EXPRESSION", error.code());
    assertEquals(7, error.position().offset());
}
~~~

The offset value here follows the sample parser's convention; implementations must clearly document whether offsets are 0-based or 1-based and counted in UTF-16 units, code points, or bytes.

Avoid asserting on full long error messages if wording is not a public contract. Assert error codes, positions, and core details; snapshot full messages only when diagnostic formatting is a committed interface.

## 10. Testing Parsers That Do Not Consume All Input

A parser might parse a valid prefix and silently discard trailing tokens. This is a dangerous bug:

~~~text
status == "PAID" DROP TABLE orders
~~~

If the parser returns an AST for the prefix without flagging extra tokens, callers might assume the entire source was checked.

Top-level parsing should require EOF after the expression:

~~~text
parseExpression()
expect(EOF)
~~~

Tests must verify:

- Trailing tokens after an expression are rejected.
- Two adjacent expressions without a separator are rejected.
- End-of-file comments follow grammar rules.
- Trailing whitespace does not trigger false errors.

This is also a security check: the parser must never silently ignore unrecognized trailing input.

## 11. Round-Trip Testing: Parse, Print, and Re-Parse

If the DSL provides a pretty printer, test:

~~~text
AST A
  -> prettyPrint
  -> source B
  -> parse
  -> AST B
~~~

Expectation:

\[
AST_A \equiv AST_B
\]

Equivalence may be structural equality or semantic equivalence if the printer normalizes whitespace, parentheses, or literals.

Round-trip testing catches escaping, precedence, and serialization bugs. However, it does not prove both parser and printer are right if both share the same bug. Complement it with independently written AST/source tests rather than generating expected outputs exclusively through the code under test.

## 12. What Should Semantic Validation Check?

Once the parser produces an AST, the validator verifies meaning in a specific context:

- Does the field exist in the schema?
- Is the field within the permitted access scope?
- Are operand types compatible?
- Is the operator valid for those types?
- Does the function exist and receive the right argument count/types?
- Does the root expression evaluate to Boolean?
- Are null semantics clear?
- Do rules reference declared variables?
- Is the caller authorized to read the field or perform the action?
- Are depth, node count, and cost estimates within limits?

The validator should accept an AST plus immutable Schema/Context and return a validation outcome or list of diagnostics. It should never execute queries or call external services during validation.

## 13. Testing Symbol Resolution and Scope

Example schema:

~~~java
Schema schema = Schema.of(
    field("status", STRING),
    field("total", DECIMAL),
    field("createdAt", INSTANT)
);
~~~

Tests:

| Expression | Outcome |
|---|---|
| status == "PAID" | Valid |
| total > 1000 | Valid if numeric promotion is supported |
| unknown == 1 | Unknown field |
| status > "A" | Ordering unsupported for string if DSL does not define it |
| createdAt > 1000 | Type mismatch |

Scope also matters. A field may exist in the schema yet be disallowed in the current context—such as an internal field restricted to admins. The validator should distinguish:

- Nonexistent.
- Exists, but out of scope.
- Exists, but caller lacks permission.

Do not leak sensitive field names in error messages to unauthorized callers if doing so reveals internal schemas.

## 14. Testing Type Checking

Define explicit type rules:

~~~text
STRING == STRING       -> BOOLEAN
DECIMAL > DECIMAL      -> BOOLEAN
INSTANT >= INSTANT     -> BOOLEAN
BOOLEAN AND BOOLEAN    -> BOOLEAN
STRING AND BOOLEAN     -> TYPE_ERROR
DECIMAL IS NULL        -> BOOLEAN
~~~

If numeric promotion is supported, test:

- INTEGER vs. DECIMAL.
- INTEGER overflow on conversion.
- BigDecimal scale/precision.
- Comparing Instant vs. LocalDateTime.
- String collation/case sensitivity.
- Enums and literals.

Never let Java apply implicit coercions not defined by the DSL. DSL semantics must remain consistent across backends.

## 15. Testing Nulls and Three-Valued Logic

An SQL-like DSL may use three truth values: TRUE, FALSE, and UNKNOWN. AND/OR/NOT then require an explicit truth table.

Example:

| A | B | A AND B | A OR B |
|---|---|---|---|
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

For NOT:

| A | NOT A |
|---|---|
| TRUE | FALSE |
| FALSE | TRUE |
| UNKNOWN | UNKNOWN |

Tests must cover every combination. In particular, field == null must not automatically compile to SQL field = NULL; the DSL must use an IsNull node or define explicit null-safe equality.

If the DSL chooses two-valued Booleans instead of SQL logic, test missing/null handling explicitly: reject, false, default, or error. Never leave it up to individual backends.

## 16. Testing Function Registries and Overloads

If the DSL supports functions like lower(), contains(), or dateAdd(), test:

- Is the function registered?
- Is the argument count right?
- Are argument types valid?
- Is the return type right?
- Which rules govern overload resolution?
- Is the function pure and deterministic?
- Is the function allowed to call external systems?

Example:

~~~text
lower("PAID") == "paid"
contains(tags, "urgent")
dateAdd(createdAt, 7) > now()
~~~

The function registry should be an explicit dependency of the validator/evaluator. Never use reflection to invoke arbitrary methods by user-supplied names.

For impure functions or functions depending on time, randomness, or network calls, tag semantics explicitly. Optimizers must never reorder, cache, or eliminate functions if doing so alters observable behavior.

## 17. Diagnostics from the Semantic Validator

A validator may collect multiple errors in one pass instead of halting at the first, provided continuing checks remains safe:

~~~java
ValidationResult result = validator.validate(ast, schema);

if (!result.isValid()) {
    result.issues().forEach(issue ->
        System.err.println(
            issue.code() + " at " + issue.path()
        )
    );
}
~~~

A good issue includes:

- Stable error code.
- AST path or source span.
- Expected type and actual type when relevant.
- Relevant field/function/operator.
- Severity.
- Fix suggestion where possible.

Tests should not depend on issue ordering unless the API guarantees an order. If order is guaranteed, define traversal order and test it explicitly.

## 18. What Is a Standalone Execution Engine?

A standalone execution engine is an evaluator or interpreter capable of running an AST against an in-memory data context without requiring a database, network, or production environment.

Example:

~~~java
Map<String, Object> row = Map.of(
    "status", "PAID",
    "total", new BigDecimal("1500")
);

boolean matched = evaluator.evaluate(
    validatedExpression,
    EvaluationContext.of(row)
);
~~~

A standalone engine is valuable because it lets you:

- Test semantics rapidly without standing up a database.
- Compare outcomes across versions.
- Provide a reference implementation to cross-check backends.
- Test nulls, types, and edge cases.
- Run dry-runs or explain plans safely.

The evaluator should not accept unvalidated raw ASTs if it assumes fields and types are valid. Use a distinct type like ValidatedExpr to enforce validation before execution.

## 19. Separating the Pure Evaluator from the Side-Effecting Executor

A pure evaluator:

- Accepts an AST and input/context.
- Returns a deterministic value.
- Never mutates inputs.
- Makes no network/database calls.
- Writes no files or messages.
- Never reads clocks or RNGs unless passed via context.

An executor may perform side effects like writing to a database, sending messages, or updating resources. Keep these responsibilities separate:

~~~text
Validated AST + immutable context
             |
             v
      Pure evaluator
             |
             v
      Decision / Result
             |
             v
   Effectful executor
             |
             v
       External system
~~~

This separation keeps evaluator unit tests environment-independent. Executor integration tests can focus on transactions, retries, timeouts, and failure handling.

## 20. Testing the Evaluator Node by Node

Each AST node type needs tests:

| Node | Primary Tests |
|---|---|
| Literal | Returns exact value and type |
| FieldRef | Reads exact field from context |
| EqualTo | Compares per type and null semantics |
| GreaterThan | Boundaries, precision, and types |
| And | TRUE/FALSE/UNKNOWN and short-circuiting |
| Or | TRUE/FALSE/UNKNOWN and short-circuiting |
| Not | Inverts Boolean or preserves UNKNOWN |
| IsNull | Null and non-null |
| FunctionCall | Arguments, return type, and errors |

Test boundary cases too:

- Zero, negative numbers, min/max numbers.
- Decimals with differing scales.
- Empty strings and Unicode.
- Missing fields vs. fields with null value.
- Empty collections.
- Wrongly typed values from untrusted inputs.

Never conflate missing with null if the DSL distinguishes those two states.

## 21. Reference Interpreter and Backend Compiler

If a DSL has multiple backends—such as a Java evaluator and an SQL compiler—maintain a reference interpreter as the semantic standard.

~~~text
                  Validated AST
                   /        \
                  v          v
         Reference evaluator  SQL compiler
                  |          |
                  v          v
          In-memory result  Database result
                  \          /
                   \        /
                 Differential test
~~~

Given the same input dataset and predicate, evaluator and SQL backend results must match per contract.

Differences to handle explicitly:

- SQL three-valued logic.
- Collation and case sensitivity.
- Decimal precision/rounding.
- Timezones and timestamp precision.
- Null ordering.
- Function semantics and locales.
- Numeric overflow.

If the evaluator uses Java String.equals while the database uses case-insensitive collation, outputs will diverge. Differential tests must pick data designed to expose these discrepancies.

## 22. Testing the SQL Compiler and Parameter Binding

Do not assert only on SQL strings. Check:

- Literals are bound as parameters.
- Identifiers come strictly from schemas/allow-lists.
- Operators come strictly from valid enums/AST nodes.
- Parameter order matches placeholder order.
- Nulls compile to IS NULL or corresponding semantics.
- Dialect quoting and type conversions are accurate.

Example test:

~~~java
CompiledQuery query = compiler.compile(
    parse("status == \"PAID\""),
    schema
);

assertEquals(
    "status = ?",
    query.sql()
);
assertEquals(List.of("PAID"), query.parameters());
~~~

In practice, SQL may add table aliases, quoted identifiers, and dialect parentheses; test structural contracts and parameter binding separately. Never interpolate user input directly into SQL strings.

## 23. Property-Based Testing

Unit tests verify pre-selected examples. Property-based testing generates numerous inputs to check general properties.

Properties for a DSL:

- Parsing valid source never returns a null AST.
- Pretty-printing and re-parsing preserves semantics.
- The evaluator never mutates the input context.
- Identical ASTs on identical pure contexts always return identical outputs.
- Normalization leaves evaluator results unchanged.
- Optimization leaves results unchanged.
- Compiling to backends preserves results equivalent to the reference evaluator.
- Constructed ASTs stay within node/depth bounds.

Example property:

~~~java
@Property
void normalizationPreservesEvaluation(
    @ForAll("validExpressions") Expr expr,
    @ForAll("validRows") Map<String, Object> row
) {
    Expr normalized = normalizer.normalize(expr);

    assertEquals(
        evaluator.evaluate(expr, row),
        evaluator.evaluate(normalized, row)
    );
}
~~~

This is a jqwik-style skeleton; the validExpressions and validRows providers must generate schema-compliant ASTs and contexts. If the evaluator returns TruthValue, compare TRUE, FALSE, and UNKNOWN alike.

## 24. Metamorphic Testing

Metamorphic testing helps when right answers are hard to compute for every input. Apply a known transformation and check that outputs preserve the expected relationship.

For example, under two-valued Boolean logic and pure predicates:

\[
A \land B \equiv B \land A
\]

\[
A \lor (B \lor C) \equiv (A \lor B) \lor C
\]

Apply laws only when semantics permit. Under SQL three-valued logic, several laws still hold yet must be checked against the truth table; with side-effecting predicates, reordering may break equivalence.

Other metamorphic relations:

- Wrapping an expression in parentheses leaves AST semantics unchanged.
- Changing whitespace leaves the AST unchanged.
- Normalizing two equivalent ASTs yields identical canonical forms.
- Adding an AND TRUE predicate leaves results unchanged if the DSL defines that identity element.
- Running the evaluator twice on an immutable context yields identical results.

## 25. Differential Testing

Differential testing runs the same test cases across two independent implementations and compares:

- Old parser vs. new parser.
- Reference evaluator vs. optimized evaluator.
- In-memory evaluator vs. SQL backend.
- Two SQL dialects.
- Interpreter vs. compiled bytecode.

Example:

~~~java
Object expected = referenceEvaluator.evaluate(ast, row);
Object actual = optimizedEvaluator.evaluate(ast, row);

assertEquals(expected, actual);
~~~

The two implementations should not share major code paths; otherwise both can contain the same bug and tests stay green.

When outputs diverge, save the source, AST, schema, row, and backend/version for reproduction. Never save only an error string.

## 26. Fuzz Testing the Parser

Fuzz testing generates random or mutated inputs to uncover crashes, hangs, abnormal resource spikes, and parser bugs.

Fuzz sources:

- Random bytes or Unicode strings.
- Grammar-based generators creating valid tokens and mutating them.
- Mutations over a known corpus.
- Deeply nested parentheses.
- Very long literals.
- Malformed escape sequences.
- Unusual repeated tokens.
- Identifiers with boundary characters.

Parsers should enforce limits:

- Maximum source length.
- Maximum token count.
- Maximum AST node count.
- Maximum nesting depth.
- Maximum literal length.
- Parse time or CPU budget.

Fuzz tests define the expected contract: the parser returns a valid AST or a controlled diagnostic. It must never crash the process, hang indefinitely, or allocate unbounded memory.

## 27. Testing the Optimizer and AST Transformations

An optimizer may flatten ANDs, drop redundant conditions, push down predicates, or pick execution plans. Each rewrite needs tests for:

1. Input AST.
2. Post-rewrite AST.
3. Semantics before and after across varied contexts.
4. Boundaries like nulls, overflow, and impure functions.
5. Source spans/diagnostics if rewrites preserve metadata.

Example:

~~~text
AND(A, AND(B, C))
~~~

can normalize to:

~~~text
AND(A, B, C)
~~~

Structural equality tests confirm the new shape; property/differential tests prove evaluator outputs stay unchanged.

Optimizers must not reorder volatile functions or side-effecting predicates unless DSL semantics explicitly allow it. For pure, deterministic functions on the same context, algebraic transformations can be tested cleanly.

## 28. Integration Testing Parser → Validator → Engine

After unit testing each layer, test the real pipeline:

~~~java
ExecutionResult result = dslService.execute(
    "status == \"PAID\" AND total > 1000",
    schema,
    testData
);

assertEquals(2, result.rows().size());
~~~

Integration tests confirm:

- Parser output passes cleanly into the validator.
- The validator uses the right schema and function registry.
- The engine receives the validated specification.
- Data context passes through intact.
- Diagnostics retain source locations.
- No side effects happen before validation succeeds.

Include tests for both valid and invalid expressions. For invalid expressions, verify the executor is never invoked.

Mockito example:

~~~java
@Test
void doesNotExecuteWhenSemanticValidationFails() {
    Expr ast = parser.parse("total > \"high\"");

    assertThrows(
        ValidationException.class,
        () -> dslService.execute(ast, schema, executor)
    );

    verifyNoInteractions(executor);
}
~~~

This test ensures validation gates side effects. If the service returns a ValidationResult instead of throwing, assert the result is invalid and still confirm the executor receives zero calls.

## 29. Contract Tests for Backends

If an engine supports multiple backends, define a shared contract test suite:

- Equality and ranges.
- Null and missing values.
- AND/OR/NOT.
- String comparison and collation.
- Decimal precision.
- Timestamps/timezones.
- Function registry.
- Error mapping.
- Parameter binding.
- Transaction behavior if backends write data.

Each backend runs the same contract suite via its own adapter. When a backend lacks support for certain semantics, it must report unsupported capabilities explicitly instead of silently returning wrong answers.

## 30. Testing Side Effects and Transactions

An execution engine may only evaluate expressions, or it may invoke actions, write data, and emit events. Test boundaries:

- Failed validation makes zero database writes.
- Dry-runs emit zero messages.
- Transactions roll back when a step fails.
- Retries create no duplicates beyond contract.
- Cancellation closes cursors/connections.
- Timeouts halt or isolate in-flight work.
- Audit events record accurate decisions and correlation IDs.

Use test doubles or fakes for external services in unit tests. Integration tests use ephemeral databases/brokers or isolated test environments to verify transaction and driver behavior.

Database rollback cannot undo external side effects like emails or HTTP requests. Multi-system workflows need outboxes, idempotency keys, or sagas as required; tests must confirm those semantics.

## 31. Testing Time, Randomness, and External Dependencies

Evaluators and function registries may use clocks, RNGs, or external services. Hiding these behind static calls makes tests flaky.

Pass dependencies explicitly:

~~~java
EvaluationContext context = new EvaluationContext(
    row,
    Clock.fixed(
        Instant.parse("2026-01-01T00:00:00Z"),
        ZoneOffset.UTC
    ),
    deterministicRandom
);
~~~

Tests can fix the clock, seed RNGs, and mock service responses. Identical inputs then yield identical results. Production plugs in real clocks/RNGs through adapters.

If a function reads the current time, optimizers must not cache or constant-fold it like a fixed literal unless semantics fix evaluation time. Distinguish functions that are deterministic, stable within a query, and volatile per call.

## 32. Snapshots and Golden Tests

Golden tests store expected output for an input:

- AST serialization.
- Pretty-printed DSL.
- SQL queries and parameter lists.
- Diagnostic reports.
- Execution plans.

Snapshots help when output formatting is a public contract or outputs are too large for manual assertions. However:

- Snapshots do not explain why outputs are correct.
- Formatting tweaks can cause noisy diffs without changing semantics.
- Never auto-update snapshots on failure without reviewing changes.
- SQL snapshots do not replace parameter binding and execution result tests.

Combine golden tests with structural assertions and semantic tests.

## 33. Mutation Testing and Assertion Quality

Mutation testing injects small faults into code, such as:

- Changing AND to OR.
- Flipping greater-than to less-than.
- Dropping a type-check step.
- Skipping the EOF check.
- Skipping a child when traversing an AST.
- Dropping a parameter from the bind list.

If tests still pass, the suite may lack assertions or critical test cases. Mutation score signals test sensitivity, not absolute proof of correctness.

For DSLs especially, mutation testing excels at checking parser precedence, null logic, and optimizer rewrites.

## 34. Controlled Test Data and Fixtures

Fixtures should be small, clear, and cover boundaries:

~~~java
List<Map<String, Object>> rows = List.of(
    row("status", "PAID", "total", new BigDecimal("1500")),
    row("status", "PENDING", "total", new BigDecimal("800")),
    row("status", "PAID", "total", new BigDecimal("1000")),
    row("status", null, "total", new BigDecimal("2000"))
);
~~~

With this fixture, status == "PAID" AND total > 1000 matches only the first row under standard DSL semantics.

The row(...) helper here is a custom test helper building maps capable of holding null values. Do not swap Map.of into the last row because Map.of rejects null keys or values.

Avoid normal-only fixtures. Include:

- Values equal to and near thresholds.
- Null and missing fields.
- Empty strings, Unicode, differing cases.
- Very large/small numbers and decimal scales.
- Duplicates and skew.
- Missing or wrongly typed fields.
- Empty and multi-element collections.

Fixtures must be deterministic, independent of HashMap iteration order or shifting production data.

## 35. Testing Performance and Resource Limits

Parsers and evaluators run on user-supplied inputs; measure:

- Parse time vs. source length.
- Validation time vs. node count.
- Evaluation time vs. node count and row count.
- Memory vs. AST depth/size.
- Object allocation counts.
- Behavior on deeply nested expressions or long OR/AND chains.

Benchmarks do not replace unit tests. Use JMH or appropriate harnesses to measure throughput/latency in stable environments; avoid tight timing assertions in ordinary CI tests because they flake easily.

Resource-limit tests must confirm the system returns diagnostics like SOURCE_TOO_LARGE or MAX_DEPTH_EXCEEDED rather than throwing OutOfMemoryError or StackOverflowError.

## 36. CI Pipeline for a DSL

A CI pipeline can run in order:

1. Compile and static analysis.
2. Lexer/parser unit tests.
3. Parser corpus and malformed-input tests.
4. Semantic validation tests.
5. Evaluator/reference interpreter tests.
6. Property-based and differential tests with reproducible seeds.
7. Optimizer rewrite tests.
8. Backend contract/integration tests.
9. Security/fuzz regression corpus.
10. Separate benchmark smoke or performance regression suites.

Fast tests run on every commit. Long fuzz runs, multi-database integration tests, and benchmarks can run on schedules or pre-release gates. When property tests fail, record seeds and minimized counterexamples for reproduction.

## 37. Workflow for Designing Tests for a New DSL Feature

When adding an IN operator:

1. Write the grammar and define tokens.
2. Add positive/negative parser test cases.
3. Add the AST node and verify grouping.
4. Define semantics for empty lists, nulls, and type mismatches.
5. Add validator rules and diagnostics.
6. Add evaluator/reference implementation support.
7. Add compilers for each backend.
8. Add differential tests between evaluator and backends.
9. Add property/fuzz cases if grammar or semantics are complex.
10. Verify optimizers preserve semantics.
11. Add contract tests and documentation.
12. Measure resource consumption if the operator can generate expensive queries.

This keeps parser, validator, and engine synchronized as the DSL evolves.

## 38. Review Checklist

Before releasing a DSL or altering its grammar, verify:

- Does the parser consume all input and preserve source locations?
- Are precedence, associativity, and grouping tested?
- Do malformed inputs yield stable diagnostics without crashing?
- Does the semantic validator verify fields, types, scopes, functions, and authorization?
- Are null/missing semantics defined and tested?
- Is the evaluator pure and deterministic within a given context?
- Do side effects occur strictly in the executor?
- Do the reference evaluator and backends have differential/contract tests?
- Do optimizers have property tests proving semantic preservation?
- Does the SQL compiler use parameter binding and allow-listed identifiers?
- Do fuzz/resource limits protect against large or deep inputs?
- Are clocks, RNGs, and external dependencies controllable in tests?
- Does CI save seeds and counterexamples to reproduce failures?

## Key Takeaways

DSL testing requires separating parser, semantic validator, and execution engine. The parser proves source text builds the exact AST and rejects bad syntax; the validator proves the AST aligns with schema, types, scope, and permissions; a standalone evaluator proves semantics without backend dependencies. Integration, contract, property-based, metamorphic, differential, and fuzz tests then verify that layers compose cleanly, optimizers preserve results, and backends match reference semantics. Keeping the evaluator pure, isolating side effects in the executor, using deterministic test data, and enforcing clear resource bounds lets a DSL evolve safely and verifiably.
