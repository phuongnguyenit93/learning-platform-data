# Randomness, Seeds, and Saving Failing Inputs

**Chapter:** Stability and Reliability  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After this lesson, learners can:

1. Explain why random data expands bug discovery and why it can make tests harder to reproduce.
2. Distinguish pseudo-randomness from cryptographically secure randomness.
3. Use a seed to regenerate a data sequence under identical conditions.
4. Identify factors beyond the seed that can prevent a run from reproducing a failure.
5. Design property-based tests and fuzz tests with appropriate input constraints.
6. Shrink/minimize failing inputs to find the simplest reproducible case.
7. Save seeds, actual inputs, generator versions, and environment metadata.
8. Replay saved inputs and convert failures into regression tests.
9. Manage input corpora, classify failures, and protect sensitive data.
10. Integrate randomized testing into CI using a stable and investigable strategy.

## 1. Why Does Testing Need Random Data?

A test suite with a few fixed examples can verify known cases, but it cannot cover every input combination. For example, a string normalization function may work on ordinary emails yet fail on combining Unicode characters, special whitespace, very long strings, or rare diacritic combinations.

Random data helps uncover combinations test authors did not anticipate. Instead of checking just a few examples, tests can generate many different inputs and verify that one or more properties always hold.

For example, for a valid shopping cart:

- Total amount must not be negative.
- Total quantity must equal the sum of line-item quantities.
- Normalizing and re-parsing data must not alter its meaning.
- Applying the same payment request with the same idempotency key must not create a second transaction.

A generator can produce hundreds or thousands of carts with varying line counts, prices, quantities, and discount types. If an input violates a property, the test must save enough information to reproduce it.

Randomness does not automatically make tests better. A generator may create meaningless data, schema-invalid data, or data that violates business rules. The method's value lies in controlled input generation, verifying explicit properties, and preserving evidence on failure.

## 2. Pseudo-Randomness and Seeds

### 2.1. Pseudo-Random Number Generator

Most test programs use a pseudo-random number generator (PRNG). A PRNG starts from an internal state and produces a sequence of seemingly random values using a deterministic algorithm.

With the same algorithm, same version, and same seed, a PRNG typically reproduces the same output sequence. This is a useful property for testing: a failing input can be regenerated rather than left to luck.

### 2.2. What Is a Seed?

A seed is the initial value for a PRNG's state. You can think of a seed as the starting point of a data generation sequence.

Illustrative example:

~~~text
seed = 48291
generator = createRandomGenerator(seed)

value1 = generator.next()
value2 = generator.next()
value3 = generator.next()
~~~

If you re-run the same generator with seed `48291` and the same call order, the value sequence is typically regenerated. Changing the seed can produce a different sequence.

A seed is not the entire input dataset. It only helps regenerate the data sequence when the algorithm, version, call order, and configuration remain compatible.

### 2.3. Fixed Seeds vs. Varying Seeds

| Usage | Purpose | Advantage | Note |
|---|---|---|---|
| Fixed seed | Run a test set stably in CI | Easy to reproduce | May explore fewer variants if only one seed is used |
| Varying seed per run | Explore additional inputs | Expands coverage | Must record seed to reproduce |
| Multiple scheduled seeds | Broad periodic exploration | Balances stability and diversity | Must save results and bound execution time |
| Seed from failing input | Replay failures | Useful for regression | Must keep both actual input and metadata |

A common strategy is running a fixed seed in fast pipelines, then running additional seeds in periodic or exploratory jobs. When a failure is found, save the seed and failing input for replay.

### 2.4. Do Not Use Predictable Seeds to Generate Production Secrets

A PRNG with a known seed is unsuitable for generating passwords, authentication tokens, security nonces, or secret keys. If an attacker guesses the seed or state, they can predict outputs.

Production needs a cryptographically secure random number generator (CSPRNG) for security values. Tests can inject deterministic randomness to check logic, but must never replace production security mechanisms with predictable PRNGs.

## 3. A Seed Does Not Guarantee Every Failure Is Reproducible

Using the same seed is helpful but not sufficient. A test can still yield different outcomes if the environment or execution order changes.

Factors that commonly affect outcomes:

- Library version or generator algorithm.
- Order of random function calls.
- Number of workers and thread scheduling.
- Test execution order.
- Clock, timezone, and locale.
- Background data or database state.
- Application version and feature flag configuration.
- Asynchronous behavior, race conditions, and thread schedules.
- Network or external service responses.
- Operating system, architecture, or runtime platform.

For example, test A and test B share a global generator. When run standalone, A calls random first and gets the first value. When run in parallel, B may consume that value first. The seed did not change, yet A's input changed.

### 3.1. Create a Dedicated Generator per Test

Avoid shared global PRNG state if tests can run in parallel. Provision a separate generator per test or per worker:

~~~typescript
function runPropertyTest(seed: number) {
  const random = createSeededRandom(seed);
  const order = orderArbitrary.generate(random);
  return verifyOrderProperties(order);
}
~~~

If multiple generators must relate to each other, derive sub-seeds from a root seed and a stable test label. This reduces dependence on other tests' call order.

### 3.2. Control Clocks Separately

If a test generates random data containing timestamps, the same seed combined with current wall time will still produce different inputs. Pass a fixed clock or record the exact timestamp used.

### 3.3. Distinguish Random Bugs from Nondeterministic Bugs

A test failing under different seeds each time could be:

- A bug triggered by a rare input region.
- A race condition.
- Shared state leaking between tests.
- An unstable external dependency.
- A test with nondeterministic assertions or setup.

Do not label something flaky merely because the failure is hard to reproduce. First save evidence and inspect factors that may vary.

## 4. Property-Based Testing

Property-based testing verifies a general property across many automatically generated inputs, rather than checking only a single concrete example.

### 4.1. Example-Based vs. Property-Based

| Approach | Question |
|---|---|
| Example-based | Given input A, is the result B? |
| Property-based | For all valid inputs in a defined domain, does property P always hold? |

Both approaches complement each other. Fixed examples express critical business scenarios; property-based tests broaden coverage and uncover unanticipated combinations.

### 4.2. Define Properties Before Generating Data

A good property must:

- Have clear business or technical meaning.
- Be verifiable via assertions.
- Define the valid input domain.
- Not depend on a single example.
- Have an oracle independent of the implementation under test.

Example for a summation function:

~~~typescript
property("cart total equals sum of line items", arbitraryCart, cart => {
  const expected = cart.items.reduce(
    (sum, item) => sum + item.unitPrice * item.quantity,
    0
  );
  expect(calculateSubtotal(cart.items)).toBe(expected);
});
~~~

The snippet is illustrative pseudocode; exact syntax depends on the property-based testing library.

### 4.3. Commonly Used Properties

**Invariants:**

- Balance is non-negative if business rules forbid negative balances.
- Total amount is non-negative.
- Order status always belongs to the allowed state set.
- Foreign-key references always point to existing objects.

**Invertibility or round-trip:**

- Serializing then deserializing preserves data meaning.
- Encoding then decoding restores original content within the supported domain.
- Parsing then formatting does not alter the value per rules.

**Idempotence:**

- Normalizing data twice yields the same result as once.
- Processing the same event ID multiple times does not repeat side effects.
- Retrying with the same idempotency key does not create duplicate transactions.

**Monotonicity or relational properties:**

- Increasing quantity does not decrease subtotal when prices are non-negative.
- Adding a fee does not make the total lower than before.
- Reducing permissions does not grant the user more access.

### 4.4. Tailor Generators to the Domain

Generators should produce meaningful data:

- Monetary amounts use integers in minor units or an appropriate decimal type.
- Dates lie within defined ranges and timezones.
- Orders have valid linked line items, products, and customers.
- States follow valid state-machine transitions when testing normal flows.
- Invalid payloads are generated deliberately when testing validation.

If a generator creates too much meaningless data, tests waste time while discovering little valuable behavior.

## 5. Fuzz Testing and Malformed Data

Fuzz testing supplies diverse inputs—often including unusual values, malformed structures, or long strings—to uncover handling errors.

### 5.1. How Does Fuzzing Differ from Property-Based Testing?

The two methods can overlap:

- Property-based testing usually starts from a defined property and structured generators.
- Fuzzing typically focuses on bug discovery by mutating or generating inputs over a broad space, potentially including invalid inputs.

Fuzzing can test parsers, decoders, serializers, protocol handlers, and boundaries accepting untrusted data.

### 5.2. Inputs to Consider

- Empty strings, very long strings, and whitespace-only strings.
- Unicode, combining characters, emoji, and control characters.
- Negative numbers, very large numbers, boundary values, and special values.
- Empty arrays, deeply nested arrays, and duplicate elements.
- JSON with missing fields, extra fields, or wrong types.
- Nonexistent dates, invalid timezones, or boundary timestamps.
- Empty files, truncated files, malformed headers, or oversized files.
- Repeated payloads, out-of-order payloads, or unexpected fields.

Run fuzz tests only in authorized environments with bounded resources. Never send destructive payloads to production systems or third-party services.

### 5.3. Resource Bounds

Fuzzers must bound:

- Execution duration.
- Case count.
- Input size.
- Memory usage.
- Structural nesting depth.
- Retry or restart counts.

Without bounds, a generator can produce massive inputs or infinite loops, hanging CI jobs.

## 6. Shrinking: Minimizing Failing Inputs

When a complex input triggers a test failure, understanding the cause can be hard. **Shrinking** is the process of finding a smaller input that still preserves the failure.

For example, a generator produces a cart with 30 line items, 7 promo codes, and numerous attributes. The test fails. The shrinker can iteratively:

- Remove unnecessary line items.
- Reduce quantities.
- Simplify values.
- Drop optional fields.
- Shorten string lengths.

Eventually, the failure might shrink to a cart with just two lines referencing the same product at two different prices. That case is far easier to understand and turn into a regression test.

### 6.1. Shrinking Must Preserve the Failure Condition

A smaller candidate is useful only if it still reproduces the failure. The shrinker must re-evaluate the property after each mutation.

Not every generator shrinks well. For data with complex relational constraints, a shrinker must maintain minimal valid structure or know how to construct an intentional error input.

### 6.2. Distinguish Shrinking from Manual Data Editing

Shrinking is a systematic process, usually supported by the framework. Testers can simplify further manually afterward, but must verify each edit still reproduces the exact same failure.

### 6.3. Save Both the Original Input and the Shrunk Input

Preserve:

- The seed and configuration that produced the initial input.
- The full failing input.
- The minimal input after shrinking.
- Generator and framework versions.
- Assertion results and relevant logs.

The seed helps regenerate the generation process; the minimal input enables fast reproduction and readability. Both forms of evidence complement each other.

## 7. Saving Failing Inputs

When a test detects a failure, it is crucial not to lose evidence once the job ends.

### 7.1. What to Record?

A failure record should include:

| Field | Purpose |
|---|---|
| Test/property ID | Identify which property failed |
| Seed | Regenerate the random sequence |
| Original input | The actual input that triggered the failure |
| Shrunk input | The smallest failing case found |
| Generator name/version | Identify the data generation algorithm |
| Framework version | Reproduce generation and shrinking behavior |
| Application build/commit | Identify which code was tested |
| Runtime/platform | Identify the execution environment |
| Locale/timezone/clock | Reproduce formatting and time rules |
| Config/feature flags | Reproduce application conditions |
| Execution mode | Workers, concurrency, and execution order |
| Failure message/stack | Understand the failure point |
| Timestamp and run ID | Link to CI/job |

Not every test needs every field. Save enough metadata to account for factors that can influence the result.

### 7.2. Failure Record Example

~~~json
{
  "testId": "cart-subtotal-property",
  "seed": 48291,
  "generator": {
    "name": "cart-arbitrary",
    "version": "2.3.1"
  },
  "frameworkVersion": "1.8.0",
  "applicationCommit": "a1b2c3d",
  "runtime": "node-test",
  "locale": "vi-VN",
  "timezone": "UTC",
  "input": {
    "items": [
      { "unitPrice": 1200, "quantity": 2 },
      { "unitPrice": 500, "quantity": 1 }
    ]
  },
  "shrunkInput": {
    "items": [
      { "unitPrice": 1, "quantity": 1 },
      { "unitPrice": 1, "quantity": 1 }
    ]
  },
  "failure": "Expected subtotal to equal the sum of line totals",
  "runId": "ci-run-001"
}
~~~

Values are illustrative. Never include real tokens, passwords, personal data, or secrets in failure records.

### 7.3. Save Actual Inputs Instead of Only Saving Seeds

If a generator changes versions or random call order shifts, the same seed may no longer reproduce the exact old input. Therefore, for critical failures, store the failing input directly in a replayable format.

### 7.4. Choosing a Storage Format

Depending on the data type:

- JSON/YAML for simple structures.
- Binary files for parsers or binary protocols.
- Versioned fixtures for business data.
- Checksummed artifacts for large files.
- Corpus directories for fuzzing.

The format must preserve data types, encoding, meaningful ordering, and readability by the test harness.

## 8. Replaying Failures and Creating Regression Tests

A failure has lasting value only when the team can reproduce it, fix it, and verify the bug does not return.

### 8.1. Replay Process

1. Retrieve the failure record and saved input.
2. Check out the exact build/commit or identify a compatible version.
3. Install the exact generator/framework version if regenerating the generation process.
4. Restore relevant configuration, locale, timezone, and clock.
5. Run the test in replay mode with the fixed input.
6. Verify the failure still reproduces.
7. After fixing, re-run to verify PASS.

### 8.2. Two Replay Modes

**Seed-based replay:** run the generator with the recorded seed. Useful when reproducing the full exploration sequence.

**Input-based replay:** load the saved input directly without regenerating it. Useful when the generator or random algorithm has changed.

Support both when tools and data formats allow.

### 8.3. Converting Failures into Regression Cases

Once the cause is found:

- Create a fixed test for the minimal input.
- Give it a name describing the condition and expected behavior.
- Keep the seed or corpus entry if it retains exploratory value.
- Link to the confirmed defect or issue.
- Ensure the test runs reliably in the appropriate pipeline.

Do not simply leave a seed inside a long random list without assertions or notes about the discovered bug.

### 8.4. Do Not Ignore Failures Just Because a Subsequent Run Passes

If a seed fails once and passes next time, keep the failure record and investigate. It could be a race condition, shared state, external dependency, or timing factor. A passing re-run does not erase earlier failure evidence.

## 9. Corpora for Fuzz Testing

A corpus is a collection of saved inputs reused during fuzzing. A good corpus contains representative cases, past failing inputs, and structures that explore new execution branches.

### 9.1. Corpus Contents

- Small, valid seed inputs.
- Boundary inputs.
- Intentionally invalid inputs.
- Inputs that caused crashes or property violations.
- Minimized inputs.
- Metadata and classification labels.

### 9.2. Corpus Management

- Deduplicate entries where possible.
- Retain confirmed failing inputs.
- Record sources and versions.
- Bound size and entry counts.
- Group by parser, endpoint, or property.
- Exclude real sensitive data.
- Review before committing a corpus to a repository or shared artifact store.

### 9.3. Mutation-Based vs. Generation-Based Fuzzing

- **Mutation-based:** starts from existing inputs and mutates bytes, fields, or structures.
- **Generation-based:** generates new inputs from grammars, schemas, or models.

Mutation is useful when rich sample inputs exist and parsers are complex. Generation is useful when structured data and business relationships are required. Both approaches can be combined.

### 9.4. A Corpus Is Not a Complete Test Suite

A corpus reflects what has been saved and what the fuzzer has discovered. It does not prove the entire input domain is covered. Combine it with requirement analysis, intentional test cases, and appropriate coverage metrics.

## 10. Randomized Testing in Parallel Environments

Tests may run across multiple workers for speed, but random usage and shared state must be controlled.

### 10.1. Separate Seeds per Worker

Each worker should have its own seed or random stream, which can be derived from a root seed and a stable worker ID. When a worker fails, the report must record the root seed, worker seed, and concrete input.

### 10.2. No Execution-Order Dependence

Test A must not mutate a global generator and cause Test B to receive different inputs. Avoid:

- Global random state.
- Shared mutable fixtures.
- Shared database records.
- Cleanup deleting another worker's data.
- Tests depending on prior tests having run.

### 10.3. Concurrency Is a Separate Testing Dimension

If the goal is finding race conditions, design concurrency intentionally:

- Specify worker counts and synchronization points.
- Use barriers/latches to create controlled contention.
- Record event timelines or observed orderings.
- Save inputs, seeds, and execution traces.
- Set timeouts and resource bounds.

Merely increasing random request counts does not guarantee creating the necessary contention condition.

## 11. Controlling Generators and Data Quality

A good generator creates diverse data that remains meaningful within the domain under test.

### 11.1. Domain Constraints

Example for orders:

- Quantity is a positive integer.
- Unit price is non-negative.
- Currency belongs to the supported set.
- Customer ID references an existing customer.
- Totals align with line items.
- States and timestamps follow state transition rules.

To test validation, generate inputs violating each constraint deliberately. Do not let data accidentally violate multiple rules so that expected outcomes become unclear.

### 11.2. Distributions and Weights

A generator can sample uniformly or with weights. If every state has equal probability while some states are very rare in business workflows, tests may spend too much time on low-risk cases.

Consider combining:

- Fixed example sets for critical paths.
- Frequency- or risk-weighted generators.
- Higher weights on boundary values.
- Dedicated generators for rare states.

### 11.3. Ensure Generators Do Not Miss Branches

Track statistics on generated inputs:

- How many null/empty cases.
- How many values in each partition.
- How many states.
- How many repeated relationships.
- How many near-boundary values.

Statistics reveal whether generators actually produce intended cases. Never rely solely on iteration count.

## 12. Reproducing Failures When Generators or Applications Change

Seeds can be tied to specific algorithms. Upgrading libraries may alter random sequences or shrinking behavior.

### 12.1. Record Versions

Record versions of:

- Test framework.
- Property-based/fuzz library.
- Generator and schema.
- Runtime and OS when relevant.
- Application build.

### 12.2. Keep Inputs as Independent Evidence

For critical bugs, saved inputs should be replayable without needing the old generator. Write a replay harness that reads fixtures directly.

### 12.3. Corpus Migration

When schemas change:

- Determine whether old inputs remain valid.
- Write versioned converters if needed.
- Preserve originals when they serve as defect evidence.
- Never silently edit inputs in ways that destroy the failing condition.
- Run replays before and after migration to verify.

### 12.4. Distinguish Regression from Exploratory Seeds

Seeds used for exploration can vary on a schedule. Inputs confirming defects should become stable fixtures/regressions. Manage the two groups separately so fast CI jobs do not depend on long exploratory runs.

## 13. Security and Privacy of Failure Records

Failing inputs can contain sensitive data, especially when failures are discovered in integration environments or derived from user data.

### 13.1. Do Not Store Secrets in Artifacts

Never store:

- Passwords, access tokens, or refresh tokens.
- API keys, private keys, or secrets.
- Card numbers or payment verification codes.
- Unnecessary personal information.
- Real cookies or session identifiers.

### 13.2. Use Synthetic Data

Whenever possible, reproduce failures using synthetic data. If preserving real input structure is necessary, review usage permissions, minimize data fields, mask properly, and check re-identification risk per policy.

### 13.3. Access Control and Retention

- Grant artifact access only to teams investigating the failure.
- Set retention limits.
- Record source and purpose.
- Delete or replace artifacts when no longer needed.
- Never attach full raw inputs to public issues.

### 13.4. Seeds Are Not Secrets, Yet Can Still Expose Data

A normal PRNG seed is not a credential. However, if data generated from a seed can reconstruct sensitive information or trial token sequences, manage both the seed and generator as part of the artifact. Never use test seeds to regenerate production security tokens.

## 14. Integrating into CI and Development Workflows

A practical strategy separates fast, stable tests from extended exploratory jobs.

### 14.1. Suggested Pipeline

~~~mermaid
flowchart TD
    A["Commit"] --> B["Unit and example-based tests"]
    B --> C["Property tests with fixed seed"]
    C --> D["Replay saved failure corpus"]
    D --> E["Fast CI result"]
    E --> F["Scheduled job: multiple seeds and fuzz budget"]
    F --> G["Shrink and save failure artifacts"]
    G --> H["Create regression case once confirmed"]
~~~

### 14.2. Failure Handling Rules

When a job detects a failure:

1. Stop or bound the generator per budget.
2. Save seed, original input, shrunk input, and metadata.
3. Preserve relevant logs/traces.
4. Classify as crash, assertion failure, timeout, or environment error.
5. Produce a replay command or artifact.
6. Never erase failures simply because a subsequent retry passes.

### 14.3. Managing Execution Time

- Set iteration counts for fast pipelines.
- Set dedicated time budgets for fuzz jobs.
- Limit input sizes.
- Run long jobs on a schedule or appropriate branches.
- Keep confirmed corpora in the regression suite.
- Track runtime and failure rates across versions.

### 14.4. Informative Reporting

A single line reading "property test failed" is insufficient. Reports must include test ID, seed, input or artifact path, attempt count, shrink result, commit, runtime, and replay command.

## 15. Practical Example: Finding a Cart Summation Bug

### 15.1. Property to Check

For every valid cart, subtotal must equal the sum of each unit price multiplied by quantity:

~~~text
subtotal(cart) = sum(item.unitPrice * item.quantity)
~~~

### 15.2. Generator

Generates:

- 1 to 20 line items.
- Non-negative integer prices within the supported range.
- Quantities from 1 to 50.
- Potentially duplicate product IDs if business rules allow multiple lines for the same product.
- Consistent currency within a single cart.

### 15.3. Hypothetical Failure

The test finds a cart with two lines for the same product. The summation function accidentally overwrites the previous line by product ID instead of summing both lines.

### 15.4. Shrinking

From a 12-line cart, the shrinker gradually eliminates unnecessary lines. The remaining failure:

~~~json
{
  "items": [
    { "productId": "p1", "unitPrice": 10, "quantity": 1 },
    { "productId": "p1", "unitPrice": 10, "quantity": 1 }
  ]
}
~~~

Expected subtotal is 20, yet the implementation returns 10.

### 15.5. Saving and Replaying

Save:

- The seed that generated the initial cart.
- The minimal input above.
- Test ID and generator version.
- Failing commit.
- Assertion expected/actual.

After fixing, add a fixed regression test for two lines with the same product. Keep the property test to continue generating other cases.

## 16. Anti-Patterns When Using Randomness and Seeds

| Poor Practice | Consequence | Improvement |
|---|---|---|
| Using randomness without recording seed | Failure cannot be reproduced | Record seed and input |
| Saving only the seed | Generator changes yield different inputs | Save actual input as well |
| Using global random state | Order- and concurrency-dependent tests | Per-test/per-worker generators |
| Running one seed forever | Explores few variants | Add controlled multi-seed jobs |
| Unconstrained randomness | Meaningless data, hard-to-classify failures | Generate per schema/domain |
| No shrinking | Failing inputs are overly complex | Use a shrinker or controlled minimization |
| Ignoring failures if next run passes | Loses flaky/race evidence | Save records and investigate |
| Not recording generator version | Cannot spot algorithm differences | Record version and config |
| Using predictable PRNGs for real tokens | Security risk | Use CSPRNGs in production |
| Saving inputs with real data | Information leakage via artifacts | Use synthetic/masked data and access control |
| Unbounded fuzzing | Hung jobs or resource exhaustion | Set time, memory, and size budgets |
| Keeping corpus without review | Bloated, redundant corpus | Label, deduplicate, and bound |

## 17. Checklist for Reproducible Randomized Tests

### Design

- [ ] Property or fuzz target is clearly written.
- [ ] Generator reflects schema and domain rules.
- [ ] Valid and invalid domains are defined.
- [ ] Bounds exist on iterations, duration, size, and memory.
- [ ] Strategy exists for seeds and isolated random streams.

### Execution

- [ ] Seed and test/property ID are recorded.
- [ ] Generator/framework versions and application build are recorded.
- [ ] Clock, locale, timezone, and relevant config are controlled.
- [ ] Tests do not share random state unintentionally.
- [ ] Failures are shrunk when supported by tools.

### On Failure

- [ ] Original input and shrunk input are saved.
- [ ] Failure message, stack, logs/traces, and run ID are saved.
- [ ] Replay command or harness is available.
- [ ] Assertion failure, crash, timeout, and environment error are distinguished.
- [ ] Failures are not dismissed solely because a retry passed.

### After Confirmation

- [ ] Stable regression test is created.
- [ ] Labeled and versioned corpus entry is saved.
- [ ] No secrets or unnecessary personal data are included.
- [ ] Owner is assigned and linked to defect when appropriate.
- [ ] Artifact retention and access policy are established.

## 18. Practice Exercises

### Exercise 1 — Designing Properties

**Scenario:** A product-code normalization function trims leading/trailing whitespace and converts letters to uppercase.

Propose two properties verifiable with random data.

**Suggested Answer:**

- Output contains no leading or trailing whitespace.
- Applying normalization twice produces the same result as applying it once (idempotent).
- Inputs differing only in letter case and outer whitespace must produce identical normalized outputs.

Define the supported character domain clearly before writing the generator.

### Exercise 2 — Non-Reproducible Failure

**Scenario:** A property test fails in CI, yet re-running locally with the same seed passes.

List metadata to compare.

**Suggested Answer:**

- Framework/generator and runtime versions.
- Commit/build.
- Random call order and per-worker seeds.
- Worker count and concurrency.
- Clock, timezone, and locale.
- Background data and configuration.
- Actual input that triggered the failure.
- Trace or event schedule if a race occurred.

### Exercise 3 — Choosing What to Save

**Scenario:** A fuzzer finds a parser bug with a 4 MB binary file. The shrinker produces a 37-byte file that still crashes.

What should be saved?

**Suggested Answer:**

- Original 4 MB file and minimized 37-byte file.
- Checksum, size, and format.
- Seed, fuzzer version, and parser build.
- Crash signature, stack/trace, and replay command.
- Corpus label and discovery timestamp.
- Verify the file contains no sensitive data before sharing.

### Exercise 4 — Converting a Failure to Regression

**Scenario:** A property test discovers that sending the same webhook twice creates two refunds.

Describe the regression test to create.

**Suggested Answer:**

- Fixture with a captured payment and a refund event with a defined event ID.
- Send the same webhook twice.
- Expected: only one refund and one valid state transition.
- Assert side-effect count, final state, and audit/events.
- Save original input/seed if helpful for regenerating the discovery sequence; the regression test uses a fixed fixture.

## 19. Self-Check Questions

**Question 1.** What does a seed do?  
**Answer:** Initializes a PRNG to regenerate a data sequence given the same algorithm, version, configuration, and call order.

**Question 2.** Why might saving only the seed be insufficient?  
**Answer:** The generator or call order can change; actual inputs and metadata must be saved for accurate replay.

**Question 3.** What does property-based testing verify?  
**Answer:** A general property across many inputs generated within a defined domain and constraints.

**Question 4.** What is shrinking?  
**Answer:** The process of reducing a failing input while preserving the failure to make it easier to understand and reproduce.

**Question 5.** Can fuzz testing use invalid data?  
**Answer:** Yes. It often explores parsers and data boundaries using malformed or unexpected inputs within safe limits.

**Question 6.** Why shouldn't a predictable PRNG be used for production tokens?  
**Answer:** Attackers can predict outputs if they know or infer the seed/state; CSPRNGs are required for security values.

**Question 7.** What should be done after confirming a failure?  
**Answer:** Save evidence, create a replay, fix the root cause, and add a stable regression test.

## Key Takeaways

Randomness expands input coverage and uncovers unanticipated combinations. Seeds allow regenerating data sequences, but are trustworthy only alongside generator versions, call order, configuration, environment, and relevant state. Property-based testing checks properties over many inputs; fuzzing explores how systems react to diverse or malformed data.

On failure, save the actual input, seed, shrunk input, tool versions, build, and necessary metadata. Replay via seed or fixed input, verify the root cause, and convert confirmed cases into regression tests. Manage corpora and artifacts with bounds, never leak sensitive data, and never use predictable PRNGs for production secrets. A randomized test is truly useful only when failures can be explained, reproduced, and prevented from recurring.
