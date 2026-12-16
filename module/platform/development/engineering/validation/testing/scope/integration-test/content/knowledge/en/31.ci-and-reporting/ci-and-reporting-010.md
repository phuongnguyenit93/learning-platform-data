# Defining Quality Gates from Results and Identified Risks

## 1. Why isn't a mostly green integration-test suite enough to merge or release?

A Spring Boot service includes an ordering API, PostgreSQL, Kafka, Redis, and a simulated payment gateway. CI reports:

~~~text
Executed 210 tests
Passed 208
Failed 1: PaymentIdempotencyIT.mustNotDoubleCharge
Skipped 1: InventoryReservationIT.preventOversell
Pass rate among executed: over 99%
~~~

Should this merge because the pass rate exceeds 99%? **No.** One double-charge defect or one skipped no-oversell test can outweigh hundreds of low-risk passing tests. Conversely, a minor metadata log-formatting failure in a nightly suite need not block every release unconditionally if pre-agreed risk assessments, owners, and valid exception paths exist.

A **quality gate** is a **policy- and evidence-based decision** determining whether a change may cross the next boundary (merge, deploy, promote, release). The gate must answer:

- Which risks and **business invariants** must be protected?
- Were the corresponding tests **genuinely discovered, executed, and finished**?
- Is each result `PASSED`, `FAILED`, `SKIPPED`, `ERRORED`, `CANCELLED`, or lacking evidence?
- Do reports match the exact commit SHA, environment, and policy version?
- Given agreed severity tiers, is the decision **PASS**, **BLOCK**, or **REVIEW REQUIRED**?
- Are any exceptions formally approved, scoped, expiring, and recorded in an audit trail?

This lesson belongs to the **CI and Reporting** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module: learn to design integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies; practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable CI suites.

### Learning Outcomes

After this lesson, you will be able to:

1. Translate business requirements into a `risk → invariant → test → evidence → gate rule` table.
2. Classify functional failures, infrastructure failures, discovery errors, timeouts, skips, and flaky reruns.
3. Design gates for PRs, merge queues, `main` pushes, staging, and releases.
4. Prevent average pass rates from masking critical defects or `0 tests executed` from turning falsely green.
5. Aggregate results across modules and shards under fail-closed principles.
6. Bind run IDs, SHAs, test/environment provenance, and policy versions to gate decisions.
7. Integrate waivers and quarantines into approval workflows with owners, scopes, expirations, and audits.
8. Connect JUnit XML, Maven Failsafe, Gradle, Testcontainers, and CI jobs.
9. Test the gate itself against missing reports, cancellations, skips, and critical failures.
10. Track selection misses, flaky rates, CI costs, and gate reliability drift.

## 2. Gates differ from triggers, selectors, runners, and reporters

~~~mermaid
flowchart TD
    A[PR or release candidate] --> B[Risk classification]
    B --> C[Select required integration evidence]
    C --> D[JUnit Spring Testcontainers execution]
    D --> E[Collect reports job outcomes and artifacts]
    E --> F[Validate completeness and provenance]
    F --> G[Apply versioned risk policy]
    G --> H{Decision}
    H -->|PASS| I[Allow next stage]
    H -->|BLOCK| J[Stop merge or deployment]
    H -->|REVIEW| K[Authorized exception review]
    J --> L[Diagnose and remediate]
    K --> M[Approve scoped exception or block]
~~~

| Component | Responsibility | What it does not prove alone |
| --- | --- | --- |
| Event/trigger | Fires on PR/push/schedule/manual | Right tests were selected |
| Risk selector | Chooses lanes by changes/risks | JUnit discovered real classes |
| Runner | Invokes Maven/Gradle/Testcontainers | Reports are complete and match SHA |
| Reporter | Writes XML, logs, results | No missing shards |
| Policy evaluator | Checks results against risk contract | Fixes application bugs |
| Required check | Reports conclusion to branch protection | Replaces human release signoff |
| Human reviewer | Evaluates eligible exceptions | Legalizes arbitrary safety violations |

`mvn verify` exiting 0 is only **one signal**. If `-DskipITs` is set, the build turns green without running integration tests. If a crashed shard loses its report, the aggregator must never evaluate only the surviving XMLs.

### 2.1. What entity is the gate deciding on?

- **PR gate:** PR merge ref / head SHA.
- **Merge queue gate:** merge group SHA potentially combining multiple PRs.
- **Main health gate:** already-merged commit.
- **Deployment gate:** artifact/image digest and target configuration.
- **Release gate:** specific artifact version, migrations, dependencies, and target environment.

Never let reports from SHA A approve an image built from SHA B. Minimum identity: repository, ref, commit SHA, artifact digest where applicable, policy version, and execution environment.

### 2.2. Test outcomes and gate decisions must remain separate

A `FAILED` test remains `FAILED` even if policy grants a temporary exception. Waivers must never rewrite JUnit XML to `PASSED`. The gate decision is an **interpretation of evidence under an approved policy**.

### 2.3. Zero errors does not mean sufficient evidence

If security ITs were skipped by the selector, you have **missing evidence**, not proof of cross-tenant authorization. If the Docker daemon died and zero containers booted, infrastructure supplied zero evidence—never report business correctness.

## 3. Identify risks before setting gate thresholds

Risks can be evaluated by:

- **Impact:** financial loss, data corruption, PII exposure, downtime, compliance.
- **Likelihood:** complexity and trigger conditions.
- **Exposure:** affected tenants, requests, or regions.
- **Detectability/recoverability:** speed of detection, rollback, or compensation.
- **Evidence confidence:** oracle strength, real boundaries, accurate test configs.

Crude formulas like `riskScore = impact × likelihood` aid prioritization yet **cannot replace hard blocking rules for safety violations**. Double-charging, severe overselling, or cross-tenant leaks must `BLOCK` regardless of pass counts or low likelihood scores.

### 3.1. Integration testing risk register

| Risk ID | Risk | Owner | Primary evidence |
| --- | --- | --- | --- |
| R-PAY-001 | Duplicate charge after timeout | Payments | Provider ledger + idempotency |
| R-SEC-001 | Cross-tenant read/write | Security | Protected API + no DB side effects |
| R-ORD-001 | Order commits without outbox | Orders | Atomic both-or-neither transaction |
| R-MSG-001 | Replayed Kafka event duplicates effect | Messaging | Consumer ledger + DB effects |
| R-INV-001 | Oversell during concurrent checkout | Inventory | Stock/reservation invariants |
| R-MIG-001 | Flyway migration corrupts legacy data | Platform | Real PostgreSQL migration |
| R-CACHE-001 | Redis projection fails to converge | Orders | DB version + read API |
| R-JOB-001 | Background job never reaches terminal | Platform | Job state/retry/lease ledger |

IDs and owners are learning examples, not an official project catalog. Risk registers must be stakeholder-approved, versioned, and updated whenever architecture or domains evolve.

### 3.2. Abbreviated policy example

~~~yaml
risks:
  - id: R-PAY-001
    severity: critical
    owner: payments
    invariant: one successful charge per intent
    requiredLogicalTests: [payment-idempotency-it]
    releaseDecisionOnFailure: BLOCK

  - id: R-CACHE-001
    severity: medium
    owner: order-platform
    invariant: read projection converges to committed version
    requiredLogicalTests: [order-projection-it]
    reviewEligible: true
~~~

This illustrates a **policy schema**, not GitHub Actions syntax. Never toggle `reviewEligible=true` reactively after a test fails; rules must be agreed upfront.

### 3.3. Risk belongs to the domain, not test duration

A 20-second `PaymentIdempotencyIT` protects higher risk than 100 ultra-fast unit tests. A heavy Kafka test verifying only logging metadata may suit a non-blocking lane. Prioritize by business invariants and contracts rather than fast vs. slow alone.

## 4. Coverage contract: linking risks, invariants, and oracles

| Risk | Invariant | Logical test | Real boundary | Oracle |
| --- | --- | --- | --- | --- |
| R-PAY-001 | At most one charge per intent | `payment-idempotency-it` | API → HTTP simulator → ledger | `successfulCharges = 1` |
| R-SEC-001 | Zero cross-tenant writes | `order-authorization-it` | Security → Service → DB | `403` + DB unchanged |
| R-ORD-001 | Atomic order/outbox commit | `order-outbox-tx-it` | Spring Tx → PostgreSQL | Both or neither |
| R-MSG-001 | Replay of E produces no duplicate effect | `consumer-replay-it` | Kafka → consumer → DB | Exactly one effect |
| R-INV-001 | Reserved ≤ capacity | `inventory-concurrency-it` | Threads → DB/locks | Quantity constraints |
| R-MIG-001 | Legacy data survives migration | `migration-compat-it` | Flyway → real PostgreSQL | Schema/data assertions |
| R-CACHE-001 | Projection reaches version ≥ V | `projection-convergence-it` | DB → Redis → GET | Version/status match |

Gates need more than executed test counts: they must confirm **required logical test IDs** produced passing evidence. If a class is renamed, retagged, `@Disabled`, or dropped by Failsafe includes, policy must catch the missing risk coverage.

### 4.1. Never confuse mock invocations with business effects

`verify(paymentClient).charge(times(1))` in a unit test does not prove the provider charged once when a response dropped. For critical financial risks, use a stateful HTTP provider simulator tracking charges by idempotency key and reconcile against the DB ledger.

### 4.2. Negative assertions require completion evidence

An HTTP 403 proves nothing if the service wrote to the DB before the security filter denied it—query committed DB state to verify zero unauthorized writes. For unauthorized Kafka events, verify consumer rejection/skip/DLT markers before asserting no effect; "not seen yet" is not "processed safely with zero effect."

### 4.3. Never count one test as coverage for every boundary

Testing order + outbox inside one PostgreSQL transaction does not prove the Kafka consumer ran. Add an explicit oracle at the consumer/business-effect boundary or document the coverage gap. Risk mappings are verification promises, not decorative tables.

### 4.4. Stable logical IDs

~~~java
@Tag("integration")
@Tag("risk_R_PAY_001")
class PaymentIdempotencyIT {
    @Test
    void responseLossDoesNotDoubleCharge() {
        // Trigger once, await provider reconciliation.
        // Assert exactly one committed charge by intent ID.
    }
}
~~~

JUnit `@Tag` filters tests yet does not guarantee runner discovery. Standard XML reports often omit tags; reconcile catalogs against class/method/result and build-time discovery manifests rather than grepping XML for tag text.

## 5. Tiers and gate actions: averages cannot offset critical failures

Example taxonomy:

| Tier | Impact | PR gate | Release gate |
| --- | --- | --- | --- |
| **Critical** | Financial integrity, cross-tenant leaks, data loss | Block on fail/missing | Block per safety policy |
| **High** | Broken migrations, lost events, overselling | Block when required/affected | Block or formal process exception |
| **Medium** | Cache lag past budget, minor report bugs | Block if in required scope; review if eligible | Contextual review |
| **Low** | Diagnostic metadata/formatting | Advisory or block per policy | Track remediation |

Never assume medium/low failures are automatically ignored. When a test is required for a lane, failures normally `BLOCK` unless an explicitly scoped waiver applies.

### 5.1. Never use pass rates to erase fatal errors

~~~text
criticalSafetyFailures > 0 → BLOCK
missingCriticalEvidence > 0 → BLOCK
requiredTestFailures > 0    → BLOCK
approvedNonCriticalGap      → REVIEW / CONDITIONAL
otherwise                   → candidate PASS
~~~

Gate logic is a conjunction (**AND**) of mandatory predicates, not a weighted average letting 99 passing tests excuse one unacceptable risk.

### 5.2. Phase context varies legitimately

A docs-only PR can skip integration tests with a valid reason, while a release candidate must run full scope. A PR changing a Flyway migration triggers relevant DB/HTTP/messaging tests despite a tiny diff size. Risk levels determine minimum evidence and exception eligibility—never altering test outcomes themselves.

### 5.3. Infrastructure unavailability risk

If the PostgreSQL Testcontainer fails to start, ITs cannot verify invariants; the gate must not `PASS`, though triage routes to the platform/runner owner instead of the application team. Classification directs ownership without relaxing evidence requirements.

## 6. Normalizing test outcomes separately from CI job statuses

JUnit, Maven, Gradle, Testcontainers, and CI platforms emit disparate statuses:

| Observation | Internal outcome | Valid PASS evidence? |
| --- | --- | --- |
| Assertion passed via live execution | `PASSED` | Yes, if scope/provenance valid |
| Assertion failed | `FAILED_ASSERTION` | No |
| Test method threw exception | `ERRORED` | No |
| `@Disabled`/assumption skipped | `SKIPPED` | Not a pass |
| Runner discovered zero tests | `NO_TESTS` | No |
| Conditional job skipped | `NOT_EXECUTED` | No, unless approved skip |
| Docker/PostgreSQL startup error | `INFRA_FAILED` | No |
| Job cancelled | `CANCELLED` | No |
| Runner timed out | `TIMED_OUT` | No |
| JUnit XML missing/corrupt | `REPORT_INVALID` | No |
| First attempt failed, rerun passed | `FLAKY_RERUN_PASS` | Conditional; retain first-failure evidence |
| Approved docs-only skip | `SKIPPED_APPROVED` | Can PASS with reason |

These names form an **internal schema**, not native GitHub/GitLab/Jenkins statuses. CI adapters must retain raw sources, normalized statuses, and mapping versions.

### 6.1. Three-layer conclusions

1. **Observed outcome:** what JUnit reported happened in the test.
2. **Evidence sufficiency:** were tests/reports complete, matching SHA, and on valid configs/boundaries?
3. **Gate decision:** does phase/risk policy emit `PASS`/`BLOCK`/`REVIEW_REQUIRED`?

A waiver never turns `FAILED_ASSERTION` into `PASSED`; it changes only the scoped decision while recording residual risk.

### 6.2. Zero tests found never means tests passed

~~~text
Maven exit code = 0
Selected lane = messaging-it
Required logical tests = [consumer-replay-it]
JUnit XML files = 0
~~~

Build exit 0 alone cannot justify `PASS`. Approved docs-only PRs skipping ITs must record `SKIPPED_APPROVED(DOCS_ONLY)` in the selection manifest—completely distinct from `NO_TESTS` caused by broken Failsafe discovery.

### 6.3. Policy skips differ from runtime skips

`NOT_SELECTED(DOCS_ONLY)` is an approved scoping decision. A **selected** test marked `@Disabled` or aborted via JUnit assumptions lacks required risk evidence. Never merge both into `skipped=true`.

## 7. Fail-closed: missing evidence cannot pass

Principle:

> For any mandatory invariant or test, lacking valid evidence that it ran and passed prevents the gate from passing.

Cases:

- Selector cannot determine diff/impact → fall back to broad/full or `FAIL`.
- Runner OOMs before reporting → `BLOCK`; never assume pass from `failures=0`.
- Shard still incomplete → wait with deadline, then `BLOCK` if missing; never aggregate early.
- Critical required test `@Disabled` → `BLOCK` unless covered by explicit authorized policy exception.
- Report ran on a different SHA than the candidate → `BLOCK`.
- Testcontainers startup failed → `INFRA_FAILED`, insufficient evidence.
- Test failed yet CI set `continue-on-error` → evaluator reads raw test outcomes rather than outer job success.
- Non-empty XML missing an expected logical ID → discovery failure.

### 7.1. Missing triggers equal missing evidence

When branch protection requires `integration-gate` yet workflows trigger only on `src/**`, docs-only PRs hang pending. Build an always-on PR gate whose internal selector decides run vs. safe skip with explicit reasons. Rehearse real SCM behavior before enforcing.

### 7.2. Provenance must match the candidate

Minimum fields: repository, ref, candidate commit SHA, artifact digest on deploy, policy version, environment, and report source. Never approve artifact B with SHA A's report. Passing results without provenance constitute insufficient evidence.

### 7.3. Average pass rates never offset critical failures

An overall `pass ≥ 95%` threshold fails to guard payment or security invariants. Evaluate **hard conditions** ahead of aggregate metrics; percentages suit monitoring or pre-defined noncritical thresholds, never rationalizing safety breaches.

## 8. Decision rules for PASS, BLOCK, and REVIEW_REQUIRED

A candidate achieves `PASS` only when all mandatory predicates hold:

~~~text
policyVersionValid
AND candidateShaMatchesReports
AND selectorValid
AND requiredLanesKnown
AND allRequiredJobsCompleted
AND allRequiredShardsHaveReports
AND requiredTestsDiscoveredAndExecuted
AND noUnwaivedRequiredTestFailures
AND noCriticalRiskCoverageGap
AND infraAndTestConfigurationValid
AND allSkipsApprovedByPolicy
AND evidenceAndAuditSatisfyPolicy
~~~

**`REVIEW_REQUIRED` is not `PASS`.** CI/SCM must continue blocking until human approval is recorded; never display a green check simply because "human review is pending."

### 8.1. Precedence logic diagram

~~~mermaid
flowchart TD
    A[Collect results for exact candidate] --> B{Reports complete and correct SHA?}
    B -->|No| X[BLOCK missing evidence]
    B -->|Yes| C{Critical failure or gap?}
    C -->|Yes| X
    C -->|No| D{Other required failure or gap?}
    D -->|Yes| E{Valid eligible waiver?}
    E -->|No| X
    E -->|Yes| R[REVIEW REQUIRED]
    D -->|No| F{Unapproved skip?}
    F -->|Yes| X
    F -->|No| P[PASS]
~~~

| Condition | Decision |
| --- | --- |
| All required pass, reports/provenance complete | `PASS` |
| Critical test failed or missing | `BLOCK` |
| Required high/medium test failed, no waiver | `BLOCK` |
| Eligible waiver present yet unapproved | `REVIEW_REQUIRED` |
| Waiver expired, wrong risk, or wrong SHA | `BLOCK` |
| Shard cancelled or XML malformed | `BLOCK` |
| Approved docs-only skip with zero critical impact | `PASS` with skip reason |
| Selector fell back to broad/full and tests passed | Evaluated as broad/full |
| Unknown impact + broken selector | `BLOCK` |
| Rerun passed after first failure | Governed by flaky policy; first failure preserved |

### 8.2. AND logic, not point scoring

If `criticalFailed=true` alongside `approvedLowRiskWaiver=true`, the decision stays `BLOCK`. Collect the **full list of failure reasons** and enforce precedence `BLOCK > REVIEW_REQUIRED > PASS`. Never let a trailing `decision=PASS` assignment overwrite an earlier `BLOCK`.

### 8.3. Policies must not shift reactively after failure

Risk tiers, thresholds, mandatory test IDs, and exemption rules must be reviewed and versioned. Lowering a risk tier right after a failure to force green breaks gate integrity. Temporary waivers differ fundamentally from long-term policy edits.

## 9. Coverage contracts per integration-test lane

A `db-it` lane is inadequately defined by `mvn verify` alone. Define its contract: real dependencies, logical tests, minimum executions, and required reports:

~~~yaml
lanes:
  db-it:
    expectedLogicalTests:
      - order-outbox-tx-it
      - migration-compat-it
    requiredDependencies: [postgres-testcontainer]
    minExecuted: 2
    requireJUnitXml: true
    allowAllSkipped: false

  messaging-it:
    expectedLogicalTests:
      - consumer-replay-it
    requiredDependencies:
      - postgres-testcontainer
      - kafka-testcontainer
    minExecuted: 1
    requireJUnitXml: true
~~~

`minExecuted` guards only against zero-tests green; it **never replaces exact IDs**. Two unrelated passing tests do not verify `consumer-replay-it`.

### 9.1. Stable logical test catalog

~~~yaml
logicalTests:
  payment-idempotency-it:
    class: com.example.payment.PaymentIdempotencyIT
    riskIds: [R-PAY-001]
    requiredTags: [integration, payment]
    oracle: providerChargeLedger
  order-outbox-tx-it:
    class: com.example.order.OrderOutboxTransactionIT
    riskIds: [R-ORD-001]
    oracle: committedDbRows
~~~

When classes are renamed, update mappings and verify via discovery. Standard JUnit XML may omit tags and risk IDs; reconcile catalogs against classes/methods/results and exact build discovery manifests.

### 9.2. Required sets evolve by phase

- Docs-only PR: approved skip possible with explicit reason.
- PR editing migrations: DB + affected API ITs.
- PR editing Avro schemas: producer/consumer compatibility ITs.
- Merge group: broad/full on the merge candidate.
- `main`/release: full critical catalog plus broader integration suites.
- Manual recovery: scoped subset without replacing release gates.

"Not selected per policy" differs completely from "selected yet skipped."

### 9.3. Coverage confidence depends on boundaries

A class named `PaymentIdempotencyIT` using pure Mockito cannot verify simulated remote charge effects. Coverage contracts must state boundary/oracle expectations and undergo review rather than trusting class names as evidence.

## 10. Integration evidence must be strong enough

| Evidence | Proves | Does not prove |
| --- | --- | --- |
| HTTP 202 | API accepted request | Background worker completed |
| Visible PostgreSQL row | Committed readable state | Redis projection converged |
| Outbox dispatched marker | Relay wrote checkpoint | Consumer business commit |
| Kafka producer ACK | Broker accepted send | Handler updated DB |
| Processed-event ledger | Ledger committed | Remote provider didn't double-charge |
| Provider stub `charges=1` | Simulated remote business effect | Production gateway is infallible |
| Redis version V | Projection reached V when read | Stale events won't overwrite backward later |
| JUnit PASS | Test oracle succeeded | Matching SHA if provenance is absent |

### 10.1. Negative assertions require completion markers

Sending an unauthorized Kafka event and checking `DB count = 0` immediately can pass simply because the listener hasn't polled yet. Await handler rejection/skip/DLT completion markers before asserting zero side effects. Gates cannot fix weak oracles; reviewing test semantics is part of risk coverage.

### 10.2. Wait for async work with bounded polling

~~~java
await("order becomes CONFIRMED")
    .atMost(Duration.ofSeconds(12))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(orderDao.status(orderId, tenantId))
            .isEqualTo(OrderStatus.CONFIRMED));
~~~

Avoid fixed `Thread.sleep(5000)`. Fixtures must `COMMIT` before listeners on other threads query; polling must use fresh transactions/snapshots to read committed state. Stale JPA persistence contexts can keep reading `PENDING` even after the DB updated.

### 10.3. Right dependencies and test profiles

H2 does not mirror PostgreSQL locking or migrations; naive fakes rarely replicate Kafka redelivery semantics. Gates should know container versions, Spring profiles, mock/stub scopes, and sources of truth. Passing against the wrong boundary fails to supply risk evidence.

### 10.4. Late snapshots do not excuse timeouts

If Awaitility times out at 12s while a collector later sees `CONFIRMED` at 12.3s, the test outcome remains `TIMEOUT`. That evidence reveals late completion—examine SLAs or CI load rather than flipping expired timeouts to `PASS`.

## 11. Guarding against no-tests green in Maven, Gradle, and CI

Ways tests vanish:

1. Workflow fails to trigger.
2. Selector chooses an empty scope without reason.
3. Maven/Gradle executes yet discovers 0 tests.
4. JUnit discovers tests yet all are `@Disabled`/skipped by assumptions.
5. Tests fail yet shell pipelines/`continue-on-error` swallow exit codes.
6. XML is lost after crashes or shards report incompletely.

### 11.1. Maven Failsafe conventions

~~~text
*Test.java                -> Maven Surefire unit tests
*IT.java / IT*.java       -> Maven Failsafe integration tests
mvn verify                -> Failsafe integration-test + verify
~~~

Example Failsafe fragment:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-failsafe-plugin</artifactId>
  <version>PINNED_PLUGIN_VERSION</version>
  <executions>
    <execution>
      <goals>
        <goal>integration-test</goal>
        <goal>verify</goal>
      </goals>
    </execution>
  </executions>
  <configuration>
    <includes>
      <include>**/*IT.java</include>
      <include>**/IT*.java</include>
    </includes>
    <failIfNoTests>true</failIfNoTests>
  </configuration>
</plugin>
~~~

This snippet illustrates placement inside `pom.xml` build plugins, not a full POM; pin the real plugin version and project includes/filters. With Failsafe, invoke `mvn verify`, not just `mvn integration-test`, because `verify` enforces the result/failure lifecycle.

### 11.2. Gradle and caching

Gradle's `integrationTest` task can return `NO-SOURCE` or `UP-TO-DATE`. CI gates must distinguish live test runs, policy-approved cache reuse, and missing tests. Require JUnit XMLs with expected counts, class IDs, and source/build provenance; `./gradlew check` exiting 0 does not guarantee integration assertions executed.

### 11.3. Exact required IDs and counters

~~~text
requiredLogicalTests=6
discoveredMappedTests=5
executedMappedTests=5
failed=0
missing=[consumer-replay-it]
decision=BLOCK/MISSING_REQUIRED_COVERAGE
~~~

Gates must validate both counts and exact identities, skipped counts, and quarantine catalogs. A hundred unrelated passing tests cannot cover one missing critical ID.

### 11.4. Shell pipelines can mask Maven exit codes

~~~bash
./mvnw -B -ntp verify | tee build.log
~~~

Without Bash `pipefail`, pipeline exit codes reflect `tee` succeeding. Enable `set -euo pipefail` where appropriate, and configure gates to read raw test outcomes rather than outer job exit codes alone. Never wrap required integration suites with `|| true` and report `SUCCESS`.

## 12. Flakes, reruns, and quarantines: preserve the initial failure

Flaky tests alternate pass/fail on identical source/config due to races, Testcontainers readiness, shared fixtures, transaction scoping, clocks, or runner contention. Many flakes represent real production concurrency bugs rather than mere test noise.

### 12.1. Rerun to diagnose, never "retry until green"

~~~text
attempt1=FAILED_ASSERTION
attempt2=PASSED
normalizedOutcome=FLAKY_RERUN_PASS
firstFailureEvidence=RETAINED
decision=according_to_risk_policy
~~~

For critical safety tests, passing reruns typically do not clear critical risks. Where policy permits noncritical rerun passes, enforce strict retry caps, owners, and auditing—never unlimited reruns.

### 12.2. Quarantine is expiring technical debt

A test may temporarily leave the required PR gate only with:

- Owner, issue, and root-cause hypothesis.
- Expiration/review date.
- Risk tier and replacement coverage where needed.
- Suite where it keeps running (nightly/quarantine).
- Manifest entry `QUARANTINED(testId,owner,until)`.
- Age/count monitoring and escalation on expiry.

Never `@Disabled` a critical test solely to turn the gate green without approved replacement coverage.

### 12.3. Reruns require matched conditions to compare

If a rerun uses a different PostgreSQL/Kafka image, environment, or random seed, outcomes are non-comparable for flakiness. Keep SHA, dependency/container versions, profile, data seeds, and resource isolation consistent in evidence.

### 12.4. Longer deadlines do not cure lost events

When a Kafka listener with `auto.offset.reset=latest` isn't assigned before an event fires, raising Awaitility from 10s → 60s never makes the event appear. When fixtures remain uncommitted, workers still cannot see rows. Fix readiness and transactions rather than stretching waits to mask bugs.

## 13. Infrastructure failures: different triage, protective gate stays intact

Failure classes:

| Failure class | Example | Typical owner | Gate rule |
| --- | --- | --- | --- |
| `ASSERTION_FAILED` | Wrong DB business state | Feature team | `BLOCK` if required |
| `DISCOVERY_FAILED` | Failsafe 0 tests | Build/QA | `BLOCK` |
| `SELECTOR_FAILED` | Unable to compute changed paths | CI/Platform | Broad fallback or `BLOCK` |
| `INFRA_FAILED` | Docker unavailable, Kafka unready | CI/Platform | Never `PASS` |
| `CONFIG_FAILED` | Wrong Spring test profile/DB URL | Platform/Service | `BLOCK` |
| `REPORT_INVALID` | XML missing or malformed | CI/Reporting | `BLOCK` per required report |
| `TEST_TIMEOUT` | Awaitility exceeded deadline | Service/Infrastructure | `BLOCK` and diagnose |
| `CANCELLED` | Superseded/user-cancelled run | CI owner | Never `PASS` |
| `QUARANTINE_GAP` | Quarantined test lacking waiver | Risk owner | `BLOCK` |
| `SKIP_APPROVED` | Docs-only PR needing no IT | Policy owner | May `PASS` with reason |

Classifying failures **routes fixes to the right owners and root causes** without letting infra errors turn into `PASS`. When CI Docker dies, it proves nothing about API → DB → Kafka; gates must block promotion or neutralize merge checks for lack of evidence.

### 13.1. Do not turn every timeout into an application bug

If Testcontainers Kafka takes 45 seconds to boot leaving listeners unready, that points to setup. Once workers start, commands commit, and terminal outcomes miss deadlines, suspect liveness regressions. Log checkpoints separating container readiness, transaction commits, broker ACKs, consumer processing, and API projections.

### 13.2. Layered budgets

~~~text
Runner/container startup budget:         separate
Spring context and migrations readiness: separate
Required test execution deadline:        bounded
Per HTTP/JDBC read:                      smaller bounded timeout
Evidence collection after failure:       bounded best effort
CI job outer timeout:                    final guard
~~~

If JUnit `@Timeout(5s)` wraps Awaitility `atMost(15s)`, JUnit cuts off the test before Awaitility logs its last observation. Order timeouts deliberately for diagnostics and cleanup rather than stacking arbitrary competing limits.

### 13.3. Conditional infrastructure retries

Transient registry outages can trigger one bounded setup retry. Yet if container startup fails on a commit and passes on retry, keep initial failure evidence and classify `INFRA_INTERMITTENT`. Never retry SQL migration errors 10 times—they may be deterministic regressions.

### 13.4. Cancelled CI runs must never pass

When concurrency policies cancel a required job upon a new PR push, the old SHA must not report `PASS`; the new SHA needs full required checks. Aggregators must never backfill missing results using a "latest green report" from a different SHA.

## 14. Every gate needs policy versions, input provenance, and explainable outputs

Decision artifacts should explain **why**, not just true/false:

~~~json
{
  "schemaVersion": 1,
  "policyVersion": "it-gate-v4",
  "candidateSha": "abc123",
  "stage": "pull-request",
  "selectedRiskIds": ["R-PAY-001", "R-ORD-001"],
  "requiredTestIds": [
    "payment-idempotency-it",
    "order-outbox-tx-it"
  ],
  "decision": "BLOCK",
  "reasons": [
    {"code": "CRITICAL_TEST_FAILED", "riskId": "R-PAY-001"}
  ],
  "evidence": {
    "expectedShards": 2,
    "receivedShards": 2,
    "executedTestCases": 42,
    "failedTestCases": 1
  }
}
~~~

A thorough output includes:

- Input commit SHA, ref/target, and artifact digest on promotion.
- Policy version/hash, selector version, and change reason codes.
- Expected lanes, shards, and required logical test IDs.
- Actual executed/skipped/failed/errored counts plus job statuses.
- Uncovered risks and severities.
- Applied waiver IDs (if any), owners, expirations, and scopes.
- Decision, reasons, and next actions.
- Links/artifact IDs for JUnit XML and sanitized diagnostics.

### 14.1. Exclude secrets from decision artifacts

Never write raw JWTs, DB passwords, payment cards, Kafka payloads, or signed object URLs. Identify risks using safe IDs/codes and enforce artifact retention and download controls.

### 14.2. Policy-as-code must be reviewable

Version risk registers, thresholds, mappings, and exemption rules in source control. Lowering severities or dropping required tests demands domain/security owner review. If policy lives in the same repo as PRs, enforce governance (e.g., protected policy edits or trusted evaluation configs) so PR authors cannot delete guards in the same PR.

### 14.3. Timestamps must reflect exact moments

Log test run time, report collection time, policy evaluation time, and waiver expiration. Never evaluate waiver expirations against timezone-naive `LocalDateTime`; use UTC instants or offset-aware timestamps. Use monotonic time for elapsed timeouts and UTC wall clocks for auditing.

### 14.4. Never fill missing fields with optimistic defaults

If a job omits `candidateSha`, never assume it matches the current SHA. If XML is missing, never substitute `failed=0` and pass. Input validation failures must yield `BLOCK(INPUT_INVALID)` or safe fallback prior to evaluation.

## 15. Result schema between runners and the gate aggregator

Each lane/shard emits a **result envelope**:

~~~json
{
  "schemaVersion": 1,
  "lane": "messaging-it",
  "shardId": "msg-1",
  "candidateSha": "abc123",
  "jobResult": "success",
  "testEngine": "JUnit-Jupiter",
  "reports": {
    "present": true,
    "valid": true,
    "tests": 12,
    "failures": 0,
    "errors": 0,
    "skipped": 0
  },
  "logicalTestResults": [
    {
      "id": "consumer-replay-it",
      "outcome": "PASSED"
    }
  ]
}
~~~

Result envelopes are trustworthy only when produced by trusted runners and cross-checked against raw XML and build exit codes. Never trust a `PASSED` JSON manifest written by arbitrary PR code without verifying underlying test outputs. Generate envelopes in low-privilege trusted post-processing steps over immutable CI artifacts.

### 15.1. Expected shards require an independent manifest

~~~text
selector:
  expectedShards = [db-0, http-1, msg-2]
execution:
  receivedShards = [db-0, http-1]

missing = [msg-2]
decision = BLOCK / MISSING_SHARD
~~~

An aggregator scanning only present files might report `PASS` even though `msg-2` died before reporting.

### 15.2. Watch out for double-counted test counts

Maven Surefire/Failsafe, multi-module JUnit XML, retry reports, and shards can record duplicate class/testcase names. Parsers must tag `lane`/`module`/`shard`/`attempt` and apply explicit deduplication policies when summing "actual executions." Never sum raw XML counts as unique risk coverage when tests run multiple times.

### 15.3. Retry attempts and final outcomes

Suppose a critical test fails attempt 1 and passes attempt 2. Summaries must not preserve only "latest pass." Envelopes must record attempt histories, first-failure references, or `FLAKY_RERUN_PASS` so policy decides whether to block or require review.

### 15.4. Reject `jobResult=success` when XML fails

When workflows set `continue-on-error` or `|| true`, outer job success contradicts XML failures. Aggregators should `BLOCK` with `CONTRADICTORY_RESULT` or raw test failures while flagging the misleading job status. Conversely, passing XML paired with a crashed cleanup job still indicates a failure worth preserving.

## 16. Deterministic, precedence-ordered policy evaluator

Policy evaluation can be modeled as a pure function:

~~~text
evaluate(policy, candidate, selection, expectedJobs, actualJobs,
         reports, waivers) -> GateDecision
~~~

Algorithm:

~~~text
1. Validate policy version and candidate provenance.
2. Validate selector output, risk IDs, required logical tests.
3. Validate all expected jobs/shards completed on candidate SHA.
4. Parse reports; verify actual test discovery/execution/skip/errors.
5. Build coverage map riskId -> verified passing test evidence.
6. Mark failures/gaps; classify severity and origin.
7. Reject missing critical evidence and any unwaived required failures.
8. Validate eligible noncritical waivers (scope, approver, expiry).
9. Decide BLOCK / REVIEW_REQUIRED / PASS.
10. Emit decision with all reasons and source artifact references.
~~~

### 16.1. Never return PASS prematurely

Anti-pattern:

~~~text
if testsFailed == 0:
    return PASS
~~~

It misses absent required risk tests, 0-test runs, cancelled jobs, and mismatched SHAs.

### 16.2. Check completeness before severity

You cannot rank risk severity on a shard lacking reports. Missing reports independently trigger `BLOCK` with their own code, even when remaining shards show zero critical failures.

### 16.3. Never trade critical risks against low-tier waivers

Waivers must bind `riskId`, `testId`, `stage`, `candidateScope`, `expiry`, and `approval`. A cache-metadata waiver never covers payment safety. When policy sets `criticalCannotWaive=true`, any critical waiver request is invalid.

### 16.4. Decisions should surface all failure reasons

If one shard is missing and two tests failed, report all three to save debugging cycles while enforcing `BLOCK` precedence. Reasons need stable error codes (`MISSING_SHARD`, `CRITICAL_FAILED`, `REQUIRED_SKIPPED`, ...) and safe entity references.

## 17. Simple policy reducer example: testable and fail-closed

The Python snippet below illustrates the **pure decision reducer**, not a complete production CI tool. It consumes structures already verified by a *trusted adapter* from JUnit XML, CI job APIs, and selection manifests—never arbitrary JSON written directly by PR code.

~~~python
from dataclasses import dataclass
from typing import Mapping, Sequence

@dataclass(frozen=True)
class Decision:
    status: str
    reasons: tuple[str, ...]

def evaluate(
    candidate_sha: str,
    selected: Mapping,
    expected_jobs: Sequence[str],
    reports: Mapping[str, Mapping],
    required_tests: Sequence[str],
    critical_tests: Sequence[str],
) -> Decision:
    reasons = []

    if not candidate_sha:
        reasons.append("CANDIDATE_SHA_MISSING")
    if selected.get("candidateSha") != candidate_sha:
        reasons.append("SELECTOR_SHA_MISMATCH")
    if selected.get("valid") is not True:
        reasons.append("SELECTOR_INVALID")

    if not expected_jobs:
        if selected.get("skipReason") != "DOCS_ONLY_APPROVED":
            reasons.append("NO_EXPECTED_JOBS_WITHOUT_APPROVED_SKIP")

    # Trust is established before this reducer: reports come from
    # completed CI jobs + validated XML, not arbitrary PR input.
    for job in expected_jobs:
        report = reports.get(job)
        if report is None:
            reasons.append("MISSING_JOB:" + job)
            continue
        if report.get("candidateSha") != candidate_sha:
            reasons.append("JOB_SHA_MISMATCH:" + job)
        if report.get("jobResult") != "success":
            reasons.append("JOB_NOT_SUCCESS:" + job)
        if report.get("xmlValid") is not True:
            reasons.append("REPORT_INVALID:" + job)
        if report.get("executed", 0) <= 0:
            reasons.append("ZERO_EXECUTION:" + job)
        if report.get("failures", 0) > 0:
            reasons.append("TEST_FAILURE:" + job)
        if report.get("errors", 0) > 0:
            reasons.append("TEST_ERROR:" + job)

    # Only completed expected jobs with valid candidate/report evidence.
    outcomes = {}
    for job in expected_jobs:
        report = reports.get(job)
        if report is None or report.get("jobResult") != "success":
            continue
        if report.get("candidateSha") != candidate_sha:
            continue
        if report.get("xmlValid") is not True:
            continue
        for item in report.get("logicalResults", []):
            test_id = item.get("id")
            state = item.get("outcome")
            outcomes.setdefault(test_id, []).append(state)

    for test_id in required_tests:
        states = outcomes.get(test_id, [])
        if not states:
            reasons.append("REQUIRED_TEST_MISSING:" + test_id)
        elif not all(state == "PASSED" for state in states):
            reasons.append("REQUIRED_TEST_NOT_PASSED:" + test_id)

    for test_id in critical_tests:
        states = outcomes.get(test_id, [])
        if not states or any(state != "PASSED" for state in states):
            reasons.append("CRITICAL_EVIDENCE_MISSING:" + test_id)

    return Decision(
        "BLOCK" if reasons else "PASS",
        tuple(sorted(set(reasons))),
    )
~~~

This reducer is **intentionally strict**: it does not implement waivers, human reviews, multi-attempt selection, distinguishing policy-approved skips from accidental skips, or verifying `logicalResults` against XML directly. Production adapters and downstream stages must enforce those explicitly. The pedagogical takeaway is **passing only when every mandatory condition holds concrete evidence**, with zero "unknown error passes by default" fallbacks.

### 17.1. Hardening reducer inputs

Production implementations must validate:

- `selected.valid` and signed/trusted provenance where applicable.
- `expected_jobs` derived independently from policy so jobs cannot emit shrunken expectations.
- Absence of duplicate/conflicting result envelopes per shard/attempt.
- Schema-valid JUnit XML parsing with verified logical-ID mappings.
- Per-shard report bindings to the exact candidate and build stage.
- `report.xmlValid` computed by trusted tooling rather than PR code.
- Deadlines and CI job statuses cross-checked via provider APIs.
- `required_tests`/`critical_tests` loaded from an approved policy version.

### 17.2. Testing the decision function against a case matrix

| Case | Modified input | Expected |
| --- | --- | --- |
| Happy path | All jobs/reports/tests pass | `PASS` |
| Empty expected jobs | No approved skip | `BLOCK` |
| One missing shard | Job report absent | `BLOCK` |
| One malformed XML | `xmlValid=false` | `BLOCK` |
| Wrong SHA | One report has old SHA | `BLOCK` |
| Required disabled test | Outcome `SKIPPED` | `BLOCK` |
| Critical test fail | Outcome `FAILED` | `BLOCK` |
| CI job cancelled | `jobResult=cancelled` | `BLOCK` |
| Maven exited 0 yet XML failed | `failures=1` | `BLOCK` |
| Renamed test ID absent from catalog | Missing logical ID | `BLOCK` |
| Docs-only approved skip | No required tests, approved selection | `PASS` per policy |
| Noncritical waiver requested | Unapproved | `REVIEW_REQUIRED` in full version |

As an extension exercise, add `GatePolicy` and `Waiver` models to the reducer while ensuring critical risks remain unwaivable and waivers never hide missing reports or mismatched SHAs.

## 18. Reading JUnit XML: test count differs from verified tests

Tools commonly emit `TEST-*.xml` files in JUnit format:

~~~xml
<testsuite name="OrderConsumerIT"
           tests="3" failures="1" errors="0" skipped="1">
  <testcase classname="OrderConsumerIT"
            name="commitsOnceAfterReplay">
  </testcase>
  <testcase classname="OrderConsumerIT"
            name="rejectsForbiddenTenant">
    <failure message="Unexpected DB row"/>
  </testcase>
  <testcase classname="OrderConsumerIT"
            name="handlesExpiredToken">
    <skipped message="Disabled temporarily"/>
  </testcase>
</testsuite>
~~~

When evaluating gates:

- Only testcases free of `<failure>`, `<error>`, and `<skipped>` inside valid suites count as `PASS`.
- `<failure>` denotes assertion failures; `<error>` denotes execution errors; `<skipped>` denotes missing pass evidence.
- Read `classname`, `name`, and module/lane/shard to map logical IDs.
- Runners may emit `<testsuites>` roots, nested suites, or extra metadata; parsers must handle your real reporter format.
- Duplicate testcases from retries or shards cannot be summed into unique coverage.
- JVM crashes produce malformed/truncated XML; parse errors must fail the parser and `BLOCK` per reporting rules.

### 18.1. XML counts are not quality contracts

`tests=100 failures=0` fails to prove the required security test ran if it was excluded by pattern or disabled. Rely on logical test catalogs and expected test manifests.

### 18.2. Never parse XML with grep alone

`grep '<failure>'` misses self-closing tags, namespaces, CDATA, encodings, and malformed XML. Use a real XML parser, enforce file size/count limits, validate CI artifact inputs and schema assumptions, and disable external entities/network resolution (XXE) on reporter XML too.

### 18.3. Check job status ahead of XML

If a CI step cancelled prior to tests, absent XML means `NOT_EXECUTED`/`REPORT_MISSING`, not 0 failures. If test XML passes while container cleanup crashes, job failure remains an issue needing triage and potentially `BLOCK`. If XML contains failures while `continue-on-error` marked the outer job green, gates must never ignore raw XML failures.

### 18.4. Verify smoke risks using runtime metadata

JUnit 5 tags are not always exported into Failsafe XML. To reconcile logical IDs, emit a trusted discovery/listener/plugin test manifest or maintain a versioned mapping verified against real classes/methods. Never assume a test passed just because its class sits in a static table.

## 19. CI required gate: structuring a job that always emits a decision

Illustrative GitHub Actions pipeline placing the quality gate at the end over upstream job results:

~~~yaml
name: integration-quality-gate

on:
  pull_request:
  merge_group:
    types: [checks_requested]
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  selection:
    runs-on: ubuntu-latest
    outputs:
      scope: ${{ steps.select.outputs.scope }}
    steps:
      - uses: actions/checkout@v4
      - id: select
        run: ./ci/select-integration-risk-scope.sh

  integration:
    needs: selection
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - name: Run selected IT
        run: ./mvnw -B -ntp verify -Pci-integration
      - name: Preserve XML and safe evidence
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: integration-${{ github.run_id }}
          path: |
            **/target/failsafe-reports/TEST-*.xml
            **/target/it-evidence/**
          if-no-files-found: warn

  integration-gate:
    if: ${{ always() }}
    needs: [selection, integration]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Download test evidence
        uses: actions/download-artifact@v4
        with:
          pattern: integration-*
          path: gate-input
          merge-multiple: true
      - name: Evaluate risk policy
        shell: bash
        env:
          SELECT_RESULT: ${{ needs.selection.result }}
          IT_RESULT: ${{ needs.integration.result }}
          CANDIDATE_SHA: ${{ github.sha }}
        run: |
          set -euo pipefail
          ./ci/evaluate-integration-gate.sh
~~~

**This is an illustrative layout**, not runnable without implementing scripts, policies, XML parsers, and artifact validation. `ci/evaluate-integration-gate.sh` must evaluate `needs.*.result`, missing reports, wrong SHAs, selected logical tests, and real runner exit codes. Missing artifacts during `actions/download-artifact` constitute missing evidence—never silence them with ignore-error flags. Because `if: always()` cannot guarantee execution if the entire workflow cancels or the runner dies, branch protection must still enforce a **completed successful required check on the exact candidate**.

### 19.1. Gates never override upstream errors silently

`needs.integration.result=success` alone is insufficient if test steps set `continue-on-error` or reports vanished. `result=skipped` never implies `PASS` without an approved skip reason from selector and policy. Read the selection job's state rather than guessing from file counts.

### 19.2. Consistent candidate SHA across every job

All jobs must check out the exact merge ref/commit SHA rather than each pulling a shifting `main` head. For releases, bind test evidence to the deployed image digest/artifact. Missing provenance triggers `BLOCK`.

### 19.3. Gate job names are SCM contracts

When branch protection/rulesets require `integration-gate`, renaming jobs or extracting reusable workflows breaks the mapping and leaves the old check missing. Rehearse on docs-only PRs, failing PRs, and `merge_group` refs prior to rollout.

### 19.4. Report uploads must preserve evidence

`if: always()` retains XML on test failures, yet OOMs or cancellations can prevent uploads. Missing reports trigger `BLOCK`—never print `failed=0` when XML is absent.

## 20. Matrices, sharding, and aggregated quality gates

With multiple modules and 1,000 integration tests, teams shard work:

~~~text
Selected required work:
  shard-db-0: PostgreSQL/Flyway
  shard-api-1: HTTP/Auth
  shard-msg-2: Kafka/outbox
  shard-cache-3: Redis/read model

Expected shards = 4
Reports received = [db-0, api-1, cache-3]
Missing = msg-2
Decision = BLOCK (MISSING_SHARD)
~~~

Never report "3/3 shards passed" when the plan expected 4. Gates pull the **expected set** from policy/selector, never from whatever files happened to upload.

### 20.1. Partition manifests must be complete

~~~text
selectedClasses = discover_required_classes(risk_catalog)
partition selectedClasses deterministically into N shards
assert union(shardClasses) == selectedClasses
assert no class omitted
assert no unintended duplicate class
~~~

For dynamic or parameterized tests, partitioning granularity may be finer than classes; use stable test IDs or unique invocations per contract. One class may mix critical and noncritical tests, requiring method-level or logical-ID mappings.

### 20.2. When a shard is cancelled

A `CANCELLED` shard never means "zero failures." When a new PR commit cancels an older SHA's run, that is normal—provided the new SHA completes the full gate. Never reuse artifacts from a cancelled old run to patch missing tests on a new SHA.

### 20.3. Prevent races in shared test infrastructure

If shards share Kafka topics/groups, RabbitMQ queues, Redis keys, or PostgreSQL schemas, one job can consume another job's events. Enforce resource ownership by `testRunId`/`tenantId`/topic/`groupId`, isolate containers per run where feasible, and clean up after workers settle. Gates should surface contamination diagnostics alongside failures.

### 20.4. More parallelism does not guarantee faster runs

An 8 GB RAM runner cannot support 8 shards each booting Kafka + PostgreSQL + Redis stacks. Contention makes suites both slow and flaky. Measure CPU, memory, disk, p95 container startup, DB pools, and queue times before tuning shard counts.

### 20.5. Missing XML from a selected module

If `api` and `db` report cleanly while `msg` produces malformed XML, fail with `REPORT_INVALID(msg)`. If `msg` succeeds yet XML shows `executed=0`, fail with `NO_TESTS(msg)`. Distinct codes pinpoint distinct fixes.

## 21. PRs, merge queues, and main: differing gate scopes

Illustrative matrix:

| Event/phase | Selection | Critical requirement | Gate outcome |
| --- | --- | --- | --- |
| PR docs-only | Explicit approved skip | Zero critical code changed | `PASS` with reason |
| PR `order-service` change | Baseline + impacted | Order tx, auth, relevant messaging | `BLOCK` on failure/gap |
| PR `payment-client` change | Payment/idempotency + baseline | No double-charge | `BLOCK` on failure/gap |
| PR Flyway migration | DB/migration + affected flows | Data preservation/transactions | `BLOCK` on failure/gap |
| Merge group | Broad/full on merged candidate | Cross-PR interactions | `BLOCK` on any required regression |
| Push `main` | Full/broad integration | Production-like configuration | Alert, hold release if failed |
| Release candidate | Full + compatibility + risk signoff | All critical invariants + provenance | `BLOCK` unless approved eligible exceptions |
| Manual investigation | Validated selected scope | Never replaces required gates | Separate status report |

### 21.1. PR heads differ from merge candidates

Individual PRs can pass on separate SHAs yet conflict upon merging—duplicate migrations, colliding Spring beans, or Kafka schema mismatches. With merge queues, subscribe to `merge_group` and bind checks to the merge-group SHA. Passing checks on PR heads do not replace merge-group checks.

### 21.2. Change selectors must respect shared modules

Editing `common-security` impacts downstream order, payment, and report services. Compute **reverse dependencies**, not just directories holding edited files. When impact is unclear, run broad/full or fail the selector—never return an empty lane.

### 21.3. Red main post-merge requires operational policy

Once code lands on `main`, gates cannot "un-merge" automatically. Define owner triage, alerts, release/promotion holds, and revert policies. Letting XML pile up unreviewed leaves `main` red for days and erodes trust in testing.

### 21.4. Do not push critical regressions to nightly just to speed up PRs

A broken payment idempotency change could merge and deploy long before nightly runs. Keep fast safety variants on PRs/merge queues or enforce strong pre-release protection rather than relying on post-merge schedules.

### 21.5. Branch protection required checks must always emit results

Path filters skipping workflows on docs-only PRs leave required checks pending. Always-on selectors/gates with explicit skip reasons avoid this cleanly. Rehearse job/reusable-workflow renames before enforcing rulesets.

## 22. Release quality gates: artifacts, schemas, and configs belong to the candidate

When promoting a container image, decisions depend on more than commit SHA:

- Exact tested artifact digest/version.
- Flyway/Liquibase migrations matching target schema/data baselines.
- Kafka/Avro/Protobuf producer-consumer compatibility.
- Spring profiles and environment-specific configs.
- Supported database/broker/Redis versions.
- Verified external service stub/sandbox contracts.
- Rollback/compensation readiness if deployment fails.
- Passing critical risk catalog at that exact build.
- Release approvals and exception policies.

A passing PR gate over local Testcontainers does not certify release if production deploys vastly different auth or messaging topologies. Run scoped rehearsal/contract checks in safe staging/sandbox setups with synthetic test data and least privilege.

### 22.1. Artifact provenance

~~~text
commitSha = abc123
buildId = ci-485
containerDigest = sha256:...
migrationVersion = V42
policyVersion = it-gate-v4
integrationEvidenceRun = it-485
targetEnvironment = staging
~~~

Bind reports to the immutable image digest rather than mutable branch names. If deployment rebuilds an image after testing with updated dependencies, provenance checks must `BLOCK` until re-verified.

### 22.2. Risk-aligned compatibility matrices

Projects might test:

| Axis | Example values | Protects |
| --- | --- | --- |
| PostgreSQL | 15, 16 | SQL syntax/migrations |
| Kafka | Active broker versions | Serializer/consumer behavior |
| JDK | 21 | Bytecode/runtime/Spring compatibility |
| Redis | Supported versions | Commands/TTL semantics |
| Deployment config | Staging-like profile | Auth endpoints/network/secrets |

Avoid running full cross-products on every PR when cost is prohibitive; select minimums by risk, expand nightly/weekly, and enforce required support matrices at release. Document any gaps explicitly rather than assuming pass.

### 22.3. Release waivers are stricter than PR advisories

A medium informational gap may receive temporary approval given fallbacks, monitoring, rollback plans, and owners. Conversely, policy may forbid overriding a critical payment double-charge failure. **Never let the person pushing a release self-approve high-risk exceptions.**

## 23. Waivers, exceptions, and authorized human approvals

A valid waiver specifies:

~~~yaml
id: WAIVER-2026-018
riskId: R-CACHE-001
logicalTestId: order-projection-it
stage: pull-request
scope:
  repository: order-service
  allowedCommitRange: approved-change-range
owner: order-platform
approver: independent-risk-owner
reason: transient cache lag; fallback API available
mitigations:
  - feature-flag-off-in-prod
  - staging-read-after-write-monitor
expiresAtUtc: "2026-12-20T00:00:00Z"
maxDurationDays: 8
~~~

Values are illustrative. `allowedCommitRange` must use an evaluator-verifiable rule rather than an unparsed free-form string. Bind waivers to policy versions and log them in audit trails.

### 23.1. Validate waivers in strict order

1. Waiver resides in a trusted repo/store; ID is authentic.
2. Risk/test ID matches the failure.
3. Tier is eligible for waivers.
4. Stage, ref, SHA, artifact, and environment match scope.
5. Current UTC time is strictly before expiry.
6. Approver holds independent authority per policy.
7. Mitigations remain active.
8. Waiver has not been revoked or exceeded usage caps.
9. Decision logs residual risk and a revalidation plan.

If any check fails, the waiver is invalid. Never issue wildcard waivers covering "all integration failures" or missing reports/infrastructure.

### 23.2. Never waive bugs just to merge faster

Lowering severities post-failure without governance breaks controls. Gates must display active waivers publicly (reason, owner, expiry, risk) and auto-`BLOCK` or require re-review upon expiration. Never treat `@Disabled` in code as an approval mechanism.

### 23.3. `REVIEW_REQUIRED` is not green

A job concluding `REVIEW_REQUIRED` yet exiting 0 so branch protection merges before approval is a policy bug. Use protected environment approvals or a post-approval decision job so merges stay blocked until signoff. Once approved, record `PASS_WITH_APPROVED_EXCEPTION` referencing the waiver—never "all tests passed."

### 23.4. Emergency overrides require a separate break-glass protocol

During emergencies, organizations may maintain break-glass release paths requiring authorized signoff, incident tickets, tight scopes, timeboxes, monitoring/rollback plans, and audits—while still barring certain compliance/safety overrides. Never bypass critical safety tests for routine urgency.

## 24. Diagnostic evidence when gates BLOCK

An actionable gate failure report:

~~~text
decision=BLOCK
reason=CRITICAL_TEST_FAILED
risk=R-PAY-001
test=PaymentIdempotencyIT.responseLostDoesNotDoubleCharge
candidateSha=abc123
expected=successfulCharges 1
observed=successfulCharges 2
tenantId=T paymentIntent=P
providerStubAttempts=2
localLedgerEntries=1
artifact=it-evidence/payment-idempotency.json
~~~

This conveys far more value than `210 tests, 1 failed`. It links the failure straight to the **risk/invariant** and authoritative ledger evidence showing remote vs. local inconsistency.

### 24.1. Snapshot targeted state instead of dumping everything

On integration failure, prioritize:

- Latest committed PostgreSQL rows by test IDs.
- Outbox event/consumer processed ledgers and retry codes.
- Stateful payment HTTP stub journal counts and outcomes.
- Read-only Kafka topic/group/partition/offset metadata.
- Redis projection statuses, versions, and TTLs for test-owned keys.
- Sanitized JUnit XML failures and stack traces.
- Spring TestContext/Testcontainers readiness and bounded log tails.

Never run `SELECT *` on entire tables, steal messages via RabbitMQ `basicGet`, join a Kafka consumer group as an interfering observer, or POST real payments to "debug." Collectors must be read-only, bounded, redacted, and invoked **before fixture cleanup**.

### 24.2. Never let collector errors hide the original failure

If a Redis probe times out while gathering diagnostics, keep the original `ConditionTimeoutException`/assertion failure and append `redis=UNAVAILABLE`. Log diagnostic errors as suppressed metadata without discarding the primary stack trace.

### 24.3. Missing evidence still pinpoints ownership

If Docker failed to start, PostgreSQL rows cannot be queried; report `INFRA_FAILED(DOCKER_UNAVAILABLE)` alongside runner/container logs without fabricating DB state. The gate still `BLOCK`s for missing required evidence, while routing triage to platform owners rather than sending feature teams hunting SQL bugs.

### 24.4. Describe causal checkpoints honestly

`Kafka producer ACK` is not consumer commit; `outbox.dispatched_at` is not business completion; Redis `PTTL=-2` means key absent, not connection timeout. Gates and reporters should use exact milestone names to prevent misdiagnosis.

## 25. Security of policies, runners, and artifacts

Because quality gates guard releases, they require a dedicated threat model.

### 25.1. PR code must not self-approve quality gates

Contributors edit build scripts, tests, and code run on runners. If the same job holds repo write rights, deploy permissions, production secrets, and gate outputs, trust boundaries collapse. Separate:

- Untrusted PR test execution using read-only tokens and test-only credentials.
- Trusted policy evaluation over protected configs.
- Human approvals/permissions governing risk policy edits.
- Release promotion verified strictly from attested/verified artifact digests.

Exercise extreme care with GitHub Actions `pull_request_target`: it runs with elevated base-repo privileges; never check out and execute untrusted PR code alongside secrets or write scopes.

### 25.2. Never touch production data from tests

Integration Testcontainers configs must strictly bind test datasource URLs and profiles. Enforce fail-fast guards on external host allowlists/test-owned DBs and deny-by-default network egress where feasible. A misconfigured YAML pointing tests at production is a severe incident, not just a CI glitch.

### 25.3. Limit data in reports

JUnit XML, logs, and JSON evidence can expose raw HTTP bodies, JWTs, JDBC URLs, Redis values, and Kafka payloads. Enforce allowlists, synthetic fixture IDs, redaction, row/byte limits, and retention windows. A passing gate leaking PII in artifacts is still a security incident.

### 25.4. Trusted evidence requires integrity

A malicious PR could edit a script to emit a fake `testsPassed=100` JSON file. Gates must ingest JUnit XML from trusted runners and CI job metadata, cross-checked against policy/selection manifests loaded from trusted sources. Decision artifacts need provenance and access controls—never allow untrusted PRs to downgrade severities inside the same unreviewed run.

### 25.5. Powerful Docker daemon privileges

Testcontainers often needs a Docker socket/daemon, which grants high host privilege on self-hosted runners. Never grant privileged Docker access to untrusted forks without sandboxing and threat mitigation. Test isolation spans both test data **and** runner security.

## 26. Measuring gate reliability, not just CI duration

A strict-looking gate can still leak defects if selectors miss tests, oracles are weak, or reports disappear. Track:

| Metric | Measurement | Watch out for |
| --- | --- | --- |
| Critical risk coverage | Critical invariants with valid pass evidence | Never replaces oracle reviews |
| Evidence completeness | Required IDs with valid outcomes / total required | Skips do not count as passes |
| False PASS incidents | Regressions slipping past due to selector/report bugs | Extremely dangerous for safety |
| False BLOCK incidents | Gate blocks caused by infra/flake/report bugs | Fix root cause; don't disable gates |
| Selection miss rate | Bugs caught by full suite yet skipped on PRs | Compare matching SHAs/envs |
| First-failure flaky rate | Failed attempt 1, passed rerun | Retain first-failure evidence |
| Infra-failure rate | Docker/broker/runner/setup errors | Separate from app regressions |
| Zero-tests incidents | Required lanes executing 0 tests | Target zero occurrences |
| Quarantine debt | Count × age × risk tier | Track owners and expirations |
| Decision latency | PR update → final required check | Queue + setup + test + report |
| CI cost | Runner minutes, artifacts, containers | Never cut critical coverage |
| Schedule freshness | Latest completed full run/SHA | Missed nightlies are not green |

### 26.1. False BLOCK vs. false PASS

- **False BLOCK:** gate blocks valid changes due to flakes, infra blips, or reporting bugs.
- **False PASS:** gate passes regressions that risk catalogs/tests should have caught.

False PASS on critical payment/security invariants causes severe harm, yet frequent false BLOCKs erode developer trust and invite workarounds. Minimize both via strong oracles, readiness checks, fixture isolation, and reliable reporting.

### 26.2. Never optimize by dropping hard tests

If PR gates take 20 minutes, inspect runner queues, Testcontainers startup, test execution, and artifact uploads. Optimize safe context reuse, fallback-backed risk selection, and capacity-aware sharding. Never demote double-charge protections solely to weekly runs without equivalent coverage.

### 26.3. Time-to-gate exceeds test execution

~~~text
queue wait
+ dependency startup
+ test execution
+ report/diagnostic upload
+ aggregator/policy decision
+ authorized approval if required
= time to final decision
~~~

If artifact uploads bottleneck the pipeline, shrinking Awaitility timeouts fixes nothing. Measure every phase separately.

### 26.4. Scheduled freshness as a release precondition

If nightlies failed to run for three days, a green "last run" badge proves nothing. Record latest completed SHA, UTC timestamp, age, status, and missed runs. Release policies can enforce maximum staleness for full evidence.

## 27. Phased gate rollout: shadow first, then enforce

### Phase A — Risk workshop and inventory

- Inventory HTTP APIs, PostgreSQL transactions, Kafka/RabbitMQ, Redis, and provider clients.
- Assign critical failure modes, owners, and severities.
- Map risk IDs to invariants and tests backed by real oracles.
- Baseline discovery counts, flaky rates, infra errors, and runtimes.

### Phase B — Shadow evaluator

- Selector emits changed-path reasons and required logical IDs.
- Runners emit executed counts, JUnit XML, and commit provenance.
- Policy evaluator computes hypothetical `PASS`/`BLOCK` non-blockingly.
- Compare shadow decisions against existing CI.
- Expose missing reports, tag mismatches, and zero-tests green.

### Phase C — Enforce critical risks

- Enable required checks for critical tests/coverage on PRs and merge queues.
- `BLOCK` on critical failures, skips, missing tests, or mismatched SHAs.
- Standardize sanitized evidence and owner triage.
- Rehearse docs-only PRs, intentional failures, missing tests, and cancelled jobs.
- Protect policies so PR contributors cannot strip critical guards.

### Phase D — Expand to high/medium tiers

- Enable risk-based PR selection with broad fallbacks for unknowns.
- Introduce versioned expiring waivers and quarantines.
- Enforce `main`/nightly/release gates per support matrices.
- Classify infra, reporting, discovery, and functional failures distinctly.
- Bind release evidence to exact artifact digests.

### Phase E — Measure and tune

- Track critical coverage, selection misses, false PASS/BLOCK, and flakiness.
- Re-test policy reducers whenever workflows, plugins, or catalogs change.
- Tune parallelism against runner capacity.
- Alert on expired waivers, quarantine debt, and missed nightlies.
- Maintain a quick switch back to broad/full suites if selectors miss regressions.

### 27.1. Shadow mode provides zero protection

A hypothetical `BLOCK` stops nothing while unenforced. Assign clear owners, promotion criteria, and target enforcement dates.

### 27.2. Policy edits are high-risk changes

Removing a critical logical test ID from the catalog inside a PR can fake a green gate. Require risk/security owner reviews, protected policy files, and separation of duties so feature authors cannot self-approve waivers.

### 27.3. Broad fallbacks cost compute and shouldn't fire endlessly

Falling back to broad/full on selector errors prevents missed bugs. Track fallback frequency and tune classifiers so every PR doesn't trigger full runs and tempt teams to bypass gates.

## 28. Case study: migration, Kafka, and payments in a release candidate

A release candidate edits:

~~~text
db/migration/V42__payment_unique_intent.sql
src/main/java/.../PaymentRetryService.java
schemas/order-confirmed.avsc
src/main/resources/application-prod.yml
~~~

### 28.1. Identified risks

| Risk ID | Hazard | Tier | Required evidence |
| --- | --- | --- | --- |
| R-PAY-001 | Double charge on provider timeout | Critical | Stateful payment ledger + retry IT |
| R-MIG-001 | Migration drops/duplicates payment intents | High | Real PostgreSQL upgrade over legacy fixtures |
| R-MSG-001 | Consumer fails new schema/replay | High | Kafka producer/consumer compatibility IT |
| R-CONFIG-001 | Prod config hits wrong endpoint | High | Config validation + test egress guard |
| R-CACHE-001 | Projection stale past budget | Medium | PostgreSQL/Redis read API IT |

Do not select only tests touching `PaymentRetryService.java`: migrations, schemas, and configs cross multiple boundaries. Release policy demands full critical coverage.

### 28.2. Selection manifest

~~~json
{
  "stage": "release",
  "candidateSha": "abc123",
  "scope": "full",
  "reasons": [
    "DATABASE_MIGRATION",
    "PAYMENT_RETRY",
    "EVENT_CONTRACT",
    "PROD_CONFIG"
  ],
  "requiredRisks": [
    "R-PAY-001",
    "R-MIG-001",
    "R-MSG-001",
    "R-CONFIG-001"
  ],
  "expectedJobs": [
    "db-it",
    "payment-it",
    "messaging-it",
    "config-it"
  ]
}
~~~

### 28.3. Actual evidence and gate decision

~~~text
db-it:        PASS, migration read-back verified
payment-it:   FAIL, two successful charges for one intent
messaging-it: PASS, consumer effect count one
config-it:    PASS, no real external calls in IT scope
reports:      all complete, candidate SHA consistent

DECISION=BLOCK
REASON=CRITICAL_TEST_FAILED(R-PAY-001)
~~~

Even with 3/4 jobs passing, averaging cannot pass the release. Payment double-charging violates critical safety policy.

### 28.4. After the fix

Fix retry idempotency/unique guards, build a new commit/artifact, and rerun the full required scope against that exact SHA/digest. Never reuse SHA A's passing reports for the new artifact. Keep initial failure evidence to confirm root cause and regression test coverage.

### 28.5. What if payment-it failed only because of Docker?

If the Docker daemon died and `payment-it` never ran, the gate still `BLOCK`s, with primary reason `INFRA_FAILED(DOCKER_UNAVAILABLE)` rather than claiming `DOUBLE_CHARGE_CONFIRMED` without evidence. Accurate diagnostics direct platform owners immediately.

## 29. Testing the policy evaluator and required gate itself

Quality gates are code that can fail. Test the gate itself against **adversarial** scenarios:

| Simulated scenario | Expected decision |
| --- | --- |
| All required logical IDs pass | `PASS` |
| Approved docs-only skip | `PASS` with skip reason |
| Docs-only without approved decision | `BLOCK` |
| Unknown changed paths, no fallback | `BLOCK` |
| Selector diff error | `BROAD` or `BLOCK`, never empty `PASS` |
| Required test 0 executed | `BLOCK` |
| Critical test disabled/skipped | `BLOCK` |
| Critical test failed, 999 others passed | `BLOCK` |
| High required test failed, no waiver | `BLOCK` |
| Noncritical waiver pending | `REVIEW_REQUIRED`, stays blocked |
| Expired/revoked waiver | `BLOCK` |
| Waiver mismatches riskId/stage/SHA | `BLOCK` |
| Missing shard job | `BLOCK` |
| Cancelled/timed-out job | `BLOCK` |
| Malformed/truncated XML | `BLOCK` |
| XML holds failure, outer job succeeded | `BLOCK` |
| All XML passes yet cleanup job failed | `BLOCK` or policy-specific failure |
| Report SHA differs from candidate | `BLOCK` |
| Candidate artifact digest mismatch | `BLOCK` |
| First fail then rerun pass (critical) | Never auto-`PASS` |
| Risk ID mapped to renamed missing class | `BLOCK` |
| Gate job cancelled | No required check success |
| Reporting artifact upload failed | Never masks test failure |
| Owner self-approves critical waiver against policy | `BLOCK` |
| Scheduled full run missed | Mark `STALE`/alert, never assume `PASS` |
| Required check renamed | Verify branch ruleset, avoid permanent pending |
| Extra unexpected report with forged PASS | Never substitutes for missing required job |
| Report holds multiple conflicting attempts | `BLOCK`/explicit normalized flaky |
| Test skipped via assumption | Missing evidence if required |
| Multiple shards report same test fail + pass | Never collapse fail into pass |

### 29.1. Unit-test the pure reducer separately

Feed deterministic JSON input fixtures and assert both decisions and exact reason codes—not just booleans. When adding `REVIEW_REQUIRED`, verify SCM stays blocked until approval arrives.

### 29.2. Rehearse in real CI

Beyond reducer unit tests, rehearse in an isolated sandbox branch/repo:

~~~text
Intentional failing integration test
  → runner nonzero
  → XML available
  → gate BLOCK
  → branch protection disallows merge
~~~

Use an intentional failure strictly in a sandbox without merging to `main`. Also rehearse docs-only, missing XML, wrong SHA, cancel, `merge_group` refs, and unknown paths to confirm live CI workflow semantics.

### 29.3. Test no-tests green with a broken profile

In the sandbox, point to an empty profile/tag. Expect `BLOCK(NO_TESTS)`, never "build successful, no failures." Exercise the full path runner → XML → reducer, not just `evaluate()`.

### 29.4. Inject infrastructure failures

Disable Docker or stall a Kafka container on a test runner; the gate must classify `INFRA_FAILED` and block rather than passing business tests. One infra outage can trigger dozens of assertion errors; group by shared root cause to avoid spawning 50 duplicate tickets.

### 29.5. Guard against "risk-averaging" regressions

Unit test for the reducer:

~~~text
criticalFailed = true
lowRiskPassed = 999
validWaiverForLowRisk = true
expectedDecision = BLOCK
~~~

Another test:

~~~text
criticalPassed = true
requiredMediumTestMissing = true
otherTestsPassed = 999
expectedDecision = BLOCK
~~~

Ensure no point-scoring or `if/else` ordering bug lets `PASS` override missing critical/required evidence.

### 29.6. Test expired waivers with an injected Clock

Use a controllable UTC `Clock` when testing waiver boundaries:

~~~text
waiver.expiresAt = 2026-12-20T00:00:00Z
at 2026-12-19T23:59:59Z → eligible if all other checks pass
at 2026-12-20T00:00:00Z → expired
~~~

Never `Thread.sleep` waiting for expiry. Use `Instant` with explicit UTC boundaries.

## 30. Practical exercises: building and verifying a reliable quality gate

Each exercise requires **risk inputs, expected evidence, decision, and reasons**—never gut-feel PASS/FAIL guesses.

### Exercise 1 — 99% tests pass yet payment fails

A 300-test suite has 299 passes and `PaymentIdempotencyIT` failed.

**Task:** determine the gate decision and explain why pass rate cannot offset a safety regression.  
**Hint:** `R-PAY-001` critical tier → `BLOCK`, preserve first failure and provider ledger.

### Exercise 2 — Critical test disabled

`OrderAuthorizationIT` carries `@Disabled` due to flakiness; all other tests pass.

**Task:** distinguish missing critical coverage from expected skips.  
**Hint:** lacks policy-authorized waiver → `BLOCK`; arrange replacement coverage and owner.

### Exercise 3 — Maven reports build success with 0 ITs

`mvn verify` exits 0, Failsafe XML is absent, selection lists `messaging-it`.

**Task:** design discovery validation.  
**Hint:** expected logical IDs, `failIfNoTests`, XML/actual executed counts → `BLOCK`.

### Exercise 4 — Docs-only PR leaves required check pending

Workflow sets `paths: ['src/**']`; branch protection requires `integration-gate`.

**Task:** design an always-on check avoiding Testcontainers on docs-only PRs.  
**Hint:** selector emits `DOCS_ONLY_APPROVED` and gate emits a reasoned result.

### Exercise 5 — Missing shard

Four shards planned, only three XML reports uploaded.

**Task:** diagnose and decide.  
**Hint:** compare expected shard manifest to received, `MISSING_SHARD` → `BLOCK`.

### Exercise 6 — Mixed SHAs during aggregation

DB job ran commit A, Kafka job ran commit B; aggregator combined both.

**Task:** design provenance validation.  
**Hint:** enforce matching `candidateSha`/image digest; mismatch `BLOCK`s.

### Exercise 7 — Second rerun passes for a critical test

Payment test failed with two provider charges on attempt 1, passed on attempt 2.

**Task:** can this auto-merge?  
**Hint:** preserve first-failure evidence, apply critical tier rules, never auto-PASS on rerun.

### Exercise 8 — Expired noncritical waiver

A cache-projection waiver expired at 00:00 UTC; the test failed at 00:01.

**Task:** evaluate the waiver.  
**Hint:** invalid; `BLOCK` or `REVIEW` under renewed policy—never auto-extend.

### Exercise 9 — PR author lowers risk tier

A feature PR modifies `PaymentRetryService` and downgrades `R-PAY-001` from critical to low.

**Task:** define governance controls.  
**Hint:** protected policy files, independent owner review, effective versions, no self-approval.

### Exercise 10 — Docker daemon unavailable

Zero Testcontainers booted; unit tests passed.

**Task:** classify outcome and gate decision.  
**Hint:** `INFRA_FAILED`, missing required evidence, `BLOCK` and route to platform owner.

### Exercise 11 — Report contradicts exit code

JUnit XML holds failures yet shell script used `|| true`, yielding job success.

**Task:** determine the source of truth and flag the contradiction.  
**Hint:** parse raw XML/outcomes; `CONTRADICTORY_RESULT` → `BLOCK`.

### Exercise 12 — Weak cross-tenant security test

Test asserts HTTP 403 without checking DB side effects.

**Task:** strengthen the oracle per risk.  
**Hint:** send unauthorized request, verify committed DB unchanged, await rejection completion for async flows.

### Exercise 13 — Treating Kafka ACK as DONE

`consumer-replay-it` asserts only `send().get()` completed.

**Task:** fix the coverage contract.  
**Hint:** assert committed processed ledger, business effect count, and replay idempotency.

### Exercise 14 — Gradle task UP-TO-DATE

Required `integrationTest` was skipped by Gradle caching with zero fresh execution evidence for the candidate.

**Task:** classify and define policy.  
**Hint:** verify cache provenance/allowed policy or force rerun; never count cached skips as executed-now.

### Exercise 15 — Merge queue combines two PRs

Two PRs pass individually; the merge group fails Flyway migration.

**Task:** which gate blocks the merge?  
**Hint:** subscribe to `merge_group` and run broad/full suites on the merged candidate.

### Exercise 16 — Release with mismatched image digest

Integration reports passed SHA A; the release image digest was rebuilt after a dependency update.

**Task:** is evidence sufficient?  
**Hint:** `BLOCK` on provenance mismatch; test the exact release digest.

### Exercise 17 — Shadow selector misses a test

Full nightly on the exact SHA catches a consumer regression skipped by the PR selector.

**Task:** compute selection miss and remediate.  
**Hint:** reverse dependency graph, risk map update, shadow comparison, gate fallback.

### Exercise 18 — Quarantining a payment test

Team wants to quarantine `PaymentSafetyIT` for 30 days with no owner, expiry, or replacement coverage.

**Task:** evaluate against policy.  
**Hint:** invalid; missing critical invariant → `BLOCK`.

### Exercise 19 — Approved waiver used on wrong stage

A waiver valid for PR cache lag is submitted to the release gate.

**Task:** gate decision.  
**Hint:** waiver scope mismatch → `BLOCK`; human approval never overrides stage scope.

### Exercise 20 — CI cancelled mid-cleanup

A Kafka worker keeps running; a new job reuses the same Redis key.

**Task:** test isolation and decision.  
**Hint:** cancelled never passes; isolate test-owned resources; bound cleanup and log late writes.

### Exercise 21 — Missing nightly with green dashboard

The latest successful full integration run occurred 4 days ago.

**Task:** define freshness metrics and release rules.  
**Hint:** track `lastCompletedSha`/UTC age, missed-run alerts, never let stale evidence pass automatically.

### Exercise 22 — Writing a pure policy reducer

Inputs: candidate SHA, expected shards, report outcomes, required logical IDs, waivers.

**Task:** return `PASS`/`BLOCK`/`REVIEW_REQUIRED` with all reason codes.  
**Hint:** validate provenance/completeness first; enforce critical rules; never waive missing XML.

### Exercise 23 — Testing reducer when 1,000 low tests pass

One critical test fails alongside 1,000 passing low-risk tests.

**Task:** write a unit test proving risk scores cannot produce `PASS`.  
**Hint:** `criticalFailure > 0` always `BLOCK`s per policy.

### Exercise 24 — Distinguishing regression from infrastructure

Order confirmation test times out. Kafka Testcontainer is running yet the consumer isn't assigned.

**Task:** what evidence classifies and fixes this?  
**Hint:** topic/group assignment, producer ACK, committed DB/outbox, listener readiness; never extend timeouts infinitely.

## 31. Pre-enforcement review checklist for required integration quality gates

### 31.1. Risks and policy

- [ ] A risk register maps invariants, severities, owners, and business impacts.
- [ ] Every critical invariant maps to a logical test ID and clear oracle.
- [ ] Test coverage describes real boundaries, not just class names.
- [ ] Critical failures/missing evidence are never offset by average pass rates.
- [ ] Thresholds and tiers are approved prior to failures.
- [ ] Policies are versioned, reviewed, and protected from self-downgrades inside PRs.
- [ ] PR, merge queue, `main`, and release events have distinct scopes.
- [ ] Unknown impact/diff errors fall back to broad or `BLOCK`.
- [ ] Docs-only skips carry explicit approved reasons, never silent empty scopes.
- [ ] Critical risks are never pushed solely to nightly runs for speed.

### 31.2. Test discovery and evidence

- [ ] Selected lanes declare expected logical test IDs.
- [ ] Class names, JUnit tags, and Maven/Gradle filters match the catalog.
- [ ] Both actual executed counts and exact required IDs are verified.
- [ ] Selected lanes with 0 tests never pass.
- [ ] Selected tests that are all skipped/disabled never count as passed.
- [ ] Failsafe `verify` goal runs in Maven integration lanes.
- [ ] Gradle `NO-SOURCE`/`UP-TO-DATE`/cache states are explicitly separated.
- [ ] Test reports are parsed/validated by an XML parser, never grep alone.
- [ ] Malformed/missing JUnit XML is treated as missing evidence.
- [ ] Failures, errors, and skips are distinguished in normalized test outcomes.
- [ ] Reports embed module/lane/shard/test/attempt IDs and commit SHA.
- [ ] Producer ACK tests never substitute for consumer DB commit evidence.
- [ ] Stateful provider ledgers assert business charges, not HTTP attempts alone.
- [ ] Negative authorization tests assert zero side effects post-processing completion.
- [ ] PostgreSQL, Kafka, Redis, and Testcontainers versions/profiles match the risks guarded.

### 31.3. Aggregation and quality gate

- [ ] Expected jobs/shards manifests remain independent of received artifacts.
- [ ] Missing shards, cancellations, and timeouts never pass.
- [ ] Reports come strictly from the exact candidate SHA/ref/digest.
- [ ] Gates inspect raw XML/test outcomes even if CI jobs set `continue-on-error`.
- [ ] Critical hard conditions evaluate ahead of aggregate metrics.
- [ ] Unwaived required failures trigger `BLOCK`.
- [ ] Waivers apply strictly within risk/test/stage/SHA scope and remain unexpired.
- [ ] Approvers hold independent authority; policy forbids self-approving critical waivers.
- [ ] Unapproved `REVIEW_REQUIRED` keeps merges/deployments blocked.
- [ ] Decision outputs include status, reason codes, and evidence references.
- [ ] Initial failures are never overwritten by passing reruns.
- [ ] Quarantined tests have owners, issues, expirations, and replacement coverage where needed.
- [ ] Gates always emit checks for required PR/merge-group refs.
- [ ] Branch protection job names and reusable workflows are rehearsed beforehand.

### 31.4. CI, infrastructure, and security

- [ ] Infrastructure, selector, and reporting errors remain distinct from functional regressions.
- [ ] CI Docker runtime and Testcontainers readiness are verified.
- [ ] PostgreSQL migrations/fixtures commit properly for async tests.
- [ ] Kafka listener assignment synchronizes before triggers when needed.
- [ ] Resource ownership isolates `testRunId`, tenants, topics, groups, and keys.
- [ ] Background tasks stop/settle before fixture cleanup.
- [ ] Runners/tokens use least privilege; untrusted PRs never touch production secrets.
- [ ] Trusted policy evaluation ignores fake `PASS` files authored by PR code.
- [ ] Logs, JSON, and XML diagnostics are redacted and size-bounded.
- [ ] JUnit/artifact uploads enforce proper retention and permissions.
- [ ] Outer CI job timeouts leave headroom for reporting and cleanup.
- [ ] Artifact/report upload errors never mask the primary test failure.
- [ ] GitHub/GitLab/Jenkins event/job semantics are verified live.
- [ ] Cancelled runs on old SHAs never backfill results for new SHAs.
- [ ] CI path filters never leave required checks pending.
- [ ] Manual overrides require auditing and cannot casually bypass release gates.

### 31.5. Operations and gate verification

- [ ] Pure evaluators have tests covering happy paths, critical failures, missing shards, and wrong SHAs.
- [ ] Tests cover zero-tests green, disabled tests, expired waivers, and unknown selectors.
- [ ] Rehearsed intentional failures confirm branch protection `BLOCK`s merges.
- [ ] Missing reports and cancelled runners are rehearsed.
- [ ] `main`/nightly/release gates have assigned owners for triaging failures.
- [ ] Nightly freshness/missed-run monitors never equate "no red alert" with `PASS`.
- [ ] Selection misses, false PASS, and false BLOCK incidents are measured and triaged.
- [ ] Flaky reruns keep first-failure evidence without unlimited retries.
- [ ] Quarantine debt and waiver expirations are actively monitored.
- [ ] CI runtime and resource costs are measured before adding shards or trimming tests.
- [ ] A quick fallback switch reverts to broad/full on selector regressions.
- [ ] Policy versions and decision artifacts enable auditing historical decisions.

## 32. Summary

**A quality gate driven by results and risks is not a formula for "what percentage of tests passed."** It is an evidence contract defining which business invariants require protection, which tests genuinely verify them, what constitutes complete trustworthy reporting, and what conditions permit proceeding or mandate stopping.

A sound decision chain flows: **candidate SHA/artifact → risk catalog → required invariants/test scope → JUnit + Spring + Testcontainers execution → report completeness/provenance validation → severity/waiver evaluation → `PASS`, `BLOCK`, or `REVIEW_REQUIRED` → artifacts/diagnostics/audit**.

Missing required tests are never passes. Kafka ACKs are not consumer commits; HTTP 202s are not finished workers; passing retries do not erase initial critical failures; low-risk waivers never cover critical payment or security guarantees. When infrastructure fails, report **insufficient evidence** rather than claiming unverified regressions, and never let the gate approve mandatory requirements unverified.

Roll out starting with risk workshops and shadow evaluators, enforce critical invariants first, expand fallback-protected impact selection, and continuously test reducers and CI workflows against missing shards, malformed reports, cancellations, and wrong SHAs. Keep policies owned, exceptions expiring, and evidence readable without leaking secrets.

**A trustworthy quality gate does not promise zero bugs remain; it proves accepted risks received matching verification, unacceptable risks were blocked, and every decision traces back to real integration test results.**
