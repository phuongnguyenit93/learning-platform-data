# Proposing Appropriate Quality Gates for a Java Module

A team is preparing to release a new version of an order-pricing module. The module already has unit tests, integration tests, static analysis, and security checks, yet everything currently runs sequentially in one long chain. A simple formatting mistake is detected only after the entire end-to-end suite finishes. Another time, a database migration change passes unit tests and gets merged without ever running against a real database.

This practice exercise asks you to design **appropriate quality gates for a Java module**, order feedback from fast checks to expensive ones, define which steps block merge or release, and specify how to handle failures, skipped steps, and unexecuted checks.

In the **CODE_QUALITY_FUNDAMENTALS** module, code quality is examined through reliability, understandability, and modifiability. Quality gates turn those expectations into verifiable conditions. A good pipeline is not the one with the most jobs; it is the one that produces sufficient evidence for a change's risk, delivers timely feedback, and reports honestly what was actually verified.

## 1. Practice Objectives

After this exercise, you should be able to:

1. Read a Java module's context and pinpoint critical quality risks.
2. Distinguish fast checks, artifact-dependent checks, and integration-environment checks.
3. Order gates by cost, dependencies, and early defect detection.
4. Classify gates as **blocking**, **advisory**, or **conditional**.
5. Choose gates appropriate for local development, pull requests, main/merge queues, release candidates, and scheduled runs.
6. Design parallel execution without overloading runners or shared environments.
7. Handle **PASSED**, **FAILED**, **SKIPPED**, and **NOT RUN** statuses clearly.
8. Explain waivers, false positives, flaky tests, and how to track them.
9. Present decisions using a gate matrix, dependency graph, and acceptance criteria.

You do not need to design a CI platform for every product type. Focus strictly on the described module and justify why each gate exists.

## 2. Context of the Module Requiring Gate Design

You join the team building a Java module named **order-pricing**. The module computes order totals before checkout confirms an order.

| Attribute | Value |
| --- | --- |
| Language / runtime | Java 17 |
| Build | Gradle |
| Module type | Business library consumed by the checkout application |
| Main API | Standard shipping fee, expedited surcharge, remote-area surcharge, and discounts |
| Dependencies | PostgreSQL via repository adapter; message publisher emitting price-confirmed events |
| Consumers | Checkout API and a batch repricing worker |
| Sensitive data | Prices, customer IDs, promo codes; no payment card data stored in this module |
| Change frequency | Multiple small PRs daily; scheduled releases |
| Key risks | Incorrect monetary math, wrong discount eligibility, inconsistent state updates, duplicate events |

The module has the following logical structure:

~~~mermaid
flowchart TD
    A["Checkout API"] --> B["OrderPricingService"]
    C["Repricing Worker"] --> B
    B --> D["PricingPolicy"]
    B --> E["PromotionPolicy"]
    B --> F["OrderRepository"]
    B --> G["PriceConfirmedPublisher"]
    F --> H[("PostgreSQL")]
    G --> I["Message Broker"]
    I --> J["Downstream Order Consumer"]
~~~

A change to `PricingPolicy` affects both live checkout and batch repricing. A change to the repository or event publisher affects data consistency and downstream processing.

### Confirmed Business Contract

Use these rules when designing tests:

- Monetary values use **`long` in whole VND**; never use floating-point math for money.
- Input merchandise subtotals and fees must be non-negative.
- Discounts must never exceed the discount-eligible subtotal.
- Expedited and remote-area surcharges apply independently per configured policy.
- A confirmed order must not produce a second confirmation event solely from message redelivery.
- If saving an order succeeds while publishing the event fails, the system must have a designed recovery mechanism such as a transactional outbox.
- Checkout API and batch worker must obey the same pricing contract while potentially having different schedules and workloads.

This is a **hypothetical context for practice**. In a real system, business owners must confirm thresholds, fees, promotion rules, error codes, and event rules before turning them into mandatory tests.

## 3. Current Pipeline Capacity and Timings

The team measured median durations of checks on standard CI runners. Illustrative figures:

| Check | Median Time | Key Dependency |
| --- | ---: | --- |
| Formatter and whitespace check | 8 seconds | Source checkout |
| Config and migration syntax validation | 12 seconds | Source checkout |
| Secret scan on diff/source | 18 seconds | Source checkout |
| Compile production and test sources | 35 seconds | Dependency resolution |
| Unit tests | 55 seconds | Compile output |
| Bytecode-based static analysis | 50 seconds | Compile output |
| Dependency/license scan from lockfile | 25 seconds | Manifest/lockfile |
| Component/integration tests with PostgreSQL container | 3 minutes 40 seconds | Build output and database container |
| Event schema contract tests | 1 minute 20 seconds | Build output and broker/test harness |
| End-to-end checkout flow on preview environment | 7 minutes | Preview deploy and dependent services |
| Performance smoke test | 5 minutes | Build/deploy and fixed workload |
| Full load/resilience suite | 25 minutes | Dedicated environment and representative data |

These durations are **hypothetical baselines for comparing trade-offs**, not mandatory thresholds for all projects.

Team constraints:

- Every pull request should receive **actionable feedback within roughly 3 minutes** for fast-check failures.
- Mandatory pre-merge gates should finish within **about 10 minutes** for typical PRs, given healthy runners and environments.
- Only two shared integration environments exist; running too many concurrent jobs causes database contention.
- The full load/resilience suite cannot run on every commit.
- Branch protection can require specific jobs to pass.
- A skipped job must never appear as though it passed.

Balance feedback speed against the evidence needed for correctness, security, and operability.

## 4. Sample Changes to Consider

Use these four PR types to decide gate policies:

| PR | Content | Primary Risks |
| --- | --- | --- |
| **PR-A: helper rename and formatting** | Renames private methods, formats files, zero logic changes. | Build breakage, accidental behavior changes from mechanical edits. |
| **PR-B: discount rule update** | Updates promotion eligibility and total calculation. | Wrong monetary math, boundary bugs, caller regressions. |
| **PR-C: repository/migration edit** | Adds status column and updates how confirmed prices persist. | Incompatible schema, transaction/rollback bugs, corrupted data. |
| **PR-D: retry and event publisher edit** | Updates retries, acknowledgments, and event publishing. | Lost/duplicate events, concurrency bugs, queue backlogs, recovery failures. |

Do not apply identical test depth to all four PRs. Even so, every PR must still satisfy baseline repository gates such as compilation and mandatory core checks.

## 5. Your Tasks

Design a proposal the team can adopt. Your submission must cover these parts.

### Task 1 — Build a Gate Catalog

Include at least these check categories:

- Formatter/whitespace/config validation.
- Secret scan.
- Compile.
- Unit tests.
- Static analysis.
- Coverage or test-quality checks where fitting.
- Dependency/license/security scan.
- Component/integration tests.
- Contract tests.
- End-to-end/smoke tests.
- Performance/load/resilience tests.
- Human review and release approval where needed.

For each category, state:

1. What does the gate verify?
2. Which artifacts or environment does it require?
3. Relative duration/cost?
4. Can it run independently or must it wait on another step?
5. Is it blocking, advisory, or conditional?
6. When it fails, who resolves it and what happens next?

### Task 2 — Order Feedback Flow

Design the flow from fast checks to deep checks. Make sure to:

- Place mechanical checks and secret scanning early.
- Run compilation before bytecode-dependent steps.
- Run unit tests close to business logic.
- Trigger integration/contract tests when changes touch DB or events.
- Trigger E2E and performance tests based on risk.
- Specify which steps run in parallel.

### Task 3 — Assign Gates Across Lifecycle Points

Propose gates for:

- Developer local machine before pushing.
- Pull request.
- Merge queue or main branch.
- Release candidate.
- Scheduled/nightly pipeline.

You do not need every check at every stage. Clearly explain **what evidence is mandatory before merge versus mandatory before release**.

### Task 4 — Decisions for the Four Sample PRs

For PR-A through PR-D, state:

- Which gates must run?
- Which gates can legitimately be skipped?
- Which gates must expand due to risk?
- What conditions block merging?
- Must gates re-run when new commits are pushed?

### Task 5 — Failure Mode Handling

Explain how to handle:

- Compile fails, causing compile-dependent jobs to be skipped.
- Unit tests fail while secret scan passes.
- SAST flags a high-severity finding with unclear confidence.
- Integration test is flaky.
- Load test cannot run because the environment is unavailable.
- A job is skipped by a path filter.
- PR is green, then a new commit lands afterward.

Never turn **skipped / not run** into **passed**.

### Task 6 — Write Acceptance Policy

Write a concise policy clearly answering:

- Which gates are blocking?
- Who may approve exceptions?
- What evidence and expiration do exceptions require?
- When must tests re-run?
- When is the full suite required?
- Which revision are final results bound to?

## 6. Deliverables

A complete submission should include:

1. **Gate matrix:** checks, goals, cost, dependencies, blocking status, and rationale.
2. **Pipeline graph:** execution order and parallel branches.
3. **PR policy matrix:** gates per PR category.
4. **Lifecycle matrix:** local, PR, main, release, nightly.
5. **Failure policy:** handling failed, skipped, flaky, and waived states.
6. **Acceptance policy:** merge/release criteria.
7. **Trade-off rationale:** why the ordering stays fast while protecting risks.

If any requirement is ambiguous, state your assumptions and what needs confirmation with owners.

## 7. Template Table to Fill Out

Copy this table to draft your solution:

| Gate | Goal | Cost | Dependency | Trigger | Blocking? | Rationale / Condition |
| --- | --- | --- | --- | --- | --- | --- |
| Format/config | ... | ... | ... | ... | ... | ... |
| Secret scan | ... | ... | ... | ... | ... | ... |
| Compile | ... | ... | ... | ... | ... | ... |
| Unit tests | ... | ... | ... | ... | ... | ... |
| Static analysis | ... | ... | ... | ... | ... | ... |
| Dependency/license | ... | ... | ... | ... | ... | ... |
| Integration/contract | ... | ... | ... | ... | ... | ... |
| E2E/smoke | ... | ... | ... | ... | ... | ... |
| Performance/load | ... | ... | ... | ... | ... | ... |

### Sample Pipeline Graph

~~~text
checkout
  |
  +-- formatter/config
  +-- secret scan
  +-- dependency manifest scan
  |
  v
compile
  |
  +-- unit tests
  +-- bytecode static analysis
  |
  v
integration + contract tests
  |
  v
preview deploy + smoke/E2E
  |
  v
risk-based performance/release checks
~~~

Adjust this graph to reflect true dependencies. For example, lockfile-only dependency scans run before compilation, while bytecode static analysis must wait on compilation.

## 8. Guidelines for Blocking vs. Advisory

A gate should be **blocking** when failing means the change violates agreed acceptance criteria.

Typical blocking examples:

- Source fails to compile.
- Mandatory unit tests fail.
- Mandatory contract tests reveal incompatible schemas.
- Verified secret leak detected.
- Verified critical security finding within active policy scope.
- Migration fails against the target database version.
- Required high-risk human approval is missing.

A gate can be **advisory** when it provides useful review signals without enough grounds to auto-block:

- Low-severity maintainability alerts below policy limits.
- Minor coverage dips within thresholds when touched logic has solid tests.
- Benchmark fluctuations within noise margins.
- Unrelated refactoring suggestions.

A gate should be **conditional** when triggered by specific change areas or types:

- Migration tests when a PR touches schemas/migrations.
- Contract tests when APIs or event schemas change.
- Performance tests when touching algorithms, pools, queues, or hot paths.
- Deep security checks when touching authentication, authorization, or sensitive data.

**Conditional never means optional at the author's whim.** Trigger conditions must be encoded in policy or reliable dependency detection.

## 9. Reference Solution: Gate Matrix

An approach fitting our hypothetical context:

| Gate | Goal | Cost | Dependency | Trigger | Blocking? |
| --- | --- | --- | --- | --- | --- |
| Formatter / whitespace | Keep formatting uniform and diffs clean. | Very low | Source checkout | Every PR | Yes, if agreed repository rule. |
| Config / migration syntax | Catch malformed configs or migrations early. | Low | Source checkout | Config PRs; migration PRs | Yes when touching those files. |
| Secret scan | Catch committed credentials. | Low | Source checkout/diff | Every PR | Yes when finding is confirmed. |
| Compile | Verify main and test sources compile. | Low-medium | Dependency resolution | Every PR | Yes. |
| Unit tests | Verify business logic and boundaries. | Low-medium | Compile output | Every PR | Yes for mandatory suite. |
| Static analysis | Catch potential bugs and severe rules. | Medium | Source or bytecode per tool | Every PR | Yes for policy blockers; low warnings advisory. |
| Coverage / test evidence | Verify changed code has meaningful tests. | Medium | Tests + coverage report | Logic PRs | Yes per agreed criteria; never a standalone % alone. |
| Dependency / license scan | Detect CVEs and disallowed licenses. | Low-medium | Lockfile/graph | PRs changing dependencies; periodic full scans | Yes for policy-violating findings. |
| PostgreSQL integration | Verify transactions, repository, and migrations. | High | Build + DB container | PR-C and persistence edits | Yes for database changes. |
| Event contract tests | Verify schema and consumer/provider compatibility. | Medium-high | Build + contract harness | PR-D and event schema edits | Yes when contracts are affected. |
| E2E / smoke | Verify critical checkout flow in real environment. | High | Preview deploy | Checkout-touching PRs; release candidates | Yes at release; critical flows per PR policy. |
| Performance smoke | Catch major regressions on fixed workloads. | High | Build/deploy | Hot-path pricing PRs or release candidates | Conditional; blocking on SLO/threshold violation. |
| Full load / resilience | Verify capacity, retries, and recovery. | Very high | Dedicated environment | Large PR-D, release candidates, or nightly | Blocking pre-release when load/recovery risk rises. |
| Human review | Verify requirements, design, and non-automatable risks. | Varies | Diff and test evidence | Every PR | Yes per branch policy. |

This table is a **proposal for the hypothetical module**. Real teams tune it to their SLOs, security standards, release cadence, and CI capacity.

### Why Not Make Every Gate Blocking?

Blocking PRs on every minor maintainability warning or noisy microbenchmark produces false-positive fatigue and slow queues. Reserve blocking for clear acceptance criteria, serious consequences, or mandatory policy compliance.

Conversely, never downgrade vital gates to advisory merely to hit a runtime target. If a migration can corrupt data, migration tests must remain mandatory at the right merge/release gate.

## 10. Reference Solution: Pipeline Graph

A pipeline runs independent checks immediately after checkout, then waits for compilation where bytecode is needed:

~~~mermaid
flowchart TD
    A["Checkout + identify revision"] --> B["Formatter / whitespace"]
    A --> C["Secret scan"]
    A --> D["Config and migration syntax"]
    A --> E["Lockfile dependency/license scan"]
    B --> F["Compile main + tests"]
    D --> F
    F --> G["Unit tests"]
    F --> H["Bytecode static analysis"]
    G --> I["Post-compile required gates"]
    H --> I
    E --> I
    C --> I
    I --> J{"Changes touch persistence?"}
    J -- "Yes" --> K["PostgreSQL integration + migration tests"]
    J -- "No" --> L["Relevant contract/integration checks"]
    K --> L
    L --> M{"Changes touch event contract?"}
    M -- "Yes" --> N["Event contract tests"]
    M -- "No" --> O["PR gates complete"]
    N --> O
    O --> P["Merge queue verifies final revision"]
    P --> Q["Release candidate: smoke + E2E"]
    Q --> R["Risk-based performance/load/resilience"]
    R --> S["Release approval"]
~~~

Parallelizable steps:

- **Formatter, secret scan, config validation, and lockfile dependency scan** need not wait on compilation if the tools are truly independent.
- **Unit tests and bytecode static analysis** run in parallel after compilation if runner resources permit.
- **PostgreSQL integration and event contract tests** run in parallel only in isolated environments; shared brokers or DBs require concurrency limits.
- **E2E** waits for preview environment readiness.
- **Load/resilience** needs an isolated environment so it never contends with integration runs.

This diagram shows dependencies and triggers, not syntax for a specific CI provider.

## 11. Reference Solution: Lifecycle Gate Matrix

| Gate | Local | Pull Request | Merge Queue / Main | Release Candidate | Nightly |
| --- | --- | --- | --- | --- | --- |
| Format/config | Recommended | Blocking | Skip re-run if artifact on exact revision stays valid | Can verify final state | Check for drift |
| Secret scan | Optional pre-commit | Blocking | Per server-side policy | Verify image/artifact if needed | Broad/history scan per policy |
| Compile | Recommended | Blocking | Run on final merge result | Blocking | Yes |
| Unit tests | Run relevant tests | Blocking | Re-run if merge queue creates a new revision | Blocking | Full unit suite |
| Static analysis | Optional local run | Blocking on severe rules | Per policy | Verify final report | Full scan |
| Dependency/license | Optional local run | Blocking per policy | Verify final lockfile | Scan artifact/image | Full dependency graph scan |
| Integration/contract | Relevant tests | Conditional blocking | Run when merge graph affects boundary | Blocking for key release flows | Full suite |
| E2E/smoke | Optional | Risk-based critical flows | Optional preview run | Blocking for critical flows | Full regression |
| Performance/load | Microbenchmark if needed | Conditional | For perf-sensitive changes | Blocking per SLO and change type | Full load/resilience |
| Human review | — | Mandatory | Valid approvals per policy | Release approval | Review trends/actions |

Note: "skip re-run" is valid only when results bind to the **exact source revision and artifact** being merged. Any new commit or merge-queue merge commit must re-trigger affected gates.

## 12. Reference Solution: Policy for the Four PRs

| PR | Mandatory Gates | Expanded Gates | Merge Blockers |
| --- | --- | --- | --- |
| **PR-A: rename/format** | Formatter, compile, relevant unit tests, basic static checks, diff review. | Can skip DB integration/E2E if verified zero contract or call-path changes. | Compile/test failure; diff shows unintended behavior changes; baseline gate fails. |
| **PR-B: promotion logic** | Formatter, compile, boundary unit tests, static analysis, coverage/test evidence, business review. | Component/integration with checkout and batch callers; contract tests if output changes; E2E critical flow per policy. | Wrong pricing/discount math, missing boundary protection, broken callers, missing business approval. |
| **PR-C: repository/migration** | Formatter, compile, unit tests, migration validation, PostgreSQL integration on target version, persistence review. | Upgrade test from current schema, rollback/recovery checks, contract tests if consumer-facing data changes. | Migration fails, broken data/invariants, missing acceptable rollback/roll-forward plan. |
| **PR-D: retry/event publisher** | Formatter, compile, retry/idempotency unit tests, static/security checks, event-contract review. | Broker integration, redelivery/concurrency tests, contract tests, load/resilience, backlog observability. | Lost/duplicate event risk violating contract, failing redelivery tests, missing recovery or unassessed load impact. |

PR-A still runs core baseline gates; "just a rename" never justifies skipping compilation. PR-C and PR-D demand deeper checks because they touch durable data, messaging, and recovery.

## 13. Reference Solution: Sample Gradle Commands

Actual task names depend on plugins and repository layout. Example commands in a Gradle project:

~~~bash
# Format check; use only if Spotless is configured in the project.
./gradlew spotlessCheck

# Compile main and test sources.
./gradlew compileJava compileTestJava

# Unit tests.
./gradlew test

# Aggregate verification checks across configured plugins.
./gradlew check

# Coverage report if JaCoCo is configured.
./gradlew jacocoTestReport
~~~

Integration tests are commonly configured as a separate source set/task such as `integrationTest`, yet **that is not a built-in default in every Gradle project**. Inspect actual build config before naming CI tasks.

Key principles:

- `check` may pull in multiple verification tasks; understand the task graph to avoid running tests twice.
- Never invoke `build` blindly without knowing what it runs.
- Separate fast tasks from slow tasks so pipelines give early feedback.
- Pin dependency versions with lockfiles or dependency verification.
- Archive test reports and artifacts so reviewers can inspect evidence.
- Set explicit timeouts and cleanup for containers/databases.
- Never pass real credentials in Gradle CLI arguments or logs.

### Illustrating Task Dependencies

~~~kotlin
// Illustrative Kotlin DSL; task names must match project configuration.
tasks.register("fastQualityGate") {
    dependsOn("spotlessCheck")
    dependsOn("compileJava")
    dependsOn("compileTestJava")
    dependsOn("test")
}
~~~

This illustrates grouping tasks; do not copy verbatim if `check` or plugins wire dependencies differently. An aggregate task does not automatically run dependencies in parallel or faster—that depends on Gradle's task graph and runner capacity.

## 14. Reference Solution: Test Evidence for Pricing Rules

For PR-B, unit tests should cover at least:

- Below, at, and above thresholds.
- Valid and invalid promotions.
- Discounts capped at eligible subtotals.
- Independent surcharges per policy.
- Negative or invalid inputs.
- Checkout and batch callers using the shared policy.

Java 17 example:

~~~java
public final class PricingPolicy {
    private PricingPolicy() {
    }

    public static long standardShippingFee(long subtotal) {
        if (subtotal < 0L) {
            throw new IllegalArgumentException("negative subtotal");
        }
        return subtotal >= 500_000L ? 0L : 30_000L;
    }

    public static long applyDiscount(
            long eligibleAmount, long requestedDiscount) {
        if (eligibleAmount < 0L || requestedDiscount < 0L) {
            throw new IllegalArgumentException("negative amount");
        }
        return Math.min(eligibleAmount, requestedDiscount);
    }
}
~~~

Illustrative JUnit 5 tests:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class PricingPolicyTest {
    @ParameterizedTest
    @CsvSource({
            "0, 30000",
            "499999, 30000",
            "500000, 0",
            "500001, 0"
    })
    void appliesFreeShippingBoundary(long subtotal, long expectedFee) {
        assertEquals(expectedFee,
                PricingPolicy.standardShippingFee(subtotal));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> PricingPolicy.standardShippingFee(-1L));
    }

    @Test
    void discountCannotExceedEligibleAmount() {
        assertEquals(100_000L,
                PricingPolicy.applyDiscount(100_000L, 150_000L));
    }
}
~~~

Expected values follow the hypothetical contract. Coverage reports can uncover unexecuted branches, yet gates should evaluate **assertion strength and risk coverage**, never just an arbitrary percentage target.

## 15. Reference Solution: Handling Gate Statuses

A pipeline must clearly distinguish:

| Status | Meaning | Decision |
| --- | --- | --- |
| **PASSED** | Job ran on the specified revision and met criteria. | Gate satisfied. |
| **FAILED** | Job ran and detected errors or missed criteria. | Handle per policy; blocking gates prevent merge. |
| **SKIPPED** | Job was skipped due to conditions or dependencies. | Never count as passed; confirm skip condition was valid. |
| **NOT RUN** | Job did not execute. | Missing evidence; run whenever policy requires. |
| **CANCELLED** | Job stopped before finishing. | Not a pass; determine whether re-run is required. |
| **ERROR / INFRA FAILURE** | Tool or environment could not produce reliable output. | Fix infra or re-run cleanly; never convert to pass. |
| **WAIVED** | Exception approved by an authorized owner. | Record reason, owner, scope, expiry, and mitigations. |

Example when compile fails while secret scan passes:

- Secret scan stays **PASSED**.
- Compile is **FAILED**.
- Bytecode-dependent unit tests are **SKIPPED**.
- Integration tests may be **NOT RUN**.
- The PR remains blocked because compilation is a mandatory gate.

If an integration test flakes:

1. Save logs and exact revision.
2. Determine whether the cause is product code, test data, environment, or race condition.
3. Bounded re-runs to collect diagnostic evidence.
4. If non-deterministic, file/link a tracked issue with owner and SLA.
5. Never treat one lucky pass after repeated failures as proof.
6. If the test guards a critical risk, an authorized owner must decide merge or release readiness.

If load tests cannot run because the environment is down, mark status **NOT RUN / INFRA FAILURE**, never PASSED. Release policy decides whether to wait, switch to a validated alternate environment, or defer release until evidence exists.

## 16. Exceptions and False Positives

A valid exception must never be just a comment reading "ignore this warning."

An exception record requires:

- Specific finding or gate.
- Exact revision, artifact, and dependency version.
- Evidence showing why the finding does not apply or why temporary acceptance is safe.
- Residual risk level.
- Approving owner/group.
- Mitigating controls.
- Expiration or review date.
- Link to remediation ticket for temporary waivers.

Never allow a PR author to unilaterally waive serious security gates on their own PR without independent approval per policy.

**Confirmed false positives** belong in narrow rule exceptions. Never disable an entire scanner over one false alert.

## 17. Sample Merge and Release Acceptance Policy

A policy might state:

~~~text
MERGE REQUIREMENTS
- Every blocking gate applicable to the PR must be PASSED on the current revision.
- Compile and mandatory unit tests must not be FAILED.
- Secret scan must have zero confirmed leaked secrets.
- Security findings must be resolved or covered by a valid waiver.
- Integration/contract tests must run whenever changes touch corresponding boundaries.
- Required reviewers must approve per branch policy.
- SKIPPED / NOT RUN never count as PASSED.

RELEASE REQUIREMENTS
- Merge gates remain valid for the exact release commit/artifact.
- Migrations and contract compatibility are verified on the target environment.
- Critical-flow smoke/E2E checks pass.
- Performance/load/resilience evidence passes where change type or SLO requires.
- All active waivers remain valid with assigned owners and expiration dates.
- Rollback/recovery plan matches change risk.

RERUN POLICY
- Any new commit modifying relevant source, dependencies, or config re-runs affected gates.
- Merge queue creating a new merge commit verifies gates against that merge result.
- Infra failures re-run only after verifying environment health; never manually flip to passed.
~~~

This is an illustrative policy. Teams customize approvers, expirations, severity cutoffs, and required gates to their internal standards.

## 18. Self-Assessment Rubric

Suggested total: **100 points**.

| Criterion | Points | Passing Standard |
| --- | ---: | --- |
| Identifying `order-pricing` risks | 15 | Covers money math, promotions, persistence, events, and callers. |
| Gate matrix | 20 | Specifies goal, cost, dependencies, triggers, blocking/advisory/conditional, and rationale. |
| Ordering and dependency graph | 15 | Fast checks early, artifact-dependent steps wait properly, controlled parallelism. |
| Lifecycle and PR policy | 15 | Distinguishes local/PR/main/release/nightly and all four sample PRs. |
| Failure/skip/waiver policy | 15 | Distinguishes all statuses cleanly; addresses flaky tests and false positives. |
| Test and security evidence | 10 | Selects boundary, integration, contract, and security checks by risk. |
| Trade-off explanation | 10 | Explains speed, CI cost, protection depth, and remaining limits. |

### Interpreting Scores

- **90–100:** Ready for team review; crisp decisions backed by solid evidence.
- **75–89:** Strong; needs clearer dependencies, exceptions, or triggers.
- **60–74:** Basic structure present, yet lacks risk classification or policy rigor.
- **Below 60:** Rework gate matrix and dependency graph before adopting.

This rubric evaluates reasoning quality, not absolute engineering ability.

## 19. Common Mistakes When Completing This Exercise

| Mistake | Why It Falls Short | How to Improve |
| --- | --- | --- |
| Running every check sequentially | Slow feedback despite independent steps. | Draw a dependency graph and parallelize within limits. |
| Running everything in parallel | Starves DB, broker, and runners. | Isolate environments and set concurrency caps. |
| Running E2E before compilation | Wastes expensive environments on cheap syntax bugs. | Put format/config/compile/unit first. |
| Dropping security scans to hit 10 minutes | Never trade unassessed risk for speed. | Split fast diff scans from deeper artifact scans. |
| Using coverage as sole criterion | Coverage does not prove right expectations. | Inspect assertions, risky branches, and contract tests. |
| Treating skipped as passed | Reports green despite zero evidence. | Surface exact statuses truthfully. |
| Retrying flaky tests infinitely | Hides bugs and clogs pipelines. | Cap retries, investigate, and track with owners. |
| Making every warning blocking | Causes noise fatigue and distrust. | Tune by severity, confidence, and explicit policy. |
| Skipping all tests on small PRs | Misses compatibility or indirect callers. | Retain core baseline gates and risk-based checks. |
| Not re-running after new commits | Stale runs do not prove the new revision. | Bind gate status strictly to the latest commit/artifact. |

## 20. Extension Exercises

Once the baseline proposal is complete, adapt your design to these variants:

### Variant A — Pure-Function Module Only

The module only calculates prices, with zero database access or event publishing.

**Question:** Which gates can shrink or disappear?

**Hint:** PostgreSQL integration and broker contract tests are unnecessary if those boundaries truly do not exist. Keep compilation, unit tests, static analysis, dependency/security scans, and caller contract checks when public APIs have consumers.

### Variant B — Module Handling Sensitive Financial Data

A new requirement adds sensitive financial data processing and auditing.

**Question:** Which extra gates or approvals are needed?

**Hint:** Strengthen authorization, audit-trail, secret/data-handling, dependency-security, and integration checks. Releases require policy-compliant approvals plus reconciliation and recovery evidence.

### Variant C — Constrained CI Runners

Runners have tight CPU/RAM, causing parallel runs to double unit-test runtime.

**Question:** Should all jobs stay parallel?

**Hint:** No. Prioritize first actionable feedback, cap concurrency, and run low-contention jobs first. Measure end-to-end wall-clock time alongside resource utilization.

### Variant D — Documentation-Only PR

A PR edits only README files and examples, touching zero code or config.

**Question:** Can lighter gates run?

**Hint:** Skip integration/E2E when path filters are trustworthy and no generated docs or executable configs are touched. Keep markdown/link linting or doc builds, secret scanning, and human review.

### Variant E — Shared Event Schema Change

A PR modifies a field in an event consumed by multiple services.

**Question:** Which gates must pass before merge and release?

**Hint:** Consumer/provider contract compatibility, schema versioning checks, and phased rollout plans. Compiling only the producer module is never enough.

### Variant F — Load Test Fails Due to Environment Outage

Performance gate cannot execute because the test environment breaks on release day.

**Question:** Can the team release?

**Hint:** Never pretend it passed. Decisions depend on risk and release policy: wait for the environment, run in a validated alternate environment, or obtain a scoped, time-bound waiver from an authorized approver.

## 21. Final Submission

Finalize a concise proposal containing:

- Gate matrix covering every check group.
- Dependency graph showing parallel branches and trigger conditions.
- Lifecycle matrix covering local, PR, main, release, and nightly.
- Policies for PR-A, PR-B, PR-C, and PR-D.
- Rules for failed, skipped, not run, flaky, infra failure, and waiver states.
- Merge/release policies bound to the final revision.
- A short rationale explaining how the design balances feedback time, cost, and risk.

Compare against the reference solution, highlighting where your choices differ and **what evidence or context makes your choice stronger**.

---

**Key Takeaways:** Designing quality gates must begin with **the module's risks and contracts**, before picking tools and ordering. Put fast checks early, wait on true dependencies for compilation and tests, parallelize within limits, and expand integration, contract, and performance gates when changes touch those boundaries. Distinguish blocking, advisory, and conditional gates; report skipped and unexecuted states honestly; bind results to the latest revision; and govern waivers with owners, rationale, and expiration dates. A strong gate design proves **why each gate exists, when it runs, and what suffices to merge or release safely**.
