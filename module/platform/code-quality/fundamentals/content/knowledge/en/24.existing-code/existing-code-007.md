# Introducing Automated Checks into Manageable Scopes

A Java system that has existed for many years may have thousands of static analysis warnings, very slow tests, circular module dependencies, and some areas with no tests at all. Turning on all strict quality gates at once can turn CI red across the board. Ignoring all legacy warnings lets new defects continue entering the codebase. The team needs an **incremental, clearly scoped, and measurable** rollout approach.

Bringing automated checks into existing code is not about enabling as many tools as possible at once. It is the process of choosing the **right boundaries**, setting appropriate protection levels, addressing legacy debt on a roadmap, and expanding once the team has sufficient operational evidence. In the **Existing Code** chapter of **CODE_QUALITY_FUNDAMENTALS**, this lesson focuses on introducing checks into manageable scopes. The topic serves the module goal: understanding the properties that determine whether source code is **reliable, understandable, and easy to change**.

## Learning Objectives

After this lesson, you will be able to:

1. Survey an existing codebase and select the first scope for automating checks.
2. Distinguish the legacy debt baseline from the quality of new or recently changed code.
3. Apply checks by layer: file, package, module, pull request, and full repository.
4. Add characterization and regression tests before tightening gates in high-risk areas.
5. Integrate formatters, compilers, static analysis, tests, coverage, and dependency checks on a phased roadmap.
6. Manage false positives, suppressions, flaky tests, and CI duration without losing signal.
7. Measure effectiveness and expand scope based on evidence rather than imposing a single context-free threshold.

## 1. Why Roll Out by Scope?

In a greenfield project, the team can set up formatters, compiler warnings, unit tests, and static analysis from day one. In a running system, the codebase has typically accumulated:

- Classes with no tests or only integration-level tests.
- Multiple coding conventions due to history and different contributing teams.
- Old dependencies, build plugins, or CI configurations that are hard to upgrade.
- Pre-existing warnings containing both real issues and false positives.
- Modules with differing risk levels: money handling, authorization, internal reporting, or generated code.
- Slow, flaky tests or tests requiring external environments.

An overly broad policy change can surface hundreds of errors unrelated to the current pull request. The team wastes time cleaning up, struggles to spot new regressions, and may start disabling gates just to keep shipping.

**Scoped rollout** lets the team:

1. Start from a high-risk module or rule group.
2. Observe false positives and CI duration under real conditions.
3. Focus on preventing new issues while addressing old debt on a schedule.
4. Learn from a small scope before broadening policy.
5. Have clear criteria to know when a scope is stable enough to raise check levels.

### What Is a Manageable Scope?

A good scope has **identifiable boundaries, an owner, a check suite, and a way to evaluate outcomes**. Examples:

| Scope | Example | When Useful? |
| --- | --- | --- |
| **File/class** | A parser currently being modified. | Testing rules or tests on a single point of change. |
| **Package** | `com.example.billing.validation`. | Grouping classes with closely related responsibilities. |
| **Module** | `billing-core`. | A module with an owner and independent build/test. |
| **Pull request** | Checking only changed files/lines plus related parts. | Preventing new defects without fixing all legacy code upfront. |
| **Rule group** | Nullness, resource leaks, secret detection. | Increasing checks for one specific risk category. |
| **Pipeline stage** | Fast checks first, integration/security scans later. | Managing feedback time and CI cost. |
| **Service/repository** | A single service or the entire repository. | Expanding once practices stabilize and operational capacity exists. |

You do not necessarily have to pick the smallest scope. A single file may not suffice to verify dependencies or transactions; an independent module may be a better unit. **Boundaries must align with where checks and accountability live**, not merely where configuration is easiest to write.

## 2. Start by Surveying, Not by Setting Thresholds

Before turning on gates, understand the current state. A short survey should answer:

- Which JDK, build tool, frameworks, and test frameworks does the codebase use?
- Which modules build and test independently?
- How long do current tests take, are they flaky, and what external services do they require?
- Which analysis tools already exist, and which rules are enabled?
- In which modules do existing warnings concentrate, and what risk types are they?
- Which parts change frequently or often cause incidents?
- Who owns each module, and who is responsible for CI?

### Mapping the Scope

Illustrative example:

| Module | Rate of Change | Impact on Failure | Current Tests | Owner |
| --- | --- | --- | --- | --- |
| `billing-core` | High | Very high | Partial unit tests | Payments team |
| `customer-profile` | Medium | High | Unit + API integration | Identity team |
| `admin-reporting` | Low | Medium | Integration tests | Operations team |
| `legacy-import` | Low | High when batch runs | Few tests | Data platform team |

Do not treat this table as an objective scoring scale without data. It is a discussion tool to identify **which areas need protection first**. A rarely changed module with high impact may still need strict gates; a frequently changed internal tool may start with a different check suite.

### Inspect Change and Defect History

Useful signals:

- Files frequently changing together in a pull request.
- Areas with recurring bugs or rollbacks.
- Branches handling money, permissions, state, and invalid data.
- Tests that fail intermittently or need re-runs to go green.
- Dependencies with advisories, end-of-life status, or difficult upgrades.
- Areas understood by only a few people operationally.

These are signals for choosing scope, not automatic proof that code is buggy. For example, a frequently changed file may be a well-designed core module; examine actual costs and incidents as well.

## 3. Choose Check Layers by Risk and Feedback Speed

Not all checks need to run at the same time. You can split the pipeline into layers:

```mermaid
flowchart TD
    A["Developer / local"] --> B["Format + compile + fast unit tests"]
    B --> C["Pull request"]
    C --> D["Static analysis + changed-scope checks"]
    D --> E["Unit + contract tests"]
    E --> F["Integration / migration / security checks"]
    F --> G["Nightly or scheduled full scan"]
    G --> H["Track debt and expand scope"]
```

### Fast Layer

Typically runs locally or early in CI:

- Formatting/linting.
- Compilation and type checking.
- Unit tests requiring no external services.
- Simple secret checks and low-noise static analysis rules.

The goal is fast feedback so the author can fix issues while context is fresh.

### Pull Request Layer

Runs on new changes:

- Unit tests for the module and related areas.
- Static analysis for critical rules.
- API/schema compatibility when contracts change.
- Dependency diff, license/security policy checks as required.
- Diff coverage or checks for new tests if tooling supports them.

### Full or Scheduled Layer

Some checks take time or require special environments:

- Full integration and end-to-end tests.
- Full-repository static analysis.
- Mutation testing.
- Full-graph dependency/SBOM scans.
- Migration tests from old schemas and restore tests.
- Load testing or deep security scans.

This does not mean slow checks may skip new code. For high-risk changes, running the full layer before merge or release may be required. **Layering organizes timing and scope**, not a reason to weaken protection on dangerous changes.

## 4. Establish a Baseline for Legacy Code

When enabling an analyzer for the first time, there may be thousands of findings. If all fail CI, the team struggles to distinguish new issues from old debt.

A **baseline** records finding status at a point in time for future comparison. It helps the team focus on new findings or regressions within the managed scope.

### A Baseline Does Not Exempt All Risk

A finding inside the baseline can still be:

- A critical security flaw.
- A resource leak.
- A reproducible logic bug.
- A contract violation.

A baseline merely records that the finding existed when the snapshot was taken. It is **not risk acceptance**, does not mean the issue is safe, and does not replace an owner, remediation plan, or time-bound waiver.

### Process for Creating a Baseline

1. Choose the analyzer version, rule set, and configuration to use.
2. Run the scan on a commit representing the current state.
3. Export findings with ID, rule, location, severity, and needed metadata.
4. Triage critical issues needing immediate action, false positives, and remaining debt.
5. Save the snapshot or baseline using the tool's supported mechanism.
6. Enable policy checks for new findings or scoped increases.
7. Review all baseline changes; never auto-update snapshots just to make CI green.

### Example Tracking View

```text
Baseline at commit: a1b2c3d
Scope: legacy-import
Analyzer: configured version and rule set

Existing findings:
  Critical: 0
  High: 4
  Medium: 38
  Low: 112

Pull request policy:
  New Critical/High findings: fail
  New Medium findings: review
  Existing findings: tracked with owner and remediation plan
```

The numbers are examples, not default thresholds. One team may need to block medium findings in a payment module; another module may use manual review. Severities and policies must fit the system.

### Baselines Need Governance and Expiration

An old baseline can become inaccurate when:

- Rule sets or scanner versions change.
- Code is moved or restructured.
- Findings are fixed without updating the snapshot.
- An old finding becomes severe because an endpoint is exposed publicly or data changes.

Record creation date, commit, tool, scope, and owner. Periodically review high-risk findings and debt-reduction trends; do not let the baseline become an unread archive.

## 5. Check New Code and Recently Modified Parts

A practical rollout rule is **do not let new code quality degrade**, while maintaining a roadmap to clean up old code.

### Changed-Code Gate

A gate on changed code can check:

- New findings introduced in the diff or related areas.
- New/modified tests must run and pass.
- No drop in measured coverage of changed code if required by policy.
- No new policy-violating dependencies added.
- No new secrets introduced or mandatory rules violated.

However, "changed lines" do not always equal "changed behavior." A small edit in a helper can affect many callers; a schema change can affect all consumers. Therefore, expand scope by **dependencies and impact**, not just modified files.

### Example: Changing a Shared Method

Suppose a PR modifies:

```java
public long calculateTotal(long goodsMinor, long feeMinor) {
    return goodsMinor + feeMinor;
}
```

This is a single-file change, yet it may be called by checkout, refunds, and reporting. If the gate runs only tests in the same package without running consumer tests, regressions can slip through.

A controlled approach:

1. Identify callers or modules depending on the API.
2. Run unit tests of the module owning the method.
3. Run contract/integration tests of key consumers.
4. Add checks for negative inputs and overflow if part of the contract.
5. If it is a public API, verify source/binary/behavioral compatibility.

**You do not need to run every test across the repository for every small edit**, but you must have a reliable way to determine the impact scope.

### Check by Dependency Graph

A change in a foundational module may require checking direct or indirect dependents. If the build system supports dependency-graph tasks, run:

- The modified module.
- Direct consumer modules.
- Integration/contract tests for affected boundaries.
- The full suite on a schedule or before key releases.

The accuracy of dependency scope depends on how the build declares dependencies, reflection, code generation, and runtime wiring. When impact cannot be determined reliably, widen test scope or require expert review.

## 6. Create Test Seams in Legacy Code

Old code may instantiate HTTP clients, read the system clock directly, access static singletons, or hit the DB directly inside business logic. Writing unit tests becomes hard because inputs and dependencies cannot be controlled.

A **test seam** is a point allowing a dependency to be controlled or swapped during testing, usually via constructor injection, small interfaces, function parameters, or adapters.

### Before Adding a Seam

```java
import java.time.LocalDate;

final class MembershipService {
    boolean isExpired(long memberId) {
        // Illustrative example: direct query and system clock read.
        MemberRecord member = LegacyDatabase.load(memberId);
        return LocalDate.now().isAfter(member.expiresOn());
    }
}
```

This snippet illustrates dependence on an undefined `LegacyDatabase` and system time. Tests must spin up a DB or wait for time; results are hard to reproduce.

### Creating a Seam with an Interface and Clock

```java
import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;
import java.util.Optional;

record MemberRecord(long id, LocalDate expiresOn) {}

interface MemberRepository {
    Optional<MemberRecord> findById(long memberId);
}

final class MembershipService {
    private final MemberRepository repository;
    private final Clock clock;

    MembershipService(MemberRepository repository, Clock clock) {
        this.repository = Objects.requireNonNull(repository);
        this.clock = Objects.requireNonNull(clock);
    }

    boolean isExpired(long memberId) {
        MemberRecord member = repository.findById(memberId)
                .orElseThrow(() ->
                        new IllegalArgumentException("Member not found"));
        LocalDate today = LocalDate.now(clock);
        return today.isAfter(member.expiresOn());
    }
}
```

Tests can use a fixed clock and a fake repository:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class MembershipServiceTest {
    @Test
    void expiresOnlyAfterTheStoredDate() {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-16T00:00:00Z"),
                ZoneOffset.UTC);
        MemberRepository repository = id -> Optional.of(
                new MemberRecord(id, LocalDate.of(2026, 11, 15)));
        MembershipService service =
                new MembershipService(repository, clock);

        assertTrue(service.isExpired(42L));
    }

    @Test
    void memberDoesNotExpireOnTheStoredDate() {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-16T00:00:00Z"),
                ZoneOffset.UTC);
        MemberRepository repository = id -> Optional.of(
                new MemberRecord(id, LocalDate.of(2026, 11, 16)));
        MembershipService service =
                new MembershipService(repository, clock);

        assertFalse(service.isExpired(42L));
    }
}
```

The example defines `isExpired` as "today is **after** the expiration date"; equal dates are not yet expired. If the business defines expiration at the start of the date printed on the card, change the contract and tests. **Test seams make logic easier to verify**, yet do not by themselves prove the DB adapter reads the right date, timezone, or data type; integration tests at the repository boundary are still needed.

### Do Not Create Abstractions Just to Turn Tests Green

An interface with a single implementation and no replacement boundary may be unnecessary. Create a seam when it helps:

- Separate pure logic from I/O or time.
- Control dependencies in tests.
- Define a contract between domain/application and infrastructure.
- Swap adapters without modifying business logic.

If an interface merely forwards a single call without providing testing or architectural value, it can make code harder to read.

## 7. Add Tests for Unprotected Areas

With legacy code, writing clean unit tests before editing is not always possible immediately. You can start with appropriate kinds of evidence:

| Test Type | When to Use? | Example |
| --- | --- | --- |
| **Characterization test** | Old behavior not fully understood; need to record observed behavior before refactoring. | Recording inputs/outputs of a legacy parser. |
| **Regression test** | Bug found and must be prevented from recurring. | Exact threshold value for shipping fee. |
| **Unit test** | Logic can be isolated, runs fast. | Totals, validation, state transitions. |
| **Contract test** | Need to protect protocol between provider and consumer. | API response or adapter interface. |
| **Integration test** | Behavior depends on DB, filesystem, queue, or framework. | Transaction rollback, migrations, serialization. |
| **End-to-end test** | Critical user journey needing cross-system verification. | Creating an order and receiving final status. |

### Characterization Tests Are Not Correct Specifications

Tests recording current output can freeze bugs too. Before treating them as expectations:

1. Determine whether the test merely records current state or protects an approved requirement.
2. Compare against contracts, published behavior, and real data.
3. If current state is wrong, clearly mark the temporary test and write a regression test for the right behavior.
4. Separate bug fixes from refactoring steps when needed for review clarity.

### Prioritize Tests by Risk

An old module may have hundreds of methods. There is no need to write tests for all of them at once. Start with:

- Money calculations, balances, authorization, and state transitions.
- Parsing/serializing external data.
- Retries, idempotency, timeouts, and error handling.
- Data migrations and operations that can lose data.
- Branches that frequently cause incidents or change often.

For each scope, tests must have **strong enough assertions**: do not merely check that a method throws no error, but verify outcomes, state, side effects, and rejected cases per contract.

## 8. Enable Static Analysis and Linting on a Phased Roadmap

Static analysis can catch null dereferences, resource leaks, bug patterns, security issues, or convention violations. Yet in a legacy codebase, turning on all rules immediately can overwhelm the team with findings.

### A Three-Phase Roadmap

**Phase 1 — Observe**

- Run the analyzer on the selected module.
- Save reports and classify findings.
- Identify high-precision rules and high-priority risks.
- Do not block on all old warnings yet; handle severe findings promptly per policy.

**Phase 2 — Block New Findings**

- Create a baseline for old findings after review.
- Block new findings belonging to agreed rule groups.
- Retain warnings and owners for old findings.
- Use narrow suppressions for verified false positives.

**Phase 3 — Raise Protection**

- Work down old findings by risk.
- Expand the rule set once false positives are under control.
- Block additional finding groups in new modules.
- Move full-repository scans onto a schedule or appropriate release gate.

### Select Rules by Actionability

A rule adds value when:

- Findings are meaningful and verifiable.
- The team understands how to fix them or has an owner to investigate.
- Noise is low enough that warnings are not ignored.
- The rule addresses a risk the module actually faces.

Do not enable a rule simply because a tool offers it. If a rule does not fit the framework or internal patterns, configure modeling, exclude justified scopes, or choose another tool.

### Suppressions Require Accountability

When an analyzer reports a false positive, before suppressing:

1. Read the rule and data flow.
2. Verify the contract or invariant making the warning inapplicable.
3. Check whether modifying the code lets the tool understand it cleanly.
4. If suppression is necessary, limit it to the smallest finding/line/method scope the tool supports.
5. Document the rationale and evidence; revisit when code or rules change.

Never suppress an entire file or package just to shrink warning counts. Suppression does not replace a waiver when a quality gate requires an authorized risk acceptance.

## 9. Check Dependencies and Build Configuration

Dependency checks can roll out independently from refactoring all code:

- Export the dependency tree per module.
- Record direct and transitive dependencies.
- Check advisories, licenses, and support status per policy.
- Pin or lock versions for reproducible builds where appropriate.
- Review build plugins and JDK versions because they also affect build/test reliability.

### Scope Upgrades Carefully

Do not simultaneously upgrade JDK, framework, ORM, HTTP client, and test framework without strong tests. You can:

1. Start with a dependency that has a critical patch or is end-of-life.
2. Check which modules depend on it directly or indirectly.
3. Run tests on affected modules and consumers.
4. Trial on a separate branch or single module first.
5. Document API, configuration, performance, and rollback details.

An old dependency is not automatically vulnerable; a new dependency is not automatically safe. Evaluate by version, advisories, usage paths, configuration, and supportability.

### Illustrative Gradle Example

A Gradle project can use dependency insight to understand why a version was resolved:

```shell
./gradlew :billing-core:dependencyInsight \
  --dependency example-client \
  --configuration runtimeClasspath
```

Dependency and module names are placeholders. Configurations may be `compileClasspath`, `testRuntimeClasspath`, or project-specific names. The command only explains why a version was selected; it does not fully assess security risk or compatibility.

## 10. Organize CI by Duration and Risk Level

CI enforces policies repeatably. Yet if all checks run sequentially without tiering, long feedback loops tempt developers to work around the pipeline.

### Example Stages

| Stage | Contents | When to Run? |
| --- | --- | --- |
| **Validate** | Format, compile, check build configuration. | Every PR. |
| **Fast tests** | Unit tests of changed module and direct consumers. | Every PR. |
| **Quality scan** | Static analysis, changed-code policy, secret checks. | Every PR or per policy. |
| **Contract** | API/schema compatibility and contract tests. | When corresponding boundaries change. |
| **Integration** | DB, queue, filesystem, and appropriate real/stub adapters. | By module or risk level. |
| **Full suite** | Repository-wide tests and full scans. | Scheduled or pre-release. |
| **Deep analysis** | Mutation, load, security assessment. | By risk scope, release, or schedule. |

Stages can run in parallel if CI resources allow. Do not run the exact same test suite redundantly across multiple stages without a clear purpose; nor drop critical tests merely to save time.

### A Conceptual Pipeline Example

```yaml
stages:
  - validate
  - fast-test
  - quality
  - integration
  - scheduled-full

validate:
  script:
    - ./gradlew checkstyleMain compileJava

fast-test:
  script:
    - ./gradlew :billing-core:test

quality:
  script:
    - ./gradlew :billing-core:qualityScan

integration:
  script:
    - ./gradlew :billing-core:integrationTest

scheduled-full:
  rules:
    - if: '$SCHEDULED_FULL_SCAN == "true"'
  script:
    - ./gradlew test integrationTest jacocoTestReport
```

This is **pseudoconfiguration**, not YAML for a specific CI provider. Tasks `qualityScan`, `integrationTest`, and variable `SCHEDULED_FULL_SCAN` must be defined in the project; you cannot copy this verbatim and expect it to run. Stage, rule, and variable syntax varies across GitHub Actions, GitLab CI, Jenkins, and other platforms.

### Quality Gates Need Clear Messages

When CI fails, the author needs to know:

- Which stage failed?
- Which rule/test caused the failure?
- Is this a new finding or a baseline finding?
- Is there an active waiver?
- Who owns the next step?

A generic red status like "quality failed" increases investigation time and erodes trust in gates.

## 11. Set Thresholds by Scope, Not One Number for Every Module

Coverage, warning counts, or CI duration can be helpful signals, yet thresholds must match risk and measurement method.

### Example Policy by Module

| Scope | Priority Checks | How Applied |
| --- | --- | --- |
| Billing/payment | Regression, boundary, idempotency, static security, dependencies. | Strict gate on new branches and critical contracts; review every waiver. |
| Customer profile | Validation, API compatibility, privacy, serialization. | Contract tests and schema checks on API edits. |
| Admin reporting | Query correctness, access control, export formats. | Integration tests on data and permissions. |
| Legacy import | Parser edge cases, data reconciliation, retry/resume. | Diverse test fixtures and migration checks. |

Modules can share the same tools with different rules, stages, and gate levels. This does not permit lower security standards in "less critical" modules; mandatory requirements still apply system-wide.

### Do Not Set Coverage Thresholds Without Understanding the Denominator

Before setting a threshold, determine:

- Coverage type: line, instruction, branch, or another metric.
- Production code scope and how generated code is excluded.
- Which test task produces the report.
- Current baseline and how new code is measured.
- Whether assertions verify critical behavior.

Higher coverage does not automatically prove better test quality. A test executing lines while asserting only `not null` can still miss wrong results.

### Prioritize Quality of New Changes

For modules with heavy legacy debt, you can:

- Require new tests for new logic and fixed bugs.
- Prevent branch coverage of changed areas from dropping if tooling is reliable.
- Block severe new findings.
- Plan remediation of old findings by risk.

Do not use "changed code" as an excuse to ignore a vulnerability in a shared dependency or effects radiating outside the diff. Check the **impact scope**, not just changed lines.

## 12. Handle Flaky Tests and Overly Slow Checks

A pipeline is trustworthy only when outcomes are repeatable. Flaky tests force re-runs and train authors to treat CI warnings as noise.

### Classify Causes

- Uncontrolled system clock or timezone.
- Shared test data across test cases.
- Execution order affecting outcomes.
- Thread races or unstable timeouts.
- Unreliable external services or networks.
- Resource limits or parallel execution contention.
- Tests depending on state from prior runs.

### Remediation Approach

1. Reproduce and record failure conditions.
2. Isolate data, clock, network, or dependencies where appropriate.
3. Fix the root cause instead of merely increasing timeouts.
4. If quarantining is unavoidable, limit to the exact test with owner, expiry, and replacement verification.
5. Track failure counts, retries, and test duration.
6. Return the test to the gate once stability is proven.

Never quietly remove a critical test from the pipeline because it flakes. If the sole test protecting payments or migrations is quarantined, keep an alternative verification control before releasing.

### Manage CI Duration

Useful practices:

- Run tests for affected modules and related consumers.
- Separate fast unit tests from integration tests needing services.
- Cache dependencies/build artifacts using safe keys.
- Run independent stages in parallel when resources allow.
- Avoid re-running the same tests multiple times in one pipeline without reason.
- Schedule mutation/load/deep scans or run them at appropriate release milestones.

Caching must not sacrifice correctness: cache keys must reflect JDK, build config, dependency locks, and inputs affecting artifacts. Otherwise CI can reuse stale results for new code.

## 13. Manage Scoped Exceptions and Suppressions

During rollout, you may encounter unfixable-for-now findings or false positives. Distinguish:

- **Baseline:** recording old findings to measure deltas.
- **Suppression:** marking a specific warning as investigated and inapplicable in a defined context.
- **Waiver:** an authorized person accepting an unmet gate condition within a scope and time limit.
- **Defer:** scheduling remediation of a real issue in a plan.

Every exception needs:

1. Finding/rule ID and location.
2. Smallest possible scope.
3. Rationale and evidence.
4. Remaining risk and mitigations.
5. Appropriate owner and approver.
6. Expiry or review trigger.
7. Tracking ticket/completion condition.

Do not disable a rule repository-wide because of one false positive. CI should continue surfacing exempted findings and reasons rather than hiding them from reports.

## 14. Measure Rollout Effectiveness

To know whether automation improves the system or merely complicates CI, track a balanced set of indicators:

| Metric | What It Shows | Misinterpretation to Avoid |
| --- | --- | --- |
| PR feedback time | How long authors wait for results. | Faster is not better if critical checks were dropped. |
| Flaky test rate | Check stability. | Separate test defects from infrastructure failures. |
| New findings by severity | Whether new issues are caught early. | Counts may rise due to enabling stricter rules. |
| Remaining baseline debt | Progress resolving old issues. | Do not delete findings just to shrink numbers. |
| Coverage by type and scope | Code executed by test suites. | Does not mean requirements are verified. |
| Mutation score (if measured) | Whether tests catch synthetic faults. | Depends on operators, equivalent mutants, and scope. |
| Escaped production bugs / rollbacks | Whether verification quality improved. | Many factors outside CI also affect this. |
| Expired / renewed waivers | Whether exceptions are governed. | Do not encourage rubber-stamp renewals. |
| Share of modules with owners and gates | How far automation has expanded. | Module count does not reflect gate appropriateness. |

### Example Scoped Report

```text
Scope: billing-core
Period: current quarter

Fast checks:
  Median PR feedback: 4 minutes
  Unit tests: stable

Quality:
  New critical findings: 0
  New high findings: 1 (resolved before merge)
  Existing baseline findings: 12 (down from 18)

Tests:
  Branch coverage: tracked for changed package
  Flaky integration tests: 2 under remediation

Exceptions:
  Active waivers: 1
  Expired waivers: 0

Next action:
  Add retry/idempotency integration coverage for payment adapter.
```

The numbers only illustrate reporting style. A good report states **scope, time period, measurement method, and next action**, not just a single aggregate percentage.

## 15. Roadmap to Expand from One Module to the Whole System

A plan can proceed in cycles:

### Cycle 1 — Pick a Pilot

Choose a module with a clear owner, relatively independent build, and meaningful risk. It does not have to be the largest module; the goal is learning integration and measuring outcomes.

### Cycle 2 — Build the Verification Foundation

- Run formatters/compilers.
- Run existing unit tests.
- Add tests for critical paths.
- Run analyzers in report mode.
- Record the baseline and triage findings.

### Cycle 3 — Block New Regressions

- Gate new findings with appropriate confidence/risk.
- Require tests for changed logic.
- Check contracts/dependencies when touching relevant boundaries.
- Handle suppressions and waivers by process.

### Cycle 4 — Reduce Legacy Debt

Prioritize findings impacting security, data, reliability, and frequently changing areas. Turn work into owned tickets, not just warning lists.

### Cycle 5 — Standardize and Expand

Once the pilot stabilizes:

- Share rule configurations and CI templates appropriately.
- Tailor to module specifics.
- Train owners and reviewers.
- Schedule full scans.
- Periodically review effectiveness and costs.

### Readiness Criteria for Expanding to the Next Scope

Do not rely solely on "the pipeline is green." Confirm:

1. Results are stable across multiple runs.
2. False positives are triaged and handled.
3. Owners understand how to investigate findings.
4. CI duration stays within team-acceptable bounds.
5. Gates prevent new problems without blocking reasonable changes.
6. Processes exist for waivers and old findings.
7. Data shows the rollout delivers value.

## 16. Common Mistakes

**Enabling all rules and blocking every warning on day one.** Legacy debt drowns out new findings and paralyzes action.

**Disabling all rules to keep CI green.** Gates lose meaning and new bugs go undetected.

**Treating the baseline as a permanent exemption list.** Baselines only record current state; risks still require owners and plans.

**Checking only changed files.** Small edits can impact consumers, schemas, dependencies, or cross-module behavior.

**Setting one uniform coverage threshold for all modules.** Risk levels, measurement scopes, and testability vary.

**Creating interfaces for every dependency just to test.** Unnecessary abstraction hurts readability and raises cost.

**Using characterization tests as specifications.** Tests can freeze legacy bugs; confirm contracts before treating outputs as right.

**Quarantining tests with no expiration.** A layer of protection can vanish indefinitely.

**Running the full suite after every tiny edit without checking dependencies.** Pipelines slow down and burn resources without proportional evidence.

**Using changed-code gates to ignore risks outside the diff.** Consider impact and consumers, not just edited lines.

**Measuring success by declining warning counts.** Drops can result from disabling rules, excluding files, or altering configs rather than fixing issues.

## 17. Checklist for Introducing Automated Checks into a New Scope

Before turning on gates for a module/package:

1. **Owner:** who is accountable for the code and CI results?
2. **Scope:** which modules, packages, consumers, and boundaries are affected?
3. **Risk:** which behaviors need protection first?
4. **Platform:** are JDK, build, test framework, and scanner versions deterministic?
5. **Tests:** are tests fast, stable, and backed by strong assertions?
6. **Baseline:** how are old findings recorded and triaged?
7. **Changed code:** how are new findings and propagating impacts detected?
8. **Gate policy:** which rules fail, which require review, and which run on schedule?
9. **Exceptions:** do suppressions/waivers have scope, evidence, owner, and expiry?
10. **CI duration:** do fast/slow stages fit development cadence?
11. **Observability:** do reports clearly show findings, baseline, waivers, and test failures?
12. **Expansion:** what criteria allow applying the policy to the next module?

## 18. Self-Check Questions

**Question 1.** A repository shows 2,000 old findings when static analysis is first enabled. Should all PRs be blocked until all are fixed?

*Hint:* Not necessarily. Triage severe findings, create an owned baseline, block new findings per policy, and schedule debt remediation. A baseline does not exempt severe risks.

**Question 2.** A change modifies a single line in a shared utility. Why might tests in the same file/module be insufficient?

*Hint:* The utility may be used by multiple consumers. Identify dependencies/impact and run contracts or tests for key consumers.

**Question 3.** Why can characterization tests cause a team to keep old bugs?

*Hint:* They record observed behavior without proving it meets requirements. Compare against contracts and separate current-state tests from regression tests for desired behavior.

**Question 4.** A team wants to disable the only flaky test protecting idempotency. What conditions are required before quarantining?

*Hint:* Reproduce the root cause, limit to that exact test, assign owner/expiry/ticket, maintain strong alternative verification, and define criteria for re-enabling.

**Question 5.** A module has 90% line coverage. Can you conclude it is well tested?

*Hint:* Not yet. Inspect branches/conditions, assertions, contracts, failure tests, integration, and risky paths. Coverage only indicates executed code per the measurement tool.

**Question 6.** Why does upgrading the JDK, framework, and database driver together in one large PR make risk control harder?

*Hint:* When tests break or behavior shifts, it is hard to pinpoint the cause; compatibility scope is wide and rollback is complex. Splitting steps isolates impact.

**Question 7.** When can gates expand from a pilot to another module?

*Hint:* When results are stable, owners understand findings, false positives are controlled, CI duration is acceptable, and gates block new issues without excessive noise.

## Key Takeaways

- **Introducing automated checks into existing code should proceed by scopes with owners and verifiable boundaries**, rather than enabling every gate at once.
- **Baselines manage old findings without making them safe or exempt.** Severe issues still require action per policy.
- **Changed-code gates must account for impact and dependencies**, not just directly edited lines.
- **Test seams, characterization tests, and regression tests** build evidence incrementally; distinguish legacy behavior from true contracts.
- **Static analysis, dependency checks, tests, and CI should be layered** by risk, confidence, and feedback time.
- **Suppressions and quarantines require scope, evidence, owner, and expiry.** Never let exceptions become permanent workarounds.
- **Expand based on operational evidence**, measuring detection quality, CI duration, stability, and maintenance cost.

**Question to ask when enabling a new gate:** "Which scope is being protected, what new issues will the gate prevent, how are old findings governed, who is accountable, and what evidence shows this check genuinely makes the codebase safer?"
