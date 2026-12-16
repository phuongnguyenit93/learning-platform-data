# Choosing tools in the Java ecosystem based on design needs

Property-based testing (*PBT*) generates many inputs over a described domain and checks properties that must always hold. Instead of writing only a few fixed examples, testers specify rules such as "sorting drops no elements", "normalizing twice yields the same result as normalizing once", or "resending the same request creates no second transaction". Data generators create many cases, search for counterexamples, and typically shrink failing inputs for easier diagnosis.

In Java, multiple choices exist with different integrations, generator models, and developer experiences. Tool selection should rely on **Java language and version, existing test platform, data specification style, shrinking capability, failure reproducibility, property types under test, and maintenance cost**. A feature-rich framework can still be a poor fit if the team struggles to read tests, integrate with CI, or control generated data.

Within `VALIDATION_TESTING_TEST_DESIGN`, the objective is transforming requirements and business rules into test cases with clear inputs, expectations, and traceability. This lesson compares representative tools in the Java ecosystem, identifies which suit PBT, which complement object generation or fuzzing, and how to choose by design needs rather than popularity.

## 1. Start from testing needs, not library names

Before choosing a framework, define the problem to solve. PBT applies across many software components:

- Calculation and data-transformation functions.
- Parsers, serializers, and deserializers.
- APIs accepting diverse data types and parameter combinations.
- Business rules with multiple equivalence classes and boundaries.
- Search, sort, filter, and pagination algorithms.
- State models, transactions, and event sequences.
- Systems guaranteeing idempotence, consistency, or cross-run relations.

Guiding questions:

1. Is the code under test written mainly in Java, Kotlin, or Scala?
2. Does the project use JUnit 4, JUnit 5/JUnit Platform, TestNG, or another runner?
3. Do you need to generate primitives, collections, object graphs, JSON, dates/times, or structured strings?
4. To what degree is automatic counterexample shrinking required?
5. Do you need to generate state-dependent command sequences or only test pure functions?
6. How must random failures be reproduced via seeds or fixed data?
7. How will tests run in IDEs, Maven/Gradle, and CI?
8. Does the team have constraints on licensing, supply-chain security, Java version, or maintainability?

Without answering these questions, choosing a framework based on a toy example can force rewrites after many tests have been written.

## 2. Distinguishing tool categories in the Java ecosystem

Not every data-generation library is a PBT framework. Tools fall into distinct categories:

| Category | Role | Representative Examples |
|---|---|---|
| PBT frameworks | Generate many inputs, run properties, report counterexamples, support shrinking | jqwik, QuickTheories, junit-quickcheck |
| General test frameworks | Organize and execute example tests, assertions, lifecycle | JUnit 5, JUnit 4, TestNG |
| Assertion libraries | Express readable verification checks | JUnit Assertions, AssertJ, Hamcrest |
| Object generators | Build objects and object graphs for tests | Instancio and similar fixture libraries |
| Mocking/stubbing | Control dependencies and external component responses | Mockito and similar mocking tools |
| Fuzzing | Explore inputs, typically guided by coverage or runtime errors | Jazzer, JQF, and JVM fuzzing tools |

A project can combine multiple categories at once. For instance, jqwik generates `Order` instances and variants; JUnit Platform executes tests; AssertJ checks outputs; Mockito replaces payment gateways; Jazzer fuzzes an input decoder. Each tool solves a different piece.

**JUnit is not automatically a PBT framework.** JUnit organizes and runs tests; PBT adds data generation, repeated trials, counterexample shrinking, and seed or generated-data management.

**Object generation libraries are not automatically PBT either.** Creating random objects helps prepare fixtures, yet is insufficient without properties to verify, domain generation strategies, and counterexample search.

## 3. Overview of main PBT options for Java

Three options commonly considered in Java projects are jqwik, QuickTheories, and junit-quickcheck. All support the property-based approach while differing in runner integration, APIs, and development models.

| Criterion | jqwik | QuickTheories | junit-quickcheck |
|---|---|---|---|
| Focus | PBT for Java with JUnit Platform integration | PBT for Java with generator DSL and property checks | QuickCheck-style PBT integrated with JUnit 4 |
| Test integration | Engine on JUnit Platform; coexists with Jupiter tests under suitable setup | Callable from Java/JUnit tests; not a JUnit Platform engine in jqwik's model | Dedicated JUnit 4 runner |
| Property expression | Annotations such as `@Property`, `@ForAll`, and `@Provide` providers | DSL creating data sources and check predicates | `@Property` annotation, generators, and config annotations |
| Custom data generation | `Arbitrary` and providers | Generator/Source DSL | Custom generators and annotations |
| Shrinking | Built-in shrinking to minimize counterexamples | Shrinking supported; verify behavior with chosen generators | Library shrinking mechanism; evaluate on real types |
| Best fit | New Java projects or JUnit Platform projects wanting PBT as a core test layer | Projects preferring direct DSLs, invoking properties inside Java tests with explicit generators | Existing JUnit 4 projects or maintaining PBT suites already built around this runner |
| Evaluation points | Engine setup, complex generators, seeds, CI integration | Organizing tests in current runner, DSL readability, maintenance | Alignment with JUnit roadmap and migration cost if changing runners |

This table is a selection guide, not a ranking. Before deciding, check versions, documentation, maintenance status, Java/JUnit compatibility, licenses, and constraints of the exact version your project will adopt.

## 4. jqwik: a fit for Java projects using JUnit Platform

<text weight="semibold">jqwik</text> is a Java PBT framework integrating with JUnit Platform. Tests are written as properties whose parameters come from generators. This organization fits projects placing PBT alongside existing JUnit tests using the same build, IDE, and reporting ecosystem.

### When to consider jqwik

- Java projects already using JUnit 5/JUnit Platform or planning to adopt it.
- Desire to express properties clearly via annotations and provider methods.
- Need generators for numbers, strings, collections, enums, dates/times, and custom domain types.
- Need shrinking to minimize failing inputs.
- Desire to use PBT for pure functions, business rules, and data structures.

### Example: checking sort function properties

A sorting algorithm must maintain non-decreasing order without losing or adding elements. These two properties are more independent than comparing a few fixed examples.

```java
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SortingProperties {

    @Property
    void resultIsInNonDecreasingOrder(@ForAll List<Integer> input) {
        List<Integer> result = new ArrayList<>(input);
        Collections.sort(result);

        for (int i = 1; i < result.size(); i++) {
            assertTrue(result.get(i - 1) <= result.get(i));
        }
    }

    @Property
    void sortingPreservesElementCounts(@ForAll List<Integer> input) {
        List<Integer> result = new ArrayList<>(input);
        Collections.sort(result);

        assertEquals(frequencies(input), frequencies(result));
    }

    private Map<Integer, Integer> frequencies(List<Integer> values) {
        Map<Integer, Integer> counts = new HashMap<>();
        for (Integer value : values) {
            counts.merge(value, 1, Integer::sum);
        }
        return counts;
    }
}
```

The example uses `List<Integer>` supplied by jqwik's collection generation. The first property checks ordering; the second checks the element multiset, including duplicate counts. In real projects, replace `Collections.sort` with the product function and keep the oracle independent of the implementation.

### Example: business-domain generator

If a quantity must be positive and within limits, express that domain directly instead of generating all integers and discarding most via assumptions.

```java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Provide;
import net.jqwik.api.Property;

class QuantityProperties {

    @Provide
    Arbitrary<Integer> validQuantities() {
        return Arbitraries.integers().between(1, 100);
    }

    @Property
    void acceptedQuantityIsWithinContract(
            @ForAll("validQuantities") int quantity) {
        // Call business logic and verify outcomes against contract.
        if (quantity < 1 || quantity > 100) {
            throw new AssertionError("Generator produced an invalid quantity");
        }
    }
}
```

In production tests, assertions should check outputs of the function or API under test. The assertion above merely illustrates generator verification; it does not replace a business oracle.

### Creating custom generators

When types have complex rules, build providers returning `Arbitrary<T>` named after domain concepts—such as `validOrders`, `expiredTokens`, `supportedCurrencies`, or `nonEmptyCart`. Good generators make tests read like business specifications and avoid duplicating fixture logic.

Avoid a single generic `randomOrder()` generator for every test if properties require distinct states. Build specialized generators:

- Valid orders with one or more lines.
- Orders right at threshold totals.
- Expired orders.
- Orders containing out-of-stock items.
- Orders paid yet not dispatched.

### jqwik integration notes

- Confirm the jqwik engine is discovered by JUnit Platform in Maven/Gradle and IDEs.
- Configure trial counts for local vs. CI runs; raising trial counts does not fix a weak generator.
- Record seeds and counterexamples for defect reproduction.
- Verify generators produce enough coverage of key classes and boundary values.
- Avoid excessive `filter` usage that discards most samples and leaves too few valid cases.
- For async tests or external dependencies, control time, state, and repeatability.

## 5. QuickTheories: direct DSL for properties and generators

<text weight="semibold">QuickTheories</text> provides a Java DSL for building data sources and checking properties. A test typically starts with `qt()`, declares generators via `forAll(...)`, and states conditions inside `check(...)`.

### Example: arithmetic property

```java
import static org.quicktheories.QuickTheory.qt;
import static org.quicktheories.generators.SourceDSL.integers;
import org.junit.jupiter.api.Test;

class IntegerProperties {

    @Test
    void addingZeroDoesNotChangeAnInteger() {
        qt()
            .forAll(integers().all())
            .check(value -> value + 0 == value);
    }
}
```

This illustrates DSL structure. When writing numeric properties, mind data types and overflow. For instance, Java `int` addition commutativity holds under 32-bit modular arithmetic, whereas monetary rules may require `long` or `BigDecimal` with defined scale and rounding.

### When is QuickTheories a fit?

- Team prefers a concise generator and property-check DSL.
- Tests center on types and relations expressible directly as predicates.
- A Java project wants to invoke PBT from existing Java tests without migrating test organization to a separate engine.
- Team can standardize JUnit, build, and reporting integration.

### Things to verify before choosing

- How tests organize and report results in IDEs/CI.
- Custom generator ergonomics for domain types and nested collections.
- Shrinking quality across real data types.
- How seeds are pinned and replayed when a counterexample appears.
- Integration with existing JUnit tests and failure reporting.
- Maintenance status, version compatibility, and documentation for the target release.

QuickTheories can fit projects favoring direct DSLs. Still, do not choose it merely because a first snippet looks concise; pilot domain generators, shrinking, and CI on a real product property.

## 6. junit-quickcheck: option for existing JUnit 4 projects

<text weight="semibold">junit-quickcheck</text> is a QuickCheck-style PBT option integrating with JUnit 4 via a dedicated runner and property annotations. It can suit projects heavily invested in JUnit 4 where switching runners or test platforms is a major change.

### When to consider it

- Legacy projects standardized around JUnit 4.
- Existing generators or PBT tests requiring ongoing maintenance.
- Team wants incremental PBT adoption before migrating the full suite to JUnit Platform.

### Example test structure

The general example below illustrates annotations and runner usage; exact imports, range-constraint annotations, and configuration must be checked against your project's library version.

```java
import com.pholser.junit.quickcheck.Property;
import com.pholser.junit.quickcheck.runner.JUnitQuickcheck;
import org.junit.runner.RunWith;

import static org.junit.Assert.assertEquals;

@RunWith(JUnitQuickcheck.class)
public class AmountProperties {

    @Property
    public void addingZeroPreservesValue(int amount) {
        assertEquals(amount, amount + 0);
    }
}
```

### Considerations

- A dedicated runner can affect how the team organizes JUnit 4 tests.
- When migrating toward JUnit 5/JUnit Platform, evaluate the cost of maintaining the legacy runner vs. converting tests.
- Custom generators, shrinking, and reproduction workflows should be tested on real data types.
- Check maintenance status, Java compatibility, and version documentation before adopting in new projects.

`junit-quickcheck` should not be chosen by default for every Java project simply because "JUnit" is in its name. Its main advantage is fitting certain existing JUnit 4 codebases; for new projects, weigh integration cost and test platform roadmap first.

## 7. Other JVM tools and when they fit

### Kotest Property Testing

Kotest supports property testing in the Kotlin ecosystem. It fits Kotlin/JVM projects or teams comfortable writing tests in Kotlin to use Kotest's generators, matchers, and DSL.

When product code is in Java, testing from Kotlin on the JVM is possible, yet evaluate:

- Does the team have Kotlin skills and conventions?
- Does the build support a Kotlin test source set?
- Will tests stay maintainable when code owners primarily write Java?
- Do type conversions, nullability, and Java interop reduce test readability?

Kotest is not necessarily the first choice for pure Java projects unwilling to introduce Kotlin into test sources.

### ScalaCheck

ScalaCheck is a popular PBT framework in the Scala ecosystem. It can test JVM libraries or services, though its APIs and generators are Scala-idiomatic. Consider it when projects contain Scala components or the team knows Scala; for Java-only teams, weigh language and integration overhead.

### Jazzer and JQF: complementary fuzzing

Jazzer and JQF are JVM fuzzing tools useful when exploring inputs that break parsers, decoders, protocol handlers, or data-processing libraries. Some approaches use coverage feedback to guide input creation.

Fuzzing and PBT overlap yet are not identical:

- PBT typically starts from explicit properties or oracles and domain-guided generators.
- Coverage-guided fuzzing discovers inputs based on program paths or runtime crash signals.
- PBT excels at proving business rules and input/output relations.
- Fuzzing shines at finding parser bugs, crashes, memory issues, or unpredictable malformed inputs.

They combine well: PBT checks known invariants, while fuzzing uncovers unusual inputs and unanticipated paths. When fuzzing finds a bug, convert the counterexample into a fixed regression test or a new property.

### Instancio and object generation tools

Instancio builds Java objects and object graphs for tests. Tools like this help when domain models have many fields, relations, and baseline data. However, generating objects neither defines properties, chooses oracles, nor replaces PBT frameworks.

Instancio can pair with jqwik or another PBT framework if generators need complex objects. Ensure generated values respect domain rules; unconfigured random objects can hold contradictory states.

## 8. Libraries commonly paired with PBT that do not replace PBT

| Tool | Role | How to Combine |
|---|---|---|
| JUnit 5/Jupiter | Test lifecycle, assertions, example-test organization | Run example and standard tests alongside a compatible PBT engine |
| AssertJ | Readable assertions and clear failure messages | Verify generated outputs, states, and collections |
| Hamcrest | Assertion matchers | Express output conditions or structural checks |
| Mockito | Mock/stub dependencies | Control payment gateways, external services, or clocks in property tests |
| Instancio | Object-graph generation | Populate domain objects for generators or fixtures |
| Jazzer/JQF | JVM fuzzing | Explore unusual inputs complementing defined properties |

Avoid mocking everything in PBT. If a property verifies consistency across multiple components, excessive mocking may verify only mock setup. Replace external dependencies only to isolate or control scenarios; keep dedicated integration tests running against real components or sandboxes.

## 9. Choosing tools by problem type

| Design Need | First Candidate to Trial | Rationale and Verification Points |
|---|---|---|
| Modern Java, JUnit Platform/Jupiter | jqwik | Natural JUnit Platform integration; evaluate engine, generators, shrinking |
| Java, prefers direct generator DSL | QuickTheories | Clear property-check API; evaluate runner integration and reporting |
| Existing JUnit 4 codebase to preserve | junit-quickcheck | Keeps JUnit 4 structure; assess runner roadmap and maintenance |
| Kotlin/JVM primary language | Kotest property | Idiomatic Kotlin DSL/ecosystem; consider Java interop if testing Java |
| Scala/JVM primary language | ScalaCheck | Natural for Scala; weigh language cost if domain is mainly Java |
| Parser/decoder/protocol needing malformed input discovery | Jazzer or JQF | Complementary fuzzing; requires oracles or runtime error checks |
| Large, relational object graphs | Instancio with a PBT framework | Convenient object creation; still requires explicit properties and valid domains |

This is a candidate list for evaluation, not a mandatory prescription. Project status, versions, and compatibility evolve; check official documentation and release repositories before adding dependencies.

## 10. PBT framework evaluation criteria

Do not compare syntax alone. Evaluate frameworks on capabilities directly affecting test quality and maintenance cost.

### Project integration

- Compatible with the project's Java version?
- Runs cleanly in Maven/Gradle, IDEs, and CI?
- Compatible with JUnit/TestNG or the current runner?
- Produces pipeline-friendly reports and exit codes?
- Supports selective execution, parallelism, and test grouping?

### Generators and data modeling

- Built-in generators for primitives, enums, strings, collections, and dates/times?
- Easy custom generators for domain types and object graphs?
- Expressive cross-field constraints?
- Controls for collection sizes and object-graph depth?
- Capable of generating valid states matching business rules?
- Supports intentional boundary data and value distributions?

### Shrinking and diagnostics

- Shrinks counterexamples?
- Shrinks custom domain types?
- Keeps shrunk outputs valid under business constraints?
- Reports seed, trial count, failing input, and stack trace?
- Easy exact counterexample replay in CI and locally?

### Performance and stability

- Configurable trial counts and data sizes?
- Do any generators run slowly or discard too many samples?
- Free from hidden reliance on wall-clock time, network, or shared state?
- Stable under parallel execution?
- Distinguishes product bugs from generator or environment failures?

### Dependency governance

- License complies with organization policy?
- Actively maintained with clear documentation?
- Any supply-chain vulnerabilities or advisories to address?
- Pinnable versions and controlled upgrades?
- Risk of pulling heavy transitive dependencies or JUnit conflicts?

## 11. Selecting by generator capability and data validity

Generators are core to PBT. Even a great framework yields poor tests if generators fail to mirror the data domain.

### Generating within the valid domain

For example, a `Money` type may require:

- Non-negative amount.
- Currency code in the supported set.
- Scale matching that currency's rules.
- Value within transaction limits.

Instead of generating every field independently and filtering invalid objects out, build generators that enforce key constraints from the outset. This reduces discarded samples and produces more useful tests.

### Intentionally generating invalid data

Not every generator should create valid data. When testing validation, create separate invalid classes:

- Missing required fields.
- Out-of-domain values.
- Unsupported enums.
- Malformed strings.
- Contradictory cross-field relations.
- Disallowed state transitions.

Give generators meaningful names like `validMoney`, `negativeAmounts`, and `unsupportedCurrency` so readers immediately see which domain is under test.

### Avoiding excessive filtering

If a generator draws all integers and keeps only 1 to 100, most samples get discarded, slowing tests or failing to meet trial counts. Prefer generating directly within the range, and create separate generators for out-of-range cases.

### Data distributions

Generators may skew toward small or common values. For threshold rules, ensure near-boundary values appear often enough or write dedicated tests for them. Never assume randomness automatically hits every critical value.

## 12. Shrinking: value of minimal counterexamples

When a property fails on complex data, shrinking searches for smaller data that still falsifies the property.

For example, a 200-element list triggers an algorithm bug. The shrinker can reduce it to 3 elements or smaller values, clarifying the triggering condition.

### Why shrinking matters

- Cuts counterexample analysis time.
- Pinpoints boundary values or interactions causing the bug.
- Enables small, readable regression tests.
- Reduces payload sizes attached to bug reports.

### Shrinking must preserve domain meaning

For custom domain types, structurally smaller data is not automatically valid. For instance, shrinking an order by removing all lines creates an empty order that may be disallowed. Shrinkers or generators must preserve essential constraints, or tests must separate valid-domain errors from out-of-domain errors.

### The smallest counterexample is not always root cause

Shrinking finds a simpler counterexample per framework strategy; it does not prove that example is the sole cause. Inspect shrunk data, preconditions, seeds, and execution paths before concluding.

## 13. Seeds, reproduction, and CI stability

PBT relies on controlled random generation. When a test fails, teams must reproduce the exact case to diagnose and verify fixes.

### Information to save on failure

- Property name and test class.
- Source revision and configuration.
- Seed or replay token reported by the framework.
- Trial count and shrunk counterexample data.
- Framework and custom generator versions.
- Java version, OS, and relevant settings.
- Logs, stack traces, and precondition state.

### Converting counterexamples into regression tests

When a bug is found:

1. Save the smallest reproducible counterexample.
2. Create a fixed example test if the bug isolates a specific condition worth guarding.
3. Keep the general property to continue exploring other data.
4. Link to the fixed defect or requirement.
5. Verify the regression test runs stably without relying on random seeds.

Fixed example tests and property tests complement each other. Fixed tests guard known bugs; PBT keeps searching for similar unanticipated cases.

### Controlling non-determinism

Avoid tying property tests to system clocks, thread ordering, live networks, or unisolated shared state. When testing concurrency or timeouts, use controlled clocks, schedulers, and environments where possible. If a bug triggers only under a specific CI configuration, save the full config to reproduce.

## 14. Choosing tools by property type

| Property Type | Example | Tool Requirements |
|---|---|---|
| Mathematical invariant | Non-negative sum, property-preserving transform | Controlled numeric generation, overflow handling, numeric shrinking |
| Collection property | Sort keeps elements, filter invents no elements | Empty, singleton, duplicate, and large list generation |
| Round-trip | Encode then decode returns equivalent value | Structured data generation and object/byte-sequence shrinking |
| Idempotency | Resending command causes no second effect | ID, initial state, and repeated command sequence generation |
| Model/stateful | Valid operation sequences on accounts or orders | State-dependent command generation and reference model comparison |
| API contract | Valid/invalid payloads per schema | Schema-based generators, payload and response control |
| Parser/security | Unusual, malformed, or huge inputs | PBT paired with fuzzing, size limits, and safety oracles |

If testing primarily pure functions, jqwik or QuickTheories may suffice. If fuzzing parsers and decoders, add fuzzing tools. If testing stateful command sequences, evaluate sequence generators and model state tracking; do not choose solely on primitive number and string generators.

## 15. Stateful and command-sequence testing in Java

Some defects appear only after an action sequence—such as deposit, pay, refund, then replay the same event. Here, the property input is a list of commands rather than a single value.

You can model it as:

```java
sealed interface Command permits Deposit, Withdraw, Transfer {}

record Deposit(long amount) implements Command {}
record Withdraw(long amount) implements Command {}
record Transfer(long amount) implements Command {}

record ModelAccount(long balance) {}
```

A generator creates `List<Command>` sequences. The test runs each command against:

- A lightweight model predicting expected state.
- The real system or object under test.

After each command, compare observable state and verify invariants such as non-negative balance, balanced ledger entries, or no duplicate transaction processing. Specify how the model handles invalid commands: reject, keep state unchanged, or enter an error state per contract.

### Keeping command sequences reproducible

- Keep each command's payload small and identifiers clear.
- Bound sequence lengths to prevent runaway runtimes.
- Generate empty, single-command, and multi-command sequences.
- Shrink sequences and per-command data while preserving the counterexample.
- On failure, save the entire sequence and initial state.

Not all Java frameworks provide equal built-in stateful testing support. You can build command models via framework collection generators, yet you must manage state-validity constraints and sequence shrinking yourself if direct APIs are absent.

## 16. Example: selecting tools for a fee calculation service

Suppose a Java service computes delivery fees by zone, weight, delivery speed, and customer tier. The team wants to test:

- Fees are non-negative.
- Identical inputs and rate-table versions always yield identical results.
- Orders in unsupported zones are rejected.
- Changing membership tier alters only discounts per policy.
- Fees just below, at, and above weight thresholds are accurate.

### Tool requirements

1. Generate `DeliveryQuoteRequest` objects or input factors.
2. Build separate valid and invalid generators.
3. Generate values near thresholds and limits.
4. Shrink requests when results are wrong.
5. Run alongside the existing test suite.
6. Report seeds, data, and stack traces for reproduction.

### Candidate trials

Run a small pilot with one property per candidate framework:

- jqwik: property with `@ForAll`, request provider, and shrinking.
- QuickTheories: equivalent generator and `check` DSL.
- junit-quickcheck: if using JUnit 4, test annotations, runner, and custom generators.

Measure authoring time, readability, runtime, counterexample quality, ease of reproduction, and integration level. You do not need to migrate the whole suite to evaluate; pick one representative, sufficiently challenging slice.

### Sample decision

If the Java project already uses JUnit Platform, jqwik is a reasonable first candidate to trial thanks to engine integration and clear property syntax. If the team favors a direct DSL and has matching test organization, QuickTheories is also worth trialing. If the project remains on JUnit 4 with substantial existing PBT tests, junit-quickcheck can reduce migration cost. Final selection should rest on pilot results, supported versions, and organizational dependency policies.

## 17. Pilot tool evaluation process

Do not select a framework after running only a trivial property. Run a pilot representing real project challenges.

1. **Pick a valuable rule.** E.g., fee calculation, normalization, sorting, or idempotency.
2. **Pick a domain type.** Prefer constrained objects or collections over raw `int`.
3. **Write an independent property.** Do not copy product implementation logic into the oracle.
4. **Build valid and invalid generators.** Confirm generated data fits the domain with useful distributions.
5. **Seed an intentional bug or known failing case.** Observe whether the tool catches and shrinks the counterexample.
6. **Reproduce the failure.** Rerun using seed/replay or fixed data.
7. **Run in IDE and CI.** Check reports, exit codes, durations, and stability.
8. **Test a stateful or command-sequence scenario.** Assess sequence generation and shrinking if the product has stateful logic.
9. **Review governance.** Check license, version, maintenance, security, and dependency tree.
10. **Document the decision.** State rationale, limits, configuration, and upgrade path.

### Pilot evaluation table template

| Criterion | Weight or Priority | jqwik | QuickTheories | junit-quickcheck |
|---|---|---|---|---|
| Java/JUnit compatibility | High/Medium/Low | Record result | Record result | Record result |
| Ease of domain generators | High/Medium/Low | Record result | Record result | Record result |
| Counterexample shrinking | High/Medium/Low | Record result | Record result | Record result |
| Seed/failure reproduction | High/Medium/Low | Record result | Record result | Record result |
| Test readability & maintenance | High/Medium/Low | Record result | Record result | Record result |
| CI/IDE integration | High/Medium/Low | Record result | Record result | Record result |
| Test performance | High/Medium/Low | Record result | Record result | Record result |
| Maintenance/license status | Mandatory requirement | Verify | Verify | Verify |

Do not sum scores mechanically when a criterion is mandatory. For instance, a library incompatible with your test platform or failing license policy must be rejected regardless of average score.

## 18. Integrating with Maven, Gradle, and CI

PBT frameworks must be configured as test dependencies and properly discovered by test runners. Exact setup depends on Java version, Maven/Gradle, JUnit, and chosen framework.

### Points to verify in Maven

- Dependency sits in `test` scope.
- Surefire/Failsafe plugins or JUnit Platform provider are compatible.
- PBT engine is discovered during the test phase.
- Tests execute under standard project build commands.
- XML/HTML reports and exit codes reflect failing tests accurately.
- Seeds or replay information are preserved in CI logs.

### Points to verify in Gradle

- Test source set has matching dependency and engine.
- `useJUnitPlatform()` is configured if the framework relies on JUnit Platform.
- Test task honors trial-count and seed settings per policy.
- Test reports and logs are retained when jobs fail.
- Parallel execution does not alter results via shared data.

### CI execution policy

Tests can be grouped into tiers:

- Fast properties, run on every pull request.
- High-iteration or large-data properties, run on schedule or pre-release.
- Long fuzzing runs, executed in dedicated pipelines with time and resource budgets.
- Fixed regression tests from counterexamples, run on every relevant build.

Avoid running massive trial counts for every test on every pull request. Balance feedback speed with exploration depth, adding dedicated deep pipelines for high-risk areas.

## 19. Managing stability and performance

Property tests may run hundreds or thousands of cases per property. If every case makes live network calls, builds fresh databases, or boots containers, runtimes grow rapidly.

Helpful practices:

- Prefer fast verification on pure functions and domain logic.
- Reuse fixtures or test databases safely where possible.
- Mock external dependencies when testing local rules; keep dedicated integration tests to verify real contracts.
- Bound collection sizes and object-graph depths by objective.
- Avoid generating oversized data unless testing load or resource limits.
- Separate long exploratory tests from fast-feedback pipelines.
- Track runtime, discarded sample counts, and counterexamples.
- Never use unrecorded random seeds in tests with external side effects.

### Avoiding flaky tests

A property must yield stable results given identical inputs and state. If tests depend on wall-clock time, network, thread order, or shared state, control those factors or move them into deterministic integration tests.

When a failure happens intermittently on CI, never rerun until green. Save seeds, data, configs, versions, and logs to diagnose root cause. Flaky tests erode confidence across the entire test suite.

## 20. Common mistakes when choosing tools

- **Choosing by popularity without testing on real domains.** Frameworks may lack needed generators or shrinking.
- **Confusing JUnit with PBT.** Test runners neither generate data nor build oracles automatically.
- **Confusing object-generator libraries with PBT frameworks.** Random objects without properties are not property-based testing.
- **Picking an outdated framework solely due to legacy JUnit.** Factor in maintenance cost and test platform roadmap.
- **Comparing syntax alone.** Shrinking, replay, domain generators, and CI matter far more than line count.
- **Generating overly broad or overly narrow data.** Can flood runs with useless data or miss boundaries.
- **Using filters instead of domain-accurate generators.** Most samples end up discarded.
- **Failing to check shrinking quality.** Large, unreadable counterexamples reduce PBT value.
- **Not pinning seeds or saving counterexamples.** Bugs become hard to reproduce.
- **Over-mocking.** Tests may verify only mocks rather than system behavior.
- **Treating fuzzing and PBT as identical.** The two techniques differ in goals and oracles.
- **Ignoring licenses, maintenance, and dependency trees.** Introduces long-term project risk.
- **Running too many samples in every pipeline.** Slows feedback and tempts teams to skip tests.
- **Not turning counterexamples into regressions.** Discovered bugs can return unprotected.

## 21. Tool selection workflow in the Java ecosystem

1. **Define property objectives.** State rules, data domains, states, and oracles under test.
2. **Identify project platform.** Note Java version, JUnit/TestNG, Maven/Gradle, IDE, and CI.
3. **Classify needs.** PBT, object generation, fuzzing, stateful sequences, or a blend.
4. **Shortlist candidates.** jqwik, QuickTheories, junit-quickcheck, or Kotlin/Scala/JVM tools.
5. **Check compatibility and governance.** Versions, licenses, maintenance, security, dependencies.
6. **Build a representative pilot.** Use real domain types, valid/invalid generators, and independent properties.
7. **Evaluate shrinking and replay.** Intentionally inspect counterexamples and failure reproduction.
8. **Evaluate integration.** Run in IDE, build, and CI; check reports and exit codes.
9. **Evaluate performance.** Measure trial counts, data sizes, and per-test cost.
10. **Finalize usage criteria.** Specify when to use PBT, fixed examples, and complementary fuzzing.
11. **Standardize generators and oracles.** Build clearly domain-named test support libraries avoiding shared SUT logic.
12. **Maintain.** Save seeds, counterexamples, model versions, and review dependencies periodically.

### Tool decision template

| Field | Details to Record |
|---|---|
| Problem | Properties or risks to verify |
| Language/platform | Java/Kotlin/Scala, Java version, JUnit/TestNG |
| Candidates | PBT frameworks and supporting tools |
| Generator | Data types, constraints, and distributions |
| Shrinking | Behavior on domain counterexamples |
| Replay | Seeds, data, and reproduction procedure |
| Integration | IDE, Maven/Gradle, CI, and reporting |
| Governance | License, maintenance, security, dependencies |
| Pilot result | Authoring, execution, diagnosis, and maintenance time |
| Decision | Selected tool, usage scope, and rationale |
| Limitations | Cases needing example tests or complementary fuzzing |

## 22. Self-review before adopting a framework

Before standardizing a PBT tool, confirm:

- Testing goals and properties to prove are clear.
- Tool is compatible with the project's Java version and test platform.
- Generators can produce domain-valid data and intentional invalid data.
- Boundary values and suitable data distributions can be constructed.
- Shrinking produces small, readable counterexamples without breaking preserved constraints.
- Seeds or counterexamples can be saved and replayed.
- Oracles are independent of implementation logic and linked to requirements.
- Tests run reliably across IDEs, builds, and CI.
- Runtime, trial counts, and data sizes fit budgets.
- Dependencies, licenses, maintenance, and security requirements have been evaluated.
- A workflow exists to promote counterexamples into regression tests.
- The team knows when to use PBT, fixed examples, model-based testing, or fuzzing.

No single Java framework fits every problem. `jqwik` is typically the natural first candidate to trial in Java projects on JUnit Platform; `QuickTheories` fits teams favoring a direct generator DSL; `junit-quickcheck` can help when maintaining JUnit 4 codebases. For parsers and unusual inputs, fuzzing adds complementary value; for large object graphs, object-generation libraries ease data setup. Good decisions come from piloting on real rules, evaluating generators and shrinking, verifying failure reproduction, checking CI integration, and weighing long-term maintenance cost.
