# Saving seeds and counterexample inputs for reproduction

In **VALIDATION_TESTING_TEST_DESIGN**, property-based testing generates many inputs via data generators to verify a general rule rather than running only a few fixed examples. When an input causes a property to fail, the framework typically attempts to shrink the data to find a simpler counterexample. That counterexample is highly valuable: it pinpoints the concrete condition under which the rule is violated and can become a regression test.

To investigate and fix the defect, the team must be able to reproduce the failing run. A seed reinitializes the pseudorandom data generation sequence under compatible conditions. However, a seed alone is not always sufficient. You should also save the shrunk counterexample input, shrink path or replay parameters, framework version, generator configuration, and relevant environment details.

This lesson walks through creating a verifiable reproduction record, saving seeds alongside counterexamples, replaying failures, converting counterexamples into regression tests, and protecting sensitive data in artifacts.

## 1. Why save seeds and counterexamples?

Property-based testing can uncover input combinations that test authors never anticipated. When a property fails, the team must answer:

- Which input caused the test to fail?
- From which seed and configuration did the framework generate that input?
- After shrinking, what is the smallest or simplest counterexample?
- Can that exact failing run be replayed?
- Does the defect still occur on the current code revision?
- Can a fixed example be added to prevent the defect from recurring?

If only the message "property failed" is saved, investigators may not know the failing data. If only the seed is saved, reproduction can fail once the framework, generator, or execution order changes. If only the shrunk counterexample is saved without context, the team can rerun that example but struggles to recreate the initial generation and shrinking process.

Therefore, a strong record should save all of:

1. **Seed and replay info:** supports recreating the data generation process.
2. **Exact counterexample:** the input that caused the property to fail, typically post-shrinking.
3. **Test run metadata:** identifies the framework, generator, configuration, and environment.
4. **Failure evidence:** failing assertion, stack trace, actual output, and relevant state.

## 2. Distinguishing seed, initial input, and shrunk counterexample

These three elements serve distinct roles:

| Element | Meaning | Purpose |
|---|---|---|
| Seed | Initial state for the pseudorandom generator | Reproduces the input generation sequence under compatible conditions |
| Generated input | Input generated during the run that uncovered the defect | Records the original failing example |
| Shrunk counterexample | Minimized input that still causes the property to fail | Reproduces the defect via a small, understandable example |

For example, a framework generates a list of many elements and uncovers a processing bug. The shrinker can drop elements, reduce numbers, or shorten strings to find a shorter counterexample. The final input after shrinking may look very different from the original input.

Do not confuse a seed with a counterexample. The seed controls the generation process; the counterexample is the concrete data proving the property false.

### Why is the shrunk counterexample usually more important?

- Easy to read and understand the failing condition.
- Contains less irrelevant data.
- Easy to place into a fixed test.
- Produces concise bug reports.
- Pinpoints the minimal boundary or failing combination.

Nevertheless, the initial input still holds value. It may reveal that the defect occurs in complex data or involves multi-element relationships stripped away by shrinking. For bugs dependent on size, ordering, or state, keep both the generated input and shrunk counterexample when possible.

## 3. A seed does not guarantee reproduction in all conditions

A seed is meaningful only when the data generation process and execution environment are compatible. Outcomes can change if:

- Framework version changes generation or shrinking algorithms.
- Generators or generator composition order change.
- Example count, size, shrink limit, or filter settings change.
- Test execution order changes or tests run in parallel.
- Runtime, libraries, or platform alter data handling.
- The test depends on wall-clock time, timezone, locale, or external data.
- The test uses shared state or randomness sources outside the framework.
- The defect depends on race conditions or thread/task scheduling.

Consequently, never write "having a seed guarantees reproduction" as an absolute promise. Save enough information to reproduce under identical conditions, and prioritize saving the concrete counterexample so it can run independently of the generator.

### Seeds and separate randomness sources

A test may involve multiple randomness sources:

- The property-based framework's seed.
- Seeds of auxiliary data-generation libraries.
- Application-level randomness.
- Random values from external services.
- Scheduler or concurrency simulator randomness.

If only the framework seed is saved while the application calls another random source, results can diverge. When randomness outside the framework affects the failure, inject a seeded random source or record the generated outputs of that source.

## 4. Collecting metadata for a failing run

A reproduction record should capture at minimum:

| Field | Content |
|---|---|
| Test/property ID | Unique name of the failing property |
| Code revision | Commit or version identifier under test |
| Framework | Name and version of the property-based framework |
| Generator version | Custom generator version if applicable |
| Seed | Exact seed value preserving type and format |
| Shrink path | Path or token the framework uses to replay the counterexample, if supported |
| Generated input | Initial input, if provided by the framework |
| Shrunk counterexample | Final input that still causes the property to fail |
| Run settings | Example count, size, shrink limit, filters, timeouts |
| Runtime | Language, runtime version, required platform |
| Environment | Locale, timezone, influential configuration |
| Failure | Assertion name, expected/actual, stack trace |
| Timestamp | Execution timestamp in a clear standard format |

Not every test needs every field. Save details that affect reproducibility, investigation, or auditing. If the framework produces a standard reproduction artifact, prefer keeping that artifact intact rather than converting it and losing information.

### Additional details for asynchronous defects

For race conditions or event-order-dependent bugs, a seed may not suffice. Consider saving:

- Event schedules or operation traces.
- Start/completion order of tasks.
- Virtual clock or controlled timestamps.
- Scheduler seed if supported by the framework.
- Triggered barriers, delays, or synchronization points.
- Correlation IDs linking events from the same run.

Do not rely on real wall-clock timestamps as the sole reproduction mechanism if controlled clocks or schedulers can be used instead.

## 5. Saving counterexamples losslessly

Counterexample inputs must be serialized accurately enough to deserialize into the exact values received by the property.

Data types requiring attention:

| Data Type | Storage Risk |
|---|---|
| Large integer | Some formats or runtimes may lose precision |
| Decimal/money | Converting to floating point can alter values |
| Float | Must preserve exact representation, including `NaN` or `Infinity` if in domain |
| Date/time | Loss of timezone or precision |
| Bytes/binary | Text conversion can corrupt bytes |
| Unicode | Unintended normalization or wrong encoding can alter code points |
| Map/set | Order may not be preserved or may carry meaning |
| Enum/tagged union | Type information can be lost if only display values are saved |
| Null/undefined/missing | May collapse into the same state |

Plain JSON does not directly represent every data type. For example, standard JSON lacks native bytes, `BigInt`, `undefined`, `NaN`, or `Infinity`. When such types belong to the input domain, use a schema with tagged values, a custom codec, or an artifact format supported by the framework.

### Preserving differences between missing, null, and empty values

These three cases can trigger different code paths:

- Field omitted from object.
- Field present with `null` value.
- Field present with empty string or empty collection.

The serializer must preserve those distinctions. If saving and reloading turns `missing` into `null`, the counterexample may no longer reproduce the original defect.

### Avoiding unintended counterexample normalization

Do not trim strings, change letter case, normalize Unicode, sort collections, or round numbers when writing artifacts unless required by the data contract. Seemingly harmless changes can erase the exact condition triggering the bug.

## 6. Reproduction artifact format

A structured storage format helps CI, developers, and investigation tools read the same data. Example:

~~~yaml
schemaVersion: 1
failureId: PBT-ORDER-TOTAL-0042
property:
  id: order-total-never-negative
  requirement: REQ-ORDER-PRICE-07
source:
  revision: 7f3a91c
  testFile: tests/property/order-total.spec.ts
  testName: order total remains non-negative
framework:
  name: example-property-runner
  version: 4.2.1
generator:
  id: order-input-generator
  version: 2
replay:
  seed: "184467"
  shrinkPath: "12:3:1"
  examples: 500
  maxShrinks: 1000
  size: 40
counterexample:
  encoding: tagged-json-v1
  value:
    unitPriceCents: 50000
    quantity: 50000
failure:
  expected: "total >= 0"
  actual: "total = -1794967296"
  errorType: AssertionError
environment:
  runtime: "Node.js 22.x"
  locale: "vi-VN"
  timezone: "UTC"
~~~

This is an illustrative structure. Seed, `shrinkPath`, and configuration values must come from real framework output; never fabricate these values in real reports. The counterexample above also merely illustrates a 32-bit integer overflow bug if the implementation casts the product via a bitwise operation.

### Separating metadata and payload when needed

For large counterexamples, store metadata in one file and payload in separate files:

~~~text
artifacts/
  PBT-ORDER-TOTAL-0042/
    manifest.yaml
    counterexample.bin
    generated-input.json
    failure.log
    trace.jsonl
~~~

Create only the files actually needed. If payloads are small, a single artifact may be easier to manage. If payloads contain binary or large data, use separate files with declared checksums and encodings.

## 7. Workflow for recording a property failure

When the framework discovers a counterexample:

1. Preserve the failing output before rerunning or modifying the test.
2. Record test/property ID and code revision.
3. Capture the seed and replay settings reported by the framework.
4. Capture the initial generated input if available.
5. Capture the post-shrinking counterexample.
6. Capture the shrink path or reproduction token if supported by the framework.
7. Serialize inputs using a codec preserving types and values.
8. Save assertion details, expected/actual values, and stack trace.
9. Record potentially influential environment settings.
10. Verify the artifact contains no secrets or out-of-scope personal data.
11. Attempt replay in the same environment and record the outcome.

Do not delete artifacts after a replay happens to PASS. An intermittent bug may require multiple runs or extra traces. Record replay status rather than replacing evidence with an unsupported conclusion.

## 8. Replaying with a seed

Seed replay typically requires:

- The same property or test ID.
- The same generator and settings.
- The same framework version or declared compatible version.
- The same seed.
- The same execution order if tests depend on shared state.
- The same secondary random sources if any exist.

Workflow:

1. Check out the code revision recorded in the artifact.
2. Install the matching runtime and dependency versions.
3. Run the exact property with the saved seed.
4. Keep example count, size, and shrink limit configurations identical.
5. Compare generated input and counterexample against the artifact.
6. Record whether the framework reproduces the failure, generates different data, or passes.

If the framework supports shrink paths or replay tokens, save and use the framework's exact format. Shrink paths can depend on versions and generator structure; never assume one version's token works on another version.

### Seed replay does not replace exact replay

To reproduce a failure quickly, run the saved counterexample directly without regenerating hundreds or thousands of examples. This is exact replay:

~~~text
load counterexample artifact
decode with the declared codec
execute the same property with the saved input
assert that the original failure is reproduced
~~~

Exact replay separates product defects from generator differences. Seed replay is useful when recreating the original exploration or shrinking process.

## 9. Replaying with a fixed counterexample

A shrunk counterexample can be added to the property's fixed example set. Every test run then verifies that previously failing input.

Illustrative example:

~~~ts
type OrderInput = {
  unitPriceCents: number;
  quantity: number;
};

function calculateTotal(input: OrderInput): number {
  return (input.unitPriceCents * input.quantity) | 0;
}

function totalIsValid(input: OrderInput): boolean {
  return calculateTotal(input) >= 0;
}

const knownCounterexample: OrderInput = {
  unitPriceCents: 50000,
  quantity: 50000
};

// Regression test: verify the old counterexample is still caught
// or verify the new implementation properly fixes the bug.
~~~

This example illustrates an implementation overflowing when coercing a product to a 32-bit integer. Post-fix regression tests should verify exact business outcomes across the value domain, not merely check that the old code no longer returns a negative number.

If the framework provides decorators or helpers for adding fixed examples, use them to attach the counterexample to the property. Otherwise, write a separate test using the same property/oracle and saved input.

### Do not save only one example if a defect has multiple forms

A defect may have multiple counterexamples involving:

- Different boundary values.
- Different data types.
- Element ordering.
- Element counts.
- Unicode or encoding.
- Prior state.
- Concurrency or event ordering.

Retain distinct valuable counterexamples. Group them into a regression corpus with IDs, discovery sources, and retention reasons.

## 10. Shrinking and the meaning of minimal counterexamples

Shrinking is the process where the framework tries replacing a failing input with simpler inputs that still fail the property. Depending on the generator, the shrinker can:

- Reduce numbers or lengths.
- Remove elements from lists.
- Shorten strings.
- Replace objects with smaller structures.
- Move values toward boundaries or defaults.
- Simplify choices in tagged unions.

The goal is reducing counterexample complexity, not necessarily finding the smallest value under a single mathematical ordering.

### Shrinkers may fail to find a good counterexample

This can occur when:

- The generator lacks an appropriate shrink strategy.
- Cross-field constraints make many shrink steps produce invalid data.
- The property depends on state or ordering the shrinker cannot preserve.
- The bug appears only at large sizes or complex structures.
- The test is non-deterministic, making failure outcomes unstable.
- Shrink limits or timeouts expire before finding a simple example.

Hence, save both the final counterexample and shrink metadata. If no shrink path is available, state explicitly that the framework reports only the shrunk counterexample or does not support replaying the shrink process.

### A smaller counterexample is not always easier to understand

A shrinker can yield a short input that is obscure in business terms. In that case, create an equivalent, more readable example for the regression suite while keeping the original raw artifact intact for traceability.

Do not alter a counterexample and label it the original raw data. Distinguish:

- Raw counterexample: exact data reported by the framework.
- Normalized presentation: readable formatting without altering values.
- Regression example: data selected for a fixed test, possibly a verified business-equivalent representation.

## 11. Example: reproducing an order total calculation bug

Suppose a property states:

~~~text
For unitPriceCents >= 0 and quantity >= 0:
  total = unitPriceCents * quantity
  total is non-negative
  total does not exceed specified data-type limits
~~~

The generator produces many `(unitPriceCents, quantity)` pairs. An implementation casting results to 32-bit integers can return negative numbers when the product overflows.

Workflow:

1. Framework discovers a price/quantity pair making `total` negative.
2. Framework shrinks the pair to find a simpler counterexample.
3. Team saves seed, config, raw input, and shrunk input.
4. Team runs exact replay with the shrunk input to confirm the bug.
5. Team verifies the business value domain and allowed numeric types.
6. Team fixes the calculation or enforces input bounds per requirements.
7. Team adds a regression example and continues running the property across the domain.

Assertions can include:

- `total` equals the reference calculation in the smallest currency unit.
- `total` is non-negative within the valid input domain.
- Out-of-limit values are handled per contract without wrapping negative.
- Stored data and returned data are consistent.

Do not assert only `total >= 0` if requirements specify the exact total. An implementation could always return `0` and still pass that weak assertion.

## 12. A property failure is not always a product defect

When a property fails, triage the root cause:

| Category | Symptom | Action |
|---|---|---|
| Product defect | Valid input produces output violating requirements | File defect and keep counterexample |
| Property/oracle defect | Rule in property does not match spec | Verify requirements and fix property |
| Generator defect | Generator produced input outside allowed domain | Fix generator or constraint |
| Shrinker defect | Shrunk input is invalid or no longer reproduces | Inspect shrink strategy |
| Environment issue | Unstable dependency, clock, or config | Control environment and dependencies |
| Flaky/concurrency issue | Failure depends on schedule or race conditions | Capture trace and control scheduler |

Before marking a product defect, confirm the counterexample lies within the valid input domain per requirements. If the generator produced out-of-domain data, the property may be testing a contract different from the intended one.

Do not discard a counterexample merely because it is hard to reproduce. Keep the artifact and track its investigation status.

## 13. Storing artifacts and organizing a regression corpus

A directory structure that can be used:

~~~text
test-artifacts/
  property-based/
    order-total-never-negative/
      PBT-ORDER-TOTAL-0042/
        manifest.yaml
        counterexample.json
        failure.log
        trace.jsonl
      regression/
        order-total-overflow-001.json
        order-total-zero-quantity-001.json
~~~

Principles:

- Every failure gets a stable ID.
- Property name and requirement are linked.
- Artifacts are not overwritten by subsequent runs.
- Regression corpus is reviewed like test code.
- Metadata indicates counterexample source and discovery revision.
- Retention policies cover temporary artifacts vs. promoted regression artifacts.
- CI can download artifacts from failing runs.

If CI stores artifacts by job/run ID, maintain links between test reports and downloadable files. Do not rely solely on console logs, as logs can be truncated or expire.

### Checksums and integrity

For large or binary payloads, store checksums alongside encoding and byte size. When reloading:

1. Verify checksum.
2. Decode with the declared codec.
3. Validate schema.
4. Cross-check values against the manifest.
5. Run the property with the loaded input.

Checksums detect file modification; they do not prove content validity. Schema validation and replay are still needed.

## 14. Security and privacy of counterexamples

Counterexample inputs can contain sensitive data if generators sample from production copies, logs, or production-derived fixtures. Before storing or sharing:

- Strip passwords, tokens, session IDs, secrets, and private keys.
- Avoid storing real personal data unnecessarily.
- Use synthetic data sharing the same failure-triggering traits.
- Preserve data structures and relationships needed for reproduction.
- Restrict access permissions on artifacts.
- Set retention and deletion schedules per policy.
- Avoid putting sensitive payloads in filenames, URLs, or public logs.

Redaction can alter the failing condition. Where structure must be preserved, substitute synthetic values with the required type, length, or relationships and re-verify the counterexample after replacement.

If sanitization is impossible without losing reproducibility, store the artifact in access-controlled storage and share only safely redacted versions.

## 15. Time-, locale-, and environment-dependent failures

Seeds cannot pin every external factor. A property can fail due to:

- Changing current wall-clock time.
- Differing time zones or daylight saving rules.
- Locale affecting number formatting or collation.
- Differing Unicode or string-processing library versions.
- Different database contents.
- External APIs returning altered responses.
- File system or directory listing order differences.

When these factors matter:

- Use a virtual clock or pass fixed timestamps.
- Pin locale/timezone per contract.
- Use fixtures and stubbed external services.
- Record relevant library/runtime versions.
- Save actual boundary inputs from integration points.
- Record database config or schema version if relevant.

Do not dump the entire environment mechanically. Identify which factors can alter the property and record those.

## 16. Reproducing non-deterministic and concurrency bugs

A property can fail intermittently when operations execute concurrently. A generator seed may reproduce the inputs but not thread or task ordering.

To improve reproducibility:

1. Use a test scheduler or runtime capable of controlling execution order if available.
2. Save operation traces, synchronization points, and event orders.
3. Record separate seeds for generator and scheduler if supported by the framework.
4. Use virtual clocks for timeouts and deadlines.
5. Keep parallelism configuration identical.
6. Run exact replay multiple times to measure stability.

If scheduler control is unavailable, document the reproduction rate and environment. Do not claim stable reproduction just because another random run also failed.

## 17. Turning counterexamples into regression tests

Once a product defect is confirmed:

1. Identify the violated rule.
2. Identify the minimal counterexample and valid input data.
3. Create a fixed regression test using that exact counterexample.
4. Ensure assertions verify correct behavior per requirements.
5. Keep links to the original artifact, seed, and bug ID.
6. Run the regression test on the fixed build.
7. Rerun the property to keep searching for other counterexamples.

Fixed regression tests ensure known defects do not return. Property-based tests keep exploring inputs beyond the saved examples. The two complement each other.

### Do not replace a property with a list of examples

Adding a counterexample to a fixed test and deleting the property loses the ability to explore new inputs. Keep the general property and add the counterexample as a regression example.

### When not to add a counterexample to the regression corpus

Not every counterexample must be retained:

- The bug belonged to a fixed generator or property rather than SUT behavior.
- The counterexample completely duplicates an existing example.
- The input is invalid, out-of-domain, and outside test objectives.
- The artifact contains sensitive data that cannot yet be handled safely.

Even when not retained for regression, document the exclusion decision and rationale per defect management workflows.

## 18. Investigation workflow from CI

When CI reports a property failure:

1. Open the report to get property ID, revision, seed, and counterexample.
2. Download the full artifact, not just truncated logs.
3. Verify checksums and schema if present.
4. Run exact replay with the counterexample.
5. Run seed replay in a compatible environment.
6. Compare actual result against expected property.
7. Classify as product, property, generator, shrinker, or environment issue.
8. Create a regression test if a product defect is confirmed.
9. Link bug, fix commit, and original artifact.
10. Retain replay outcomes and investigation conclusions.

If exact replay PASSES while seed replay FAILS or vice versa, inspect generator version, shrink path, execution order, shared state, and environment. That discrepancy is diagnostic data—never erase it by rerunning until PASS.

## 19. Counterexample report template

A short report can use this template:

~~~text
Failure ID: PBT-ORDER-TOTAL-0042
Property: order total is valid for all accepted inputs
Requirement: REQ-ORDER-PRICE-07
Code revision: <commit>

Reproduction:
  Framework: <name and version>
  Generator: <name and version>
  Seed: <exact seed>
  Shrink path: <path/token, if available>
  Settings: <examples, size, shrink limit, filters>

Counterexample:
  <exact typed input>

Expected:
  <property that must hold>

Actual:
  <observed value or exception>

Environment:
  <runtime, locale, timezone, relevant dependencies>

Replay:
  Exact replay: PASS/FAIL
  Seed replay: PASS/FAIL/NOT AVAILABLE

Disposition:
  PRODUCT_DEFECT / PROPERTY_DEFECT / GENERATOR_DEFECT /
  SHRINKER_DEFECT / ENVIRONMENT_ISSUE / UNDER_INVESTIGATION

Regression:
  <test ID or reason not added>
~~~

Placeholders in angle brackets must be replaced with real data. If the framework does not provide a shrink path or support exact replay, record `NOT AVAILABLE` rather than inventing values.

## 20. Common mistakes when saving seeds and counterexamples

1. **Saving only the seed.** Loses the concrete input and may not reproduce when generator/framework changes.
2. **Saving only the counterexample.** Can replay the bug, but cannot recreate generation and shrinking.
3. **Saving pre-shrink input while discarding post-shrink input.** Harder to understand the minimal counterexample found by the framework.
4. **Not saving framework version.** The same seed can yield different data in newer versions.
5. **Not saving generator settings.** Example counts, sizes, and filters affect the run.
6. **Lossy serialization.** Missing, null, bytes, decimals, or timestamps may be altered.
7. **Auto-normalizing data.** Trimming, case conversion, or sorting can erase the failing condition.
8. **Not saving shrink path when supported.** Harder to recreate exact minimization.
9. **Relying on seeds to reproduce race conditions.** Scheduler ordering may not be deterministic.
10. **Not validating artifacts upon reload.** Corrupted files or wrong codecs produce different inputs.
11. **Not converting confirmed bugs into regression tests.** Bugs may reappear.
12. **Storing sensitive data in artifacts.** Counterexamples may expose secrets or personal information.
13. **Deleting artifacts after a passing replay.** Intermittent defects lose critical traces.
14. **Dropping the property after adding a fixed example.** Loses ability to explore new inputs.

## 21. Pre-closure checklist for a property failure

- [ ] Property ID, requirement, and code revision recorded.
- [ ] Exact seed saved with original type and format.
- [ ] Framework and generator versions saved.
- [ ] Example count, size, shrink limit, and relevant filters saved.
- [ ] Initial generated input saved if available.
- [ ] Post-shrinking counterexample saved.
- [ ] Shrink path or reproduction token saved if supported by framework.
- [ ] Serializer preserves types, values, and missing/null distinctions.
- [ ] Artifact reloaded and integrity-checked.
- [ ] Exact replay attempted or reason for inability documented.
- [ ] Seed replay attempted in a compatible environment.
- [ ] Relevant runtime, locale, timezone, and environment factors recorded.
- [ ] Artifact exposes no secrets or out-of-scope personal data.
- [ ] Failure properly triaged and classified.
- [ ] Product counterexample evaluated for regression test addition.
- [ ] General property maintained to continue exploring inputs.

## 22. Practice exercise

A property tests a shipping fee calculation feature:

~~~text
For weight > 0 and zone in supported set:
  shippingFee(weight, zone) >= 0
  fee does not decrease as weight increases within the same zone
  same input always gives same result within the same policy version
~~~

In one run, the framework reports the second property failed and shrinks the input to a small weight pair.

Perform the following:

1. Identify metadata to save besides the seed.
2. Distinguish the initial generated input from the post-shrinking counterexample.
3. Design an artifact containing schema, framework version, generator version, seed, shrink path, settings, and typed input.
4. Define how to replay by seed and how to replay the counterexample directly.
5. Identify environmental factors that could alter fees, such as policy version, locale, or config data.
6. Write a fixed regression test for the confirmed counterexample.
7. Identify when extra traces are needed if the bug depends on concurrent policy updates.
8. Propose a sanitization approach if inputs came from real customer profiles.

**Self-assessment criteria:** Able to replay inputs accurately; distinguishes seed from counterexample; recognizes limits of seeds; artifact preserves data types; failure is triaged; valid counterexamples become regression tests; stored data is secure.

Seeds reproduce the data generation process under compatible conditions, while counterexamples store the exact inputs that broke the property. When teams preserve both alongside metadata, shrink information, and evidence, property-based failures can be reliably reproduced, investigated, and turned into dependable regression tests.
