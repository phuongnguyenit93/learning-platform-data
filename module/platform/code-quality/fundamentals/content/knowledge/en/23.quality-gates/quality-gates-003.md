# Checks on the Developer Machine, Before Merge, and in CI

A developer changes the shipping fee policy. Tests running on their local machine are all green, the formatter reports no errors, and the build succeeds. After opening a pull request, CI fails because a test depends on the default timezone of the runner machine. The team fixes the test and pushes a new commit, but another bug only surfaces when two requests update the same record concurrently. If every check is only run at the end of the process, feedback arrives late and finding the root cause takes significant effort.

An effective quality process distributes checks across **different points in time**: while the developer is working, before merging changes, and in subsequent CI pipelines. Each loop has a different goal, feedback time, and scope. Good organization helps catch bugs early, protects the main branch, and still verifies risks that require a broader environment.

In the **CODE_QUALITY_FUNDAMENTALS** module, we explore the attributes that determine whether source code is **reliable, understandable, and changeable**. In the **Quality Gates** chapter, this lesson focuses on how to coordinate **checks on the developer machine, before merge, and in CI**; selecting checks according to risk; keeping results reproducible; and handling failures so that quality gates become a tool that supports the development team.

## Learning Objectives

After this lesson, you can:

- Distinguish the goals of the **local**, **pre-merge**, and **post-merge/deployment CI** check loops.
- Select checks based on feedback cost, scope, and risk level rather than running everything everywhere.
- Design quality gates with clear conditions for testing, analysis, security, review, and compatibility.
- Use Java/JUnit 5 to illustrate how a business change is verified from the developer machine to the pipeline.
- Keep local and CI results consistent using reproducible toolchains, dependencies, configuration, and test data.
- Diagnose flaky tests and avoid letting retries or suppressions hide real bugs.
- Read pipeline statuses and handle quality gate exceptions with an owner, rationale, and expiration date.

## 1. Why Are Multiple Check Loops Needed?

Not all bugs have the same detection method or verification cost.

- Formatting errors and unused imports can be detected quickly by a formatter/linter right inside the IDE.
- Logic bugs at boundary values can be detected by unit tests running in a few seconds.
- Query, transaction, or migration errors require a real database or integration environment.
- Authorization errors may require testing over HTTP with data from multiple users.
- Performance, concurrency behavior, or resilience require an environment under load and configuration close to production.

If everything waits until the final pipeline to run, a developer may receive dozens of errors after a single push. Conversely, forcing the entire end-to-end test suite to run on every file save makes feedback slow, and developers tend to skip or find ways around the process.

A **multi-loop strategy** balances three goals:

1. **Fast feedback:** catch easy-to-fix bugs right where the change is made.
2. **Merge protection:** require minimum evidence before bringing code into the shared branch.
3. **System verification:** run tests and checks that require more components, environments, or data.

### Feedback Loops

~~~text
DEVELOPER
    |
    v
LOCAL CHECKS
Format / compile / unit tests / fast checks
    |
    v
PULL REQUEST
Review / integration tests / analysis / security checks
    |
    v
PRE-MERGE QUALITY GATE
Are all required conditions met?
    |
    +---- Not met ----> Fix and re-run on new commit
    |
    v
MERGE
    |
    v
POST-MERGE CI
Full suite / package / migration / end-to-end
    |
    v
STAGING / RELEASE
Smoke tests / config checks / canary
    |
    v
OBSERVABILITY
Monitor errors, performance, and actual behavior
~~~

CI is the automated mechanism that executes pipelines; it can run **both pre-merge and post-merge checks**. Therefore, "local, pre-merge, CI" are not three mutually exclusive tools: local is the developer's feedback environment, while CI is where the conditions agreed upon by the team are executed consistently and audibly.

## 2. Checks on the Developer Machine (Local Checks)

The goal of the local loop is **to detect bugs quickly close to the time the code is written**, when the developer still remembers the intent and can fix them immediately.

Suitable checks:

| Check | Purpose | Characteristics |
| --- | --- | --- |
| Format/import | Standardize formatting, detect unused imports | Very fast, can be integrated into IDE or pre-commit |
| Compile/type check | Detect syntax, type, and reference errors | Usually needs to run after changing signatures or types |
| Relevant unit tests | Verify the rule just changed | Fast, small scope, easy to reproduce |
| Basic lint/static analysis | Detect certain bug patterns and convention violations | Early feedback, may require project configuration |
| Diff hygiene | Detect bad whitespace, out-of-scope files, or accidental changes | Low cost |
| Data/boundary tests | Test special values near the logic being edited | Should run immediately when changing a contract |

### Example Commands by Build Tool

If a Java project uses the Gradle Wrapper and has configured the corresponding tasks:

~~~bash
./gradlew test
./gradlew check
~~~

`test` typically runs the tests configured for the test source set. `check` is a lifecycle task that aggregates verification checks attached to the project; the exact tasks depend on plugins and build configuration.

If the project uses the Maven Wrapper:

~~~bash
./mvnw test
./mvnw verify
~~~

`test` runs tests in the corresponding phase; `verify` runs preceding phases up to `verify` and the goals/plugins configured in the lifecycle. Do not assume a project has SAST, coverage, or formatting just because `verify` ran.

The commands above are **common examples**, not a requirement that every repository must use Gradle or Maven. Use the wrapper and tasks defined by the project, and clearly document which checks actually run.

### No Need to Run the Entire Pipeline After Every Small Change

When modifying a pure fee-calculation function, you can run the policy class tests first. When changing schema or transactions, you need to add appropriate integration tests. When changing dependencies or build configuration, you need to run checks relevant to that scope.

A practical rule of thumb:

**Run the fast loop after every small change; run a broader set of checks before creating or updating a pull request.**

However, fast tests must not become an excuse to skip important checks. If a change touches access control, money, persistent data, or concurrency, plan verification accordingly.

## 3. Pre-Merge Checks

The pre-merge loop runs on the proposed change and produces evidence to decide whether to allow merging into the shared branch.

Typically, it includes:

- **Build and compile:** confirm the change can produce an artifact under the declared configuration.
- **Unit tests:** verify new rules, related existing paths, and boundary values.
- **Integration/contract tests:** verify adapters, databases, HTTP, queues, or related components.
- **Formatter/linter/static analysis:** enforce conventions and detect defined bug patterns.
- **Security/dependency checks:** search for secrets, dangerous code patterns, and dependencies with advisories.
- **Review:** responsible individuals examine contracts, design, and contextual risks.
- **Migration/compatibility checks:** verify schema, API, and legacy data changes if applicable.

Not every PR needs every type of test. However, every PR must have **a set of conditions appropriate to its risk type**, and the process must clearly state which conditions are mandatory.

### Quality Gates Must Be Tied to a Specific Commit

When the author pushes a new commit after review, CI results from an older commit do not prove the new commit passes. Required statuses should be bound to the **exact revision** intended for merge. If the target branch changes and policy requires updating against the latest branch state, the pipeline must re-run according to that rule.

An illustrative pre-merge gate:

| Condition | Applicable Rule |
| --- | --- |
| Build | Must succeed on the declared toolchain |
| Unit tests | All required tests within PR scope pass |
| Risk-related tests | Boundary/error-path tests exist for changed behavior |
| Integration tests | Run when changes touch adapters, persistence, or inter-service contracts |
| Static/security findings | No confirmed blocker findings left unaddressed per policy |
| Review | Sufficient approvals from responsible owners; specialist review when touching sensitive areas |
| Migration | Compatibility and deployment-order checks exist if schema changes |
| PR description | States goal, scope, evidence, and remaining risks |

Thresholds such as coverage, severity, or approval count must be determined by **project risk and process**. A single generic threshold applied regardless of change type easily leads to optimizing numbers instead of protecting behavior.

## 4. CI: Running Reproducible Checks and Storing Evidence

**Continuous Integration (CI)** automatically builds and tests changes on events such as push, pull request, or merge. CI is valuable because everyone shares a declared execution environment, centralized logs, and traceable statuses.

A pipeline can be divided into groups:

| Job Group | Examples | Goal |
| --- | --- | --- |
| **Fast validation** | Checkout, JDK setup, format check, compile | Report basic errors early |
| **Unit tests** | Domain, utility, value object tests | Verify small rules |
| **Static/security** | Lint, SAST, SCA, secret scan | Find risk patterns and dependency issues |
| **Integration** | Database tests, API contract, queue adapter | Verify coordination between components |
| **Packaging** | Build artifact, verify metadata, sign if needed | Produce deployable output |
| **Extended tests** | End-to-end, performance, migration, resilience | Test broader risks |
| **Post-deploy** | Smoke tests, canary, health checks | Confirm service behavior after deployment |

Independent jobs can run in parallel to reduce wait time. Jobs that depend on another job's output must have clear dependencies; for instance, integration tests need the built artifact or a ready test database.

### Conceptual Pipeline Example

The following diagram illustrates the **relationships between check groups**, not the YAML syntax of a specific CI provider:

~~~text
                 Push / Pull Request
                         |
                         v
                    Checkout
                         |
                         v
                   Build + Compile
                         |
              +----------+----------+
              |          |          |
              v          v          v
          Unit tests   Static     Dependency /
                       analysis   secret scan
              |          |          |
              +----------+----------+
                         |
                         v
                Integration tests
                         |
                         v
                Required PR checks
                         |
                  All required pass?
                    /         \
                  No           Yes
                  |             |
                  v             v
              Block merge    Allow merge
                                |
                                v
                         Post-merge CI
                                |
                                v
                     Package / Deploy staging
                                |
                                v
                       Smoke / Canary checks
~~~

In a real pipeline, you must clearly define **which jobs are required**, which jobs provide supplementary information, valid skip conditions, and how errors are reported. A job skipped due to configuration conditions is not the same as a job that ran and passed.

## 5. End-to-End Example: Changing the Free Shipping Policy

Suppose a product has an **illustrative** policy:

- Standard delivery is free when the order subtotal is **500,000 VND or more**.
- Express delivery always costs 30,000 VND.
- Standard delivery below the threshold costs 20,000 VND.
- Negative subtotals and invalid delivery types must be rejected.

Changing the free-shipping threshold is a small business change, yet it has **critical boundary values**. The goal of the check loops is to catch errors quickly locally, verify them in the PR, and re-run them in a unified CI environment.

### 5.1. Java 17 Code

~~~java
public enum DeliveryType {
    STANDARD,
    EXPRESS
}
~~~

~~~java
import java.util.Objects;

public final class DeliveryFeePolicy {
    private static final long FREE_STANDARD_THRESHOLD_VND = 500_000;
    private static final long STANDARD_FEE_VND = 20_000;
    private static final long EXPRESS_FEE_VND = 30_000;

    public long calculateFee(long subtotalVnd, DeliveryType type) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        Objects.requireNonNull(type, "type");

        if (type == DeliveryType.EXPRESS) {
            return EXPRESS_FEE_VND;
        }
        return subtotalVnd >= FREE_STANDARD_THRESHOLD_VND
            ? 0
            : STANDARD_FEE_VND;
    }
}
~~~

`public` types need to be placed in separate files named after each type; the snippets here illustrate the contents of separate files within the same package.

### 5.2. Boundary Value Testing with JUnit 5

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DeliveryFeePolicyTest {
    private final DeliveryFeePolicy policy = new DeliveryFeePolicy();

    @ParameterizedTest
    @CsvSource({
        "499999, STANDARD, 20000",
        "500000, STANDARD, 0",
        "500001, STANDARD, 0",
        "500000, EXPRESS, 30000"
    })
    void calculatesFeeAccordingToPolicy(
            long subtotalVnd, DeliveryType type, long expected) {
        assertEquals(expected, policy.calculateFee(subtotalVnd, type));
    }

    @Test
    void rejectsInvalidInput() {
        assertThrows(
            IllegalArgumentException.class,
            () -> policy.calculateFee(-1, DeliveryType.STANDARD)
        );
        assertThrows(
            NullPointerException.class,
            () -> policy.calculateFee(100_000, null)
        );
    }
}
~~~

The expected values in the tests come from the **confirmed policy**, not recalculated using the same expression as the production code. Testing at exactly 500,000 VND guards the boundary where `>` and `>=` are easily confused.

### 5.3. Distributing Checks Across Loops

| Loop | What Should Run for This Change | Reason |
| --- | --- | --- |
| Local | Format, compile, `DeliveryFeePolicyTest` | Fast feedback on syntax and rules |
| Pre-PR | All checkout/invoice-related unit tests, static analysis | Check impact on callers and bug patterns |
| Pre-merge CI | Clean build, unit suite, relevant integration tests, configured security/dependency checks, review | Provide a gate on the specific commit |
| Post-merge | Full suite, artifact packaging, migration checks if any | Verify broad integration and release output |
| Staging/release | Smoke tests, reconcile checkout and invoice results in test data | Verify the flow close to a real environment |
| Post-deployment | Monitor fee discrepancy rate, checkout errors, and operational feedback | Detect deviations not covered by tests |

Not every constant change requires running performance tests or the full end-to-end suite locally. However, if a change affects pricing logic, historical data, or multiple sales channels, appropriate integration and reconciliation checks are still necessary before release.

## 6. Choosing Execution Order for Fast Feedback

Pipelines should generally run **fast, low-cost checks first**, followed by longer jobs or those requiring special environments. However, independent jobs can run in parallel.

Example ordering:

1. Checkout and toolchain setup.
2. Fast format/compile checks.
3. Unit tests.
4. Static analysis and dependency scans in parallel when appropriate.
5. Start dependent services and run integration tests.
6. Build/package artifact.
7. Run extended tests based on change type or before release.

If a basic step fails, do not waste resources running steps that depend on invalid output. However, the pipeline can still run SAST/SCA in parallel with unit tests to save time if the jobs are independent.

### Optimizing CI Time Without Reducing Evidence

- **Cache dependencies** keyed by lockfiles, wrapper, and toolchain versions; caching is only an optimization and must not turn stale caches into a source of truth.
- **Run independent tests in parallel**; isolate shared resources to avoid flaky tests.
- **Split tests by suite** or estimated duration, while ensuring every required suite is aggregated into the gate.
- **Targeted re-runs** when a recognized infrastructure error occurs; preserve both the first-run result and retry results.
- **Use incremental checks** for fast feedback if supported by tools, while still periodically running full scans/full suites to catch issues outside the direct change set.
- **Avoid spinning up a new environment unnecessarily** for every job if managed and properly isolated services/containers can be reused.

A fast pipeline that silently skips critical tests is not an effective pipeline. The goal is to **reduce unnecessary wait time while preserving the committed verification scope**.

## 7. Keeping Local and CI Consistent

"Works on my machine" typically happens when local and CI environments differ. Common differences include:

| Source of Difference | Symptom | How to Reduce Divergence |
| --- | --- | --- |
| JDK | Local uses a newer JDK, CI uses an older one or vice versa | Declare supported toolchain/JDK, use unified build configuration |
| Build tool | Developers install different global Gradle/Maven versions | Use Gradle Wrapper/Maven Wrapper and verify the wrapper |
| Dependencies | Local has cached libraries, CI downloads different versions | Declare explicit versions, use dependency locking where appropriate, verify checksums/repositories |
| Timezone/locale | Date/time or number formatting tests yield different results | Fix timezone/locale in tests; use explicit time types |
| Filesystem/OS | Differences in path separators, case sensitivity, line endings | Use portable APIs, dedicated fixtures, run on supported platforms |
| Environment variables | Local has pre-configured secrets or service endpoints | Declare test configuration explicitly, use a secure secret store |
| Database | Different version, collation, or isolation level | Run integration tests against the appropriate version and configuration |
| Order/concurrency | Tests only pass when run alone or in a specific order | Isolate fixtures, avoid order dependency, run parallel tests under control |

### Make Tests Independent of Real Time

Tests should not assume the machine will resume after an exact sleep duration. If business logic depends on time, pass a `Clock` into the component under test and use `Clock.fixed` in tests. When waiting asynchronously, await a Future or completion signal with a bounded timeout.

### Use Reproducible Test Data

Tests should create the data they need, use unique identifiers, and clean up resources per lifecycle. Avoid sharing the same hardcoded account, order ID, or file across parallel jobs. For randomized tests, record the seed and failing input so failures can be reproduced.

### Never Put Production Secrets into Testing Pipelines

Pull requests from external branches or forks may execute in untrusted environments. Do not grant production deployment secrets to jobs that only need to compile or run unit tests. Separate workflow permissions and only provide necessary credentials to authorized jobs, environments, and events.

## 8. Handling Flaky Tests and Pipeline Failures

A red test in CI can be:

- A real product bug.
- A test dependent on time, execution order, shared state, or scheduling.
- An unstable environment or fixture.
- A failing or misconfigured dependent service.
- Insufficient runner resources.

Do not immediately conclude "CI is broken" just because re-running turns it green.

Handling process:

1. Preserve the logs and results of the **first run**.
2. Record the commit, runner, JDK, OS, timezone, dependency, and service versions.
3. Reproduce the test both in isolation and within the suite to check for ordering or shared-state issues.
4. Compare local with CI using the same toolchain/configuration whenever possible.
5. Identify which contract the test verifies; if the failure reflects a product bug, keep/create a regression test.
6. If it is an infrastructure error, record evidence, scope of impact, and the owner handling it.
7. Only retry under a clear policy; preserve the first-run status and subsequent attempts.

### Quarantine Does Not Mean Fixed

Sometimes an unstable test must be temporarily quarantined from the gate so the team can keep working. When doing so, you must:

- Record the finding and suspected cause.
- Assign an owner.
- Set a review deadline.
- Continue collecting test results if possible.
- Assess the risk level if the test guards payments, access control, or critical data.

Never delete assertions, raise timeouts indefinitely, or retry without limit just to turn the pipeline green. **A green gate after a retry must still be interpreted alongside the initial failure.**

## 9. Designing Quality Gates: What Actually Blocks a Merge?

A good quality gate has clearly defined **mandatory conditions, scope, evidence, decision-makers, and an exception process**.

### Technical Gates vs. Risk-Based Gates

| Condition | Can Be a Mandatory Gate When... | What to Avoid |
| --- | --- | --- |
| Build/compile | Every change must produce a valid artifact | Letting compile errors pass because another test job is green |
| Unit tests | Required tests within scope have executed | Ignoring failing tests without reason |
| Integration tests | Changes affect persistence/API/adapters | Running too broadly on every change, slowing feedback without adding evidence |
| Security findings | Confirmed blocker/critical findings exist per policy | Blocking on every low-severity warning or bulk-suppressing |
| Coverage | Clear goal defined and measured over the right scope | Treating a single percentage as proof of correctness |
| Review approval | Change requires evaluation by a responsible owner | Approvals not tied to the final commit |
| Migration/compatibility | Schema or client contract changes | Testing only the new schema while ignoring old data and old application versions |
| Artifact provenance | Controls over build source and dependencies are required | Deploying artifacts with unclear commit/configuration |

### A Gate Should Not Be Just a Coverage Threshold

For example, requiring "at least 80% coverage" can lead a team to add tests that merely invoke methods without assertions. A payment change might achieve high coverage yet lack a test for a timeout after the partner has already processed the transaction.

If using coverage, specify:

- Coverage type (line, branch, condition, etc.) and measurement tool.
- Scope of calculation: whole project, module, or new code only.
- How generated code, adapters, or code that cannot reasonably be tested are handled.
- Which tests have assertions and which contracts their expected values come from.
- How exceptions and downward trends over time are reviewed.

**Coverage helps assess test scope; it does not replace oracle quality and scenario selection.**

### Gate Exceptions Require Control

An exception may be necessary when a dependent service goes down, a runner fails, or a warning has been investigated but the tool lacks accurate configuration support. Minimum record fields:

| Field | Required Content |
| --- | --- |
| Exempted condition | Specific job/rule/commit |
| Rationale | Evidence explaining why the gate cannot be met this time |
| Remaining risk | Which behavior remains unverified |
| Approver | Authorized owner according to process |
| Compensating measures | Manual testing, staging verification, or restricted rollout |
| Expiration date | When it must be resolved or reviewed |

Exceptions must not become the default shortcut. For serious data, financial, or access-control risks, clearly decide whether to delay the release or mitigate through other controls.

## 10. Pre-Commit, Pre-Push, and CI: Using Hooks in the Right Place

Git hooks can run formatters, linters, or fast tests before creating a commit or pushing. They help developers catch mistakes early, but they have limitations:

- Hooks may not be installed or can be bypassed by certain commit methods.
- Local developer machines are not uniform.
- Running heavy tests before every commit can hurt productivity.
- Hooks do not replace required status checks on the repository hosting server.

Therefore:

- Use hooks for **fast, deterministic checks suitable for frequent execution**.
- Use CI to run the **mandatory, uniform, and logged verification suite**.
- Use branch protection or equivalent rules to allow merging only when required checks and reviews pass.
- If CI can be re-run on different commits, bind the results to the exact commit being merged.

Do not place critical protective logic solely in local hooks without server-side enforcement.

## 11. Monitoring the Health of the Pipeline Itself

A pipeline is also software that needs improvement. Teams can track:

| Pipeline Metric | Question |
| --- | --- |
| Median and p95 feedback time | How long do developers wait on typical runs and slow runs? |
| Code vs. infrastructure job failure rate | Are root causes classified, or is every error counted as a bug? |
| Flaky test rate | Which tests oscillate, and do they have owners fixing them? |
| Retry count | Are retries routinely masking real failures? |
| Queue time | Are runners under-provisioned or poorly allocated? |
| Gate bypass rate | Are exceptions increasing, and are they reviewed? |
| Post-merge escaped defect rate | Is the gate missing an important class of risk? |
| Pipeline coverage | Are critical branches/modules actually running required checks? |

These metrics help answer **whether the verification process is supporting the team**, not just measure source code. For instance, an overly slow CI may cause developers to bundle many changes into one large PR, making reviews harder. High flaky test rates can cause the team to ignore real warnings. A gate that is too easy to bypass no longer provides the intended assurance.

Do not optimize a single number in isolation. Cutting CI time by dropping important integration tests can increase incident costs; adding more jobs without improving diagnostics only makes the pipeline more complex.

## 12. Checklists for Designing Check Loops

### Local

- [ ] Fast, stable commands exist to format, compile, and run relevant unit tests.
- [ ] Toolchains and dependencies have a unified setup method.
- [ ] Errors are displayed close to the change and are easy to reproduce.
- [ ] Hooks only block on checks suited for high-frequency execution.

### Pre-Merge

- [ ] CI runs on the specific pull request commit.
- [ ] Required checks are clearly configured with readable results.
- [ ] Tests match the contract, boundary values, and error paths of the change.
- [ ] Reviews examine design, access control, data, concurrency, and compatibility where relevant.
- [ ] Security and dependency alerts have verified statuses and are not arbitrarily ignored.
- [ ] Exceptions have an approver, rationale, and expiration date.

### Post-Merge and Deployment

- [ ] The full suite or extended tests run according to the defined strategy.
- [ ] Artifacts are traceable back to the commit and build configuration.
- [ ] Smoke/canary tests verify critical flows in the target deployment environment.
- [ ] Telemetry and owners exist to handle post-release signals.
- [ ] Flaky results, infrastructure errors, and product bugs are classified separately.

## 13. Case Study Exercise

A Java team modifies fee-calculation logic and opens a PR. Initial report:

~~~text
Local:
  - Format: PASS
  - Compile: PASS
  - Unit tests: PASS (only ran one new test class)

Pre-merge CI:
  - Build: PASS
  - Unit suite: PASS
  - Integration test: FAIL (incompatible database migration)
  - SAST: PASS
  - Review: 1 approval

After retry:
  - Integration test: PASS
~~~

Suppose the change adds a required column to the invoices table while the older application version is still running during a rolling deployment.

**Question A.** Can the PR be merged just because the integration test retry turned green? What needs to be investigated?

**Question B.** Why are green local unit tests insufficient to prove the migration is safe?

**Question C.** What should be verified pre-merge vs. post-merge/in staging?

**Question D.** If the pipeline is too slow, can this integration test be removed from the gate?

### Suggested Answers

**A.** Not yet. Preserve the first failure, inspect why the migration was incompatible, and determine whether the retry succeeded because environmental conditions changed or due to genuine flakiness. If the migration can break the older application during a rolling deployment, this is a compatibility risk that must be resolved before merge/release per policy.

**B.** Unit tests typically do not run against a real database and do not check legacy data, schemas, constraints, or migration ordering. They can prove the fee rule within one class, but not that two application versions can coexist with the schema during transition.

**C.** Pre-merge needs to verify the migration on a compatible database, representative data, coexistence of old/new application versions, and read/write contracts. In staging, run invoice flows, smoke tests, and verify artifact/config. Post-deployment, monitor query errors, invoice write failures, and rollback or migration completion capability.

**D.** Do not drop a critical check merely to save time. You can optimize fixtures, caching, parallelize independent jobs, run PR-scoped tests, and keep the full suite at the appropriate stage. If temporary exemption is unavoidable, assess the risk and record an approver, compensating measures, and expiration date.

## Key Takeaways

**Local, pre-merge, and CI checks form complementary feedback loops.** Local catches errors fast while coding; pre-merge protects the shared branch with mandatory conditions; post-merge CI, staging, and operational observability verify broader system scope.

A good quality gate is not about running every check at every moment. It selects **evidence appropriate to risk**, keeps environments reproducible, ties results to the exact commit, and handles failures transparently. The ultimate goal is to catch issues early, protect critical behavior, and help the team modify code with evidence-backed confidence.
