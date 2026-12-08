# Feedback Order from Fast Checks to Expensive Checks

A pull request that only changes a free-shipping condition can end up waiting 25 minutes because the pipeline runs end-to-end tests before discovering that the code does not compile. In another pipeline, the formatter fails in seconds, letting the author fix it while the context is still fresh. Both pipelines may use the same set of checks, yet **the order of feedback determines how early the team catches problems and how much time they spend diagnosing root causes**.

In the **CODE_QUALITY_FUNDAMENTALS** module, we study the attributes that determine whether source code is **reliable, understandable, and changeable**. In the **Quality Gates** chapter, a quality gate sets conditions for a change to proceed, integrate, or release. Checks should be organized to **give fast feedback on simple mistakes, then expand gradually toward expensive verifications closer to production environments**.

This lesson explains how to sequence steps, choose merge-blocking conditions, decide when to parallelize, and avoid a slow pipeline that still misses critical risks.

## 1. What Is a Quality Gate?

A **quality gate** is a checkpoint in the development process. It evaluates one or more agreed criteria and decides whether a change may advance to the next step.

For example, a pull request might require:

- Code formatted per repository configuration.
- Code compiles successfully.
- Required unit tests pass.
- No severe static analysis errors.
- No secrets committed to source.
- No dependency vulnerabilities exceeding defined risk levels.
- Relevant integration/contract tests pass.
- Reviewers confirm the change meets requirements.

A gate can be:

- **Blocking:** on failure, merge or release is disallowed until fixed or authorized through a risk-acceptance decision.
- **Advisory:** provides signals or warnings for team review without automatically blocking.
- **Conditional:** applies only when changes touch a specific area, file type, component, or risk level.

Not every warning should block. If a gate blocks on hundreds of unrelated issues or unresolved false positives, the team may lose trust in the pipeline and try to bypass it.

**A good quality gate has clear criteria, explainable results, a remediation owner, and concrete next steps.**

## 2. Why Give Feedback from Fast Checks to Expensive Checks?

A pipeline usually includes checks with varying costs:

- **Fast:** formatting checks, whitespace, config syntax, simple secret checks, compilation, or small module checks.
- **Medium:** unit tests, static analysis, dependency checks, component tests.
- **More expensive:** integration tests with dependent services, contract tests in deployed environments, end-to-end tests, performance/load tests, and deep manual testing.

If an error can be caught in 5 seconds, there is no good reason to make the author wait 20 minutes to see it. Early detection helps:

1. **Reduce wait time:** authors receive signals while change context is fresh.
2. **Reduce execution cost:** avoid spending resources on steps depending on a broken build.
3. **Simplify root-cause analysis:** simple errors are not buried beneath noisy integration environment output.
4. **Speed up fix loops:** after fixing, relevant checks can be re-run immediately.
5. **Preserve CI resources:** workers and test environments stay available for changes able to proceed.

This is the **fail fast** principle. However, fail fast does not mean every check must run sequentially or stop on any minor failure. Independent checks can run in parallel to save time, and useful results should still be collected even if another step fails.

## 3. Reference Order from Fast to Expensive

A typical check sequence for a Java pull request:

~~~mermaid
flowchart TD
    A["Checkout source and determine diff scope"] --> B["Format, whitespace, config, and secrets"]
    B --> C["Compile / type checking"]
    C --> D["Fast unit tests"]
    D --> E["Static analysis and coverage gate"]
    E --> F["Dependency / license / security checks"]
    F --> G["Component, integration, and contract tests"]
    G --> H["Deploy to test environment"]
    H --> I["End-to-end and smoke tests"]
    I --> J["Performance / load / resilience as applicable"]
    J --> K["Review and merge / release decision"]
~~~

This is a **conceptual ordering**, not a rigid recipe for every project. It can be adjusted based on step dependencies and change risk:

| Tier | Typical Checks | Feedback Goal | Relative Cost |
| --- | --- | --- | --- |
| 1 | Format, whitespace, config, fast secret scan | Catch mechanical mistakes and committed sensitive data. | Low |
| 2 | Compile, type checking, schema/config validation | Confirm code and config can be processed. | Low to medium |
| 3 | Unit tests | Verify small logic units and boundary cases. | Low to medium |
| 4 | Static analysis, quality rules, coverage | Find latent bugs and evaluate test evidence. | Medium |
| 5 | Dependency, license, SAST, or configured security checks | Detect library risks and dangerous code patterns. | Low to high, depending on tool |
| 6 | Component, integration, contract tests | Verify interactions between components. | Medium to high |
| 7 | Preview deploy, smoke, and end-to-end | Verify flows across near-production environments. | High |
| 8 | Performance, load, resilience, deep testing | Evaluate load, latency, recovery, and resource limits. | High |
| 9 | Specialist review, risk-based release approval | Confirm decisions requiring contextual understanding and authority. | Depends on change |

**Security should not be pushed entirely to the end of the pipeline.** A fast secret scan can run very early; dependency analysis and SAST can run in parallel with tests; DAST or deployed-environment checks can be costlier. Ordering should be based on **cost, detection capability, risk level, and dependencies**, not merely check category names.

## 4. Tier 1: Fast Checks Before Compilation

Mechanical mistakes are usually easy to spot and fix:

- Formatter checks detect unformatted code.
- Whitespace checks catch formatting anomalies.
- YAML/JSON/TOML syntax and build config checks.
- Checks for known secrets or private keys committed to source.
- Checks whether generated files were illegally hand-edited.
- Fast-verifiable filename, package structure, or repository convention checks.

These checks suit local pre-push execution and CI re-runs for **consistent results**.

### Example: Formatter Check

~~~bash
# Illustrative command; use the exact task/tool configured in the project.
./gradlew spotlessCheck
~~~

If a project does not use Spotless or Gradle, this command does not apply. The purpose of the step is **checking**, not silently reformatting the entire repository in CI and mutating the pull request source.

CI should return details such as:

- Which file failed?
- Which rule was violated?
- Is there a standard command for the author to re-run?
- Is this a mandatory error or a warning?

Never return just "quality gate failed" without a path to the root cause.

### Secret Scanning Should Run Early

If source contains an API key or private key, damage can occur as soon as the commit is pushed to a remote. Therefore, secret scanning should run pre-commit or early in the pipeline, backed by server-side checks so it does not rely solely on developer machines.

If an exposed secret is detected, **deleting the line in a new commit does not revoke the secret**. A revocation/rotation and history remediation process is required per security policy.

## 5. Tier 2: Compilation and Configuration Checks

After fast checks, compilation detects:

- Syntax errors.
- Missing classes or methods.
- Incompatible data types.
- Invalid imports or dependencies.
- Misconfigured annotation processors or generated sources.
- Certain schema/build issues verifiable at compile time.

Compilation is usually cheaper than a full integration/end-to-end suite, yet still takes time to resolve dependencies, run the compiler, and generate code.

**Successful compilation does not prove logic is correct.** A condition using `>` instead of `>=` compiles cleanly; a syntactically valid query can still read the wrong data.

### Do Not Run Deep Checks on Unbuildable Source When Dependent on Artifacts

Some static analysis tools require bytecode or a full classpath. If compilation fails, trying to run analyses that depend on compilation outputs can produce floods of bogus errors or unreliable results.

Therefore, distinguish:

- Checks **independent of compilation** can run early or in parallel.
- Checks **requiring compilation output** must wait for compilation to succeed.
- When compilation fails, the pipeline should report the root cause instead of generating a noisy list from downstream steps.

## 6. Tier 3: Unit Tests for Isolatable Logic

Unit tests usually run faster than integration/e2e suites and give feedback close to the changed logic. They are ideal for verifying:

- Boundary values.
- Preconditions and invalid inputs.
- Decision branches.
- Promised exceptions.
- Function or object invariants.
- Side effects across mocked boundaries when side effects are part of the contract.

Java 17 example:

~~~java
public final class ShippingFeePolicy {
    private static final long FREE_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;
    private static final long EXPRESS_SURCHARGE = 20_000L;

    private ShippingFeePolicy() {
    }

    public static long calculate(long subtotalVnd, boolean express) {
        if (subtotalVnd < 0L) {
            throw new IllegalArgumentException("negative subtotal");
        }

        long standardFee = subtotalVnd >= FREE_THRESHOLD
                ? 0L
                : STANDARD_FEE;

        return standardFee + (express ? EXPRESS_SURCHARGE : 0L);
    }
}
~~~

JUnit 5 unit tests:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingFeePolicyTest {
    @ParameterizedTest
    @CsvSource({
            "0, false, 30000",
            "499999, false, 30000",
            "500000, false, 0",
            "500001, false, 0",
            "500000, true, 20000"
    })
    void calculatesExpectedFee(
            long subtotal, boolean express, long expected) {
        assertEquals(expected,
                ShippingFeePolicy.calculate(subtotal, express));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> ShippingFeePolicy.calculate(-1L, false));
    }
}
~~~

Expected values are derived from the hypothetical contract. These unit tests catch exact-threshold bugs much faster than an end-to-end ordering flow.

However, unit tests do not prove the controller invoked the policy properly, the transaction committed cleanly, or the JSON response is compatible. Those must be checked at their respective boundaries.

## 7. Tier 4: Static Analysis and Coverage Gates

Static analysis can catch issues compilation does not report:

- Potential null dereferences.
- Unclosed resources.
- Suspicious conditional branches.
- Dangerous APIs or unsafe data handling.
- Unused code, duplication, or overly complex structures per rules.
- Architectural or dependency rule violations.

Coverage gates signal how much lines or branches are traversed by tests, yet **high coverage does not imply strong test oracles**. A test can traverse a branch without asserting the right outcome.

### Coverage Gates Should Tie to Changes and Scope

Options include:

- Setting thresholds for an entire module once the baseline is stable.
- Measuring coverage on new/changed code to avoid making existing gaps immediately insurmountable.
- Setting specific requirements for high-risk areas like authorization, payments, or migrations.
- Monitoring trends instead of blocking solely because a small edit shifts project-wide percentages slightly.

If a project has 10,000 legacy lines with low coverage, adding a well-tested small method leaves the total percentage nearly unchanged. Conversely, adding getter tests can raise coverage without adding meaningful evidence on critical behavior.

### Can Static Analysis Run in Parallel?

If the tool only needs source and config, it can run in parallel with compilation or unit tests. If it needs bytecode, test reports, or a built classpath, it must wait for those artifacts. Design the pipeline around **each tool's true dependencies**, rather than forcing everything into one sequential chain.

## 8. Tier 5: Dependency, License, and Security Checks

These checks carry different costs and should be tiered:

| Check | Earliest Time It Can Run? | Key Notes |
| --- | --- | --- |
| Secret scan | Immediately on diff or source checkout. | Exposed secrets must be revoked, not just deleted from files. |
| Dependency inventory/SCA | After reading manifests/lockfiles or resolving dependencies. | Results depend on vulnerability databases and advisory currency. |
| License policy | Once the dependency graph is determined. | Accepted license rules follow organizational policy. |
| SAST | Can run on source; some tools need compile DB/bytecode. | Classify severity, confidence, and false positives. |
| Container/image scan | After image build. | Waits for artifact; must verify the image actually being released. |
| DAST | Once the app runs in a test environment. | Usually costlier and dependent on environment/seed data. |

Do not use a single "security passed" gate without stating what was checked. Distinguish **no findings**, **did not run**, **skipped due to tool error**, and **approved exception**.

### Severity and Confidence

A high-severity, low-confidence SAST finding deserves quick investigation rather than blind dismissal simply because it might be a false positive. A dependency with a CVE outside the active code path still requires evaluation of exploitability, reachability, version, and organizational policy.

Exceptions require:

- Accountable approver.
- Rationale and evidence.
- Version/usage-path scope.
- Review deadline if temporary.
- Mitigations while unable to upgrade.

**Never turn temporary risk acceptance into a permanent ownerless state.**

## 9. Tier 6: Component, Integration, and Contract Tests

When logic interacts with databases, message brokers, filesystems, or external APIs, unit tests cannot verify all contracts.

- **Component tests:** verify a component alongside controlled dependencies.
- **Integration tests:** verify real technical interactions between components.
- **Contract tests:** verify providers and consumers adhere to agreed schemas, endpoints, messages, or rules.

These tests typically run slower than unit tests due to environment, container, data, and connection setup.

Examples of bugs easily caught only by integration tests:

- Transaction fails to roll back when a second write fails.
- JSON mapping drops fields or changes types.
- DI configuration fails to wire the expected implementation.
- Migration fails on the target database version.
- Consumer acknowledges a message before durable processing.
- Client and provider drift out of compatibility.

**Slower does not mean less important.** If a PR changes transactions, schemas, or message contracts, the corresponding tests may be mandatory merge conditions.

### Optimizing with Impact Scope

Integration tests can be scoped to affected modules or services if dependency graphs and selection rules are reliable. Do not skip tests based purely on filenames: a change in a shared library can affect many consumers.

## 10. Tier 7: End-to-End and Smoke Tests

End-to-end tests traverse more real layers, for example:

~~~text
Browser / API client
  -> HTTP endpoint
  -> application service
  -> database
  -> message/event
  -> downstream consumer
  -> response or user-visible state
~~~

They are valuable for verifying key user-facing journeys, yet tend to be:

- Slower and dependent on a deployed environment.
- Sensitive to data, timing, and execution order.
- Harder to pinpoint root cause when one of many components fails.
- Potentially flaky if tests share state or rely on external services.

Therefore, do not turn every logic branch into an E2E test. Use E2E for **critical integration journeys**, while guarding decision details and boundary values closer to the logic layer.

**Smoke tests** usually verify quickly that a deployed application starts up and performs core operations. Smoke tests do not replace regression suites.

## 11. Tier 8: Performance, Load, and Resilience Tests

Performance testing is expensive because it requires representative environments and workloads. It can check:

- p50/p95/p99 latency.
- Throughput and error rate at target load.
- Queue depth, concurrency levels, and connection pools.
- Memory, allocation, GC duration.
- Behavior when dependencies slow down, disconnect, or return errors.
- Recovery after traffic bursts or restarts.

Not every PR needs a full load test. You can use:

- Small benchmarks for performance-sensitive algorithm changes.
- Component performance tests when a hotspot changes.
- Pre-release or scheduled load tests.
- Resilience tests for changes to timeouts, retries, circuit breakers, and queues.
- Comparisons against baselines in controlled environments.

However, if a PR alters **connection pools, load-handling algorithms, queue limits, or dependency call paths**, deferring all performance verification until post-release can create unacceptable risk.

### Avoid Comparing Benchmarks Under Different Conditions

A "20% faster" result is untrustworthy across different machines, datasets, JVM warm-ups, or request counts. Specify:

- Build version and JVM settings.
- Hardware/runner and environment.
- Data size and distribution.
- Warm-up iterations and measurement runs.
- Metric compared and variance/noise margin.

Performance gates should rely on **agreed budgets and methodology**, not an isolated benchmark number.

## 12. Human Review Does Not Have to Wait for Every Test to Finish

An understandable workflow might tempt reviewers to read a PR only after all CI passes. However, that can unnecessarily stretch total wait time.

Work can overlap in parallel:

- Author pushes PR and CI starts automated gates.
- Reviewer examines goal, diff, and design while independent steps run.
- Fast test results arrive to guide review questions.
- As integration tests finish, reviewer verifies dependency areas.
- Merge occurs only after **all mandatory conditions** pass and open decisions are resolved.

Early review does not mean approving without evidence. It uses CI wait time productively, yet reviewers must still check final results and the latest diff before approving.

If the author pushes a new commit after a review, verify whether **prior approvals remain valid** under repository policy.

## 13. Parallelizing Independent Checks

"Fast first, slow later" catches bugs early, yet serializing an entire pipeline inflates total wall-clock time.

Example:

~~~mermaid
flowchart TD
    A["Checkout + resolve source"] --> B["Format / whitespace"]
    A --> C["Secret scan"]
    A --> D["Validate configuration"]
    B --> E["Compile"]
    D --> E
    E --> F["Unit tests"]
    E --> G["Static analysis needing bytecode"]
    A --> H["Dependency scan from manifest"]
    F --> I["Integration tests"]
    G --> I
    H --> I
    I --> J["Deploy preview"]
    J --> K["Smoke / E2E"]
    K --> L["Performance or release suite by risk"]
~~~

In the diagram:

- **Format, secret scan, and config validation** can be independent if none need another's output.
- **Compile** must finish before checks needing bytecode.
- **Unit tests** and static analysis can run in parallel after compilation if resources allow.
- **Dependency scanning** from manifests/lockfiles can run alongside compilation; deeper scans may need images or artifacts.
- **Integration/E2E** must wait for the application and test dependencies to be ready.

This is an example dependency graph. Real pipelines must prevent parallel jobs from contending over a shared test database or environment.

### Parallelism Has a Cost

Running everything simultaneously can:

- Spike CPU/RAM demand and slow every job down.
- Overload the test database.
- Create port, file, container, and data contention.
- Produce verbose, hard-to-read logs.
- Increase CI spending without noticeably cutting PR wait time.

The goal is **optimizing real feedback time and resource cost**, not maximizing concurrent job count.

## 14. Fail-Fast Done Right: Stop Dependent Steps, Keep Useful Information

Suppose compilation fails. Steps needing bytecode should not proceed and emit hundreds of "class not found" errors. Yet an independent secret scan or manifest check can still finish.

A sensible policy:

1. Stop or skip jobs **that depend on the failed artifact**.
2. Retain results from **independent jobs that ran**.
3. Surface the root failure at the top of the output.
4. Never convert skipped jobs into passed jobs.
5. Clearly display **failed, skipped, cancelled, and not run** statuses.

Similarly, if unit tests fail, running full E2E on every PR may be unnecessary. Yet for high-risk changes, the team may still want certain independent diagnostics collected. Balance cost against informational value.

**Fail-fast never means hiding independent errors**, nor using "green" for steps that never ran.

## 15. Distinguishing Blocking Conditions from Warning Signals

A quality gate needs a clear policy:

| Result | Typically Appropriate Handling |
| --- | --- |
| Compilation fails | Blocking: uncompilable code cannot integrate. |
| Mandatory unit test fails | Blocking: fix or explain baseline/flake per process. |
| Formatter check fails | Blocking if repository agreed formatting is a merge condition. |
| Confirmed exposed secret | Blocking and requires revocation/rotation workflow. |
| Severe exploitable vulnerability | Blocking or requires authorized risk approval before proceeding. |
| Low static analysis warning, evaluated | Can be advisory or handled via backlog. |
| Minor coverage dip in non-critical area | Can warn; follow policy if agreed threshold is breached. |
| Benchmark fluctuates within noise bounds | Re-measure/observe, do not jump to conclusions. |
| Confirmed flaky E2E test | Must not auto-count as pass; needs owner and clear policy. |

This table is guidance, not a replacement for organizational security, compliance, or release policies. A finding may still need to **block even if discovered in an expensive step**, because its consequences are too severe.

Do not create arbitrary overrides. When allowing a gate bypass, require:

- Appropriate approver.
- Rationale and evidence.
- Exception scope and expiration.
- Mitigating controls.
- Tracking until the exception is closed.

## 16. Flaky Tests and Quality of the Pipeline Itself

A test that sometimes passes and sometimes fails on the same commit is a **flaky test**. Left unaddressed, pipelines waste developer time on re-runs and erode trust in gates.

Common causes:

- Dependency on real time or timezone.
- Shared state across tests.
- Uncontrolled execution order.
- Unstable external networks or services.
- Race conditions or overly tight timeouts.
- Unrecorded random seeds.
- Incomplete resource cleanup.

Handling approach:

1. Record test, commit, environment, and logs.
2. Identify the source of non-determinism rather than re-running until green.
3. Isolate data and clocks where appropriate.
4. Use bounded retries **as a diagnostic or temporary disruption-reduction measure**, never as a root-cause fix.
5. Assign an owner and deadline to fix flaky tests.
6. Never silently demote critical tests to permanent advisory status.

If a test is quarantined, clearly show **the test is not currently running in the gate**, remaining risk, and where it is tracked.

## 17. Optimizing Pipelines by Feedback Time, Not Just Total Duration

Two pipelines can both take 20 minutes total yet deliver very different experiences:

- Pipeline A: 15 minutes with no output, then finally fails on formatter check.
- Pipeline B: formatter passes in 10 seconds; compile passes in 1 minute; unit test fails at 3 minutes.

Pipeline B gives actionable feedback much earlier even though a full run still takes time.

Pipeline operational metrics to watch:

| Metric | Question |
| --- | --- |
| **Time to first actionable feedback** | How soon after push does the author receive the first actionable failure? |
| **Time to required green** | How long until all mandatory gates finish? |
| **Queue/wait time** | How long do jobs wait for runners or environments? |
| **Execution time by stage** | Which steps actually consume time? |
| **Failure rate by stage** | Which gates fail most often and why? |
| **Flaky rate** | How many failures fail to reproduce consistently? |
| **Rerun rate** | Does the team frequently re-run due to environment or test issues? |
| **Cost per PR/build** | How much CI compute is consumed? |
| **False-positive/override rate** | How many warnings are confirmed inapplicable or bypassed? |

**Do not optimize a single metric in isolation.** Cutting time-to-first-feedback by dropping mandatory unit tests makes things faster while raising risk. Adding parallel jobs cuts wall-clock time while driving up cost and flakiness.

## 18. Gate Scope Should Depend on Change Type

Not every PR needs the exact same full verification sequence. Still, avoid using "just a small change" as an excuse to skip risks.

| Change Type | Priority Checks to Include | Risk-Based Additions |
| --- | --- | --- |
| **Format-only** | Formatter check, diff review, related compile/tests if wide scope. | Equivalence tests or special checks for whitespace-sensitive literals/configs. |
| **Business logic** | Compile, unit tests with boundaries and errors, static analysis. | Integration/contract/E2E if touching callers or real data. |
| **API/schema** | Compile, contract/schema compatibility, unit tests. | Consumer integration, migration, and rollout checks. |
| **Database migration** | Migration validation, unit/component tests. | Tests on target DB version, backup/rollback, and representative data. |
| **Authentication/authorization** | Static/security checks, permit/deny/error unit tests. | Integration/E2E with real principals, tenants, and policies. |
| **Dependency upgrade** | Compile, unit tests, license/SCA. | Integration, compatibility, and performance when affecting runtime. |
| **Queue/concurrency/pool** | Unit tests, static analysis, and configuration bounds. | Load, stress, resilience, and dependency observation. |
| **Simple UI change** | Lint, compile, unit/component tests. | E2E for critical user journeys. |

Path-based or label-based workflows can select extra tests, provided selection criteria are reliable. If a shared library with many consumers changes, do not skip integration tests merely because the PR did not directly edit consumer files.

## 19. Example Pipeline Declared by Stage

The YAML below is an **illustrative model**, not a complete CI configuration for a specific provider:

~~~yaml
stages:
  - quick_checks
  - compile
  - unit_tests
  - static_and_security
  - integration
  - end_to_end
  - performance

quick_checks:
  checks:
    - formatter_check
    - whitespace_check
    - config_validation
    - secret_scan

compile:
  needs:
    - quick_checks
  checks:
    - compile_production
    - compile_tests

unit_tests:
  needs:
    - compile
  checks:
    - unit_tests_fast

static_and_security:
  needs:
    - compile
  parallel:
    - static_analysis
    - dependency_scan
    - license_policy

integration:
  needs:
    - unit_tests
    - static_and_security
  checks:
    - component_tests
    - integration_tests
    - contract_tests

end_to_end:
  needs:
    - integration
  checks:
    - deploy_preview
    - smoke_tests
    - critical_user_flows

performance:
  needs:
    - compile
  policy:
    run_on:
      - performance_sensitive_changes
      - release_candidate
      - scheduled_baseline
~~~

Key points:

- The `needs` field describes dependencies; it is not universal YAML syntax across all CI providers.
- Static analysis and dependency scans are shown running in parallel after compilation, though manifest-only dependency scans could start earlier.
- Performance tests trigger on performance-sensitive changes or release candidates; if a product requires a performance gate on every PR, policy must reflect that.
- A job skipped conditionally must report as **skipped**, never auto-treated as passed.
- Blocking stages must be explicitly declared in the platform's branch protection/merge policy.

## 20. When Should the Full Suite Run?

A full suite may include all unit, integration, contract, E2E, migration, security, and performance tests. It is costlier, yet valuable at milestones:

- Before a release candidate.
- Before a high-risk release.
- After changes to a shared library or common platform.
- On a schedule to catch regressions outside recent PR scopes.
- When dependencies or runtimes change with broad impact.
- When scoped test selection cannot guarantee full coverage.

You do not always need the full suite before every commit, yet releases must not rely solely on a trimmed test set when policy requires full evidence.

A combined approach:

- **Local/PR:** fast feedback and relevant tests.
- **Merge queue/main:** broader integration checks on the exact code state being merged.
- **Pre-release:** full regression, security, and risk-based performance.
- **Scheduled:** deep scans, long tests, and trend measurement.

Note: if a new commit enters the merge queue after a PR turned green, required gates must re-run on the **final combined code**, avoiding conclusions from stale state.

## 21. Anti-Patterns in Sequencing Quality Gates

| Anti-Pattern | Consequence | Improvement Direction |
| --- | --- | --- |
| **E2E runs before formatter/compile** | Wastes time catching basic errors. | Move cheap, independent checks earlier. |
| **Every job runs sequentially** | Long wall-clock duration despite independent steps. | Model dependencies and parallelize with limits. |
| **Everything runs in parallel uncontrolled** | Contention over runners, DBs, and environments. | Set concurrency limits and group jobs by resource. |
| **Security runs only post-release** | Risks arrive too late. | Run secrets/SAST/SCA early; DAST when environment exists. |
| **Unit tests dropped because integration is green** | Loses fast feedback for small logic and boundary tests. | Keep unit tests close to logic; use integration for interactions. |
| **Gate fails without details** | Author does not know where to fix. | Return file, rule, logs, and remediation hints. |
| **Flaky tests re-run until pass** | Intermittent bugs get hidden. | Track flakiness, find root causes, manage quarantines. |
| **Skipped jobs reported green** | Creates illusion of verification when unexecuted. | Distinguish pass, fail, skipped, and not run. |
| **Every warning is blocking** | Slow reviews, team ignores or disables gates. | Classify severity, confidence, and owners. |
| **Indefinite overrides** | Exceptions become unwritten rules. | Record rationale, owner, review deadline, and mitigations. |
| **Testing only diffed files** | Misses indirectly affected callers/consumers. | Use dependency graphs, contracts, and impact zones. |

## 22. Workflow When a Gate Fails

When CI turns red, do not start by re-running the entire pipeline repeatedly. Identify **which job failed, which jobs were skipped, and which may have cascaded**.

1. **Identify revision:** Which commit do results belong to? Are there newer commits?
2. **Find root failure:** Which job detected an issue first? Are downstream failures caused by missing artifacts?
3. **Classify:** code bug, test bug, environment error, flake, data issue, or configuration?
4. **Assess scope:** Just one module or multiple jobs sharing a dependency?
5. **Choose smallest re-run:** re-run relevant tests after verifying environment; do not re-run everything out of habit.
6. **Fix or record exception:** provide evidence and owner if accepting risk.
7. **Verify final state:** have all mandatory gates run on the exact revision being merged/released?

An example:

~~~text
formatter_check: FAILED
compile: SKIPPED (depends on quick_checks)
secret_scan: PASSED
unit_tests: NOT RUN
integration_tests: NOT RUN
~~~

Here, you cannot conclude "CI has 1 error and the remaining tests are green." In fact, all you know is the formatter failed, secret scan passed, compilation was skipped, and tests never ran.

**Not-run status is not a passing status.**

## 23. Designing Error Messages to Help Authors Act Quickly

A good quality gate does more than detect errors; it helps the fixer see the **next step**.

Useful messages usually include:

- **Job and rule name** that failed.
- **Relevant file/line or artifact**.
- **Brief explanation** of the unmet condition.
- **Command or instructions to reproduce**, if available.
- **Link to full logs/reports**.
- **Owner or support channel** for environment/policy issues.
- **Dependency status:** which steps were skipped due to this job.

Avoid:

~~~text
Quality gate failed.
Please fix and retry.
~~~

Better:

~~~text
Job: unit_tests_fast
Failed test: ShippingFeePolicyTest.atThresholdIsFree
Expected: 0
Actual: 30000
Revision: abc123
Next step: check the condition at threshold 500_000 VND.
Log: view job test report.
~~~

The second message lets the author immediately identify **input, expected, actual, and area to inspect**. Never include secrets, personal data, or sensitive payloads in public logs.

## 24. Quality Gates Do Not Replace Review Responsibility

A pipeline can be green yet still contain:

- Misunderstood business requirements where tests encode the same wrong assumption.
- Tests covering only the happy path.
- API changes breaking legacy clients lacking consumer contract tests.
- Vulnerabilities outside current scanner rules or versions.
- Architectural decisions raising change cost without violating automated rules.
- Wrong operational documentation despite valid source and tests.

Conversely, an automated warning may be a false positive or fail to reflect context. Authorized humans still need to evaluate.

**Quality gates provide bounded evidence; reviewers and owners are responsible for understanding context and deciding risks.**

Do not aim for a "green pipeline at all costs." Aim for **changes meeting agreed quality criteria**, with any exceptions visible, justified, and owned.

## 25. Gate Ordering Design Checklist

Before adding or reordering a pipeline, ask:

1. **Which checks catch common errors fastest?** Can they run before compilation?
2. **Which jobs depend on another job's output?** Is there a real dependency or merely habitual serialization?
3. **Which independent jobs can run in parallel?** Do they contend over runners, DBs, or environments?
4. **Which fast security checks should run early?** Secrets, appropriate SAST/SCA?
5. **Which unit tests can replace slow feedback with smaller tests?** Is enough evidence preserved?
6. **Which gates must block based on risk and policy?** Are severity/confidence criteria clear?
7. **Which gates are advisory only?** Are there owners and a warning-handling process?
8. **How are skipped jobs represented?** Could anyone mistake skipped for pass?
9. **How are flaky tests tracked and handled?** Are there infinite retries or ownerless quarantines?
10. **Does it re-run on the final revision?** Can merge queues or new commits invalidate older results?
11. **Are failure messages actionable?** Does the author know where to fix?
12. **Does the pipeline measure feedback time and cost?** Did reordering actually improve the experience?

## 26. Self-Practice Exercises

### Scenario A — Integration Tests Before Compilation

A pipeline provisions a database container, deploys the app, and runs E2E for 18 minutes. Only afterward does the formatter check report one wrong import line.

**Question:** How should the ordering change?

**Hint:** Run formatting/whitespace/config and compilation first. Then run unit tests and independent static/security checks per dependencies; provision integration environments only once prerequisite checks pass.

### Scenario B — Secret Scan Runs Last

A team runs secret scanning only after staging deployment because the scanner shares a 30-minute security job.

**Question:** How can detection time be reduced without dropping deep checks?

**Hint:** Split out a fast secret scan running on diff/source at the start of the pipeline; keep security checks needing built artifacts or environments at the appropriate step. Exposed secrets still require rotation/revocation.

### Scenario C — All Tests Run in Parallel

After switching all integration tests to run concurrently, the shared database gets overloaded and flakiness rises.

**Question:** Why didn't "running more in parallel" make the pipeline better?

**Hint:** Jobs contend over shared resources. Cap concurrency, isolate databases/schemas or group by resource, and measure wall-clock time alongside flaky rates.

### Scenario D — Skipped Job Still Shows Green

Compilation fails so integration tests get skipped, yet the CI UI shows one overall green checkmark for the stage.

**Question:** What is the danger?

**Hint:** Viewers assume integration ran and passed. Clearly display failed/skipped/not run statuses and evaluate gates under a transparent policy.

### Scenario E — Coverage Gate Drives Superficial Tests

A team sets a 90% line coverage threshold. Developers add tests calling getters and setters to bump percentages without checking business outcomes.

**Question:** What is the gate optimizing, and what is missing?

**Hint:** Coverage measures executed code, not whether expectations are right. Focus on test oracles, critical branches, errors, and side effects; treat coverage as a signal rather than the sole goal.

### Scenario F — PR Modifies Connection Pool

A PR changes maximum pool size and queue timeout. Unit tests stay green, yet integration tests generate no load and performance tests run only monthly.

**Question:** What checks should be added before release?

**Hint:** Representative load and resilience testing measuring queue wait, connection utilization, timeouts, and p95/p99; gate strictness depends on SLOs and change risk.

### Scenario G — Security False Positive

SAST flags a critical finding, yet the reviewer believes code cannot reach that branch. The author wants to ignore it immediately.

**Question:** What is needed before granting an exception?

**Hint:** Inspect data flow, trigger conditions, configuration, confidence, and version scope. If confirmed false positive, record rationale, owner, and policy-compliant exception tracking; never disable the whole rule arbitrarily.

### Scenario H — CI Results Belong to an Older Commit

A PR is green, then the author pushes another commit changing dependencies. The platform still displays the prior jobs as successful.

**Question:** Can it merge immediately?

**Hint:** Not if results do not apply to the final revision. Required gates must re-run or be verified on the exact commit/combined code actually merging.

---

**Key Takeaways:** Organize quality gates around **fast feedback first, deep verification later**, grounded in real cost and dependencies. Put formatting, config, secrets, and compilation early; use unit tests and static analysis to catch bugs close to logic; follow with integration, contract, E2E, and performance checks where scope/risk warrants. Parallelize independent steps under control, distinguish **pass, fail, skipped, and not run**, and define clearly which gates block. A strong pipeline helps teams **learn early what is wrong, understand why it is wrong, and hold proper evidence before merging or releasing**.
