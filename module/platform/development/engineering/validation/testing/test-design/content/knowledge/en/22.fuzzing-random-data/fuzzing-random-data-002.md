# Selecting Target Inputs and Failure-Detection Signals

In **VALIDATION_TESTING_TEST_DESIGN**, fuzzing and random data testing help uncover defects that are hard to find with a handful of manually written test cases. However, generating vast amounts of arbitrary data does not guarantee finding valuable defects. Test designers need to select the right input surfaces, produce data capable of reaching critical processing paths, and define in advance which signals indicate that the system has violated requirements.

Target inputs are data or operation sequences selected to trigger a specific processing region. Failure-detection signals are observable evidence showing that the system crashed, misprocessed data, or violated invariants. A valid rejection response for syntactically invalid input is not a defect; conversely, an accepted payload that corrupts a balance, creates duplicate records, or hangs a service can be a defect even without a crash.

After this lesson, learners will be able to:

- Select fuzzing targets based on input surface, complexity, and risk.
- Distinguish valid data, near-valid data, and intentionally invalid data.
- Select seed corpora, mutations, and generation tailored to the format.
- Design harnesses with time, resource, and state limits.
- Identify crashes, timeouts, sanitizers, assertions, invariants, and result mismatches as failure signals.
- Distinguish real defects from expected rejection responses and environmental noise.
- Reproduce, triage, minimize, and store failure-inducing inputs.
- Link fuzzing findings to requirements, risks, defects, and regression tests.

## 1. Fuzzing and Random Data Testing

Fuzzing is a technique that feeds diverse inputs into a target to uncover defects the designer did not foresee. Inputs can be randomly generated, mutated from sample data, or generated according to structures and constraints.

Random data testing is a broader concept: data is chosen randomly to probe behavior. Fuzzing typically aims to uncover bugs in parsers, data processors, APIs, protocols, algorithms, or system states. A good fuzzing campaign has a target, harness, oracle, run limits, and a finding-handling workflow.

### Common Fuzzing Styles

| Style | How Inputs Are Created | Best Suited When |
|---|---|---|
| Mutation-based | Takes sample data and modifies parts of it | Useful sample payloads or files already exist |
| Generation-based | Generates new data from a grammar, schema, or model | Format and structure can be described |
| Coverage-guided | Uses coverage feedback to prioritize inputs opening new execution paths | Target coverage can be measured |
| Black-box | Observes only external inputs and outputs | No instrumentation or source code is available |
| Structure-aware | Understands data structure when mutating or generating | JSON, XML, protocols, ASTs, or nested messages |
| Stateful/protocol | Generates sequences of messages or state-dependent operations | Session APIs, protocols, multi-step workflows |

These styles can be combined. For example, use valid JSON payloads as seeds, mutate select fields, and then use coverage feedback to prioritize variants reaching new processing branches.

### Fuzzing Finds More Than Crashes

A crash is a clear signal, but not every bug terminates the process. Fuzzing can uncover:

- Incorrect calculation results.
- Lost or duplicated data.
- Invariant violations.
- Discrepancies between two ways of handling the same input.
- Incorrectly granted permissions.
- Timeouts, loops, or abnormal resource consumption.
- Invalid states after an operation sequence.

Therefore, oracles and signals must be defined before running.

## 2. Selecting Fuzzing Targets

A target is a component or processing path that receives input and produces observable outcomes. Choosing the right target focuses the campaign on areas that carry risk and are testable.

### Common Input Surfaces

- APIs receiving JSON, XML, forms, or multipart data.
- File parsers such as CSV, PDF, images, documents, or archives.
- Decoders, serializers, and format converters.
- Schema validators, expression evaluators, or query languages.
- Message and queue processors.
- Network protocols or byte streams.
- Computation functions with wide data domains.
- Filters, search, sorting, and pagination.
- Stateful command workflows such as payment, ordering, or data import.

### Target Selection Criteria

Evaluate each candidate across these factors:

| Criterion | Question |
|---|---|
| Exposure | Does the component accept data from users, external systems, or uploaded files? |
| Complexity | Does the parser, nested structure, converter, or logic have many branches? |
| Impact | Could a defect cause data loss, monetary errors, information leaks, or service disruption? |
| Defect history | Has the component had past crashes, timeouts, boundary bugs, or data errors? |
| Change frequency | Were the schema, parser, library, or contract recently modified? |
| Observability | Can results, logs, state, and resources be collected? |
| Reproducibility | Can it run in a controlled environment with deterministic state initialization? |

A target with rich inputs but no reliable oracle can produce many findings that are hard to triage. A target that is easy to observe but low-risk may not deserve priority. Balance risk, discoverability, and verifiability.

### Choose a Manageable Scope

Do not fuzz the entire system if dependencies cannot be controlled yet. Start with a specific parser function or API, then expand to integration flows once the harness is stable.

Examples:

- Narrow target: a date-time parsing function taking a string.
- Intermediate target: an order creation endpoint taking a JSON payload.
- Broad target: an event sequence of ordering, paying, reserving inventory, and canceling.

The broader the target, the more state management, background data, and runtime are required.

## 3. Selecting the Types of Inputs to Fuzz

Inputs must fit the target and the types of defects sought. Not all random bytes hold equal value.

### Structured Inputs

Examples:

- JSON with objects, arrays, required fields, and optional fields.
- XML with elements, attributes, namespaces, and nesting.
- CSV with rows, columns, delimiters, and quotes.
- Files with headers, metadata, data blocks, and trailers.
- Protocol messages with version, length, type, and payload.

For structured data, use format-aware generators or mutations to preserve enough structure for the target to process deeper.

### Near-Valid Inputs

Near-valid inputs are mostly structurally correct but contain an intentional flaw:

- Missing a required field.
- Wrong type in a nested field.
- Declared length differing from actual length.
- Unsupported enum value.
- Repeated element exceeding limits.
- Individually valid fields that violate a cross-field relationship.

Near-valid inputs are often valuable because they pass the parser and early validation steps before hitting branches that may fail.

### Completely Malformed Inputs

Examples:

- Random bytes.
- Empty or truncated files.
- JSON with syntax errors from the start.
- Invalid protocol headers.
- Improperly formatted escape strings.

These inputs help verify that parsers reject safely, but if all data fails at the first step, downstream logic is hard to explore.

### Boundary-Value Inputs

Prioritize values such as:

- 0, 1, -1.
- Minimum, maximum, and values just on both sides of limits.
- String or list lengths equal to the limit and one unit beyond it.
- Empty, single-element, and very large element counts.
- Large integers, threshold-adjacent decimals, and high-precision values.
- End-of-month dates, leap days, deadline-adjacent timestamps, and different timezones.
- Deeply nested structures or heavy referencing.

Do not pick boundaries arbitrarily. Derive limits from schemas, contracts, data types, or known risks.

### Stateful Inputs and Event Sequences

For stateful APIs, an individual message may be valid on its own yet invalid in the current state. Sequences should also be fuzzed:

- Create → update → cancel.
- Pay → callback → retry.
- Login → revoke permissions → access again.
- Create record → delete parent record → access child record.

Event sequences need defined initial states and transition rules so expected outcomes can be determined.

## 4. Building a Seed Corpus

A seed corpus is an initial set of inputs used as starting points for mutation or to guide generators. A good corpus represents critical structures and processing paths.

### Seed Sources

- Examples from specifications and API documentation.
- Existing test cases.
- Sanitized sample payloads.
- Small valid files and near-limit files.
- Data from past defects or incidents with sensitive information removed.
- Sample messages for each version or transaction type.
- Minimal and maximal cases in the schema.

Do not copy production data containing personal information or secrets into a corpus without an approved sanitization process. Use mock, synthetic, or anonymized data per policy.

### Diversity Matters More Than Raw Volume

A corpus with thousands of nearly identical files may be less useful than a small corpus covering:

- Different message types.
- Schema versions.
- Empty, small, and nested structures.
- Success and error branches.
- Optional, repeated, and extension fields.
- Historical failure-inducing cases.

### Deduplicating Seeds

Seeds with the same structure or same coverage can be grouped to reduce cost. However, do not delete seeds representing historical bugs or an important business branch just because they look similar in size.

### Minimal Seeds

Small seeds speed up mutation and make analysis easier. For example, for a JSON parser, keep:

- An empty object if allowed.
- A minimal valid object.
- An object with one optional field.
- A single-element array.
- A nested object.
- A near-valid payload with one defect.

The corpus can add more complex seeds when the target requires richer structure.

## 5. Mutation and Generation

Mutation modifies existing data. Generation creates new data from a model or rules.

### Byte- or Character-Level Mutation

Basic transformations:

- Inserting, deleting, or replacing bytes.
- Repeating a data segment.
- Altering leading/trailing characters.
- Truncating data at arbitrary positions.
- Changing special characters or encoding.
- Altering lengths or offsets if the format has such fields.

Byte-level mutation is useful for binary parsers or decoders, but can break structure too early for complex formats.

### Structure-Aware Mutation

For JSON, you can:

- Delete or add fields.
- Change string types to numbers, booleans, or null.
- Change enum values.
- Create deeper nesting.
- Create empty, very long, or mixed-type arrays.
- Add duplicate keys if the parser might accept them.
- Change field order or escaping.

For XML, you can:

- Omit closing tags.
- Change namespaces.
- Alter attributes.
- Repeat elements.
- Reorder elements when the schema enforces order.
- Create empty or nil elements per contract variants.
- Truncate content between tags.

### Grammar- or Schema-Based Generation

Generators can produce payloads from:

- JSON Schema or object models.
- XSD or XML grammars.
- Language or protocol grammars.
- API parameter models.
- State and event models.

Structured generators help produce many inputs able to reach deeper logic. Maintain both valid generators and negative generators to test both goals.

### Combining Mutation and Generation

An effective strategy:

1. Generate a valid payload from the schema.
2. Select one or a few fields to mutate.
3. Preserve most structure so the target processes deeply.
4. Feed the payload into the harness.
5. Record coverage and failure signals.
6. Save inputs that open new execution paths or cause errors.

### Do Not Let Mutation Destroy All Structure

If the goal is validating discount rules, a syntactically invalid JSON payload does not test discount logic. Keep JSON valid and alter `discount`, `subtotal`, or customer type. If the goal is the parser, syntactically invalid data is valuable.

## 6. Ratio of Valid to Invalid Data

There is no single right ratio for every campaign. The ratio depends on the layer under test:

- Parsers and decoders need syntactically invalid, valid, and near-valid data.
- Business logic needs plenty of valid data to pass validation and reach deeper logic.
- API validation needs controlled invalid data to verify rejection.
- Stateful workflows need valid event sequences alongside transition-violating sequences.

### Avoid Generating Only Inputs That Are Rejected Immediately

If 99% of payloads are rejected by the parser at step one, downstream coverage will be very low. Increase the share of valid seeds, use structure-aware mutation, or generate schema-compliant payloads to reach deeper.

### Use Separate Campaigns by Goal

Instead of forcing one corpus to serve everything, split into:

- Parser campaign: syntax, encoding, lengths, and structure.
- Schema campaign: fields, types, cardinalities, and constraints.
- Business campaign: field combinations and domain relationships.
- Stateful campaign: event sequences, retries, and out-of-order events.

Each campaign needs its own oracles and signals.

## 7. Designing a Harness for a Fuzzing Target

The harness prepares data, invokes the target, collects results, and detects failure signals. A poor harness can hide defects, produce false positives, or make campaigns irreproducible.

### Core Components

| Component | Responsibility |
|---|---|
| Input loader | Reads seeds or generated data |
| Setup | Initializes state and dependent data |
| Target invocation | Calls function, API, parser, or operation sequence |
| Oracle/checks | Verifies results and invariants |
| Timeout/resource guard | Limits time and resources |
| Cleanup/reset | Restores environment to a stable state |
| Result collector | Saves inputs, logs, errors, and metadata |

### Keep the Harness Stable and Isolated

- Each run needs a deterministic initial state.
- Data from a previous run must not affect the next run unless the target is explicitly stateful.
- Dependent services should be mocked or configured under strict control.
- Clocks, random seeds, and configurations must be reproducible.
- Cleanup must run even when the target crashes or times out.

For stateful fuzzing, resetting all state after every single input can be expensive. New sessions or fixtures can be created per batch, provided each input sequence starts from a known state.

### Resource Limits

Set limits for:

- Runtime per input.
- Maximum memory.
- Payload size.
- Nesting depth.
- Element count or steps in a sequence.
- Retries and requests per campaign.

Limits must be broad enough to test risky areas without letting a single input hang an entire worker. Document limits to distinguish overly tight configuration timeouts from real performance bugs.

### Do Not Fuzz Production Systems Arbitrarily

Run fuzzing in controlled test environments with mock data and proper permissions. If a live system must be tested, there must be owner-approved scope, schedules, and safeguards. A high-load campaign can impact real users or data.

## 8. Failure-Detection Signals

Before running, define which signals count as failures and what evidence must be collected. Do not rely solely on exit codes or HTTP status codes.

### Crashes and Memory Errors

Signals:

- Abnormal process termination.
- Internal assertion failure.
- Sanitizer reporting invalid memory access.
- Stack trace or unhandled exception.
- Corruption or resource-release failure.

Crashes must be reproduced and triaged. An exception designed to reject invalid input is not necessarily a defect if handled properly without corrupting the process.

### Timeouts, Hangs, and Loops

Signals:

- An input exceeds the contractual timeout or defined limit.
- Process makes no progress.
- Queues or task counts grow unboundedly.
- A small operation causes disproportionate processing time.

A single timeout may come from a slow environment. Re-run under controlled conditions and observe CPU, memory, threads, or logs to determine if it is a defect.

### Abnormal Resource Consumption

Signals:

- Memory grows faster than expected with input size.
- CPU spikes on small payloads.
- Files or handles are not released.
- Small input sizes trigger excessive allocations or recursion.
- A command sequence accumulates queued items or temporary records.

Establish baselines and thresholds suited to the environment. Do not conclude a leak from a single noisy measurement.

### Assertions and Business Invariants

Signals:

- Totals do not match formulas.
- Balances or inventory go negative outside policy.
- Duplicate transactions or shipments are created.
- State transitions into a disallowed combination.
- Referential integrity breaks.
- Data after parse/serialize loses or alters meaning.

These are often defects that do not crash the process yet have major business impact.

### Result Mismatches

If there are two implementations or reference systems, the same input can be compared across:

- Parser A and parser B.
- Old version and new version.
- System output and an independent reference model.
- Data before and after round-tripping.

A difference is not automatically a bug. Determine which contract is authoritative and whether both systems share the same supported scope.

### Unexpected Responses

Examples:

- Schema-invalid payload is accepted.
- Valid payload is rejected.
- API returns success without creating required data.
- API returns an error yet partially created a transaction.
- Access is denied yet sensitive content still appears.

An HTTP 4xx for invalid input is usually expected behavior. An HTTP 2xx alone does not prove correct processing; verify downstream effects and resulting state.

## 9. Building Oracles and Separating Defects from Valid Rejections

An oracle is the criterion that determines whether an input was processed correctly. In fuzzing, an oracle can combine multiple signals.

### Contract-Based Oracles

Verify:

- Valid data is accepted.
- Invalid data is rejected per contract.
- Errors carry the appropriate code or type if specified by the contract.
- No unexpected partial side effects occur.

### Invariant-Based Oracles

After each input or operation sequence, verify invariants such as:

- Allocated total plus remainder equals source amount.
- Reserved quantity does not exceed inventory.
- One idempotency key does not create duplicate side effects.
- Child records do not reference non-existent parent records.

### Reference-Model Oracles

For complex logic, maintain a small model and compare system state after each operation. The model must be sufficiently independent from the implementation so it does not share the same bugs.

### Differential Oracles

Feed the same input into two implementations or versions with equivalent contracts, then compare results. Before drawing conclusions, normalize insignificant differences such as property order, message formatting, or metadata.

### Response Classification Table

| Input | Observation | Initial Assessment |
|---|---|---|
| Syntactically invalid | Rejected cleanly with no side effects | Expected behavior |
| Syntactically invalid | Crash or partial data written | Failure signal |
| Valid | Processed with correct results | Pass |
| Valid | Rejected against contract | Failure signal |
| Valid | Accepted but violates an invariant | Failure signal |
| Any | Repeated, reproducible timeout | Investigate performance bug or hang |
| Any | Single non-reproducible timeout in noisy environment | Insufficient evidence |

## 10. Practical Example: Fuzzing a JSON API

Suppose a refund request creation API accepts:

~~~json
{
  "transactionId": "TX-100",
  "refundAmount": 25000,
  "reason": "DAMAGED_ITEM"
}
~~~

Illustrative rules:

- `transactionId` must reference a captured payment transaction.
- `refundAmount` is positive and does not exceed remaining refundable amount.
- `reason` belongs to the supported value set.
- Resending with the same idempotency key does not create another refund.

### Selecting Inputs

Seed corpus:

- Minimal valid payload.
- Payload with a different reason.
- Payload with optional fields if supported by the schema.
- Payload with `refundAmount` near limits.
- Payloads that previously caused failures.

Mutations:

- Remove `transactionId`.
- Change `refundAmount` to a string, null, 0, negative number, or very large number.
- Change `reason` to an unsupported enum.
- Add unknown fields.
- Create wrongly typed objects or arrays.
- Send the same payload with a repeated key.

### Failure-Detection Signals

- Invalid payload is rejected yet the API still creates a Refund record.
- Refund amount exceeds refundable amount.
- One idempotency key creates multiple refund transactions.
- Valid payload is rejected due to parser type-misinterpretation.
- A small input causes the API to time out or consume abnormal resources.

### Sample Fuzzing Test Case

| Field | Content |
|---|---|
| Test ID | TC-FUZZ-API-01 |
| Target | Refund request creation endpoint |
| Seed | Valid refund payload |
| Strategy | Structure-aware mutation on fields and values |
| Preconditions | Transaction TX-100 captured; remaining refundable amount known |
| Oracle | API contract, refund balance, and Refund record count |
| Failure signals | Accepting over-limit amount, creating record on rejection, duplicate side effect, crash, or reproducible timeout |
| Evidence | Payload, seed, response, transaction/refund ID, logs, and post-processing state |

Payloads with wrong types or missing fields may be legitimately rejected. What you are looking for is unsafe rejection, improper acceptance, or contract-violating data side effects.

## 11. Practical Example: Fuzzing a Structured File Parser

Suppose a CSV import system has columns:

~~~text
customerId,productCode,quantity,unitPrice
~~~

### Target Inputs

- Valid single-row file.
- Multi-row file.
- Header-only file.
- Empty file.
- File with delimiters or quotes inside content.
- File with truncated lines.
- File with different encodings.
- File with missing or extra fields.
- File with very long rows or many columns.

### Mutation and Generation

- Remove delimiters.
- Add unclosed quotes.
- Add blank lines.
- Repeat headers.
- Replace `quantity` with a string or negative number.
- Create fields containing newlines.
- Truncate the file mid-record.
- Increase row count or field length within campaign limits.

### Failure Signals

- Parser crashes or hangs.
- One bad row drops earlier valid rows contrary to contract.
- Invalid rows are imported as valid data.
- Column counts shift yet data is mapped to other fields.
- Total imported records do not match accepted and rejected row counts.
- Small file causes abnormal memory growth.

Expected results must follow the file import policy: fail the whole file, skip bad rows, or partially import. Do not assume a strategy is right if the contract does not specify it.

## 12. Coverage and Campaign-Guiding Signals

Coverage shows which parts of the target were exercised by inputs. It is a signal to pick the next input, not proof that the system has no remaining bugs.

### Coverage-Guided Fuzzing

When a tool can measure coverage, it can retain inputs that open new branches or execution paths. This avoids repeating too many payloads with identical behavior.

You can track:

- Function or block coverage.
- Branch coverage.
- Parser execution paths.
- Message types or schema versions traversed.
- States or transitions reached.

### Coverage Does Not Equal Quality

A campaign with high coverage can still miss:

- Wrong expected results without assertions.
- Executed branches where data is insufficient to check invariants.
- Rare states or ungenerated event orderings.
- Business impacts appearing only after async processing.
- Code paths traversed without checking results.

Combine coverage with oracles, risks, and domain models. When coverage stalls, review seeds, generator structure, constraints, or state initialization.

### Non-Coverage Signals

Signals such as crashes, timeouts, invariant violations, and result mismatches are defect findings. Coverage is feedback on code or model exploration. Do not merge the two into a single metric.

## 13. Triage, Reproduction, and Minimizing Failure-Inducing Inputs

A fuzzing campaign can produce many similar or unstable findings. Triage turns raw signals into actionable defects.

### Confirming Findings

1. Save the exact failure-inducing input.
2. Re-run on the same version and configuration.
3. Verify whether the signal repeats.
4. Inspect logs, stack traces, state, and resources.
5. Determine whether the defect belongs to the target and contract.

### Grouping Findings

Group by:

- Stack trace or failure location.
- Assertion or invariant type.
- Component and processing path.
- Input pattern or triggering steps.
- Confirmed root cause.

Do not merge two bugs merely because both return HTTP 500. Conversely, different payloads may trigger the same root cause and need only one defect with linked reproducers.

### Shrinking or Minimization

Reduce an input to preserve the failure while stripping unnecessary parts:

- Remove unrelated fields or elements.
- Reduce string length.
- Reduce row count or array size.
- Reduce steps in an event sequence.
- Simplify values while keeping the failure.
- Remove unneeded bytes or segments.

For structured formats, use a schema-aware shrinker so inputs are not broken in ways that make the bug disappear prematurely.

### Saving Reproduction Information

Each finding should preserve:

- Original input and minimized input.
- Seed or reproduction recipe.
- Target version and configuration.
- Environment, dependencies, and timeout limits.
- Logs, stack trace, responses, and state evidence.
- Timestamp and reproduction counts.

Do not store only the corpus filename. The input content itself must be preserved so others can rerun it.

## 14. Managing False Positives and Flaky Signals

A signal can be caused by the environment or harness rather than a target defect.

### Common Noise Sources

- Slow network or unstable dependent services.
- Resource-starved test runner.
- Overly low timeouts.
- Background data changing between runs.
- Unreset caches or state.
- Incomplete async processing.
- Dropped events in logs or monitoring.

### Verification Methods

- Re-run the input in a stable environment.
- Increase observability without arbitrarily loosening all limits.
- Compare against baselines of equivalent valid inputs.
- Reset data and state before every run.
- Use mock clocks or dependencies where appropriate.
- Run multiple times to separate reproducible bugs from noise.

If a signal appears inconsistently, document its frequency and conditions. Do not ignore a rare high-impact bug just because it is hard to reproduce; improve observability and preserve evidence.

## 15. Prioritizing Inputs by Risk

It is impossible to fuzz every combination in finite time. Select inputs based on risk and discovery goals.

| Input Group | Typical Risks Targeted | Examples |
|---|---|---|
| Boundary data | Overflows, bound errors, off-by-one bugs | Max size, negative numbers, huge numbers |
| Near-valid | Deep validation flaws, mis-mapping | One wrong field inside a valid payload |
| Nested structures | Recursion, depth limits, parser bugs | Deeply nested objects |
| Optional fields | Defaults, null, missing, compatibility | Omitting fields or sending null |
| Event sequences | Races, retries, invalid states | Repeated or late callbacks |
| Historical failure data | Regression of known root causes | Sanitized defect payloads |
| Extension/version fields | Consumer compatibility | New enums or fields |

Rank by impact, likelihood, exposure, and verifiability. Give high priority to targets that can cause financial loss, data leaks, state corruption, or service outages.

## 16. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Choosing a target just because it is easy to fuzz | Wastes time on low-risk areas | Base selection on input surface, defect history, and impact |
| Generating only random bytes for structured data | Parser rejects too early, shallow exploration | Use structure-aware seeds and mutations |
| Using only valid data | Misses parser and validation edge cases | Add targeted near-valid and malformed inputs |
| Using only completely invalid data | Never reaches business logic | Increase valid and near-valid payloads |
| No oracle | Does not detect wrong processing returning success | Define invariants and expected results beforehand |
| Treating every HTTP 4xx as a bug | Creates false positives | Check against contract and input validity |
| Looking only for crashes | Misses data corruption and business impacts | Monitor invariants, responses, state, and resources |
| Not resetting state | Results depend on previous runs | Design deterministic setup and cleanup |
| Timeouts without a baseline | Mistakes slow environments for defects | Measure baseline and verify reproducibility |
| Not saving failure-inducing inputs | Cannot reproduce or fix | Save input, seed, version, and logs |
| Not minimizing findings | Hard to understand root cause and create regressions | Perform structure-aware input minimization |
| Using corpora with sensitive data | Information leak risks | Sanitize or generate synthetic data |

## 17. Fuzzing Plan and Test Case Templates

### Fuzzing Plan Template

| Field | Content |
|---|---|
| Fuzz Campaign ID | Campaign identifier |
| Target | Function, API, parser, file format, or workflow |
| Risk objective | Defects or invariants to find |
| Input type | JSON, XML, file, byte stream, parameters, or event sequence |
| Seed corpus | Seed sources and structure |
| Strategy | Mutation, generation, coverage-guided, stateful |
| Validity mix | Valid, near-valid, and malformed data |
| Harness | Setup, invocation, oracle, and cleanup |
| Resource limits | Timeout, memory, size, and step count |
| Failure signals | Crash, assertion, invariant, timeout, mismatch |
| Reproducibility | Seed, version, and environment |
| Owner / scope | Responsible owner and authorized scope |

### Test Case Template

~~~text
Test ID:
Fuzz Campaign ID:
Name:
Target:
Requirement / Rule / Risk ID:

Objective:
Input type:
Seed or generator:
Preconditions:
Initial state:

Mutation/generation strategy:
Run limits:
- Timeout:
- Size:
- Memory:
- Step count:

Oracle:
Failure signals:
- Crash/assertion:
- Timeout/hang:
- Invariant violation:
- Unexpected acceptance/rejection:
- Differential mismatch:
- Resource anomaly:

Evidence:
Failure-inducing input:
Seed / version:
Minimized input:
Defect ID:
Regression Test ID:
~~~

### Traceability Matrix

| Requirement / Risk | Target | Input Family | Failure Signal | Test / Campaign |
|---|---|---|---|---|
| RULE-REFUND-01 | Refund creation API | Near-valid JSON, boundary values | Over-limit refund, duplicate record | TC-FUZZ-API-01 |
| INV-IMPORT-01 | CSV parser/importer | Empty, truncated, multi-row files | Crash, column shift, data loss | FUZZ-CSV-01 |
| INV-ORDER-02 | Order workflow | Event sequences and retries | Invalid state transition, duplicate shipment | FUZZ-ORDER-01 |

IDs are illustrative examples; projects should use actual tracking IDs and link findings to corresponding defects and regressions.

## 18. Pre-Campaign Checklist

- [ ] Target and scope are selected by risk.
- [ ] Input types and formats are defined.
- [ ] Representative seeds exist for key structures, versions, and processing paths.
- [ ] Appropriate mutation or generation strategies are in place.
- [ ] Valid, near-valid, and malformed data are balanced per goal.
- [ ] Generators respect constraints when testing valid flows.
- [ ] Negative tests deliberately target constraint violations.
- [ ] Harness has clear setup, invocation, oracle, and cleanup.
- [ ] Initial state is reproducible.
- [ ] Timeout, memory, size, and step counts are bounded.
- [ ] Failure signals are defined upfront.
- [ ] Valid rejections are distinguished from defects.
- [ ] Mechanisms exist to capture inputs, seeds, logs, and post-failure state.
- [ ] Processes exist for reproduction, grouping, and minimization.
- [ ] Corpus data complies with security policies.
- [ ] Findings are linked to requirements, risks, defects, and regressions.

## Conclusion

Fuzzing is valuable when targets are chosen properly, inputs can reach the processing regions under test, and failure signals are clearly defined. Seed corpora, mutation, generation, and near-valid data expand execution paths; stable harnesses with independent oracles separate real defects from expected rejections. When inputs, seeds, evidence, and minimized counterexamples are preserved, every finding can become a reproducible defect and regression test.
