# Writing a Test Suite

## Project objective

A DSL (domain-specific language) is trustworthy only when users can write source, receive diagnostics, execute it, and integrate it into an application without producing unexpected behavior. A parser that runs on a few examples is not enough to prove the language is right. A test suite is needed covering grammar, semantics, runtime, host integration, compatibility, and operational conditions.

In this practice project, we build a **test suite for a small rule DSL** used to compute order discounts. The organization can be applied to a query DSL, workflow DSL, configuration DSL, or policy DSL.

Sample DSL:

~~~text
RULE vipDiscount {
  WHEN customer.level == "GOLD"
   AND order.total >= 1000000
  THEN order.total * 0.10
}

RULE standardDiscount {
  WHEN customer.level == "SILVER"
  THEN order.total * 0.05
}
~~~

The host application supplies a context containing customer and order. The runtime parses rules, evaluates conditions, and returns the discount amount. The test suite must confirm:

- The tokenizer correctly recognizes keywords, identifiers, literals, and operators.
- The parser produces an AST with the right structure.
- The semantic analyzer catches invalid names and types.
- The evaluator computes expressions accurately.
- Diagnostics carry stable codes and source locations.
- The host passes context and type mappings accurately.
- The runtime does not leak state across runs.
- Invalid or untrusted inputs do not crash or exceed resource limits.
- Grammar or runtime changes do not break supported source.

The project progresses from unit tests to integration tests, then adds property-based testing, golden tests, security tests, and CI. Java examples follow JUnit 5 style for illustration and can be adapted to the project's test framework.

## Minimal architecture under test

A DSL rule engine can follow a pipeline:

~~~text
Source text
    |
    v
Lexer
    |
    v
Parser
    |
    v
AST
    |
    v
Semantic analyzer
    |
    v
Typed / resolved model
    |
    v
Evaluator
    |
    v
Host context and functions
    |
    v
Rule result
~~~

Each layer has its own contract. With only end-to-end tests, when a test fails it is hard to tell whether the bug sits in the lexer, parser, type checker, or evaluator. With only unit tests, components may work in isolation yet integrate incorrectly.

### Lexer

Converts source into tokens. Example token stream:

~~~text
RULE vipDiscount {
  WHEN customer.level == "GOLD"
  THEN order.total * 0.10
}
~~~

~~~text
RULE
IDENTIFIER(vipDiscount)
LEFT_BRACE
WHEN
IDENTIFIER(customer)
DOT
IDENTIFIER(level)
EQUAL_EQUAL
STRING("GOLD")
THEN
IDENTIFIER(order)
DOT
IDENTIFIER(total)
STAR
NUMBER(0.10)
RIGHT_BRACE
EOF
~~~

### Parser

Converts tokens into an AST. The parser must resolve precedence, associativity, block structure, and source spans.

### Semantic analyzer

Resolves identifiers, functions, types, nullability, and schema constraints. The parser may accept syntax yet the semantic analyzer can still reject the source.

### Evaluator

Evaluates the AST or resolved expression against a specific context. Preserves semantics of Booleans, Decimals, nulls, and errors.

### Host integration

The host builds the context, supplies domain objects, functions, permissions, and maps results. This is a boundary needing dedicated integration tests.

### Diagnostics

Every layer can emit diagnostics. A diagnostic should include code, severity, message, source span, and related information if needed.

## Test project structure

Tests can be organized by component and purpose:

~~~text
dsl-project/
  src/
    main/
      java/
        lexer/
        parser/
        ast/
        semantic/
        runtime/
        host/
        diagnostics/
  src/
    test/
      java/
        lexer/
        parser/
        semantic/
        runtime/
        host/
        integration/
        compatibility/
        security/
      resources/
        fixtures/
          valid/
          invalid/
          semantic/
          compatibility/
        golden/
          ast/
          diagnostics/
          evaluation/
        schemas/
          customer.json
          order.json
~~~

If the build system uses different conventions, place them in corresponding folders. What matters is managing test fixtures alongside source and running them automatically.

### Unit tests

Test one component with small, isolated, deterministic inputs.

### Component tests

Test multiple internal layers working together, such as lexer + parser or parser + semantic analyzer.

### Host integration tests

Initialize the real integration layer, pass contexts, and invoke host bindings. External dependencies can be replaced by test servers with clear contracts.

### Compatibility tests

Run a source corpus across supported language versions.

### Security tests

Test unauthorized calls, resource limits, oversized inputs, and sandbox boundaries.

### Performance tests

Measure parse/evaluation on representative workloads. Do not mix long benchmarks into fast test suites if they slow CI down or cause flakiness.

## Building a test harness

A test harness sets up required components so tests do not repeat boilerplate.

Illustrative API example:

~~~java
final class DslTestHarness {
    private final Lexer lexer = new Lexer();
    private final Parser parser = new Parser();
    private final SemanticAnalyzer analyzer = new SemanticAnalyzer();
    private final Evaluator evaluator = new Evaluator();

    ParseResult parse(String source) {
        var tokens = lexer.scan(source);
        return parser.parse(tokens);
    }

    CompileResult compile(String source, DslSchema schema) {
        var parseResult = parse(source);
        if (!parseResult.diagnostics().isEmpty()) {
            return CompileResult.failure(parseResult.diagnostics());
        }
        return analyzer.analyze(parseResult.ast(), schema);
    }

    EvaluationResult evaluate(
            String source,
            DslSchema schema,
            EvaluationContext context) {
        var compiled = compile(source, schema);
        if (!compiled.success()) {
            return EvaluationResult.failure(compiled.diagnostics());
        }
        return evaluator.evaluate(compiled.program(), context);
    }
}
~~~

This is a skeleton illustrating boundaries. A real implementation can use dependency injection or a compiler service.

### The harness must be deterministic

The harness should inject:
- Clock.
- Random source.
- Host function registry.
- Schema.
- Locale and timezone.
- Execution limits.
- Cancellation token.
- Diagnostic collector.

Never use the system clock or global randomness in tests when results depend on them.

### Test fixture builders

Create helpers for domain data:

~~~java
Customer customer(String level) {
    return new Customer("customer-1", level, true);
}

Order order(BigDecimal total) {
    return new Order("order-1", total, "VND");
}
~~~

Fixtures should create data valid under domain invariants. Tests can construct invalid fixtures intentionally when testing validation.

### Do not use an overly mocked harness

When testing host integration, use real host bindings and configurations. The harness should only substitute external dependencies when controlling responses; never mock away the very boundary under test.

## Testing the lexer

The lexer needs tests for every token type and boundary.

### Valid tokens

JUnit example:

~~~java
@Test
void scansKeywordsIdentifiersAndOperators() {
    var tokens = lexer.scan("RULE x { WHEN a >= 10 THEN a * 0.1 }");

    assertThat(tokens)
        .extracting(Token::type)
        .contains(
            TokenType.RULE,
            TokenType.IDENTIFIER,
            TokenType.LEFT_BRACE,
            TokenType.WHEN,
            TokenType.GREATER_EQUAL,
            TokenType.NUMBER,
            TokenType.THEN,
            TokenType.STAR,
            TokenType.RIGHT_BRACE,
            TokenType.EOF
        );
}
~~~

Tests should cover:
- Keywords and identifiers.
- Integer and decimal literals.
- String literals.
- Escape sequences.
- Comments.
- Punctuation.
- One- and two-character operators.
- Whitespace.
- Unicode identifiers if supported.
- EOF.

### Keyword boundaries

Names like `ruleName` or `whenValue` must not split into keyword `RULE` or `WHEN` if the grammar requires full identifiers.

### Number literals

Test:
- 0.
- Negative numbers if minus is a unary operator.
- Decimals.
- Exponents if supported.
- Leading zeros.
- Overflow or oversized literals.
- Decimal points without digits per grammar.

### Strings and escapes

Test quotes, backslashes, newline escapes, Unicode escapes, empty strings, and unterminated strings. The lexer must emit diagnostics with proper source spans.

### Source locations

On multi-line inputs, verify line/column and offsets are accurate. Define whether offsets measure bytes, Unicode code points, or UTF-16 code units so the IDE and compiler agree.

### Invalid characters

Unsupported characters must emit clear diagnostics and the lexer must recover cleanly. A bad character must never send the parser into an infinite loop.

## Testing the parser

Parser tests verify grammar and AST shape.

### Successful parses

~~~java
@Test
void parsesSimpleRule() {
    var result = harness.parse("""
        RULE vipDiscount {
          WHEN customer.level == "GOLD"
          THEN order.total * 0.10
        }
        """);

    assertThat(result.diagnostics()).isEmpty();
    assertThat(result.ast().rules()).hasSize(1);
    assertThat(result.ast().rules().getFirst().name())
        .isEqualTo("vipDiscount");
}
~~~

If the target Java version lacks `getFirst()`, use `get(0)`.

### AST shape

Do not merely assert parse success. Verify tree nodes:
- RuleDeclaration has name and body.
- Condition has LogicalAnd.
- Equality has PropertyAccess and StringLiteral.
- Result expression has Multiply.
- Source spans cover exact constructs.

An AST visitor or canonical tree printer keeps assertions readable.

### Operator precedence

Example:

~~~text
a + b * c
~~~

The parser must create Add at the root with Multiply as the right child. Also verify associativity:

~~~text
a - b - c
~~~

If left-associative, the AST corresponds to `(a - b) - c`.

### Parentheses

~~~text
(a + b) * c
~~~

The AST must preserve grouping from parentheses. Even if the AST omits `ParenthesizedExpression` nodes, tree structure must still reflect correct grouping.

### Grammar negative tests

Test:
- Missing closing brace.
- Missing expression after THEN.
- Operator missing operand.
- Misplaced keyword.
- Duplicate declaration if forbidden by grammar.
- Trailing tokens after EOF.
- Invalid nested blocks.

### Error recovery

If the DSL targets an IDE, the parser must emit diagnostics and continue parsing subsequent code. Tests should confirm an error in the first rule does not discard the second rule if the recovery contract supports it.

### AST snapshots

The AST can be normalized to text:

~~~text
Rule(name=vipDiscount)
  Condition
    And
      Equal
        Property(customer, level)
        String("GOLD")
      GreaterEqual
        Property(order, total)
        Decimal(1000000)
  Result
    Multiply
      Property(order, total)
      Decimal(0.10)
~~~

Saving snapshots catches grammar drift. Snapshots should contain only stable information, omitting object addresses or random IDs.

## Testing semantic analysis and the type system

A source may be grammatically valid yet semantically wrong. Semantic tests need an explicit schema.

Schema example:

~~~java
DslSchema schema = DslSchema.builder()
    .type("customer", ObjectType.builder()
        .field("level", Types.STRING)
        .field("active", Types.BOOLEAN)
        .build())
    .type("order", ObjectType.builder()
        .field("total", Types.DECIMAL)
        .build())
    .build();
~~~

### Name resolution

Test:
- Existing properties.
- Non-existent identifiers.
- Scopes and shadowing.
- Module imports.
- Function resolution.
- Ambiguous symbols.
- Case sensitivity.

For instance, source `customer.levle` must emit diagnostic `UNKNOWN_PROPERTY`, never silently return null.

### Type checking

Tests:
- Comparing String with String.
- Comparing Decimal with Decimal.
- Using Boolean inside AND.
- Arithmetic on supported types.
- Valid function argument types.
- Matching return types.
- Invalid implicit conversions.
- Nullable values.

### Numeric semantics

For currency, use Decimal/BigDecimal. Test precision, scale, rounding, and boundaries. Do not compare floating-point values with exact equality if DSL semantics permit tolerance.

### Null and missing

Distinguish:
- Field present with null.
- Field absent.
- Unpopulated optional value.
- Empty string.
- Empty collection.

Test truth tables for comparison, AND, OR, NOT, and equality under DSL semantics.

### Static validation

If a rule must return Decimal, source returning String must emit a diagnostic before runtime. If a function requires a permission, the analyzer or policy checker must flag missing permissions per contract.

### Diagnostics

Assert codes and source spans rather than matching message text alone:

~~~java
assertThat(result.diagnostics())
    .extracting(Diagnostic::code)
    .contains("UNKNOWN_PROPERTY");
~~~

Wording of messages may change, whereas diagnostic codes should remain stable for tooling.

## Testing the evaluator

The evaluator executes resolved programs against a context. Tests must cover both results and errors.

### Happy path

~~~java
@Test
void evaluatesVipDiscount() {
    var context = context(
        customer("GOLD"),
        order(new BigDecimal("1500000.00"))
    );

    var result = harness.evaluate(VIP_RULE, schema, context);

    assertThat(result.success()).isTrue();
    assertThat(result.value())
        .isEqualTo(new BigDecimal("150000.0000"));
}
~~~

Expected scale depends on the DSL's arithmetic policy; tests must reflect the defined contract.

### Boundary values

For condition `total >= 1,000,000`, test:
- 999,999.99.
- 1,000,000.00.
- 1,000,000.01.
- Zero.
- Negative values if permitted by the domain.
- Null or missing total.

### Boolean evaluation

Test short-circuiting if promised by the DSL:
- `false AND expression` must not evaluate `expression`.
- `true OR expression` must not evaluate `expression`.

If expressions can have side effects, test that evaluation order matches semantics. If the DSL requires guards to be pure, the analyzer should reject side-effecting functions in conditions.

### Evaluation errors

Test division by zero, missing functions, invalid casts, recursion limits, and host exceptions. The runtime must return structured errors without crashing the host process.

### Isolation between executions

Run the same compiled rule against two different contexts. Results must not share variables or state across invocations. If the evaluator caches mutable frames on the compiled program, concurrency tests will catch the bug.

### Cancellation and timeouts

Inject a cancellation token and deterministic clock. Confirm the evaluator halts per policy, frees resources, and returns the right status.

## Testing diagnostics

Diagnostics are part of the DSL's API. They are consumed by the CLI, IDE, CI, and host application.

A diagnostic model may include:

~~~text
Diagnostic
  code
  severity
  message
  sourceId
  startOffset
  endOffset
  relatedInformation[]
  suggestedFix
~~~

### Stable codes

Test codes such as `SYNTAX001`, `UNKNOWN_SYMBOL`, `TYPE_MISMATCH`, or `RUNTIME_TIMEOUT`. Avoid making tests depend wholly on message wording.

### Source spans

Verify start/end offsets for:
- Erroneous tokens.
- Unresolved identifiers.
- Function calls with wrong arguments.
- Type-mismatched expressions.
- Runtime errors tied to call sites.

### Related information

For duplicate declarations, a diagnostic can point to both the first and second declarations. Tests verify related locations.

### Severity

Warning, error, and fatal must be distinguished. CI may enforce severity thresholds, so severity changes are also behavior to test.

### Serialization

If diagnostics are returned over JSON or LSP, test schema and field compatibility. Never serialize internal exceptions or secrets.

## Testing host integration

Host integration verifies the DSL connects properly to application services.

### Context mapping

Construct authenticated principals, tenants, and domain objects via host fixtures. Run the DSL and confirm context maps accurately. Never let DSL source spoof principals or tenants.

### Function bindings

Register host functions:

~~~java
registry.register(
    "customer.isActive",
    (Customer customer) -> customer.isActive()
);
~~~

Test signatures, overloads, null handling, exception mapping, and permissions. If a function has side effects, include metadata and test idempotency/transactions.

### Repository integration

If the DSL reads databases, test against a matching database engine to verify queries, transactions, type mappings, and tenant filters. In-memory databases fit only when tested behavior does not depend on engine differences.

### Transactions

If the DSL invokes multiple host actions in a transaction, test commit and rollback. If actions call external services, test compensation or outbox patterns rather than assuming database rollback reverts external side effects.

### Event integration

Verify outgoing events are published only per commit policy, payloads match schemas, and duplicate events follow the idempotency contract.

### Authorization

Test both authorized and unauthorized principals. Unauthorized actions must never invoke host services. If the policy service is unavailable, sensitive actions must fail closed per contract.

### Error mapping

The host must map DSL diagnostics into API responses or domain errors. Never return raw stack traces or secrets.

## Property-based testing

Traditional unit tests use a handful of concrete inputs. Property-based testing generates many inputs to verify general properties.

Useful properties include:

### Parse-print-parse

If the DSL has a formatter:

~~~text
parse(source) -> AST
format(AST) -> normalizedSource
parse(normalizedSource) -> AST2
~~~

`AST` and `AST2` must be equivalent under canonical representation.

### Deterministic evaluation

For pure expressions and identical context, repeated evaluations must yield identical results.

### Constant folding equivalence

If an optimizer folds constant expressions, results before and after optimization must match.

### Numeric invariants

For money domains, check rounding and precision rules. Avoid overly broad properties if semantics do not guarantee associativity of operations.

### No crashes

For arbitrary bounded inputs, lexer/parser must return tokens/AST/diagnostics or a resource-limit result, never crash or hang indefinitely.

### Bounded generators

Generators should bound:
- Expression depth.
- Token count.
- String length.
- Collection size.
- Numeric range.
- Recursion.
- Execution budget.

Property-based tests must save the seed upon failure for reproducibility.

## Golden tests and regression corpus

Golden tests store expected outputs for representative sources or behaviors.

### Fixture organization

~~~text
fixtures/
  valid/
    simple-rule.dsl
    nested-expression.dsl
  invalid/
    missing-brace.dsl
    unknown-property.dsl
  semantic/
    decimal-boundary.dsl
    null-condition.dsl
golden/
  ast/
  diagnostics/
  evaluation/
~~~

### Golden AST

Save canonical ASTs to detect parser changes. Do not snapshot internal object serialization if the format is unstable.

### Golden diagnostics

Save codes, severities, spans, and message templates. If messages are localized, snapshots should use a fixed locale or assert only contract fields.

### Golden execution

Save input contexts and expected results. For actions, save expected side-effect records in a fake host service or database fixture.

### Regression from bug reports

Every fixed bug should have a reproducing test. Fixtures should describe the bug and expected behavior to prevent regressions.

### Reviewing snapshots

Never auto-update golden outputs when tests fail. Reviewers must determine whether a difference is an intended behavior change or a regression.

## Compatibility testing

When the DSL supports multiple language/runtime versions, the test suite must run legacy corpora on candidate runtimes.

### Source compatibility

Store source fixtures by version and verify parsing/compilation.

### Semantic compatibility

Run identical sources and inputs on old and new runtimes, comparing results, error categories, and side effects against the contract.

### Host API compatibility

Verify function signatures, return types, permissions, and transaction behavior.

### Artifact compatibility

Load old AST/bytecode/plan formats if supported; otherwise confirm the runtime rejects them with a clear diagnostic or rebuilds from source.

### Migration tests

Run migration tools, parse migrated source, compare semantics, and run the tool a second time to verify idempotency.

## Testing security and resource limits

A DSL may receive source from users or tenants. Tests must treat source as untrusted input.

### Input abuse

Test:
- Oversized source.
- Deeply nested expressions.
- Very long string literals.
- Excessive identifiers.
- Import cycles.
- CPU-heavy regexes if regexes are supported.
- Recursive functions.
- Oversized collections.

The runtime must bound parse depth, execution time, memory, and recursion.

### Permission boundaries

Verify unauthorized users cannot invoke host actions, read secrets, or access other tenants.

### Sandbox

If the DSL has commands/plugins/scripts, verify filesystem, network, and process isolation in a safe test environment.

### Injection

Never concatenate user-supplied strings directly into shell commands, SQL, or query text. Use parameter binding or structured APIs. Test payloads containing quotes, delimiters, and metacharacters.

### Secret redaction

Use fake secret markers to confirm secrets never appear in diagnostics, logs, traces, results, or unprotected caches.

### Denial of service

Test resource budgets, cancellation, and concurrency limits. One malicious source must not starve the worker pool.

## Testing concurrency and lifecycle

Runtimes are typically shared across multiple requests.

### Concurrent evaluation

Execute the same compiled program across multiple concurrent contexts. Results must remain independent and deterministic for pure expressions.

### Concurrent compilation

Multiple requests compiling the same module concurrently. Caches/single-flight mechanisms must never return incomplete ASTs or artifacts.

### Reload

When new source is published, new requests use the new revision; in-flight requests use pinned snapshots per contract. Never expose half-old, half-new registry state.

### Shutdown

Host shutdown must stop accepting new executions, wait for or cancel running executions, shut down thread pools, and release resources.

### Stress tests

Run mixed workloads combining parsing, compilation, evaluation, reloads, and host calls. Monitor memory, threads, connections, and latencies. Long stress tests can run separately from fast suites.

## Testing performance

Performance tests verify real-world bounds, not just functional correctness.

### Parse benchmarks

Measure:
- Small/large sources.
- AST node counts.
- Cold parses and warm caches.
- Error recovery.
- Import graphs.
- Incremental parsing if supported.

### Evaluation benchmarks

Measure simple expressions, nested expressions, function calls, and multi-rule sets. Separate DSL runtime duration from host service duration.

### Allocation and memory

Track allocation rates, retained ASTs, cache sizes, and GC. Caching can raise memory usage even while lowering parse CPU.

### Throughput and tail latency

Measure concurrency and p50/p95/p99 latencies. Never report only averages, which mask slow tail requests.

### Performance regression thresholds

CI thresholds must be wide enough to avoid flakiness on shared build machines. Serious benchmarks should run in controlled environments with baselines tracked per runtime version.

## Test data and determinism

A reliable test suite must produce reproducible results.

### Fake clocks

Inject a clock rather than calling system time directly. Tests can fix timestamps and advance clocks to test deadlines.

### Stable IDs

Use fixed fixture IDs or deterministic generators. Avoid relying on database auto-increment where unnecessary.

### Locale and timezone

Set locale/timezone explicitly. Never let tests depend on developer machine or CI runner settings.

### Database isolation

Each test needs transaction rollbacks, isolated schemas, or unique namespaces. When testing commits/outboxes, observe committed data rather than rolling back fixtures prematurely.

### External services

Use fake servers or test doubles with clear contracts for success, timeouts, retryable errors, and malformed responses. Never call production services in tests.

### Test order independence

Run tests in varied orders or in parallel to uncover shared mutable state. One test must never rely on caches or registries populated by an earlier test.

## CI pipeline for the DSL test suite

A basic pipeline:

~~~text
Checkout
   |
   v
Compile production code
   |
   v
Run lexer/parser tests
   |
   v
Run semantic/runtime tests
   |
   v
Run host integration tests
   |
   v
Run compatibility/security tests
   |
   v
Run performance smoke
   |
   v
Publish test reports
~~~

### Tiered suites

- Fast: unit and component tests on every commit.
- Integration: host/database/broker tests on pull requests or merges.
- Compatibility: version matrix on release candidates or language core changes.
- Security: negative tests and fuzz corpora on schedule or boundary changes.
- Performance: benchmarks on stable runners.

### Test reports

Reports should distinguish:
- Assertion failures.
- Test setup failures.
- Unavailable dependencies.
- Timeouts.
- Infrastructure failures.
- Skipped tests.
- Flaky retries.

Do not blindly auto-retry every failure and mark the build green. Retries can mask race conditions.

### Coverage

Line coverage reveals unexecuted code yet does not prove semantic correctness. Combine branch coverage, decision tables, mutation testing, or property tests for critical logic.

### Mutation testing

Mutation testing deliberately alters an expression or condition to see if tests catch it. If changing `>=` to `>` still passes, boundary tests are missing. Because mutation testing has high runtime cost, run it selectively.

## End-to-end test example for a DSL rule

An integration test can traverse the full pipeline:

~~~java
@Test
void vipOrderReceivesDiscountThroughHostApplication() {
    var customer = new Customer("c-1", "GOLD", true);
    var order = new Order("o-1", new BigDecimal("1500000.00"));

    var result = hostDslService.evaluate(
        "pricing.vipDiscount",
        Map.of(
            "customer", customer,
            "order", order
        )
    );

    assertThat(result.status()).isEqualTo(SUCCESS);
    assertThat(result.value())
        .isEqualTo(new BigDecimal("150000.0000"));
}
~~~

This test must initialize real host integration to verify module resolution, function registry registration, context mapping, and result return. If the host service persists data or emits events, the test must verify those side effects too.

### Negative end-to-end test

~~~java
@Test
void unknownCustomerFieldReturnsDiagnostic() {
    var source = """
        RULE invalid {
          WHEN customer.levle == "GOLD"
          THEN order.total * 0.10
        }
        """;

    var result = hostDslService.validate(source);

    assertThat(result.success()).isFalse();
    assertThat(result.diagnostics())
        .extracting(Diagnostic::code)
        .contains("UNKNOWN_PROPERTY");
}
~~~

Tests must verify the host returns structured diagnostics rather than leaking internal exceptions through the API.

### Testing unauthorized actions

If the DSL has host actions, construct a principal lacking permission and verify the action is never called. Asserting only a `DENIED` response is insufficient; check that no side effects occurred.

## Practice project deliverables checklist

Project deliverables should include:

| Deliverable | Contents |
|---|---|
| Test harness | Setup for lexer/parser/runtime/host |
| Lexer tests | Tokens, literals, operators, source locations |
| Parser tests | Grammar, precedence, AST, recovery |
| Semantic tests | Name resolution, types, nulls, diagnostics |
| Evaluator tests | Results, errors, boundaries, determinism |
| Host integration tests | Context, functions, persistence, transactions |
| Golden corpus | ASTs, diagnostics, expected evaluations |
| Property tests | Invariants and generated inputs |
| Compatibility suite | Source/runtime version matrix |
| Security suite | Permissions, resource limits, injection |
| Performance suite | Parse/evaluate latency and memory |
| CI workflow | Runs suites and publishes reports |
| Documentation | How to run tests and add fixtures |

### Completion criteria

A test suite can be considered pilot-ready when:
- Supported grammar constructs have positive and negative tests.
- Operator precedence and type behaviors are tested.
- Diagnostics carry codes and source spans.
- The evaluator has boundary and null tests.
- Host context and permissions are tested.
- Tests repeat with deterministic results.
- At least one compatibility corpus exists.
- Resource limit and security tests exist for untrusted input.
- CI runs appropriate suites and generates reports.
- Every fixed bug has a regression test.

## Common mistakes when writing a DSL test suite

### Testing only the happy path

Simple valid sources miss malformed input, nulls, boundaries, and concurrency. Include both positive and negative tests.

### Asserting only parse success

The AST may have the wrong structure while the parser still returns success. Assert node shapes or canonical representations.

### Tests coupled to message text

Messages may be edited or translated. Use diagnostic codes, severities, and source spans as the primary contract.

### Mocking the boundary under test

Mocking the entire host adapter skips verifying transactions, type mapping, or dependency injection. Keep real implementations at the tested boundary.

### Using sleep in async tests

Sleeps make tests slow and flaky. Use futures, latches, deterministic schedulers, or fake clocks.

### Not testing nulls and precision

These are frequent sources of regressions in business DSLs. Define semantics and build boundary fixtures.

### Unintentionally invalid test fixtures

Domain objects violating invariants can fail tests before the DSL runs. Use fixture builders and construct invalid cases deliberately.

### Overly detailed golden snapshots

Snapshotting internal IDs or timestamps produces noisy diffs. Snapshot only stable representations.

### Failing to isolate caches and registries

Leftover state from earlier tests creates order-dependent results. Use isolated namespaces or controlled resets.

### Ignoring side effects

A right return value does not prove database or event behavior is right. Assert host state and external boundaries.

### Not saving property test seeds

Unreproducible random failures reduce the value of property testing. Log seeds and inputs on failure.

### No owner for fixtures

When the grammar changes, fixtures need reviewed updates. Never blindly delete old tests just to pass the build.

## Project execution workflow

Can be implemented in steps:

1. **Define contracts:** document grammar, types, nulls, errors, evaluation, and host behaviors to support.
2. **Choose sample DSL:** create representative rules for success, boundary, and invalid cases.
3. **Set up the test harness:** inject schemas, clocks, registries, contexts, and resource limits.
4. **Write lexer tests:** tokens, literals, escapes, comments, Unicode, and source locations.
5. **Write parser tests:** AST shape, precedence, syntax errors, and recovery.
6. **Write semantic tests:** name resolution, types, overloads, nullability, and diagnostics.
7. **Write evaluator tests:** arithmetic, Booleans, boundaries, exceptions, and isolation.
8. **Write host integration tests:** context, function bindings, databases, transactions, and authorization.
9. **Build the golden corpus:** ASTs, diagnostics, results, and regression fixtures.
10. **Add property/fuzz tests:** invariants, malformed source, and resource limits.
11. **Add compatibility tests:** source versions, host APIs, and artifacts.
12. **Add security/performance tests:** permissions, injection, memory, latency, and concurrency.
13. **Integrate CI:** tiered suites, reporting, timeouts, and environment pinning.
14. **Establish regression workflow:** every bug gets a reproducing test; every golden update requires review.
15. **Evaluate pilot:** monitor flaky rates, test duration, defect escapes, and suite maintenance cost.

## Conclusion

Writing a test suite for a DSL requires testing the entire journey from source text to results inside the host application. The lexer and parser need positive/negative fixtures; the semantic analyzer needs tests for types, name resolution, and diagnostics; the evaluator needs boundary, null, precision, determinism, and error tests. Host integration must verify context, permissions, transactions, persistence, and side effects.

A sustainable suite combines unit/component tests, a golden corpus, property-based testing, compatibility tests, security tests, and performance tests. The test harness must be deterministic, fixtures isolated, and diagnostics backed by stable codes. CI should tier tests by duration and risk while preserving regression tests for every fixed bug.

When the test suite is treated as part of the language contract, the team can evolve the parser, runtime, and host integration with clear evidence that supported behavior stays intact. This is the foundation for evolving a DSL across versions without relying on manual checks or a handful of happy-path examples.
