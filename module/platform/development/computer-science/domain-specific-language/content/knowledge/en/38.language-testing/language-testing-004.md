# Semantic Testing for DSLs

A DSL program can be syntactically valid and still produce the wrong result. The parser only verifies that the input string conforms to the grammar; it does not prove that expressions are understood properly, variables resolve properly, calculations yield expected values, or business actions comply with policy.

**Semantic testing** is the process of checking the meaning and behavior of a DSL program when it is analyzed, compiled, or executed. The goal is to confirm that language rules are implemented accurately: data types, name scopes, evaluation order, operators, control flow, error handling, missing values, and observable outputs.

For example, both expressions below can parse successfully:

```text
price + tax * quantity
(price + tax) * quantity
```

However, they do not necessarily share the same meaning because precedence and grouping differ. Semantic tests must confirm that the AST or evaluation result reflects the DSL's rules accurately.

Semantic testing is especially important for DSLs because the language often encodes business rules. A small bug in the type checker, evaluator, or compiler can cause many valid programs to make wrong decisions without crashing.

## 1. Why Is Semantic Testing Different from Syntax Testing?

Syntax testing verifies that the parser accepts or rejects textual structure. Semantic testing verifies that the structure is understood and executed properly.

| Test category | Primary question | Example |
|---|---|---|
| Lexical test | Are tokens recognized accurately? | `123` is an integer literal |
| Parser test | Does structure match the grammar? | `if` has a valid block |
| Semantic test | Does the structure have valid meaning? | Variables are declared before use |
| Type test | Are types compatible? | Cannot add `String` and `Duration` |
| Evaluation test | What result does the program return? | `2 + 3 * 4` yields `14` |
| Integration test | Do components cooperate properly? | Compiler and runtime share the same semantics |

A program can pass parser tests yet fail semantic tests. For instance, the grammar might allow calling a function with any number of arguments, while the semantic analyzer must check arity and type of each argument.

### Example

```text
let quantity: Integer = 5
let unitPrice: Decimal = 12.50
let total: Decimal = quantity * unitPrice
```

This snippet can parse cleanly. Semantic tests must confirm that multiplying `Integer` by `Decimal` produces `Decimal` according to type rules, assignment is compatible, and `total` evaluates to `62.50`.

## 2. Defining Language Semantics Before Writing Tests

Tests are meaningful only when expected rules are clear. The DSL must specify semantics for the constructs it supports.

Questions that must be answered:

- In what order are expressions evaluated?
- Which operators have higher precedence?
- Does assignment return a value?
- Are variables scoped at the block, function, or module level?
- Is shadowing allowed?
- How are null and missing values handled?
- Must conditions return Boolean, or is truthiness supported?
- On a runtime error, does execution halt or continue?
- Can function calls produce side effects?
- How are integer overflow and decimal rounding handled?
- Is collection iteration order guaranteed?
- In what environment does a program run, and what permissions does it have?

If semantics are undefined, tests easily encode the test author's personal assumptions. Tests might then lock the implementation into behavior that was never agreed upon.

### Semantic contract

Each rule can be documented in the form of:

1. DSL construct.
2. Validity conditions.
3. Input and output types.
4. Behavior on boundary or missing data.
5. Observable results.
6. Diagnostic kind if invalid.

The semantic contract serves as the basis for writing unit tests, conformance tests, and documentation.

## 3. Layers of Semantic Testing

Semantic testing is not just running a program and comparing a single number. Multiple verification layers complement each other.

- **Static semantic tests:** verify name resolution, type checking, scoping, and constraints prior to execution.
- **Evaluation tests:** verify values of expressions and statements.
- **Control-flow tests:** verify branches, loops, `return`, `break`, and exceptions.
- **Runtime contract tests:** verify built-in functions, host functions, and side effects.
- **Compiler conformance tests:** compare behavior between the interpreter and generated code.
- **Property-based tests:** verify properties that hold across diverse inputs.
- **Metamorphic tests:** transform inputs or programs by rules where outputs must exhibit a defined relationship.
- **Regression tests:** retain cases that previously caused bugs.
- **Compatibility tests:** confirm semantics across language/runtime versions.

A strong test suite combines these test types according to language risk and real workloads.

## 4. Testing Name Resolution and Symbol Scope

Name resolution determines which declaration an identifier refers to.

Example:

```text
let price = 100

function quote() {
    let price = 80
    return price
}
```

If the DSL allows local variables to shadow outer variables, the result inside the function is `80`. If shadowing is forbidden, the semantic analyzer must report an error on duplicate declarations in nested scopes.

Tests should cover:

- Variables declared before use.
- Non-existent variables.
- Duplicate declarations in the same scope.
- Shadowing between parent and child scopes.
- Parameters and local variables sharing a name.
- Imports and qualified names.
- Function overloading.
- Module visibility and access modifiers.
- Symbols resolving accurately when similar names exist.

Do not check only whether a diagnostic is emitted. Tests should confirm the resolved symbol matches the expected declaration ID or source location.

### Nested scopes

```text
let status = "global"

function process() {
    let status = "local"
    if true {
        let status = "inner"
        print(status)
    }
    print(status)
}
```

If the DSL uses lexical scoping, the two `print` calls reference `inner` and `local` respectively. Tests can inspect symbol bindings or output results to verify.

## 5. Testing Type Checking

The type checker verifies expressions and operations conform to the type system.

Key cases:

- Well-typed assignments.
- Ill-typed assignments.
- Permitted implicit conversions.
- Forbidden conversions.
- Numeric promotion.
- Generic type inference.
- Function argument and return types.
- Nullable and optional values.
- Collection element types.
- Union or sum types.
- Enum compatibility.
- Type narrowing after conditionals.
- Overload resolution.

Example:

```text
let count: Integer = 10
let label: String = "items"
let result = count + label
```

If the DSL does not define addition between `Integer` and `String`, the type checker must reject the expression and pinpoint the relevant location. Do not wait until runtime to catch errors determinable statically.

### Stable diagnostics

Tests should check diagnostic code, severity, source range, and expected types. Avoid comparing entire messages literally if messages may be localized or refined for UX.

## 6. Testing Operator Semantics

Each operator needs defined semantics for supported types.

Numeric example:

```text
7 + 3
7 - 3
7 * 3
7 / 3
7 % 3
```

Define:

- Whether integer division returns `Integer` or `Decimal`.
- Whether division by zero raises an exception or diagnostic.
- Whether overflow wraps, traps, or uses big-number types.
- What precision and rounding mode `Decimal` uses.
- NaN comparisons if floating point is supported.
- Whether object equality compares identity or value.
- Whether string comparison is case-sensitive.
- Whether null equality follows two-valued or three-valued logic.

### Precedence and associativity

Example:

```text
2 + 3 * 4
20 - 5 - 2
2 ** 3 ** 2
```

Tests must confirm multiplication runs before addition, subtraction associates left if specified, and exponentiation associates according to documented semantics.

Both AST shape and evaluation results can be verified. Checking both catches either a parser generating a wrong AST or an evaluator misinterpreting the AST.

## 7. Testing Booleans and Short-Circuiting

Logical operators commonly have short-circuit semantics.

Example:

```text
false and expensiveCheck()
true or fallback()
```

If `and` short-circuits, `expensiveCheck` must not be called when the left side is `false`. If `or` short-circuits, `fallback` must not be called when the left side is `true`.

Tests must verify both the final value and the function call count. This matters when functions have costs or side effects.

### Truth table

| A | B | A and B | A or B |
|---|---|---|---|
| true | true | true | true |
| true | false | false | true |
| false | true | false | true |
| false | false | false | false |

If the DSL supports `unknown` or `null`, add a three-valued logic truth table. Do not assume `unknown` behaves like `false` unless specified by the language contract.

## 8. Testing Control Flow

Control flow determines which statements run and in what order.

Constructs to test:

- `if`/`else`.
- `switch` or `match`.
- `while` and `for`.
- `break` and `continue`.
- `return`.
- `throw`/`catch` if present.
- `defer` or `finally` if supported by the DSL.
- Early exits.
- Nested control flow.

Example:

```text
let total = 0
for item in items {
    if item.disabled {
        continue
    }
    total = total + item.price
}
return total
```

Tests must verify disabled items are skipped, remaining items are summed exactly once, and `return` terminates the function.

### Unreachable code

The compiler may detect statements after `return` or impossible branches. Tests should check warnings/errors per the DSL's policy and verify exact source ranges.

## 9. Testing Function Calls and Argument Binding

Function calls involve many rules:

- Argument count.
- Positional argument order.
- Named arguments.
- Default parameter values.
- Variadic parameters.
- Generic inference.
- Overload resolution.
- Return types.
- Argument evaluation order.
- Exception propagation.

Example:

```text
function discount(price: Decimal, rate: Decimal = 0.1) {
    return price * rate
}

discount(100)
discount(price = 100, rate = 0.2)
```

Tests must verify the first call uses the default rate, the second call uses named arguments, and results have accurate types/precision.

If arguments have side effects, evaluation order must be specified. Do not leave ordering dependent on compiler implementation details.

## 10. Testing Collection and Iteration Semantics

DSLs may provide lists, sets, maps, tuples, or records. Verify:

- Element order.
- 0-based or 1-based indexing.
- Out-of-bounds indexing.
- Duplicates in sets.
- Map key equality.
- Iteration order.
- Mutation during iteration.
- Empty collections.
- Nested collections.
- Generic element types.

Example:

```text
let values = [10, 20, 30]
values[0]
values.length
```

If lists use zero-based indexing, `values[0]` is `10`. If the DSL defines different semantics, tests must reflect the specification.

### Deterministic iteration

If a map does not guarantee order, tests should not rely on iteration order. If the DSL promises insertion order or sorted order, tests must verify that contract.

## 11. Testing Null, Missing, and Optional Values

Missing data can take multiple states:

- Field does not exist.
- Field exists but is `null`.
- Optional value is absent.
- Empty collection.
- Default value applied.

Example:

```text
let a = record.optionalField
let b = record.nullableField
let c = record.missingField
```

The DSL must define which value or diagnostic each case produces.

Tests should check:

- Null dereferencing.
- Optional unwrapping.
- Null coalescing.
- Default operators.
- Equality with `null`.
- Absent/null serialization.
- Type narrowing after null checks.
- Propagation across function calls.

If `null` can propagate through expressions, tests should pinpoint where evaluation returns `null` versus where errors arise.

## 12. Testing Numeric Precision and Overflow

DSLs handling prices, taxes, rates, or finance require special attention to arithmetic.

Example:

```text
0.1 + 0.2
999999999999999999 + 1
10 / 3
```

Binary floating point may fail to represent decimal fractions accurately. If the DSL uses `Decimal`, test precision, scale, and rounding modes.

Cases to include:

- Min/max boundary values.
- Overflow and underflow.
- Exact division and remainders.
- Negative zero if supported by the type.
- NaN and infinity if floating point is supported.
- Half-up, half-even, or other rounding policies.
- Conversions between `Integer` and `Decimal`.
- Serialization round-trips.

Do not compare floating-point numbers with exact equality if the contract specifies tolerance. With exact `Decimal`, tests can compare scale and value per defined semantics.

## 13. Testing Strings, Unicode, and Locale

String semantics cover indexing, length, normalization, comparison, substrings, and formatting.

With Unicode, distinguish bytes, code points, UTF-16 code units, and grapheme clusters. One visible character may be represented by multiple code points or code units.

Test examples to use:

```text
"café"
"e\u0301"
"😀"
"ภาษาไทย"
"Tiếng Việt"
```

Questions requiring specification:

- Are canonically equivalent Unicode strings normalized?
- Does `length` return code points or UTF-16 units?
- Can indexing split inside a surrogate pair?
- Is case conversion locale-dependent or Unicode default?
- Is sorting locale-aware?
- Which Unicode classes does the regex engine support?

Do not let semantics vary by host machine locale if the DSL requires reproducible results.

## 14. Testing Date, Time, and Timezone

Date/time handling frequently causes bugs across timezone conversions, daylight saving time, or formatting.

Tests must verify:

- Dates without time.
- `LocalDateTime` without timezone.
- Instants or UTC timestamps.
- Offsets and timezone identifiers.
- Daylight saving gaps/overlaps.
- Leap days.
- Parsing/formatting.
- Comparisons and arithmetic.
- Clock injection.
- Calendar boundaries.

Example:

```text
date("2024-02-29") + 1 day
instant("2026-11-15T00:00:00Z")
```

Use a fixed clock in tests rather than the system clock. If a function returns the current time, tests must inject a clock so results are deterministic.

## 15. Testing Side Effects and Host Functions

If the DSL invokes host functions, tests must check the contract between the runtime and the application.

A function may:

- Read data.
- Write data.
- Send messages.
- Call APIs.
- Create resources.
- Return domain errors.

Tests should verify argument binding, permissions, invocation count, ordering, timeouts, and exception handling.

### Mocks and fakes

Unit tests can use fake host functions to test the evaluator without calling external systems.

Integration tests must confirm real adapters transfer data and errors per contract.

Do not replace all integration tests with mocks, because mocks may reflect test assumptions rather than real service behavior.

### Idempotency

If a function creates a side effect, retries or replays must not duplicate unintended actions. Tests must verify idempotency keys and behavior when responses are lost after the side effect completes.

## 16. Testing Error Semantics

The DSL must define which errors are compile-time errors, runtime exceptions, recoverable errors, or domain results.

Example:

```text
let result = 10 / 0
```

Questions:

- Is division by zero detected statically or at runtime?
- Can exceptions be caught?
- Do stack traces include DSL source locations?
- Are errors converted into a `Result` type?
- When an expression fails, are earlier side effects rolled back?
- Does an error in one collection element halt the entire evaluation?

Tests should verify error codes, source ranges, categories, and execution states. Message text can be checked at a level appropriate for the localization policy.

## 17. Testing Modules, Imports, and Visibility

A module system may include imports, exports, package namespaces, and visibility rules.

Cases:

- Valid module import.
- Non-existent module.
- Import cycles.
- Unexported symbols.
- Aliased imports.
- Two modules with colliding symbol names.
- Incompatible dependency versions.
- Private/public visibility.
- Re-exports if supported.

Tests should verify deterministic resolution and diagnostics pointing to the relevant import source or declaration.

## 18. Testing Macros, Templates, and Code Expansion

If the DSL supports macros or templates, expansion can transform program structure before semantic analysis.

Check:

- Argument substitution.
- Hygiene and variable capture.
- Expansion order.
- Recursive macro limits.
- Source mapping from expanded nodes back to original source.
- Errors inside macro bodies.
- Deterministic expansion.
- Disallowing expansion from creating out-of-policy constructs.

Macro hygiene is especially important. A macro must not accidentally capture or alter caller variables if semantics require hygiene.

Golden tests can store expanded ASTs or normalized outputs to catch unintended changes.

## 19. Testing Interpreter and Compiler Parity

A DSL may have an interpreter for direct execution and a compiler to emit bytecode or target code. Both execution modes must adhere to the same semantics.

One strategy is running the same input through both:

```text
source = load("pricing.dsl")
input = fixture("order-100")

interpreted = interpreter.execute(source, input)
compiled = compiler.compile(source).execute(input)

assert interpreted == compiled
```

This is a differential test. If results differ, the bug may lie in the evaluator, code generator, runtime library, or target-language mapping.

Also compare:

- Return values.
- Error categories.
- Side effect traces.
- Ordering.
- Nullability.
- Numeric precision.
- Source mapping if part of the contract.

## 20. Golden Tests and Snapshot Tests

Golden tests store expected outputs for a specific input. For a DSL, outputs can be:

- AST or normalized AST.
- Type inference results.
- Diagnostics.
- Evaluation results.
- Generated bytecode.
- Generated source.
- Execution traces.

For example, a test fixture with source and expected diagnostic:

```text
source:
    let total: Integer = "100"

expected:
    code: DSL-TYPE-001
    severity: error
    range: line 1, columns 24-29
```

Golden tests are easy to review because output changes create diffs. However, do not automatically update golden files without reviewing the cause. Wrong behavior can be accepted if golden updates go unreviewed.

Snapshots should be normalized to exclude irrelevant variations like absolute paths, timestamps, or map ordering.

## 21. Property-Based Testing

Property-based testing verifies that a property holds across many automatically generated inputs rather than only a few fixed examples.

Example properties for integer addition:

- For non-overflowing values, `a + b` must equal `b + a` if the operator is defined as commutative.
- `a + 0` must equal `a`.
- Parse/format round-trips preserve values per contract.

Properties for collections:

- List `length` after append increases by exactly one.
- Map lookup on a newly inserted key returns the inserted value.
- `filter` never produces elements failing the predicate.

### Input generators

Build input generators aligned with the DSL's type system:

- Integers in valid ranges and near boundaries.
- Decimals with varying scales.
- Strings containing Unicode and escapes.
- Empty, single-element, and multi-element lists.
- Objects with optional/null fields.
- Depth-bounded ASTs.
- Module graphs with and without cycles.

### Shrinking

When a property fails, the framework can shrink the input to yield a simpler counterexample. This aids root-cause analysis and turns the bug into a regression test.

## 22. Metamorphic Testing

In some cases, determining exact output for every input is difficult. Metamorphic testing checks relationships across multiple executions.

For example, if a filter receives an additional stricter `AND` condition, the result set must not exceed the initial set.

Relationships to check:

- Adding filter conditions does not grow results.
- Sorting twice by the same key yields the same order.
- Adding zero to an expression preserves its value.
- Parentheses do not alter results when grouping does not change.
- Alpha-renaming local variables does not change semantics.
- Inlining a pure function is equivalent to calling it.
- Interpreter and compiler return equivalent results.

Metamorphic relations must rest on actual semantics. For example, reordering two operations with side effects does not necessarily preserve results.

## 23. Fuzz Testing and Robustness Testing

Fuzz testing supplies many random or mutated inputs to find crashes, hangs, memory exhaustion, and undefined behavior.

For a DSL, you can fuzz:

- Lexer inputs.
- Parser grammars.
- AST generators.
- Type checkers.
- Macro expansion.
- Evaluators.
- Serializers/deserializers.
- Compiler output.

Fuzzing needs time, memory, and depth limits to avoid overloading the test harness itself.

### Grammar-based fuzzing

A grammar-based fuzzer generates programs according to the grammar, producing many structurally valid inputs. Mutations can be added to produce near-valid programs, testing the parser and diagnostics.

### Semantic fuzzing

A semantic-aware generator can produce ASTs valid under the type system, then mutate parts to test type errors or runtime behavior. This reaches deeper than parser fuzzing.

## 24. Regression Testing

When a semantic bug is found, create a small reproducible test and retain it permanently.

A regression fixture should include:

- Minimal DSL source.
- Input context.
- Expected result or diagnostic.
- Language version.
- Runtime/compiler version if needed.
- Reason the test exists or bug reference.

For instance, if operator precedence was wrong, keep a fixture checking both the AST and result. If a bug involved Unicode offsets, the fixture must preserve the exact triggering character and position.

Regression tests prevent old bugs from returning when the parser, optimizer, or runtime changes.

## 25. Testing Optimization Semantics

The compiler may optimize via constant folding, dead code elimination, inlining, common subexpression elimination, or loop transformations.

Every optimization must preserve semantics within permitted limits.

Example:

```text
let x = 2 * 3 + 4
```

The compiler can replace the expression with constant `10`. However, if the expression calls a function with side effects or that can throw an exception, the optimizer must not remove or reorder it arbitrarily.

Tests must compare:

- Optimizations enabled vs. disabled.
- Interpreter output vs. compiled output.
- Side effect ordering.
- Exception behavior.
- Floating-point precision.
- Source mapping.
- Performance without changing results.

### Optimization guards

Some transformations are valid only for pure expressions or specific types. The compiler must verify conditions before applying optimizations.

## 26. Testing Concurrency and State Isolation

If the runtime supports multiple concurrent executions, semantic tests must confirm that one execution's state does not leak into another.

Cases:

- Two executions share the same compiled program with different inputs.
- Mutable variables are not shared.
- Host function contexts bind the right principal.
- Caches do not return another tenant's results.
- Canceling one execution does not cancel others.
- Parallel evaluation preserves ordering contracts if any.
- Shared built-in registries are never mutated.

Tests should run multiple concurrent requests with distinct data and identities. Results should be checked per execution ID to catch cross-talk.

## 27. Testing Version Compatibility

When the language version changes, semantics may be refined or extended.

A compatibility suite can run representative programs across multiple runtime versions and compare:

- Parse acceptance.
- Type checking.
- Evaluation results.
- Diagnostics.
- Serialization.
- Built-in behavior.
- Compiler/interpreter parity.

If a change is intentional, tag expected behavior by language version and provide migration notes.

Do not force every version to return identical results if the language specification intentionally updated semantics across versions.

## 28. Test Oracles and Expected Results

One challenge in semantic testing is determining the right result (*test oracle*).

Oracle sources can include:

- The language specification.
- Formal semantics or a reference interpreter.
- Manually computed results for small fixtures.
- An independent implementation.
- Algebraic properties.
- Reviewed golden outputs.
- Results from a verified version.

Using the same implementation to both generate expected output and verify it allows tests to repeat the same bugs. For critical semantics, use an independent oracle or hand-calculated small cases.

## 29. Designing Test Fixtures and Suite Organization

Fixtures should be organized by feature or semantic rule for easy discovery and expansion.

Example layout:

```text
tests/
  semantics/
    expressions/
      precedence.dsl
      precedence.expected
    types/
      assignment-mismatch.dsl
      assignment-mismatch.expected
    scope/
      nested-shadowing.dsl
      nested-shadowing.expected
    control-flow/
      loop-continue.dsl
      loop-continue.expected
    runtime/
      null-propagation.dsl
      null-propagation.expected
  regression/
    issue-001.dsl
    issue-001.expected
```

Each fixture should be small and focused on one primary rule. End-to-end tests remain necessary but should not be the sole mechanism for verifying all semantics, because failures become hard to localize.

### Test naming

Test names should express the rule and condition, e.g., `typecheck_rejects_string_for_decimal` or `evaluator_short_circuits_false_and`. Clear names make CI logs easy to read.

## 30. Integrating Semantic Tests into CI

A pipeline can split tests by duration and scope:

1. Parser and static semantic tests run early.
2. Unit evaluation tests run after compiler build.
3. Golden and regression tests run on every pull request.
4. Property-based tests run with a fixed seed in CI and varied seeds on a schedule.
5. Long fuzzing runs execute in periodic jobs.
6. Interpreter/compiler differential tests run before release.
7. Compatibility suites run when changing language/runtime versions.

Test failures should provide the source fixture, input, expected result, actual result, and runtime version. If a property-based test fails, save the seed for reproduction.

Never allow randomized tests to fail without logging the seed or counterexample.

## 31. End-to-End Example: Testing Pricing Expression Semantics

Suppose the DSL supports computing price after tax:

```text
function finalPrice(
    base: Decimal,
    taxRate: Decimal,
    discount: Decimal
): Decimal {
    return base * (1 + taxRate) - discount
}
```

Test fixture:

```text
input:
    base = 100.00
    taxRate = 0.10
    discount = 5.00

expected:
    result = 105.00
    type = Decimal
```

Beyond the basic case, test:

- `taxRate` equal to `0`.
- `discount` equal to `0`.
- `discount` exceeding pre-discount total.
- `base` equal to `0`.
- `Decimal`s with different scales.
- Boundary values.
- `null` inputs if permitted by schema.
- Currency rounding policy.
- Compiler and interpreter yielding identical results.

A property can assert that when `taxRate = 0` and `discount = 0`, the result equals `base`. Another property can assert that increasing `discount` never increases `finalPrice` if other conditions remain constant.

## 32. Common Mistakes in Semantic Testing

**Checking only parser acceptance.** Programs that parse may still resolve or evaluate wrongly. Add static semantic and runtime tests.

**Checking only one final output.** Bugs may reside in symbol binding, type inference, or execution traces. Check intermediate representations when appropriate.

**Generating expected output from the same implementation.** Tests may replicate bugs. Use the specification, independent oracles, or hand-calculated fixtures.

**Omitting boundary values.** Bugs commonly appear at min/max, zero, empty, and null. Add tests right on boundaries.

**Comparing diagnostic messages verbatim.** Wording edits make tests brittle. Prefer codes, severities, ranges, and structured details.

**Ignoring evaluation order.** Short-circuiting or side effects may run out of order. Use spy functions and traces to verify.

**Ignoring Unicode.** Offsets and indexing can fail on surrogate pairs or combining marks. Use multilingual fixtures.

**Omitting compiler/interpreter parity.** Two execution backends may interpret rules differently. Use differential tests.

**Updating golden files automatically without review.** Wrong behavior can become accepted. Review diffs and change rationales.

**Not saving seeds in property tests.** Failures become hard to reproduce. Save seeds and minimized counterexamples.

**Unbounded fuzz tests.** Tests can hang or exhaust CI. Set timeouts, memory caps, and input limits.

**Testing side effects against live systems.** May send messages or write data unintentionally. Use fake services or isolated test environments.

## 33. Workflow for Building a Semantic Test Suite

You can implement this in order:

1. Document or confirm language semantics for each feature.
2. Break semantics into name resolution, type rules, operators, control flow, runtime, and host integration.
3. Create small fixtures for valid and invalid behavior.
4. Check AST, symbol bindings, and type results as needed.
5. Check evaluation results, error categories, and side effect traces.
6. Add boundary cases, null, missing values, Unicode, and numeric precision.
7. Write golden tests for diagnostics, normalized ASTs, and generated outputs.
8. Use property-based testing for general invariants.
9. Use metamorphic testing when direct expected outputs are hard to compute.
10. Use differential tests across the interpreter, compiler, and reference implementation.
11. Fuzz the lexer, parser, semantic analyzer, and runtime under resource limits.
12. Turn every fixed bug into a regression fixture.
13. Test concurrency, version compatibility, and optimization parity.
14. Integrate test groups into CI at appropriate execution cadences.
15. Save seeds, counterexamples, and version metadata to reproduce failures.

## 34. Self-Check Questions

1. How does semantic testing differ from syntax testing?
2. Why must semantics be specified before writing expected results?
3. Which components do static semantic tests verify?
4. Which cases should name resolution and scope tests cover?
5. How should the type checker test implicit conversions and overloading?
6. How can precedence and associativity be checked via ASTs and evaluation?
7. What should short-circuit tests verify beyond Boolean values?
8. What fixtures are needed for null, missing, and optional values?
9. Why do numeric precision and overflow need dedicated tests?
10. In what ways can Unicode break indexing or source ranges?
11. How should host function tests check permissions, retries, and side effects?
12. How is interpreter/compiler parity verified via differential testing?
13. What are the benefits and risks of golden tests?
14. How do property-based testing and metamorphic testing differ?
15. How does fuzzing the lexer/parser differ from semantic-aware fuzzing?
16. What metadata should regression fixtures store?
17. Under what circumstances can optimizations alter semantics?
18. What errors does an independent test oracle help avoid?
19. Why should CI save seeds and counterexamples from property-based tests?
20. Design a semantic test suite for a pricing DSL, covering type rules, rounding, null handling, host functions, and compiler parity.

Semantic testing confirms that a DSL understands and executes programs according to the language contract. When tests cover name resolution, type systems, operators, control flow, runtime behavior, boundary data, and execution backends, teams catch bugs that corrupt business results before they enter applications.
