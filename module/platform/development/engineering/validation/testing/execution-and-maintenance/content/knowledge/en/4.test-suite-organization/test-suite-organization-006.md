# Managing Parameterized Tests and Identifying Individual Data Cases

A feature often has to handle many inputs: valid data, missing data, boundary values, disallowed states, and different attribute combinations. Writing a separate test function for every data set quickly bloats the test suite, makes maintenance harder, and obscures whether cases are verifying the same rule. Conversely, lumping all data into one test run without identifying individual cases makes reports fail to pinpoint which exact data set caused an error.

**Parameterized testing** allows executing the same test structure against multiple sets of inputs and expected results. Each data set should have its own **unique, stable, and meaningful identifier**, so report readers know precisely which case ran, failed, was retried, or links to a defect.

In test operations, managing parameterized tests is not just passing multiple values into an annotation. Teams must design data, combination rules, identifiers, data sources, isolation, reporting, and result reproduction. The goal is to build a scalable test suite where every result remains clear and traceable.

After this lesson, learners can:

- Explain when to use parameterized tests and when to split into independent tests.
- Design data sets using equivalence partitioning, boundary values, and risk.
- Assign unique, stable identifiers to each data case.
- Organize inline data, file-based data, and controlled generated data.
- Write parameterized tests using appropriate frameworks and assert per-case results.
- Manage data across parallel execution, retries, CI/CD, and defect analysis.
- Maintain test suites to avoid duplication, combinatorial explosion, and hard-to-diagnose results.

## 1. Concepts and Purpose

### 1.1. What Is Parameterized Testing?

A parameterized test consists of a **test template** and a set of **test cases** (data cases). The test template describes the behavior to verify; each case supplies inputs, expected results, and its own identifying information.

For example, the same shipping fee calculation rule can be tested with these data sets:

| Case ID | Weight (kg) | Region | Expected fee |
|---|---:|---|---:|
| `SHIP-001` | 0.5 | Urban | 20,000 |
| `SHIP-002` | 2.0 | Urban | 25,000 |
| `SHIP-003` | 0.5 | Suburban | 35,000 |
| `SHIP-004` | 2.0 | Suburban | 40,000 |

The test template calls the fee calculation function and compares the actual result with the expected fee. The framework executes that template for each data row. If `SHIP-003` fails, the report must pinpoint that exact case along with its inputs, expected result, actual result, and corresponding run.

Parameterized testing fits when cases share the same objective and action structure, differing only in data or expected results. It reduces duplicate code, increases data coverage, and clarifies the rule under verification.

### 1.2. Distinguishing Test, Test Case, Data Set, and Test Run

| Concept | Meaning | Example |
|---|---|---|
| Test template | Shared verification structure | Verify order total calculation |
| Test case | A specific verification scenario with clear goal and conditions | Total when a valid discount code is applied |
| Data set / parameter set | Set of input values and expected result for one template application | Quantity 2, unit price 100,000, 10% discount, expected total 180,000 |
| Case ID | Stable identifier recognizing a data case within a defined scope | `ORDER-TOTAL-004` |
| Test run | One execution on a specific build, environment, and configuration | `RUN-STG-2026-12-11-021` |
| Test attempt | One execution attempt within a test run, either initial or retry | Attempt 1 failed, attempt 2 retried |

One test template can have multiple Case IDs. The same Case ID can run across many test runs on different builds. Therefore, a Case ID does not replace a run ID, nor does a run ID replace the identifier of a data case.

### 1.3. Operational Benefits for the Test Suite

- **Reduced code duplication:** one verification structure applies to many data sets.
- **Expanded coverage:** easy to add boundary cases, invalid cases, and configuration variants.
- **Detailed reporting:** each data set can carry its own status and evidence.
- **Exact reproduction:** others can take the Case ID, data version, and build to rerun.
- **Easier maintenance:** update shared execution logic in one place while managing data in a consistent structure.
- **CI/CD support:** can run in tiers, distribute across workers, and rerun only cases needing investigation.

These benefits only materialize when each case is well managed. If data lacks stable IDs, tests may reduce lines of code while making reports harder to interpret.

## 2. Deciding When to Use Parameterized Tests

Not every scenario should be folded into a parameterized test. Before applying it, determine whether the cases genuinely test the same behavior.

### 2.1. Suitable Situations

Consider parameterized tests when:

- The same rule is verified with multiple different inputs and expected results.
- Setup, execution, and verification steps share a similar structure.
- Data can be described as a table or records with a clear schema.
- Each case can execute and report independently.
- Adding a new case does not alter the meaning of the test template.

Example: testing a date-validation API with valid dates, nonexistent dates, missing fields, and malformed formats. All cases verify the same API input contract.

### 2.2. When to Split into Separate Tests

Create independent tests when:

- Cases have different business objectives or workflows.
- One case requires vastly different setup, permissions, or environments from the rest.
- Outcomes require verification across multiple specialized steps that cannot be expressed cleanly in one template.
- One case needs distinct resources, duration limits, or retry policies.
- Merging them creates overly long test names, complex branching logic, or hard-to-read reports.

For example, "logging in with a valid password" and "recovering password via email" both belong to authentication, yet their workflows and verification conditions differ. Do not force them into one template just to reduce test function count.

### 2.3. Parameterizing at the Right Level

Parameterization can apply at multiple levels:

- **Function input parameters:** verify small rules such as tax calculation or string normalization.
- **API or service parameters:** verify request/response contracts with multiple data sets.
- **UI flow parameters:** verify the same flow with a few representative roles or data sets.
- **Environment/configuration parameters:** run the same check across selected configurations, if comparison is meaningful.

Do not multiply every environment variant by every data variant by default. Distinguish parameters describing business behavior from parameters describing execution environments. Those two groups may need separate management and reporting.

## 3. Designing Data Sets Purposefully

The quality of parameterized tests depends heavily on data selection. A long list chosen arbitrarily can create an illusion of broad coverage while missing critical conditions.

### 3.1. Start from Requirements and Rules

For each rule, document:

1. Input fields and data types.
2. Accepted values or states.
3. Values or states that must be rejected.
4. Relationships between fields, such as total equaling quantity times unit price.
5. Boundary values and behavior at boundaries.
6. Expected results, including error codes or messages when invalid.

Expected results must be determined independently of the implementation. If a test calls the function under test to compute the expected value, the same bug can appear on both sides and let the test pass. For calculation rules, use requirement-confirmed formulas or reviewed result tables.

### 3.2. Equivalence Partitioning

Equivalence partitioning divides the input domain into groups where values in the same group are expected to be processed similarly. Instead of trying every value, pick one or a few justified representatives from each group.

For example, an `age` field allowing 18 to 65:

| Partition | Representative data | Expected result |
|---|---|---|
| Below minimum | 17 | Reject |
| Within valid range | 30 | Accept |
| Above maximum | 66 | Reject |
| Missing value | `null` or field omitted | Reject per contract |
| Wrong type | `"thirty"` | Reject invalid data type |

Not every API treats `null` and an omitted field identically. Record them as separate cases if the contract specifies different outcomes.

### 3.3. Boundary Value Analysis

Defects often occur at transitions between valid and invalid. For age range 18–65, verify 17, 18, 19, 64, 65, and 66 if risk or rule complexity warrants. For monetary amounts, specify precision, rounding rules, negative values, 0, and maximum limits.

| Boundary | Values to consider |
|---|---|
| Below lower boundary | `min - 1` or value just below boundary |
| At lower boundary | `min` |
| Above lower boundary | Valid value adjacent to `min` |
| Below upper boundary | Valid value adjacent to `max` |
| At upper boundary | `max` |
| Above upper boundary | `max + 1` or value just above boundary |

For floating-point numbers, dates/times, or precision-sensitive data, determine the smallest meaningful unit rather than blindly adding or subtracting an integer 1.

### 3.4. Decision Tables and Multi-Condition Combinations

When outcomes depend on multiple conditions, decision tables help identify meaningful combinations. For example, document access permissions depend on role and document status:

| Case ID | Role | Document status | Expected result |
|---|---|---|---|
| `DOC-ACCESS-001` | Owner | Active | Allow read |
| `DOC-ACCESS-002` | Shared user | Active | Allow read |
| `DOC-ACCESS-003` | Outsider | Active | Deny |
| `DOC-ACCESS-004` | Owner | Archived | Per retention policy |
| `DOC-ACCESS-005` | Shared user | Access revoked | Deny |

With many parameters, a Cartesian product can generate an enormous number of combinations. With 5 parameters of 4 values each, total combinations reach \(4^5 = 1,024\) cases. Running all of them is not always necessary or feasible.

Combinations can be selected by:

- **Risk:** prioritize combinations that could cause data loss, wrong permissions, or invalid transactions.
- **Pairwise testing:** select a set where every pair of values between any two parameters appears at least once.
- **Decision table:** select combinations that alter outcomes according to business rules.
- **Boundary combinations:** combine near-boundary values across related fields.
- **Defect history:** add combinations that previously caused bugs or involve recent changes.

Pairwise reduces case counts in certain problems, but does not replace rule analysis. If a defect only triggers when three conditions coincide, include a case covering that three-way combination.

### 3.5. Avoiding Duplicate and Low-Value Data

Two cases with identical inputs and identical expected results are usually duplicates, unless they represent two different contexts or states. Conversely, two cases with identical inputs yet different expected results may indicate corrupted data or an unclarified rule.

Before adding data to the suite, check:

- Each case has a meaningful, distinct objective or condition.
- Each case has a concrete expected result.
- No duplicate IDs exist within the defined scope.
- Values match the proper type and schema.
- Data is reproducible and independent of execution order.
- No personal data or out-of-policy secrets are included.

## 4. Designing Identifiers for Each Data Case

Identifiers are core to reporting and traceability. A nicely formatted display name is not enough to replace a stable case ID.

### 4.1. Distinguishing Identifier Types

| Identifier | Scope | Example |
|---|---|---|
| Test ID | Verification objective or test template | `TC-ORDER-TOTAL` |
| Case ID | One specific data case | `ORDER-TOTAL-004` |
| Data set version | Version of the data set used | `checkout-cases-v3` |
| Run ID | One execution of all or part of a suite | `RUN-STG-2026-12-11-021` |
| Attempt | Execution attempt of a case within a run | `1`, `2` |
| Defect ID | Confirmed bug record | `DEF-392` |
| Build/commit | Software version under test | `build-1842`, `7f3a2c1` |

The traceability key of a result can be understood as the tuple `Run ID + Test ID + Case ID + Attempt`. This tuple locates the exact execution of a case in a specific version and run.

### 4.2. Rules for Assigning Case IDs

A good Case ID must be:

- Unique within the agreed scope, such as a test suite or business domain.
- Stable across runs and when reordering data.
- Short, readable, and expressive of the feature group or rule.
- Independent of row position in a file, parameter index, or framework-generated sequence numbers.
- Free of sensitive data or overly long input values.
- Never reused for a different meaning after an old case is retired.

Example convention `DOMAIN-RULE-NNN`:

- `ORDER-TOTAL-001`
- `ORDER-TOTAL-002`
- `AUTH-ROLE-007`
- `DATE-VALID-004`

If a case's meaning must change significantly, create a new ID and keep a link to the old ID in change history. Do not change an ID merely for wording edits or file reordering when the objective and meaning remain unchanged.

### 4.3. Technical IDs vs. Display Names

Frameworks may auto-generate a unique ID or node ID for a run. That technical ID helps the runner, but can change when renaming functions, restructuring modules, or reorganizing parameters. Display names help humans read reports, yet may also be edited for clarity.

Therefore, store the business Case ID as an explicit data field and include it in the display name or report metadata. Never assume display names or parameter indices `[0]`, `[1]` are durable identifiers.

### 4.4. Validating ID Uniqueness

If data is read from CSV, JSON, or a database, validate IDs before running tests. Duplicate IDs can cause reports to overwrite entries, link defects to the wrong case, or mislead investigators into rerunning the wrong case.

Example data validation in Python:

```python
def validate_case_ids(cases):
    seen = set()
    duplicates = []

    for case in cases:
        case_id = case["case_id"]
        if not case_id:
            raise ValueError("case_id must not be empty")
        if case_id in seen:
            duplicates.append(case_id)
        seen.add(case_id)

    if duplicates:
        values = ", ".join(sorted(set(duplicates)))
        raise ValueError(f"duplicate case_id: {values}")
```

In real implementations, also validate ID format, required fields, data types, and schema version. Validation should run before test execution so data errors are not mistaken for product defects.

## 5. Organizing Test Data Sources

Depending on scale and data lifecycle, parameters can reside inline in code, in versioned data files, or in a managed source. Choose the source based on complexity, reviewability, and reproducibility needs.

### 5.1. Inline Data

Suitable for small case counts, short data, and infrequent changes. The advantage is that reviewers see data right next to test logic. The drawback is that test files can grow long and updating data requires modifying code.

Example:

```python
import pytest

CASES = [
    ("DATE-001", "2026-02-28", True),
    ("DATE-002", "2026-02-30", False),
    ("DATE-003", "", False),
]

@pytest.mark.parametrize(
    "case_id,value,expected",
    CASES,
    ids=[case[0] for case in CASES],
)
def test_date_input(case_id, value, expected):
    assert is_valid_date(value) is expected, f"case_id={case_id}"
```

In this example, each row has its own Case ID. Pytest uses those IDs to distinguish parameter nodes in reports. Display names should still carry enough context, while the Case ID is retained as data so logs or reports can trace it.

### 5.2. Data from CSV or JSON

Suitable when data has many rows, is reviewed separately, or is shared across multiple tests. Define clear schemas, encoding, data-type parsing rules, and file versioning.

CSV example:

```csv
case_id,quantity,unit_price,discount_percent,expected_total
ORDER-TOTAL-001,1,100000,0,100000
ORDER-TOTAL-002,2,100000,10,180000
ORDER-TOTAL-003,1,100000,100,0
```

Simple loader example:

```python
import csv

def load_cases(path):
    with open(path, newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))

    validate_case_ids(rows)
    required = {
        "case_id",
        "quantity",
        "unit_price",
        "discount_percent",
        "expected_total",
    }

    for row in rows:
        missing = required - row.keys()
        if missing:
            raise ValueError(f"missing columns: {sorted(missing)}")

    return rows
```

The illustrative loader checks columns and IDs. Production test code must perform controlled type conversion, validate value bounds, handle empty files, and report errors with the specific row or Case ID.

JSON fits better when each case has nested structures, such as request bodies, permission lists, or multiple expected assertions. Regardless of format, each record should contain a Case ID rather than relying on element order for identification.

### 5.3. Data from Databases or APIs

External data sources can be useful when large data sets are needed or managed by another system. However, data that mutates over time makes results hard to reproduce unless a version or snapshot is recorded.

When using a database or API as a data source, define:

- Which key queries the records and whether it is stable.
- Which snapshot, version, or timestamp pins the data.
- Who has permission to update and review the data.
- How to handle source unavailability.
- How to ensure data contains no out-of-policy sensitive information.
- How to save a copy or reference sufficient to reproduce the run.

Never let tests depend on a production record that users can modify. Prefer dedicated fixtures, anonymized copies, or controlled seeded data.

### 5.4. Generated Data

Data generation can widen scope and uncover unpredictable cases, especially when paired with property-based testing. To keep results reproducible, control the random seed, log the seed with the run ID, and record the exact failing case data.

If a tool generates thousands of random inputs, not every value needs to become a long-lived managed test case. Save the seed, generator version, and minimized (shrunk) example on failure. Any case that uncovers a defect should be promoted into a regression case with a stable ID.

## 6. Framework Implementation Examples

### 6.1. Python with pytest

The example below uses a data structure with a Case ID and passes each record into the same test function:

```python
from dataclasses import dataclass
import pytest

@dataclass(frozen=True)
class TotalCase:
    case_id: str
    quantity: int
    unit_price: int
    discount_percent: int
    expected_total: int

CASES = [
    TotalCase("ORDER-TOTAL-001", 1, 100_000, 0, 100_000),
    TotalCase("ORDER-TOTAL-002", 2, 100_000, 10, 180_000),
    TotalCase("ORDER-TOTAL-003", 1, 100_000, 100, 0),
]

def unique_case_ids(cases):
    ids = [case.case_id for case in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("case_id values must be unique")
    return ids

@pytest.mark.parametrize(
    "case",
    CASES,
    ids=unique_case_ids(CASES),
)
def test_order_total(case):
    actual = calculate_total(
        quantity=case.quantity,
        unit_price=case.unit_price,
        discount_percent=case.discount_percent,
    )
    assert actual == case.expected_total, (
        f"case_id={case.case_id}; "
        f"expected={case.expected_total}; actual={actual}"
    )
```

Key points:

- `case_id` is the team-defined identifying data.
- `ids` makes pytest display each case in the node ID.
- Each parameter set is reported as a separate test execution.
- Assertion messages include the Case ID and outcomes for traceable logs.
- `frozen=True` prevents accidentally mutating case data during execution.

In a large suite, place data and validation helpers in shared support modules. Ensure IDs are unique across the suite scope to avoid collisions across files loaded into the same test collection.

### 6.2. Java with JUnit Jupiter

JUnit Jupiter supports `@ParameterizedTest` with sources such as `@ValueSource`, `@CsvSource`, `@MethodSource`, and `@CsvFileSource`. When Case IDs and multiple data fields are needed, `@MethodSource` with a dedicated data type is usually easier to manage.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import org.junit.jupiter.api.Named;

record TotalCase(
    String caseId,
    int quantity,
    long unitPrice,
    int discountPercent,
    long expectedTotal
) {}

class OrderTotalTest {
    static Stream<Named<TotalCase>> totalCases() {
        return Stream.of(
            new TotalCase("ORDER-TOTAL-001", 1, 100_000, 0, 100_000),
            new TotalCase("ORDER-TOTAL-002", 2, 100_000, 10, 180_000),
            new TotalCase("ORDER-TOTAL-003", 1, 100_000, 100, 0)
        ).map(testCase -> Named.of(testCase.caseId(), testCase));
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("totalCases")
    void calculatesOrderTotal(TotalCase testCase) {
        long actual = calculateTotal(
            testCase.quantity(),
            testCase.unitPrice(),
            testCase.discountPercent()
        );

        assertEquals(
            testCase.expectedTotal(),
            actual,
            () -> "case_id=" + testCase.caseId()
        );
    }
}
```

`Named` provides meaningful display names for each parameter. JUnit Platform also maintains a technical unique ID for the test node within a run. These two forms serve different purposes; keep `caseId` inside the data object for stable linkage to reports and defects.

### 6.3. JavaScript with Jest

Jest supports `test.each` to run the same test with multiple data sets. Objects with a `caseId` field and formatted test names can identify each case:

```javascript
const cases = [
  {
    caseId: "ORDER-TOTAL-001",
    quantity: 1,
    unitPrice: 100000,
    discountPercent: 0,
    expectedTotal: 100000,
  },
  {
    caseId: "ORDER-TOTAL-002",
    quantity: 2,
    unitPrice: 100000,
    discountPercent: 10,
    expectedTotal: 180000,
  },
];

test.each(cases)("calculates total for $caseId", (testCase) => {
  const actual = calculateTotal(
    testCase.quantity,
    testCase.unitPrice,
    testCase.discountPercent,
  );

  expect(actual).toBe(testCase.expectedTotal);
});
```

For complex data, `describe.each` can group by business domain. Validate uniqueness of `caseId` before registering tests, especially when multiple data files are merged into one suite.

## 7. Managing Data Lifecycle and Isolation

Parameterized tests execute many times and may be distributed in parallel. If cases edit the same record, share accounts, or depend on ordering, results can become unstable.

### 7.1. Creating Independent Data Per Case

When a test creates or updates data, use unique keys tied to the run and case. For example:

```text
test-data-key = <run-id>/<case-id>/<worker-id>
```

This key ensures each worker creates separate objects and avoids collisions during concurrent execution. If data is shared intentionally, document synchronization rules and ownership clearly.

Do not rely on a standalone timestamp as a key if resolution is coarse or multiple workers might generate data simultaneously. Combine run ID, case ID, and a unique suffix supplied by the test system.

### 7.2. Setup and Cleanup

Setup must establish the exact initial state for the case and be safe to rerun. Cleanup must execute even when assertions fail, via framework teardown or fixture mechanisms.

Several principles:

- Each case declares its own required data and state.
- Do not rely on a preceding case to create data for a subsequent case.
- Use transactions or isolated namespaces where appropriate for the system.
- Cleanup deletes only data created by the case itself.
- Log created object IDs so investigation is possible if cleanup fails.
- If cleanup cannot complete, flag and remediate leftover data per procedure.

### 7.3. Idempotency and Retries

A case retried after failure must recreate equivalent conditions. If operations have side effects such as creating orders or submitting payments, use isolated data or suitable idempotency mechanisms so retries do not create duplicate effects.

Never automatically overwrite the initial result with the retry result. Reports should retain both the initial attempt and subsequent attempts, along with the retry reason. If the first attempt fails and the second passes, investigate potential flakiness or dependency faults before concluding the case is stable.

## 8. Reporting Results and Per-Case Traceability

The goal of individual identifiers is enabling reports to answer: which case ran, with what data, on which build, in which environment, and with what outcome.

### 8.1. Information to Store

| Category | Suggested fields |
|---|---|
| Identification | Test ID, Case ID, display name, data set version |
| Execution | Run ID, attempt, worker or shard, timestamp, and duration |
| Software | Build, commit, service or package version |
| Environment | Environment, configuration, browser/device if relevant |
| Data | Fixture reference, seed, object IDs; store only needed, sanitized values |
| Result | PASS, FAIL, BLOCKED, SKIPPED, or NOT RUN; expected and actual |
| Evidence | Logs, traces, screenshots, reports, and correlation ID |
| Traceability | Requirement ID, defect ID, pull request, or related change |

### 8.2. Example Result Record

```yaml
run_id: RUN-STG-2026-12-11-021
test_id: TC-ORDER-TOTAL
case_id: ORDER-TOTAL-002
data_set_version: order-total-v3
attempt: 1
build: build-1842
commit: 7f3a2c1
environment: staging
input_summary:
  quantity: 2
  unit_price: 100000
  discount_percent: 10
expected: 180000
actual: 180000
status: PASS
duration_ms: 42
evidence:
  report: test-report.html
  correlation_id: run-021-order-total-002
```

This is an illustrative structure. Real systems may store detailed data in separate reports or artifacts and keep only references in summary records. Never put tokens, personal information, or real transaction data into reports.

### 8.3. Reporting One Result Per Data Set

If the framework supports per-parameter-set reporting, ensure it is configured to emit separate results. If a tool only records a single aggregate result for the group, add logging or a custom reporter so failing cases can be identified.

Never report solely "test_order_total failed". Reports must pinpoint `ORDER-TOTAL-002`, relevant input data, expected, actual, and the failing assertion location. When multiple cases fail, distinguish independent bugs from common setup or environment failures.

### 8.4. Linking to Defects

When a case confirms a product bug, the defect should reference:

- Test ID and Case ID.
- Data set version and reproducible data reference.
- Run ID, attempt, build, and commit.
- Environment conditions and configuration.
- Expected result and actual result.
- Sanitized logs, traces, or evidence.

If multiple cases fail from the same root cause, link them to one root defect and list the affected cases. If cases fail independently, do not merge them merely because they share a template.

## 9. CI/CD Integration and Parallel Execution

Parameterized tests can generate many execution nodes. CI/CD must manage distribution, artifact naming, and result aggregation without losing Case IDs.

### 9.1. Tiered Execution

Data can be partitioned by risk level and execution time:

- **Pull request:** fast, essential cases focusing on core rules and critical boundary values.
- **Integration build:** broader case set, more partitions, and risky combinations.
- **Scheduled or pre-release:** extended data set, multiple configurations, or compatibility checks.
- **Defect investigation:** rerun the exact failing Case ID with its data set version and equivalent conditions.

Tiering must be defined in the suite or pipeline. Do not select data by random order or row position, because reordering rows could drop a critical case from pull requests.

### 9.2. Parallel Execution and Sharding

When distributing tests across workers, ensure:

- Case IDs do not change across shards.
- Data is isolated or guarded by proper locking.
- Artifacts and logs carry run ID, worker, and case ID in their names.
- No two workers clean up the same shared resource simultaneously.
- Results merge without losing per-case information.
- If a shard is interrupted, unexecuted cases can be identified.

Never use shard indices or array indices as Case IDs. Shards describe how a run was distributed, not the business meaning of a test case.

### 9.3. Rerunning a Specific Case

Being able to rerun a single failing case saves investigation time. Pipelines or runners should support filtering by Case ID or node ID while allowing selection of build, environment, and data version.

Illustrative command with pytest:

```bash
pytest tests/test_order_total.py -k ORDER-TOTAL-002
```

Exact commands depend on how the framework constructs node IDs and names tests. Verify that the filter genuinely selects only the intended case before using it in operations. When rerunning, create a new run ID or attempt and maintain the link to the original result.

### 9.4. Managing Data Changes Over Time

When a data set changes, record the version or commit of the data. A Case ID can remain unchanged for minor data adjustments when the objective stays the same, though older results must still reference the exact data set version used. If a case's meaning or condition changes significantly, assign a new Case ID and link it to the old case.

Never edit a data file in place for a run already used as evidence without preserving history. Review data changes like code changes: with clear reasons, authors, and versions.

## 10. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using array index as ID | Reordering data changes identifiers | Assign explicit Case ID in every record |
| Using display name as unique key | Wording edits break historical links | Store Case ID separately and use display name for presentation |
| Duplicate Case IDs | Reports or defects may point to wrong cases | Validate uniqueness before execution |
| Combining unrelated behaviors in one template | Many conditional branches, confusing setup | Split tests by objective and workflow |
| Generating the full Cartesian product | Suite becomes huge, slow, and hard to maintain | Select by risk, decision tables, and pairwise |
| Computing expected using the logic under test | Bugs appear in both actual and expected | Use an independent oracle or reviewed data |
| Multiple cases sharing mutable data | Order-dependent results and flakiness | Isolate data per run/case/worker |
| Retries overwriting initial failures | Flaky tests go undetected | Store every attempt and analyze root causes |
| Reporting only an aggregate result | Cannot tell which case failed | Emit status and evidence for every individual case |
| Modifying data sets without versioning | Historical results cannot be reproduced | Version data and record it in the run manifest |

## 11. Operational Workflow and Review Checklist

A parameterized test management workflow can follow these steps:

1. Identify requirements, rules, and behaviors to verify.
2. Select equivalence partitions, boundary values, and risk-based combinations.
3. Create a test template with a clear objective and minimal special-case branches.
4. Assign stable Case IDs and validate uniqueness.
5. Choose the data source, schema, and versioning approach.
6. Ensure setup, cleanup, and data independence across cases.
7. Run locally/in test environment and verify per-case report splitting.
8. Integrate into CI/CD, defining execution tiers, sharding, and retries.
9. Link results to builds, runs, requirements, and defects.
10. Periodically review duplicate, outdated, flaky, or low-value cases.

Review checklist before admitting a data set into a suite:

- [ ] Each case has a clear objective and expected result.
- [ ] Data represents analyzed partitions, boundaries, or combinations.
- [ ] Case IDs are unique, stable, and order-independent.
- [ ] The test template fits all cases in the group.
- [ ] Schema and data types are validated prior to execution.
- [ ] Expected results are determined independently of the logic under test.
- [ ] Data is reproducible, versioned, and free of unnecessary sensitive information.
- [ ] Setup/cleanup is safe under parallel runs and retries.
- [ ] Reports display each Case ID and each attempt separately.
- [ ] Specific cases can be rerun with the corresponding build and data set version.
- [ ] Changes to data and IDs have review history.

## 12. Metrics for Maintaining Parameterized Test Quality

Metrics should guide maintenance decisions and reliability improvements. Do not use case count as the sole measure of quality.

| Metric | Meaning | Usage |
|---|---|---|
| Cases per rule or requirement | Degree of data organization by scope | Find uncovered requirements or excessive duplicate cases |
| Pass/fail/blocked rate per case | Execution health of each data set | Analyze by build, environment, and Case ID |
| Flaky rate by Case ID | Stability of individual scenarios | Prioritize fixing cases with unexplained outcome variance |
| Duration per case | Execution cost and bottlenecks | Optimize data, setup, or tiering |
| Non-executed case rate | Gaps in suites or pipelines | Review selection configs and sharding |
| Defect detection rate by data group | Value of chosen partitions and combinations | Add data in under-covered risk zones |
| Duplicate ID or invalid data rate | Data set governance quality | Fail collection early and fix data sources |

A suite with thousands of cases full of duplicate data, weak expectations, or irreproducible runs can be less valuable than a small suite with well-chosen representative cases and proper identifiers. Evaluate metrics alongside product risk and defect history.

## 13. Key Principles to Remember

- Use parameterized tests when multiple data sets verify the same behavior and can share an execution structure.
- Select data from requirements, equivalence partitioning, boundary values, decision tables, and risk.
- Each data set needs a unique, stable Case ID independent of order or file position.
- Distinguish Test ID, Case ID, data set version, Run ID, and attempt.
- Keep expected results independent of the logic under test.
- Manage schemas, data sources, versions, seeds, and reproducibility.
- Isolate data per case and worker; setup/cleanup must be safe on reruns.
- Report each case separately and retain every attempt to analyze flaky tests.
- Link cases to requirements, builds, runs, evidence, and defects.
- Review periodically to remove duplicates, outdated data, and low-value combinations.

When parameterized tests are designed with stable identifiers, test suites can scale data volume while preserving readability, diagnosability, and traceability. Every execution becomes concrete evidence tied to the exact rule, data set, software version, and environmental conditions.
