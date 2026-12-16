# Avoiding Chasing Contract Counts or Green Test Rates

## Lesson Objectives

A contract testing program can report thousands of Pact interactions, hundreds of Spring Cloud Contract definitions, and a verification pass rate near 100%, yet production still suffers integration failures. This happens when teams measure artifact quantities or pipeline colors instead of measuring protection over truly critical interactions.

**Contract counts and green test rates are activity signals, not sufficient proof of integration quality.** They are meaningful only when knowing which contracts ran, which consumer/provider versions fell within scope, whether tests can catch faulty changes, and whether integration defects still escape into real environments.

This lesson builds outcome-driven contract testing governance. We define clear metrics tied to risk and deployment behavior, combining evidence from Pact Broker, Spring Cloud Contract, CI/CD, and production. We also examine how KPIs get gamed and how to design reviews that discourage useless tests or widened matchers merely to turn pipelines green.

The **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module guides automating contract testing in Java/Spring using Pact, Pact Broker, and Spring Cloud Contract—from consumer interactions to provider verification, stub generation, data isolation, versioning, breaking-change detection, and CI/CD integration.

After this lesson, you will be able to:

- Distinguish input/output metrics from outcome metrics.
- Explain why Pact file counts, contract definition counts, and standalone pass rates mislead.
- Build a scorecard measuring risk-based coverage, verification freshness, and consumer/provider compatibility.
- Define numerator, denominator, measurement window, and scope for each metric.
- Measure escaped production integration defects, detection lead time, and recovery time.
- Evaluate contract test quality via negative checks and mutation testing.
- Use Pact Broker deployment records, selectors, and verification results in proper context.
- Combine Spring Cloud Contract generated tests/stubs with runtime evidence.
- Avoid quotas that inflate contract counts without increasing protection.
- Design governance reviews and dashboards that drive improvement rather than team rankings.

## 1. What Should We Measure When Investing in Contract Testing?

The purpose of contract testing is reducing risk when one service changes while another depends on it. Governance questions should therefore be:

- Which critical interactions are identified and protected?
- Do running consumer/provider versions hold sufficiently fresh compatibility evidence?
- Are contract-breaking changes caught prior to deployment?
- When contract tests fail, do teams find root causes and resolve them promptly?
- Which integration defects still escape to production?
- Does the cost of maintaining contract tests match the risk they mitigate?

These questions target operational outcomes. Counting files or green jobs answers only a small fraction.

### 1.1. Three tiers of metrics

Metrics can be divided into three tiers:

| Tier | Measures | Examples | Usage |
| --- | --- | --- | --- |
| Input/activity | Effort or activity performed | Published Pacts count, generated provider tests count | Track adoption, spot anomalies |
| Output/quality signal | Direct outputs of checking processes | Rate of verified consumer versions, verification freshness, test reliability | Assess scope and trustworthiness |
| Outcome | Impact on integration and delivery | Contract defects escaped to production, detection time, recovery time | Assess real effectiveness |

Input metrics help gauge program scale, but should not serve as standalone quality goals. Output metrics show how well controls operate. Outcome metrics reveal whether real risk actually dropped.

### 1.2. Chain of evidence

A sound chain of evidence:

~~~text
Inventory of critical interactions
        |
        v
Consumer tests generate contracts matching real needs
        |
        v
Pact / SCC artifacts are versioned
        |
        v
Provider verification runs on relevant versions
        |
        v
can-i-deploy checks target environment
        |
        v
Deployment record logs actually deployed version
        |
        v
Production telemetry records integration defects
        |
        v
Reviews identify residual risk and improvements
~~~

Each step can produce metrics, yet no single step alone proves the entire chain safe. For instance, passing provider verification does not prove that provider version deployed; deployment records do not prove every consumer was adequately selected.

## 2. Why Are Contract Counts Vanity Metrics?

Consider two teams:

- Team A has 600 Pact interactions, many checking the same basic response.
- Team B has 45 interactions focused on high-risk payment, refund, and reconciliation flows.

Team A has higher volume, yet not necessarily better protection. Team A's 500 interactions may duplicate checks or assert trivial fields, while Team B protects high-impact failure modes.

Counts reveal nothing about:

- How many critical business flows are protected.
- How many deployed consumer versions enter verification.
- Whether contracts were published and verified recently.
- Whether matchers are strict enough to catch breaking changes.
- Whether provider verification runs against the real implementation.
- Whether tests are stable or frequently flaky.
- Whether consumers actually use the described endpoints/messages.
- Whether obsolete contracts linger despite zero remaining usage.

### 2.1. One interaction does not equal one unit of coverage

A Pact can hold multiple interactions. An interaction can verify an endpoint with several fields. Coverage cannot be computed simply by summing interactions because:

- Multiple interactions may protect the same flow.
- One interaction may guard a rare yet catastrophic branch.
- One contract may use overly broad matchers failing to catch type errors.
- A consumer may publish a Pact still unverified by the provider.
- A provider may verify a Pact whose version is not running in production.

A more suitable governance unit is **business-meaningful consumer-provider interactions**, paired with key scenarios and version/deployment context.

### 2.2. Example: contract count rises while coverage stagnates

Before:

- Checkout calls Pricing.
- One Pact interaction verifies the price response.
- Provider verification runs against the Pricing release version.

After a KPI push:

- The team creates 20 near-identical interactions with different SKUs.
- Each interaction checks only status code and body existence.
- None checks currency, nullability, error responses, or rounding assumptions.
- No deployed consumer versions are added.
- Provider selectors still fetch one old consumer version.

Dashboards show Pact counts surging. Integration risk stays virtually unchanged.

### 2.3. Counts still help when placed in the right role

Counts can still track:

- Tool adoption levels.
- Services publishing zero contracts despite having multiple consumers.
- Duplicate or unused Pact artifacts.
- Storage and verification time estimates.
- Onboarding velocity for new boundaries.

However, pair counts with ownership, active consumer/provider relationships, verification results, and interaction criticality. Never make "every service must have at least N Pact files" a quality definition.

## 3. Why Are Green Test Rates Misleading?

A figure like 99.8% green builds sounds reassuring. Yet it can stay high because:

- Providers verify only one easy-to-pass consumer version.
- Selectors omit deployed consumer versions.
- New Pacts never publish.
- Contract matchers are overly broad.
- Tests skip under pipeline conditions.
- Verification jobs fail without being marked required.
- Pending failures are mistaken for passes.
- Consumer tests use internal mocks instead of checking HTTP/message boundaries.
- The verified provider version differs from the version being deployed.

Green rates must be read alongside denominators, selection policies, and actual test execution states.

### 3.1. Do not collapse statuses into a single PASS/FAIL

Dashboards should distinguish:

| Status | Meaning |
| --- | --- |
| Passed | Interaction executed and verified successfully |
| Failed | Interaction executed and failed to meet contract |
| Pending failure | Verification failed, though pending policy may not block provider build |
| Skipped | Did not run due to pipeline conditions or config |
| Not selected | Pact excluded from verifier selection set |
| No result | No verification result published yet |
| Stale | Result exists but no longer represents current versions |
| Flaky | Outcome shifts unstably across runs with identical inputs |

Never count Skipped, Not selected, or No result inside Passed. Never interpret Pending failure as compatibility success.

### 3.2. Denominators must reflect the scope needing protection

Suppose a team reports 98/100 Pact verifications passing. Ask:

- Does 100 represent all consumer versions needing protection or only 100 selected versions?
- Are production-deployed consumer versions included?
- Were 20 unselected Pacts excluded from the denominator?
- Are the 98 PASSes bound to the exact provider version slated for deploy?
- Are results fresh since the latest provider change?

If the denominator counts only selected Pacts, the metric measures pass rate within the selected subset—not compatibility across the ecosystem.

## 4. Designing a Risk-Based Scorecard

A sound scorecard combines scope, quality, freshness, detection effectiveness, and production outcomes.

Categories can include:

1. **Coverage of critical interactions:** critical interactions protected.
2. **Compatibility evidence:** relevant versions verified.
3. **Freshness:** verification evidence represents current versions.
4. **Detection effectiveness:** breaking changes caught pre-deploy.
5. **Operational outcome:** escaped integration defects and resolution time.
6. **Test reliability:** flaky/skip rates and maintenance cost.
7. **Governance health:** ownership, pending debt, and lifecycle hygiene.

Everything need not collapse into one score. Dashboards can expose separate dimensions so strong scores elsewhere never mask a major gap.

### 4.1. Weighting by criticality

Not all interactions carry equal risk.

| Tier | Failure impact | Example | Prioritization |
| --- | --- | --- | --- |
| Critical | Financial, transactional, or critical data corruption | Payment authorization, refund, ledger posting | Mandatory coverage and verification |
| High | Core business flow disrupted | Checkout pricing, order creation | Release-gated |
| Medium | Secondary capability fails | Product recommendations | Appropriate verification cadence |
| Low | Low-impact or internal function | Non-critical metadata enrichment | Lighter controls acceptable |

Risk tiers can be assigned per consumer-provider relationship based on business impact, blast radius, traffic, data sensitivity, and recoverability. Weightings must be reviewed by product/service owners; never assign purely by request volume.

## 5. Metric 1 — Coverage of Critical Interactions

**Question:** How many critical consumer-provider interactions have meaningful, owned contract tests?

One usable definition:

\[
\text{Critical interaction coverage} =
\frac{\text{Critical interactions with qualifying contract tests}}
{\text{Total critical interactions in inventory}}
\times 100\%
\]

The numerator counts an interaction only when:

- Consumer/provider identities are clear.
- An owner exists.
- Concrete request/response or message scenarios exist.
- Matchers check fields/headers the consumer depends on.
- Tests execute in required pipelines.
- Provider verification or equivalent verification produces evidence.
- Tests bind to traceable versions.

The denominator must come from an interaction inventory, architecture map, or service ownership registry—never from published Pact counts.

### 5.1. Calculation example

An inventory lists 40 critical interactions. Among them:

- 30 have Pact/SCC tests.
- 26 run in required CI.
- 22 hold fresh provider verification for relevant versions.
- 4 tests run only on mocks without boundary evidence.

If coverage criteria require both contract tests and provider verification, the numerator is 22:

\[
22/40 = 55\%
\]

Do not report 30/40 = 75% as if all interactions were protected. Display stages separately: authored 75%, required in CI 65%, verified 55%.

### 5.2. Avoid raising coverage by lowering criteria

Do not mark an interaction covered merely because a Pact file exists. Enforce minimum criteria:

- Scenario meaningful to the consumer.
- Required fields and data types checked.
- Important error behaviors described.
- Provider verification runs against real implementation.
- Version/branch metadata accurate.
- CI does not silently skip tests.

Coverage rising via newly added critical interactions is real progress. Coverage rising by relaxing definitions is merely reporting drift.

## 6. Metric 2 — Protected Consumer Versions

**Question:** Are supported deployed or released consumer versions included in provider verification policy?

A useful metric:

\[
\text{Deployed consumer protection} =
\frac{\text{Deployed consumer versions selected with valid verification results}}
{\text{Total deployed consumer versions needing protection}}
\times 100\%
\]

Scope can be computed per environment:

- Production.
- Staging if used as a release gate.
- Environments with distinct support contracts.

Exclude end-of-support versions only per formally approved policy; never drop older versions arbitrarily just to boost metrics.

### 6.1. Pact Broker selectors and deployment records

Pact Broker stores branch/version metadata, verification results, and deployment records. Use them to identify deployed versions and select matching consumer versions during provider verification.

Ensure:

- Consumer versions bind to immutable builds.
- Branch metadata publishes accurately.
- Deployment records write only after successful deploy.
- Provider verifier selectors cover deployed/released versions per policy.
- Provider version and branch on verification results are accurate.

The latest Pact on `main` does not substitute evidence for an older consumer version still running in production.

### 6.2. Example

Production runs:

- Checkout 4.1.2.
- Mobile BFF 3.4.0.
- Order Reconciliation 2.6.1.

Provider verification policy selects only Checkout latest 4.2.0 and Mobile BFF latest 3.5.0. Dashboards may show all selected Pacts passing, yet deployed consumer protection remains low because actual running versions lack verification.

This metric exposes gaps invisible to raw pass rates.

## 7. Metric 3 — Verification Freshness

**Question:** Were verification results generated for current provider and consumer versions, or are they stale?

A measurable metric:

\[
\text{Fresh verification coverage} =
\frac{\text{Critical relationships with results for exact version pairs within freshness window}}
{\text{Total critical relationships requiring verification}}
\times 100\%
\]

Freshness windows must not rely solely on "within 7 days." More importantly, results must bind to the exact candidate provider version and relevant consumer versions.

Example:

- Pricing 3.8.1 verified against Checkout 4.2.0 yesterday.
- Pricing 3.8.2 built today after changing the serializer.
- 3.8.1's verification result does not prove 3.8.2 compatible.

Time thresholds can trigger stale warnings, yet version identity remains the primary criterion.

### 7.1. Forms of stale evidence

- Provider code changed after verification.
- New consumer Pact version published without verification.
- Provider branch changed while results bind to an old branch.
- Old stub artifacts remain used in consumer tests.
- Pact content changed while dashboards show only pacticipant names.
- Verification results published to a different Broker than the release gate uses.

### 7.2. Showing freshness by status

Rather than a single percentage, classify:

- Current: matches exact version pair pending deploy.
- Recent but not current: recent yet different provider/consumer version.
- Stale: exceeded freshness window or superseded by newer versions.
- Missing: no result yet.
- Invalid context: wrong branch, environment, or Broker.

Freshness metrics stop teams from approving new artifacts using stale green verifications.

## 8. Metric 4 — Contract Defect Escape Rate

**Question:** How many in-scope contract integration defects escaped into post-release environments?

An agreed definition:

\[
\text{Contract defect escape rate} =
\frac{\text{Contract-detectable integration defects found post-deploy}}
{\text{Total contract defects found pre- and post-deploy}}
\times 100\%
\]

This is one trend indicator, not the sole standard formula. Denominators can swap to release counts or critical change counts, provided definitions stay consistent.

Classify root cause for each incident:

- Contract source failed to capture behavior the consumer needed.
- Pact/SCC matchers too broad or missing assertions.
- Provider verification did not run.
- Consumer version selectors missed deployed versions.
- Verification ran on a different artifact than deployed.
- Runtime configuration/serialization differed from tests.
- Dependency, Broker, or infrastructure issue outside contract scope.
- Deployment ordering created an untested version pair.

Do not label every integration incident a contract defect. Count only defects contract testing could reasonably catch within agreed scope.

### 8.1. Pairing with severity and blast radius

A wrong currency in a payment response hits harder than a missing optional description. Group by:

- Critical escaped defects.
- High escaped defects.
- Medium/low escaped defects.

Track both counts and severity. One severe incident must never be hidden behind hundreds of passing tests.

### 8.2. Example

In a quarter:

- 12 contract-related defects caught pre-deploy.
- 3 contract-related defects found post-deploy.

Escape rate:

\[
3/(12+3)=20\%
\]

If next quarter drops to 1 post-deploy defect and 14 pre-deploy defects:

\[
1/(14+1)\approx 6.7\%
\]

This suggests improvement if classification and traffic levels remain comparable. Still read incident narratives; small counts fluctuate sharply with release volume.

## 9. Metric 5 — Detection Lead Time and Recovery Time

Pass rates do not reveal how quickly teams spot incompatibilities.

### 9.1. Time to detect

Measures elapsed time from introducing an incompatible change in a build/contract until systems emit actionable alerts.

Example:

- Commit alters response type at 10:00.
- Consumer/provider verification fails at 10:04.
- Developer receives notification at 10:05.

Detection lead time runs from change to useful alert—not from opening a dashboard to noticing red status.

### 9.2. Time to diagnose

Measures elapsed time from alert to pinpointing root cause and owner.

A contract test yielding clear messages like "expected integer, received string at $.priceMinor" shortens diagnosis far better than generic "verification failed" logs.

### 9.3. Time to restore compatibility

Measures from confirmed incompatibility until provider/consumer hold compatible versions with fresh published evidence.

Do not stop the clock at code merge. For release safety, matching verification results and updated deployment states are needed where applicable.

### 9.4. Measuring by percentiles

Durations skew heavily. Medians can look healthy while certain incidents drag on for days.

Display:

- Median (P50).
- P90.
- Count of incidents exceeding support targets.
- Breakdown by criticality and service boundary.

Avoid relying on a single mean when one long incident skews the picture.

## 10. Metric 6 — Test Effectiveness, Not Just Execution

A test can run and pass yet fail to catch breaking changes. Assess whether tests are sensitive enough to catch the bugs contracts aim to prevent.

### 10.1. Negative tests

For a response contract, inject deliberate faulty variants:

- Change `priceMinor` from integer to string.
- Drop a required field.
- Change `currency` to an unsupported value.
- Return null where the consumer forbids null.
- Change HTTP status or content type.
- Drop a message header the consumer needs.
- Publish a message to the wrong destination.

Verify tests fail for the exact expected assertion. If tests still pass, matchers/contracts may be overly loose or tests are not exercising the target boundary.

### 10.2. Contract-level mutation testing

Mutation testing introduces small perturbations in provider responses or contract fixtures to see if suites catch them.

Example:

| Mutation | Expected outcome |
| --- | --- |
| `priceMinor` from `199000` to `"199000"` | Fail if consumer requires number |
| Drop `sku` | Fail if required |
| `currency` VND to GBP | Fail if interaction supports only VND |
| Drop `correlationId` | Fail if consumer depends on header |
| Change route/destination | Fail if consumer relies on that destination |
| Add unrelated field | Can PASS if contract tolerates additive fields |

You need not mutate every field on every build. Pick mutations representing critical assumptions and run at a suitable cadence.

### 10.3. Limitations of mutation scores

You can compute:

\[
\text{Mutation score} =
\frac{\text{Mutations caught by tests}}
{\text{Total evaluable mutations}}
\times 100\%
\]

Yet mutation scores can become vanity metrics if:

- Mutations do not represent real risks.
- Equivalent mutations count as test misses.
- Suites are written to kill mutations without reflecting consumer behavior.
- Mutations target only easy-to-catch fields.
- Teams optimize scores while ignoring escaped defects.

Use mutation scores as a matcher-quality diagnostic, not a standalone target.

## 11. Metric 7 — Test Reliability and Flakiness

Contract tests lose credibility if identical source, dependencies, and environments alternate between pass and fail.

Measurable as:

\[
\text{Flaky test rate} =
\frac{\text{Test executions identified as flaky}}
{\text{Total test executions}}
\times 100\%
\]

Define flaky explicitly, such as identical commits/configurations producing varying results without valid input changes. Never label every failure flaky; genuine contract mismatches are vital signals.

Common flakiness sources:

- Shared queues or unisolated test data.
- Unstable async message timing and timeouts.
- Execution-order-dependent tests.
- Non-idempotent provider states.
- Stub server port collisions.
- Snapshot artifacts mutating mid-test.
- Temporary unavailability of external repositories/brokers.
- Uncontrolled clocks or random values.

### 11.1. Track skipped tests separately

If pipelines frequently skip provider verification due to branch filters, missing credentials, or timeouts, the remaining tests' pass rate can still look high.

Track:

- Required tests expected.
- Tests actually executed.
- Tests skipped.
- Jobs canceled.
- Jobs failed due to infrastructure.
- Jobs failed due to contract mismatch.

A skipped required verification must show up as a coverage gap, never silently convert into PASS.

## 12. Metric 8 — Pending Age and Verification Backlog

Pending Pacts let providers onboard new contracts without immediately breaking builds, yet lingering pending failures create compatibility debt.

Track:

- Open pending failures count.
- Pending age in days.
- Critical pending interactions count.
- Ownerless pending failures.
- Percentage resolved within support windows.
- Root causes: provider unimplemented, consumer contract wrong, or test setup broken.

One metric:

\[
\text{Pending resolution time} =
\text{Timestamp of successful verification}
-
\text{Timestamp of first pending failure}
\]

If a Pact is superseded or its branch abandoned, transition lifecycle state cleanly rather than letting pending entries linger forever.

**A pending failure is still a failure.** Never count it as a pass merely because the provider build continued. Nor is WIP selection a release approval.

## 13. Metric 9 — Verification Cost and Feedback Time

Contract testing must deliver feedback fast enough for developers to use. Measure:

- Consumer test duration.
- Provider verification duration.
- Time fetching stubs from Maven repositories/Pact Broker.
- Broker/test infrastructure startup time.
- Elapsed time from Pact publish to provider verification result.
- Build retry rate due to infrastructure.

If suites grow too slow, teams may skip tests or demote them out of required pipelines. Yet cutting runtime by dropping critical consumer versions or Broker-backed checks erodes coverage.

Optimize by tier:

- Fast consumer unit/adapter tests.
- Contract generation and verification in CI.
- Scoped Broker-backed integration tests.
- Release gates covering critical versions/environments.

Never compare durations across teams when one checks many consumer versions and another checks only one.

## 14. Metric 10 — Ownership and Lifecycle Hygiene

Ownerless contracts quickly become orphaned artifacts.

Track:

- Rate of critical relationships having both consumer and provider owners.
- Pact versions no longer aligned with deployment/release policies.
- Provider branches failing to publish accurate branch metadata.
- Stub artifacts untraceable to commits/builds.
- Deployed consumer versions lacking verification evidence.
- Contract removals lacking deprecation/approval records.
- Rate of incidents with completed postmortem actions.

Lifecycle hygiene does not mean deleting all old Pacts. Retain artifacts needed for audits/reproducibility per retention policies; distinguish historical artifacts from versions still inside compatibility scope.

## 15. Defining Auditable Metrics

Every metric needs a brief, unambiguous specification. Example:

~~~text
Metric: Deployed consumer protection
Purpose: Measure deployed consumer versions holding provider verification evidence
Numerator: Deployed consumer versions in the selected environment
            with successful verification for the candidate provider version
Denominator: All deployed consumer versions within protected scope
Window: At release gate execution time
Source: Pact Broker deployment records + verification results
Exclusions: Versions past end-of-support per approved policy
Owner: Provider team + platform governance
Known limits: Excludes unregistered consumers or unrecorded metadata
~~~

Never silently alter formulas between quarters. When scope or calculation changes, version the metric and document the change so readers do not compare apples to oranges.

### 15.1. Questions every metric must answer

- Is the counted unit an interaction, pacticipant version, consumer-provider relationship, or deployment?
- Can the same item be counted multiple times?
- Does the denominator come from the Broker or an independent inventory?
- When is the snapshot taken?
- How is missing data counted?
- How are skipped and pending statuses classified?
- Are any environments excluded?
- Who is accountable for fixing a degrading metric?
- Could the metric be artificially inflated by tweaking selectors, matchers, or scope?

If these remain unanswered, the metric is not mature enough for governance decisions.

## 16. Building Multi-Dimensional Dashboards

A good dashboard shows viewers risk and next actions, not just red/green lights.

Example scorecard:

| Dimension | Metric | Current view | Action when unhealthy |
| --- | --- | --- | --- |
| Coverage | Critical interaction coverage | By risk tier | Add scenarios and owners |
| Compatibility | Deployed consumer protection | By environment/provider | Fix selectors or verify missing versions |
| Freshness | Current version-pair evidence | Current/stale/missing | Re-verify exact versions |
| Effectiveness | Escaped contract defects | By severity | Tighten matchers and release gates |
| Detection | Detection lead time P50/P90 | By boundary | Shorten feedback loops |
| Reliability | Flaky/skip rate | By suite/job | Isolate data and fix infrastructure |
| Pending | Pending age/backlog | By owner/criticality | Resolve or retire per lifecycle |
| Delivery | Verification feedback time | By provider/consumer | Optimize test tiers |
| Governance | Ownership completeness | By critical relationship | Assign owners and support policies |

Dashboards do not require a single composite score. If using one, keep critical metrics as hard guardrails; never let high average coverage offset an unverified critical consumer.

### 16.1. Tiered dashboard views

Provide three perspectives:

- **Executive:** escaped defect trends, critical coverage, deployment risk, and resolution times.
- **Service owner:** consumer/provider relationships, deployed versions, stale evidence, pending backlogs.
- **Developer:** failing interactions, expected/actual values, test durations, stub versions, and actionable logs.

Each role needs different granularity. Executives do not need lists of thousands of Pact files; developers need exact assertion diffs.

## 17. Quarterly Scorecard Example

An organization has 12 provider services and 35 critical consumer-provider relationships. After one quarter, governance summarizes:

| Metric | Start of quarter | End of quarter | Interpretation |
| --- | ---: | ---: | --- |
| Critical interaction coverage | 54% | 71% | Added protection on key flows |
| Deployed consumer protection | 62% | 91% | Better selector/deployment inventory coverage |
| Current verification evidence | 70% | 88% | Fewer stale version pairs |
| Contract defects escaped | 5 | 2 | Fewer escapes; inspect severity |
| Detection lead time P90 | 46 min | 18 min | Faster feedback |
| Flaky execution rate | 4.8% | 1.6% | More reliable tests |
| Pending critical failures > 14 days | 7 | 2 | Reduced pending debt |
| Pact artifacts published | 420 | 510 | Activity context only; not proof of quality |

Pacts rising from 420 to 510 is not the primary reason to judge the program improved. Stronger proof lies in higher deployed consumer protection and freshness, fewer escaped defects, and faster feedback.

Also factor in change volume: fewer releases late in the quarter can lower escaped defects simply through fewer opportunities. Normalize by releases or critical changes while keeping raw counts and severities visible.

## 18. Avoiding Perverse KPIs

KPIs shape team behavior. Rewarding contract counts incentivizes splitting interactions into tiny fragments. Rewarding pass rates incentivizes loosening matchers, dropping hard tests, or shrinking selectors.

| Misaligned KPI | Likely gaming behavior | Better alternative |
| --- | --- | --- |
| Every service needs N Pact files | Splitting interactions to hit quota | Coverage over critical relationships |
| Verification pass rate must hit 100% | Widening matchers, dropping failing Pacts | Failure classification and escaped defects |
| Monthly increase in provider tests | Generating duplicate or low-value tests | Test effectiveness and risk coverage |
| Zero pending failures allowed | Disabling WIP/pending or masking failures | Pending age, owner, and resolution evidence |
| Minimize runtime at all costs | Dropping consumer versions or Broker tests | Feedback time paired with coverage guardrails |
| Zero red CI builds | Skipping required jobs or retrying until green | Execution completeness, flake rate, failure transparency |
| Delete old contracts to shrink inventory | Losing evidence for deployed consumers | Lifecycle status and support policy |
| Highest coverage team wins | Unfair ranking across differing scopes | Trends per risk tier and improvement actions |

### 18.1. Never use metrics to rank individuals

Contract testing is a shared effort across consumer, provider, platform, and release teams. One provider may naturally have far more consumer relationships than another; comparing raw counts is unfair.

Use metrics to spot bottlenecks and support teams:

- Consumers not publishing Pacts.
- Providers not verifying new versions.
- Platform repositories slowing stub downloads.
- Unclear ownership.
- Flaky tests caused by shared Brokers.
- Missing deployment metadata.

Never turn dashboards into individual leaderboards or tools to punish teams for useful pre-deploy failures.

## 19. Reading Pass Rates Alongside Selection Policy

A common formula:

\[
\text{Verification pass rate} =
\frac{\text{Successful verification results}}
{\text{Completed verification results}}
\times 100\%
\]

This formula describes only completed results. It excludes unselected Pacts, skipped jobs, and missing results.

Always display alongside it:

- Expected relationships count.
- Selected Pact versions count.
- Completed verifications count.
- PASS count.
- FAIL count.
- Pending failures count.
- Skipped/canceled count.
- Missing/stale results count.
- Selector policy and measured provider version.

### 19.1. Example

Policy mandates protecting 50 critical consumer-provider relationships:

- 40 selected.
- 38 verifications completed.
- 37 PASS.
- 1 FAIL.
- 10 unselected.

Pass rate among completed results:

\[
37/38 \approx 97.4\%
\]

Yet selection coverage is only:

\[
40/50 = 80\%
\]

And completion coverage across total scope:

\[
38/50 = 76\%
\]

Reporting 97.4% alone hides 24% of scope lacking verification results. This illustrates why pass rates cannot stand alone.

## 20. Grounding Metrics in Pact Broker and Spring Cloud Contract

### 20.1. Pact Broker

Use the Broker as a source for:

- Pact versions and consumer/provider identities.
- Branch metadata.
- Provider verification results.
- Pending/WIP context when enabled.
- Deployment/release records.
- Version-to-environment relationships.

Yet the Broker does not automatically know external consumers, jobs failing to publish Pacts, or live production traffic. Pair Broker data with deployment inventories and telemetry.

### 20.2. Spring Cloud Contract

With SCC, collect:

- Contract sources per provider.
- Generated provider test counts and execution results.
- Stub artifact coordinates/versions/checksums.
- Provider verification reports.
- Consumer test results using stub artifacts.
- Build provenance and release identities.

Do not equate generated test counts with automatic coverage. Know which contracts generated tests, whether tests executed, whether real provider implementations were invoked, and whether consumers use the right stub version.

### 20.3. Do not mix Pact and SCC artifacts into one ambiguous denominator

A module may use Pact for one boundary and SCC for another. When aggregating:

- Standardize the counting unit as consumer-provider relationships or critical interactions.
- Preserve contract tool type for breakdown analysis.
- Avoid double-counting identical behavior specified in both tools.
- Never compare raw artifact counts across the two tools.
- State clearly which workflow produced each piece of verification evidence.

## 21. Governance Reviews: From Dashboards to Action

An effective review does more than read numbers. It answers:

1. Which risks grew or shrank?
2. Which consumer/provider versions lack evidence?
3. Which incidents escaped to production and why did contract tests miss them?
4. Which tests are flaky or skipped?
5. Which pending failures are overdue?
6. Are any matchers overly loose or tests duplicated?
7. Could upcoming changes break compatibility?
8. Who owns each action and what specifically must happen?

Every action should specify:

- Boundary/service owner.
- Observed issue.
- Risk or impact.
- Remediation step.
- Completion evidence.
- Deadline aligned with criticality.

Never create actions solely to turn dashboard colors green. Actions must reduce concrete risk or cut feedback cost.

### 21.1. Example of a quality action

Poor:

~~~text
Increase Pricing Pact count by 20%.
~~~

Better:

~~~text
Pricing has 3 deployed consumers lacking verification evidence for the release candidate.
Owner: Pricing team.
Action: update selectors and run provider verification for the exact deployed versions.
Done when: Broker holds successful results bound to the provider candidate and deployed consumer versions.
~~~

The second specifies scope, owner, and verifiable completion evidence.

## 22. Practical Exercise

You manage a contract testing program across three services:

- Checkout calls Pricing.
- Checkout publishes `OrderCreated` for Inventory.
- Billing calls Payment.

Current dashboard reports:

- 800 Pact interactions.
- 98.9% verification pass rate.
- 100% green provider builds.
- 12 pending failures.
- 0 escaped contract defects.

Yet Billing just hit a production outage because the provider returned `amount` as a string instead of an integer, discovered post-deploy.

### Part A — Critique current metrics

1. Identify the denominator behind the 98.9% pass rate.
2. List unselected Pacts/consumer versions.
3. Check whether green provider builds mask pending failures or skipped jobs.
4. Identify Billing's deployed consumer version.
5. Check whether the verified provider version matches the deployed version.
6. Check whether Pact matchers assert numeric type or merely field presence.
7. Check whether the incident fits the escaped contract defect definition.
8. Explain why the dashboard claimed 0 escaped defects despite the incident.

### Part B — Design a new scorecard

9. Create an inventory of critical interactions.
10. Define critical interaction coverage.
11. Define deployed consumer protection.
12. Define verification freshness.
13. Define escaped contract defect rate.
14. Define detection lead time and recovery time.
15. Define separate flaky/skipped/pending metrics.
16. Document numerator, denominator, source, owner, and exclusions per metric.
17. Classify metrics across activity, output, and outcome.

### Part C — Improve test effectiveness

18. Create a negative fixture with `amount` as string `"1000"`.
19. Verify consumer/provider contract tests fail due to type mismatch.
20. Check whether Spring Cloud Contract matchers or Pact matching rules are tight enough.
21. Verify provider verification runs against the real implementation.
22. Update selectors to cover deployed Billing versions.
23. Re-run verification and publish results under accurate versions/branches.
24. Update incident records and track preventive actions.

### Part D — Governance

25. Propose dashboard views for executive, service owner, and developer roles.
26. Replace the "800 Pact interactions" KPI with risk-tiered coverage.
27. Replace the "100% green builds" KPI with execution completeness, selection coverage, and result breakdown.
28. Design pending-failure reviews by age and criticality.
29. Write one action with owner and completion evidence.
30. State remaining limitations of the new metrics.

**Passing criteria:** never infer quality from raw contract counts or pass rates alone; define denominators and scope; uncover type-matcher and selection gaps; design scorecards tied to deployed versions, freshness, and escaped defects; propose verifiable governance actions.

## 23. Checklist Before Using Metrics for Governance Decisions

### Metric definition

- [ ] Each metric has a clear purpose.
- [ ] Numerator and denominator are defined.
- [ ] Scope/environment/time window are recorded.
- [ ] Missing, skipped, pending, and stale states are distinguished.
- [ ] Data sources and source limitations are documented.
- [ ] Formula changes carry versions/changelogs.

### Coverage and compatibility

- [ ] Critical consumer-provider relationships inventory exists.
- [ ] Denominators do not rely solely on published Pact files.
- [ ] Deployed/released consumer versions are protected.
- [ ] Provider verifications bind to accurate versions/branches.
- [ ] Freshness tracks version pairs, not timestamps alone.
- [ ] Pact/SCC tests check behaviors consumers truly depend on.

### Effectiveness and outcome

- [ ] Negative tests exist for types, required fields, headers, and routing.
- [ ] Escaped-defect classification exists.
- [ ] Detection/diagnosis/recovery times are measured.
- [ ] Flaky and skipped executions appear separately.
- [ ] Pending failures track owners and age.
- [ ] Production incidents feed back into contract/test improvements.

### Governance

- [ ] No Pact file count quotas serve as quality targets.
- [ ] Never force 100% pass rates by widening matchers or dropping tests.
- [ ] Never use metrics to rank individuals.
- [ ] Dashboards drive owner-backed actions with evidence.
- [ ] Critical guardrails cannot be offset by high scores elsewhere.
- [ ] Policies are reviewed jointly by consumer/provider/platform owners.

## Summary

**Do not optimize contract counts or green rates; measure whether critical interactions are protected by fresh evidence capable of catching faults.** Pact file counts and pass rates are activity/output signals, not standalone proof of coverage or production safety. Use critical relationship inventories, deployed consumer protection, verification freshness, escaped contract defects, detection/recovery times, test reliability, and pending backlogs for a balanced view. Clearly specify numerators, denominators, selectors, version context, and data limits. Combine Pact Broker, Spring Cloud Contract, CI/CD, and production telemetry; review metrics to expose risk and assign owned actions rather than letting KPIs incentivize duplicate tests, loose matchers, or hidden failures.
