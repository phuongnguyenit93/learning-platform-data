# Relationship Between Test Design, Test Implementation, Execution, and Result Evaluation

In a test cycle, test design, test implementation, execution, and result evaluation are four tightly linked activities. They turn product requirements and risks into verifiable evidence, and then use that evidence to determine quality and release readiness.

Briefly put: **design defines what needs to be checked and what the expected result is; implementation prepares how to check it; execution produces the actual result; evaluation interprets the result and decides the next step.** The process is often iterative. A discovered bug may lead the team to add test cases, fix data or environments, update scripts, and then rerun.

## 1. Four Activities in the Same Testing Cycle

| Activity | Core Question | Typical Outputs |
| --- | --- | --- |
| Test design | What needs to be tested, why, and what must the right result look like? | Test conditions, test cases, expected data, priorities, and coverage criteria |
| Test implementation | How to execute the designed cases consistently? | Test scripts or manual test instructions, fixtures, data, configuration, environment, and assertions |
| Test execution | When run on a specific version, how does the system actually behave? | Per-test statuses, logs, screenshots, requests/responses, reports, and run metadata |
| Test evaluation | What does the evidence show, what risks remain, and are exit criteria met? | Failure classification, test reports, coverage evaluation, pass/fail decisions, and next actions |

The relationship can be visualized as follows:

```mermaid
flowchart LR
    A[Test design] --> B[Test implementation]
    B --> C[Test execution]
    C --> D[Result evaluation]
    D -->|Insufficient coverage or requirement changes| A
    D -->|Need to fix script, data, or environment| B
    D -->|Need to verify after fix| C
    D --> E[Decision per release criteria]
```

These activities can iterate within each sprint or CI/CD pipeline. A well-designed test case that is poorly implemented can still give wrong results. A script that passes still does not prove the product is right if its assertions do not check the actual requirement. Therefore, links and traceability must be maintained across requirements, test cases, scripts, runs, and defects.

## 2. Test Design Defines Scope and Expected Results

Test design starts from requirements, acceptance criteria, UI/API specifications, data models, architecture, and known risks. The designer analyzes the behaviors to verify, input conditions, system states, processing branches, and consequences if the feature malfunctions.

A design can employ multiple techniques depending on feature characteristics:

- **Equivalence partitioning:** dividing data into groups expected to be processed identically, such as valid, expired, and non-existent promo codes.
- **Boundary value analysis:** focusing on limits like quantity equal to 0, at the maximum threshold, below, or above the threshold.
- **Decision tables:** testing combinations of conditions and actions, useful when outcomes depend on multiple business rules.
- **State transition testing:** verifying valid and invalid transitions, such as an order moving from `PENDING` to `PAID` or `CANCELLED`.
- **Risk-based design:** prioritizing flows with high impact, high failure probability, or low post-release detectability.

Each test case should be clear enough for someone else to execute and evaluate independently. Depending on team process, a test case typically includes these fields:

| Field | Meaning |
| --- | --- |
| ID and requirement link | Identifies the test case and traces back to a requirement or risk |
| Objective/test condition | States the behavior or property to verify |
| Preconditions | System state, permissions, and data needed before running |
| Execution steps | Actions or calls to perform |
| Input data | Specific values and variants to test |
| Expected result | Observable conditions to determine pass or fail |
| Priority and test type | Supports run scope selection and coverage analysis |

Expected results must be observable or verifiable. For example, instead of writing "payment succeeds," specify that the order transitions to `PAID`, the transaction is recorded exactly once, and inventory is updated according to the rules. Without defining an oracle (the basis for knowing the right result), an executor may complete the steps without being able to draw a reliable conclusion.

Design also needs to state scope and coverage criteria. Coverage can be measured by requirements, business conditions, states, processing branches, or risks. Simply counting test cases does not indicate whether critical behaviors have been checked.

## 3. Test Implementation Turns Design into a Repeatable Check

Test implementation converts test cases into executable procedures. For manual testing, outputs may be step-by-step instructions, accounts, data, and evidence-collection methods. For automated testing, outputs typically include test code, fixtures, helpers, assertions, run configurations, and report integrations.

Items that typically need preparation include:

1. **Environment:** application version, dependent services, configuration, access permissions, endpoints, and necessary feature flags.
2. **Test data:** input data, accounts, related records, and how to create, isolate, or restore data after each run.
3. **Execution mechanism:** scripts, API calls, UI actions, or manual instructions corresponding to the designed steps.
4. **Verification mechanism:** assertions or checkpoints to compare actual results against expected results.
5. **Evidence collection and cleanup:** logs, screenshots, requests/responses, run identifiers, and data rollback actions when needed.

Implementation must preserve the exact intent of the test case. If a test case requires checking that a transaction is recorded only once, but the script only checks that the HTTP status is `200`, the script does not fully verify the required behavior.

Pseudocode example for a test checking a payment callback:

```text
given:
  order has status PENDING
  product stock is 5

when:
  send SUCCESS payment callback with unique event_id

then:
  order status is PAID
  transaction is recorded once
  stock decreases by the purchased quantity
```

The script may call the order creation API, send the callback, query the order status, and inspect the transaction ledger and inventory. If setup and verification steps are encapsulated in shared helpers, keep helpers understandable and ensure they do not obscure the actual condition being checked.

A good implementation has the following properties:

- **Reproducible:** the same version, configuration, and input data yield consistent results.
- **Independent:** tests do not rely on execution order or leftover data from other tests.
- **Observable:** upon failure, logs and evidence suffice to identify the relevant step, data, and state.
- **Maintainable:** test names reflect behavior, data is clearly managed, and shared code does not create confusing dependencies.
- **Traceable:** test case IDs or requirement IDs are linked to corresponding test scripts and run reports.

## 4. Test Execution Produces Evidence on a Specific Version

Execution is the process of running tests on a defined environment, data, and build. Results are only meaningful when the conditions under which they were produced are known. Therefore, each run should record at least the version or commit ID, key configuration, environment, dataset or seed ID, execution timestamp, and the person or pipeline that initiated it.

Before running, the team needs to confirm environment readiness, dependent service health, prepared data, and configuration matching test objectives. A short smoke test round can help catch environment or startup errors before running a large test suite.

During execution, monitor progress, logs, resources, and errors from dependent services. When running in parallel, each test or worker needs appropriately isolated data and resources. If multiple tests modify the same record or share an account with mutable state, results can become unstable.

After running, save results and evidence under the same run ID. Common statuses include:

| Status | Interpretation |
| --- | --- |
| `PASS` | Steps and verification conditions all meet expected results |
| `FAIL` | Evidence shows actual behavior does not meet expected results |
| `BLOCKED` | Cannot evaluate due to broken environment, data, permissions, or dependencies |
| `NOT RUN` | Test was not executed within the scope of that run |
| `FLAKY` | Test produces inconsistent results under supposedly equivalent conditions; needs root-cause investigation |

Do not automatically treat `BLOCKED`, `NOT RUN`, or `FLAKY` as `PASS`. If a rerun is needed, save the initial result, the reason for rerunning, and the subsequent result so signs of incidents are not lost.

## 5. Result Evaluation Turns Run Data into Decisions

Result evaluation operates at two levels. At the individual test level, the evaluator compares actual results against the oracle defined in design. At the whole-run level, the team examines coverage, bug severity, evidence quality, unrun tests, and exit criteria.

When a test fails, classify the cause before concluding the product has a defect. Common cause categories:

- **Product defect:** the application violates requirements or a defined property.
- **Test defect:** incorrect test case, script, or assertion; data unsuitable for the test objective.
- **Environment/dependency incident:** unavailable service, misconfiguration, network disruption, or resource exhaustion.
- **Unstable results:** timing, shared data, execution order, or uncontrolled dependencies cause results to vary.

Classification must rely on evidence such as application logs, test runner logs, requests/responses, database states, configurations, and run history. A non-zero exit code or a single error line is not enough to determine the root cause.

When confirming a defect, the report should state the affected version, environment, prerequisites, reproduction steps, expected result, actual result, impact severity, and attached evidence. After fixing, rerun the related test to verify the bug is resolved; then run regression testing within an appropriate scope to detect side effects.

Whole-run evaluation must check against agreed entry/exit criteria. For instance, exit criteria might require that all high-priority tests have run, no open critical defects remain, key requirements meet target coverage, and all blocked cases have a disposition decision. A high pass rate does not automatically mean release readiness if critical flows remain untested.

Metrics supporting evaluation:

| Metric | Value in Use | Caveats |
| --- | --- | --- |
| Requirement or risk coverage | Shows how much of the scope has testing | Must check test case quality, not just link existence |
| `PASS`/`FAIL`/`BLOCKED` rates | Indicates health of the run | Always state the denominator and selected test scope |
| Defects by severity | Supports evaluating residual impact | Must consider undiscovered defects and untested risks |
| Flaky test rate | Indicates test suite reliability | Track trends and root causes, not just a single run |
| Execution duration | Supports scheduling and pipeline optimization | Shortening duration must not drop critical checks |

## 6. End-to-End Example: Verifying Order Payment

Suppose the requirement states: when the payment gateway confirms success, the order transitions to `PAID`; a transaction must only be processed once. When payment fails or a callback is sent repeatedly, the system must not record payment or deduct inventory multiple times.

**In the design step**, the team identifies conditions to test: success callback, failure callback, duplicate `event_id` callback, delayed callback, and invalid callback. Each condition has preconditions, data, and expected results. The team prioritizes duplicate callbacks because repeated processing can corrupt transactions and inventory.

| Case | Expected Result |
| --- | --- |
| First-time success callback | Order becomes `PAID`, transaction recorded once, inventory updated accurately |
| Failure callback | Order does not become `PAID`, no successful payment recorded |
| Resending success callback with same `event_id` | Does not create a second transaction or deduct inventory a second time |
| Callback with invalid signature | Rejected and does not alter order status |

**In the implementation step**, the team creates order data with fixed inventory, configures the sandbox payment gateway, writes helpers to send callbacks and query order status. Assertions check order status, transaction count, and inventory count. Data is restored after each test so runs remain independent.

**In the execution step**, the pipeline runs tests on a specific build and saves the commit, environment, callback logs, API responses, and test report. If the first success callback passes but the duplicate callback generates two transactions, the corresponding test is recorded as `FAIL` with evidence.

**In the evaluation step**, the team reproduces the error, determines it is a product idempotency defect, files a defect report, and assesses impact on other payment flows. After fixing, the team reruns the duplicate callback test and related payment regression suite. Only when evidence meets agreed criteria does the team conclude this scope is verified.

This example demonstrates how each step depends on the quality of the previous step and produces input for the next. If design omits duplicate callbacks, implementation cannot prove the system handles duplicates properly. If assertions do not check transaction count, execution may report `PASS` despite corrupted business data. If evaluation ignores a `BLOCKED` test, the overall report may give a false sense of security.

## 7. Maintaining the Testing Cycle in CI/CD

Once tests are integrated into a pipeline, design and implementation must be updated alongside the product. When requirements or APIs change, the team reviews related test cases, expected results, data, fixtures, and scripts. Outdated tests must be updated or retired in a controlled manner; new tests must link to corresponding requirements or risks.

Flaky tests undermine confidence in pipeline results. When detected, retain logs and run history to investigate causes such as time dependencies, fixed waits, shared data, run order, resource contention, or unstable external services. Limited retries can aid diagnosis or mitigate transient glitches, but the initial failure must be recorded and the test tracked for fixing. Retries must not turn an unstable failure into a pass without explanation.

To keep a test suite operable long-term:

- Run smoke tests early to verify startup capability and essential flows.
- Select regression subsets based on risk and change scope; run broader suites at appropriate milestones.
- Use isolated data per test, clear reset mechanisms, and controllable configurations.
- Archive reports, logs, and evidence by build or run ID for cross-run comparison.
- Monitor slow, flaky, or duplicate tests; assign owners and fix root causes.
- Review links across requirements, test cases, scripts, and defects when features change.

## 8. Common Misalignments and How to Prevent Them

| Misalignment | Consequence | Prevention |
| --- | --- | --- |
| Design lists steps only, missing expected results | No basis to conclude pass/fail | Define an oracle and observable conditions for every test case |
| Script does not fully realize test case intent | Creates illusion of coverage while missing bugs | Review alignment across test case, script steps, and assertions |
| Uncontrolled data or environment | Unreproducible results, prone to flaky tests | Record configuration, isolate data, and standardize setup steps |
| Rerunning and overwriting initial results | Loses signs of failures and hinders investigation | Save every attempt, retry reason, and separate evidence |
| Reporting pass rate only | Obscures blocked, unrun tests, or uncovered risks | Report full statuses, scope, defects, and exit criteria |
| Fixing product without running regression | May reintroduce old bugs or side effects | Retest defects and select regression scope by impact area |

A reliable testing cycle must preserve the traceability chain: **requirements/risks → test design → test cases → implementation/scripts → execution runs → evidence and defects → evaluation and decision**. When this chain is complete, the team can explain what was tested, under what conditions results were produced, how bugs were handled, and what risks remain. This forms the foundation for organizing reproducible, analyzable test cycles that operate stably in CI/CD.
