# Setting Reasoned Thresholds and Reviewing Them in Context

## Learning Objectives

After this lesson, you can:

1. Explain **quality gates** and distinguish verification rules, metrics, thresholds, and decisions to allow or block a change.
2. Set thresholds grounded in **risk, product requirements, SLOs, baselines, system capacity, and operational evidence**, rather than copying a generic number.
3. Distinguish **hard gates**, **soft gates**, warnings, and monitored signals; choose blocking levels suited to severity and actionability.
4. Adapt threshold enforcement by **change type, flow criticality, data, deployment scope, legacy code, and rollback capability**.
5. Avoid chasing coverage, warning counts, complexity scores, or p95 while overlooking actual behavior.
6. Design exceptions with an owner, rationale, compensating measures, expiration, and review triggers; know when to raise, lower, or remove a threshold.

In the **CODE_QUALITY_FUNDAMENTALS** module, we study the attributes that determine whether source code is **reliable, understandable, and changeable**. Quality gates turn part of those expectations into verifiable conditions in the development and release process.

A quality gate does not make software good by itself. It only renders decisions based on the signals and rules designed into it. If thresholds lack grounding, teams can end up blocking safe changes, letting real risks slip through, or gaming metrics to get past CI.

**Guiding Principle:** A good threshold must answer **why that number or condition is appropriate, what scope it applies to, what evidence is used, what happens when it is exceeded, and when it should be reviewed**.

## 1. What Is a Quality Gate?

A **quality gate** is a set of conditions used to decide whether a change, build, or release qualifies to advance.

A gate may check:
- Does the build compile successfully?
- Do required tests pass?
- Are there confirmed critical security bugs?
- Does the API violate its published contract?
- Does a critical flow exceed its latency or error-rate SLO?
- Does the change increase technical debt beyond the agreed budget?
- Are mandatory conditions for reviews, migrations, or rollbacks met?

For example, a pull request might have to:
1. Compile cleanly.
2. Pass relevant unit and contract tests.
3. Introduce no confirmed, high-severity vulnerabilities exploitable within deployment scope.
4. Not drop new-code coverage below the level the team selected for that module type.
5. Have required reviews and a migration plan if schemas change.

This is a **project policy**, not a universal checklist for every repository. An open-source library, an internal tool, and a payment service may require different gates.

### Distinguishing Four Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Rule** | What needs to be checked | Do not allow public API changes outside the versioning plan |
| **Metric** | Observed measurement | p95 latency, error rate, coverage, warning count |
| **Threshold** | Level or condition used to interpret the metric | p95 does not exceed endpoint SLO under defined workload |
| **Gate** | Decision made when applying rules and thresholds | Pass, fail, warn, or require additional evidence |

A metric does not speak to quality on its own. For instance, **85% coverage** only describes the portion of code recorded as executed under a specific measurement method; it does not prove tests asserted the right outputs. Know **what is measured, over what scope, with what tool, and what risk the threshold protects against**.

## 2. Why Does No Single Threshold Fit Every System?

A number reasonable in one place can be absurd in another.

For example:
- A 500 ms p95 may be acceptable for an internal background report, yet unsuitable for a checkout confirmation requiring snappy responses.
- 70% coverage may be a huge step forward for an untested legacy module, yet fall short for a new library with a public API and many dependents.
- A medium-severity dependency warning may wait for an upgrade plan if no reachable exploit path exists; a critical vulnerability under active exploitation in a public-facing component requires urgent response.
- A batch job taking 15 minutes nightly may meet requirements; the same duration in a synchronous user request will cause timeouts.

Thresholds must be set in **usage context**.

### Factors That Change Thresholds

| Factor | Question to Ask | Possible Impact |
| --- | --- | --- |
| **Business criticality** | Could bugs lose money, lose data, or halt core operations? | Critical flows need tighter guardrails |
| **Exposure** | Internal API or public-facing? Accepts untrusted input? | Security, load, and compatibility need different controls |
| **Data** | Sensitive, historical, or reproducible data? | Demands on permissions, migrations, auditing, and recovery |
| **Change frequency** | Is the module edited often? | Higher regression risk and higher return on testing |
| **Scale and load distribution** | Uniform load or hot keys, large tenants, bursts? | Needs segmented metrics and percentiles |
| **Maturity** | New system or heavily constrained legacy? | Different baseline and threshold-ramp strategies |
| **Change scope** | Text edit only or changing transactions, schemas, permissions? | Gates must verify according to change type |
| **Recoverability** | Are rollback, backup, replay, or feature flags available? | Risk may be reduced by recovery controls |
| **External obligations** | SLOs, contracts, regulations, or audit requirements? | May impose mandatory non-waivable thresholds |

Do not use **module criticality** as the sole excuse to inflate every number. Pinpoint specific risks: a payment module may need very strict money-precision and idempotency checks, yet does not necessarily need a higher line-coverage threshold than every other module if that metric fails to measure those risks.

## 3. Thresholds Must Come from Goals and Evidence

Before picking a number, answer four questions:

1. **What do we want to protect?** Behavior, security, compatibility, performance, reliability, or maintainability?
2. **What evidence reflects it?** Tests, operational metrics, dependency analysis, contract reviews, or controlled manual checks?
3. **Which threshold separates acceptable from needing action?** Grounded in requirements, baselines, capacity, and consequences.
4. **When breached, who does what?** Block merge, warn, investigate, halt rollout, or open an incident?

Example of an insufficient goal:

> "Coverage must be above 80% because other projects also use 80%."

A clearer goal:

> "For the new billing module, every branch of pricing and rounding rules must have tests for confirmed boundary cases. New-code coverage is used as a secondary signal to catch unexecuted areas; the warning threshold is chosen after inspecting the baseline and tool behavior. PRs must still include tests asserting outcomes, not merely hitting a line ratio."

The second example does not treat a coverage number as a proxy for correctness. It states the **risk to protect** and the metric's bounded role.

### Evidence Sources to Draw From

- **Product requirements:** response times, availability, compatibility, processed data volumes.
- **SLOs/SLAs:** agreed targets for availability, latency, error rate, or data freshness.
- **Baselines:** pre-change measurements, current module or main-branch state.
- **Incident history:** past defect classes, root causes, and impacts.
- **Representative workloads:** sizes, frequencies, key/tenant distributions, bursts, and dependencies.
- **Security/compliance obligations:** mandatory access, audit, retention, or dependency requirements.
- **Recoverability:** rollback speed, data restoration, replay, and blast-radius limits.
- **Cost of change:** number of places needing edits, verification time, regression rate, and coupling.

If sufficient evidence is lacking, set a **provisional threshold** with an owner and review date. Never present a guess as a validated standard.

## 4. Hard Gates, Soft Gates, and Warnings

Not every rule should block merges the same way.

### 4.1. Hard Gates

A **hard gate** is a mandatory condition; if unmet, the change cannot proceed through the normal flow.

Suitable for:
- Build fails to compile.
- Mandatory tests fail.
- Public contract broken without required versioning or approval.
- Security check detects a confirmed critical risk lacking controls.
- Migration lacks a data-protection plan on a critical flow.
- Missing mandatory review or approval per organizational policy.

Hard gates should be **stable, reproducible, and have clear remediation paths**. If CI frequently blocks due to test flakes or noisy scanners, teams lose trust and seek bypasses.

### 4.2. Soft Gates

A **soft gate** raises a warning or prompts review, without automatically blocking in every case.

Suitable for:
- Maintainability metric trending worse without immediate risk.
- Legacy module coverage not yet meeting long-term targets.
- Dependency warning needing exploitability assessment and upgrade scheduling.
- High-variance benchmark needing more samples before concluding.
- Slight rise in lint warnings in a low-priority area.

Soft gates do not mean ignore. They need owners, a review mechanism, and triggers to escalate to a hard gate if risk grows.

### 4.3. Warnings and Informational Signals

Some signals should simply be logged:
- Trend in test count growth or shrinkage.
- Build duration shifts.
- Cache hit rates.
- Count of modules depending on a package.
- A new metric lacking enough data to pick a threshold.

Never block workflows based on a poorly understood metric. First verify its stability and tie to real goals.

### Comparison

| Type | Behavior on Failure | Appropriate Conditions for Use |
| --- | --- | --- |
| **Hard gate** | Blocks or requires formal exception approval | High risk, clear criteria, trustworthy check |
| **Soft gate** | Warns, requires evaluation, or creates an action item | Risk needing management without sufficient basis to block every change |
| **Warning/informational** | Records and tracks trends | New metrics, low risk, or needing more data |

A good pipeline can contain all three. **Do not turn every alert into a hard gate**, because when everything is urgent, no signal stands out.

## 5. Absolute, Relative, and Trend Thresholds

There are multiple ways to define thresholds, each suited to different problems.

### 5.1. Absolute Thresholds

A fixed value checked directly.

Examples:
- API payload does not exceed the published limit.
- Endpoint meets p95 within SLO.
- Quantity on a single line item does not exceed business limits.
- Zero occurrences of a specifically banned error class.

Pros: easy to understand and enforce. Cons: if context shifts, old numbers may no longer fit.

### 5.2. Baseline-Relative Thresholds

Changes are compared against a reference state:
- No increase in new warnings compared to the main branch.
- Does not degrade p95 beyond allowed margin under the same workload.
- Does not drop coverage on changed code below the team-agreed level.
- Does not add dependencies exceeding the module budget.

Pros: great for legacy codebases and prevents making things worse. Cons: **the baseline might already be bad**; matching a poor baseline does not mean quality is acceptable.

### 5.3. Trend Thresholds

A metric observed across multiple time windows:
- Error counts rising steadily over several releases.
- p99 increasing across equivalent load tests.
- Build time creeping up over weeks.
- New warnings climbing gradually in a module.

Trends reduce overreaction to single noisy runs. However, define the **window, sample count, outlier handling, and reviewer**.

### 5.4. Compound Thresholds

A gate may require multiple conditions simultaneously:
- p95 exceeds SLO **and** sample count is sufficiently large.
- Critical security alert exists **and** component sits on an exploitable execution path.
- Coverage drops **and** the drop occurs in high-risk new code.
- Migration changes schema **and** existing data requires transformation.

Combining conditions reduces false positives, though rules must not become so convoluted that nobody understands why a gate failed.

## 6. Baselines and Ratchets for Legacy Codebases

A long-standing system may already have:
- Thousands of static analysis warnings.
- Low coverage in older modules.
- Outdated dependencies.
- Some slow or unstable tests.
- Classes with high complexity.

Turning on hard gates requiring the whole repository to meet modern standards overnight can halt all development or spawn endless exceptions. Yet leaving all legacy code untouched indefinitely prevents quality from improving.

One approach is **baseline + ratchet**.

### What Is a Baseline?

A baseline records the current state using a clear measurement method and scope:
- Which commit or version serves as the milestone.
- Which tool and ruleset versions.
- Which warnings already exist.
- Which code counts toward coverage.
- How generated code, test fixtures, or out-of-scope directories are excluded.

A baseline separates **legacy debt** from **new regressions**. It does not declare legacy debt safe.

### What Is a Ratchet?

A ratchet raises standards incrementally while preventing new regressions:
- Add zero new warnings in blocked categories.
- New code must meet selected test requirements.
- When modifying a legacy module, do not degrade quality in that area.
- Reduce a slice of legacy warnings each phase.
- Once legacy debt shrinks, raise thresholds or widen hard gates.

Illustrative example:

| Phase | Rule |
| --- | --- |
| **Start** | Record baseline of existing warnings; block selected high-risk new bug classes |
| **New code** | Apply full tests and static checks to new code |
| **Touching legacy code** | Introduce no new bugs in modified area; fix directly related warnings |
| **Planned** | Gradually reduce old warning categories by risk level |
| **After stabilization** | Raise thresholds and expand hard gates once tooling is trustworthy |

### Risks of Baselines

- Baseline created while tools were misconfigured.
- Critical warnings dumped into the "existing" list without review.
- Legacy code exempted despite heavy ongoing edits.
- Baseline not updated when scope or tools change.
- Team treats "no worse than before" as the final destination.

**A baseline is a starting point for improvement, not a license to ignore risk.** Severe vulnerabilities, permission flaws, or data corruption bugs still require remediation per real impact, even if pre-existing.

## 7. Setting Thresholds for Tests and Coverage

Coverage can be:
- **Line coverage:** percentage of lines executed.
- **Branch coverage:** percentage of control branches executed.
- **Condition coverage:** extent to which boolean conditions evaluate both true and false per tool measurement.
- **Mutation score:** percentage of generated mutations caught by tests.

These metrics offer different angles; none proves tests validate business requirements correctly.

### Why Can a Single Percentage Mislead?

Suppose:
- Module A has 95% coverage, yet tests only call getters without asserting key outputs.
- Module B has 75% coverage, yet pricing, permissions, and boundary cases are thoroughly tested.
- Module C has 40% coverage because it contains adapters for external systems not yet integration-tested.

Looking solely at percentages misjudges risk priority.

### How to Set Reasoned Coverage Gates

1. Define **measurement scope**: whole module, new code, changed code, or specific packages.
2. Choose which coverage type matches the risk.
3. Require tests for critical business branches, not just an aggregate ratio.
4. Use coverage as a signal to find unexecuted code, never as sole proof.
5. Monitor test quality: meaningful assertions, defect-catching capability, and boundary testing.
6. Periodically review tool calculations, exclusions, and generated code.

For instance, a team may set a **minimum coverage level on new code** after measuring baselines and piloting in CI. 80% is often cited in discussions, yet **is not recommended here as a default threshold**. The right level depends on code type, risk, tooling, and feasibility of writing meaningful tests.

### Do Not Optimize Coverage at All Costs

Wrong practices:
- Calling a method solely to bump line coverage.
- Writing assertion-free tests.
- Excluding every hard-to-test class from reports.
- Testing private implementation details rather than contracts.
- Mocking every dependency so tests no longer verify key integration.
- Shrinking measurement scope to inflate percentages without disclosure.

A good gate should incentivize **tests capable of catching bugs**, not "stepping through lines of code."

## 8. Setting Thresholds for Static Analysis and Code Smells

Static analyzers can detect:
- Potential null dereferences.
- Unclosed resources.
- Dangerous APIs.
- Unreachable code or dead branches.
- Structural code duplication recognized by the tool.
- High complexity or hard-to-maintain structures.
- Convention violations.

Not every warning carries the same severity.

### Classify by Risk

| Group | Examples | Potentially Suitable Handling |
| --- | --- | --- |
| **Correctness bugs** | Possible null usage, improper resource closing | Hard gate when confirmed and likely to cause failures |
| **Security** | Injection, missing permission checks, exposed secrets | Prioritize by severity and exploitability |
| **Reliability** | Swallowed exceptions, infinite retries, missing timeouts | Gate by flow and consequence |
| **Maintainability** | High complexity, unclear naming, duplication | Soft gate or ratchet |
| **Style** | Whitespace, imports, formatting | Automated formatter/linter; usually easy to block due to low ambiguity |

A threshold like "zero new blocker warnings" works if the team defines blockers as high-impact defects and the tool has low false positives. If a rule false-alarms often, a hard gate undermines pipeline credibility.

### Never Rely Solely on Total Warning Count

Warning counts can rise due to:
- Adding more lines of code.
- Upgrading the analyzer and detecting more patterns.
- Expanding scan scope.
- Changing rulesets.
- One warning duplicated across multiple modules.

Look at **new warnings, severity, location, exploitability, baseline status, and real impact**. Raw totals without classification can hide severe bugs among hundreds of minor warnings.

## 9. Setting Security Thresholds by Risk and Exploitability

A dependency report may list many CVEs of varying severity. Severity is an important signal, yet insufficient for automated decisions alone.

Examine:
- Is the component on the **runtime path** or only in test/build tooling?
- Is the affected functionality actually used?
- Is the service public-facing or restricted to an internal network?
- Are sensitive data or high privileges present on that execution path?
- Is a public exploit known or actively exploited?
- Is the affected version actually deployed?
- Is a supported patch or mitigation available?
- Does upgrading break compatibility or introduce greater risk?

### Illustrative Policy Examples

- Critical, exploitable vulnerability on a public-facing path: **hard gate** and emergency remediation workflow.
- Medium vulnerability in a test-only dependency with no reachable exploit path: **warning with owner and assessment deadline**.
- End-of-life dependency with no known vulnerabilities: **time-bound upgrade plan**, factoring in compatibility.
- Secret detected in code or artifacts: treat as a security incident, revoke/rotate per procedure; never merely delete the line and pass.

These are classification examples, not replacements for organizational security policies. Never ignore a vulnerability just because a scanner rates it low if real analysis reveals a severe exploit path.

### Security Thresholds Should Not Rely Solely on CVSS

CVSS describes severity under a general model, while **exploitability in a specific system** also depends on configuration, exposure, data, and privileges. Combine severity with reachability, exploitability, and business impact.

Security exceptions must have an authorized risk acceptor, compensating controls, and an expiration date. An "accepted" ticket never makes a vulnerability vanish.

## 10. Setting Thresholds for Performance and SLOs

For performance, a threshold is meaningful only when **measuring the same type of work under defined conditions**.

Example targets:
- Lookup API p95 stays within SLO.
- p99 does not degrade significantly after changes.
- Error rates and timeouts do not rise.
- Completed throughput meets target load.
- Queue and connection waits do not grow continuously.
- CPU/heap/GC stay within operational budgets.

### Why Does p95 Need Context?

A p95 number lacking context omits:
- Endpoint and request type.
- Measurement window duration and sample count.
- Arrival rate and concurrency level.
- Key/tenant/payload distribution.
- Warm-up, cache state, and JVM settings.
- Database and downstream service health.
- Error, retry, and timeout rates.

If a test sends 100 identical requests against a warm cache, it will not reflect peak hours with hot keys and frequent cache misses.

### Performance Gate Example

Suppose an order-confirmation endpoint has a 300 ms p95 SLO under a defined workload. A gate for changes touching that flow could require:
- Load generator produces enough requests following the agreed model.
- Minimum sample count sufficient for meaningful percentiles.
- p95 does not exceed 300 ms.
- p99 does not breach its own guardrail.
- Error rate and timeouts stay within budget.
- No unbounded queue growth under steady load.

**300 ms is an illustrative figure**, not a universal standard. SLOs must stem from user experience, dependencies, and operational capacity.

### Do Not Conclude from Noisy Single Measurements

If p95 shifts by a few milliseconds while run-to-run variance exceeds the delta, evidence is insufficient to block or pass. You may need to:
- Run repeated trials in a stable environment.
- Increase sample size.
- Compare against the same baseline.
- Segment request groups.
- Determine confidence intervals or practical variance bounds suited to tooling.

Never turn an unstable benchmark into a hard gate merely to make the pipeline look strict.

## 11. Setting Thresholds for Reliability and Resilience

A system can pass functional tests yet lack resilience when dependencies fail.

Gates may cover:
- Timeouts on all critical external calls.
- Bounded retries aligned with idempotency.
- No unbounded retries when downstream services are overloaded.
- Bounded queues and concurrency limits.
- Defined rejection or fallback behavior.
- Verified backup, restore, or replay for protected data.
- Migrations with rollback or forward-fix strategies.
- Operational alerts with owners and runbooks.

### SLOs and Error Budgets

An **SLO (Service Level Objective)** is a service quality target over a measurement window, such as request success rate or latency. An **error budget** represents the allowable portion of errors or SLO misses during that window.

If a service has a 99.9% availability SLO, the error budget reflects the fraction of time or requests allowed to miss the target as specifically defined. When the budget burns fast, the team can:
- Temporarily slow down releasing risky changes.
- Prioritize reliability engineering work.
- Investigate incident root causes.
- Strengthen testing and controlled rollouts.

Do not apply a single availability SLO as a uniform gate for every change. Editing documentation does not carry the same risk as modifying connection pools or retry policies. Gates should **correspond to the change's blast radius**.

## 12. Setting Maintainability Thresholds Without Turning It into a Score Contest

Maintainability is hard to measure with a single number. Helpful signals include:
- New warnings in risk-bearing categories.
- Complexity of modified code.
- Count of modules depending directly on internal details.
- Knowledge duplication that must change together.
- Ability to test a rule without booting full infrastructure.
- Build/test duration and CI stability.
- Count of regression fixes in the same area.

### Use Thresholds as Guardrails, Not Definitions of Quality

For example, teams may choose:
- Zero new cyclic dependencies.
- Zero increase in blocker warnings.
- No new business logic inside infrastructure packages.
- No new public APIs lacking contracts or appropriate docs.
- No small change modifying many unrelated modules without explanation.

These rules often express **architectural principles** more clearly than a generic complexity number.

### When Complexity Exceeds a Threshold

If a method has high complexity, do not mechanically split it into many tiny functions. Ask:
- Do the branches represent independent business rules?
- Can a decision table verify completeness?
- Is hidden state or a boolean flag altering multiple branches?
- Does splitting functions reduce the assumptions needed in working memory?
- Can critical branches be tested independently?

Complexity thresholds should serve as **review triggers**, unless the team has identified a very specific scope where exceeding them truly correlates with risk.

## 13. Applying Thresholds by Change Scope

A minor edit and a wide blast-radius change do not need the same gate set.

| Change Type | Gates Typically Worth Considering |
| --- | --- |
| **Text or comment edits** | Basic formatting, lint; no load tests if runtime is unaffected |
| **Pure logic changes** | Unit tests, static analysis, boundary cases |
| **Public API changes** | Contract/serialization tests, compatibility/versioning, security |
| **Schema/database changes** | Migration, backup/rollback, integration tests, data reconciliation |
| **Authentication/authorization changes** | Role/resource permission tests, security review, auditing |
| **Transaction or concurrency changes** | Integration/concurrency tests, idempotency, locking, and rollback |
| **Performance hot-path changes** | Workload-matched benchmarks/load tests, p95/p99, resource usage |
| **Platform dependency upgrades** | Compatibility tests, security scans, smoke/integration tests |
| **Pipeline/deployment changes** | Artifact, config, rollout, rollback, and deployment permission checks |

Do not rely solely on file paths to assess risk. A one-line edit in an authorization check can be critical; hundreds of lines of regenerated code might leave hand-written logic untouched. Classify by **affected behavior and boundaries**.

### Gates by Module and Business Domain

Apply repository-wide baseline gates alongside domain-specific gates:
- Billing module: rounding, currency, and boundary tests.
- Security module: permission, secret, dependency, and audit checks.
- Reporting module: data bounds, completeness, execution duration.
- Integration module: contracts, timeouts, retries, and schemas.
- Shared libraries: API compatibility and consumer testing.

Avoid copying a massive configuration across every module when risks differ. Equally, avoid creating so many special exceptions that nobody understands what the pipeline actually protects.

## 14. Gates Across Pipeline Stages

Quality gates can be distributed across the lifecycle:

~~~mermaid
flowchart TD
    A[Local development] --> B[Pull request]
    B --> C[Merge / main branch]
    C --> D[Staging / pre-production]
    D --> E[Production rollout]
    E --> F[Post-deployment observation]
    F --> G[Review thresholds and incidents]
    G --> B
~~~

### Local Development

Goal is fast feedback:
- Formatter.
- Compile.
- Small unit tests.
- Fast lint.
- Basic secret checks.

Do not require hours-long load tests on developer machines.

### Pull Request

Goal is catching change-induced defects early:
- Mandatory builds and tests.
- Scoped static analysis.
- Contract tests for affected APIs.
- Migration or dependency checks.
- Mandatory review for high-risk areas.

### Main Branch and Staging

Can run:
- Integration tests against matching databases or dependent services.
- Migration tests from current schemas.
- Deeper security scans.
- Smoke tests and core business journey tests.
- Performance tests on schedule or when hot paths change.

### Production Rollout

Do not rely only on CI:
- Canary or incremental rollout.
- Monitor error rate, latency, saturation.
- Health checks and rollback readiness.
- Feature flags for decouplable changes.
- Halt rollout when guardrails are violated.

### Post-Deployment

Production metrics may show prior thresholds no longer hold. Do:
- Compare against SLOs and baselines.
- Inspect distributions by endpoint/tenant.
- Evaluate gate false positives/negatives.
- Update rules when new evidence emerges.

**A quality gate is a feedback loop**, not a static rulebook written once and frozen forever.

## 15. Example Contextual Quality Gate Configuration

The snippet below is **pseudo-configuration to illustrate the idea**, not valid schema for any specific CI provider:

~~~yaml
qualityGates:
  pullRequest:
    compile:
      required: true
      failureAction: block

    unitTests:
      required: true
      failureAction: block

    newHighRiskFindings:
      required: true
      scope: changed-code-and-reachable-dependencies
      failureAction: block
      exceptionRequires:
        - owner
        - rationale
        - compensatingControl
        - expiry

    coverage:
      scope: changed-production-code
      mode: signal
      threshold: project-defined
      failureAction: warn

  staging:
    apiContracts:
      requiredForChangedPublicApis: true
      failureAction: block

    migration:
      requiredWhenSchemaChanges: true
      failureAction: block

    performance:
      requiredForHotPathChanges: true
      workload: representative
      minimumSamples: project-defined
      compareWith: baseline
      guardrails:
        - p95
        - p99
        - errorRate
        - resourceSaturation

  production:
    rollout:
      mode: canary
      stopOn:
        - errorBudgetBurn
        - latencyGuardrailViolation
        - criticalHealthCheckFailure
~~~

**project-defined** values must be determined using real data and policy. Field names like **scope**, **failureAction**, and the YAML layout only help express decisions; never copy them verbatim expecting a tool to parse them.

### Why Is Coverage Set as a Signal in This Example?

Because coverage is an indirect metric. A team might promote it to a hard gate when:
- Measurement scope is stable.
- Exclusions are governed.
- New code has clear criteria.
- Tests have strong assertions and quality.
- The gate does not incentivize superficial tests.

A gate can **block on missing tests for mandatory business branches** while keeping aggregate coverage as a warning. This ties more directly to real risk.

## 16. Java 17 Example: Performance Gate Decision with Sufficient Sample Data

A gate should not merely compare p95 against a number. It needs to know it is **measuring the right endpoint/workload**, with sufficient samples and relevant guardrails.

The example below models a small slice of that decision:

- p95 must not exceed **300 ms** under the specified workload.
- At least **1,000 samples** are needed before concluding.
- If samples are lacking, the result is **INSUFFICIENT_DATA**, never auto-treated as PASS.
- The example does not replace evaluating p99, error rate, and saturation in a full pipeline.

~~~java
import java.time.Duration;
import java.util.Objects;

enum GateResult {
    PASS,
    FAIL,
    INSUFFICIENT_DATA
}

record LatencyMeasurement(
        Duration p95,
        long sampleCount) {
    LatencyMeasurement {
        Objects.requireNonNull(p95, "p95");
        if (p95.isNegative() || sampleCount < 0) {
            throw new IllegalArgumentException("invalid measurement");
        }
    }
}

record LatencyGatePolicy(
        Duration maximumP95,
        long minimumSamples) {
    LatencyGatePolicy {
        Objects.requireNonNull(maximumP95, "maximumP95");
        if (maximumP95.isNegative()
                || maximumP95.isZero()
                || minimumSamples <= 0) {
            throw new IllegalArgumentException("invalid gate policy");
        }
    }

    GateResult evaluate(LatencyMeasurement measurement) {
        Objects.requireNonNull(measurement, "measurement");

        if (measurement.sampleCount() < minimumSamples) {
            return GateResult.INSUFFICIENT_DATA;
        }

        return measurement.p95().compareTo(maximumP95) <= 0
                ? GateResult.PASS
                : GateResult.FAIL;
    }
}
~~~

**Key points:**
- **Duration** makes time units explicit, avoiding an ambiguous integer that could be milliseconds or microseconds.
- The policy holds both the **threshold** and **minimum data level**.
- Insufficient samples produce a distinct state so the pipeline requests re-running or gathering more evidence.
- Comparing p95 against the threshold avoids floating-point approximations.

In a real system, `sampleCount` must count samples from the **exact endpoint, window, workload, and measurement phase**. A thousand trivial requests do not represent a thousand requests with heavy payloads or hot keys.

### Unit Tests for the Gate Policy

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import org.junit.jupiter.api.Test;

class LatencyGatePolicyTest {
    private final LatencyGatePolicy policy =
            new LatencyGatePolicy(Duration.ofMillis(300), 1_000);

    @Test
    void passesWhenP95IsAtThresholdAndSampleIsSufficient() {
        var measurement =
                new LatencyMeasurement(Duration.ofMillis(300), 1_000);

        assertEquals(GateResult.PASS, policy.evaluate(measurement));
    }

    @Test
    void failsWhenP95ExceedsThreshold() {
        var measurement =
                new LatencyMeasurement(Duration.ofMillis(301), 2_000);

        assertEquals(GateResult.FAIL, policy.evaluate(measurement));
    }

    @Test
    void doesNotPassWhenSampleIsInsufficient() {
        var measurement =
                new LatencyMeasurement(Duration.ofMillis(100), 999);

        assertEquals(
                GateResult.INSUFFICIENT_DATA,
                policy.evaluate(measurement));
    }

    @Test
    void passesWhenP95IsBelowThreshold() {
        var measurement =
                new LatencyMeasurement(Duration.ofMillis(250), 1_500);

        assertEquals(GateResult.PASS, policy.evaluate(measurement));
    }
}
~~~

These tests guard comparison logic and sample-count conditions in the example. They **do not prove the load-test harness collects p95 accurately**, verify representative workloads, or check p99/error rates. Those require integration with measurement tools and real pipelines.

**Do not confuse unit-testing gate decision code with evidence that the gate measures the real system accurately.** Both are needed if building custom gate mechanisms.

## 17. Exceptions: Permissible, Yet Controlled

A hard gate occasionally encounters special cases:
- Scanner reports a verified false positive.
- A dependency lacks a compatible patch yet.
- A legacy module needs time to reach a new threshold.
- An integration test relying on an external environment suffers an outage.
- An urgent change must follow a break-glass workflow.

Do not forbid all exceptions; equally, never provide an untracked **bypass** button.

### What Does a Responsible Exception Require?

1. **Exact scope:** which rule, which artifact, which environment.
2. **Rationale:** why it cannot be met immediately.
3. **Evidence:** false-positive trace, risk analysis, or environment incident.
4. **Authorized acceptor:** never let authors self-exempt beyond their authority.
5. **Compensating measures:** extra tests, limited rollout, monitoring, feature flags, manual checks.
6. **Expiration date:** exception auto-expires or requires re-review.
7. **Revocation trigger:** conditions terminating the bypass early.
8. **Related ticket/ADR:** for traceability and remediation planning.

### Exceptions Must Not Become a Permanent Baseline

If the same rule gets bypassed on every release, it signals:
- Misfit rule or bad configuration.
- Tool has too many false positives.
- Threshold not grounded in risk.
- Team lacks capacity to handle alerts.
- Hidden technical debt accumulating.

Revisit the gate policy rather than perpetually renewing exceptions.

### Break-Glass for Urgent Changes

An emergency process may defer certain checks, provided it includes:
- Authorized approver.
- Recorded rationale and scope.
- Limited blast radius.
- Post-deployment monitoring.
- Deadline to complete skipped checks.
- Post-incident review.

**Urgency does not mean dropping all controls**; it reorders steps and approval mechanisms for fast response while keeping traceability.

## 18. False Positives, False Negatives, and Gate Trustworthiness

A quality gate is valuable only when its outcomes are trustworthy enough.

### False Positive

The gate reports FAIL when the change does not actually violate the condition being protected.

Examples:
- Scanner flags a non-runtime dependency as a direct exploitable risk.
- Test fails due to a transient environment issue, not the change.
- Performance metric has too few samples.
- Analyzer misunderstands a framework or generated code.

Consequence: pipelines block needlessly, developers waste time, and bypass habits form.

### False Negative

The gate reports PASS while real risk remains.

Examples:
- High coverage yet tests fail to assert critical outputs.
- Security scan does not model exploit paths through runtime config.
- Mocked unit tests miss transaction/database bugs.
- Performance tests use uniform data, missing hot tenants.
- Contract tests check schema only while missing field semantics.

Consequence: teams gain a false sense of security.

### How to Improve Reliability

- Periodically measure false positives and false negatives via outcome reviews.
- Update tools, rulesets, and dependency models.
- Monitor test flakiness and environment stability.
- Ensure test data represents real load and distributions.
- Use defense-in-depth checks for high-consequence risks.
- Never collapse all failure modes into an unexplained PASS/FAIL status.
- Record failure reasons and concrete remediation paths.

A gate reporting **INSUFFICIENT_DATA** differs from **FAIL**. An assertion failure differs from a test unable to start because the test DB environment is down. Accurate classification enables the right response.

## 19. Avoiding Gaming the Metric

When a metric becomes a mandatory target, teams may inadvertently or deliberately optimize the number rather than real quality.

| Chased Threshold | Behavior That May Emerge | Guardrail to Add |
| --- | --- | --- |
| Minimum coverage | Assertion-free tests, excluding hard-to-test files | Review test quality, business branches, and mutation when suitable |
| Zero new warnings | Bulk suppressions, disabling rules | Track suppressions, owners, and expirations |
| p95 below limit | Measuring only light requests or dropping timeouts from samples | Representative workloads, error rate, p99, and sample completeness |
| Build under 5 minutes | Dropping tests or trimming checks | Tier pipelines, keep required checks pre-release |
| Low complexity | Pushing branches into extra layers or obscure config | Review end-to-end flow complexity and traceability |
| Zero dependency CVEs | Blindly upgrading versions regardless of compatibility or dropping scans | Assess exploitability, regressions, and version support |
| No added code duplication | Merging two unrelated policies into a shared abstraction | Review shared reasons to change and ownership boundaries |

A metric should gate only when the team can explain **what behavior it incentivizes** and **how it might be gamed**. Add guardrails against tactics that make metrics look pretty while making the system worse.

## 20. Reviewing Thresholds Over Time

Thresholds chosen today may stop fitting after:
- Traffic multiplies severalfold.
- Product expands to new regions or customer tiers.
- Database or platform changes.
- SLOs change.
- Analysis tools upgrade.
- A new class of incident occurs.
- Legacy modules get refactored and old baselines lose meaning.
- An internal API becomes public or handles more sensitive data.

### Review Cadence and Triggers

Review:
- Periodically, such as quarterly.
- After incidents tied to the risk class a gate protects.
- When SLOs or customer contracts change.
- Across major upgrades of scanners or test frameworks.
- When bypass or false-positive rates exceed team tolerance.
- Ahead of major traffic surges or rollouts.

Do not wait for scheduled reviews when evidence already proves a threshold is wrong. Conversely, do not tweak thresholds just because a single build produced an outlier measurement.

### Who Owns a Threshold?

A gate policy needs:
- **Technical owner:** maintains rules and configuration.
- **Risk/business owner:** confirms consequences and risk tolerance.
- **Operators:** confirm metrics, alerts, and actionable responses.
- **Development team:** supplies evidence and feedback on false positives/negatives.

For security or compliance rules, exception approval authority must follow organizational policy. Never assume the code author can self-approve every risk.

## 21. Case Study: Setting Gates for an Ordering Service

An ordering service has three flows:
- **Product lookup:** high request volume, read-heavy.
- **Order confirmation:** lower volume, affects money and inventory.
- **Report export:** heavy data, can run asynchronously.

The team initially proposed one uniform quality gate:
- Coverage at least 85%.
- p95 across all endpoints under 200 ms.
- Zero static analysis warnings.
- Zero dependency warnings.

### Why Was the Initial Gate Ill-Suited?

**85% coverage for all modules:** Ignores new vs. legacy code, and ignores whether tests protect billing, permissions, and boundary cases.

**p95 under 200 ms for all endpoints:** Large exports may have asynchronous contracts; a blanket threshold fails to reflect user experience or usage patterns.

**Zero static analysis warnings:** Some warnings may be stylistic or false positives, whereas a concrete correctness bug deserves much higher priority.

**Zero dependency warnings:** Might block on a low-risk test-only dependency or miss a runtime dependency with a live exploit path.

### Contextual Redesign

| Scope | Suitable Gate | Rationale |
| --- | --- | --- |
| Every PR | Mandatory build and tests; consistent formatting; no new critical correctness bugs | Baseline hygiene, easily reproducible |
| Product lookup | Contract tests; p95/p99 per read SLO; workload with hot SKUs | Protects experience and load distribution |
| Order confirmation | Billing/rounding tests, concurrent inventory, idempotency, permissions; migration/transaction tests | High failure consequence |
| Report export | Data bounds, completeness, job duration, retries, resumability | Heavy-workload flow with different response semantics |
| Dependencies | Scan by runtime reachability, severity, exploitability, and owner | Prioritizes real risk |
| Legacy | Baseline, block new bugs, ratchet on touched areas | Improves incrementally without permanent debt immunity |

### Concrete Threshold Decisions

The team collects:
- Per-endpoint SLOs.
- Request and data size distributions.
- Historical payment and inventory defect logs.
- Module-level test/coverage baselines.
- Inventories of runtime vs. test-only dependencies.

Only then does the team pick numbers and actions. **There was no basis for picking 85%, 200 ms, or zero warnings** merely because those numbers are easy to remember.

### Evidence When Reviewing the New Gate

- Every rule has an owner and rationale.
- Numbers trace to SLOs or baselines.
- Order confirmation has hard gates for correctness and authorization tests.
- Performance gates run only on hot-path changes or agreed schedules.
- Exceptions carry expirations and approvers.
- Gates clearly report FAIL, WARN, or INSUFFICIENT_DATA.
- A review schedule exists for false positives/negatives and thresholds.

The resulting pipeline may have fewer rules, yet **each rule protects a meaningful risk**.

## 22. Decision Record Template for a Threshold

A quality gate should have concise documentation sufficient for others to understand and re-evaluate it.

~~~text
GATE ID:
Name:
Applicable scope:
Risk/goal protected:
Rule and metric:
Data source/tool:
Baseline:
Threshold and calculation:
Measurement window / sample count:
Gate type: HARD / SOFT / INFO
Action on breach:
Technical owner:
Risk/business owner:
Permitted exceptions:
Compensating controls:
Next review date:
Adjustment triggers:
False-positive/negative evidence:
~~~

Abbreviated example:

~~~text
GATE ID: ORDER-CONFIRM-LATENCY
Scope: Order confirmation API in staging and canary
Goal: Protect confirmation flow p95 SLO
Metric: Per-endpoint p95 under representative workload
Source: Load test report and same-version telemetry
Threshold: Per approved endpoint SLO
Guardrails: p99, error rate, DB wait, connection saturation
Gate: HARD when samples suffice and SLO breached; WARN if samples insufficient
Action: Halt rollout, inspect request distribution and dependencies
Owner: Orders team; SRE partnering on metrics
Review: When SLO, workload, or dependencies change
~~~

Never fill thresholds with unsourced numbers. If policy is not yet approved, mark **to be determined** and assign evidence collection.

## 23. Process for Building or Adjusting a Quality Gate

1. **Identify risk:** describe prevented consequences, scope, and affected parties.
2. **Select signals:** find metrics or rules directly tied to the risk.
3. **Collect baseline:** measure with recorded tools and configuration.
4. **Choose gate type:** hard, soft, or informational based on consequence and trustworthiness.
5. **Set provisional threshold:** use SLOs, contracts, capacity limits, or justified baselines.
6. **Pilot in observation mode:** where appropriate, assess false positives/negatives before blocking.
7. **Define actions:** who responds, within what SLA, and whether rollback or exceptions apply.
8. **Integrate into pipeline:** keep fast PR feedback and place heavy checks at suitable stages.
9. **Monitor outcomes:** fail counts, bypasses, true/false alerts, and delivery latency impact.
10. **Review and tune:** raise, lower, toggle hard/soft, or retire the gate as evidence changes.

Not every gate needs a warning-only pilot. Mandatory security or correctness rules may need hard gates immediately once verified. For new, unproven metrics, observation mode prevents false blocking.

## 24. Self-Practice Exercises

### Exercise 1 — Choosing Thresholds for Two Service Types

A system has:
- A product catalog lookup API.
- An account-to-account money transfer API.

Propose distinct gates for the two APIs covering tests, permissions, concurrency, latency, auditing, and rollback. Explain why the same p95 threshold or coverage requirement should not apply everywhere.

*Hint:* Start from failure consequences and user contracts. Pick SLOs from real user experience; protect balances and permissions with dedicated tests/invariants.

### Exercise 2 — Evaluating a Coverage Gate

A team mandates 90% minimum repository-wide coverage. Afterward, developers exclude several hard-to-test packages and add getter-only tests to hit the ratio.

Identify:
- What is the gate actually measuring?
- Which bad behaviors does it incentivize?
- How should baselines/ratchets be applied instead?
- Which tests should be required directly rather than relying on percentages?

*Hint:* Inspect new code, critical business branches, assertions, contracts, and integration tests.

### Exercise 3 — Hard or Soft?

Classify these conditions as hard, soft, or informational in a concrete project and explain why:
- Build fails.
- A new style warning.
- Critical exploitable vulnerability on a public API.
- Coverage drops 1% in a rarely changed legacy package.
- Insufficient p99 samples.
- Migration lacks a data-protection plan.
- Build duration rises 10% on a single run.

*Hint:* No single answer fits without context. State risk level, signal reliability, and failure action.

### Exercise 4 — Designing a Performance Threshold

An endpoint has a 250 ms p95 SLO. The current load test sends 200 requests over 20 seconds using one tenant and a warm cache. The team wants a hard gate at p95 under 250 ms.

List the missing evidence before making this a hard gate. Redesign the workload and guardrails to avoid wrong conclusions.

*Hint:* Consider sample count, tenant/key distribution, cache misses, bursts, p99, error rate, and dependencies.

### Exercise 5 — Time-Bound Security Exception

A scanner flags a high-severity dependency. The team verifies it sits only in test tooling with no runtime exploit path, yet cannot upgrade because a compatible plugin is unavailable.

Write an exception record including scope, evidence, owner, compensating controls, expiry, and revocation trigger. Identify who must approve per organizational policy.

*Hint:* Do not write just "false positive"; preserve reachability evidence and re-evaluation conditions.

### Exercise 6 — Baseline for Legacy

A repository has 1,200 static analysis warnings. Propose how to:
- Capture a versioned, scoped baseline.
- Choose new bug categories to block immediately.
- Prevent debt growth in new code.
- Pay down old warnings by risk level.
- Prevent the baseline from becoming a permanent exemption list.

### Exercise 7 — Gamed Threshold

After enabling a "zero increase in warnings" gate, a team begins suppressing warnings in hard-to-fix areas. Warning counts stay equal to baseline while quality degrades.

Propose metrics or reviews to detect this trend, ways to govern suppressions, and when to revise gate policy.

### Exercise 8 — Write a Quality Gate Decision Record

Pick a real risk in a learning project, such as database migration, API compatibility, or N+1 queries. Write a decision record covering **goal, metric, baseline, threshold, gate type, failure action, owner, exceptions, and review date**. If data is missing, state what must be measured before locking numbers.

## 25. Knowledge Self-Check

**Q1.** Is a threshold widely used across other projects automatically right for the current project?

*Answer:* No. Consider risk, workload type, SLOs, baselines, maturity, and verification capability.

**Q2.** Does 90% coverage prove business logic is correct?

*Answer:* No. Coverage shows which code ran under the measurement tool; tests still require meaningful assertions and boundary cases.

**Q3.** Why shouldn't every static analysis warning block a merge?

*Answer:* Because severity and confidence vary; false positives, style warnings, and correctness bugs carry different consequences. Classify them and define actions.

**Q4.** Does a baseline mean accepting all legacy warnings?

*Answer:* No. Baselines separate legacy debt from new bugs; severe risks still require remediation based on real impact.

**Q5.** When is p95 insufficient as a hard gate?

*Answer:* When workloads or sample counts are unrepresentative, measurements are unstable, or guardrails like p99, error rate, and saturation are missing.

**Q6.** What does an exception record require?

*Answer:* Scope, rationale, evidence, owner/approver, compensating measures, expiration, revocation trigger, and remediation work.

**Q7.** Why avoid using one generic gate for every change type?

*Answer:* Because blast radius and risks differ. Documentation edits, billing logic, access control, and database migrations need different evidence.

**Q8.** Does a passing gate mean the system definitely has zero bugs?

*Answer:* No. It only confirms checked conditions passed within the specific scope and environment. Be aware of uncovered areas.

**Q9.** When should thresholds be reviewed?

*Answer:* When SLOs, workloads, data, tooling, architecture, incidents, or product obligations change, alongside periodic reviews.

**Q10.** What is the ultimate purpose of quality gates?

*Answer:* To enable change and release decisions grounded in evidence and risk, protecting quality without creating arbitrary barriers or incentivizing metric gaming.

## Key Takeaways

**Setting reasoned thresholds and reviewing them in context** means starting from the risk to protect, choosing signals tied to that risk, collecting baselines, and defining actionable conditions. Hard gates suit mandatory, clear, trustworthy requirements; soft gates or warnings suit cases needing review or trend tracking. Thresholds should vary with flow criticality, change type, data, load, SLOs, legacy code, and recoverability. Exceptions require owners, evidence, compensating controls, and expirations; baselines must serve as improvement starting points, not permanent immunities. A good quality gate **does not chase pretty numbers**: it helps teams catch real risks, make consistent decisions, and sustain **reliable, understandable, and changeable** software.
