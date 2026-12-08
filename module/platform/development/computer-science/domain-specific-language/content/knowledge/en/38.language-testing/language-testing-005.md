# Golden Tests

## 1. What Is a Golden Test in DSL Testing?

In a Domain-Specific Language (DSL) platform, **golden testing** is a testing technique that compares the actual output of a compiler, parser, formatter, validator, or runtime against a previously saved and reviewed reference output.

The reference output is commonly called a golden file, expected output, baseline, or approved snapshot. It records the expected behavior for a specific input.

For example, a policy DSL:

~~~text
policy "Discount"
  when order.total >= 1000000
  then order.discount = 0.05
~~~

A golden test can store the token stream produced by the lexer, the AST or intermediate representation, diagnostics and source ranges, semantic analysis results, generated code or artifacts, formatter output, or runtime output.

When the test runs, the system generates new output and compares it against the reference file. If they differ, the test reports a diff so the developer can determine whether the change is a bug or an intentional change requiring a baseline update.

Golden testing is especially useful when output has a large structure or many details that must be verified simultaneously, such as AST dumps, generated source, diagnostics, serialized workflows, or reports.

## 2. What Problem Do Golden Tests Solve?

A DSL typically has multiple transformation layers:

~~~text
DSL source
    |
    v
Lexer
    |
    v
Tokens
    |
    v
Parser
    |
    v
AST
    |
    v
Semantic analysis
    |
    v
IR / execution plan
    |
    v
Generator or runtime
    |
    v
Output
~~~

A small change in a grammar or generator can alter many downstream outputs. If tests check only a few Boolean assertions, they may miss missing or misordered AST nodes, shifted source ranges, missing diagnostic codes or severities, unintended generated code changes, comments stripped by the formatter, or altered runtime outputs.

Golden tests capture all or a meaningful subset of the output to catch regressions across a broader surface.

### 2.1 Comparison Example

Input:

~~~text
let total = price * quantity
~~~

Expected AST:

~~~text
LetDeclaration
  name: total
  initializer:
    BinaryExpression
      operator: MULTIPLY
      left: Identifier(price)
      right: Identifier(quantity)
~~~

A fresh AST is produced during the current run. If the parser accidentally changes precedence or emits a different node, the diff reveals the exact change.

## 3. Golden Tests, Snapshot Tests, and Unit Tests

These techniques overlap, though their purposes are not identical.

| Technique | How it verifies | Best suited for |
|---|---|---|
| Unit test | Assertions on specific behavior or values | Small logic, invariants, and edge cases |
| Integration test | Verifies multiple components working together | Compiler pipeline, runtime, and host APIs |
| Golden test | Compares output against reviewed reference files | Large outputs, structures, and diagnostics |
| Snapshot test | Saves snapshot then compares in subsequent runs | UI trees, serialized objects, outputs |
| Property-based test | Checks properties across automatically generated inputs | Invariants, parsers, and serializers |
| Fuzz test | Generates unusual inputs to find crashes or bugs | Lexer, parser, and runtime boundaries |

Golden testing is typically a form of snapshot or approval testing with an explicit baseline management workflow. Terminology varies across frameworks.

### 3.1 When to use golden tests?

- Output spans multiple lines or has nested structure.
- Results require visual inspection during review.
- One change can affect multiple parts of the output.
- You want to keep long-term regression examples.
- Output can be made deterministic or unstable parts normalized.

### 3.2 When not to rely solely on golden tests?

Golden tests do not replace assertions for critical invariants. A large snapshot can change across many lines without specifying which business rule must hold.

For example, testing a fee calculation should include explicit assertions for values, rounding, and limits. Golden files can supplement it to inspect full reports.

## 4. Structure of a Golden Test

A test typically consists of four parts:

1. **Input fixture:** DSL source, configuration, or input data.
2. **Test operation:** compiler, formatter, analyzer, or runtime invocation.
3. **Expected baseline:** saved reference output.
4. **Comparison:** check and diff upon mismatch.

~~~text
fixtures/
  valid-discount/
    input.dsl
    expected.ast.txt
    expected.diagnostics.txt
    expected.generated.java
~~~

A test can use one expected file or multiple files across phases.

### 4.1 Inputs must be self-contained

Input fixtures should be self-contained or declare dependencies explicitly. Avoid relying on local user files, working directory specifics, or changing network data.

### 4.2 Baselines are reviewed artifacts

Expected files are part of the test contract. They must be reviewed like code, tracked in version control, and have clear reasons when modified.

### 4.3 Diffs must be actionable

When failing, tests should show the related input file, expected and actual results, differing lines or paths, how to rerun the test, and how to generate a candidate baseline if supported by the framework.

## 5. Choosing Which Outputs to Make Golden

Not every internal value is suitable for storing as a baseline.

### 5.1 Lexer output

Token kind, lexeme, channel, and source range can be snapshotted:

~~~text
LET           "let"       1:1-1:4
IDENTIFIER    "total"     1:5-1:10
EQUALS        "="         1:11-1:12
NUMBER        "10"        1:13-1:15
~~~

Useful when modifying the lexer, comment handling, escape sequences, or Unicode behavior.

### 5.2 Parser output

AST dumps reveal node types, child order, operator precedence, and source ranges.

### 5.3 Semantic diagnostics

Golden files can store codes, severities, messages, source ranges, and related locations.

### 5.4 Intermediate representation

IR or execution plans fit when testing compiler lowering, dependency graphs, or optimizations.

### 5.5 Generated code

Comparing generated source code catches changes in templates, imports, naming, escaping, and ordering.

### 5.6 Formatter output

Formatters usually have deterministic text output, making them ideal for golden testing.

### 5.7 Runtime results

Decisions, event sequences, or serialized outputs can be saved. Strip timestamps and random identifiers if not part of the contract.

### 5.8 Avoid snapshotting every internal detail

Snapshotting too many private details causes harmless refactors to generate hundreds of diffs. Only golden outputs that are stable and meaningful to consumers or protect contracts.

## 6. Organizing Fixture Directories

A manageable layout:

~~~text
src/test/resources/golden/
  lexer/
    unicode-identifiers/
      input.dsl
      expected.txt
  parser/
    operator-precedence/
      input.dsl
      expected.ast
  diagnostics/
    unknown-symbol/
      input.dsl
      expected.txt
  formatter/
    nested-blocks/
      input.dsl
      expected.dsl
  generator/
    discount-policy/
      input.dsl
      expected.java
~~~

### 6.1 Name by behavior

Fixture names should describe the scenario or rule, such as `operator-precedence`, `missing-required-field`, or `unicode-source-range`. Avoid generic names like `test1`, `sample2`, or `output-final`.

### 6.2 One fixture, one clear goal

Small fixtures keep diffs readable and isolate regressions. A large end-to-end fixture remains useful, though it should not be the only way to test every phase.

### 6.3 Use meaningful extensions

Keep inputs as `.dsl`, ASTs as `.ast.txt`, generated sources as `.java`, and diagnostics as `.txt` so editors apply appropriate syntax highlighting.

### 6.4 Metadata when needed

Metadata such as test ID, phase, options, or schema version can live in test code or a separate metadata file. Avoid embedding unnecessary metadata into expected outputs.

## 7. Writing Golden Tests in Java

Simple JUnit example:

~~~java
class ParserGoldenTest {
    @Test
    void parsesOperatorPrecedence() throws Exception {
        String source = readFixture("parser/operator-precedence/input.dsl");

        AstNode ast = parser.parse(source);
        String actual = AstPrinter.print(ast);
        String expected = readFixture(
            "parser/operator-precedence/expected.ast"
        );

        assertEquals(expected, actual);
    }
}
~~~

This test is easy to follow, though it needs explicit encoding, newline, and diff handling.

### 7.1 Extracting helpers

A helper can read UTF-8 and normalize line endings per policy:

~~~java
String readFixture(String path) throws IOException {
    try (InputStream input = getClass()
            .getResourceAsStream("/golden/" + path)) {
        if (input == null) {
            throw new FileNotFoundException(path);
        }
        return new String(input.readAllBytes(), StandardCharsets.UTF_8);
    }
}
~~~

### 7.2 Structural comparison

If output is JSON or a tree, you can parse both expected and actual and compare structures instead of raw text. However, decide whether key ordering, whitespace, or serialization details matter.

### 7.3 Failure messages

Use an assertion library with clean diffs or generate a unified diff so reviewers see which parts changed.

### 7.4 Avoid execution-order dependencies

Each test should instantiate fresh parser/runtime state or reset state explicitly. Do not share a mutable registry across fixtures if execution order could alter output.

## 8. Determinism: A Critical Requirement

Golden tests are stable only when the same input and contract produce identical output.

Common sources of nondeterminism:

- Current timestamps.
- UUIDs or random numbers.
- Map/set iteration order.
- Filesystem traversal order.
- Default locale and timezone.
- Machine-specific absolute paths.
- Environment versions or metadata.
- Thread scheduling.
- Network responses.
- Compiler/JDK versions.

### 8.1 Stable ordering

If output order is significant, define sort keys and tie-breakers. Do not rely on unguaranteed iteration order.

### 8.2 Inject clocks

Instead of reading the system clock directly, pass a fixed `Clock` in tests:

~~~java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-01-15T10:00:00Z"),
    ZoneOffset.UTC
);
~~~

### 8.3 Inject random sources

If an algorithm needs randomness, use a fixed seed in tests or inject a deterministic generator to produce reproducible results.

### 8.4 Isolate network calls

Do not call live services in golden tests. Use fakes, stubs, or versioned response fixtures.

### 8.5 Pin toolchains when needed

If output depends on compiler/JDK versions, test environments should pin versions or record versions in metadata to explain differences.

## 9. Normalizing Output Before Comparison

Some differences carry no contract meaning. You can normalize before saving or comparing golden files:

- Normalize CRLF and LF.
- Use UTF-8 consistently.
- Replace absolute paths with placeholders.
- Normalize timestamps if timestamps are not the output under test.
- Sort collections if the contract does not mandate order.
- Strip memory addresses or process IDs.

### 9.1 Normalization must be intentional

Do not normalize away meaningful differences. If diagnostic ordering is part of the contract, do not sort diagnostics just to stabilize tests.

### 9.2 Path normalization

Windows and Linux use different path separators. Represent paths with standard forward slashes in golden files if path formatting is not the behavior under test.

### 9.3 Whitespace

Formatter golden tests typically must preserve whitespace because that is the output under test. Parser AST golden tests may ignore source whitespace if irrelevant to the source mappings being tested.

### 9.4 Unicode

Do not automatically normalize Unicode NFC/NFD if DSL semantics or source offsets depend on original code point sequences. Normalization rules must match the contract.

### 9.5 Redaction

Never store secrets or real data in golden files. Use synthetic fixtures and stable placeholders.

## 10. Golden Tests for Lexers and Parsers

The lexer and parser form the DSL's foundation, so golden tests catch broad regressions.

### 10.1 Lexer cases

Create fixtures for keywords and identifiers, integers/decimals/exponents, string escapes, single-line and multiline comments, Unicode identifiers, newlines and continuations, error tokens, and source ranges.

### 10.2 Parser cases

Fixtures should include operator precedence, associativity, nested expressions, blocks and scopes, optional syntax, error recovery, missing delimiters, and ambiguous grammars.

### 10.3 Stable AST printers

The AST printer should produce a deterministic format. Omit object identity, hash codes, or memory addresses from output.

### 10.4 Source ranges

When testing ranges, golden files must follow clear conventions: zero-based vs. one-based offsets, end-exclusive vs. end-inclusive, UTF-16 vs. code points.

### 10.5 Error recovery

The parser can continue after errors and build a partial AST. Golden tests capture both diagnostics and preserved nodes.

## 11. Golden Tests for Diagnostics

Diagnostics are critical output for editors, CLIs, and build tools.

A diagnostic may contain:

~~~text
ERROR DSL1021: Unknown symbol 'custmer'
  at examples/order.dsl:4:12-4:19
  suggestion: customer
~~~

Golden tests can protect diagnostic codes, severities, messages, source URIs/ranges, related information, suggested fixes, and diagnostic ordering if specified by contract.

### 11.1 Are messages stable?

If messages are user-facing text, wording updates may be valid. Codes, ranges, and arguments can be snapshotted separately while testing message wording in another layer.

### 11.2 Localization

If diagnostics are translated, do not let golden files depend on machine locale. Pin a fixed locale or separate content tests from localization tests.

### 11.3 Do not mask new diagnostics

Normalizers should not strip newly emitted diagnostics simply because ordering or wording changed. An extra diagnostic can signal a regression or a contract change needing review.

## 12. Golden Tests for Semantic Analysis and IR

Semantic analysis can produce symbol tables, type information, dependency graphs, or execution plans.

### 12.1 Symbol tables

Golden output can display:

~~~text
Scope: module
  symbol: calculateDiscount
  kind: FUNCTION
  type: (Money, CustomerTier) -> Percentage

Scope: rule Discount
  symbol: order
  kind: VARIABLE
  type: Order
~~~

### 12.2 Type resolution

Test overloading, generic types, nullable types, implicit conversions, and type errors.

### 12.3 Dependency graphs

Graphs can be snapshotted in deterministic node/edge order to detect missing dependencies or new cycles.

### 12.4 IR

IR golden files are helpful when the compiler has optimizations or multi-step lowering. Snapshot stable fields meaningful to the backend.

### 12.5 Avoid locking onto implementation details

If IR is purely an internal detail that changes frequently, prefer testing semantic results or public execution plans over dumping full internal objects.

## 13. Golden Tests for Code Generation

Code generators often emit multiple files and long outputs, making them ideal for golden tests.

### 13.1 Generated sources

Save expected files with matching extensions so diffs and syntax highlighting remain readable.

~~~text
generator/
  simple-policy/
    input.dsl
    expected/
      DiscountPolicy.java
      PolicyMetadata.json
~~~

### 13.2 Multi-file outputs

Compare file sets by relative path and content. Detect both extra and missing files.

### 13.3 Import and declaration ordering

If the generator orders imports or declarations, define a deterministic ordering rule.

### 13.4 Escaping

Fixtures should check quotes, backslashes, newlines, Unicode, and special characters when turning DSL strings into target source code.

### 13.5 Generated comments

If output headers contain timestamps or build IDs, inject fixed values or strip non-contract fields.

### 13.6 Compile generated code

Golden comparison confirms text matches the baseline. It does not prove generated code compiles or runs properly. Combine with compilation and integration tests for important artifacts.

## 14. Golden Tests for Formatters

Formatters are a classic use case for golden tests because the output itself is text.

Input:

~~~text
policy "Discount"{
when order.total>1000 then order.discount=0.05
}
~~~

Expected:

~~~text
policy "Discount" {
  when order.total > 1000
  then order.discount = 0.05
}
~~~

### 14.1 Idempotence

Formatters should generally satisfy:

~~~text
format(format(source)) == format(source)
~~~

Golden tests check specific outputs; unit/property tests verify idempotence across varied inputs.

### 14.2 Comment preservation

Test leading file comments, trailing comments, inline expression comments, and block comments.

### 14.3 Blank lines and indentation

Golden files allow reviewing exact changes to indentation, line breaks, and spacing.

### 14.4 Formatting must not alter semantics

Parse source before and after formatting and compare the semantic model or AST stripped of source trivia.

## 15. Golden Tests for Runtimes and Workflows

Runtimes can return results, event sequences, or traces.

Example:

~~~text
Execution result:
  status: COMPLETED
  decision: APPROVE
  actions:
    - ReserveInventory
    - ChargePayment
    - GenerateInvoice
~~~

### 15.1 Event sequences

Snapshotting event sequences catches workflow ordering changes. Do this only when ordering is part of the contract.

### 15.2 Decision outputs

Golden tests can store outcomes and reason codes for representative rule sets.

### 15.3 Side effects

Never call live systems just to generate golden outputs. Use fake host services and record commands/events emitted by the runtime.

### 15.4 Time and retries

Inject fake clocks and schedulers so output does not depend on wall-clock execution time.

### 15.5 Concurrency

If the runtime processes concurrently, avoid snapshotting arbitrary completion orders unless that order is guaranteed. You can snapshot dependency graphs or canonicalized result sets.

## 16. Text Comparison vs. Structural Comparison

Choose a comparator suited to the output.

### 16.1 Exact text comparison

Character-by-character comparison. Fits formatters, generated source, and outputs where whitespace is significant.

### 16.2 Line-based comparison

Line-by-line comparison producing readable unified diffs. Still preserves intra-line whitespace differences.

### 16.3 Structured comparison

Parse JSON/XML/YAML or AST dumps into structures and compare fields. Object key order can be ignored if the format does not specify order.

### 16.4 Semantic comparison

Compare meaning rather than serialization. For instance, compare two ASTs after stripping source trivia, or compare dependency sets regardless of order.

### 16.5 Canonical serialization

If structured output must be saved as text, a canonical serializer can normalize key order, number formatting, and whitespace prior to saving.

### 16.6 Avoid overly permissive comparators

Comparators that ignore too many fields let regressions slip through. Every ignored field needs a clear justification.

## 17. Workflow for Updating Golden Files

When a test fails because actual differs from expected, do not automatically accept the new output.

Update workflow:

1. Rerun the specific test to confirm the diff is deterministic.
2. Inspect the input fixture and current expected output.
3. Read the diff of the actual output.
4. Determine whether the change is a regression or an intentional new behavior.
5. If a regression, fix the implementation and keep the baseline.
6. If intentional, update the expected file.
7. Review the entire diff as part of the code change.
8. Run related tests to confirm no other behavior broke.
9. Document the update rationale if the diff is large or changes a contract.

### 17.1 Approval mode

Some frameworks generate candidate snapshots on test failure and require developer approval. Candidates should never automatically become baselines in CI.

### 17.2 Avoid blind batch updates

Global update commands can mask regressions if developers run updates without reading diffs.

### 17.3 Baseline reviews

Reviewers need to see both code changes and golden diffs. Large generated code changes should be explained, not merely dismissed as updated snapshots.

### 17.4 Removing obsolete fixtures

When a feature is removed, remove corresponding inputs and expected files alongside the code change. Do not leave dead fixtures cluttering the suite.

## 18. Reading Diffs Effectively

Clear diffs help pinpoint root causes quickly.

### 18.1 Unified diffs

Example:

~~~diff
-  discount = 0.05
+  discount = 0.10
~~~

### 18.2 Context lines

Show a few lines before and after each difference to understand surrounding structure.

### 18.3 Path-level diffs

For multi-file generators, explicitly report which files were added, deleted, or modified.

### 18.4 Large diffs

If an entire file changes due to newlines or serializer changes, diagnose the root cause before reviewing line-by-line.

### 18.5 Noisy diffs

A formatter change can produce many diff lines. Supplement with semantic diffs while retaining exact golden checks when formatting is a contract.

## 19. Baseline Management and Version Control

Golden files are normally committed alongside test code.

### 19.1 Git history

Git tracks when baselines changed, by whom, and in which commit. This aids regression hunting.

### 19.2 Review ownership

Golden files represent compiler/runtime contracts. Large changes may require reviewers familiar with the grammar, generator, or semantics.

### 19.3 Baselines are not arbitrary outputs

Never update baselines just to pass CI. Understand the root cause and confirm the new output is correct.

### 19.4 Branch consistency

Merging a grammar-change branch with a formatter-change branch can cause conflicts in expected files. Resolve based on final intended behavior and rerun tests.

### 19.5 Binary golden files

For images, archives, or binary artifacts, text diffs are unhelpful. Use checksums, metadata comparisons, or specialized visual diffs. Avoid snapshotting large binaries when checking a few attributes suffices.

## 20. Golden Tests and Regression Testing

Golden testing is a regression testing tool. It preserves accepted behavior across compiler or runtime changes.

### 20.1 Regression fixtures

When a bug is discovered, create a fixture reproducing it along with the fixed expected output. The fixture prevents the bug from returning.

### 20.2 Bugs need proper assertions

If a bug involves calculations, add explicit assertions for numeric results or invariants rather than only a broad snapshot.

### 20.3 Representative fixture sets

Select inputs covering grammar boundaries, type system rules, diagnostics, backends, and past bug scenarios.

### 20.4 Golden suites do not prove absolute correctness

An existing baseline might itself contain a bug. Golden tests prove output has not changed unexpectedly relative to the baseline; they do not prove the baseline conforms to the specification.

## 21. Speed and Scalability of Golden Suites

As fixture counts grow, suites must be organized to execute efficiently.

### 21.1 Splitting by phase

Separate lexer, parser, semantic, formatter, generator, and runtime suites for isolated execution and debugging.

### 21.2 Parallel execution

Tests can run in parallel if fixtures are read-only, temporary outputs are isolated, and the compiler/runtime uses no shared mutable state.

### 21.3 Incremental selection

CI can select relevant suites when modifying the lexer, grammar, or generator, while still running the full suite at appropriate checkpoints.

### 21.4 Size limits

Oversized golden files are hard to review and bloat the repository. Split fixtures by behavior or use structured assertions where full snapshots are unnecessary.

### 21.5 Caching

If tests cache outputs, cache keys must include inputs, compiler version, options, and dependencies affecting results.

## 22. Golden Tests in CI/CD

Golden tests normally run automatically on pull requests and release pipelines.

~~~text
Pull request
    |
    v
Compile test sources
    |
    v
Run golden suite
    |
    v
Compare expected / actual
    |
    +---- match ----> Pass
    |
    +---- mismatch --> Publish diff and fail
~~~

### 22.1 CI does not auto-approve

Pipelines should report mismatches and save diffs/artifacts. Baseline updates require reviewed code changes.

### 22.2 Fixed environments

Pin JDK, locale, timezone, and output-affecting dependencies. If tests are designed to be portable, still run them on all supported operating systems.

### 22.3 Failure artifacts

Save actual outputs and diffs for developers to download. Avoid printing sensitive data into CI logs.

### 22.4 Pull request reviews

Reviewers should inspect expected file changes alongside source changes. Golden diffs are part of the behavioral change.

### 22.5 Release gates

Golden suites can act as a release gate for compiler, plugin API, or runtime behavior. Combine with other test types to verify correctness and security.

## 23. Security and Data in Golden Fixtures

Golden files live in the repository and can persist for a long time.

### 23.1 Avoid production data

Create synthetic data with the same structure and edge cases. Do not copy database dumps or customer payloads into fixtures.

### 23.2 Secret scanning

Golden files still need scanning for tokens, passwords, private keys, and credentials.

### 23.3 Paths and environments

Avoid saving real usernames, home directories, or hostnames unless needed. Use relative workspaces and placeholders.

### 23.4 Executable outputs

Generated code inside fixtures should not be automatically executed just because it resides in test resources. The test harness must control which artifacts get compiled or run.

### 23.5 Untrusted fixtures

If fixtures come from external contributors, treat them as untrusted input. Enforce resource limits and block access to real systems.

## 24. Common Mistakes

### Auto-approving all snapshot mismatches

Regressions quietly become the new baseline without anyone noticing.

**Remedy:** review diffs and require justifications for major changes.

### Snapshotting entire internal objects

Harmless implementation refactors cause hundreds of golden files to change.

**Remedy:** choose stable boundaries and outputs meaningful to consumers.

### Failing to control nondeterminism

Tests fail flakily due to timestamps, paths, map order, or thread scheduling.

**Remedy:** inject clocks/randomness, canonicalize, and isolate environments per contract.

### Over-normalizing

Comparators discard critical differences such as diagnostic order or source ranges.

**Remedy:** normalize only parts established as non-significant.

### One fixture testing too many things

Diffs are huge and hard to diagnose.

**Remedy:** split fixtures by phase or behavior.

### Golden passes while logic is wrong

An old baseline may contain a bug, and the test only verifies the output stays unchanged.

**Remedy:** supplement with unit, property, and integration assertions for invariants.

### Failing to check for extra or missing files

The generator emits accurate content for one file while accidentally omitting another artifact.

**Remedy:** compare both the relative path set and file contents.

### Putting real data into fixtures

Repositories may leak personal data or secrets.

**Remedy:** use synthetic data and secret scanning.

## 25. Workflow for Designing a Golden Test for a DSL

When adding a golden test, you can follow these steps:

1. **Choose behavior:** identify whether lexer, parser, semantics, diagnostics, formatter, generator, or runtime needs protection.
2. **Create minimal input:** include only the syntax or scenario under test.
3. **Define the output contract:** text, AST, diagnostics, artifact set, or decision.
4. **Control the environment:** clock, locale, timezone, paths, randomness, and dependencies.
5. **Generate baseline:** run the verified implementation and save expected output.
6. **Review baseline:** confirm output matches the specification and desired behavior.
7. **Write comparator:** exact, line-based, structured, or semantic as appropriate.
8. **Check failure messages:** diffs must clearly indicate the fixture and differing parts.
9. **Add regression cases:** cover boundaries and known bugs.
10. **Run in CI:** never auto-approve baselines.
11. **Review changes:** inspect golden diffs alongside code diffs.
12. **Maintain:** prune dead fixtures, split oversized fixtures, and document rationale when baselines change.

## 26. Comprehensive Example: Golden Test for a DSL Compiler

Suppose the compiler parses, validates, and generates Java source.

### 26.1 Fixture

~~~text
golden/
  discount-policy/
    input.dsl
    expected.ast.txt
    expected.diagnostics.txt
    expected.java
~~~

Input:

~~~text
policy "Discount"
  input order: Order
  when order.total >= 1000000
  then order.discount = 0.05
~~~

### 26.2 Test pipeline

~~~java
@Test
void compilesDiscountPolicy() throws Exception {
    String source = fixture("discount-policy/input.dsl");

    CompilationResult result = compiler.compile(source);

    assertEquals(
        fixture("discount-policy/expected.ast.txt"),
        AstPrinter.print(result.ast())
    );

    assertEquals(
        fixture("discount-policy/expected.diagnostics.txt"),
        DiagnosticPrinter.print(result.diagnostics())
    );

    assertEquals(
        fixture("discount-policy/expected.java"),
        result.generatedFiles().get("Discount.java")
    );
}
~~~

### 26.3 Determinism

The compiler receives fixed configuration and clock. The generator sorts imports and declarations per documented rules. File paths in diagnostics are represented relatively.

### 26.4 When the grammar changes

If the AST changes intentionally, reviewers inspect `expected.ast.txt`. If generated Java changes unexpectedly, tests pinpoint the differing artifact and line. Do not update all expected files before understanding the cause.

### 26.5 Supplemental checks

Compile generated Java using a real compiler and run unit tests on policy behavior. Golden comparisons verify text output; integration tests confirm usability of the artifact.

## 27. Self-Check Questions

1. What is a golden test, and what role does the baseline play?
2. How do golden tests differ from unit tests and integration tests?
3. Which phases of a DSL compiler suit golden testing?
4. Why must baselines be reviewed and version-controlled?
5. When should exact text comparison be used versus structural comparison?
6. What are common sources of nondeterminism?
7. How do clock injection and random seeds stabilize tests?
8. Why must normalization be intentional?
9. Which conventions must golden tests for source ranges specify?
10. How do you snapshot multi-file generated code?
11. Why must formatter golden tests preserve whitespace?
12. How should runtime golden tests handle event ordering and side effects?
13. What steps should a golden file update workflow contain?
14. Why should CI never auto-approve new snapshots?
15. Do golden tests prove a baseline represents absolutely correct behavior?
16. How do you keep suites fast as fixture counts grow?
17. Why should production data never be placed in golden files?
18. Which scenarios require supplemental unit, property, or integration tests?
19. How do you distinguish regressions from intentional behavioral changes?
20. What should reviewers inspect when a pull request updates golden baselines?

Golden testing captures and protects critical DSL outputs across changes. When fixtures are small, baselines are reviewed, outputs are deterministic, and diffs are readable, the technique effectively catches regressions across the lexer, parser, semantic analysis, diagnostics, formatter, generator, and runtime. Baselines must be treated as part of the testing contract, not files automatically overwritten to turn tests green.
