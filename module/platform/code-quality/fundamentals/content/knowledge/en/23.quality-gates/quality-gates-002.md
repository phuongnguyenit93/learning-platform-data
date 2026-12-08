# Selecting Checks Based on Risk Level and Feedback Speed

In the **Quality Gates** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we explore how to decide which checks to run, when to run them, and which conditions must block a change. A pipeline with many steps does not necessarily protect software better than a short one. What matters is that **each check detects meaningful risk, runs at the right time, and returns results quickly enough that the developer still remembers what they just changed**.

The module's goal is to understand the attributes that determine whether source code is **reliable, understandable, and changeable**. A quality gate supports these attributes by setting conditions before a change is merged, released, or deployed. If every PR had to wait for an hours-long end-to-end test suite, slow feedback would disrupt work. Conversely, if only a formatter and a few fast unit tests run, changes to authorization, schemas, or transactions could slip through unverified at critical boundaries.

> **Select quality gates according to the risk of the change and the value of the evidence; place fast, stable checks in the short feedback loop, and add deeper checks at appropriate milestones before release or deployment.**

This lesson guides you through risk classification, organizing check tiers, distinguishing blocking conditions from warnings, balancing speed and reliability, and applying these ideas in a Java project.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the role of quality gates in software development and release processes.
2. Distinguish **checks**, **quality gates**, **blocking conditions**, and **advisory warnings**.
3. Assess change risk based on impact, likelihood, blast radius, uncertainty, and recoverability.
4. Select checks matching the change type: unit, integration, contract, end-to-end, security, performance, static analysis, and migration.
5. Order checks by feedback speed and execution cost.
6. Design multi-tier pipelines to detect issues early while retaining deep enough evidence before release.
7. Handle flaky tests, false positives, gate exceptions, and controlled bypass cases.
8. Evaluate quality gates by risk reduction, signal quality, feedback latency, and operational cost.

## 2. What Is a Quality Gate?

A **quality gate** is a set of conditions that must be satisfied at a point in a change's lifecycle before it is allowed to proceed. That point may be before committing or submitting a pull request, before merging into the integration branch, before producing a release artifact, before deploying to production, or during operation when a safety threshold is breached.

For example, before merging a Java PR, a team may require code to compile cleanly, mandatory unit tests to pass, no confirmed critical security violations, and additional checks matching the change type to complete.

A single check is not necessarily a gate. It might only produce a report for reviewers. **A gate exists when a check result is bound to a decision to proceed, block, or require authorized review.**

### 2.1. Distinguishing the Components

| Component | Role | Example |
| --- | --- | --- |
| **Check** | Executes a verification step. | Running JUnit, compiling, scanning dependencies. |
| **Result** | Output evidence from the check. | Test pass/fail, static analysis warnings. |
| **Gate rule** | Interprets results into a condition. | Disallow merge if a required unit test fails. |
| **Decision** | Choice to proceed, block, or grant an exception. | Merge permitted after gates pass. |
| **Feedback** | Explains failures and how to resolve them. | Reports `ShippingFeePolicyTest` failed at threshold 300,000. |

A pipeline that only reports "FAILED" without pointing to the test, logs, or reproduction steps has low feedback value, even if the gate blocked properly.

### 2.2. Gates Do Not Replace Review Responsibility

Machines can check syntax, tests, certain security patterns, and measured thresholds. Reviewers still need to evaluate whether the change matches requirements, misses behaviors or boundary conditions, has an understandable and changeable design, has test scope matching risk, and causes side effects not captured in automated reports.

**Gates support review**; they do not turn engineering decisions into a fully automated calculation.

## 3. Why Shouldn't Every Check Run at Every Moment?

Each check carries different costs and values:

- Compilation is usually fast and catches basic errors.
- Unit tests can run fast, isolated, and repeatedly.
- Integration tests need databases, brokers, or dependent services, taking setup time.
- End-to-end tests require multiple components running together, often slow and environment-sensitive.
- Load or performance tests require substantial data, resources, and runtime.
- Deep security reviews may need specialists, threat models, and dedicated environments.

If all of these sit in the shortest feedback loop, developers wait too long even for minor edits. If only fast checks run without deeper tiers, integration risks can slip through.

### 3.1. Two Questions to Answer Together

**Which checks are needed to reduce risk?**

For instance, a SQL migration change needs testing against a compatible database; pure unit tests cannot prove the migration runs cleanly.

**When should that check run?**

Compilation can run on every PR. Migration tests can run in a mandatory integration pipeline pre-merge or pre-release, depending on risk and environment readiness.

A sound gate balances **depth of evidence** with **feedback time**.

## 4. Assessing Change Risk Before Selecting Gates

Not every PR carries the same risk. Renaming a local variable differs from altering access permissions, data structures, or payment logic.

Risk can be assessed across five dimensions:

| Risk Dimension | Question | Examples of Higher Risk |
| --- | --- | --- |
| **Impact if wrong** | What are the consequences for users, data, and operations? | Wrong billing, data leak, lost transactions. |
| **Likelihood** | Are there error-prone conditions? | Complex logic, unstable dependencies, weak tests. |
| **Blast radius** | How many modules, clients, or tenants are affected? | Public APIs shared across many services. |
| **Uncertainty** | How well do we understand requirements and environment? | Schema changes with unclear compatibility. |
| **Recoverability** | Can it be rolled back or disabled safely? | Data-destructive migrations or breaking changes. |

You do not need mechanical numeric scores for every dimension. A **very high-impact** change like authorization or sensitive data still needs deep verification even when the diff is small and estimated bug probability is low.

### 4.1. Risk Classification to Select Check Levels

Three guiding levels can be used:

- **Low:** localized change, no contract changes, few side effects, easy rollback.
- **Medium:** changes to business logic, internal data structures, or dependencies across several components.
- **High:** changes to security, money/critical data, public APIs, breaking migrations, transactions, concurrency, or hard-to-rollback deployment mechanisms.

This classification is a starting point for discussion, not a universal scoring standard. Teams should define concrete examples grounded in their product and real-world consequences.

### 4.2. Diff Size Is Not a Reliable Risk Measure

A one-line change:

~~~java
if (user.isAdmin() || request.isInternal()) {
    allow();
}
~~~

can broaden access permissions across many requests. Conversely, a PR renaming and formatting hundreds of lines without changing behavior may carry lower risk.

Therefore, gates should be based on the **meaning and impact of the change**, not merely line counts added or deleted.

## 5. Matching Risk to Check Types

Each type of test answers a different question.

| Check Type | Primary Question | Examples When Needed |
| --- | --- | --- |
| **Compile/build** | Does the code compile and package? | Every Java change. |
| **Unit test** | Is local logic right for defined inputs and contracts? | Algorithms, policies, validation. |
| **Static analysis/lint** | Are recognized bug patterns or convention violations present? | Nullability, resource handling, code style, bug patterns. |
| **Integration test** | Do real components coordinate properly? | Repository with database, producer/consumer with broker. |
| **Contract test** | Do producer and consumer agree on the communication contract? | REST API, event schema, SDK. |
| **End-to-end test** | Does a critical user journey work across the system? | Checkout, login, refund. |
| **Security test/review** | Are trust boundaries, permissions, and data protected? | Authentication, authorization, secret handling. |
| **Performance/load test** | How does the system meet latency and resource targets under load? | Query, cache, concurrency changes. |
| **Migration/compatibility test** | Do legacy data and clients transition safely? | Schema migration, API versioning. |
| **Manual/exploratory review** | Are there behaviors or contexts not modeled automatically? | New flows, UI, operational procedures. |

You do not need to run every type on every PR. Ensure that **relevant risks are verified at some point before they can cause unacceptable consequences**.

## 6. Organizing Feedback Tiers by Time

A pipeline can be structured into tiers:

~~~text
Developer
    |
    v
Local machine / pre-commit
    |  Format, fast compile, selective unit tests
    v
Pull request — short feedback
    |  Clean build, unit tests, lint, static analysis,
    |  change-scoped tests, and mandatory gates
    v
Integration — deeper feedback
    |  Integration, contract, migration, security checks
    v
Pre-release / deployment
    |  Critical E2E, risk-based performance,
    |  compatibility, operational approvals
    v
Production
       Health checks, telemetry, alerts, rollback criteria
~~~

This is a **reference model**. Actual boundaries depend on runtime duration, architecture, tooling, and environment capabilities.

### 6.1. Short Feedback Tier

The goal is catching common mistakes while the author still remembers the change. This tier typically includes formatters, minimal compile/build, fast and stable unit tests, high-signal static analysis, basic config/schema checks, secret scanning, and suitable automated security checks.

This tier should be easy to re-run, minimally dependent on external services, and produce clear error messages. If a test takes 15 minutes just to check a pure calculation, revisit test isolation or organization.

### 6.2. Integration Tier

The goal is verifying boundaries between components—such as database migrations on compatible versions, event serialization/deserialization, API contracts between producers and consumers, transactions/rollbacks, and authorization at endpoint/service boundaries.

This tier usually takes longer, yet must finish before milestones where changes have wide impact. Parallel execution or ephemeral environments can reduce wait times.

### 6.3. Pre-Release Tier

The goal is gathering sufficient evidence for critical business flows and operational conditions. It may include E2E tests for core flows, migration/data-compatibility checks, smoke tests on packaged artifacts, environment-specific configurations, performance/load tests when changes may affect latency/throughput/resources, and rollback/feature-flag verification where applicable.

Not every pipeline needs a full load test on every PR. Representative checks can run for relevant changes, with full performance testing scheduled at appropriate release milestones.

### 6.4. Production Tier

Quality gates do not stop at deployment. Some conditions can only be observed in the real environment: error or timeout rates exceeding thresholds, worsening p95/p99 latency, growing queue backlogs, rising failed transaction rates, or unstable health checks and dependencies.

These signals can trigger halting a rollout, reducing traffic share, or rolling back per procedure. **Telemetry and rollback guards are part of the quality strategy**, not replacements for pre-release checks.

## 7. Selecting Blocking vs. Advisory Conditions

Not every warning should block a merge. If a gate blocks over too many unrelated warnings, developers lose trust and look for ways around it.

### 7.1. Conditions That Should Block with Clear Basis

Examples:

- Required build fails.
- Required regression tests reproduce a functional bug.
- Confirmed severe security violations per policy.
- Mandatory API contract broken without an accepted versioning/migration plan.
- Migration fails on supported database versions.
- High-risk change lacks mandatory evidence per agreed process.

### 7.2. Conditions Suited for Warnings or Review Prompts

Examples: increased complexity without evidence of hurting maintainability; slight coverage drop in non-critical code; a dependency having a newer version without confirmed impact; a performance warning with small sample size; documentation links needing checks without affecting the released contract.

Warnings still need an owner or follow-up action; if they merely accumulate indefinitely, the dashboard becomes noise.

### 7.3. Need a Process for Exceptions

A gate may need an exception for a verified false positive, an environment outage preventing a check from running, an emergency hotfix within controlled scope, or a deep check scheduled at another milestone with compensating controls.

Exceptions must record **rationale, approver, scope, expiration, and compensating measures**. Never create permanent, untracked bypasses. For critical risks like exposed secrets or data loss, waiving a gate must follow organizational emergency processes and authority.

## 8. Java Example: Choosing Gates for a Shipping Policy Change

Suppose a shipping fee service has these rules:

- STANDARD is free from 500,000 smallest currency units.
- PREMIUM is free from 300,000.
- Below the respective threshold, the fee is 30,000.
- At the exact threshold, shipping is free.
- Negative subtotals or null customer tiers are rejected.

This is a hypothetical example. We want to modify policy logic without breaking the contract for screens calling the service.

### 8.1. Java Logic

~~~java
import java.util.Objects;

enum CustomerTier {
    STANDARD, PREMIUM
}

final class ShippingFeePolicy {
    private ShippingFeePolicy() {}

    static long fee(long subtotalCents, CustomerTier tier) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        Objects.requireNonNull(tier, "tier");

        long threshold = tier == CustomerTier.PREMIUM
                ? 300_000L
                : 500_000L;

        return subtotalCents >= threshold ? 0L : 30_000L;
    }
}
~~~

### 8.2. Fast Unit Tests for the Contract

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    @Test
    void standardAtThresholdIsFree() {
        assertEquals(0L,
                ShippingFeePolicy.fee(500_000L, CustomerTier.STANDARD));
    }

    @Test
    void premiumJustBelowThresholdPaysFee() {
        assertEquals(30_000L,
                ShippingFeePolicy.fee(299_999L, CustomerTier.PREMIUM));
    }

    @Test
    void premiumAtThresholdIsFree() {
        assertEquals(0L,
                ShippingFeePolicy.fee(300_000L, CustomerTier.PREMIUM));
    }

    @Test
    void invalidInputIsRejected() {
        assertThrows(IllegalArgumentException.class,
                () -> ShippingFeePolicy.fee(-1L, CustomerTier.STANDARD));
        assertThrows(NullPointerException.class,
                () -> ShippingFeePolicy.fee(100_000L, null));
    }
}
~~~

These tests are fast and isolated. They protect key calculation cases, yet **do not prove the API passes the right tier, production configuration is valid, or database records store the right units**.

### 8.3. Selecting Checks by Change Type

| Change Type | Risk to Watch | Appropriate Gate |
| --- | --- | --- |
| Rename local variable in fee function | Behavior unlikely to change, still needs build | Compile, fast unit tests, lint. |
| Change operator `>=` to `>` | Bug right at threshold | Mandatory boundary unit tests; test gate blocks merge. |
| Add VIP tier | Callers, enum serialization, configs, and APIs may be affected | Unit + boundary integration/contract tests. |
| Change money column type in DB | Migration, legacy data, rollback compatibility | Migration tests on compatible DB, compatibility review, backup/rollback plan. |
| Change fee lookup query algorithm | Performance and results may change | Unit/integration, profiling or representative-load benchmark. |
| Change permission to call fee quote endpoint | Unauthorized access or false denials | Role-based security tests and contract/integration tests. |

**A gate should not rely solely on filenames or line counts.** Understand the content of the change and affected boundaries. Automated diff classification can assist, but high-risk changes require reviewer confirmation.

## 9. Feedback Speed: Measure Both Wait Time and Fix Time

A fast check is not just one that executes in seconds. Developers need to know where it is running, receive actionable error details, be able to re-run the exact command locally or in an equivalent environment, avoid waiting for unrelated jobs to see basic failures, and avoid noisy false positives.

### 9.1. Components of Feedback Time

Consider:

\[
T_{\text{feedback}} =
T_{\text{queue}} +
T_{\text{setup}} +
T_{\text{execution}} +
T_{\text{report}}
\]

Where:

- *T_queue*: time waiting for a runner or resources.
- *T_setup*: time installing tools, starting databases/containers, downloading dependencies.
- *T_execution*: check execution time.
- *T_report*: time aggregating and displaying results.

Optimizing test execution time alone helps little if the pipeline waits in queue or reinstalls every dependency on each job.

### 9.2. Put High-Value Failures First

A reference ordering: formatting and compile checks; fast unit tests; static analysis and low-cost high-risk checks; integration/contract tests; end-to-end or deeper tests; scoped performance or specialized security checks.

Execution need not always be sequential. Independent checks can run in parallel to reduce total duration. If a fast check fails, the system should stop or cancel expensive downstream jobs no longer needed when tooling supports it.

### 9.3. Never Optimize Speed by Losing Signal

Counterproductive shortcuts include: dropping flaky tests without a fix plan; running only new tests despite broad change impact; using miskeyed CI caches; sharing mutable databases across jobs; retrying until green without recording failures; or skipping security checks without alternatives.

The goal is **reducing feedback time while preserving result trustworthiness**.

## 10. Running Change-Scoped Tests While Keeping Full Regression at the Right Milestone

A large repository may hold thousands of tests. Running all of them on every file save is unnecessary, yet running only directly related tests can miss indirect impacts.

### 10.1. Selective Testing

You can run test classes just edited, tests of directly dependent modules, tests by package/tag, or tests selected via dependency graphs or impact analysis tools.

The benefit is fast feedback. The limitation is that tools may **miss dynamic dependencies**, reflection, configuration, or integration behavior.

### 10.2. Full Regression Suite

There should be a milestone running a broader regression suite—such as before merging to a release branch, before release, or on a CI schedule. The exact milestone depends on cost and risk.

If the full suite is long, split tests by duration and criticality, parallelize on isolated runners, use ephemeral environments with standard data, run change-scoped tests on PRs and broader suites post-merge, and track which tests are skipped and why.

**Selective testing must not silently become the only test suite** when a change's blast radius exceeds analysis capabilities.

### 10.3. Test Tiering Is Not a Value Hierarchy

Fast unit tests are not "better" than integration tests; they answer different questions. If a bug lies in a database transaction, a hundred unit tests with mocked repositories cannot replace an integration test verifying the transaction.

Place each test type where it provides feedback matching risk and cost.

## 11. Static Analysis, Coverage, and Quality Thresholds

Static analysis detects bug patterns, nullability issues, resource leaks, or convention violations. Coverage indicates which code was executed. Complexity helps identify control flows worth examining.

### 11.1. Coverage Thresholds Are Not Complete Proof

A gate like "minimum 80% line coverage" can serve as a high-level signal, yet high coverage does not guarantee valid assertions; line coverage is not branch coverage; generated or out-of-scope code can skew denominators; high-risk changes still need targeted tests even if overall coverage passes; and repository-wide percentages can hide untested new code.

A better approach is requiring **risky behaviors in changed code to have appropriate tests**, using coverage as a supporting signal.

### 11.2. Static Analysis Needs Clear Rules

An effective static analysis gate defines which rules are mandatory, which severities block, how new warnings are handled, whether old warnings have a baseline, how false positives are reported and approved, and who owns analyzer upgrades or ruleset changes.

If every warning blocks while many legacy warnings remain unresolved, the team may lose the ability to distinguish new risks.

### 11.3. Baselines Must Not Become Hiding Places for Issues

Baselines prevent thousands of legacy warnings from drowning out feedback on new changes. However, record the baseline origin and timestamp, track remaining warning counts, disallow casually adding new warnings to the baseline just to pass the gate, assign owners and reduction plans for severe warnings, and re-run when rulesets or analysis scopes change.

## 12. Security Gates: Prioritize by Impact, Not Just Alert Count

Security changes must be checked against trust and data boundaries: authentication/authorization, input validation/output encoding, secret handling/log redaction, dependencies with known vulnerabilities, serialization/deserialization, file upload/path handling/data queries, and tenant or user-level access isolation.

### 12.1. Distinguish Automated Findings from Confirmed Vulnerabilities

SAST, dependency scanning, or secret scanning can produce false positives. Gates need policies for severity, exploitability, scope, and a triage process.

Never ignore a real secret just because the scanner also produces false positives. Conversely, do not block every PR indefinitely over a warning verified inapplicable—record the rationale and approver.

### 12.2. Security Checks by Milestone

- **PR:** secret scans, SAST, and dependency checks can run routinely.
- **Pre-release:** inspect configurations, permissions, artifacts, and high-risk changes.
- **Scheduled:** review new dependencies, threat models, and deep testing.
- **Production:** monitor anomalies, access patterns, and security events.

Passing a single scan does not guarantee zero vulnerabilities. Treat the gate as **one layer of defense**, alongside secure design, reviews, and operations.

## 13. Gates for APIs, Database Migrations, and Compatibility

Some changes reach beyond the modified module. Integration and compatibility checks are especially critical here.

### 13.1. API Contracts

When changing requests/responses, verify schemas and error codes; determine whether new fields are required; verify whether older clients still work or need a new version; run consumer/provider contract tests; and check documentation examples and migration guides.

A controller unit test does not guarantee external clients remain compatible.

### 13.2. Database Migrations

For schema changes, run migrations against supported database versions; verify existing data and constraints; verify deployment order between schema and application; evaluate backward compatibility during transition; test rollback or forward-fix plans because not every migration rolls back safely; and consider backup/restore if operations transform or risk losing data.

Breaking migrations or large data conversions usually require deeper gates than localized code edits.

### 13.3. Event Schemas and Message Brokers

If events are consumed by multiple services, check required and default fields, backward readability of older event versions, how consumers handle unknown fields, retries/dead-letter queues/idempotency, and ordering or consistency where business logic depends on it.

A producer building cleanly does not prove other consumers understand the new schema.

## 14. Performance Gates: Block Only When Measurements Are Reliable

Performance tests are resource-intensive and environment-sensitive. Place them where meaningful: microbenchmarks for algorithm changes; load tests for concurrency/query/cache changes; p95/p99 comparisons on critical user flows; tracking CPU, heap, allocation, GC, and query counts; checking resource or quota limits in production-like environments.

### 14.1. Avoid Unstable Hard Thresholds

For example, a gate requiring "every test finishes under 100 ms" can fail randomly due to runner hardware variance. Uncontrolled measurements generate false alarms instead of signal.

A performance threshold requires a sufficiently stable environment and dataset, multiple runs or sound statistics, comparable baselines, understanding of natural variance, and thresholds tied to meaningful SLOs or resource budgets.

### 14.2. Not Every PR Needs Full Load Testing

Renaming a variable does not need a load test. Changing a pricing algorithm called millions of times or a per-request query may need benchmarking or profiling. Changing connection pools or concurrency may need load testing at the integration milestone.

What matters is **linking the check to a risk hypothesis**.

## 15. Flaky Tests and Gate Trustworthiness

A test failing intermittently can cause pipelines to block valid changes. If teams repeatedly see red gates from flaky tests, they may start ignoring real results.

### 15.1. Identifying Flaky Tests

Common signs:

- Same commit and environment produce different results on re-run.
- Tests depend on current time, timezone, or execution order.
- Tests share files, databases, or ports.
- Fixed sleeps are used instead of condition waits.
- Reliance on uncontrolled networks or external services.
- Test data is not cleaned up between runs.

### 15.2. How to Handle Them

1. Reproduce using the exact artifact and environment.
2. Collect logs, data seeds, and execution ordering.
3. Fix root causes: injected clocks, isolated data, condition waits, cleanup, or appropriate test doubles.
4. If temporary quarantine is unavoidable, attach an owner, issue, rationale, and expiration date.
5. Maintain a compensating check if the test guards high-risk behavior.
6. Track quarantined test counts and age.

**Automatic retry is not a fix for flaky tests.** Retries can distinguish transient infrastructure errors in some pipelines, yet turning red tests green without saving the failed run hides signal.

### 15.3. Measure Gate Quality Too

Track job failure rates caused by product bugs vs. environment errors, re-runs passing without code changes, wait and execution durations, exception/bypass counts, real bugs escaping the gate, and unactioned warnings.

A reliable gate must **provide high enough signal that developers respect its results**.

## 16. Example Pipeline: Fast and Deep Split in a Java Project

This is a conceptual example of job organization; exact syntax and job names must be adapted to your actual CI platform.

~~~yaml
stages:
  - fast
  - integration
  - release

fast:
  checks:
    - compile
    - format-check
    - unit-tests
    - static-analysis
    - secret-scan
  gate:
    required: true
    on_failure: block-merge

integration:
  checks:
    - database-integration-tests
    - api-contract-tests
    - migration-tests
  gate:
    required_for:
      - database-change
      - api-contract-change
      - persistence-change

release:
  checks:
    - critical-end-to-end-tests
    - artifact-smoke-test
    - security-review-for-high-risk-change
    - performance-check-when-applicable
  gate:
    required_before: production-rollout
~~~

This is a **pseudo-configuration**, not an executable CI config file. It illustrates gate selection by change type.

### 16.1. How Might a PR Flow Work?

1. PR opened: run compile, formatter, unit tests, and static checks.
2. If database changes: add migration/integration tests.
3. If API changes: add contract tests.
4. If access permissions or sensitive data handling change: apply appropriate security reviews/checks.
5. Once mandatory gates finish: reviewers evaluate diffs, contracts, and test scope.
6. Before rollout: run artifact smoke tests, verify config, and satisfy release gates.
7. Post-rollout: monitor health, errors, and latency; halt rollout if guardrails are breached.

### 16.2. Use Job Dependencies to Save Time

Independent jobs such as unit tests and static analysis can run in parallel. Integration tests can wait for build artifacts without waiting for unrelated reports if the CI platform supports fine-grained dependencies.

Avoid creating too many tiny jobs where queue and runner startup times exceed check execution time. **Optimize total feedback time**, not individual job durations in isolation.

## 17. Responsible Exception and Bypass Processes

A good quality gate must handle abnormal situations. However, bypassing must never be the default path when pipelines are slow or warnings feel annoying.

An exception must record which gate is waived or deferred, rationale and evidence, commit/artifact/environment scope, authorized approver, residual risk and compensating controls, expiration date or condition, and the owner responsible for re-running the check.

### 17.1. Emergency Hotfix Example

Suppose production cannot process logins. The team needs an immediate hotfix, yet an E2E suite depending on an external test environment is down.

A controlled approach might keep compile, auth unit tests, and needed security reviews; log which E2E tests did not run and why; obtain authorized approval for the bypass scope; deploy via canary or limited rollout if architecture permits; monitor metrics/alerts and keep rollback ready; and back-fill deep checks once the environment recovers.

Do not skip all checks simply because of a "hotfix" label. Urgency changes how evidence is sequenced, not whether risks exist.

## 18. Designing Gates by Change Level: Sample Decision Table

| Change | Fast Gate | Deep Gate to Consider |
| --- | --- | --- |
| Internal rename/formatting | Compile, lint, relevant unit tests. | Usually no dedicated E2E needed if behavior is unchanged. |
| Business logic change | Compile, boundary unit tests, static analysis. | Integration tests if logic touches data or external dependencies. |
| Authorization change | Policy unit tests and compile. | Endpoint/service-boundary security tests, contract/integration. |
| Add API field | Compile, unit, schema validation. | Producer/consumer contract tests, compatibility and migration guide. |
| Database schema change | Compile, unit, migration lint if available. | Migration tests on supported DBs, compatibility/rollback review. |
| Cache or concurrency change | Unit and static checks. | Load/concurrency tests, consistency checks, and telemetry. |
| Major dependency change | Compile, unit, dependency scan. | Integration/regression and security review per impact. |
| Pipeline/deploy config change | Validate config, build artifact. | Smoke tests, deployment rehearsal, rollback/operational review. |

This table is a discussion starter, not an automated rule for every project. Reviewers may request more or fewer checks given clear evidence of scope.

## 19. Evaluating a Quality Gate After Deployment

Once a gate is set up, teams should ask whether it truly improves the process or merely increases wait times.

### 19.1. Four Criteria Groups

**Detection capability:** Does the gate catch bugs the team cares about? Are severe bugs slipping through? Are there significant false positives or false negatives?

**Feedback speed:** How long from commit to first result? How much time is spent waiting for runners? How long do developers take to understand and fix failures?

**Reliability:** Are checks stable across runs? Are environments reproducible? Are tests quarantined or bypassed for too long?

**Operational cost:** How many resources do runners, test DBs, and dependent services consume? Are jobs duplicated or running unnecessarily? Is any low-value gate repeatedly delaying releases?

### 19.2. Do Not Measure Only Blocked PR Counts

A gate blocking many PRs is not necessarily good. It might catch real bugs; or it might produce too many irrelevant warnings. Conversely, a gate rarely blocking might reflect clean code or overly shallow checks.

Examine **detected bug patterns, severity, fix times, and escaped bugs**. These results help calibrate gates against reality.

### 19.3. Gate Changes Also Need Review

When upgrading tools, adding rules, or changing thresholds, evaluate whether denominators/calculations changed, whether new warnings carry high false-positive rates, how pipeline durations change, whether release branches could be accidentally blocked, and whether old/new versions should shadow-run first.

A gate configuration change affects the entire team; it also needs testing and a rollback plan.

## 20. Common Mistakes When Designing Quality Gates

### 20.1. Everything Is a Blocking Gate

Result: tiny PRs wait for hours, developers get interrupted and find ways to skip the pipeline.

Improvement: distinguish mandatory checks, risk-based checks, and warnings; move fast feedback earlier.

### 20.2. Running Only Unit Tests

Result: schema, transaction, permission, and client compatibility bugs slip through.

Improvement: add integration/contract/security checks at risk-bearing boundaries.

### 20.3. Using One Coverage Threshold for Every Module

Result: easy-to-test code gets inflated to polish percentages while real risks go unexamined.

Improvement: examine tests for risky behavior, changed-code coverage, and oracles; use overall thresholds as supplementary signals.

### 20.4. Indefinite Test Quarantine

Result: an important verification path vanishes from the gate with nobody accountable.

Improvement: owner, issue, deadline, compensating controls, and reporting of quarantined test counts.

### 20.5. Retrying Until Green

Result: intermittent errors get masked and the pipeline appears more stable than reality.

Improvement: preserve initial failures, classify environment vs. product errors, and fix root causes.

### 20.6. Unrecorded Bypasses

Result: no visibility into which changes passed without evidence, who decided, or what follow-up remains.

Improvement: log exceptions, limit scope and duration, record approvers and follow-up verification.

### 20.7. Running Deep Tests on Non-Representative Data

Result: load tests on tiny data or environments far from production create a false sense of security.

Improvement: state limitations, use realistic load patterns, and combine with post-rollout telemetry.

## 21. Case Studies

### Scenario A: Pipeline Takes 45 Minutes for Every PR

A Java project runs compile, unit tests, integration tests, E2E, dependency scans, and load tests sequentially for every change. Most PRs only rename variables or adjust local logic.

**Question:** How should feedback be redesigned while preserving needed evidence?

**Hint:** Tier fast compile/lint/unit checks; run integration and contracts based on changed boundaries; run critical E2E before release milestones; run load tests when changes affect performance. Run independent jobs in parallel and place broad regression at suitable milestones.

### Scenario B: 95% Coverage Yet Boundary Bug Slips Through

A fee function has high coverage, yet orders right at the threshold are charged wrongly.

**Question:** What evidence is the current gate missing?

**Hint:** Boundary-value tests and specification-based assertions. Coverage shows code was executed, not that the oracle is right. Add regression test gates blocking merges for critical boundaries.

### Scenario C: A Security Scan Blocks Every PR

The scanner reports the same dependency vulnerability, yet the affected code path is not used in the application. The team verified the false positive, but lacks a triage mechanism.

**Question:** How to keep the gate trustworthy?

**Hint:** Record verification results, dependency scope, approver, and review deadline; adjust rules or controlled suppressions. Do not disable the entire scan and keep monitoring new alerts.

### Scenario D: Non-Reversible Migration

A change alters a column type and performs a large data conversion. The new app works only with the new schema, while the older version cannot read data post-migration.

**Question:** Which gates are needed before rollout?

**Hint:** Migration tests on representative data, deployment-order and compatibility verification, backup/restore or forward-fix plan, and rehearsal on an equivalent environment. Never assume every migration can roll back via reverse migration.

### Scenario E: Flaky Test in Payment Flow

A payment E2E test occasionally times out; the team proposes retrying three times and taking only the final result.

**Question:** What might be hidden?

**Hint:** Real product bugs or dependency instability. Preserve every run's results, collect traces, and classify; if quarantined, assign an owner, deadline, and compensating checks for transaction risk.

### Scenario F: Hotfix Needs to Skip a Gate

Production suffers a critical bug, yet the E2E environment is broken. The team wants to bypass the whole pipeline.

**Question:** Which conditions must remain, and what should be recorded?

**Hint:** Keep build, critical unit tests, relevant security checks, and authorized review; record which gates did not run, rationale, bypass scope, canary/monitor/rollback measures, and when follow-up checks will run.

## 22. Quality Gate Design and Operations Checklist

- [ ] Every gate ties to a risk or contract needing protection.
- [ ] Risk level is evaluated by impact, likelihood, blast radius, uncertainty, and recoverability.
- [ ] Diff size is not used as the sole proxy for risk.
- [ ] Fast, stable checks sit in the short feedback loop.
- [ ] Integration, contract, migration, security, and performance checks appear at suitable milestones.
- [ ] Independent jobs are parallelized when beneficial and environments are isolated.
- [ ] Blocking conditions and warnings are clearly defined with accountable owners.
- [ ] Coverage, complexity, and static analysis are interpreted within their limits.
- [ ] Selective tests do not silently replace all broad regression tests.
- [ ] Flaky tests are investigated; quarantines have owners, rationale, and deadlines.
- [ ] Retries do not erase initial failure results.
- [ ] Bypasses have approvals, scope, deadlines, and compensating evidence.
- [ ] Migrations and breaking changes have deployment/recovery plans.
- [ ] Pipelines return actionable failures so authors know how to fix them.
- [ ] Queue, setup, execution, and reporting times are monitored.
- [ ] Gates are evaluated on caught defects, escaped defects, false positives, speed, and cost.
- [ ] Gate ruleset or tooling changes are reviewed like engineering changes.
- [ ] Post-rollout has telemetry and appropriate halt/rollback criteria.

## 23. Conclusion

**Selecting checks by risk level and feedback speed** enables quality gates to protect software without turning pipelines into long, unfocused queues.

A strong design puts **builds, unit tests, and high-signal fast checks** in the short feedback path; adds **integration, contract, migration, security, and performance checks** along affected boundaries; and uses pre-release checks and production telemetry to manage remaining risks. Blocking conditions must have clear justification, while warnings and exceptions must have accountable owners.

In **CODE_QUALITY_FUNDAMENTALS**, quality gates add value when they help teams catch problems early, protect contracts, and make evidence-based release decisions. Evaluate **verification depth, signal trustworthiness, feedback latency, and operational cost**. A fast pipeline that misses risks is untrustworthy; a deep pipeline with sluggish feedback is hard to sustain. The goal is **the right checks, at the right time, for the right risk**.
