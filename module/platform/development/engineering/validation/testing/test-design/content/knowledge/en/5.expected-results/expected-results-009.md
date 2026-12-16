# Non-Deterministic Results or Results Without a Single Answer Key

Not every test case has a single fixed output for character-by-character or value-by-value comparison. In asynchronous, distributed, randomized, or complex data-processing systems, the same input can yield multiple valid outcomes. Some requirements only specify properties the result must satisfy—such as total amount lying within an allowed margin, final state reaching consistency, or a job finishing within a time window.

In test design, the challenge is determining **what conditions make a result considered right** when a single answer key cannot be stated in advance. Testers need an oracle clear enough to separate valid results, requirement violations, and cases lacking sufficient evidence. If an oracle is too strict, tests may falsely fail on valid outcomes. If an oracle is too loose, tests may pass real defects.

## 1. Understanding Why a Result Lacks a Single Fixed Answer

Before designing an oracle, identify why the result varies. Common cases differ and require distinct handling.

| Situation | Why Is There No Single Result? | Example |
|---|---|---|
| Under-specified requirement | Rules do not clarify selection or handling method | Two search results share the same ranking score without tie-breaking order |
| Multiple results equally valid | Specification allows multiple ways to express the same meaning | A filter may return equal elements in any order |
| Non-deterministic execution | Scheduling, threads, or messages arrive in different orders | Two requests update the same account concurrently |
| Asynchronous processing | Result appears after a variable duration | Order status updates after a callback |
| Randomness involved | Algorithm uses a seed or sampling | Code generation, experiment assignment, or content generation models |
| Environment-dependent | Output depends on time, time zone, configuration, or external service | Conversion price fetched from exchange rate source at query time |
| Approximate computation | Result incurs arithmetic or algorithmic approximation error | Floating point, optimization, simulation, or ML models |

A key point is distinguishing **non-determinism by design** from **ambiguity due to missing requirements**. If the system is allowed to return one of several outcomes, the valid outcome set must be described. If no one has decided which outcome is right yet, that is a specification gap needing clarification; do not turn every observed output into a valid outcome yourself.

### Distinguishing Four Expectation Forms

1. **Exact expectation:** one input must produce one specific outcome, e.g., `2 + 3 = 5`.
2. **Set-membership expectation:** output can be one of several allowed values, e.g., one of the defined status codes.
3. **Property-based expectation:** outputs may differ yet must satisfy one or more conditions, e.g., list contains no duplicate records.
4. **Statistical or tolerance-based expectation:** results are evaluated via distributions, rates, error intervals, or defined quality thresholds.

One test can combine multiple forms. For instance, a search API must return the right schema, include all records matching the filter, contain no duplicates, and sort properly by priority. Only the relative order among tied records may be permitted to vary.

## 2. Identifying an Appropriate Test Oracle

A test oracle is the basis for deciding whether observed results meet requirements. An oracle need not be a single sample value. It can be a value set, validation expression, invariant, multi-run relation, or statistical criterion.

Before choosing an oracle, answer:

- Does the specification mandate an exact result or permit multiple results?
- Which properties must hold on every run?
- Which properties may vary and what are the variation bounds?
- Can it be checked via independent data, formulas, or other contracts?
- Over what time window or run count must observation happen?
- Which environmental factors must be fixed or logged for reproducibility?

### Do Not Guess When Requirements Are Still Ambiguous

For example, a requirement states "display the most relevant results" without defining ranking method, tie-breaking for equal scores, or relevance criteria. You can verify that results match the keyword, yet cannot conclude whether a specific order is right or wrong.

Document items needing confirmation, such as:

| Issue | Question to Clarify | Impact on Test |
|---|---|---|
| Tied results | Is stable ordering by creation date or record ID required? | Determines oracle for ordering |
| Equal relevance score | Is any order accepted among tied elements? | Determines valid result set |
| No results | Return empty list or special message? | Determines exact output |
| Nearly equal relevance scores | Are there rounding rules or tie thresholds? | Determines precision and comparison method |

While awaiting confirmation, you can design the clear portions of the test and mark dependent parts as inconclusive. If assumptions are needed to proceed, record the assumption, confirmer, and applicability scope. Do not present assumptions as approved requirements.

## 3. Representing Valid Results with Allowed Outcome Sets

When specifications permit several concrete outcomes, describe an *allowed outcome set*. The test passes when the actual result belongs to that set and other conditions are also satisfied.

For example, a service may return one of three valid statuses:

```text
allowed_status = {ACCEPTED, PENDING_REVIEW, REJECTED}
```

Checking that `status` belongs to this set is necessary yet insufficient. You must verify that the status fits the input conditions. For example, a request missing required information must not return `ACCEPTED` if rules require rejecting or pending supplemental info.

For list data, multiple orderings may be allowed while requiring the same element set:

```text
expected_members = {A, B, C}
actual_members   = {C, A, B}
```

If order is not part of the contract, the two lists above can be semantically equivalent. However, if the API commits to sorting ascending by timestamp, order must still be verified.

### Distinguishing Sets, Lists, and Multisets

- **Set:** order does not matter and each element appears only once.
- **List:** order has meaning; duplicates may be permitted or prohibited per contract.
- **Multiset (bag):** order does not matter, yet the occurrence count of each element has meaning.

Pick the comparison method matching the data's semantics. Using set comparison for an API that must return ordered results can miss sorting bugs. Using exact sequence comparison for an unordered set can generate false failures.

## 4. Verifying Using Conditions and Invariants

When exact output is unknown, verify conditions every valid output must satisfy. These conditions are commonly called *properties* or *invariants*.

Example with a search result list:

- Every element satisfies the filter.
- No duplicate record IDs exist.
- Element count does not exceed page limit.
- Required fields have valid types and formats.
- Total record count is non-negative and page indices are valid.
- If the contract requires sorting, order obeys the stated key.

Example with reservations:

\[
0 \le child\_count \le party\_size
\]

State may vary across runs due to scheduling, yet data invariants must hold in every state published as stable.

### Checking Input-Output Relations

Some properties can only be checked by comparing outputs with inputs:

- Returned element count does not exceed `page_size` limit.
- Every returned product ID belongs to the requested ID list.
- Sum of allocated portions equals the total to allocate within allowed precision.
- After incrementing quantity by 1, new quantity equals old quantity plus 1 if no limit rule blocks it.
- A read request must not mutate business data.

Property-based oracles need explicit conditions. "Reasonable data" is not a sufficient pass criterion. Write them as expressions, constraint sets, or automatable checks.

## 5. Using Error Tolerances for Approximate Results

For floating point, approximate calculations, or optimization algorithms, exact equality may be inappropriate. Define allowed error tolerances based on requirements, units, and business impact.

### Absolute Error

Absolute error is the difference between actual and reference values:

\[
|actual - expected| \le \epsilon
\]

For example, a distance calculation system with maximum error 0.01 km. Then `actual = 10.004 km` passes if `expected = 10 km` and `ε = 0.01 km`.

### Relative Error

When value magnitudes vary widely, relative error can be used:

\[
\frac{|actual - expected|}{|expected|} \le \delta
\]

For instance, error not exceeding 0.1% of the reference value. Separately specify handling when the reference value is 0 or very close to 0; never divide by 0 or create meaningless thresholds.

### Hybrid Comparison

A hybrid condition can use an absolute threshold for small values and a relative threshold for large values:

\[
|actual - expected| \le \max(\epsilon, \delta |expected|)
\]

This is a mathematical template; values `ε` and `δ` must be specified per business domain. Do not pick tolerances simply because they make the current test pass.

### Defining Meaningful Tolerances

When setting tolerances, consider:

- Data units and resolution.
- Accumulated error across multiple operations.
- Rounding rules and rounding timing.
- Precision required by users or integrating systems.
- Financial or operational impact if error exceeds the threshold.

For currency, do not apply arbitrary tolerances. If rules require precision down to the smallest currency unit, verify exactness in that unit and explicitly model rounding. For coordinates or physical measurements, tolerances may be defined from instrument precision.

## 6. Testing Asynchronous and Eventually Consistent Systems

In asynchronous systems, a request may be acknowledged before the final result is ready. Intermediate states like `PENDING` or `PROCESSING` can be valid for some duration.

Do not test by sleeping a fixed interval and then concluding. Define completion conditions and wait deadlines:

```text
deadline = now + 5 seconds

repeat until deadline:
    read current status
    if status == COMPLETED:
        assert final result is valid
        pass
    if status == FAILED:
        assert failure reason matches the contract
        stop
    wait for a short polling interval

if deadline reached:
    fail with timeout evidence
```

The snippet illustrates the algorithm. The 5-second window and polling interval are only examples; they must come from actual SLAs or contracts. If the system has event or webhook mechanisms, wait on events with a deadline instead of continuous polling.

### Defining Observable States

Example of a report export job:

| Time / State | Expected Result |
|---|---|
| Immediately after sending request | Returns acknowledgement code and valid job ID |
| While processing | May be `QUEUED` or `RUNNING` |
| Before deadline | Transitions to terminal state matching input validity; valid data must complete, invalid data must return defined error |
| When `COMPLETED` | Output file is readable and structurally valid |
| When `FAILED` | Has defined error code, creates no fake completed file |
| After termination | State does not revert to `RUNNING` without a new run |

If requirements allow a job to remain incomplete when the deadline expires, the result may be a separately classified timeout. If the SLA mandates completion before the deadline, timeout is a failure. Distinguish these two cases.

### Testing Eventual Consistency

Some systems allow data across components to update at staggered times. In that case, specify:

- Which state counts as completed.
- Which components must be consistent at that point.
- Maximum duration for replicas or indexes to update.
- Whether stale reads are permitted during the convergence window.
- Whether data is guaranteed to progress monotonically forward without regressing.

For example, after successful payment, the transaction record may be written before the invoice record. If the contract allows up to 3 seconds delay, the test can verify both records become consistent within that timeframe. If the deadline is exceeded, capture timestamps, transaction IDs, states in each system, and correlation logs.

## 7. Concurrency Testing When Execution Order Varies

When multiple requests run concurrently, processing order can vary across runs. A test should not assume a specific execution schedule unless the system commits to that schedule.

For example, one product remains in stock and two customers order simultaneously. The system may process request A first or B first. Both schedules are valid if these invariants hold:

- Only one order is confirmed successfully.
- Stock quantity is non-negative.
- No two stock-deduction transactions are created for the same order.
- The other request receives out-of-stock or appropriate rejection status.

Tests should check invariants and final outcomes, rather than demanding A always beat B. If business rules mandate priority by request arrival time, verifiable timestamps or ordering mechanisms are required to test that rule.

### Testing Idempotency

For retryable operations, the same repeated request or duplicate event must not create duplicate side effects if the contract requires idempotency.

Example of sending the same payment callback twice:

| What to Verify | Expected Result |
|---|---|
| Recorded transaction count | Only one transaction for the same event ID |
| Order state | Not transitioned wrongly or reverted |
| Amount | Not credited or debited twice |
| Duplicate callback response | Per contract, may return already-processed success or duplicate response code |
| Audit log | May record two receipts while distinguishing one business effect |

Tests can run multiple times or reorder messages if the environment allows. Record correlation IDs and initial data to separate product bugs from shared test-data conflicts.

## 8. Testing Randomized Algorithms and Probabilistic Outputs

Some algorithms are designed to yield different outputs across runs, such as random sampling, A/B bucketing, or models producing prediction scores. Comparing against a fixed output may be inappropriate.

Three common testing approaches exist:

### Fix Seeds When Reproducibility Is Needed

If the algorithm supports a seed, fix the seed in tests to produce repeatable output sequences. Record seed, algorithm version, and configuration in evidence. This helps in unit testing and debugging.

A fixed seed does not prove random distribution quality in general. Separate tests across many seeds or large samples are needed to assess statistical properties.

### Check Properties Rather Than One Specific Sample

For example, a random sampler must ensure:

- Every selected element belongs to the input set.
- No duplicates are picked if sampling without replacement is required.
- Returned element count matches the request.
- Source dataset is not mutated.
- Distribution meets specified criteria under statistical evaluation.

### Check Distributions with Statistical Criteria

If a requirement says each group has roughly 50% probability, determine trial count, deviation threshold, evaluation method, and confidence level. Do not conclude the algorithm is buggy merely because a small sample is not exactly 50/50.

Criteria may rely on confidence intervals or appropriate statistical tests. Save sample size, seed or sampling method, algorithm version, observed statistics, and decision thresholds. Across multiple runs, account for false failure rates due to repeated testing.

For machine learning models or probabilistic output systems, evaluate:

- Quality on fixed, versioned test datasets.
- Metrics such as precision, recall, F1, or error aligned with product goals.
- Acceptance thresholds and handling of rare classes.
- Stability across runs or environments.
- Data slices whose quality must be tracked separately.

Do not demand identical wording from a model across every run if the contract permits varied phrasing. Verify structure, properties, content boundaries, or defined quality metrics. If content has specific safety or business constraints, verify those conditions explicitly.

## 9. Using Relational or Metamorphic Testing

When no exact reference result exists, we sometimes still know relations that must hold across multiple runs. *Metamorphic testing* generates new inputs from initial inputs and checks relations across their outputs.

Examples:

| System | Input Transformation | Expected Relation |
|---|---|---|
| Search | Add a narrower filter condition | New results are a subset of previous results |
| Sorting | Reverse input data order | Sorted output follows the same key and ordering |
| Summation | Split one group into two subgroups and sum results | Sum of parts equals original sum per rounding rules |
| Compress & decompress | Compress then decompress data | Decompressed content equals original content |
| Pagination | Concatenate consecutive pages | No missing or duplicate records if data stays unchanged during reads |
| Normalization | Apply normalization twice | Result does not change after the first pass if normalization is idempotent |

Metamorphic relations must rest on valid domain properties. For example, adding a filter usually produces a subset if filters use intersection semantics; this fails if the product uses expansion logic or alters contextual ranking. Confirm assumptions before using a relation as an oracle.

### Example with Non-Unique Search Ordering

Suppose a search service returns matching products and allows any order among products with equal scores. The test can:

1. Submit a query against a fixed dataset.
2. Verify every returned product matches the search condition.
3. Verify no duplicate product IDs exist.
4. Verify relevance score is non-increasing if the contract requires descending order.
5. For tied products, accept any order if the specification mandates no secondary key.
6. Add a category filter and verify new results contain only products in that category.

Thus, the test verifies what is deterministic without imposing unspecified ordering.

## 10. Controlling Variability so Tests Are Reproducible

When results vary by environment or timing, log and control factors that can influence outcomes.

Factors to record:

- Application version, build, configuration, and feature flags.
- Run timestamp and time zone.
- Random seed, if any.
- Input data, initial state, and correlation ID.
- Versions of dependent services or mocks used.
- System load or concurrency conditions if relevant.
- Time thresholds, tolerances, or statistical criteria.

Techniques to reduce unnecessary variability:

- Use a controllable clock in unit tests for time-dependent rules.
- Fix data and seeds when checking reproducibility.
- Create isolated data per test to prevent contention.
- Use mocks at appropriate boundaries to isolate logic, while retaining integration tests with real services.
- Wait on completion conditions with a deadline instead of arbitrary sleep intervals.
- Log correlation IDs to trace events across services.

Do not fix every factor in every test. If the objective is testing distributed systems under realistic conditions, preserve deliberate variability and check invariants across varying execution schedules.

## 11. Writing Test Cases When Results Lack a Single Answer Key

Test cases must clearly document oracles and permitted bounds. Beyond standard fields, add:

| Field | Content |
|---|---|
| Oracle type | Exact, value set, property, error tolerance, timing, or statistical |
| Allowed outcomes | Accepted result set or conditions |
| Forbidden outcomes | Results definitely violating requirements |
| Tolerance / deadline | Error margin, wait duration, or statistical threshold |
| Variability controls | Fixed seed, clock, data, environment, or load |
| Repeat policy | Number of runs or rerun conditions |
| Evidence | Observed values, logs, timestamps, seeds, statistics, and correlation IDs |

Example test for an asynchronous job:

| Attribute | Value |
|---|---|
| Test case ID | TC-REPORT-ASYNC-004 |
| Objective | Verify report export job completes within specified deadline |
| Preconditions | Report service active; test dataset created with identifier |
| Input | Request to export report for prepared dataset |
| Oracle type | Final state and deadline |
| Allowed outcomes | `COMPLETED` before deadline with the valid dataset used in this test |
| Forbidden outcomes | `FAILED` on valid data; hanging past deadline; `COMPLETED` missing file; malformed file |
| Deadline | 5 seconds per test environment SLA, if SLA applies this limit |
| Execution steps | Send request, save job ID, poll status with deadline, download file upon completion |
| Expected results | Appropriate final state; if `COMPLETED`, file is readable and contains exact source data |
| Evidence | Job ID, submit/completion timestamps, status responses, file, and correlation logs |

This example must be tailored to actual SLAs and contracts. For a test using valid data, `FAILED` is a failing outcome. A separate test for invalid input should verify the `FAILED` state and corresponding error code.

### Writing Automatable Pass Conditions

Instead of writing "reasonable result", write concrete check conditions, e.g.:

```text
assert status in allowed_statuses
assert all(item.matches_filter for item in results)
assert unique(results.item_id)
assert results.count <= page_size
assert abs(actual_total - expected_total) <= currency_tolerance
assert completed_at <= deadline
```

These expressions only illustrate how to articulate oracles. Field names, status sets, formulas, and tolerances must match product contracts.

## 12. Classifying Execution Outcomes Accurately

When an oracle is not a single value, outcome classification becomes even more critical.

| Status | When to Use |
|---|---|
| Pass | Actual results satisfy all oracle conditions |
| Fail | At least one mandatory condition is violated |
| Inconclusive | Insufficient data or oracle not yet defined to conclude |
| Blocked | Cannot execute due to environment, permissions, data, or dependencies |
| Not run | Not executed in the test cycle |

For example, if two results both lie within the allowed set, the test can pass despite differing order. If a result lies outside the set, the test fails. If the specification has not defined ordering between tied results, do not declare one order a bug; mark the ordering portion inconclusive until a rule is established.

Do not use Pass status to mask a missing oracle. Nor use Inconclusive for a result that already violated a clear condition. If a test has multiple conditions, report each condition to pinpoint exactly what passed and what failed.

## 13. Common Mistakes

- **Overly strict exact comparison:** demanding a fixed output string for a system permitted to produce multiple valid results.
- **Overly broad acceptance:** assuming any output is right because the system involves randomness.
- **Confusing missing specs with randomness:** failing to ask owners to clarify missing rules.
- **Setting arbitrary tolerances:** picking large thresholds so tests always pass without business basis.
- **Using fixed sleeps:** verifying async flows with a delay untied to completion conditions or SLAs.
- **Ignoring invariants:** checking only final state while forgetting duplicate records, negative balances, or side effects.
- **Fixing seeds for every goal:** achieves reproducibility yet fails to test distribution properties.
- **Not saving variability factors:** missing seeds, timestamps, builds, or data makes bugs hard to reproduce.
- **Equating mocks with integration:** mocks verify local logic but do not prove real services meet contracts.
- **Overclaiming conclusions:** some passing tests do not prove every valid outcome or every execution schedule works.

## 14. Process for Designing Oracles for Non-Deterministic Results

When receiving a requirement whose result lacks a single answer key, follow this sequence:

1. Identify the source of variation: unclear specs, multiple valid outcomes, concurrency, asynchrony, randomness, environment, or approximation.
2. Confirm with the requirement owner what may vary and what must hold.
3. Choose the right oracle type: exact value, outcome set, property, invariant, tolerance interval, deadline, statistical, or metamorphic relation.
4. Clearly define allowed outcomes, forbidden outcomes, tolerances, and timing conditions.
5. Fix or record seeds, clocks, data, builds, and dependencies when reproducibility is needed.
6. Design data and execution schedules covering valid, boundary, and abnormal scenarios.
7. Determine run counts or sampling methods if the oracle has statistical elements.
8. Write test cases with concrete pass conditions and collectible evidence.
9. Classify Pass, Fail, Inconclusive, Blocked, or Not run according to evidence.
10. Update oracles when approved requirements or behaviors change; preserve version history and traceability links.

Results need not be identical every time to be testable. What is required is a clear rule to evaluate every observed outcome. When oracles accurately describe allowed outcome sets, invariants, error margins, and timing limits, teams can catch bugs without generating false failures or missing critical discrepancies.
