# Tags, Categories, and Metadata for Test Selection

A testing system may contain hundreds or thousands of test cases. Each run typically needs only a subset suited to the change, risk, available time, and current environment. If the team must locate tests by reading file names or remembering individual tests manually, selection becomes slow, error-prone, and hard to reproduce. Tags, categories, and metadata describe tests under a consistent convention so they can be searched, filtered, assembled into run sets, and explained when justifying why a test was selected.

In test operations, this organization supports running smoke tests after deployment, selecting regression by affected component, prioritizing high-risk tests before release, and separating tests requiring special environments. Metadata also tracks duration, stability, ownership, and requirement links. The system's value lies not in tag count, but in each attribute having a clear meaning and being maintained accurately enough to guide execution decisions.

## 1. Distinguishing Tags, Categories, and Metadata

Three concepts are often used together but serve different purposes.

| Concept | Meaning | Example | Usage |
|---|---|---|---|
| Tag | Short label attached to a test to identify a trait or purpose. | `smoke`, `payments`, `api`, `critical` | Quickly filter tests sharing a trait; a test may have multiple tags. |
| Category | Structured classification group with a managed set of values. | Test level: `unit`, `integration`, `system`; test type: `functional`, `security` | Organize stable catalogs, build reports, and enforce valid choices. |
| Metadata | Set of attributes describing a test, such as strings, numbers, booleans, lists, or links. | `owner: payments-team`, `duration_seconds: 18`, `environment: qa` | Support multi-condition filtering, scheduling, assignment, analysis, and traceability. |

For example, `smoke` can be a tag indicating a test belongs to the fast post-deployment check. `integration` is a value in the `test_level` category. `duration_seconds: 18` is numeric metadata used to estimate runtime. Turning everything into tags makes it hard to distinguish a classification label from a value meant for comparison or calculation.

Categories usually have a controlled vocabulary. Tags can be more flexible but still need naming conventions and a maintainer. Metadata should have a schema defining data types, meanings, required values, and update sources.

## 2. Principles for Designing a Taxonomy

A taxonomy is the shared classification system for a test suite. A good taxonomy lets new team members understand labels, tools filter accurately, and teams adjust structure without rewriting masses of fragile queries.

### 2.1. Start from Test Selection Questions

Before creating tags or categories, determine which questions the team needs to answer when assembling a test run:

- Which tests must run quickly after every deployment?
- Which tests verify a specific component or business flow?
- Which tests need to run when an API, schema, or library changes?
- Which tests carry high risk or are mandatory before release?
- Which tests require special devices, data, permissions, or environments?
- Which tests are quarantined due to flakiness or unstable dependencies?
- Which tests can run in parallel and which must run sequentially?

Each new attribute should support at least one concrete decision or report. If you cannot identify who will use the attribute and what for, do not add it to the taxonomy yet.

### 2.2. Separate Classification Dimensions

Do not collapse multiple meanings into one tag. Define independent dimensions, for example:

| Dimension | Example values | Question answered |
|---|---|---|
| Test level | `unit`, `component`, `integration`, `system`, `e2e` | At what level does the test verify? |
| Test type | `functional`, `regression`, `performance`, `security`, `accessibility` | Which quality characteristic is tested? |
| Scope/component | `payments`, `identity`, `catalog`, `checkout` | Which component or business domain is affected? |
| Execution intent | `smoke`, `sanity`, `release-gate`, `nightly` | What execution purpose or timing does the test serve? |
| Risk/priority | `critical`, `high`, `medium`, `low` | How important is it for selection and result handling? |
| Environment/capability | `qa`, `staging`, `browser`, `mobile-device`, `external-sandbox` | What execution conditions does the test need? |
| Stability/lifecycle | `stable`, `quarantined`, `deprecated`, `manual-review` | What operational state is the test currently in? |

A test can simultaneously be an integration test, belong to the payments domain, carry high risk, and sit in the smoke suite. These characteristics should be represented in separate fields so they can be combined independently.

### 2.3. Use a Controlled Value Dictionary

For enum-style categories and metadata, maintain a list of accepted values. For instance, pick one consistent spelling such as `integration`; do not let the same meaning appear as `integration`, `integrate`, `int-test`, and `IT`.

Conventions should specify:

- Lowercase, separators, and singular/plural form.
- Official business domain names and component names.
- Meaning of each value, such as how `smoke` differs from `sanity` in criteria.
- Which values can co-occur and which are mutually exclusive.
- Dictionary owner, and the process for proposing, approving, and deprecating values.
- How old labels are replaced and transition timelines.

Avoid creating tags after individual names, sprints, run dates, or temporary branch names. Frequently changing information should live in execution-run metadata or the test run management system, not permanently on the test case.

### 2.4. Use Clear and Consistent Naming

If using namespaces, apply the same rule everywhere, such as `component:payments`, `level:integration`, `type:regression`. Another system may use separate fields instead of namespaces; what matters is that users do not mistake `payments` for a test type or execution intent.

Tag names should be short, express a single meaning, and avoid duplicating information already present in another field. Do not use vague tags like `important`, `misc`, `new`, `old`, `test1`, or `fix-later` without clear definitions and lifecycles.

## 3. Building Categories and Test Group Structure

Categories organize tests into stable groups. You can use one primary category and multiple secondary classification dimensions, but avoid creating overly deep hierarchies that tie selection to file locations.

### 3.1. Categories by Test Level

A common set of values:

- `unit`: verifies a small unit of logic with isolated dependencies.
- `component`: verifies a component within its defined boundary.
- `integration`: verifies interactions between two or more components/services.
- `system`: verifies the behavior of the complete system in the target environment.
- `e2e`: verifies an end-to-end flow across components experienced by users or integrated systems.

Names and boundaries must follow project conventions. Do not classify a test as `unit` simply because it runs fast or uses a unit test framework; examine whether dependencies are isolated and which boundary is verified.

### 3.2. Categories by Test Type

Test type describes the verification objective, such as functional, regression, performance, security, compatibility, accessibility, or reliability. A test may serve multiple objectives if its design genuinely verifies multiple traits, though tests should be split when objectives require different conditions, thresholds, or reporting formats.

`Regression` usually describes the execution purpose of detecting unintended side effects after changes. It is not necessarily a separate level: unit, integration, or e2e tests can all be selected into regression.

### 3.3. Grouping by Business Domain and Component

Business domain answers which capability the test relates to, such as `payments`, `identity`, `inventory`, or `checkout`. Component answers which service, module, API, or package the test exercises. These two dimensions may overlap in small projects, but should be separated when one domain spans multiple services or one service serves multiple domains.

The component list must stay synchronized with the architecture and managed service catalog. When renaming or splitting a service, update the taxonomy and links to affected tests rather than creating a new tag while abandoning the old label.

### 3.4. Suites as Purposeful Selections

A suite is a set of tests selected according to a clear objective and rule. Examples:

- Smoke suite: small set verifying essential flows after build or deployment.
- Sanity suite: focused check on a recent change or repaired area.
- Regression suite: test set selected to detect change impact within a defined scope.
- Release suite: set meeting release criteria, usually including critical flows and required non-functional checks.
- Nightly suite: longer set running on schedule to expand coverage.

Do not equate a suite with a fixed folder. Suites can be defined via tag/category/metadata queries so they always reflect the current state of the test suite. If a fixed snapshot is needed for a release, save both the query and the list of test IDs selected at snapshot time.

## 4. Designing Metadata for Test Cases

Metadata is the data contract between test authors, the test management system, and pipelines. Each field should have a name, type, meaning, ownership source, validation rules, and usage pattern.

### 4.1. Identification and Traceability Fields

| Field | Suggested type | Purpose |
|---|---|---|
| `test_id` | string | Stable identifier of the test case. |
| `title` | string | Short description of the verified behavior. |
| `requirement_ids` | list[string] | Links to requirements or acceptance criteria. |
| `component` | enum/string | Related component or service. |
| `owner` | string | Team responsible for maintaining the test. |
| `source_path` | string | File path or identifier in the test management tool. |

Test IDs should not depend on line numbers or ordering within a file. When renaming a test or moving a file, keep the stable identifier if supported by tooling so result history and defect links are not broken.

### 4.2. Classification and Priority Fields

| Field | Suggested type | Example |
|---|---|---|
| `test_level` | enum | `unit`, `integration`, `e2e` |
| `test_type` | list[enum] | `functional`, `regression` |
| `tags` | list[string] | `smoke`, `payments`, `critical` |
| `risk` | enum | `critical`, `high`, `medium`, `low` |
| `priority` | integer or enum | `1` or `P1` |
| `execution_intent` | list[enum] | `smoke`, `release-gate`, `nightly` |

Risk and priority are related but not synonymous. Risk describes the exposure level associated with the feature or potential defect; priority expresses the handling or execution order decided by the team. Define clear scales so metadata authors do not rate arbitrarily by intuition.

### 4.3. Execution Fields

| Field | Suggested type | Purpose |
|---|---|---|
| `estimated_duration_seconds` | number | Estimated duration for suite scheduling. |
| `execution_mode` | enum | `automated`, `manual`, `hybrid`. |
| `required_environment` | list[enum/string] | Required environment or platform. |
| `required_capabilities` | list[string] | Browser, device, permission, or special service. |
| `external_dependencies` | list[string] | External services or sandboxes the test needs. |
| `parallel_safe` | boolean | Whether the test can run in parallel without resource/data contention. |
| `data_profile` | string | Data set or data preparation approach required. |

Duration should be updated from recent execution data, while optionally storing both estimates and observed durations. Do not treat old durations as fixed guarantees if a test depends on load, environment, or external services.

### 4.4. Quality and Lifecycle Fields

| Field | Suggested type | Purpose |
|---|---|---|
| `stability` | enum | `stable`, `watch`, `quarantined`. |
| `last_reviewed_at` | date | Date when metadata or test was last reviewed. |
| `lifecycle` | enum | `active`, `deprecated`, `retired`. |
| `quarantine_reason` | string | Reason and tracking issue when the test is quarantined. |
| `review_due_at` | date | Next review deadline if enforced by the project. |

Do not permanently mark a test `flaky` from a single unstable failure. Flaky status should be based on multi-run history and evidence. When quarantining a test, record the reason, owner, tracking issue, and conditions for restoring it to the main suite.

### 4.5. Choosing Required vs. Optional Fields

Not every test needs every metadata field. Define minimal fields by purpose:

- Tests automatically selected by pipelines need identifiers, lifecycle status, required categories/selectors, and environment conditions.
- Release-gate tests need requirement links, risk/priority, owner, and outcome criteria.
- Tests needing devices or external services must declare capabilities/dependencies.
- Manual tests need execution instructions, data, and evidence to collect.

Missing, wrongly typed, or stale metadata can cause incorrect test selection. Use schema validation to reject invalid values and report missing required fields.

## 5. Test Selection Rules Using Tags and Metadata

Selection queries need to clearly describe combination logic. A query typically includes inclusion and exclusion rules, AND/OR combinations, and optional constraints on environment, duration, or capability.

### 5.1. Inclusion and Exclusion

For example, the smoke set takes only tests tagged `smoke` and excludes quarantined tests:

```text
include: tag = smoke
exclude: stability = quarantined
```

Exclusion rules should be explicit and report the count of excluded tests. If a pipeline skips quarantined tests without displaying counts and reasons, the team may mistakenly assume full suite coverage.

### 5.2. Combining AND and OR

Suppose you need integration tests belonging to payments or checkout:

```text
test_level = integration
AND (component = payments OR component = checkout)
AND lifecycle = active
```

AND narrows results because all conditions must hold. OR expands results because only one branch needs to match. Use parentheses to clarify precedence and avoid discrepancies between test management tools and pipelines.

### 5.3. Queries by Execution Objective

| Objective | Illustrative selection condition | Usage |
|---|---|---|
| Pull request | `execution_intent = smoke`, `stability = stable` | Fast feedback for new changes. |
| Post-deployment | `execution_intent = smoke`, matching environment | Confirm essential flows work. |
| Component regression | `component IN changed_components` and `lifecycle = active` | Select tests near impacted areas. |
| Nightly | `lifecycle = active`, across multiple levels/types | Expand coverage on schedule. |
| Release gate | `risk IN (critical, high)` plus mandatory requirements | Focus on high-impact risks. |
| Device testing | `required_capabilities` contains matching device | Route tests to runners with matching capabilities. |

These rules are illustrative. Projects must adapt them to their test strategy, runner capacity, and approved entry/exit criteria.

### 5.4. Avoid Selecting Based on a Single Tag

Selecting every test tagged `regression` can produce a suite that is too large or unfit for the runtime budget. Combine change scope, risk, component, level, stability, and environmental conditions. For changes with wide dependencies, expand the test set using a dependency graph or list of affected services.

Do not exclude all slow tests from the release gate solely because of duration. Certain performance or security tests may be mandatory before release. Inclusion/exclusion decisions must rest on objectives and risk criteria, not speed alone.

## 6. Applying Across Testing Frameworks and CI/CD

Annotation names and filtering syntax differ across frameworks. Choose a representation fitting the tools in use and map them back to the organization's shared taxonomy.

### 6.1. Example with pytest

Declare markers in `pytest.ini` to prevent arbitrary markers and let tooling validate names:

```ini
[pytest]
markers =
    smoke: essential checks after deployment
    payments: tests related to payment flows
    checkout: tests related to checkout flows
    integration: tests across component boundaries
    critical: tests for high-impact behavior
    stable: tests with stable execution history
    quarantine: temporarily excluded pending investigation
```

Attach markers to a test:

```python
import pytest

@pytest.mark.smoke
@pytest.mark.payments
@pytest.mark.integration
@pytest.mark.critical
def test_successful_payment_creates_one_order():
    ...
```

Select tests using marker expressions:

```bash
# Stable smoke tests, excluding quarantined tests
pytest -m "smoke and not quarantine"

# Integration tests for payments or checkout
pytest -m "integration and (payments or checkout)"
```

If typed metadata such as duration, owner, or required capability is needed, manage it in fixtures, parameterized markers, or a test management system under a standardized schema. Do not cram free-form values into markers if pipelines need to compare or compute with them.

### 6.2. Example with JUnit 5

JUnit 5 uses `@Tag` to classify tests. Suites can select tags via the JUnit Platform Suite Engine:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

class PaymentTest {
    @Test
    @Tag("smoke")
    @Tag("payments")
    @Tag("integration")
    void successfulPaymentCreatesOneOrder() {
        // Test implementation
    }
}
```

A suite selecting the smoke group:

```java
import org.junit.platform.suite.api.IncludeTags;
import org.junit.platform.suite.api.SelectPackages;
import org.junit.platform.suite.api.Suite;

@Suite
@SelectPackages("com.example.tests")
@IncludeTags("smoke")
class SmokeSuite {
}
```

When using Maven Surefire, Gradle, or the JUnit Platform Launcher, configure include/exclude tags according to the project's plugin/launcher version. Verify that the actual suite query in CI matches the published taxonomy rules.

### 6.3. Example with Cucumber

Cucumber allows tagging features, rules, or scenarios and selecting via tag expressions:

```gherkin
@payments @integration
Feature: Payment callback

  @smoke @critical
  Scenario: Successful callback creates one order
    Given a pending payment exists
    When the provider sends a successful callback
    Then exactly one paid order is recorded
```

Example selection expressions:

```text
@smoke and not @quarantine
@integration and (@payments or @checkout)
```

Tags attached at the feature level may be inherited by scenarios depending on the framework and structure. Verify the tool's inheritance rules to avoid inadvertently applying a broad tag to inappropriate tests.

### 6.4. Standardizing Across Multiple Frameworks

An organization may use pytest for APIs, JUnit for services, and Cucumber for UI. There is no need to force every framework to use identical syntax, but they should map to the same concepts:

| Shared taxonomy | pytest | JUnit 5 | Cucumber |
|---|---|---|---|
| Execution intent `smoke` | marker `smoke` | `@Tag("smoke")` | `@smoke` |
| Component `payments` | marker `payments` | `@Tag("payments")` | `@payments` |
| Test level `integration` | marker `integration` | `@Tag("integration")` | `@integration` |
| Stability `quarantined` | marker `quarantine` | project convention tag | `@quarantine` |

Framework-specific names may differ, but mapping documentation must specify meaning, selection rules, and synchronization policies. If mappings are unclear, aggregated dashboards may miscount or compare dissimilar test groups.

## 7. Example: Building a Test Set for a Payment Change

Suppose a pull request modifies payment gateway callback handling. The test suite contains tests for payments, checkout, and orders. The team wants fast runs on pull requests, expanded regression nightly, and a mandatory set before release.

Sample tests and metadata:

| Test ID | Level | Component | Intent | Risk | Stability | Duration |
|---|---|---|---|---|---|---:|
| `PAY-021` Successful callback creates order | integration | payments | smoke, regression | critical | stable | 12 seconds |
| `PAY-022` Duplicate callback creates no duplicate order | integration | payments | regression, release-gate | critical | stable | 18 seconds |
| `PAY-023` Failed callback does not mark order paid | integration | payments | regression | high | stable | 15 seconds |
| `ORD-044` Checkout displays payment status | e2e | checkout | smoke, regression | high | stable | 45 seconds |
| `PAY-031` Handle callback on sandbox timeout | system | payments | regression | high | quarantined | 60 seconds |

Operational rules could be:

1. Pull requests run `smoke AND stable`, scoped to changed components and test types whose environments are available.
2. Nightly runs all `active` tests, including regression and system tests; quarantined tests can still run in a separate investigation job for tracking.
3. Release gate runs all mandatory tests with `critical` risk or marked `release-gate`, once environmental conditions are satisfied.
4. When callbacks change, dependency analysis also selects related checkout and order tests, even if they do not carry the `payments` tag.

Quarantined test `PAY-031` should not disappear from reports. The investigation job should keep collecting history, owner, and tracking issues. Once the flakiness root cause is fixed, the team re-verifies, removes quarantine status, and restores the test to the appropriate suites.

## 8. Governing Metadata and Taxonomy Quality

A taxonomy degrades if anyone can invent new labels without checking meaning or if metadata is not updated when tests change.

### 8.1. Process for Adding or Modifying Tags/Categories

A lightweight process may include:

1. The proposer states the selection or reporting need addressed by the new value.
2. Check the current dictionary for equivalent values or alternative names already in use.
3. Define meaning, type, scope, examples, and combination rules.
4. Assign an owner and where it applies in frameworks/pipelines.
5. Update mappings, suite queries, documentation, and related validators.
6. Migrate old labels, monitor results, and remove aliases after an agreed transition period.

Changes affecting release gates or CI require review by testing and pipeline leads before broad adoption.

### 8.2. Automated Metadata Checks

Checks can run in CI or a test suite lint step:

- Are tags/categories within the allowed dictionary?
- Do tests include all required fields for their level/type?
- Do values match expected types and valid domains?
- Do active tests have an owner and required requirement links?
- Do quarantined tests have a reason, tracking issue, and review date?
- Are any deprecated/retired tests still selected into release suites?
- Does any suite query return unexpectedly empty results or sudden jumps/drops in test count?

Validators should emit actionable messages including the test ID, offending field, and accepted values. Avoid reporting merely "invalid metadata" that forces authors to guess.

### 8.3. Monitoring Taxonomy Coverage and Health

Useful metrics include:

- Percentage of active tests with an owner, requirement link, and required metadata.
- Number of unused tags, synonymous tags, or single-use tags lacking justification.
- Number of tests belonging to no suite or pulled into too many conflicting suites.
- Number of quarantined tests, quarantine age, and overdue issues.
- Rate of suites showing abnormal test count shifts between runs.
- Actual suite duration and percentage of tests exceeding estimated duration thresholds.

Do not game metrics by bulk-tagging or deleting tests from suites. Metrics are signals to review selection quality and suitability.

### 8.4. Avoiding Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Too many synonymous tags | Inconsistent queries, hard to aggregate. | Consolidate into a standard dictionary and migrate aliases. |
| Tags carrying multiple meanings | Cannot combine independent dimensions. | Split into component, level, type, intent, or risk. |
| Using tags for per-run volatile data | Test metadata goes stale and corrupts history. | Store in execution records or test runs. |
| No owner | Tags and metadata go unmaintained. | Assign owners by domain or suite. |
| Indefinite quarantine | Important tests vanish from gates with nobody fixing them. | Require issue, reason, and review schedule. |
| Suites based solely on folder names | Moving files alters selection unintentionally. | Use IDs and controlled queries. |
| Not saving selected test lists | Historical runs cannot be reproduced as taxonomy evolves. | Store selector, taxonomy version, and test ID snapshot per run. |

## 9. Metadata and Suite Definition Templates

The following YAML example illustrates one way to store metadata and selectors. This is a reference structure; adapt it to the schema of your project's test management system.

```yaml
test:
  id: "PAY-021"
  title: "Successful callback creates exactly one order"
  requirement_ids:
    - "REQ-PAY-014"
  owner: "payments-team"
  component: "payments"
  test_level: "integration"
  test_type:
    - "functional"
    - "regression"
  tags:
    - "smoke"
    - "critical"
  risk: "critical"
  priority: "P1"
  execution_intent:
    - "smoke"
    - "release-gate"
  execution:
    mode: "automated"
    estimated_duration_seconds: 12
    required_environment:
      - "qa"
    required_capabilities:
      - "payment-sandbox"
    external_dependencies:
      - "payment-provider-sandbox"
    parallel_safe: false
  quality:
    lifecycle: "active"
    stability: "stable"
    last_reviewed_at: "2026-11-20"
```

Example selector-based suite definition:

```yaml
suites:
  pull_request_smoke:
    include:
      execution_intent: ["smoke"]
      lifecycle: ["active"]
      stability: ["stable"]
    exclude:
      stability: ["quarantined"]
    environment: "qa"

  release_gate:
    include_any:
      risk: ["critical"]
      execution_intent: ["release-gate"]
    include_all:
      lifecycle: ["active"]
    environment: "staging"
```

In this example, `include_any` means a test satisfies at least one condition in the group; `include_all` requires all conditions to hold. The actual system must precisely define logic, precedence order, and handling of missing values. Never rely on implicit interpretation by a YAML parser or pipeline script.

## 10. Pre-CI/CD Taxonomy Checklist

Before using tags, categories, and metadata for automated test selection, confirm:

- [ ] Each classification dimension has a clear purpose and definition.
- [ ] Tags/categories have naming conventions and a managed value dictionary.
- [ ] Metadata has a schema, data types, required fields, and an owner.
- [ ] Test IDs are stable and linked to required requirements/components.
- [ ] AND/OR, include/exclude, and missing-value rules are clearly defined.
- [ ] Smoke, regression, nightly, and release suites have distinct objectives, scopes, and criteria.
- [ ] Tests requiring special environments, devices, or dependencies declare capabilities.
- [ ] Quarantined tests have a reason, issue, owner, and review schedule.
- [ ] CI has validators to detect invalid tags, missing metadata, and abnormal selectors.
- [ ] Pipelines store the selector, taxonomy version, and actual list of selected test IDs.
- [ ] Taxonomy changes follow a review, migration, and owner-notification process.
- [ ] Reports display selected tests, excluded tests, and exclusion reasons.

## 11. Preserving Reproducibility as the Taxonomy Changes

Tags and metadata can change over time. A test tagged `smoke` today might be moved out of the smoke suite next week due to runtime or risk changes. Therefore, storing only current tags is insufficient to explain a historical run.

Each test run should record:

- Version or revision of the taxonomy/schema.
- Full selector used, including include and exclude conditions.
- Actual list of selected test IDs and reasons for excluding related tests.
- Revision of test code, build, and environment configuration.
- Timestamp, results, evidence, and defects linked to each test.

When changing tags or metadata, assess impact on referencing suites. Dry-run selectors against the current test set, compare test counts and lists before and after, and review significant differences. For release gates, save a snapshot of the approved test list so subsequent taxonomy edits do not silently alter run scope.

A well-managed system of tags, categories, and metadata helps teams select the right tests for each change, control runtime, and retain traceable evidence. It also provides the foundation for maintaining test suites in CI/CD: new tests are classified immediately when added, outdated tests are reviewed deliberately, and every execution can explain why a test was included in or excluded from the run.
