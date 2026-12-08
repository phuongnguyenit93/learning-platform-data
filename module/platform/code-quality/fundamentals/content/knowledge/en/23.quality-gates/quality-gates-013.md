# Adjusting the Process When Check Costs Exceed Feedback Value

A team runs a pipeline taking nearly an hour per pull request. Most runs fail over formatting errors, unused imports, or tiny unit tests—mistakes a developer could catch in seconds locally. Meanwhile, vital integration checks sit pushed to the very end, where results take ages to arrive. The team invested heavily in automation, yet **wait times climbed without corresponding gains in feedback quality**.

Another team drops slow tests from pull requests to get faster green builds. Within weeks, database compatibility bugs and retry errors surface only after merging. They cut runtime, yet also cut the evidence protecting the system.

Both cases show that optimizing verification is not simply **making pipelines as short as possible**. Balance check costs against the informational value each check brings, while protecting critical behaviors and risks.

In the **CODE_QUALITY_FUNDAMENTALS** module, we explore attributes determining whether source code is **reliable, understandable, and changeable**. In the **Quality Gates** chapter, this lesson explains how to **adjust the process when check costs exceed feedback value**: measuring true costs, tiering checks, selecting by impact scope and risk, improving execution, keeping comprehensive verification at the right milestones, and ensuring optimizations never sacrifice required evidence.

## Learning Objectives

After this lesson, you can:

- Identify all cost components of a verification process: execution time, queue time, CI resources, diagnosis time, and test maintenance.
- Distinguish **slow yet high-value checks** from costly checks yielding little actionable signal.
- Organize fast, intermediate, and comprehensive feedback loops by risk level and change scope.
- Use bounded test impact analysis, knowing when to widen scope or run full suites.
- Apply caching, parallelism, test sharding, and data isolation without hurting result reliability.
- Track flaky tests, retries, feedback times, and escaped defects to evaluate pipeline health itself.
- Design responsible quality gates and exceptions without silently dropping vital checks to hit speed targets.

## 1. Check Costs Include More Than Execution Time

When teams say "the pipeline is too slow," they often look at job minutes. Real costs span several other components:

| Component | Examples | Impact |
| --- | --- | --- |
| **Execution time** | Duration of unit suite, integration tests, SAST | Increases required runners and time to results |
| **Queue time** | Jobs waiting for runners or DB environments | Developers wait before tests even begin |
| **Developer context-switch cost** | Waiting for pipeline completion to learn of trivial errors | Breaks focus and lengthens fix loops |
| **Diagnosis time** | Hard-to-read logs, flaky tests, suite-only failures | Inflates effort to find root causes |
| **Maintenance cost** | Complex fixtures, dependent environments, duplicate tests | Every product change forces editing many tests |
| **Infrastructure cost** | Runner CPU/RAM, ephemeral DBs, artifacts, caches | Raises CI operational expenses |
| **Escaped-defect cost** | Late bug discovery, rollbacks, customer support | Often dwarfs prior verification costs |

Thus, a 15-minute pipeline is not necessarily cheaper than a 25-minute one. If the 15-minute pipeline flakes often and demands 20 minutes of diagnosis, total cost can be higher. Conversely, a 40-minute performance check can be well worth keeping before releasing a high-risk payment system.

### What Gives Feedback Its Value?

A check carries high value when it:

- Catches a bug class hard for other checks to detect.
- Feeds back early enough to fix bugs right where changes were made.
- Pinpoints location, conditions, and causes clearly for diagnosis.
- Protects key contracts or mitigates high-impact risks.
- Produces stable, reproducible, team-trusted results.

A super-fast test whose assertions check nothing has low value. A slow test catching data-destroying migrations can carry high value. **Do not rank checks solely by runtime seconds.**

## 2. Defining Target Feedback Times

Teams need to decide **when they need each kind of signal**. Not every result must arrive in seconds, yet simple mistakes should surface early.

A reference tiering model:

| Check Loop | Timing | Examples | Feedback Target |
| --- | --- | --- | --- |
| **Local fast feedback** | While coding | Format, compile, small unit tests, fast lint | Seconds to minutes per project |
| **Pull request fast gate** | On opening/updating PR | Build, relevant unit suite, new-code checks | Early enough to fix before deep review |
| **PR extended checks** | Pre-merge or risk-triggered | Integration, contract, SAST/SCA, migration tests | Tolerate longer duration when evidence is vital |
| **Full regression** | Scheduled, pre-release, or wide changes | Full suite, compatibility, end-to-end | Broader coverage, unnecessary on every save |
| **Performance/resilience** | Scheduled, pre-release, or infra changes | Load, stress, failover, chaos in safe environments | Informs load and recovery decisions |
| **Post-deploy verification** | Staging/canary/production | Smoke, telemetry, reconciliation, health checks | Catches post-deployment drift |

Specific minute targets depend on runner capacity, project size, and team needs. This table is a **tiering model**, not a promise that every project must hit fixed minute marks.

### Fast Loops Do Not Replace Comprehensive Loops

Running only unit tests tied to edited files can miss:

- Other callers using the same API.
- Dependencies wired via reflection or dependency injection.
- Schema edits affecting other services.
- Shared serializer/event contracts.
- Config, permissions, or resources resolved at runtime.

Therefore, selective testing needs **scope-expansion and fallback rules**. Full suites must still run on schedules, pre-release, or when changes have broad impact.

~~~text
               CODE CHANGE
                   |
                   v
            Determine scope
                   |
                   v
        Local fast checks / unit
                   |
                   v
       Impact-based PR checks
                   |
           +-------+-------+
           |               |
      Clear scope       Broad, ambiguous,
      and low risk      or sensitive scope
           |               |
           v               v
    Related tests      Expand suite /
    + contracts        full regression
           |               |
           +-------+-------+
                   |
                   v
           Risk-based gate
                   |
                   v
       Full / release / operations
~~~

## 3. Selecting Checks by Change Scope and Risk

**Test impact analysis** finds tests likely affected by a change using relationships among files, modules, dependencies, APIs, and tests. This cuts runtime, yet is safe only when dependency graphs and selection rules are sufficiently reliable.

### Changes Suitable for Narrow Scope

- Editing a pure function without altering signatures or external dependencies.
- Updating UI display text without touching logic or contracts.
- Editing documentation or comments not used as code-generation inputs.
- Changes inside modules with clear boundaries and test mappings.

Even these cases still require compilation and basic team-mandated hygiene checks.

### Changes Calling for Expanded Scope

| Change Type | Why Broader Testing Is Needed? |
| --- | --- |
| Public API or event schema | Other callers and consumers may be affected |
| Database schema, queries, transactions | Historical data, isolation, and migrations can shift behavior |
| Authentication/authorization | Access rules span many endpoints and tenants |
| Serialization, reflection, DI | Usage links do not always show in direct imports |
| Shared libraries or domain models | Many modules depend on the same contract |
| Build scripts, compilers, plugins | Build/test scope can change across the entire project |
| Retries, caches, concurrency | Timing- and shared-state-dependent bugs |
| Dependencies with advisories or major bumps | APIs, runtime behavior, and security risks may shift |

### When Should You Not Trust Test Selection?

Expand to the full suite when:

- Dependency graphs are incomplete or unverified.
- Code relies on reflection, dynamic dispatch, plugins, or runtime-generated class/config names.
- Shared interfaces change without identifying all consumers.
- Prior runs caught bugs outside the selector's predicted scope.
- A sensitive module carries high consequences despite a small diff.
- Selectors cannot determine impact or metadata is inconsistent.

**Unknown impact does not mean zero impact.** For high risk, err on the side of broader runs or specialist review.

### Calibrating Test Selection with Full Runs

If using test impact analysis, periodically compare:

1. Tests proposed by the selector.
2. Tests actually run in the full suite.
3. Bugs caught only in omitted tests.
4. Dependency or config shifts altering impact edges.

If full runs catch a bug inside a test the selector omitted, investigate **why the impact graph missed it**, fix mappings, or widen policy. Never merely add a manual one-off override for that test while continuing to trust a broken selector.

## 4. Java Example: Tagging Tests for Appropriate Feedback

Suppose a Java project has a shipping fee policy. Pure fee unit tests need no database; verifying callers and repositories needs integration; load tests need a dedicated environment.

JUnit 5 supports **tags** to categorize tests. Tags are metadata; annotations alone do not build pipelines or decide which tests run.

### Fast Unit Tests

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("fast")
class DeliveryFeePolicyTest {
    private final DeliveryFeePolicy policy = new DeliveryFeePolicy();

    @Test
    void standardDeliveryIsFreeAtThreshold() {
        assertEquals(
            0,
            policy.calculateFee(500_000, DeliveryType.STANDARD)
        );
    }

    @Test
    void expressDeliveryKeepsItsFeeAboveThreshold() {
        assertEquals(
            30_000,
            policy.calculateFee(600_000, DeliveryType.EXPRESS)
        );
    }
}
~~~

### Slower Integration Tests

A `CheckoutFeeIntegrationTest` can carry `@Tag("integration")` and use project fixtures to:

1. Initialize a test database with the matching schema version.
2. Create a STANDARD delivery order with a 500,000 VND subtotal.
3. Invoke the checkout flow through real services and adapters.
4. Read the persisted record, asserting shipping fee equals 0 and order state matches contract.
5. Clean up data/resources post-test so parallel runs do not collide.

This describes the integration test's goal, not fixture implementation code. Projects may use test containers or suitable integration environments; what matters is exercising **the boundary needing verification** rather than merely calling the pure policy function again.

### Selecting Test Groups in the Pipeline

In Gradle or Maven, filtering by tag requires build configuration. Conceptual commands:

~~~bash
# Gradle example: run test task configured to include only tag fast
./gradlew test -PtestGroup=fast

# Maven example: run configured profile for integration group
./mvnw verify -Pintegration
~~~

`testGroup` and profile `integration` here **are illustrative config names**, not built-in Gradle/Maven defaults. Projects must declare matching tasks/profiles, tag include/exclude rules, and result aggregation. Without build wiring, adding `@Tag("fast")` does not make build commands run fewer tests.

## 5. Optimizing via Parallelism and Test Sharding

**Parallel execution** runs independent jobs or tests concurrently. **Sharding** splits a test set across multiple runners.

For instance, 300 independent tests can split into three groups by estimated duration. However, gains materialize only when tests **do not contend over shared resources** or are properly isolated.

### Conditions for Parallelism to Help

- Each test owns isolated data or partitioned records.
- Tests do not depend on execution order.
- Shared files, ports, queues, DB schemas, and accounts are isolated.
- No mutable static variables or uncontrolled stateful singletons.
- Tests enforce sensible timeouts and clean up on failure.
- Logs capture enough shard/test identity for investigation.

If two tests update the same row or share one temp directory, running in parallel spawns flaky tests. Adding runners can then make pipelines **slower and less reliable**.

### Sharding Must Never Drop Tests

When splitting tests by class name or hash, verify:

- Every mandatory test maps to exactly one shard.
- Adding/deleting/renaming tests updates distribution.
- Failing tests in any shard can be traced and re-run individually.
- Aggregated status passes only when **all required shards** pass.
- Timeouts or lost runner connections stay distinct from passed tests.

Never equate "no result" with "pass."

## 6. Using Caches to Cut Repetition Without Losing Reproducibility

Caching dependencies, build outputs, or test fixtures cuts CI time, provided keys and invalidation rules are sound.

| Cache Type | Keys or Conditions to Include | Risk When Misconfigured |
| --- | --- | --- |
| Dependency cache | Lockfiles, wrapper, repositories, platform | Uses wrong dependency versions or stale artifacts |
| Build cache | Task inputs, compiler, plugins, relevant env vars | Reuses outputs built from different inputs |
| Docker/image cache | Base image, package locks, build definition | Image mismatches current config |
| Test data cache | Schema version, fixture data, test code | Stale data causes false greens or cross-test coupling |
| Analysis cache | Commit, ruleset, scope, analyzer version | Misses new findings due to invalid cache |

A safe rule is **caches optimize reproducible work; they must never become the sole source of truth**. When doubting a cache, support clean runs or targeted invalidation for comparison.

For dependencies, lockfiles or version pinning ensure local and CI fetch identical libraries. For build caches, ensure tasks declare all inputs/outputs; if a task reads an undeclared environment variable, caching can return stale results.

## 7. Cutting Diagnosis Time, Not Just Execution Time

A failing test has low value if logs only print `FAILED` without context. Teams can improve by:

- Printing expected/actual values, inputs, and scenario names clearly.
- Retaining relevant logs, traces, artifacts, and environment versions.
- Organizing tests by suite/module to narrow blame quickly.
- Surfacing the first failing test and tests skipped due to dependencies.
- Using unique data IDs and trace IDs in integration tests.
- Separating product bugs, test bugs, environment errors, and runner faults.
- Preserving retry history without overwriting initial failures.

Example:

~~~text
Test: standardDeliveryIsFreeAtThreshold
Commit: <commit-id>
Input: subtotal=500000, type=STANDARD
Expected: fee=0
Actual: fee=20000
Environment: JDK, OS, timezone, build revision
Result: FAILED
~~~

This helps spot the threshold bug far faster than a line saying "unit suite failed." Never log secrets, personal data, or sensitive payloads in test artifacts.

## 8. Flaky Tests and Retries: Do Not Buy Time by Losing Trust

Unstable tests fail then turn green on re-run without code edits. Common causes:

- Relying on real clocks, default timezones, or locales.
- Sharing databases, files, or static state across tests.
- Waiting with `Thread.sleep()` instead of completion signals.
- Using uncontrolled networks or external services.
- Relying on execution order or scheduling.
- Overly tight timeouts or unstable runner resources.

Retries can help confirm transient faults, yet **a green test after retry never erases the first red result**.

### Responsible Retry Policy

1. Preserve first-run results and logs.
2. Bound retries to defined scenarios, never looping endlessly.
3. Separate infrastructure errors from test/product bugs using evidence.
4. For flaky behavior, file a fix task with owner and deadline.
5. If quarantining, record scope, rationale, risk, and exit criteria.
6. Never leave critical tests quarantined indefinitely without explicit risk acceptance.

For payment, authorization, or migration checks, think carefully before temporarily lifting gates. Use alternative checks or rollout limits rather than assuming multiple retries make results trustworthy.

## 9. Evaluating the Value of a Check

To decide whether to keep, re-tier, optimize, or retire a test, ask:

| Criterion | Question |
| --- | --- |
| **Detection power** | Does the test catch a specific bug class hard for others to catch? |
| **Impact if dropped** | If omitted before merge/release, what consequences follow? |
| **Relevance frequency** | How often does this component change or get used? |
| **Stability** | Do results repeat consistently under identical conditions? |
| **Diagnosability** | When failing, can teams pinpoint root causes? |
| **Total cost** | What are runtime, queue, maintenance, infra, and investigation costs? |
| **Uniqueness** | Does it guard a contract unverified elsewhere? |
| **Oracle trustworthiness** | Are expectations independent of implementation and tied to requirements? |

### Illustrative Decision Matrix

| Detection Value | Low Cost | High Cost |
| --- | --- | --- |
| **High** | Keep in fast loop where suitable | Optimize execution or move to broader tier; keep before needed release milestones |
| **Low** | Consider merging, retiring, or sharpening assertions if redundant | Check whether still needed, flaky, or guarding rare yet catastrophic risks |

Never decide solely via the matrix. A check that rarely fails yet prevents data loss or unauthorized access remains high-value. Weigh **impact and risk**, not just red-run frequency.

## 10. Measuring Process Optimization Effectiveness

Before and after changing pipelines, measure with consistent definitions:

| Metric | Meaning | Caution |
| --- | --- | --- |
| **Feedback latency p50/p95** | Median and tail time to results | Do not report only averages when slow jobs exist |
| **Queue time** | Wait time for runners | Often an infra capacity issue rather than test cost |
| **Execution time** | Actual job run duration | Parallelism cuts wall-clock time while potentially raising runner-minutes |
| **Runner-minutes / PR** | CI compute consumed | Include retries and failed jobs |
| **Flaky rate** | Share of unstable test outcomes per team definition | Separate flaky tests from infra errors |
| **Mean time to diagnose** | Time to identify cause after failure | Depends on log quality and classification |
| **Escaped defects** | Bugs caught post-gate or post-release | Requires denominators, usage volume, and detection context |
| **Gate bypass / quarantine** | Exception rate in process | Low counts do not prove every exception is justified |

Illustrative measurement table:

| Metric | Before Optimization | After Optimization |
| --- | ---: | ---: |
| PR feedback p50 | 32 minutes | 14 minutes |
| PR feedback p95 | 58 minutes | 29 minutes |
| Runner-minutes / PR | 74 | 62 |
| Flaky test rate | 4.0% | 1.5% |
| Full suite pre-release | Yes | Yes |
| Access-control integration tests | Yes | Yes |

These numbers merely illustrate reporting structure. Before declaring success, confirm matching PR scopes, runner configs, flaky definitions, run counts, and required test types. If faster times came from dropping integration tests, lower duration is not proof of a better process.

### Faster Feedback Can Raise Total Compute Cost

Suppose a team parallelizes a long test across many runners on every PR. Wall-clock time shrinks while runner-minutes and infra spend rise. That can still be a smart trade-off if it saves many developers' wait time while keeping vital evidence—just report both sides openly.

Conversely, selective tests cut runner-minutes yet raise missed-dependency risk. Watch bugs caught in full suites or post-merge to calibrate selection.

## 11. Re-Tiering Tests Without Lowering Protection

Slow tests need not be deleted. Options:

- Replace redundant E2E tests with smaller-scope contract/integration tests, provided contracts remain fully guarded.
- Keep representative smoke tests on PRs, running full E2E on schedule or pre-release.
- Run performance tests in dedicated environments on performance-related edits or release milestones.
- Run full SAST/SCA on schedule while keeping fast checks on new code and changed dependencies.
- Split migration tests into a dedicated suite mandatory whenever schemas or related queries change.
- Run tests by module and dependency graph, falling back to full suite when impact is uncertain.

Re-tiering works only if **protection is not missing at the milestone where it is needed**. Moving a public-endpoint authorization test to nightly runs opens a long window between merge and detection. Assess the risk of that gap.

### Redundant Tests Can Shift to Smaller Tiers

Many E2E tests often traverse identical business logic with slight input variations. When they fail over the same small rule, move portions to unit/contract tests while keeping a few E2E tests guarding integration paths. Do so only when:

- Unit/contract tests truly assert the contract needing protection.
- Adapters and critical call paths keep integration coverage.
- Behaviors tied to config, auth, transactions, or serialization are not dropped.
- Post-migration results are reviewed and compared against the old suite within scope.

**Never treat the test pyramid as rigid law** forcing every system to have more unit tests than integration tests. Architecture and risk dictate the right mix.

## 12. Quality Gates After Optimization

An effective gate specifies:

1. **Which checks are mandatory on every PR?** E.g., compile, core unit suite, secret scan, and review.
2. **What triggers broader checks?** Schema, public API, auth, concurrency, dependencies, build config.
3. **Which checks are mandatory pre-release?** Full regression, migrations, performance, or resilience per system.
4. **Which outcomes block merge?** Mandatory test failures, confirmed findings at defined risk levels, missing reviews.
5. **Who approves exceptions?** System owners or authorized roles per process.
6. **When do exceptions expire?** Ticket, owner, compensating checks, and review date.

### Illustrative Policy Examples

| Situation | Checks/Gates |
| --- | --- |
| Edit pure function in small module | Format, compile, relevant unit tests, and module suite |
| Change public API | Unit + caller/consumer contract tests, compatibility review |
| Change schema or query | Migration/integration tests on matching database |
| Change authentication/authorization | Positive/negative permission tests across HTTP and repository boundaries |
| Change retries/transactions/concurrency | Failure-state, retry, idempotency, and contention tests |
| Change build tools or core dependencies | Full build, dependency/security checks, and broad suite |
| Prepare release | Full regression and risk-targeted specialized checks |

Policies must be codified into **required checks and branch protection rules** on the repository platform. Writing policies in docs while platforms allow merges when mandatory jobs fail leaves gates unenforced.

## 13. Exceptions When Verification Costs Truly Exceed Capacity

Sometimes external services are down, runners starve, or test environments cannot be recreated. Teams may need temporary exceptions, managed as **accepted risks**, never passing outcomes.

Minimum record:

| Field | What to Record |
| --- | --- |
| Exempted check | Exact job/test/rule and commit |
| Cause | Evidence of environment outage or abnormal cost |
| Unverified scope | Which behaviors, adapters, or risks lack evidence |
| Approver | Owner authorized to decide |
| Compensating measures | Alternate tests, specialist review, staging, or rollout limits |
| Expiration | Review date or termination condition |
| Remediation action | Specific owner and ticket |

Never waive high-impact checks simply because they slow PRs. Adjust run schedules, improve environments, or split tests; if no alternative evidence exists, consider delaying merge/release.

## 14. Process for Adjusting an Overly Expensive Pipeline

An improvement loop can proceed in order:

1. **Establish baseline:** measure feedback p50/p95, queue time, execution time, runner-minutes, flaky rate, and defect classes caught.
2. **Find bottlenecks:** which jobs take longest, which tests flake, where runners queue, or where setup costs spike?
3. **Assess value:** what contract does the test protect, do other tiers cover it equally, what if missed?
4. **Pick interventions:** optimize fixtures, caches, parallelism, sharding, test selection, tiering, or better logs.
5. **Keep fallbacks:** maintain clean runs/full suites and fall back when selection is uncertain.
6. **Pilot narrowly:** compare similar PRs, configs, and sufficient observation windows.
7. **Check side effects:** did runner-minutes, flakiness, escaped bugs, gate bypasses, or diagnostics worsen?
8. **Tune policy:** keep beneficial changes; revert if speed gains increased risk or investigation costs.
9. **Document:** update owners, metric definitions, full-suite schedules, and active exceptions.

Avoid changing many variables simultaneously if you want to know which change actually helped. Moving integration tests, swapping runners, and upgrading JDKs at once obscures before–after comparisons.

## 15. Case Study Exercise

A team's PR pipeline shows average metrics:

| Job | Runtime | First-Failure Rate | Notes |
| --- | ---: | ---: | --- |
| Format + compile | 2 min | 3% | Mistakes usually catchable locally |
| Unit suite | 7 min | 8% | Includes key boundary tests |
| Integration suite | 24 min | 5% | Some DB tests flaky |
| Full end-to-end | 31 min | 1% | Many tests traverse identical checkout logic |
| SAST + SCA | 10 min | 2% | Findings require risk-based triage |

The team proposes removing the integration suite and full end-to-end from PRs, running them nightly only to speed up feedback.

**Question A.** Can this proposal be accepted based solely on the 74-minute sum? Why?

**Question B.** Which checks should remain in the PR loop, and what conditions should trigger broader suites?

**Question C.** What should be investigated before concluding the integration suite is expensive due to poor test quality?

**Question D.** How can end-to-end runtime drop while retaining checkout protection evidence?

**Question E.** Propose metrics to evaluate pipeline changes after a trial period.

### Suggested Answers

**A.** Not yet. Total duration does not show whether jobs run sequentially or in parallel, queue time, runner-minutes, bug classes each suite catches, or impact if removed. DB integration tests may guard migrations/transactions; E2E may be sole proof for certain checkout paths. Assess value before re-tiering.

**B.** Keep format/compile, unit suite, and high-value fast checks; SAST/SCA should cover new code/changed dependencies per policy. Integration tests must run when DB, transactions, adapters, or checkout change; E2E can run a representative subset pre-merge with full suites scheduled/pre-release, provided vital contracts stay guarded where needed.

**C.** Inspect which tests flake, whether fixtures share a DB, whether setup repeats unnecessarily, whether data is isolated, whether logs suffice, whether runners lack resources, and whether DB versions stay consistent. Separate infra errors from product bugs before retiring tests.

**D.** Identify which E2E tests genuinely verify cross-layer contracts; move redundant combinations to unit/contract/integration tests with independent oracles; keep representative E2E for core checkout flows and critical boundaries. Trim E2E only after reviewing remaining evidence coverage.

**E.** Measure feedback p50/p95, queue time, execution time, runner-minutes/PR, flaky rate, diagnosis time, retry counts, gate bypasses, and post-merge checkout bugs per suitable transaction volume. Record PR scope, runner config, observation window, and sample limits for interpretation.

## Key Takeaways

**Adjusting the verification process means optimizing cost to get valuable feedback, not stripping out slow checks at all costs.** Local loops catch errors quickly; pre-merge keeps necessary change evidence; full regression, specialized testing, and post-deploy observability guard broader risks.

Measure wait times, resources, stability, and escaped defects; choose tests by blast radius and consequence; optimize with caching, parallelism, sharding, or test selection only while results stay trustworthy. When scope is unclear or risk is high, widen verification. **A good pipeline does not merely run faster: it gets the right information to the team sooner while preserving the evidence needed to change software safely.**
