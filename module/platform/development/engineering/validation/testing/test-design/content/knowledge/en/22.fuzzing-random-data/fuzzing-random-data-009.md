# Converting Discovered Cases into Deterministic Regression Tests

In **VALIDATION_TESTING_TEST_DESIGN**, fuzzing produces diverse inputs to uncover defects that fixed example test suites may miss. A run can reveal crashes, failed assertions, hangs, resource-limit breaches, or corrupted state. A finding only becomes useful regression evidence when the team can reproduce it reliably, understand its triggering condition, and place it into a repeatable test suite.

A deterministic regression test uses controlled inputs, initial state, and execution conditions to verify a known bug. It must reproduce the exact failure class, carry assertions strong enough to fail on the buggy version, and pass once fixed. A single seed or standalone corpus file can help reproduce an issue, yet does not automatically constitute a good regression test.

This lesson presents the workflow for turning fuzz findings into regression tests: preserving evidence, reproducing, minimizing inputs, defining oracles, building deterministic harnesses, testing before and after fixes, and managing long-term regression corpora.

## 1. From Fuzz Finding to Regression Test

Fuzzing typically runs a target against many generated, mutated, or corpus-sourced inputs. When a bug occurs, the tool records the failing input and run details. Findings fall into multiple types:

- Crashes or abnormal process exits.
- Violated internal assertions or invariants.
- Sanitizers reporting memory errors, undefined behavior, or invalid accesses.
- Timeouts, infinite loops, or deadlocks.
- CPU, memory, or resource consumption exceeding thresholds.
- Incorrect business results even though the program kept running normally.
- Corrupted or contract-violating data states.

General workflow:

1. Preserve the original input and metadata untouched.
2. Confirm the finding reproduces.
3. Classify the defect and define the oracle.
4. Minimize the input if doing so clarifies the bug.
5. Build a standalone test independent of the fuzzing loop.
6. Verify the test fails on the buggy version.
7. Verify the test passes on the fixed version.
8. Place the test and fixture into the right spot in the regression suite.
9. Keep links to the finding, issue, and fix.

Never delete initial evidence after obtaining a smaller input. The original input may hold secondary conditions or multi-step interactions stripped out during minimization.

## 2. Distinguishing Seed, Input, Corpus, and Regression Test

These concepts relate closely yet are not interchangeable:

| Component | Role | Sufficient as a Regression Test? |
|---|---|---|
| Seed | Initializes pseudo-random data generation | No; a seed does not directly describe the input |
| Fuzz input | Specific data fed into the target | Can act as a fixture if reproducible with right assertions |
| Corpus entry | Input kept for the fuzz engine to reuse or mutate | Not necessarily; corpora mainly support exploration |
| Minimized input | Reduced input still preserving the finding | Often a good fixture after verification |
| Regression test | Test with setup, input, oracle, expected result, and PASS/FAIL criteria | Yes; repeatable regression evidence |

Seeds help recreate generation under compatible conditions. Regression tests should prioritize saving the exact failure-inducing input and state needed to rerun. Storing only a seed risks generating a different input if the fuzz engine version, corpus order, or config changes.

A corpus entry can still run inside a regression suite, provided it has a harness and clear pass/fail criteria. Simply having a file in a corpus folder does not prove a test verifies the right bug.

## 3. Preserving Evidence Before Reproduction

When fuzzing reports a finding, preserve artifacts before editing or minimizing anything:

- Exact original input in its original bytes or format.
- Input size.
- Target and code revision.
- Command line or fuzz engine configuration.
- Finding type and error message.
- Stack trace, crash address, or sanitizer report if available.
- Seed, run ID, corpus state, and tool-provided metadata.
- Relevant runtime, compiler, sanitizer, and architecture.
- Timeout, memory cap, and resource limits.
- External environment state or fixtures.

For binary inputs, never copy through a text editor if doing so could alter bytes, encodings, or null characters. Use the original artifact and verify checksums if supported by your workflow.

For structured inputs like JSON, XML, protobuf, or messages, save both raw bytes and decoded readable views if helpful. Decoded views aid investigation; raw bytes guarantee exact data replay.

### Sample Finding Manifest

~~~yaml
findingId: FUZZ-PARSER-0042
target:
  name: parse_message
  sourceRevision: 7f3a91c
finding:
  kind: sanitizer-error
  summary: heap-buffer-overflow
input:
  artifact: input.bin
  sizeBytes: 37
  sha256: "<checksum-if-recorded>"
execution:
  runtime: "<runtime-version>"
  compiler: "<compiler-version>"
  sanitizer: "<sanitizer-configuration>"
  timeoutMs: 2000
  memoryLimitMb: 512
fuzzing:
  engine: "<engine-and-version>"
  seed: "<seed-if-supported>"
  runId: "<run-id>"
evidence:
  report: sanitizer-report.txt
  stackTrace: stack-trace.txt
~~~

Illustrative sample only. Bracketed placeholders must come from actual runs. Never fill fake seeds or checksums into a finding manifest.

## 4. Confirming That the Finding Is Reproducible

Before writing a regression test, rerun the original input on the exact target and an environment as close as possible to the discovery run.

Steps:

1. Check out the recorded revision.
2. Use the exact binary or build configuration if available.
3. Enable the matching sanitizer and runtime.
4. Keep equivalent timeout and resource limits.
5. Run the exact original input.
6. Confirm failure type and location match the initial finding.
7. Repeat if the failure shows signs of instability.

A finding that reproduces only in sanitizer-enabled builds is still a real bug. Sanitizers expose invalid memory operations that might not crash in normal builds.

If the original input fails to reproduce, do not dismiss the finding hastily. Check for:

- Wrong revision or binary.
- Input altered during copying or decoding.
- Missing files, environment variables, or fixtures.
- Compiler, runtime, or sanitizer differences.
- Execution-order, timing, or concurrency dependencies.
- Non-determinism or external-state dependencies.

Document reproduction results and environment details. Never swap the original input for another without keeping links to the original finding.

## 5. Classifying the Defect Before Designing Assertions

The finding type dictates how to write the regression test:

| Finding | What the Regression Test Must Prove |
|---|---|
| Crash | Target handles input without crashing outside contract |
| Memory safety | No invalid memory access remains; runs under appropriate sanitizer |
| Undefined behavior | No undefined behavior remains on the triggered path |
| Assertion failure | Previously violated invariant or condition now holds |
| Wrong output | Output matches oracle or specification |
| Timeout/hang | Completes within defined limits |
| Resource exhaustion | Resource usage stays within grounded limits |
| State corruption | Post-processing state satisfies invariants |
| Security validation failure | Input cannot bypass controls or trigger unauthorized effects |

Never apply a generic assertion like "no exceptions" across all bug types. For instance, a parser may reject malformed input via an expected validation error. The regression test must prove the parser rejects safely without crashing or reading out of bounds.

## 6. Defining the Oracle for the Regression Test

An oracle is the basis for judging correctness. For fuzz findings, oracles can come from:

- Specifications or API contracts.
- Business invariants.
- Format schemas or grammars.
- Verified reference implementations.
- Independently computed results from small data.
- Sanitizers or runtime diagnostics.
- Before/after states and permitted side effects.

Examples for a parser:

- Valid inputs must parse into the corresponding structure.
- Invalid inputs must be rejected with controlled validation errors.
- Parser must never crash, read past buffers, or hang.
- No invalid partial state may be created if contracts require atomic handling.

For wrong-output bugs, "no crash" is far too weak an assertion. Check actual values, cross-field relationships, or the exact invariant the finding violated.

For crashes triggered by invalid input, the expected result may be an explicit rejection error. Not every fuzz input needs to be accepted.

## 7. Minimizing Inputs Without Losing the Trigger Condition

Minimization finds a smaller input that still reproduces the exact finding. Depending on input type, you can:

- Delete bytes or data segments.
- Shorten strings or element counts.
- Drop unneeded fields or nodes.
- Reduce nesting depth.
- Shrink numeric values toward boundaries.
- Drop operations in event sequences.
- Simplify ordering or state.

Verify the finding after each reduction step. Never assume a smaller input is equivalent solely because it still makes the program exit abnormally; verify that failure type and cause remain aligned.

### Safe Minimization Workflow

1. Keep the raw original immutable.
2. Create a working copy.
3. Define reducer success criteria: same sanitizer signature, same assertion, or same oracle failure.
4. Try one reduction step.
5. Re-run the target with appropriate timeout and environment.
6. Accept the reduction if the target finding still reproduces.
7. Repeat until no useful reductions remain.
8. Save the minimized input separately and document how it was produced.

For intermittent bugs, run multiple trials or set confirmation thresholds. If an input fails only 1/20 times, a reducer must not conclude from one pass that the bug disappeared.

### Do Not Confuse Minimization with Repairing Data

A reducer can strip unneeded parts, yet must not silently alter encoding, normalize numbers, or convert data types. If decoding and rebuilding structure is necessary, confirm the final raw bytes still trigger the exact same failure.

## 8. Identifying Minimal Reproduction Conditions

After shrinking the input, analyze what is essential:

- Headers or magic bytes.
- Declared length versus actual length.
- Required or repeated fields.
- Boundary values.
- Special characters or specific byte sequences.
- Field or event ordering.
- State prior to receiving input.
- Call counts or operation sequences.

Write a concise trigger description. Example:

~~~text
Trigger:
  Header declares payload length = 8.
  Actual payload contains 3 bytes.
  Parser reads the declared length before validating
  that the complete payload is available.

Observed failure:
  Out-of-bounds read in payload decoding.
~~~

Trigger descriptions help reviewers understand why the fixture exists and what assertions protect. Avoid vague descriptions like "37-byte input crashes parser."

## 9. Building a Deterministic Harness

The harness prepares state, feeds inputs to the target, and observes outcomes. To stay deterministic, the harness must control:

- Exact input bytes or typed inputs.
- Identical initial state.
- Identical parser or service configuration.
- Identical dependencies/fixtures.
- Fixed clocks if logic depends on time.
- Fixed locale, timezone, and encoding when impactful.
- Identical random sources or injected deterministic randomness.
- Consistent resource limits and timeouts.
- Cleanup so tests never affect subsequent runs.

The harness must not depend on the execution order of other tests or mutable shared data. If the target is stateful, instantiate a fresh instance or reset explicitly before every run.

### Conceptual Harness Example

~~~text
test "FUZZ-PARSER-0042 rejects truncated payload safely":
  input = loadFixture("parser-truncated-payload.bin")
  parser = createParser(config = fixedParserConfig)

  result = parser.parse(input)

  assert result is a controlled validation error
  assert parser has no partially committed state
  assert no crash, sanitizer error or out-of-bounds access occurs
~~~

This is pseudocode. Real regression tests must use the project's actual testing framework APIs and assertions.

## 10. Verifying Test Determinism

A good regression test must produce consistent results across repeated runs under identical conditions.

Verify:

- Identical input yields identical expected outcome.
- No dependence on unseeded or uninjected randomness.
- No dependence on system clock when time is not under test.
- No reading mutable external data.
- No dependence on other test execution order.
- No shared mutable state across parallel tests.
- No race conditions in setup or cleanup.
- Grounded timeouts able to separate hangs from slow hosts.

If the finding is a concurrency bug, "deterministic" may require test schedulers, barriers, or controlled event schedules. Never rely on fixed sleeps hoping to hit a race consistently.

### Randomness Inside the Application

If the target uses randomness during processing, you can:

- Inject a fixed-seed random provider.
- Use fixtures containing recorded random outputs if the contract allows.
- Decouple randomness from the logic under test.
- Record seeds and all relevant entropy sources.

Never alter product algorithms just to make tests deterministic. Introduce seams in the harness or dependency injection if architecture permits.

## 11. Selecting Assertions by Finding Type

### Crashes or Process Aborts

Assertions:

- Process terminates per normal harness outcome.
- No unexpected signals or crashes.
- Input is accepted or rejected per contract.

### Sanitizer Findings

Assertions:

- No sanitizer reports of the target bug class remain.
- No other memory errors occur on the same path.
- Results remain contract-compliant.

Never simply disable sanitizers to make a test pass. Regression tests must run under configurations able to catch the fixed defect.

### Incorrect Business Results

Assertions:

- Output values match the oracle.
- Related invariants hold.
- State and side effects match expected counts.

### Timeouts or Resource Consumption

Assertions:

- Completes within defined thresholds in a controlled test environment.
- Stays within contractual memory or step limits.
- Can use watchdogs or harness resource caps.

Avoid setting timeouts so low that tests turn flaky, or so high that CI hangs for long stretches.

## 12. Example: Turning a Parser Crash into a Regression Test

Suppose fuzzing discovers that a parser reads past its buffer when the header declares a payload longer than actual bytes available.

### Initial Finding

~~~text
Target:
  parse_packet(bytes)

Finding:
  AddressSanitizer reports heap-buffer-overflow.

Original input:
  packet-crash-original.bin

Expected contract:
  A truncated packet is rejected with a controlled parse error.
~~~

### After Minimization

~~~text
Header:
  payload_length = 8

Actual payload:
  3 bytes

Trigger:
  Declared length exceeds available bytes.
~~~

### Regression Test

~~~text
Test ID:
  REG-PARSER-0042

Given:
  A packet with declared payload length 8
  and only 3 payload bytes.

When:
  parse_packet receives the exact fixture bytes.

Then:
  The parser returns a controlled truncated-input error.
  The process does not crash.
  No sanitizer memory error is reported.
  No partial packet is committed to parser state.
~~~

This test does not claim the parser must accept truncated packets. It verifies safe rejection per contract.

## 13. Example: Wrong-Result Finding in Numeric Processing

Suppose fuzzing finds an input causing an order-total function to return a negative number due to overflow.

Minimized inputs might include:

~~~text
unitPriceMinor = 50000
quantity = 50000
~~~

If the business domain permits both values, the regression test must verify:

- Total is computed using the specified numeric type and limits.
- Result does not wrap around to negative.
- If representation bounds are exceeded, the system returns an explicit overflow error.
- No wrong value is written to orders or invoices.

Do not assert only `total >= 0` when requirements specify exact totals. An implementation returning `0` for every input would pass that assertion. Use an independent reference calculation or specification-derived expected values.

## 14. Example: Hang or Resource Consumption Finding

Fuzzing may uncover a nested string causing deep parser recursion or an expression driving abnormal runtime growth.

The regression test must specify:

- Problematic input size or depth.
- Allowed resource usage per requirements.
- Meaningful timeout in the CI environment.
- Whether the target returns a controlled depth/size-limit error.
- Whether state and resources are released after rejection.

Example:

~~~text
Input:
  Nested structure at the supported depth limit + 1.

Expected:
  Reject with a depth-limit error.
  Complete within the test timeout.
  Do not exhaust the process memory.
  Release parser resources.
~~~

Do not replace a small regression test with a broad benchmark. Keep the minimal reproducing fixture and grounded thresholds. Performance benchmarks can remain separate checks.

## 15. From Corpus Entry to Regression Suite

Fuzz corpora and regression suites serve distinct purposes:

| Fuzz Corpus | Regression Suite |
|---|---|
| Supplies inputs for the engine to explore and mutate | Guards known behaviors |
| Can contain diverse, unminimized inputs | Prefers small, meaningful fixtures |
| Engine chooses ordering and mutates inputs | Tests run deterministically per contract and oracle |
| Goal: maximize exploration | Goal: prevent defect recurrence |
| May be engine-dependent | Should run easily in standard test pipelines |

An input can live in both places:

- In the corpus so the fuzz engine keeps mutating around that region.
- In the regression suite to confirm the old defect is fixed and does not return.

Not every corpus entry should become a regression test. Keep only valuable findings, representative inputs, or examples needed to protect key behaviors.

## 16. Organizing Regression Fixtures

Organize by target and finding type:

~~~text
tests/
  regression/
    parser/
      REG-PARSER-0042/
        input.bin
        manifest.yaml
        expected.txt
    numeric/
      REG-ORDER-TOTAL-0017/
        input.json
        manifest.yaml
        expected.json
~~~

Conventions:

- Each fixture has a stable ID.
- Filenames reflect target or failure type.
- Manifests link original findings, issues, and discovery revisions.
- Inputs preserve exact bytes when encoding matters.
- Expected results state contractual behavior.
- Test runners never rely on personal machine paths.
- Fixtures are reviewed and version-controlled alongside test code.

If multiple tests share a fixture, assign ownership and prevent one test from mutating shared data and breaking others.

## 17. Keeping Regression Tests Small Without Losing Meaning

A regression test should be easy to read and diagnose. You can:

- Use one small fixture per trigger.
- Split independent findings into separate tests.
- Name tests after the failure condition.
- Assert directly on the previously violated invariant or result.
- Keep setup minimal and explicit.

Avoid over-splitting if the bug stems from cross-field interactions or operation sequences. In those cases, keep a sufficiently structured fixture and document why each element is necessary.

A minimized input does not need to be the absolute shortest possible input. It needs to be small enough to read clearly while reliably preserving the trigger.

## 18. Testing Against Both Buggy and Fixed Versions

Strong regression test verification tests both sides:

1. Run the test against the buggy revision: it must FAIL matching the finding.
2. Run the test against the fixed revision: it must PASS.

This proves the test detects the old bug and confirms the fix. Running only on the fixed revision can accidentally accept a test that always passes.

If building the old revision is impossible:

- Use a saved binary or container from the discovery run if available.
- Verify using archived sanitizer reports and the original input.
- Document verification limits explicitly.
- Never claim the test was proven to fail on the old revision if it was not executed there.

### Avoid Tests Checking Only "No Crash"

For wrong-result findings, assert exact values. For memory-safety findings, run with matching sanitizers. For input-rejection findings, verify error type and post-rejection state.

The test must fail if the old faulty behavior returns, not merely if an unrelated secondary symptom appears.

## 19. Managing Flaky Regression Tests

An unstable regression test erodes team trust in the suite. When a test alternates between PASS and FAIL:

- Identify uncontrolled randomness.
- Check clocks and timezones.
- Check external dependencies.
- Check shared data and execution order.
- Check race conditions.
- Check whether timeouts are overly tight.
- Check whether sanitizers or runtimes differ across CI workers.

If the original finding was flaky, tests may require controlled schedulers, bounded retries for evidence collection, or dedicated harnesses. Never mask bugs with infinite retries. Record reproduction frequency and required conditions.

A retrying regression test still needs explicit criteria: for example, failure surfaces at least once within `N` runs under a defined configuration. Otherwise, retries can turn a failing test into a false PASS.

## 20. Linking Regression Tests to Requirements and Findings

Every regression test should be traceable:

**Fuzz run → Finding ID → Input artifact → Trigger → Requirement/invariant → Regression test → Fix revision**

Example:

| Component | Illustrative Value |
|---|---|
| Fuzz run | FUZZ-2026-104 |
| Finding | FUZZ-PARSER-0042 |
| Artifact | parser-truncated-payload.bin |
| Trigger | Header length exceeds actual payload |
| Requirement | REQ-PARSER-INPUT-03 |
| Regression test | REG-PARSER-0042 |
| Fix revision | commit adding length check before read |

This chain helps reviewers see which bug the test guards and why the fixture exists. Do not embed sensitive data into test names or reports.

## 21. Security When Storing and Replaying Fuzz Inputs

Fuzz inputs can contain sensitive data if corpora came from real samples, traffic, or production files. Before committing to a repository:

- Strip tokens, passwords, keys, and personal data.
- Substitute synthetic data if the trigger still holds.
- Verify inputs contain no malicious code or pipeline-unsafe content.
- Restrict access to sensitive artifacts.
- Never replay fixtures against production systems.
- Use sandboxes and resource limits when replaying untrusted inputs.
- Document provenance and usage rights for fixtures where needed.

Sanitizing data may alter triggering bytes. After editing data, re-verify the finding or create a synthetic regression fixture proven to share the same trigger.

## 22. Integrating Regression Tests into CI

Fuzz-derived regression tests should run at stages suited to their runtime and detection requirements:

- Small, fast tests: run in frequent regular suites.
- Sanitizer tests: run in jobs with matching compilers/runtimes and sanitizers.
- Timeout or resource-limit tests: run in bounded, stable environments.
- Long fuzzing runs: run separately on schedules or dedicated pipelines.

CI should:

- Report test ID and finding ID on failure.
- Save input artifacts and logs on failure.
- Keep identical fixtures across platforms where formats allow.
- Avoid local path dependencies.
- Enforce timeouts and cleanup.
- Report the exact sanitizer/configuration used.

Do not place full long fuzzing loops inside every unit-test run if costs are unsuitable. Small regression fixtures run quickly; fuzzing continues exploring in dedicated jobs.

## 23. When to Keep Both Original and Minimized Inputs?

Keep both when:

- The original input contains interacting sections or states.
- The reducer altered structure that may remain relevant.
- The bug reproduces intermittently.
- Multiple sanitizer signatures or fault paths exist.
- Related findings need further investigation.
- Process policy requires preserving raw inputs as evidence.

Use the minimized input as the regression fixture only after confirming it reproduces the right finding with strong assertions. Retain the original input as a source artifact when it holds investigative value.

If the raw input is too large, store it in a dedicated artifact repository and keep checksums, IDs, and retrieval paths in the manifest. Never break links between regression tests and source artifacts.

## 24. Common Mistakes When Turning Fuzz Findings into Regression Tests

1. **Saving only the seed.** Fails to keep the exact input that caused the bug.
2. **Overwriting raw input during minimization.** Loses original evidence.
3. **Writing tests without confirming the finding.** Risks testing an environment or generator flaw by mistake.
4. **Reducer drops the trigger.** New input no longer reproduces the same defect.
5. **Asserting only "no crash".** Misses wrong outputs or business invariant violations.
6. **Using invalid inputs while expecting acceptance.** Contradicts the target's contract.
7. **Harness depends on external state.** Produces non-deterministic tests.
8. **Not controlling randomness or clocks.** Results shift across runs.
9. **Not testing on the buggy revision.** Fails to prove the test catches the old regression.
10. **Keeping bugs only in the fuzz corpus.** Defects may not run inside standard regression suites.
11. **Dumping every corpus entry into the regression suite.** Bloats the suite and hurts maintainability.
12. **Omitting metadata.** Hard to reproduce compiler, sanitizer, or runtime differences.
13. **Setting arbitrary timeouts.** Causes flaky tests or misses hangs.
14. **Failing to protect sensitive data.** Fixtures leak secrets or personal info.
15. **Not linking findings to tests and fixes.** Breaks traceability.

## 25. Checklist for Converting Findings into Regression Tests

- [ ] Original input is preserved untouched and retrievable.
- [ ] Fuzz run, target, revision, and environment metadata are recorded.
- [ ] Finding is reproduced or reproduction limits are documented.
- [ ] Finding category and oracle are defined.
- [ ] Minimized input still reproduces the target finding.
- [ ] Trigger is documented with concrete conditions.
- [ ] Harness controls inputs, state, dependencies, and randomness.
- [ ] Timeouts and resource limits are grounded.
- [ ] Assertions verify the exact previously broken behavior.
- [ ] Test fails on the buggy revision when verifiable.
- [ ] Test passes on the fixed revision.
- [ ] Fixture resides in the proper regression suite.
- [ ] Corpus entries are kept separately when continued fuzzing is needed.
- [ ] Finding, requirement, test ID, and fix revision are linked.
- [ ] Artifacts contain no out-of-scope sensitive data.
- [ ] Test runs reliably across repeated runs and in CI.

## 26. Practice Exercise

A message decoder accepts binary input. Fuzzing uncovered a defect where the header's length field exceeds the remaining payload bytes. A sanitizer reported an out-of-bounds buffer access.

Complete the following:

1. List the artifacts and metadata to preserve from the initial fuzz run.
2. Specify how to reproduce the input on the exact revision and sanitizer.
3. Propose input-reduction steps that preserve the relationship between declared length and actual payload.
4. Write the minimal trigger in business/technical language.
5. Define expected behavior: controlled rejection, no crash, and no partial state committed.
6. Design a deterministic harness with fixture bytes, fresh parser instance, timeout, and cleanup.
7. Write a regression test with appropriate assertions.
8. Explain how to prove the test fails on the buggy revision and passes after the fix.
9. Decide which fixture enters the regression suite and which inputs stay in the fuzz corpus.
10. Specify how to safeguard the fixture if the original input contained sensitive data.

**Self-assessment criteria:** Original input is not lost; minimized input still reproduces the right finding; harness is stable; assertions verify the rejection contract properly; test catches the old bug and confirms the fix; finding has full traceability links.

Fuzzing expands input discovery, while regression tests preserve evidence of known defects. When original inputs are safeguarded, triggers are defined, harnesses are controlled, and assertions tie to contracts, every valuable finding can become a deterministic regression test that prevents bugs from returning.
