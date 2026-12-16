# Selecting Tests by Name, Tag, Group, or Related Changes

A test run often does not need to execute the entire test suite. During daily development, the team needs fast feedback on recently changed code; when preparing for a release, the team needs broader, well-justified test coverage. Test selection configuration determines exactly which test cases to run based on name, tag, group, or relationship to source code changes.

Test selection is part of run configuration. Good configuration must explain why a test was included, why another was excluded, how to reproduce the selected list, and when to expand to a larger suite. If filters omit critical tests, a pipeline may turn green while changes still introduce defects.

## 1. Goals and Principles of Test Selection

Test selection balances feedback time, coverage, and risk. Execution scope must match the question the run is intended to answer:

- When modifying a small function, run tests directly verifying that function's behavior and related tests.
- When changing a business domain, run that domain's tests alongside affected integration flows.
- When modifying a shared component, expand scope to dependent components.
- When preparing a release, run mandatory suites according to exit criteria and risk level.
- When investigating a bug, select reproduction tests and tests related to the failure conditions.

A test selection configuration must follow these principles:

1. **Purposeful:** selectors reflect concrete execution needs.
2. **Reproducible:** the same source code, metadata, and configuration must produce a verifiable test list.
3. **Explainable:** readers know whether tests were selected by name, tag, suite, or dependency relationship.
4. **No silent omissions:** critical tests, infrastructure changes, and unrecognized cases must have explicit handling rules.
5. **Risk-controlled:** selective scope is supplemented by mandatory suites and broader runs.
6. **Honest reporting:** skipped, blocked, or undiscovered tests must be clearly shown in reports.

Selecting fewer tests shortens runtime, but does not automatically make results more reliable. Reliability depends on the quality of the relationship between changes and selected tests.

## 2. Common Test Selection Dimensions

| Selection Dimension | Based On | Suitable When |
|---|---|---|
| By name | Class name, method, test ID, or pattern | Rerunning a specific test or investigating a bug |
| By tag | Metadata attached to tests | Selecting smoke, regression, critical, slow, or characteristic groups |
| By group/suite | Purpose-managed test lists | Running test sets by stage or operational criteria |
| By package or path | Location of test code | Running tests belonging to a domain or source area |
| By related changes | Impacted files, modules, dependencies, or code areas | Selecting tests for a pull request or commit |
| By parameter | Dataset, browser, tenant, locale, or configuration | Running the same behavior across multiple input conditions |

These dimensions can be combined. For example, select tests tagged **smoke** in the orders package, or select tests impacted by changes and add all tests tagged **critical**.

Distinguish **selector** from **execution configuration**. The selector determines which tests are included in the run. Execution configuration determines which environment they run against, and with what data, workers, timeouts, and retries. Keep these two parts separate so that when results change, the team can tell whether the difference came from the test list or the execution conditions.

## 3. Selecting Tests by Name

Selection by name is suitable when running an exact known class, method, or test case. It is usually the fastest way to reproduce a defect during development.

Common selection levels:

- **Test method:** run one specific behavior.
- **Test class:** run all tests in a class.
- **Package:** run tests discovered within a namespace.
- **Test Case ID:** select by a stable identifier if the framework or test management system supports that metadata.
- **Pattern:** select classes or tests whose names match a runner convention.

Example with Gradle and JUnit:

~~~bash
./gradlew test --tests "com.acme.orders.OrderApiTest"
./gradlew test --tests "com.acme.orders.OrderApiTest.createsOrderWithValidInput"
~~~

Example using JUnit Platform ConsoleLauncher:

~~~bash
java -jar junit-platform-console-standalone.jar \
  execute \
  --select-class com.acme.orders.OrderApiTest \
  --select-method "com.acme.orders.OrderApiTest#createsOrderWithValidInput"
~~~

Actual syntax may vary by runner and build plugin version. Check the project configuration to verify the selector is supported.

### 3.1. Strengths and Limitations

Selecting by name gives clear results and is convenient for debugging. However, class or method names may change during refactoring. A broad pattern like **Order*Test** can select too many tests; an overly narrow pattern can miss new classes.

Use method names to rerun a single test during local development. In CI, prefer suites, tags, or more stable metadata when maintaining long-term execution policies. If a test has a Test Case ID in the test plan, keep that ID in annotations, display names, or metadata so reports remain traceable after method renames.

Do not use changed file names as the sole evidence for test scope. A change in a shared class can affect many tests in other packages.

## 4. Selecting Tests by Tag

A tag is a metadata label attached to a test to describe its attributes or execution purpose. Tags enable selecting tests by criteria without duplicating test methods into multiple suites.

A tagging system should have a consistent vocabulary. Example:

| Tag Group | Examples | Meaning |
|---|---|---|
| Execution purpose | smoke, regression, release | Which stage or objective the test serves |
| Characteristic | critical, security, accessibility | Importance level or aspect verified |
| Test layer | unit, api, integration, ui | Which layer the test belongs to |
| Duration | fast, slow | Expected execution time |
| Dependency | database, external-service, browser | Required resources or services |
| Operational state | quarantined, manual-review | Special policy handling required |

Do not create overlapping tags like `quick`, `fast`, `short` unless the team has defined the difference. A tag needs a description, an owner, and rules for adding or removing it. Unmanaged tags quickly become stale and skew selectors.

### 4.1. Example with JUnit 5

Tags can be attached using annotations:

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

class OrderApiTest {

    @Test
    @Tag("smoke")
    @Tag("critical")
    void createsOrderWithValidInput() {
        // Execute and verify order creation flow
    }

    @Test
    @Tag("regression")
    @Tag("api")
    void rejectsInvalidQuantity() {
        // Verify invalid input data
    }

    @Test
    @Tag("slow")
    @Tag("integration")
    void handlesPaymentGatewayTimeout() {
        // Verify payment service timeout handling
    }
}
~~~

JUnit Platform supports tag expressions to combine conditions. For example, select `smoke` or `critical` tests while excluding quarantined tests:

~~~text
(smoke | critical) & !quarantined
~~~

Tag expressions should be checked via test discovery before use in pipelines. Note that AND/OR semantics should be explicit with parentheses; do not rely on reading order or implicit interpretation by whoever writes the configuration.

### 4.2. Example with pytest

`pytest` uses markers to categorize tests. Declaring markers in project configuration avoids ad-hoc markers and catches typos:

~~~ini
[pytest]
markers =
    smoke: critical flows that need to run fast
    regression: regression testing
    integration: integration testing
    slow: tests with long runtime
    critical: high-impact tests
~~~

Attaching markers:

~~~python
import pytest

@pytest.mark.smoke
@pytest.mark.critical
def test_create_order_with_valid_input(api_client, valid_order_payload):
    response = api_client.post("/orders", json=valid_order_payload)
    assert response.status_code == 201

@pytest.mark.integration
@pytest.mark.slow
def test_payment_gateway_timeout(payment_client, timeout_fixture):
    response = payment_client.charge(timeout_fixture)
    assert response.status_code == 504
~~~

Selecting tests by marker:

~~~bash
pytest -m "smoke or critical"
pytest -m "regression and not slow"
~~~

`pytest` also supports the `-k` option to filter by node name or name expression:

~~~bash
pytest -k "order and not payment"
~~~

These code snippets only illustrate test selection syntax. In an actual project, assertions must verify real behavior and markers must be declared according to repository conventions.

### 4.3. Tag Governance Rules

A tag convention should define:

- Allowed tag list and description of each tag.
- Which tags can be combined.
- Who has permission to add, remove, or change tags.
- Which tags place tests into mandatory quality gates.
- How quarantined tests are handled and their review deadlines.
- How to audit unused or misapplied tags.

Do not tag every test as `smoke` just to inflate the number of tests running early in the pipeline. `smoke` should represent flows with early defect-detection value and fit within that stage's time budget.

## 5. Selecting Tests by Group or Suite

A test group is a collection managed by purpose, business scope, or operational process. Within a framework, a group may be represented by a suite class, suite file, test plan, package selector, or tag expression.

Examples of common suites:

- **Pull Request suite:** fast tests and change-related tests for feedback to the pull request author.
- **Smoke suite:** minimal flows that must work after deployment.
- **Regression suite:** verifies behaviors at risk of being affected.
- **Nightly suite:** broader scope, potentially including slow or service-dependent tests.
- **Release suite:** mandatory tests for evaluating release criteria.

A suite should have a name, owner, objective, selection criteria, environment, expected duration, and success conditions. Do not let the suite name be its only description; documentation or configuration must specify exactly what it includes.

### 5.1. Example Suite Using Selectors and Tags

With JUnit Platform Suite, packages can be selected and filtered by tag:

~~~java
import org.junit.platform.suite.api.IncludeTags;
import org.junit.platform.suite.api.SelectPackages;
import org.junit.platform.suite.api.Suite;

@Suite
@SelectPackages({
    "com.acme.identity",
    "com.acme.orders",
    "com.acme.payments"
})
@IncludeTags("smoke")
class PullRequestSmokeSuite {
}
~~~

The suite above is just an example. If more complex filtering is needed, use tag expressions or corresponding launcher configuration. Do not create a new suite class for every minor filter variation; reuse centrally managed selectors and configuration.

### 5.2. Selecting by Group Differs from Selecting by Package

Packages describe the location and namespace of test code. Suites describe the set of tests selected for execution. A package may contain tests belonging to multiple suites, and a suite may select tests from multiple packages. Do not use directory structure as a complete substitute for execution-purpose metadata.

For example, the `orders.api` package may contain:

- Order creation smoke test.
- Status update regression test.
- Cross-tenant access security test.
- High-load verification slow test.

These tests share the orders API domain yet differ in purpose, duration, and execution timing.

## 6. Selecting Tests Based on Code Changes

Change-based selection (or test impact analysis) identifies tests likely affected by files, modules, or components modified between two commits. The goal is to test the true risk area rather than only tests residing next to the edited file.

A simple implementation might:

1. Retrieve the list of changed files between the base commit and current commit.
2. Categorize files by module, package, service, or component.
3. Look up relationships between changed components and test cases.
4. Expand to relevant direct or indirect dependencies.
5. Add critical tests and mandatory suites per policy.
6. Produce the selected test list with selection reasons.
7. If a safe scope cannot be determined, run a broader suite or the entire relevant test set.

For example: a change in the order pricing module can impact pricing unit tests, order creation API tests, payment integration tests, and order detail regression tests. Running only tests inside the pricing package could miss integration flow failures.

### 6.1. Data Sources for Test Impact Analysis

| Source | Usage | Limitations |
|---|---|---|
| File-to-test rules | Maps directories or modules to packages/tests | Easy to maintain initially but may miss cross-module dependencies |
| Dependency graph | Tracks how modules or components depend on each other | Requires an accurate graph kept up to date with architecture |
| Coverage from prior runs | Links tests to lines or components executed | May miss rare execution paths or different runtime conditions |
| Code ownership | Selects tests by team-owned area | Ownership does not equate to impact relationship |
| Test metadata | Links tests to features, components, or requirements | Requires a process to keep metadata updated |
| History-based change analysis | Uses past change and defect data to prioritize tests | History does not guarantee predicting new changes accurately |

No single source guarantees selecting enough tests across every project. Many teams combine module mappings, dependency graphs, coverage, and risk rules.

### 6.2. Example File-to-Test Mapping

An initial mapping table can be managed in the repository:

~~~yaml
components:
  order-pricing:
    source:
      - "src/main/java/com/acme/orders/pricing/**"
    tests:
      - "com.acme.orders.pricing.**"
      - "com.acme.orders.api.OrderApiTest"
      - "com.acme.payments.integration.OrderPaymentTest"

  identity:
    source:
      - "src/main/java/com/acme/identity/**"
    tests:
      - "com.acme.identity.**"
      - "com.acme.orders.security.**"
~~~

This is illustrative data for an internal test selection tool; wildcards and syntax must be defined by the project's selector. When changed files match multiple components, merge the test lists and deduplicate by stable identifier.

Mappings must also cover configuration files, schemas, migrations, API contracts, shared libraries, and build scripts. Changes to these files can have broader impact than changes inside a single business class.

### 6.3. Handling Unmapped Changes

A safe selector requires fallback rules. Examples:

- Change in a known module: run mapped tests and dependent tests.
- Change to a shared library: run tests for all dependent modules.
- Change to build configuration, test framework, or pipeline: run a broad suite or all relevant tests.
- Change to schema or migrations: run tests for services and flows using that schema.
- Unrecognized file or missing mapping: expand to the regression suite or require additional analysis.
- No tests found: verify whether this is a documentation/non-impacting change or a mapping gap before allowing the pipeline to skip tests.

Never assume that "no related tests found" means "no tests need to run." It may indicate incomplete metadata.

## 7. Combining Multiple Filters

A run may combine name, tag, package, suite, and changes. Define combination rules clearly to avoid accidentally narrowing scope too far.

Examples of expressing selectors:

| Purpose | Selection Rule |
|---|---|
| Run a specific test | Exact class and method |
| Run system-wide smoke | `smoke` tag across designated packages |
| Run orders regression | `orders` package and `regression` tag |
| Run tests impacted by changes | Tests from mapping/dependency graph, plus `critical` tests |
| Run fast tests on pull request | Change-related tests, plus `smoke`, excluding `slow` if policy allows |
| Run release | Release suite and mandatory tests, independent of diff scope |

Distinguish union (`OR`) from intersection (`AND`). For instance:

- **smoke OR critical:** selects tests having at least one of the two tags.
- **regression AND NOT slow:** selects regression tests while excluding slow tests.
- **changed-tests OR critical:** selects impacted tests or critical tests.
- **orders-package AND api-tag:** selects API tests in the orders domain.

When using multiple filters, record the final expression and the discovered result list. Do not store only individual flags, because how the runner combines them can change the outcome.

## 8. Run Selection Configuration Workflow

A test selection workflow can follow these steps:

### Step 1: Define the Objective

Clarify whether this is a local run, pull request, nightly, regression, or release run. Define the quality question the run must answer and stopping criteria.

### Step 2: Choose the Primary Method

Choose by name to run a known test; tag or suite to group by purpose; change-based selection for diff-driven feedback. Do not mix overlapping mechanisms without clarifying each mechanism's role.

### Step 3: Define Mandatory Scope

Add `critical`, `smoke`, `security`, or policy-mandated tests that must run regardless of where changes occurred. These rules should be centrally managed and auditable.

### Step 4: Compute and Verify the List

Perform test discovery or dry-run/list-tests mode. Confirm test count, selected tests, excluded tests, and reasons. Check for empty lists or unusual shifts compared to the previous run.

### Step 5: Verify Execution Conditions

Confirm environment, accounts, permissions, data, runners, and dependencies. The right selector on the wrong environment still yields untrustworthy results.

### Step 6: Execute and Collect Results

Record selector, configuration, commit, test list, duration, status of each test, and evidence. Retain retry history and distinguish `FAIL` from `BLOCKED` or `NOT RUN`.

### Step 7: Evaluate Unexecuted Scope

Clearly note unselected tests, skipped tests, undiscovered tests, and remaining risk scope. If coverage is insufficient, expand the suite or request a regression run.

## 9. Test Selection Policies in CI/CD

Test selection policies typically vary by pipeline stage:

| Stage | Suggested Scope | Goal |
|---|---|---|
| Local development | Directly related test methods/classes | Fast feedback while editing code |
| Pre-commit | Unit tests and quick checks | Catch basic defects before committing |
| Pull request | Impacted tests, smoke, critical, and tests per changed module | Provide fast signal for code review |
| Main branch | Broader regression, integration, and risk-based tests | Verify merged changes |
| Nightly | Full regression or extended test set | Catch cumulative bugs and long-term dependencies |
| Release candidate | Release suite, mandatory tests, and regression checks | Provide evidence for release decisions |

This is a reference tiering. Teams must adjust based on runtime, criticality, and infrastructure capacity. Critical tests or regulatory/policy requirements may need to run at multiple stages even when related files did not change.

For example, Gradle configuration can select tests by name on the command line:

~~~bash
./gradlew test --tests "com.acme.orders.OrderApiTest"
~~~

With JUnit Platform, tag configuration can be managed in the build script:

~~~groovy
tasks.test {
    useJUnitPlatform {
        includeTags("smoke")
    }
}
~~~

Note that tag configuration applies to the corresponding test task. If a project has multiple tasks or multiple test suites, confirm each task has its own expected selector and scope. Do not let a developer's local setting accidentally become the default CI configuration.

## 10. Recording Configuration for Reproducibility and Traceability

Each run should save enough data for someone else to know the exact list of selected tests and how that list was produced.

Fields to store:

| Field | Meaning |
|---|---|
| Run ID | Identifier for the run |
| Commit and base commit | Current version and baseline for change-based selection |
| Selector | Name, package, tag expression, suite, or diff rule |
| Test list | List of discovered and executed tests |
| Excluded/skipped list | Excluded or unrun tests and reasons |
| Mapping version | Version of file-to-test rules or dependency graph |
| Runner/framework | Versions of discovery and execution tools |
| Environment | Environment, configuration, and data |
| Execution policy | Workers, shards, timeouts, retries, and stop conditions |
| Evidence | Discovery report, logs, results, and artifacts |

The executed test list should be stored as a pipeline artifact or metadata. When selectors or mappings change, two lists can be compared to identify which tests were added, dropped, or had their selection reason altered.

For change-based selection, record both base commit and head commit. If the base commit is wrong, the diff list may omit previously merged changes or select too many tests.

## 11. Evaluating Selection Mechanism Quality

Do not measure runtime alone. Test selection mechanisms must be evaluated on defect-finding capability and avoiding missed relevant tests.

Metrics to track:

- **Selection size:** number of selected tests relative to total runnable tests.
- **Execution duration:** runtime of the selected list.
- **Discovery completeness:** expected number of discovered tests versus what the runner actually detected.
- **Mapping coverage:** percentage of files or components with test mapping rules.
- **Missed impact:** cases where defects are found later by tests omitted from selective runs.
- **Fallback rate:** frequency with which selectors must widen due to unrecognized changes.
- **Selection stability:** how much the test list fluctuates for equivalent diffs or metadata.

A fast test selection mechanism that frequently misses defects is not optimal. When a bug is found in nightly or release that pull request selection failed to test, analyze why mappings, dependency graphs, or tags missed the change.

Periodically compare test impact analysis results against full regression. You can run both selection methods in parallel on selected pull requests or run the full suite on a schedule to measure miss rates. Comparison results help refine mappings and fallback policies.

## 12. Common Mistakes in Test Selection

| Mistake | Consequence | Prevention |
|---|---|---|
| Misspelled or unmanaged tags | Tests dropped from suites | Declare allowed tag lists and validate metadata |
| Overly broad selector | Slow pipelines and hard-to-isolate failures | Use clear selectors and inspect discovery lists |
| Overly narrow selector | Relevant tests omitted | Add dependencies and critical tests |
| Relying solely on changed file names | Fails to detect cross-module impact | Use mappings, dependency graphs, and coverage |
| Ignoring config/schema files | Misses tests affected by infra or contract changes | Map cross-cutting files to broad suites |
| Omitting base commit | Diff is not reproducible | Store base/head SHAs and comparison rules |
| Not checking test discovery | Pipeline passes even when zero tests ran | Block unexpectedly empty lists and save the test list |
| Indefinite quarantine | Important tests disappear from CI signals | Assign owners, deadlines, and track separately |
| Retries hiding initial FAILs | Results lose honesty | Store every attempt and final status with explanation |
| Running only selective tests before release | Misses defects outside diff scope | Run release suite or full regression per criteria |

A special case is changes modifying only test code. Those changes still need verification: are new tests discovered, does the selector pick them up, do assertions truly verify behavior, and do fixtures affect other tests? Never assume changes inside test directories need no testing.

## 13. Example: Selecting Tests for a Pull Request

Suppose a pull request modifies three areas:

~~~text
src/main/java/com/acme/orders/pricing/OrderPricingService.java
src/main/java/com/acme/orders/api/OrderController.java
src/main/resources/db/migration/V18__order_discount.sql
~~~

Mapping rules indicate:

- `OrderPricingService` relates to pricing unit tests, order creation API tests, and discount calculation regression tests.
- `OrderController` relates to order creation, retrieval, and update API tests.
- Migration relates to database integration tests and flows using the order schema.
- `critical` tests for the ordering flow always run on pull requests.

The selection list can be compiled as:

| Group | Reason | Scope |
|---|---|---|
| Unit pricing | Direct change to pricing service | `OrderPricingService` tests |
| Order API | Change to controller | Order create, read, and update tests |
| Database integration | Migration change | Related schema and query tests |
| Critical order flow | Mandatory policy | Key ordering flow tests |
| Smoke | Fast feedback policy | Representative tests of main flows |

After merging and deduplicating the lists, the runner executes discovery. If no database integration tests are discovered despite the migration change, the pipeline must report a mapping error or trigger a fallback. Do not silently proceed with only unit and API tests and conclude coverage is complete.

When tests execute, reports should show which file, mapping, or mandatory policy caused each test to be selected. If a test FAILS, investigators can review why it was in scope and open the corresponding evidence.

## 14. Pre-Run Checklist

~~~markdown
# Run selection checklist

## Run Information
- Run ID:
- Purpose: local / pull request / nightly / release
- Current commit:
- Base commit:
- Runner and version:

## Selector
- [ ] Selection by name, tag, suite, package, or changes is defined
- [ ] Tag expression or pattern has been verified
- [ ] Suite has clear objective and scope
- [ ] Critical and mandatory tests are included
- [ ] File-to-test rules or dependency graph are at the right version

## Discovery
- [ ] Discovered test list is saved
- [ ] Test count is within expected thresholds
- [ ] No tests are omitted or unintentionally duplicated
- [ ] Unrecognized files are handled per fallback rules
- [ ] Excluded or quarantined tests have reasons and owners

## Execution and Reporting
- [ ] Environment, accounts, permissions, and data are ready
- [ ] Timeouts, workers, shards, and retries are explicitly configured
- [ ] Executed test list is stored with Run ID
- [ ] Attempt history is preserved
- [ ] FAIL, BLOCKED, NOT RUN, and SKIPPED are distinguished
- [ ] Unverified scope is explicitly stated
~~~

The checklist should be tailored to the framework and pipeline type. The objective is ensuring runs are reproducible and readers understand the scope actually verified.

## 15. Long-Term Operational Principles

Selecting tests by name suits local work and targeted investigation. Tags classify tests by stable attributes. Suites or groups reflect execution purpose. Change-based selection speeds up feedback, provided mappings, dependencies, and fallbacks are maintained.

A sustainable operational policy typically combines these approaches: use test impact to select related areas, include `critical` and `smoke` tests as mandated, run broader regression on the main branch or on schedule, and run the release suite before release decisions. Each run stores selectors, test lists, commits, mapping versions, and discovery results so it can be explained and reproduced.

The control chain to preserve is: **run objective → selectors and rules → discovered test list → execution list → results and evidence → assessment of unverified scope**. When this chain is clear, teams can accelerate feedback while maintaining traceability and risk control.
