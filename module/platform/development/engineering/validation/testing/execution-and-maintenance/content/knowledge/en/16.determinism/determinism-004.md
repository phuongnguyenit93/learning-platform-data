# Controlling Random Data with Recorded Seeds

Testing sometimes needs random data to explore broad input combinations, generate user profiles, create orders, or check algorithmic properties. Randomness expands test coverage, yet without control a failure may appear in one run and vanish on the next. Teams struggle to reproduce the bug, compare local and CI results, or identify which change caused a regression.

A **recorded seed** makes it possible to regenerate the sequence produced by a pseudo-random number generator. Each test run can use a root seed; each test case or worker can receive its own seed deterministically derived from the root seed and its identifier. When a test fails, save the seed alongside the generator version, configuration, and related data to replay the exact case.

A seed is part of reproducibility, not a guarantee that the entire environment is identical. It controls one specific source of randomness. Time, parallel scheduling, networking, databases, external data, and execution order still require separate management.

## 1. What Is a Seed and Why Record It?

A seed is the initial value for a pseudo-random number generator (PRNG). A PRNG uses internal state and a deterministic algorithm to produce a sequence of seemingly random values. Given the same algorithm, the same seed, and the same call sequence, the output sequence repeats.

For example, a test generates 100 random integers to test a fee-calculation function. If the seed is not saved, the next run may produce 100 different values. If a boundary value exposes a defect, the team may be unable to find that failure again. When the seed is recorded, the test can recreate the exact input sequence under equivalent conditions.

| Concept | Meaning | Example |
|---|---|---|
| Seed | Initial value for a PRNG | `20261211` |
| PRNG | Algorithm generating a pseudo-random sequence | `java.util.Random` |
| Run seed | Root seed for a test run | `20261211` |
| Case seed | Dedicated seed for a test case | Derived from run seed and test ID |
| Randomized test data | Data generated from a PRNG | Lists of numbers, synthetic names, order statuses |
| Replay | Rerunning a test with the recorded seed and config | `-Dtest.seed=20261211` |

Seeds are generally not secrets. However, generated data can still expose sensitive details if tests pull real data or combine seeds with private datasets. Do not log personal data, tokens, or secrets simply because a test uses a seed.

## 2. Pseudo-Randomness vs. Uncontrolled Randomness

A PRNG does not produce physical randomness. It produces a deterministic sequence from a seed. That property is valuable in testing because results can be repeated.

Conversely, several sources of randomness or nondeterminism cannot be controlled by standard seeding alone:

- `Math.random()` uses an internal runtime random source and does not expose a standard per-test seed API.
- `ThreadLocalRandom` is designed for concurrent access, not for replaying sequences from a test-supplied seed.
- `SecureRandom` serves security purposes and should never be replaced with a weak PRNG just to make tests deterministic.
- Random UUIDs, Faker libraries, property-based generators, or fixture libraries may have their own seeds and algorithms.
- Thread order, system clock, network responses, and external service states are not controlled merely by a PRNG seed.

If a test requires reproducible data, inject the random source as a dependency of the system under test. This allows tests to pass an explicitly seeded PRNG instead of relying on global runtime state.

## 3. When Should Random Data Be Used?

Not every test needs randomness. When a requirement has known boundary cases, explicit inputs are usually easier to read and diagnose.

| Goal | Suitable Data Strategy |
|---|---|
| Verifying a specific business rule | Fixed, clearly named data |
| Checking boundary values | Explicit list of boundary values |
| Exploring broad input combinations | Seeded PRNG with bounded ranges |
| Property-based testing | Seeded generator, shrinking, and replay reporting |
| Generating large fixtures | Seeded factory, synthetic data, and revision tracking |
| Testing entropy security | Use real security mechanisms and appropriate test vectors; do not substitute deterministic PRNGs |

For example, to test a shipping fee of 0, pass 0 directly. To explore various package weights, regions, and customer tiers, generate random values within valid domains and record the seed. Both approaches complement each other: explicit examples verify specific requirements, while randomness uncovers unimagined combinations.

## 4. Principles for Designing Reproducible Seeds

A good seed policy answers where seeds are created, which components receive them, where they are logged, and how they are replayed.

### 4.1. Pick One Root Seed per Test Run

A seed can be passed via the command line or generated at the start of the run. If generated automatically, log it before executing tests so that if a failure occurs, the replay value is available.

Examples:

- CI generates one root seed per job and stores it in logs/artifacts.
- A local developer passes a specific seed to reproduce a bug.
- A suite shares one root seed while deriving isolated case seeds for each test.

Do not generate a new seed inside every data-generation call if the goal is reproducing the whole test. If each call draws a fresh seed, a single run may contain multiple unrecorded sequences.

### 4.2. Record the Actual Seed Used, Not Just Expected Configuration

If configuration allows default seeds, randomly chosen seeds, or framework overrides, log the actual value used. Logs should appear in the test run report and be searchable via `TEST_SEED`.

When multiple data-generation layers exist, record each layer's seed or the derivation relationship:

- Run seed.
- Case seed.
- Faker/property generator seed if different from the main PRNG.
- Seed used to shuffle test execution order if the runner supports random ordering.

Do not overload a single ambiguous seed field across independent generators.

### 4.3. Use Isolated Seeds per Test Case

If an entire suite shares one global PRNG, Test B's outcome can depend on how many random values Test A consumed. Adding a random call in Test A alters Test B's data even though Test B did not change.

It is better to create an isolated PRNG per test case derived from the run seed and a stable identifier:

    caseSeed = derive(runSeed, stableTestId)

`stableTestId` should be a stable test ID or test name that does not depend on execution order. For parameterized tests, append an explicit case key so each invocation gets its own seed.

### 4.4. Preserve Algorithms and Versions

The same seed does not guarantee identical data if the PRNG algorithm, Faker library, or generator config changes. Record:

- PRNG name and runtime version.
- Data generation library version.
- Test code version and generator configuration.
- Number of invocations or generation limits if they affect output.

When upgrading dependencies, run regression checks against historical seeds to detect changes in generated sequences.

## 5. Using Seeds in Java and JUnit

Java provides `java.util.Random`, which can be initialized with an explicit seed. The same seed and identical call sequence on the same implementation produce the same sequence of values.

### 5.1. Passing a Seed Directly in a Test

```java
import java.util.Random;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ShippingCalculatorTest {

    @Test
    void calculatesNonNegativeFee() {
        long seed = 20261211L;
        Random random = new Random(seed);

        System.out.println("TEST_SEED=" + seed);

        for (int i = 0; i < 100; i++) {
            int weightGrams = random.nextInt(50_000);
            int fee = ShippingCalculator.calculate(weightGrams);
            assertTrue(fee >= 0, "weightGrams=" + weightGrams);
        }
    }
}
```

This example always runs the same 100 values as long as the seed and call order are unchanged. If an assertion fails, logging the seed and input values helps reproduction. In real tests, define valid input domains and assert appropriate business invariants.

### 5.2. Reading the Seed from a System Property

To replay without editing source code, read the seed from a system property. When no seed is supplied, generate a run seed with `SecureRandom`, then use `Random` with that seed to generate test data.

```java
import java.security.SecureRandom;

final class TestSeeds {
    private TestSeeds() {}

    static long runSeed() {
        String configured = System.getProperty("test.seed");
        long seed;

        if (configured == null || configured.isBlank()) {
            seed = new SecureRandom().nextLong();
        } else {
            seed = Long.parseLong(configured.trim());
        }

        System.out.println("TEST_SEED=" + seed);
        return seed;
    }
}
```

Here, `SecureRandom` only creates a root seed when the caller does not provide one. Test data is then produced by a deterministic PRNG. Do not use `SecureRandom` directly to regenerate data if the goal is repeating the same sequence.

You can store the run seed once at the test class or test run level and pass it into individual tests. Avoid calling `runSeed()` multiple times within the same run, as each call may produce a new seed and complicate log correlation.

### 5.3. Deriving Stable Case Seeds

A simple example using a stable hash of the test ID to derive an isolated seed:

```java
final class CaseSeedDerivation {
    private CaseSeedDerivation() {}

    static long forCase(long runSeed, String stableTestId) {
        long hash = 0xcbf29ce484222325L;
        for (byte value : stableTestId.getBytes(java.nio.charset.StandardCharsets.UTF_8)) {
            hash ^= Byte.toUnsignedLong(value);
            hash *= 0x100000001b3L;
        }
        return runSeed ^ hash;
    }
}
```

This is a stable derivation for separating test streams, not a cryptographic hash function. Use a unique test ID rather than the test's list index, as ordering may change. If your system has an established seed derivation standard, follow it and document the algorithm.

Usage example:

```java
@Test
void generatesValidOrderInput() {
    long runSeed = TestRunContext.seed();
    long caseSeed = CaseSeedDerivation.forCase(
        runSeed,
        "OrderInputTest#generatesValidOrderInput"
    );

    System.out.println("CASE_SEED=" + caseSeed);
    Random random = new Random(caseSeed);

    OrderInput input = OrderInputFactory.valid(random);
    assertTrue(OrderValidator.isValid(input));
}
```

`TestRunContext.seed()` represents a run-level fixture that reads and stores the run seed once. `OrderInputFactory` accepts the PRNG as a parameter rather than instantiating a global random generator. Consequently, the test can reproduce its own data independently of other tests.

### 5.4. Passing Seeds from Maven

With Maven Surefire, pass system properties to the forked test JVM. Example:

```bash
./mvnw -Dtest.seed=20261211 -Dtest=ShippingCalculatorTest test
```

If the project forks test JVMs, check the Surefire configuration to ensure Maven user properties propagate as system properties in the test process; they can be mapped via `systemPropertyVariables`. When multiple executions, profiles, or forks exist, verify the seed reaches the intended execution. If no seed is provided, a helper can generate one and print the actual value to the logs.

### 5.5. Passing Seeds from Gradle

With Gradle Groovy DSL, map a project property to a `Test` task system property:

```groovy
tasks.withType(Test).configureEach {
    def configuredSeed = providers.gradleProperty('testSeed')
    if (configuredSeed.isPresent()) {
        systemProperty 'test.seed', configuredSeed.get()
    }
}
```

Run with a specific seed:

```bash
./gradlew test -PtestSeed=20261211
```

If `testSeed` is omitted, the test helper can generate a fresh seed. With Kotlin DSL, use `providers.gradleProperty("testSeed")` inside the `Test` task configuration and call `systemProperty("test.seed", value)` accordingly. Do not assume a project property appears automatically inside the test JVM without build-script mapping.

## 6. Controlling Seeds in Parameterized and Property-Based Tests

Parameterized tests usually rely on explicit input lists. When inputs are generated randomly, include the seed or case ID in the report so it is clear which invocation ran.

### 6.1. Parameterized Tests Taking Seeds as Parameters

```java
@ParameterizedTest(name = "seed={0}")
@ValueSource(longs = {17L, 20261211L, 987654321L})
void parserHandlesGeneratedWhitespace(long seed) {
    Random random = new Random(seed);
    String input = InputFactory.stringWithWhitespace(random);

    assertTrue(Parser.canParse(input));
}
```

This creates a fixed regression seed for each case. Whenever a failure-inducing seed is discovered, add it to the regression set so the bug remains covered in future runs.

### 6.2. Property-Based Testing

Property-based testing generates numerous inputs to verify a general property rather than a single concrete example. The framework may generate hundreds or thousands of cases, then shrink a failing input to find a minimal counterexample.

Example with jqwik:

```java
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MoneyPropertyTest {

    @Property(seed = "20261211")
    void addingZeroDoesNotChangeAmount(@ForAll long amount) {
        assertEquals(amount, Money.add(amount, 0));
    }
}
```

In jqwik, a property's seed can be fixed to replay the generation sequence. When the framework reports a failure, record the seed, property name, attempt count, jqwik version, and shrunk counterexample. If the framework changes its generation algorithm or configuration, the seed alone may not reproduce the exact old counterexample; saving the shrunk input makes investigation resilient.

For exploratory property tests, let the framework select a fresh seed on each run while preserving the seed in the report. Once a defect is found, replay that seed and add the minimal counterexample to the regression suite.

### 6.3. Fixed Seeds vs. Per-Run Varying Seeds

Both strategies serve different objectives:

| Strategy | Benefits | Limitations |
|---|---|---|
| Fixed seed in test | Stable outcomes, suited for regression | Explores only one data sequence |
| New seed per test run, recorded | Expands exploration across runs | Must save seed to replay failures |
| Curated set of known seeds | Covers historically failing cases | Set can grow large and time-consuming |
| Seed by build or schedule | Distributes data across CI runs | Must store build ID and actual seed |

Do not use a single fixed seed across every CI run if your goal is exploring new inputs. Conversely, never let seeds vary without recording them, or bugs become hard to reproduce. A balanced approach keeps fixed regression seeds alongside recorded exploratory runs.

## 7. Seeds for Faker and Data Factories

Faker or factory libraries can generate synthetic names, addresses, emails, phone numbers, and business data. Many libraries support seeding generators or instances. Check the specific API and version of the library in use.

Guidelines:

- Create an isolated generator instance per test or worker.
- Set the seed before generating any data.
- Pass the generator into factories instead of using a global singleton.
- Record the Faker version and locale.
- Record Faker's seed if separate from the primary PRNG seed.
- Avoid data formatted like real personal information if there is risk of confusion or external leakage.

Locale can alter generated strings even with an identical seed. Upgrading a Faker library can also change word lists or selection algorithms. Therefore, replay requires the same seed, locale, and version.

Do not use Faker to generate security-sensitive values like production passwords, API keys, or tokens. Use dedicated test secrets managed through secure mechanisms.

## 8. Randomized Test Order Uses a Different Seed

A suite may shuffle test execution order to uncover ordering dependencies. The seed used to generate test data and the seed used to shuffle test order are two separate configurations.

For example:

- Data seed generates an order with a random item count.
- Order seed determines whether `OrderRepositoryTest` runs before or after `OrderServiceTest`.

If only the data seed is saved, the team can recreate the data yet fail to recreate the ordering that exposed the bug. When a runner supports randomized ordering, record both the order seed and the actual execution list. When investigating order-dependent bugs, capture the test classes/methods that ran right before the failing test and the fixture state between them.

Do not rely on default filesystem, reflection, or discovery ordering. Tests should be independent with their own setup and cleanup; random ordering is a diagnostic tool to find dependencies, not a way to legitimize them.

## 9. Preserving Reproducibility Under Parallel Execution

A PRNG shared across threads can produce sequences that depend on thread scheduling order. Even when the random class is thread-safe, thread interleaving varies across runs.

To reduce coupling:

- Create an isolated generator per test case or worker.
- Derive case seeds from the run seed and a stable test ID.
- Avoid using worker indices if worker assignment can change between runs, unless the assignment is also recorded.
- Avoid global or mutable static generators.
- Record test ID, worker ID, case seed, and generated inputs when needed.
- For tests requiring deterministic ordering, coordinate with barriers or test schedulers instead of relying on timing.

For example, Test A and Test B receive the same run seed yet have distinct stable IDs. Each test instantiates its own PRNG from its case seed, so Test A drawing an extra random value does not shift Test B's sequence.

Seeds cannot reproduce every race condition. If a bug depends on thread scheduling, you also need event traces, operation ordering, barriers, schedulers, or concurrency testing tools. A seed only replays random choices that actually flow through the seeded PRNG.

## 10. Sources of Nondeterminism That Seeds Do Not Control

A test with a fixed seed can still be flaky if it depends on other sources:

| Source | Why Seed Is Not Enough | How to Control |
|---|---|---|
| System clock | Time continues advancing | Inject `Clock`, use fixed clock in tests |
| Timezone/locale | Formatting and parsing depend on configuration | Fix timezone, locale, and encoding |
| UUID | UUID APIs have their own random sources | Inject UUID supplier or test ID generator |
| Thread scheduling | OS controls execution scheduling | Use synchronization, barriers, and event traces |
| Network | Latency, packet loss, and service state change | Contract stubs/sandboxes, fault injection, explicit timeouts |
| Database | Leftover data, locks, and competing transactions | Isolated databases, fixture resets, explicit transactions |
| Filesystem | Listing order and file contents can vary | Create fixed fixture files and sort results when contract allows |
| Environment variables | Differ between local and CI | Declare test configuration explicitly |
| Random ports | Assigned ports can vary | Record port or pass dynamic endpoint from fixture |
| External APIs | Responses and data change | Contract stubs, sandboxes, or versioned snapshots |
| Test order | Discovery and scheduling can vary | Record order seed and remove order dependencies |

Do not try to solve all these sources with a single seed. Identify each nondeterministic source, inject appropriate dependencies or fixtures, and record the corresponding metadata.

### 10.1. Controlling Time with Clock

In Java, pass `Clock` into components that read time:

```java
import java.time.Clock;
import java.time.Instant;

public final class ExpiryService {
    private final Clock clock;

    public ExpiryService(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
```

In tests, use `Clock.fixed(...)` so every time read returns the same instant. This controls time independently of random seeds and lets you verify exact expiration boundaries.

### 10.2. Controlling IDs

If a test does not need to verify random UUID quality, inject a `Supplier<UUID>` or configurable ID generator. Fixed IDs make reports easier to read and compare. When the goal is testing uniqueness or entropy, verify the real mechanism against appropriate security and statistical requirements rather than substituting fixed IDs.

## 11. Do Not Weaken Security Randomness

Fixed seeds are suitable for test data and reproducible algorithms. They must never replace secure random sources in production applications.

Do not:

- Seed `SecureRandom` with a public value in production to generate tokens or keys.
- Use `java.util.Random` instead of a CSPRNG in security code.
- Write real secrets, tokens, or entropy values into test logs.
- Assume passing tests with a PRNG prove key-generation security.

When testing security code, use standard test vectors, dependency injection at the entropy boundary, and verify CSPRNG contracts. Fake generators can be used in unit tests to verify control branches, alongside dedicated tests confirming production wiring still uses a secure random source.

## 12. Recording Seeds in Test Reports

Seeds must be stored alongside execution context. A minimal record should contain:

| Field | Content |
|---|---|
| `test_run_id` | Test run identifier |
| `test_execution_id` | Test case/invocation identifier |
| `run_seed` | Root seed |
| `case_seed` | Actual seed used by the test case |
| `prng` | Algorithm/implementation name |
| `runtime_version` | JDK/runtime version |
| `generator_version` | Faker/property generator version if used |
| `generator_config` | Locale, value ranges, data counts, and config |
| `test_order_seed` | Test order shuffle seed if applicable |
| `test_data_revision` | Fixture or dataset version |
| `failure_input` | Failing input or shrunk counterexample if available |

Example log:

```text
TEST_RUN_ID=TR-QA-2026-1211-04
TEST_EXECUTION_ID=EX-00042
TEST_ID=OrderInputTest#generatesValidOrderInput
RUN_SEED=20261211
CASE_SEED=-782340912345
PRNG=java.util.Random
JDK=21
DATA_REVISION=order-fixtures-v7
```

Do not log the seed only at the end after a failure; the process may be killed beforehand. Log metadata at test startup or attach it to test reports/CI artifacts. When logs interleave parallel tests, use structured fields to avoid mixing seeds across tests.

## 13. Reproducing Failures Using Recorded Seeds

The replay procedure must recreate both the data source and relevant conditions:

1. Retrieve `run_seed` and `case_seed` from the failing run's report.
2. Identify the failing test ID, invocation, or property name.
3. Use the same source revision, PRNG, and generator version.
4. Use the same test data revision, locale, and generator configuration.
5. Pass the seed to the right test JVM or framework property.
6. Run the failing test in isolation to reduce noise, then rerun within the suite if the bug may be order-dependent.
7. Compare generated inputs and initial state against the original report.
8. If it still does not reproduce, inspect other sources such as clock, concurrency, network, database, and test order.

Maven replay example:

```bash
./mvnw -Dtest.seed=20261211 -Dtest=ShippingCalculatorTest test
```

Gradle replay example:

```bash
./gradlew test -PtestSeed=20261211 --tests '*ShippingCalculatorTest'
```

These commands assume the build maps the property as configured earlier. If the report records a dedicated `case_seed`, the test must receive that exact case seed or the helper must re-derive it with the identical algorithm. Passing `run_seed` where `case_seed` is expected will generate a different sequence.

### 13.1. When the Seed Fails to Reproduce the Bug

That signals the failure depends on additional factors or incomplete metadata. Check:

- Did the PRNG or generator library change version?
- Did the number of random calls shift due to a different code branch?
- Did the test share a global generator with another test?
- Did the invocation run in the same order or worker assignment?
- Was the actual input altered by a factory, normalization, or serialization?
- Does the bug depend on time, races, networking, or external data?

Once a failing input is captured, save that concrete input as a dedicated regression fixture. Seeds recreate the generation process; saved inputs preserve the counterexample even if the generator changes.

## 14. Seeds and Shrinking in Property-Based Testing

Property-based frameworks can reduce a large failing input into a smaller counterexample. For instance, an 80-element list exposes a bug; shrinking may discover a 3-element list that still fails the property.

On failure, retain all of the following:

- Generation seed.
- Property/method name.
- Attempt count and generator configuration.
- Final counterexample after shrinking.
- Framework and runtime versions.

The seed generally replays the generation process, while the shrunk counterexample serves as direct evidence of the failing input. Add the minimal counterexample to regression tests to guard the fix, and keep running the property test with fresh seeds to explore remaining cases.

Do not turn a single failing seed into the property test's sole permanent seed and stop exploring. Maintain both regression examples and exploratory generation.

## 15. Seed Strategies for CI/CD

CI should balance repeatability with exploration:

| Pipeline | Seed Strategy | Goal |
|---|---|---|
| Pull request | Fixed regression seed set | Stable results and fast feedback |
| Nightly | Fresh seed per run, always recorded | Explore new inputs |
| Release candidate | Fixed seed set + selected exploratory seeds | Ensure regression safety plus extra coverage |
| Failure replay | Exact run/case seed from report | Reproduce failure |
| Stress/property test | Multiple seeds, explicit attempt counts and time limits | Find rare bugs across broad domains |

If CI derives a seed from a build number or timestamp, store the final computed value. Never re-derive the seed from a timestamp after the job finishes, as timezone or formatting may differ. Nightly runs can use a new seed each time as long as it is saved in artifacts so developers can replay failures.

In parallel pipelines, each shard/worker needs a seed derived from the run seed and a stable shard identifier. If worker assignment changes, do not use the physical worker index as the sole identifier if reproducibility independent of scheduling is desired.

## 16. Common Pitfalls and How to Prevent Them

| Pitfall | Consequence | Prevention |
|---|---|---|
| Using unseeded global random | Cannot replay data sequence | Inject a seeded PRNG |
| Generating a new seed on every helper call | One test produces multiple unrecorded seeds | Create seed once at run/case scope |
| Recording seed without PRNG/version | Same seed produces different sequence after upgrade | Record algorithm and generator version |
| Sharing one `Random` across tests | Data depends on order and interleaving | Separate generator per test |
| Using test index for `case_seed` | Adding/removing tests alters seeds | Use a stable test ID |
| Saving only `run_seed` when `case_seed` differs | Replay generates different data | Save both `run_seed` and `case_seed` |
| Omitting Faker/property framework seeds | Cannot reproduce data at that layer | Record seed and version per generator |
| Confusing data seed with test order seed | Replays data accurately but misses failing order | Store order seed separately |
| Assuming seeds control race conditions | Concurrency bugs remain non-reproducible | Capture event traces and coordinate scheduling |
| Using only a fixed seed on every run | Exploration scope never expands | Combine regression seeds with exploratory seeds |
| Saving only seed and discarding shrunk failing input | Loses counterexample if generator changes | Save minimal failing input too |
| Weak seeded PRNG for production tokens/keys | Weakens security | Keep CSPRNG in production and test at boundary |

## 17. Seed Control Implementation Process

1. **Inventory random sources.** List every PRNG, Faker instance, property generator, UUID, or other random data used by tests.
2. **Choose seed ownership.** Decide whether run seeds originate from CI, build tools, or test fixtures.
3. **Create the seed once.** Read the supplied seed or generate one for the run.
4. **Derive stable case seeds.** Use test ID/invocation keys instead of execution order.
5. **Inject generators.** Pass the PRNG into factories and services rather than using global randomness.
6. **Record metadata.** Save run seed, case seed, PRNG/version, generator config, and dataset revision.
7. **Run tests.** Enforce data bounds, iteration counts, and timeouts.
8. **Replay on failure.** Reuse the exact seed and configuration; save the failing input.
9. **Isolate other nondeterministic sources.** Control clocks, ordering, concurrency, networking, and databases.
10. **Add regressions.** Promote failure-inducing seeds or counterexamples into the regression suite.

## 18. Checklist for Controlling Random Data

**Design and Data Generation**

- [ ] Identified which tests genuinely need randomness.
- [ ] Boundary values and key business rules still have explicit tests.
- [ ] PRNG is injected instead of using uncontrolled global sources.
- [ ] Run seed is generated once and case seeds are derived from stable test IDs.
- [ ] Generators enforce range, count, and time bounds.
- [ ] Separate seeds for Faker/property generators are managed if used.

**Recording and Replay**

- [ ] Logs/reports include actual run seed and case seed.
- [ ] PRNG, runtime, generator version, and relevant config are recorded.
- [ ] Test ID, invocation, dataset revision, and test order seed (if any) are recorded.
- [ ] Commands or instructions exist for passing seeds to replay.
- [ ] Failing inputs or shrunk counterexamples are preserved.
- [ ] Each attempt has its own metadata linked to the Test Run ID.

**Determinism and Safety**

- [ ] Parallel tests do not unintentionally share mutable PRNGs.
- [ ] Seeds are not assumed to control clocks, networking, or thread scheduling.
- [ ] Other nondeterministic sources are injected or recorded.
- [ ] Deterministic PRNGs are never substituted for CSPRNGs in production.
- [ ] Logs contain no secrets or personal data.
- [ ] CI combines fixed regression seeds with recorded exploratory seeds.

Controlling random data with seeds lets teams retain the exploratory power of random testing while keeping failures reproducible. When seeds are generated intentionally, isolated per test case, logged alongside algorithms and configurations, and paired with saved failing inputs, test outcomes become far easier to investigate and trace. Pair seed control with fixture isolation and control over other nondeterministic sources to achieve genuinely reproducible test runs.
