# Distinguishing the Role of Tools from Quality Criteria

> **Chapter:** Automated Checks  
> **Module:** Code Quality Fundamentals (`CODE_QUALITY_FUNDAMENTALS`) — understanding the properties that determine whether source code is reliable, understandable, and easy to change.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **quality criteria** (what the system must satisfy), **check rules** (what can be verified), and **tools** (means of gathering evidence).
2. Accurately explain the roles and limits of formatters, linters, static analysis, type checking, automated tests, coverage metrics, dependency scanners, security tools, performance tools, and CI.
3. Read a "green build" result in context: **which checks actually ran, with what scope and assumptions**, instead of concluding "the codebase has zero bugs."
4. Translate vague goals like "maintainable," "secure," or "fast enough" into **verifiable contracts**, appropriate evidence, and remaining risks.
5. Handle warnings, false positives, false negatives, quality thresholds, and controlled exceptions without turning metrics into the sole target.
6. Design an automated checking workflow with **timely feedback**, diagnostic clarity, and risk-based release decisions paired with human verification where machines cannot conclude.

## 1. Tools are means; quality is the target

A Java team configures a formatter, Checkstyle, unit tests, and a dependency scanner. The CI pipeline reports success. After release, the API miscalculates discounts for customers whose order equals **exactly** the discount threshold.

This situation does not necessarily mean the tools malfunctioned. Each may have done precisely **what it was designed and configured to do**:

- The formatter kept code layout compliant with formatting rules.
- The linter enforced a set of style or structural rules.
- The compiler verified syntax and type validity.
- Unit tests checked the cases and expectations that were written.
- The dependency scanner matched libraries against known risk feeds.

No tool knows on its own that **exactly 1,000,000 VND must also receive the 10% discount**, unless that specification is expressed through tests, contracts, or suitable checks.

**Quality criteria** are requirements on code or system behavior the team needs to protect: correctness, reliability, security, readability, modifiability, performance, resource efficiency, operability, and more. **Checking tools** supply signals that part of a criterion is met, yet signals must be interpreted by **tool scope and the rules that actually ran**.

> **"Accepted by tools" does not mean "meets all quality criteria."** Conversely, an automated warning does not automatically prove code has a real bug; verification and context-aware decisions are required.

### Three layers not to conflate

| Layer | Question | Example |
| --- | --- | --- |
| **Quality goal** | What property should the system have? | Customers are not charged the wrong amount |
| **Verifiable criterion / contract** | What does "right" mean, and in what scope? | VIP orders of 1,000,000 VND or more receive a 10% discount under the confirmed rounding rule |
| **Evidence and tools** | How do we measure or check it? | JUnit verifies exact threshold, boundaries, and large amounts; integration tests verify the amount sent to the payment gateway |

Tools are chosen **after** understanding what needs protection, not the other way around. Simply "having tool A available" does not turn whatever A measures into the complete definition of quality.

## 2. From vague goals to verifiable criteria

Phrases like "clean code," "secure system," and "fast API" are helpful for direction but insufficient for designing checks.

Clarify:

1. **Subject:** which method, module, API, dataset, pipeline, or user journey?
2. **Expected behavior:** what is allowed, required, or forbidden?
3. **Conditions:** which inputs, states, load, permissions, environment, and versions?
4. **Observation boundary:** where can outputs, side effects, or violations be verified?
5. **Evidence:** which tests, static rules, reviews, benchmarks, or telemetry answer the question?
6. **Limits:** what remains unchecked, or which assumptions does the result depend on?
7. **Handling:** who investigates, fixes, temporarily accepts, or updates rules when issues surface?

Examples translating goals into criteria:

| Goal | Clearer criterion | Appropriate evidence |
| --- | --- | --- |
| "Prices are calculated right" | Totals and discounts follow policy at thresholds, negatives, large numbers, and rounding | Unit tests, property/boundary tests; integration tests at payment boundary |
| "API is secure" | Users can only read orders belonging to their permissions and valid tenant | Negative authorization tests via API and DB, policy review |
| "Code is readable" | Names show units and roles; error contracts are consistent | Formatter/linter assist partially; code review and convention examples |
| "Reliable on failure" | Timeouts are not mistaken for not-found; retries do not duplicate transactions | Unit/component tests, fault injection, integration tests |
| "Fast enough" | p95 latency stays under agreed threshold at defined load and error rate | Load tests with clear workload, metrics/tracing |
| "No dependencies above risk threshold" | Dependencies checked against advisories and concrete handling policies | SCA/SBOM, impact scope inspection, and patch verification |

Threshold numbers must come from product requirements and context; **no single coverage percentage, warning count, or p95 target fits every project**.

## 3. Map of tool groups and their limits

| Tool / control group | Strong at detecting or enforcing | Typically **does not** prove |
| --- | --- | --- |
| **Formatter** | Layout, whitespace, imports per config | Algorithm correctness, data safety, sound architecture |
| **Linter/style checker** | Naming conventions, structure, certain error-prone patterns | Full fulfillment of business contracts |
| **Compiler/type checker** | Syntax, types, valid calls per language rules | Non-null data at all boundaries, proper business error handling |
| **Static analysis** | Analyzable bug patterns, data flows, and rule violations | All execution paths and all risks are covered |
| **Unit/component tests** | Logic or component behavior on chosen inputs | Real databases, networks, configs, and clients behave rightly |
| **Integration/contract tests** | Communication, schemas, mapping, real constraints | All loads, concurrency states, or user flows |
| **E2E tests** | Journeys across multiple configured components | All boundary values and all infrastructure failures |
| **Coverage/mutation tools** | Executed code regions; test ability to catch certain synthetic faults | Absolute proof of correctness or zero bugs |
| **SAST/secret scanner** | Security risk patterns in code, signs of secrets committed to repo | All business-logic flaws or zero secret exposure |
| **SCA/dependency scanner** | Libraries, versions, advisories, and component policies | Whether runtime risk is exploitable or the system is safe |
| **Benchmark/profiler/load tools** | Local cost, hot paths, latency, throughput, saturation | Business correctness or uniform performance across environments |
| **CI/quality gate** | Running configured steps automatically and blocking preset conditions | Unconfigured steps were also checked |

**One tool can support multiple criteria**, and an important criterion often needs multiple sources of evidence. Never choose a tool merely by a "code quality" label; inspect **which rules are enabled, what results are observed, and what gaps remain**.

### Correct relationship diagram

~~~mermaid
flowchart TD
    Q["Quality goal"] --> C["Clear contracts / criteria"]
    C --> R["Risks and cases to verify"]
    R --> T["Matching tools + tests + review"]
    T --> E["Results and evidence"]
    E --> D{"Sufficient for current decision?"}
    D -->|"Yes"| A["Accept within verified scope"]
    D -->|"No"| G["Add checks / clarify criteria"]
    G --> R
    E -. "Does not guarantee all bugs found" .-> L["Remaining risks"]
~~~

A green dashboard is only part of the **"Results and evidence"** node, not the final destination of the diagram.

## 4. Formatters and linters: reducing noise, not replacing design

A team-selected Java formatter standardizes spaces, line breaks, and presentation choices. When IDEs and CI share the same config, pull requests provoke fewer formatting debates.

A linter or style checker adds rules: variable naming, import layout, banning certain constructs, avoiding confusing patterns. However:

~~~java
static long applyVipDiscount(long subtotalVnd, boolean vip) {
    if (vip && subtotalVnd > 1_000_000L) {
        return subtotalVnd - subtotalVnd / 10;
    }
    return subtotalVnd;
}
~~~

This snippet can **be formatted cleanly, compile, and pass many style rules**. Yet if policy grants discounts from **1,000,000 VND and up**, `>` must be `>=`. No formatter possesses that knowledge.

### When formatters/linters genuinely help

- Reduce meaningless diffs during review.
- Help newcomers learn common repository conventions.
- Catch repetitive violations automatically before reviewers spend time.
- Establish shared rules on layout and error-prone patterns.

### When misapplication can hurt

- Reformatting thousands of files inside a critical bug-fix PR, hiding behavioral edits in massive diffs.
- Enforcing rigid method-length caps that force splitting a cohesive algorithm into fragments just to clear warnings.
- Banning all exceptions or all `Optional` usage regardless of individual API semantics.
- Auto-renaming public fields to fit style while breaking JSON or SDK contracts in use.

**Principle:** standardize presentation automatically where feasible, while **judging design quality by actual purpose and contracts**, not by "zero linter reds."

## 5. Compilation and static analysis: evidence within the tool's model

The Java compiler checks syntax, static types, and many language rules. Static analyzers use ASTs, bytecode, or data-flow analysis to flag risk patterns. These signals are valuable because they do not require running the full application.

Issues potentially detected or warned about, depending on config and tool capabilities:

- Potentially null references, assignments, or return values violating nullability annotations.
- Resources left unclosed on certain execution paths.
- Conditions seeming always true/false, unreachable code.
- Common erroneous API usage or comparison patterns.
- Security risk patterns such as untrusted data reaching sensitive APIs.
- Architectural dependencies violating module rules.

Yet analysis models have limits: reflection, dynamic dispatch, native code, runtime configuration, external libraries, live data, and distributed behavior can leave analyses incomplete or imprecise.

### Type-valid code can still violate contracts

~~~java
static boolean canReadOrder(
        String actorId,
        String ownerId,
        boolean isLoggedIn
) {
    return isLoggedIn; // Wrong if contract also requires actorId == ownerId.
}
~~~

This snippet compiles; all types are right. Yet **authentication** was confused with **object-level authorization**. A generic static rule struggles to prove this is a bug without policy models, contracts, or corresponding tests.

Certain policy checks can be automated via targeted rules, yet never assume a generic static analyzer grasps all ownership and permission semantics in an application.

### A warning is not a proven bug

A warning can be:

- **True positive:** accurately identifies a meaningful issue.
- **False positive:** the tool's model flags a risk, yet real contracts make that path impossible or otherwise mitigated.
- **False negative:** a real bug exists yet goes undetected.
- **Missing config/scope:** the tool did not scan the relevant file, module, version, or bug class.

If a tool reports nothing, the accurate conclusion is **"no violations detected under the executed config and scope,"** not "all bugs have been eliminated."

## 6. Automated testing: hypotheses and expectations matter more than test counts

A test written from a **wrong specification** can pass and cement a bug. A test without assertions can raise test counts or coverage without verifying important outcomes.

Complete Java example for an **illustrative** pricing policy:

- Total amount is an integer in VND and non-negative.
- VIP customers with subtotals from **1,000,000 VND and up** get 10% off.
- Discount equals integer division `subtotal / 10`.
- Remaining amount is non-negative across valid inputs.

~~~java
final class VipPricing {
    private static final long VIP_THRESHOLD_VND = 1_000_000L;

    private VipPricing() {}

    static long amountDueVnd(long subtotalVnd, boolean vip) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        if (vip && subtotalVnd >= VIP_THRESHOLD_VND) {
            return subtotalVnd - subtotalVnd / 10;
        }

        return subtotalVnd;
    }
}
~~~

JUnit 5 tests:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class VipPricingTest {
    @Test
    void vipAtThresholdReceivesDiscount() {
        assertEquals(900_000L,
                VipPricing.amountDueVnd(1_000_000L, true));
    }

    @Test
    void vipBelowThresholdDoesNotReceiveDiscount() {
        assertEquals(999_999L,
                VipPricing.amountDueVnd(999_999L, true));
    }

    @Test
    void nonVipNeverReceivesVipDiscount() {
        assertEquals(1_500_000L,
                VipPricing.amountDueVnd(1_500_000L, false));
    }

    @Test
    void usesTheSpecifiedIntegerRoundingRule() {
        assertEquals(900_005L,
                VipPricing.amountDueVnd(1_000_005L, true));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> VipPricing.amountDueVnd(-1L, true));
    }
}
~~~

If a developer edits `>=` to `>`, the exact-threshold test will catch it. **The decisive factor is not JUnit understanding the business domain**, but the test author encoding the requirement into accurate inputs and expectations.

### Evidence from this suite has limits

Tests confirm the formula on chosen cases. They **do not prove**:

- Line items were summed accurately without overflow before reaching `VipPricing`.
- Monetary units sent to the payment gateway match.
- Actual product promotion rules were specified accurately.
- The API checks customer/tenant permissions.
- Behavior under high load, DB outages, or concurrent operations holds.
- All valid values outside tested cases work.

When risks sit in databases, serialization, message brokers, or gateways, use **integration/contract tests**; when risks span multi-component journeys, use representative **E2E tests**. Testing tools only yield evidence for **what tests actually execute**.

## 7. Coverage, mutation score, and easily misunderstood numbers

**Code coverage** typically shows which statements, lines, or branches executed. It reveals untested areas, yet does not tell whether assertions are right or inputs meaningful.

~~~java
@Test
void runsPricingButDoesNotAssert() {
    VipPricing.amountDueVnd(1_000_000L, true);
    // Runs through the logic without checking the returned amount.
}
~~~

This test contributes coverage while failing to catch a wrong threshold operator.

**Mutation testing** injects synthetic edits into code, e.g., flipping `>=` to `>`, and checks whether tests fail. Surviving mutants may point to test gaps. However, mutation score does not measure every possible bug, and a "surviving" mutant can be behaviorally equivalent in a given context.

### What do metrics measure?

| Metric | Useful question | Do not infer |
| --- | --- | --- |
| **Line coverage** | Which lines ran during the test suite? | 100% means correct on all inputs |
| **Branch coverage** | Which conditional branches executed? | All input combinations, semantics, and states are right |
| **Mutation score** | Did tests catch synthetic mutations in the tool's set? | Zero bugs exist outside the mutation set |
| **Test count** | How many test scenarios/cases are registered? | More tests always provide stronger evidence |
| **Linter warnings count** | How many ruleset violations remain? | Fewer warnings mean safer code in every dimension |
| **Pipeline duration** | Is feedback fast and stable? | Fast means sufficient risk checks ran |
| **Flake rate** | Do tests repeat deterministically? | Every test failure is an environment glitch |
| **Dependency scan results** | Are there advisories/warnings in scanned scope? | Zero warnings mean libraries have no unknown bugs |

Also inspect the **denominator**: which files are included in coverage, and are generated code, new code, or uninstrumented code excluded? Line counts cannot be compared raw across projects with different structures. Thresholds should not incentivize meaningless tests written purely to hit numbers.

## 8. Security tools: finding risk signals, not issuing safety certificates

Security spans distinct classes of risk:

- **SAST (Static Application Security Testing):** finds certain risk patterns via code/data flows.
- **SCA (Software Composition Analysis):** analyzes dependency components and versions against known risk feeds or library policies.
- **Secret scanning:** looks for keys, tokens, or secrets committed in code, history, or config via patterns/heuristics.
- **DAST or dynamic security testing:** sends authorized interactions to running applications to probe risky behavior.
- **Policy review and access testing:** verifies whether principals have authorization to act on specific resources.

These controls complement each other without replacing one another. Clean SCA does not prove team-authored code is bug-free. Clean SAST does not ensure there are no object-level authorization bugs; clean secret scanning does not prove secrets are not leaked into logs or external systems.

### Cases where scanners struggle to infer business policy

~~~java
Order loadOrder(long orderId) {
    return repository.findById(orderId).orElseThrow();
}
~~~

Nothing in this snippet proves **the caller is authorized to read that order**. Depending on design, authorization may run at the caller, repository, or service layer. Scanners may not know ownership and tenant rules. Negative tests are required:

- User A reads A's order: allowed.
- User B knowing A's order ID: denied access to data.
- Staff in tenant X cannot read tenant Y.
- Export, bulk, and download APIs do not bypass policy.

**"No warnings" does not replace an authorization matrix with denied test cases.**

### Dependency risks need contextual evaluation

A library advisory match may need triage:

1. Which component and version actually ship in the deployed artifact?
2. Does the affected execution path exist and remain reachable in the application?
3. Are reliable patches or mitigations available?
4. What is the impact if successfully exploited?
5. When will it be fixed and how do we test against regressions?

Do not treat every alert at identical priority, yet never use "code probably isn't called" as an unverified excuse to dismiss alerts. **Risk investigation and time-bound decisions** are part of security workflows.

## 9. Performance tools measure what is defined, not "fast" in general

JMH, profilers, load generators, and application metrics answer different questions:

| Tool / measurement type | Proper interpretation | Invalid conclusion |
| --- | --- | --- |
| **JMH microbenchmark** | Time/throughput of a defined operation with warmup, forks, and specific inputs | The whole API speeds up proportionally |
| **CPU/alloc profiler** | Code consuming CPU/allocations within collected samples | All request latency stems from the "hot" CPU function |
| **Load test** | Latency, throughput, errors, and resources under tested workload | Production handles all loads and datasets identically |
| **Metrics and tracing** | Behavior instrumented at boundaries and intervals | Correlation between two charts proves causation |

Suppose JMH shows a loop dropping from 200 ns/op to 100 ns/op, while the API takes 200 ms waiting on the database. That can be a real **local** optimization with negligible application-level gain. Use profiling/tracing to identify cost proportions and re-measure under representative workloads.

### What makes a performance criterion meaningful?

An example criterion could be:

> "In the test environment with defined data and configuration, at 150 requests/second, endpoint p95 latency stays under 300 ms with error rate below 0.5%."

These numbers are **illustrative only**. To be verifiable, specify measurement points, request distribution, load duration, warmup conditions, completed request count, timeout accounting, and environment.

Fast failures can make average latency look artificially better, so **error rate and business outcomes** must accompany speed metrics. Never substitute a microbenchmark for evidence of capacity, tail latency, or system-wide stability.

## 10. CI orchestrates checks; it is not a quality criterion itself

A pipeline typically runs steps automatically on code changes:

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Compile + unit tests"]
    B --> C["Format + static checks"]
    C --> D["Appropriate integration / contract tests"]
    D --> E["Appropriate security / dependency checks"]
    E --> F{"Meets configured policy?"}
    F -->|"No"| G["Block merge or require justified handling"]
    F -->|"Yes"| H["Eligible for next review / release steps"]
    H --> I["Check remaining risks and rollout plan"]
~~~

This diagram shows logical order only; real steps may run in parallel. A pipeline **does not know on its own** that it lacks security tests, API contract tests, or a rollback plan. It simply runs configured commands and reports execution status.

### Reading "green CI" accurately

Ask:

- Which commit, branch, and environment were tested?
- Which checks actually ran? Were any tasks skipped, disabled, or finding zero tests?
- Were dependencies or external services mocked or real test instances?
- When did it run? Is yesterday's dependency scan still fresh enough?
- Were timeouts, data limits, tenants, consumer versions, and OS/JDK covered?
- Were any warnings or failures waived? Who approved them, and until when?
- Are manual checks or post-rollout monitoring required based on risk?

**"Green CI" means the pipeline completed under its configured conditions at a specific commit/environment.** "The system meets all quality criteria" is a far broader claim requiring more evidence.

### A clearly scoped Java command example

~~~bash
# If the project uses Gradle with Java plugin and configured tests:
./gradlew test

# The 'check' task typically hooks plugin verification tasks;
# exact checks depend on plugins/rules configured in the project:
./gradlew check
~~~

Do not interpret `./gradlew check` as "ran every static analyzer, security scan, and E2E test" when those tasks **are not wired into the build**. Every project must verify its actual configuration and pipeline logs.

## 11. Quality gates: thresholds are risk-management decisions

A **quality gate** is a condition deciding whether a change may proceed, such as zero failing unit tests, zero new critical security violations, or coverage on changed code not dropping past a chosen threshold.

Quality gates are helpful because they make agreed expectations repeatable. Yet a gate becomes the wrong target if the team starts gaming metrics.

### Two opposite extremes

**Overly weak gate:** CI only checks formatting and compilation, skipping pricing behavior or access control. The pipeline stays green even as business bugs pass through.

**Overly rigid gate:** Requiring every file to hit a uniform very high coverage cap; to clear the gate, teams write tests that invoke methods without asserting critical behavior, or exclude hard-to-test files. Metrics look prettier while real risk stays unchanged.

**Better design:** start from risks, pick a few meaningful automated gates, and pair them with reviews and targeted testing for criteria unquantifiable by one number.

| Situation | Reasonable gate or measure | Additional condition |
| --- | --- | --- |
| Code fails to compile | Block immediately | Know the JDK/build config in use |
| Relevant tests fail | Block and investigate | Distinguish product bugs from flaky tests/environments |
| Suspected secret in new commit | Block or urgent handling per policy | Verify, revoke/rotate if a real secret |
| Critical dependency vulnerability | Triage by risk, enforce fix deadline | Check reachability, patches, and mitigations |
| Low coverage on new code | Signal needing review/tests | Inspect assertions and risk, do not "execute lines for points" |
| p99 regression on defined workload | Investigate, optionally block per SLO | Account for environment variance and error rates |
| New style rule hits legacy code | Use baseline/gradual rollout | Do not silently drop rules or hide new issues |

Thresholds and blockers need **owners**, documented rationale, scope limits, and exception paths. Do not apply a single composite "quality score" uniformly across modules with differing natures and risks.

## 12. False positives, false negatives, and handling warnings

Teams adopting new tools often encounter many warnings. Treating every warning as a real bug wastes effort on noise; dismissing all warnings as "noisy tool junk" skips real risks.

### Controlled handling workflow

1. **Understand the rule:** what behavior pattern is the tool flagging, and within what scope?
2. **Inspect evidence:** execution paths, data, config, versions, and assumptions involved.
3. **Evaluate impact:** if real, what happens to security, correctness, and operations?
4. **Pick action:** fix code, adjust config/rules, add tests, or apply a justified exception.
5. **Record decision:** why accepted, who owns it, and when to review again?
6. **Monitor trends:** new vs. baseline warnings, false positive rate, remediation time.

### Exceptions differ from silently disabling checks

Narrowly scoped suppressions can be acceptable if a rule is proven inapplicable:

~~~java
// Conceptual illustration, NOT a universal suppression annotation
// for all analyzers.
// A specific tool may have its own suppression syntax;
// record reason, rule, and scope per project convention.
~~~

Never slap `@SuppressWarnings("all")` across an entire module just to make CI green. A good exception requires:

- **Narrow scope:** one rule, location, or explicit execution path.
- **Verifiable rationale:** why this conclusion holds for the system.
- **Owner and review date:** especially for high-risk warnings.
- **Compensating controls:** tests, operational safeguards, or design changes if needed.

Where possible, use baselines to separate **existing debt** from **new warnings**, avoiding blocking every change for legacy issues while preventing unmonitored new debt.

## 13. Designing a check strategy from risks rather than tool checklists

Suppose a team develops a Java checkout API. Main risks include miscalculated prices, duplicate charges, authorization flaws, broken JSON contracts, and high latency under load.

The table below selects **needed evidence first**, then tools:

| Risk | Acceptance criterion | Primary evidence | Additional checks needed |
| --- | --- | --- | --- |
| Wrong VIP discount at threshold | 1,000,000 VND total gets policy discount | JUnit boundary unit tests | Confirm specification and rounding rule |
| Gateway receives different amount than calculated | Both use identical units and policy | Component tests with fake gateway, adapter integration tests | Real gateway contract, idempotency |
| Retry triggers double charge | One logical operation causes no illegal duplicate side effect | Integration/fault-injection, state reconciliation | Timeout after provider commits, rollback path |
| Reading another tenant's order | Unauthorized data never returned | Negative API/DB authorization tests | Secondary routes, exports, caches, background jobs |
| Old clients break on response | Published contract honored during support window | Contract tests + real serialization | Active consumers, API versioning |
| DB queries scale with record count | Query count/request and p95 stay within target | Metrics/tracing, integration/load tests | Caches, heap, error rate, permissions |
| Bug from newly advised library | Dependencies managed per risk policy | SCA, deployed artifact checks | Exposure, patches, deadlines |
| Readable and maintainable code | Clear names and responsibilities, variables keep consistent meaning | Formatter/linter + human review | Cannot conclude solely from formatting |

This table illustrates: **"Each kind of evidence answers a specific question."** You do not need E2E tests for every boundary value when unit tests check it faster, nor can unit tests replace payment-gateway communication checks.

## 14. Tool feedback cost is also an operational criterion

An accurate check suite that is too slow or unstable leads teams to ignore warnings or fear changing code. Evaluate **signal value relative to feedback cost**:

- Runtime duration and CI queue wait time.
- Diagnostic clarity on failure.
- Noise volume and triage time.
- Determinism across machines and environments.
- Compute, infrastructure, and test-environment costs.
- Effort to maintain rules, tool versions, and suppressions.
- Detection stage: developer machine, PR, pre-rollout, or post-release.

A commonly useful tiering:

~~~text
Developer machine:
  Format + compile + relevant unit tests
            ↓
Pull request:
  Lint/static checks + unit tests + appropriate component/contract/integration
            ↓
Pre-release or scheduled/risk-based:
  Critical E2E + appropriate security/performance/fault-injection
            ↓
Post-rollout:
  Metrics/tracing + canary/smoke checks + incident handling and rollback
~~~

This is a suggestive framework only. A critical, fast, stable E2E test can run on every PR; dependency scans can run frequently too. Tiering should reflect **early risk detection** and team capacity, not rigid labels.

### When tests are flaky or tools are unstable

Never let "retry until green" become the primary mechanism. Check shared data, race conditions, arbitrary timeouts, time sources, DB environments, tool versions, and config drift. If quarantining a test temporarily, record the **evidence gap** and a resolution deadline.

## 15. A Java program with "zero warnings" can still be hard to maintain

Compare two implementations:

**Approach A:**

~~~java
long process(long x, boolean y, long z) {
    long a = x;
    if (y) {
        a = a * 90 / 100;
    }
    return a - z;
}
~~~

**Approach B (illustrating clearer structure):**

~~~java
long calculateAmountDueVnd(
        long subtotalVnd,
        boolean vip,
        long couponDiscountVnd
) {
    long afterVipVnd = vip
            ? subtotalVnd - subtotalVnd / 10
            : subtotalVnd;

    return afterVipVnd - couponDiscountVnd;
}
~~~

Both snippets may pass formatters/linters and produce the same output **on a subset of inputs**, yet note:

- Approach B makes units and parameter meanings far clearer.
- **Both** still need validation: negative numbers, coupon exceeding subtotal, `long` bounds.
- **Both** still require defining the VIP threshold policy; B only checks a `vip` flag without expressing a threshold.
- Formula semantics must be confirmed: `a * 90 / 100` and `a - a / 10` can **produce different results for numbers not divisible by 10**, due to integer division and rounding order.

Therefore, never treat "Approach B is more readable" as justification to replace A **without verifying behavioral equivalence** or confirming a business change. This demonstrates the interplay between **readability**, **correctness**, and limits of automated checks.

### Pitfalls when metrics become the goal

If individual performance is judged by "zero warnings" or "100% coverage," undesired behaviors emerge:

- Deleting or excluding hard-to-test code instead of understanding its risk.
- Writing tests merely to execute lines without meaningful assertions.
- Suppressing warnings en masse without investigation.
- Fragmenting cohesive code just to satisfy line-count caps, obscuring control flow.
- Picking permissive scanner configs to make dashboards look cleaner.

**Metrics must inform decisions**, never substitute for real quality goals. When a measure becomes the sole target, optimizing the measure can degrade the very property it represents.

## 16. How to review a pull request with tool reports

A reviewer need not rerun every check manually if CI is trustworthy, yet must inspect **scope and impact** of changes. Ask:

1. **What changed?** Business logic, APIs, data, permissions, dependencies, config, or formatting only?
2. **What new risks exist?** Wrong thresholds, broken owner/tenant checks, overflow, duplicate retries, resource leaks?
3. **Which tools ran?** Which checks were actually configured and passed/skipped/failed?
4. **Which tests guard the new contract?** Are edge and failure cases covered?
5. **Were any warnings suppressed or gates bypassed?** What is the reason and scope?
6. **Did anything change outside unit-test boundaries?** Database, JSON, external services, events, permissions?
7. **Are metrics representative?** Do coverage and benchmarks match the risk being reviewed?
8. **Is a rollout/rollback plan or targeted monitoring needed?** Especially for data and public contracts.

### Example helpful review comment

> "CI passed Checkstyle and unit tests. However, this change alters the VIP condition from `>=` to `>`; existing tests only exercise values above the threshold. Under the policy granting discounts from 1,000,000 VND, add an exact-threshold test and verify the amount sent to the gateway. Only then will CI results provide evidence covering this PR's risk."

This comment does not dismiss tool value. It highlights **the gap between what was checked and what must be guaranteed**.

## 17. Checklist for designing an automated checking system

- [ ] I defined **quality goals** before picking tools.
- [ ] Every important rule or test maps to a concrete risk/contract.
- [ ] I know tool scopes, versions, configs, and scanned files/modules.
- [ ] I distinguish proven defects from warnings needing investigation.
- [ ] I do not equate "linter green," "high coverage," "clean scanner," or "green CI" with zero bugs.
- [ ] Tests carry business-accurate assertions covering key boundary and failure cases.
- [ ] DB, API, message broker, or payment gateway boundaries are tested where risks reside.
- [ ] Security checks cover **object/tenant-level** authorization, not merely valid tokens.
- [ ] Benchmarks specify workload, units, measurement points, latency/throughput/errors, and environment.
- [ ] Quality gates have owners, sound thresholds, and justified exception paths.
- [ ] Suppressions carry scope, evidence, and review dates; no global skips hide results.
- [ ] CI genuinely runs claimed steps; skipped tasks are surfaced.
- [ ] I balance fast feedback against deeper evidence for major integration risks.
- [ ] Human review and post-release observability remain active for what automation cannot prove.

## 18. Common misconceptions

**"Green build means good code."** A green build only shows build steps completed per configured conditions.

**"Formatters make code clean."** Formatters unify layout; they do not decide business policy, security boundaries, or correctness.

**"Zero static analyzer warnings mean zero bugs."** Tools only inspect patterns and models they support under the executed config.

**"100% coverage means all behaviors were tested."** Coverage shows code executed, not that assertions are right or scenarios complete.

**"More tests always mean higher quality."** Duplicated, assertion-free, and flaky tests can yield less evidence than a few risk-targeted tests.

**"Clean dependency scan means the whole application is safe."** SCA does not cover application-code bugs, misconfigurations, or undisclosed vulnerabilities.

**"Every warning is a real bug."** False positives exist; investigate against rules and context before concluding.

**"One false positive justifies turning off the whole scanner."** Exceptions should stay narrow, justified, and reviewed rather than silencing valuable signals.

**"Optimizing quality-gate scores means optimizing quality."** When metrics miss real risks, passing scores foster false security.

**"Running tons of E2E tests beats unit tests."** Test layers complement one another; checking formulas at lower tiers is faster and easier to diagnose.

**"A good local benchmark proves production capacity."** JMH and load tests have different boundaries; measure again at the application level.

**"Machine-enforced rules are completely objective."** Rule execution may be consistent, yet **choosing rules, thresholds, scope, and exception terms** remains a human risk-based decision.

## 19. Practice exercises

### Exercise A — what does each tool know?

A PR changes:

~~~java
if (vip && totalVnd >= 1_000_000L) { ... }
~~~

to:

~~~java
if (vip && totalVnd > 1_000_000L) { ... }
~~~

Formatter, compiler, static analysis, and existing tests all pass. Answer:

1. What bug can occur if the requirement is "from 1,000,000 VND and up"?
2. Why do the formatter and compiler not recognize this as a bug?
3. Write the name and expectation of a JUnit test capable of catching this edit.
4. When should integration tests be added at the payment boundary?
5. What criterion belongs in the team's review checklist?

### Exercise B — reading scanner results

A security tool flags a library advisory. One teammate says "block everything," while another says "our code doesn't use the buggy part so ignore it." Build a triage workflow covering deployed version, impact scope, reachability, mitigations, risk level, fix deadline, and evidence to sustain an exception if truly needed.

### Exercise C — high coverage yet weak evidence

The payments module has 95% line coverage, yet tests only the happy path. Which five scenarios would you add to boost **evidence value**? Be sure to cover boundary inputs, timeouts, idempotency, object-level authorization, and storage errors.

### Exercise D — designing quality gates

Suppose a team has a 45-minute pipeline, frequent flakiness, and 200 legacy warnings. Propose:

- Which checks should run early on PRs for fast feedback?
- How to separate new warnings from legacy debt?
- When suppressions are allowed and what they must record?
- Which integration tests must remain due to high risk?
- How to measure whether process improvements reduce real bugs rather than merely warning counts?

### Exercise E — verifying a claim

A dashboard states: "Quality score = A, 0 new vulnerabilities, coverage 90%, code smells = 0." How would you write a report separating **what was verified**, **what remains unknown**, and **what extra evidence release decisions need**?

## 20. Self-check questions

1. How do quality criteria, check rules, and tools differ? Give an example involving correctness.
2. How do a Java formatter and a static analyzer support readability, and what are their limits?
3. Why can code that compiles cleanly still violate access control or miscalculate prices?
4. What does a green unit test prove? What lies outside its scope?
5. Why does high branch/line coverage not mean key behaviors were verified?
6. What kinds of gaps does mutation testing uncover, and what are the limits of mutation score?
7. Distinguish SAST, SCA, and object-level authorization testing.
8. When a dependency scan flags a risk without showing runtime usage, what evidence must be gathered?
9. What details must accompany "green CI" to interpret it reliably?
10. If a CI check is not wired into the executed task, what can be concluded from `check` passing?
11. What undesirable behaviors can an overly coverage-centric quality gate incentivize?
12. How do true positives, false positives, and false negatives differ?
13. Why must suppressions include rationale, scope, and review timing?
14. Why does a faster microbenchmark not prove better API latency?
15. When are integration tests more important than unit tests for database or payment-gateway bugs?
16. Give an example of a security bug from missing per-tenant checks that linters cannot prove automatically.
17. How do you evaluate a tool's feedback cost beyond execution duration?
18. When metrics look great yet users still hit bugs, in what order should the team adjust **tools versus criteria**?

## Key takeaways

**Automated checking tools are not the definition of code quality.** Quality begins with the properties and contracts needing protection; tools are means of collecting scoped, bounded evidence. Tie each check to concrete risks, use formatters and static analysis to catch repetitive mistakes, use tests to verify behavior, use scans and measurements at appropriate boundaries, and pair them with reviews and real-world observability. A strong pipeline is not merely "green"—it lets you answer clearly **what was checked, what was not checked, and why current evidence is or is not sufficient to decide**.
