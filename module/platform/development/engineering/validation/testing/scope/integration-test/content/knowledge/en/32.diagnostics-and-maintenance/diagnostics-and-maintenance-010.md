# Managing Ownership, Quarantined Tests, and Remediation Deadlines

## 1. Who Owns a Red Integration Test?

Suppose a Spring Boot repository has 420 integration tests running in CI against PostgreSQL, Kafka, Redis, HTTP stubs, and Testcontainers. Whenever the pipeline turns red, three teams offer three views:

- Order team: "The Kafka consumer occasionally misses records; that is a runner bug."
- Platform team: "The container stayed up; Order has to fix its test."
- QA team: "It passed on rerun; quarantine it so PRs stop getting blocked."

Two weeks later, `OrderEventIT.shouldUpdateOrderAfterPayment` carries `@Disabled`, hundreds of PRs turn green, and a real consumer regression slips through undetected. The issue has no owner, its due date says "ASAP," and first-failure evidence is long gone.

The problem goes beyond a flaky test. **Missing ownership, uncontrolled quarantine decisions, and unenforceable deadlines/expiry** turned a red signal into an unmonitored test gap.

This lesson belongs to the **Diagnostics and Maintenance** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module: designing integration tests to verify real interactions across API, service, database, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for reliable CI suites.

**Learning objectives:** upon completion, you can assign accountable owners to every test/risk, classify failures by evidence, decide when quarantine is permissible, author scoped quarantine records with hard expiry dates, defend quality gates against missing coverage, set meaningful SLAs/SLOs, automate alerts, and safely reinstate tests into required suites with clear verification criteria.

## 2. Three Core Concepts Never to Merge Into One

| Concept | Governance Question | Output Artifact |
| --- | --- | --- |
| **Ownership** | Who responds, investigates, and is accountable for restoring coverage? | Primary owner + backup + escalation |
| **Quarantine** | May the test temporarily leave a required gate, in what scope, and why? | Risk-bounded decision with approval |
| **Deadline** | When must triage, fix, verification, and exception expiry happen? | UTC timestamps, SLA, escalation, expiry |

A failing test is not automatically flaky. A flaky test does not automatically earn quarantine. A quarantined test is never deleted from the repository or dropped from tracking. And creating an issue does not mean anyone owns it.

### 2.1. Test Outcomes and Governance States Are Separate Dimensions

~~~text
JUnit outcome: FAILED / PASSED / SKIPPED / ERRORED
Investigation: NEW / TRIAGING / ROOT_CAUSE_KNOWN / FIXING
Quarantine: NONE / REQUESTED / APPROVED / ACTIVE / EXPIRED / REVOKED
Delivery gate: PASS / BLOCK / REVIEW_REQUIRED
~~~

Track these dimensions independently. `QUARANTINED` must never overwrite `FAILED` in test reports to paint history green. Quality gates decide whether sufficient evidence currently exists for critical invariants based on real results plus valid exceptions.

### 2.2. Examples of Distinct Governance Decisions

| Situation | Ownership | Quarantine | Gate |
| --- | --- | --- | --- |
| Repeated payment double-charge failure | Payments accountable | Disallowed by default | BLOCK critical |
| DB test fails due to uncommitted fixture | Test-owning team, Platform assists | Unnecessary; fix right away | BLOCK when required |
| Kafka integration flaky 1/20, cause unknown | Messaging + test owner | REQUESTED, not yet ACTIVE | BLOCK until approved |
| Noncritical reporting metadata diff, replacement exists | Reporting | Can be ACTIVE with expiry | Per policy/approved risk |
| Missing JUnit XML from runner OOM | CI Platform | Never quarantine an unexecuted test | BLOCK evidence missing |

Key principle: the owner accountable for triage **is not necessarily the team that caused the bug**. The owner drives coordination until the root cause is confirmed.

## 3. Running Context: Asynchronous Order Placement and Payment

Illustrative system:

~~~mermaid
flowchart LR
    T[JUnit integration test] --> API[Order API]
    API --> DB[(PostgreSQL orders / outbox)]
    DB --> R[Outbox relay]
    R --> K[(Kafka)]
    K --> C[Order consumer]
    C --> P[Payment HTTP simulator]
    C --> DB
    C --> RD[(Redis projection)]
    T -. read-only evidence .-> DB
    T -. read-only evidence .-> RD
    T -. read-only evidence .-> P
~~~

Test suite includes:

- `OrderCreationIT`: HTTP 202 → atomic order/outbox commit.
- `OrderEventIT`: outbox → Kafka → consumer → order state transition.
- `PaymentIdempotencyIT`: retry after lost response creates no double charge.
- `InventoryConcurrencyIT`: concurrent requests never oversell.
- `OrderProjectionIT`: Redis/read API converges by version.
- `TenantAuthorizationIT`: cross-tenant requests cause zero business side effects.

When `OrderEventIT` fails intermittently, governance decisions depend on **which boundary and risk it protects**, not runtime cost or developer annoyance.

### 3.1. Vastly Different Root Causes Behind the Same Timeout

~~~text
ConditionTimeoutException:
Expected order status CONFIRMED, observed PENDING after 12s.
~~~

Possible causes:

1. Consumer lacked partition assignment when the producer sent.
2. Fixture sat inside an uncommitted `@Transactional` test transaction.
3. Redis projection is stale while PostgreSQL already holds `CONFIRMED`.
4. Worker crashed after payment side effect before DB update.
5. A parallel test shared the topic/consumer group.
6. Test re-read a cached JPA entity from its persistence context.
7. Runner hit CPU/memory contention and genuinely missed the deadline.
8. Consumer logic/production regression dropped the event.

A single timeout line never justifies concluding "just flaky infrastructure." Until the cause is clear, maintain ownership and risk controls.

### 3.2. Role of Scope in Test Governance

Within `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, ownership must span **real boundaries**: HTTP, Spring Security, JPA/transactions, Testcontainers Postgres, brokers, Redis, and external HTTP stubs. Ask not only "who wrote the test file?" but "who owns the invariant it guards and who can fix the fixture/infra?"

## 4. Ownership Model: One Accountable Owner and Supporting Parties

An operational model:

| Role | Responsibility | Example |
| --- | --- | --- |
| **Accountable test owner** | Receives alerts, triages, tracks deadlines, restores test | Order service team |
| Risk/domain owner | Determines criticality, accepts/rejects coverage gaps | Payments lead / security |
| CI/platform owner | Runners, Docker, shared pipelines, report completeness | Developer platform |
| Supporting service owner | Kafka configs, Redis, external test stubs per subsystem | Messaging platform |
| Reviewer/approver | Approves valid quarantines with independent oversight | Tech lead / quality council |
| Backup/on-call | Steps in when primary owner is unavailable | Team rotation |
| Escalation owner | Resolves SLA breaches, allocates resources, or narrows scope | Engineering manager |

**Every test must have one clear primary accountable owner**, even when failures span multiple teams. Ownership does not blame that person for introducing the bug; their job is routing evidence to the right place and preventing silent coverage loss.

### 4.1. Who Owns a Test When Shared Code Breaks It?

Suppose a `common-kafka` change breaks `OrderEventIT`. The Order test owner handles initial triage, tags Messaging Platform as contributing owner, and hands off remediation once evidence isolates the defect. Never ping-pong issues endlessly between teams before establishing root cause.

### 4.2. Risk Ownership Beats Folder Ownership

A `PaymentIdempotencyIT` sitting in the `order` module still protects against double charges. The Payments domain owner must weigh in on any quarantine even if the Order team maintains `src/test/.../order`.

### 4.3. Team Ownership and Individual Assignees Are Distinct Layers

Store `ownerTeam=orders` in the registry to avoid brittle single-person dependencies, while active tickets designate a concrete `assignee` with availability and backup. Never treat an unmonitored mailing list as sole "owner." Update assignments and routing whenever engineers change teams so inventory stays current.

### 4.4. Enforce Owners as a Catalog Invariant

If a new test lacks a declared risk ID or valid owner, catalog validation should warn or fail per rollout stage—and block immediately for critical integration tests. An unowned required test is operational technical debt.

## 5. Designing a Test Ownership Catalog

Never infer ownership from the last frame of a stack trace. A versioned registry in the repo or governance store traces ownership for **every** test, even across class renames.

Illustrative YAML (**educational example**, not a standard GitHub/GitLab format):

~~~yaml
schemaVersion: 1
tests:
  - id: order-event-consumer-it
    testClass: com.example.order.OrderEventIT
    suite: messaging-it
    ownerTeam: orders
    backupTeam: messaging-platform
    riskIds:
      - R-MSG-001
      - R-ORD-002
    tier: high
    requiredOn:
      - affected-pr
      - main
      - release
    evidence:
      - committed-order-row
      - processed-event-ledger

  - id: payment-idempotency-it
    testClass: com.example.payment.PaymentIdempotencyIT
    suite: payment-it
    ownerTeam: payments
    backupTeam: finance-platform
    riskIds: [R-PAY-001]
    tier: critical
    requiredOn:
      - payment-pr
      - merge-group
      - release
    evidence:
      - provider-successful-charge-ledger
~~~

### 5.1. Why Stable Logical IDs Matter

Class names, packages, and tags shift during refactors. If tickets reference only `OrderEventIT.java` and the file moves, CI reports and dashboards lose history. A stable logical ID `order-event-consumer-it` ties together the catalog, failure history, owner, quarantine records, and risk coverage over time.

### 5.2. Automated Catalog Validation

Checks:

- Zero duplicate IDs.
- `ownerTeam` exists in the allowed team/routing registry.
- Critical risks have an owner and approved evidence oracle.
- Class/method mappings match real test discovery in the current build.
- Renamed or deleted tests update the catalog with review.
- `requiredOn` is non-empty for critical risks.
- Zero orphaned quarantine records referencing deleted test IDs.

A neat spreadsheet unverified against JUnit discovery creates phantom coverage.

### 5.3. `CODEOWNERS` Is Only a Supporting Tool

`CODEOWNERS` can trigger code reviews on test directories or policy files, yet file path globs rarely capture multi-domain risks. Risk-owner approvals and runtime incident assignees still need an explicit registry/workflow; never equate a GitHub reviewer handle with active incident acknowledgement.

### 5.4. Keep Sensitive Contacts Out of Public Artifacts

Publish internal team slugs—never personal phone numbers, PagerDuty tokens, private escalation emails, or raw secrets—in CI logs or repo files. Perform actual paging through access-controlled routing systems.

## 6. When CI Turns Red: Standard Intake and Triage Flow

An effective flow:

~~~mermaid
flowchart TD
    A[CI test failure] --> B[Capture first-failure evidence]
    B --> C[Find logical test ID and primary owner]
    C --> D{Environment or test executed?}
    D -->|No| E[Infra or discovery incident]
    D -->|Yes| F[Inspect invariant and actual effects]
    E --> G[Assign responsible team and due time]
    F --> H{Deterministic regression?}
    H -->|Yes| I[Fix code / gate stays blocking]
    H -->|Unknown or flaky| J[Root-cause investigation]
    J --> K{Quarantine eligibility?}
    K -->|No| I
    K -->|Yes| L[Request risk-based approval]
    L --> M[Time-bound quarantine or reject]
    M --> N[Repair, verify, reinstate]
    I --> N
~~~

### 6.1. First Step: Preserve First-Failure Evidence

Minimum data to capture:

- `testRunId`, commit SHA, branch/ref, CI run URL, and lane/shard.
- Test ID, risk ID, `ownerTeam`, last expected/actual assertion.
- Sanitized JUnit XML and stack traces.
- Spring context/profile, JDK/build tool, Testcontainers image versions.
- UTC timestamps and breached deadlines.
- Correlation IDs: `orderId`/`eventId`/`paymentIntentId`/`tenantId`.
- Authoritative PostgreSQL state/outbox/consumer ledger, Redis projections, or HTTP stub journals where relevant.
- First-failure artifacts **before** reruns or fixture cleanup.

Never dump raw Kafka payloads, JWTs, database passwords, or PII. Artifact retention and access policies must fit your data sensitivity and investigation needs.

### 6.2. Triage by State, Not Gut Feeling

| Symptom | Distinguishing Evidence | Likely Cause |
| --- | --- | --- |
| Docker refused | Docker daemon/container startup logs | Misconfigured runner |
| 0 tests executed | Failsafe/Gradle discovery report | Tag/pattern mismatch |
| API returns 403 | Security context + committed DB effects | Expected deny or regression |
| Kafka ACK, DB unchanged | Consumer assignment + ledger | Unready consumer/rollback |
| Order DB confirmed, Redis pending | DB version + Redis version | Cache convergence lag |
| Two HTTP payment requests | Provider charge ledger | Valid retry or double-charge |
| Flaky only in parallel | Unique IDs/topics/schemas + timing | Shared state/race |
| Fails only on nightly | Runtime/JDK/DB version matrix | Compatibility drift |

### 6.3. Test Owners Must Not Blame Infra Automatically

A test failing because `@Transactional` held an uncommitted fixture is a test design bug, not "slow Docker." A Kafka consumer racing because of `auto.offset.reset=latest` is a readiness/semantics issue that unlimited reruns will never cure. Owners must inspect causal checkpoints.

### 6.4. Incidents Can Hand Off Remediation While Retaining Coverage Accountability

When evidence proves a Platform bug, assign the remediation ticket to Platform with timelines, artifacts, triage notes, and deadlines. Keep the domain coverage owner accountable for seeing the test re-enabled—never mark an issue "assigned to Platform" and forget the missing protection.

## 7. What a Flaky Test Is—and What It Is Not

A test is considered **flaky** when, across runs with identical logical source, configuration, and equivalent environment, outcomes alternate between pass and fail without related business-logic changes. Flakiness describes a symptom, **not a root cause**.

### 7.1. Failures Commonly Mislabeled as Flaky

- **Deterministic regression:** passed on `main` before, consistently fails on the new PR.
- **Test data pollution:** fails only in the full suite due to shared fixtures.
- **Infrastructure instability:** Kafka container fails to bootstrap.
- **Scheduling race:** consumer unassigned when event is published.
- **Business concurrency bug:** two requests rarely produce duplicate charges.
- **Reporting failure:** test actually passed yet JUnit XML was lost.
- **Wrong oracle:** test demands exactly-once delivery instead of exactly-once effect.

All of these can appear intermittent in CI, yet their fixes and quarantine eligibility differ sharply.

### 7.2. Passing on Rerun Does Not Prove Zero Regression

~~~text
commitSha=abc123
attempt1=FAILED OrderEventIT
attempt2=PASSED OrderEventIT
normalized=FLAKY_RERUN_PASS
firstFailureEvidence=preserved
owner=orders
~~~

This is an investigation signal. For security, payments, and concurrency safety, a single failure can reveal a serious race; a passing rerun must never erase first-failure evidence or auto-approve merging.

### 7.3. Measuring Flake Rates Meaningfully

Estimate across comparable runs:

~~~text
first-attempt fail then same-SHA rerun pass = intermittent signal
flakeRateEstimate = intermittentRuns / comparableRuns
~~~

State sample size, timeframe, environment, and confidence. A `1/20` observed rate does not prove the true failure probability is 5%; small samples and varying runner loads skew estimates. Use rates to prioritize triage, never to downgrade risk tiers automatically.

### 7.4. Common Root Causes in Spring and Testcontainers

- `@DirtiesContext` or dynamic properties unexpectedly invalidating the context cache.
- Class-scoped containers outlived by cached Spring `ApplicationContext`s holding old ports.
- `@Transactional` on tests hiding uncommitted rows from worker threads.
- `Thread.sleep` used instead of Awaitility or condition-based readiness.
- Unassigned Kafka listeners or shared `consumerGroup`s across tests.
- Redis keys lacking run-ID prefixes, retaining TTLs from prior runs.
- Multi-threaded/parallel fixtures tearing down before background completion.
- Destructive reads/resets on shared HTTP `MockWebServer` request journals.

Ownership and quarantine only help when they drive fixing **the exact underlying cause**, rather than bumping timeouts.

## 8. What Quarantine Means—and What It Does Not

**Quarantine** is the **time-bounded, approved separation** of an unstable test from one or more quality gates, while continuing to execute and track it in a dedicated lane wherever feasible.

Quarantine is *not*:

- Deleting the test from the repository.
- Adding `@Disabled` indefinitely and calling it resolved.
- Rewriting JUnit XML `FAILED` to `PASSED`.
- Leaving a critical invariant unprotected.
- A unilateral decision by whoever is blocked by the test.
- Erasing flaky or rerun-failure history.

### 8.1. Forms of Quarantine

| Form | Meaning | Risk |
| --- | --- | --- |
| Separate nonblocking quarantine lane | Test still runs and emits reports | Ignored failures if lane fails continuously |
| Excluded from PR required, kept on main/nightly | Reduces immediate PR friction | Gap before merge |
| Reduced concurrency for the flaky test | Keeps test required, runs isolated | Adds runtime; may hide shared-state bugs |
| Temporary bounded wait increase after measuring latency | Preserves coverage | May mask liveness regressions |
| `@Disabled` with deadline and catalog entry | Test does not run, zero evidence | Hard to restore, easily forgotten |

Prefer isolation modes that **keep the test observable**, never letting it turn into permanently missing tests. Running in a quarantine lane proves when a fix works and preserves ownership.

### 8.2. Quarantine Represents Residual Risk, Not Technical Completion

Tickets must state explicitly: "While quarantined, which invariants lack gate protection?" If `OrderProjectionIT` is quarantined, PRs stop checking version monotonicity; pair it with alternative smoke/contract assertions and monitoring if temporarily accepted.

### 8.3. Separating Test Defects from Product Defects

If a test fails deterministically due to a production bug, quarantining hides a regression. If a test fails teardown due to a shared `MockWebServer` journal, short-term quarantine **with mitigation and a deadline** may be justified for low/medium risk. Base decisions on evidence or state uncertainty plainly; unknown root causes demand strict scrutiny, never automatic waivers.

## 9. Prerequisites for Requesting Quarantine

A **request**—not yet an approval—must include at minimum:

1. Stable logical test ID, owner, and risk IDs/tier.
2. First-failure run/SHA/links and preserved evidence.
3. Flake frequency, reproduction steps, and sample size.
4. Root-cause hypothesis and steps already tried.
5. Risk exposure across affected gates.
6. Interim replacement coverage or mitigation.
7. Why immediate fixing is blocked and the cost of keeping the gate blocking.
8. Exact scope: PR/main/release, branches, platforms.
9. Start date, UTC expiry, and triage/remediation milestones.
10. Independent approver matching risk tier and explicit re-enable criteria.

**Incomplete information → stays `REQUESTED`, never `ACTIVE`.**

### 9.1. Risk-Based Decision Rules

| Tier | Recommended Practice |
| --- | --- |
| Critical | Do not quarantine if invariant protection is lost; keep BLOCK until strong replacement coverage and policy-compliant risk-owner approval exist |
| High | Consider only with clear root cause/mitigation, short expiry, and named reviewer |
| Medium | Can move temporarily to a nonblocking lane with owner, expiry, and monitoring |
| Low | Narrowly scoped quarantine permitted, never indefinite |

This is an illustrative framework; each organization must define authorized approvers and non-waivable risk classes. No average score makes double-charging low risk.

### 9.2. A Single Failure Can Warrant Blocking

If `PaymentIdempotencyIT` observes two successful provider charges for one intent even once, that can indicate a severe safety defect rather than noise. Halt merge/release per critical gate rules, investigate, and add fault-injection regression tests—never demand "3 flaky failures" before taking it seriously.

### 9.3. Keep Quarantine Scope as Narrow as Possible

If only `OrderProjectionIT.cacheExpiresAcrossRestart` is flaky, never exclude the entire `OrderProjectionIT` class. If it flakes only on Windows JDK 21 runners, keep it required in the Linux/PostgreSQL matrix. Scope strictly by logical ID, environment, stage, and expiry.

## 10. Quarantine Records: Readable by Both Humans and CI

A version-controlled registry can store approved records alongside policy. Illustrative example:

~~~yaml
schemaVersion: 1
quarantines:
  - id: Q-2026-042
    logicalTestId: order-event-consumer-it
    riskIds: [R-MSG-001]
    severity: high
    ownerTeam: orders
    assignee: assigned-through-issue-tracker
    reviewerTeam: quality-platform
    issue: "ENG-842"
    firstFailureRun: "ci-32481"
    firstFailureSha: "abc1234"
    reasonCode: KAFKA_ASSIGNMENT_RACE_UNDER_INVESTIGATION
    hypothesis: "Listener subscription may be late on shared runner"
    scope:
      stages: [pull-request]
      platforms: [linux]
      excludedTestIds: [order-event-consumer-it]
    mitigatingTests:
      - order-outbox-tx-it
      - consumer-replay-smoke-it
    observedFlake:
      attempts: 30
      intermittentFailures: 3
    decision:
      state: APPROVED
      approvedByRole: independent-quality-owner
      approvedAtUtc: "2026-12-12T03:00:00Z"
    milestones:
      triageDueAtUtc: "2026-12-13T12:00:00Z"
      fixDueAtUtc: "2026-12-17T12:00:00Z"
      expiresAtUtc: "2026-12-19T00:00:00Z"
    reporting:
      quarantineLane: integration-quarantine
      alertOnFailure: true
      keepFirstFailureEvidence: true
~~~

This is an **educational data template**, not auto-generated output or a built-in JUnit/GitHub schema. Production implementations must validate referential integrity, approver authorization, revocation state, timezones, and wildcard prevention. Timestamps are illustrative.

### 10.1. Do Not Store Only an Expiry Date

`expiresAtUtc` is the hard cutoff for the waiver. `triageDueAtUtc` sets when a root-cause hypothesis is due; `fixDueAtUtc` sets when the fix must be ready for verification. With only an expiry date, teams often ignore the issue until the final day and request an extension.

### 10.2. Scope Defines Exact Relaxed Coverage

`stages: [pull-request]` never authorizes skipping that test on merge queues, `main`, or `release`. `excludedTestIds` must never include tests outside the record. If a class is renamed, quarantine applies to the logical ID only after catalog mapping validation; never allow wildcards like `**/*IT`.

### 10.3. Approved Records Do Not Downgrade Risk

Records document risk tiers and missing coverage; they never rewrite severity in the risk catalog or turn old assertions into PASS. If policy bans waiving critical risks, validators must reject the waiver even if a file says `state: APPROVED`.

### 10.4. First-Failure Evidence Must Outlive Fix Windows

If CI retains artifacts for 1 day while the fix deadline is 7 days, evidence vanishes before investigation finishes. Store sanitized evidence snapshots in the issue or an access-controlled artifact store matching remediation timelines, without copying secrets or dumping raw HTTP/Kafka payloads.

## 11. Quarantine Lifecycle with Meaningful States

A clean state machine:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE_REQUIRED
    ACTIVE_REQUIRED --> INVESTIGATING: failure observed
    INVESTIGATING --> FIXING: root cause known
    INVESTIGATING --> QUARANTINE_REQUESTED: eligible risk, evidence
    QUARANTINE_REQUESTED --> ACTIVE_REQUIRED: rejected
    QUARANTINE_REQUESTED --> QUARANTINED: approved + validated
    QUARANTINED --> FIXING: remediation in progress
    FIXING --> VERIFYING: change ready
    VERIFYING --> ACTIVE_REQUIRED: stability + coverage verified
    VERIFYING --> FIXING: still failing
    QUARANTINED --> EXPIRED: expiry reached
    EXPIRED --> ACTIVE_REQUIRED: gate restores protection
    EXPIRED --> QUARANTINE_REQUESTED: new review required
~~~

`ACTIVE_REQUIRED` means the test is part of required gate selection per policy—not that it is guaranteed passing. `QUARANTINED` means a valid scoped waiver exists—not that the test is erased from every pipeline.

### 11.1. Controlled State Transitions

| From | To | Decision Maker | Evidence |
| --- | --- | --- | --- |
| ACTIVE_REQUIRED | INVESTIGATING | CI bot + auto-assigned owner | First failure |
| INVESTIGATING | FIXING | Owner/assignee | Root-cause hypothesis |
| INVESTIGATING | REQUESTED | Accountable owner | Risk, mitigation, deadline |
| REQUESTED | QUARANTINED | Independent risk/quality reviewer | Approved scoped record |
| REQUESTED | ACTIVE_REQUIRED | Reviewer rejection | Rejection rationale |
| QUARANTINED | VERIFYING | Fix author + CI | Fix PR, isolated repeats |
| VERIFYING | ACTIVE_REQUIRED | Test/risk owner | Stable CI + invariants verified |
| QUARANTINED | EXPIRED | Policy automation | UTC expiry reached |
| EXPIRED | REQUESTED | Owner + new reviewer | New justification and mitigation |

Never allow `REQUESTED → QUARANTINED` via an informal "looks good" comment lacking role/audit trails; never allow `EXPIRED → QUARANTINED` automatically by bumping expiry without review.

### 11.2. Two Distinct Clocks

**Business remediation clock:** elapsed time from first failure to root cause and fix.  
**Gate exception clock:** duration a required-gate waiver remains valid.

A fix may still be in progress when expiry hits; the gate must **restore blocking enforcement** even while the ticket remains `FIXING`. Expired deadlines do not cure bugs.

### 11.3. Revoke Quarantine Immediately When Hypotheses Change

Suppose a test was quarantined as flaky setup, yet investigation uncovers a real duplicate payment effect. Reviewers must revoke/reclassify immediately without waiting for expiry, and critical policy blocks immediately. The state machine needs an audited `QUARANTINED → REVOKED → ACTIVE_REQUIRED` transition.

## 12. Quarantine Lane: Keep Running to Preserve Signal

A solid separation pattern:

~~~text
PR required lane:
    all required tests except narrowly approved quarantine IDs
    critical invariants still protected

Quarantine lane:
    run approved test IDs on same SHA where practical
    report PASS/FAIL/FLAKY without blocking only within approved scope
    publish owner + expiry + age to dashboard
    alert owner when fail or expired

Main/release lane:
    according to independent risk policy
    may still require quarantined test for release
~~~

Temporarily waiving a test from PR-required checks does not automatically waive it from `main` or nightly. Quarantine lanes monitor flake trends and confirm fixes.

### 12.1. Quarantine Does Not Mean JUnit `SKIPPED` Everywhere

Putting `@Disabled` directly on the test prevents even the quarantine lane from executing it. Prefer test-selection selectors, tags, or profiles so the test stays executable. When infrastructure failure forces `@Disabled`, record missing observation, fallback smoke coverage, and a shorter deadline.

### 12.2. Which Scope Remains Required?

If high-risk `OrderEventIT` is quarantined from PRs, other critical invariants like atomic outbox commit and payment idempotency must stay required. Never select a broad `integration` tag and accidentally drop an entire group alongside one test.

### 12.3. Never Let Quarantine Lanes Pollute Main Suites

Run quarantine tests with dedicated `testRunId`s, Kafka topics/consumerGroups, Redis namespaces, and Testcontainers lifecycles. If a quarantined test leaks shared state, sharing resources with the required lane causes the required lane to flake too.

### 12.4. Failures in the Quarantine Lane Still Need Attention

Nonblocking does not mean zero SLA. Owners still receive alerts; repeated failures or rising severity trigger escalation. Dashboards must surface quarantine lane failures prominently rather than hiding them off-screen.

## 13. Deadlines: Triage, RCA, Fix, Verification, and Expiry

Set **distinct milestones** instead of "deadline: ASAP." Illustrative SLA matrix (tailor per organization):

| Risk Tier | Owner Acknowledge | Initial Triage | Workaround/Mitigation | Target Fix/Verify | Max Quarantine |
| --- | --- | --- | --- | --- | --- |
| Critical | Within current shift | Hours | Immediate; prefer halting release | Urgent per incident process | Generally zero coverage loss allowed |
| High | Same business day | 1 business day | 1–2 days | 3–5 business days | Very short, independent approval |
| Medium | 1 business day | 2 days | 3 days | One sprint / fixed date | Bounded and reviewed |
| Low | 2 business days | 3–5 days | As needed | Fixed backlog target | Has expiry and owner |

These numbers are **policy examples**, not universal SLA standards. Regulated environments may enforce tighter windows, ban quarantining high/critical tests, or require formal escalations.

### 13.1. What Event Starts the Deadline Clock?

Recommended timestamps to store:

~~~text
firstFailureAtUtc
alertCreatedAtUtc
acknowledgedAtUtc
triageStartedAtUtc
rootCauseConfirmedAtUtc
fixMergedAtUtc
verificationCompletedAtUtc
quarantineApprovedAtUtc
quarantineExpiresAtUtc
~~~

Measuring triage SLA from when an engineer manually files a ticket a week later produces artificially rosy metrics. Anchor on source failure time and account for delayed/missed CI notifications.

### 13.2. Clarify Business Days vs UTC

"Within one day" can mean 24 continuous hours or next business day; publish the calendar and timezone policy. Automated expiry must compare offset-aware UTC `Instant`s, free of local DST quirks. Critical incidents may count continuous wall-clock hours, while low-risk triage can follow business calendars.

### 13.3. Separate Fix Due from Verify Due

Merging a fix PR does not prove stability. `fixDueAtUtc` tracks code readiness; `verifyDueAtUtc` or expiry leaves room to run repeated tests, parallel suites, and full integration. If expiry arrives before verification finishes, the gate must BLOCK rather than extending quarantine automatically.

### 13.4. Never Rewrite Deadlines to Erase SLA Breaches

An overdue ticket retains its historical breach even when a reviewer grants a new deadline. Store `previousDue`, `newDue`, reason, approver, and timestamp; report original SLAs separately from revised targets. Never edit `firstFailureAt` to "reset issue age."

## 14. Making Expiry a Machine-Enforced Predicate

A quarantine is valid only when every predicate holds:

~~~text
record exists
AND record.approval == APPROVED
AND approver authorized and independent
AND policy allows quarantine for risk tier
AND logical test ID exactly matches
AND candidate stage/ref/environment matches scope
AND current UTC time is before expiresAtUtc
AND mitigation coverage still exists and passes
AND no revocation or superseding critical incident
~~~

If any predicate fails, CI gates must never silently skip the test. For mandatory critical tests, missing evidence or failure → BLOCK.

### 14.1. Expiry Boundary Semantics

~~~text
expiresAtUtc = 2026-12-20T00:00:00Z
now = 2026-12-19T23:59:59Z → potentially active
now = 2026-12-20T00:00:00Z → expired
~~~

Compare strictly using `now.isBefore(expiresAtUtc)`, not arbitrary `<=`. If policy specifies a calendar date rather than a timestamp, define the exact cutoff time and timezone explicitly instead of guessing.

### 14.2. Valid Waivers Never Turn Missing Reports Into Passes

If the Kafka Testcontainer crashes and produces zero test evidence, a quarantine for `OrderEventIT` may adjust PR selection scope per policy, yet never excuses missing readiness/reports across other lanes. Never stretch one test's waiver to mask a broken pipeline.

### 14.3. Expiry Must Take Effect in Gates Immediately

A CI run starting just before expiry and finishing just after needs an explicit rule: typically evaluate eligibility at **gate decision time** or a frozen approved policy timestamp. Log the reference timestamp for auditability; never reuse a pre-expiry green decision for a new commit after expiry.

### 14.4. Block Releases When Exceptions Are Disallowed at Release

A quarantine scoped `stages: [pull-request]` does not apply to `release`. Release gates must evaluate the required risk catalog independently; until the test is fixed, release BLOCKs or follows formal emergency governance where policy permits.

## 15. Automated Detection of Expired Quarantines

Run checkers in two places:

1. **Inside every required CI gate:** validate every quarantine record affecting the candidate at evaluation time.
2. **On a schedule:** daily alerts for upcoming expirations, expired waivers, and stale un-updated issues.

Pseudocode:

~~~text
for each quarantine in catalog:
    validate schema and owner
    if state == ACTIVE:
        if now >= expiresAtUtc:
            mark EXPIRED
            block required gate where risk needs this test
            notify owner, risk reviewer, escalation owner
        else if now >= expiresAtUtc - warningLead:
            notify upcoming expiry
        if now >= triageDueAtUtc and no triage evidence:
            escalate missed triage
        if fixDueAtUtc passed and fix not verified:
            escalate missed fix
~~~

Separate computing `EXPIRED` inside the runtime policy evaluator from **committing repository edits**: evaluators compute derived effective state without having to rewrite YAML directly. If a bot opens PRs to update the registry, keep audit trails and forbid self-approval.

### 15.1. Warn Before Expiry to Avoid Surprise Gate Blocks

Send reminders at T-72h, T-24h, and T-0, tuned by severity. Include test ID, owner, risk, issue, first failure, remaining time, pending items, and remediation path. Deduplicate by quarantine ID and alert stage so teams are not spammed when nothing changed.

### 15.2. Do Not Check Only During Active PRs

A quarantine expiring on Sunday in a repo with no PRs goes unnoticed if checks run only on PR triggers. Daily scheduled scans and conditional issue tracking catch stale records; whenever a new PR arrives, the gate enforces expiry independently.

### 15.3. When Notification Delivery Fails

If a notification webhook goes down, the record still expires. "We didn't get the email" never extends skip privileges. Pair alerts with dashboards and escalation owners; notification failures can raise an infra alert without letting waivers pass.

### 15.4. What If Expiry Hits Before the Fix Is Ready?

Never go silent. Gates default to BLOCK; owners present risk, interim mitigations, and request fresh reapproval only where policy permits. Preserve SLA breach history, require independent review, and escalate priority accordingly. Quarantine is never an automatically renewing subscription.

## 16. Escalation and Ownership Handoffs Without Dropping Accountability

A clear escalation chain:

~~~text
First failure
  → test primary owner
  → owner team lead if no acknowledgement
  → risk owner/quality reviewer when quarantine requested
  → engineering/platform escalation when triage/fix overdue
  → release authority if critical risk threatens deployment
~~~

### 16.1. Escalate on Observable Triggers

| Event | Action |
| --- | --- |
| Missing owner in catalog | Fail catalog validation; assign backup team |
| Alert unacknowledged past SLA | Ping backup/on-call + team lead |
| No root-cause hypothesis past triage due | Create escalation issue and prioritize triage |
| Fix deadline missed | Raise visibility, review scope/mitigations |
| Quarantine nearing expiry | Notify owner + risk reviewer |
| Quarantine expired | Gate restores required coverage / BLOCK |
| Critical outcome observed in quarantine lane | Revoke immediately, assess release impact |
| Test renamed/deleted while quarantine remains | Catalog consistency failure |
| Owner changed teams/left | Reassign + handoff, preserve audit trail |

### 16.2. Evidence-Backed Handoffs

A clean handoff from Order to Platform includes `testRunId`, SHAs, JUnit XML, Testcontainers versions, Kafka assignment timelines, reproduction rates, and hypotheses. Once handed off, Platform fixes infra while Order continues tracking coverage reinstatement—preventing the trap where both sides assume the other owns the finish line.

### 16.3. When the Primary Owner Is Away

Registries need backups/rotations. Out-of-hours urgency must reflect risk tier; never page engineers at night for low-risk test issues. Critical safety failures may follow dedicated incident rotations. SLAs must align with working schedules and genuine severity.

## 17. A Ticket Complete Enough for Another Team to Take Over

Ticket template:

~~~text
Title: [IT-QUARANTINE][HIGH] order-event-consumer-it intermittent
Issue: ENG-842
Service: VALIDATION_TESTING_SCOPE_INTEGRATION_TEST
Logical Test: order-event-consumer-it
Primary Owner: Orders
Supporting Owner: Messaging Platform
Risk IDs: R-MSG-001, R-ORD-002
First Failed Run: CI-32481 / commit abc1234
Affected Lane: pull-request/messaging-it
Expected: order CONFIRMED with processed event E
Observed: order PENDING, consumer ledger absent
Failure Class: INVESTIGATING
Evidence: sanitized JUnit XML + Kafka assignment + Postgres snapshot
Hypothesis: listener assigned after event publish
Reproduction: 3 intermittent failures / 30 comparable runs
Mitigation: isolated consumer smoke remains required
Quarantine: REQUESTED (not yet active)
Triage Due UTC: 2026-12-13T12:00:00Z
Fix Due UTC: 2026-12-17T12:00:00Z
Expiry UTC: 2026-12-19T00:00:00Z
Exit Criteria: run on same SHA/config; isolate both test and full suite;
               no missing critical coverage; policy validator PASS
~~~

### 17.1. Additional Useful Fields

- Links to fix PR, test-owner reviewer, code owner.
- Target start/completion dates and flake trends.
- Runner OS/JDK/container image digests and DB migration state.
- Exact test selectors/profiles to reproduce.
- Impact on `main`/release and dependent services.
- Last failed run and most recent passing run, not merely latest success.
- Timeline of approvals, waivers, and reassignments.

### 17.2. Never Replace Tickets with Code Comments

~~~java
@Disabled("flaky, TODO fix later")
~~~

This has no owner, issue, expiry, risk, or automated enforcement. Code comments provide local context, while registries, tickets, and CI policies enforce deadlines. When `@Disabled` must exist temporarily, jobs must cross-check the active registry so disabled tests never vanish silently from reports.

### 17.3. Tickets Must Separate Observations from Unproven Causes

`Observed: consumer ledger absent` is an observation. `Hypothesis: listener not assigned before publish` is a hypothesis. Until confirmed, never write "Kafka bug" as established fact and route the ticket to the wrong team.

## 18. JUnit 5: Do Not Use `@Disabled` as a Primary Governance Tool

A tempting yet hazardous shortcut:

~~~java
@Disabled("Flaky Kafka test. Fix later.")
class OrderEventIT {
    @Test
    void processesOrderEvent() { /* ... */ }
}
~~~

`@Disabled` stops the test across all lanes; without catalog entries and expiry dates, it can stay dead forever. JUnit XML may mark `SKIPPED`, or omit the row entirely if runners skip discovery.

### 18.1. Tags Are Metadata, Not Waivers

~~~java
@Tag("integration")
@Tag("messaging")
class OrderEventIT {

    @Test
    void processesOrderEvent() {
        // Real Kafka and PostgreSQL; verify committed business effect.
    }
}
~~~

`@Tag` aids grouping; **quarantine must be governed by a trusted registry** keyed on logical test ID, stage, risk tier, and expiry. Simply dropping `@Tag("quarantined")` on a class and excluding that tag from required suites lets any PR author bypass quality gates unilaterally.

### 18.2. Do Not Exclude a Whole Group Because One Method Flakes

Configuring Maven Failsafe to exclude `messaging` to silence `OrderEventIT.processesOrderEvent` silently drops healthy Kafka tests too. Scope quarantines to exact stable logical IDs or specific methods when needed, using exact runner selectors and **verifying executed IDs** so entire classes or domains never slip out.

### 18.3. JUnit Extensions Aid Reporting, Not Waiver Governance

A `TestWatcher` or JUnit Platform listener can capture failure/trace metadata. Watch out for callback ordering relative to `@AfterEach`, which might clean data before capture; place read-only capture hooks before teardown. Ownership, approvals, and deadlines belong in registries/policies rather than scattered custom annotations.

### 18.4. Same Tag Does Not Mean Same Risk

`@Tag("integration")` on `PaymentIdempotencyIT` and `OrderProjectionIT` does not equalize their safety risks. Gates must consult the risk catalog and business oracles rather than letting one tag-level waiver cover unrelated risks.

## 19. Maven Failsafe and Gradle: Required Lane vs Quarantine Lane

An operational lane layout:

| Lane | Test Selection | Gate Policy | Reporting |
| --- | --- | --- | --- |
| `required-it` | Required tests minus valid exclusions | Blocking | Mandatory JUnit XML |
| `quarantine-it` | Exact approved quarantined test IDs | Nonblocking within approved scope | XML + attempts + owners |
| `catalog-validation` | Owners, expiry, risks, ID mappings | Fails on invalid metadata | Validation summary |
| `nightly-full` | Full suite per policy | Alerts + promotion holds as needed | Full JUnit report |
| `recovery-it` | Critical retry, concurrency, migration flows | Blocking when required | Effect evidence |

### 19.1. Do Not Apply `@Disabled` Across Both Lanes

Putting `@Disabled` in source stops the quarantine lane too. Keep tests executable and filter exact IDs via test-selection policy. When environment breakage forces disabling, record missing observation, fallback smoke coverage, and a short deadline—never claim it is still monitored.

### 19.2. Maven Failsafe Must Run the Right Lifecycle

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
    </includes>
    <failIfNoTests>true</failIfNoTests>
  </configuration>
</plugin>
~~~

This is an illustrative `pom.xml` fragment, not a full POM; supply pinned plugin versions, tags/filters, and real includes. Invoke `mvn verify`, not just `integration-test`, because Failsafe's `verify` goal enforces build failure from reports. `failIfNoTests` catches empty required lanes; an **intentionally empty** quarantine lane needs explicit handling without weakening required-lane flags.

### 19.3. Gradle Tasks and Caching

Gradle can use an `integrationTest` task or JVM Test Suites. Verify `--tests` patterns across classes, methods, and parameterized cases per Gradle version. `NO-SOURCE` or `UP-TO-DATE` in a required lane does not prove risk tests executed on the current change; if caching is allowed, verify input/provenance integrity. When verifying flake fixes, force re-execution rather than counting cached PASSes as independent runs.

### 19.4. Quarantine Lanes Must Never Corrupt Main Test Data

Give quarantine lanes isolated `testRunId`s, Kafka topics/groups, Redis key namespaces, schemas/tenants, and Testcontainers lifecycles. A flaky test with shared state can poison the required lane if both touch shared resources.

## 20. Gates Must Reconcile Quarantine Registries Against Actual Test Discovery

Required gate inputs:

~~~text
planned required logical IDs from risk policy
approved active quarantine IDs within stage/ref/time
actual discovered and executed JUnit IDs
skipped, failed, errored and missing test outcomes
job status, report completeness and candidate SHA
risk IDs, tier, owner, mitigation coverage
~~~

Evaluation logic:

~~~text
planned = riskPolicy.required(stage, candidate)
eligible = validateQuarantineRecords(nowUtc, stage, candidate)

if any critical invariant loses mandatory protection:
    return BLOCK

required = planned minus eligible.testIds
assert every required test was discovered and PASSED
assert every eligible quarantine is visible in registry/dashboard
assert quarantine lane ran it OR explicit nonexecution reason exists
assert no unknown SKIPPED required test
assert all required reports/jobs belong to correct candidate
return policy decision with reasons and missing coverage
~~~

### 20.1. Coverage Gaps Stay Visible in Reports

~~~text
Risk R-MSG-001:
  originally required tests: 3
  approved quarantined: 1 (test X)
  alternate smoke: 1
  current risk coverage: MITIGATED_PARTIAL
  owner: messaging-platform
  expiry: 2026-12-19T00:00:00Z
~~~

Never report "3/3 tests pass" when one test left the required set; report **2 pass + 1 quarantined** alongside its mitigation.

### 20.2. Unapproved Skips/Disabled Required Tests Must BLOCK

If `TenantAuthorizationIT` is `@Disabled` without a record, `SKIPPED` is not `PASS`. If the class goes undiscovered, catalog validation must flag the missing required logical ID. A hundred other passing tests cannot compensate for missing cross-tenant protection.

### 20.3. Gates Must Not Self-Modify Policy

Gates may BLOCK, emit reports, and suggest alerts/issues via narrow permissions. They must never extend expirations, reassign owners, or strip exclusions unreviewed. Bot-opened PRs require independent approval workflows.

### 20.4. `continue-on-error` Never Turns Failed Tests Into Passes

A quarantine job with `continue-on-error` lets the workflow advance within approved scope, yet reporters must keep raw JUnit failures intact. Gates must never infer from job success that quarantined tests passed. If critical safety violations surface there, revoke and escalate immediately.

## 21. Policy Validator Using Java `Clock`/`Instant`

A small pure function validates policy constraints cleanly:

~~~java
import java.time.Instant;
import java.util.Set;

record QuarantineDecision(boolean eligible, String code) {}

record QuarantineRule(
    String logicalTestId,
    String severity,
    String approvalState,
    Set<String> stages,
    Instant expiresAtUtc,
    boolean revoked,
    boolean replacementCoverageVerified
) {}

final class QuarantinePolicy {
    static QuarantineDecision evaluate(
            QuarantineRule q, String testId,
            String stage, Instant nowUtc) {

        if (!q.logicalTestId().equals(testId))
            return new QuarantineDecision(false, "WRONG_TEST");
        if (!q.approvalState().equals("APPROVED"))
            return new QuarantineDecision(false, "NOT_APPROVED");
        if (q.revoked())
            return new QuarantineDecision(false, "REVOKED");
        if (!q.stages().contains(stage))
            return new QuarantineDecision(false, "WRONG_STAGE");
        if (!nowUtc.isBefore(q.expiresAtUtc()))
            return new QuarantineDecision(false, "EXPIRED");
        if (q.severity().equals("critical"))
            return new QuarantineDecision(false, "CRITICAL_NOT_WAIVABLE");
        if (!q.replacementCoverageVerified())
            return new QuarantineDecision(false, "MISSING_MITIGATION");

        return new QuarantineDecision(true, "APPROVED_SCOPED");
    }
}
~~~

This is an **intentionally simplified educational example**; it omits authorized-approver validation, trusted risk-catalog lookup, commit SHA matching, target environments, waiver signatures, null checks, and concurrency checks. Production evaluators must look up `severity` from a **trusted risk registry** rather than trusting contributor-edited fields inside waivers.

### 21.1. Unit Testing the Expiry Boundary

~~~java
Instant expiry =
    Instant.parse("2026-12-20T00:00:00Z");

// Assume q is valid: correct testId, stage, medium risk,
// approved, not revoked, replacement coverage verified.
assertThat(QuarantinePolicy.evaluate(
    q, "order-event-consumer-it", "pull-request",
    expiry.minusMillis(1)).eligible()).isTrue();

assertThat(QuarantinePolicy.evaluate(
    q, "order-event-consumer-it", "pull-request",
    expiry).eligible()).isFalse();
~~~

No `Thread.sleep` needed; `Clock.fixed`/`Instant` makes boundary tests deterministic.

### 21.2. Test Conditions Table

| Rule State | Tier | Expiry | Scope | Mitigation | Expected |
| --- | --- | --- | --- | --- | --- |
| APPROVED | medium | Future | Match | Verified | Eligible |
| REQUESTED | medium | Future | Match | Verified | Reject |
| APPROVED | critical | Future | Match | Verified | Reject per policy |
| APPROVED | medium | Past | Match | Verified | Reject |
| APPROVED | medium | Future | Wrong stage | Verified | Reject |
| APPROVED | medium | Future | Match | Missing | Reject |
| APPROVED revoked | medium | Future | Match | Verified | Reject |

### 21.3. Malformed Registries Fail Closed

Missing expiries, owners, tiers, or schema versions must never be treated as active waivers. Validators should fail policy evaluation; if affected critical tests lack evidence, BLOCK.

## 22. CI Workflow: Owner Catalog, Required Suite, and Quarantine Suite

Illustrative GitHub Actions structure:

~~~yaml
name: integration-test-maintenance

on:
  pull_request:
    branches: [main]
  merge_group:
    types: [checks_requested]
  schedule:
    - cron: "21 3 * * *"
  workflow_dispatch:

permissions:
  contents: read

jobs:
  catalog-check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Validate ownership and quarantine expiry
        run: ./ci/validate-it-ownership.sh

  required-it:
    needs: catalog-check
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Run required integration tests
        run: ./mvnw -B -ntp verify -Pci-required-it
      - name: Upload JUnit reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: required-it-${{ github.run_id }}
          path: "**/target/failsafe-reports/TEST-*.xml"
          if-no-files-found: warn

  quarantine-it:
    needs: catalog-check
    runs-on: ubuntu-latest
    continue-on-error: true
    steps:
      - uses: actions/checkout@v4
      - name: Run active approved quarantines
        run: ./ci/run-active-quarantined-tests.sh
      - name: Upload quarantine reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: quarantine-it-${{ github.run_id }}
          path: "**/target/quarantine-reports/**"
          if-no-files-found: warn

  integration-gate:
    if: ${{ always() }}
    needs: [catalog-check, required-it, quarantine-it]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Evaluate risk and exception policy
        env:
          CATALOG_RESULT: ${{ needs.catalog-check.result }}
          REQUIRED_RESULT: ${{ needs.required-it.result }}
          QUARANTINE_RESULT: ${{ needs.quarantine-it.result }}
        run: ./ci/evaluate-it-maintenance-gate.sh
~~~

**This template is not a copy-paste production workflow.** The scripts and Maven profiles are illustrative and must be implemented, tested, and wired to real report downloads and CI metadata. A production gate must parse JUnit XML, expected logical test IDs, candidate SHA, risk tiers, expiry, approvals, and job/shard completeness. `continue-on-error` on the quarantine job can decouple job status from raw test outcomes. `if: always()` does not guarantee execution if the entire workflow is cancelled or a runner crashes; required checks must succeed on the exact commit/ref.

### 22.1. Required Lanes Must Not Rely Solely on Self-Edited Profiles

If a PR can edit `-Pci-required-it` to exclude critical tests, green builds cannot be trusted. Trusted policy/selection manifests must reconcile planned IDs against actually discovered/executed IDs; profile edits require protected review and guards.

### 22.2. Catalog Validation Still Needs Clear Decisions on Docs-Only PRs

A docs-only PR may have approved IT skipping, yet required checks still need explicit decisions. If path filters leave checks pending or skip catalog checks, adjust triggers or required-status rules rather than equating "no failing tests ran" with PASS.

### 22.3. Nonblocking Lanes Still Require Accountability

`quarantine-it` failures must appear on dashboards, linked tickets, and owner alerts—never left rotting in artifacts until someone remembers to look. Rising risk or critical side effects require immediate escalation/revocation.

### 22.4. Secrets and Runner Isolation

Untrusted PRs must never run with production tokens, staging passwords, or permissions to alter registries/approvals. CI jobs mounting Docker sockets for Testcontainers require threat modeling and ephemeral runners; trusted policy evaluation and release approvals belong in separate privilege boundaries.

## 23. Issue Tracker Synchronization and Automated Routing

Automation ensures **no failure goes unowned**, without auto-approving quarantines.

~~~text
On first failed logical test ID:
    locate ownerTeam from trusted catalog
    open issue with first-failure evidence
    assign available primary/backup
    set triage due time based on risk policy
    notify owner and track acknowledgement

On repeated failure:
    append runId/SHA/evidence, update observed frequency
    do not erase first failure or reset age
    escalate if severity or deadline breached

On candidate quarantine:
    create REQUESTED record
    notify independent reviewer
    do not activate exclusion until approved + validated

On fix verification:
    close quarantine scope and restore required selection
    archive audit record, close issue after stability check
~~~

### 23.1. Deduplicate Keys by Logical ID and Root-Cause Cluster

`repo + logicalTestId + rootCauseCluster` works better than class names alone; one test can suffer two independent failure modes. If a CI run retries 4 times, avoid opening 4 tickets for one cause while still preserving attempt history. Conversely, never lump unrelated timeouts together when evidence differs.

### 23.2. Bots Are Not Authorized Reviewers

Bots can populate test IDs, owners, first runs, catalog severities, and due dates. Bots open `REQUESTED` records and draft PRs; authorized human roles perform approvals. Bots must never auto-extend expirations to make KPIs look prettier.

### 23.3. Issue Tracker Outages Must Not Alter Outcomes

If the ticket API returns 503, the primary test failure remains. Report the tracking failure and retry safely with backoff; when policy requires an audit ticket before granting waivers, never activate a waiver if ticket persistence failed.

### 23.4. Restrict Sensitive Data Inside Tickets

Issue trackers usually have broader visibility than CI logs. Include only test IDs, safe event IDs, sanitized summaries, and links to access-controlled evidence. Never paste raw Authorization headers, customer data, card details, or Kafka payloads.

## 24. Exit Criteria: When Can a Test Return to the Required Gate?

Quarantine requires exit criteria stronger than "fixed":

1. Root cause backed by evidence, or hypothesis verified via fault injection/traces.
2. Proper fix applied to application, test, fixture, or infrastructure.
3. Regression oracle protects the original invariant.
4. Test actually executes under the exact JUnit/Failsafe/Gradle selectors.
5. Isolated runs establish the baseline.
6. Impacted/full/parallel suite runs confirm no hidden shared-state bugs.
7. Sufficient comparable CI runs pass per risk policy, excluding cached results.
8. Spring TestContext/Testcontainers lifecycles and cleanup leave zero late writes.
9. Risk owner confirms restored coverage and reviewer approves closing the waiver.
10. Exclusion removed from required lanes and CI passes on fresh candidate builds.

### 24.1. Passing N Runs Does Not Prove Zero Flakiness

Requiring 20 consecutive PASSes is a pragmatic heuristic, not proof—a 1/200 race easily passes 20 times. Combine **fixing the causal mechanism + a deterministic reproduction scenario + repeated suite runs** rather than counting green runs alone.

### 24.2. Isolated-Only Passes Can Mislead

Shared Kafka groups or Redis namespaces often fail only in parallel suites. After fixing, run under real concurrency with unique IDs and readiness checks; running one class 10 times solo and re-enabling risks failing immediately on `main`.

### 24.3. Resolved Means Coverage Is Restored

An engineering ticket may close when the fix PR merges, yet the quarantine record remains open until `verificationCompletedAtUtc` and selector removal. While the test stays excluded or disabled, risk protection is still missing.

### 24.4. Retain History to Spot Recurrences

Do not delete record `Q` right after fixing. Transition it to `ARCHIVED`/`RESOLVED` preserving `firstFailedAt`, dates, approver, fix PR, verification runs, and original cause. If it breaks again later, dashboards surface recurrence by logical ID even across package moves.

## 25. Metrics That Drive Owner Action Instead of Vanity KPIs

| Metric | What to Read |
| --- | --- |
| Required tests without owners | Target 0 |
| Active quarantines by severity | Are any critical exceptions violating policy? |
| Quarantine age p50/p95 | Oldest lingering debt |
| Overdue triage/fix/expiry | Immediate escalation queue |
| Time to acknowledge | Owner/backup routing effectiveness |
| Time to root cause | Sufficiency of captured evidence |
| Time to restore coverage | Duration of missing protection |
| Flaky first-failure rate | True test/environment stability |
| Failure recurrence | Were root causes actually fixed? |
| Critical risk evidence completeness | Are gates verifying all mandatory invariants? |
| Rerun CI minutes | Compute cost of flakiness |
| Missed schedules/alerts | Are failures going unseen? |

### 25.1. Do Not Reward Low Quarantine Counts by Deleting Tests

If the KPI is simply "number of quarantined tests," teams may delete tests or apply `@Disabled` off the catalog. Pair dashboards with total test inventory, disabled/removed counts, JUnit executed counts, and risk coverage. The real goal is cutting **unprotected risk**, not ticket counts.

### 25.2. Incident Age Never Resets on Reassignment

`firstFailureAt` anchors incident age; reassigning owners, approving waivers, or moving teams never resets it. Track revised deadlines separately while retaining original SLA breaches.

### 25.3. Use Honest Denominators

`quarantineRate = activeQuarantines / knownIntegrationTests` drops artificially if teams add trivial noncritical tests. Pair it with risk-weighted gaps and missing critical logical IDs. Never claim quality improved from a falling ratio alone.

### 25.4. Minimum Dashboard Fields

Display test ID, service/chapter, owner/backup, severity, CI lane, issue, state, first/last fail, triage due, fix due, expiry UTC, days overdue, mitigation, and re-enable PR. Every cell should link straight to evidence or accountable owners rather than decorative charts.

## 26. Case Study: Flaky Kafka Test from Listener Assignment Race

A PR updates Kafka consumer serialization; CI reports:

~~~text
Test: OrderEventIT.processesOrderEvent
Logical ID: order-event-consumer-it
Risk: R-MSG-001 (high)
First failed SHA: abc123
Observed: order PENDING after 12 seconds
Broker: producer ACK offset=42
Consumer group: no assigned partitions at send time
DB processed_events for E: absent
Attempt 2 on same SHA: PASS
~~~

### 26.1. Step 1 — Owner Intake and Classification

Catalog lists `ownerTeam=orders`, backup `messaging-platform`. CI opens a ticket with first failure, test ID, SHA, Docker/Testcontainers/Kafka versions, and correlation IDs. Order team acknowledges within SLA without labeling it a definite "Kafka bug"; hypothesis is an unready consumer when the producer sent.

### 26.2. Step 2 — Testing the Causal Hypothesis

The owner runs the scenario repeatedly on the exact SHA and container version. Adding a test-only readiness barrier awaiting listener assignment and inspecting committed positions, plus reviewing Spring context lifecycles and shared consumer groups, confirms timing dependency; match against failure timelines and add a test proving events are not dropped.

Never attach a test `KafkaConsumer` inside the **same consumer group**, as it triggers rebalances itself. Use read-only `AdminClient` or application readiness callbacks to inspect assignments and committed offsets. Never make `Thread.sleep(5000)` the main fix.

### 26.3. Step 3 — Evaluating Quarantine While a PR Is Blocked

If high-risk with active uncertainty, a time-bounded quarantine may be `REQUESTED` strictly for that logical ID on the PR lane, provided:

- Outbox transaction IT remains required.
- Standalone consumer replay smoke IT still checks business effects.
- `main`/merge-group/release policies are reviewed separately.
- Owner/backup, first evidence, deadlines, and UTC expiry are filled in.
- An independent risk reviewer approves.

If these conditions are missing, the gate stays BLOCKed. Never slap on `@Disabled` simply because attempt 2 passed.

### 26.4. Step 4 — Fix, Verify, and Re-Enable

Fix test setup: wait for listener readiness before emitting, isolate consumer groups per `testRunId`, and commit fixtures before triggering. Verify across isolated runs and the full parallel suite; JUnit XML must prove execution and PASS, not just outer exit code. Remove the exact exclusion and mark the record `RESOLVED` with verification run links.

### 26.5. If Investigation Uncovers a Different Business Bug

Suppose the consumer actually received the event yet rolled back on an exception due to a missing unique idempotency key; that is a business regression, not mere readiness. Reclassify root cause and risk, revoke quarantine if needed, hand remediation to the domain owner, and block release per safety policy. **Processes must allow updating hypotheses without dropping accountability.**

## 27. Anti-Patterns and Fixes

| Anti-Pattern | Consequence | Replacement |
| --- | --- | --- |
| "Flaky, rerun passed" then close issue | Loses first failure | Preserve evidence, triage root cause |
| No owner | Alerts ignored | Catalog primary + backup |
| Assign owner by last committer | Blame culture / wrong domain | Accountable owner per invariant |
| Ticket without deadlines | Infinite debt | Triage/fix/verify/expiry timestamps |
| Deadline says "ASAP" | Unmeasurable SLA, no auto-alerts | UTC due dates and policy calendar |
| Nightly auto-renewal of quarantines | Permanent coverage hole | Hard expiry, independent reapproval |
| `@Disabled` without issue/expiry | Test disappears | Registry + quarantine lane |
| Exclude entire `messaging` tag | Drops healthy tests | Exact logical IDs |
| Critical test quarantined without replacement | Safety regressions escape | BLOCK and risk-owner governance |
| Reassign owner and reset age | Masks SLA breaches | Preserve firstSeen/previous due |
| Unmonitored quarantine lane | Nonblocking = forgotten | Owner alerts and dashboards |
| Count rerun PASS as 5 independent green runs | False confidence | Comparable runs + attempt history |
| Verify isolated only | Shared-state flakiness returns | Parallel/full-suite verification |
| `minExecuted>0` instead of exact IDs | One passing test masks missing critical ones | Risk-to-test catalog |
| Missing report with outer job SUCCESS | False green | XML/completeness validation |
| PR waiver leaks to release | Overbroad scope | Stage/ref/env/expiry enforcement |
| Dashboard rewards low quarantine count | Incentivizes deleting tests | Coverage + disabled inventory |
| Tokens/PII in tickets | Data leak | Sanitized artifacts and ACLs |
| Rely on `container.isRunning()` | Confuses startup with readiness | Check migrations/assignments |
| Missing Redis key claimed as uncommitted order | Wrong source of truth | DB + projection version |
| Kafka ACK claimed as event processed | Confuses transport with business | Consumer ledger + DB effect |
| Observer Kafka consumer in same group | Triggers test flakiness | `AdminClient` / independent observer |
| Cleanup before evidence capture | Destroys root cause | Capture on failure before teardown |
| Bot auto-approves quarantines | Breaks separation of duties | Independent reviewer + audit |
| Expiry checked only nightly | Expired waivers slip through mid-day | Enforce in required gate and schedule |
| Downgrade risk tier when tests fail | Hollows out policy | Protected policy reviews |

### 27.1. Never Turn Ownership Into Blame Metrics

A test owner *coordinates* diagnosis, not necessarily having authored the regression. Using ownership to penalize individuals drives teams to hide flakiness, delete tests, or dodge reviews. Measure time-to-restore coverage and root-cause quality rather than "who broke the build."

### 27.2. Never React to Every Flake by Raising Deadlines

A 12-second timeout may be too short on an overloaded CI runner, yet before increasing it, separate startup budgets, measure p95/p99 latencies, and check transaction visibility, Kafka assignments, and Redis caches. If an event was dropped, waiting longer helps nothing and merely slows feedback.

### 27.3. Deadlines Are Not "Self-Fixing" Policies

Deadlines work only with assignees, engineering capacity, mitigations, alerts, escalations, and gate enforcement. An overdue high-risk test with zero allocated time will not fix itself after 20 bot pings. Escalation exists to drive priority and staffing decisions.

## 28. Phased Team Rollout

### Phase A — Inventory Without Blocking Too Early

- Inventory all integration tests, tags/classes, and actual executed counts.
- Assign primary owners, backups, risk IDs/tiers, and boundaries.
- Reconcile JUnit XML against the catalog to find disabled/missing tests.
- Capture first-failure evidence/CI links and start tracking flake rates.
- Establish baselines for unowned tests, SLA breaches, and quarantine debt.

### Phase B — Ticket Routing and Triage Operations

- Auto-route alerts from the catalog and deduplicate issues.
- Define acknowledge/triage/fix/verify deadlines by tier.
- Capture bounded evidence from PostgreSQL, Kafka, Redis, Testcontainers, and HTTP stubs.
- Enforce backup/escalation when primary owners miss acknowledgement.
- Review root causes and test isolation instead of using reruns as fixes.

### Phase C — Quarantine Policy with Hard Expiry

- Enforce stable logical IDs and scoped records.
- Require independent risk-owner/quality reviews for mitigations and approvals.
- Enforce UTC expiry and required coverage directly inside CI gates.
- Run nonblocking quarantine lanes within narrow scopes with owner alerts.
- Block critical gaps violating policy.

### Phase D — Automation and System Hardening

- Add scheduled expiry reminders and escalations.
- Unit-test quarantine policy validators and boundary dates.
- Rehearse missing reports, zero executed tests, disabled tests, and expired waivers.
- Bind GitHub/GitLab/Jenkins required checks to exact refs.
- Gate releases on verified artifact SHAs, digests, and risk checks.

### Phase E — Data-Driven Continuous Improvement

- Track time-to-triage, time-to-root-cause, time-to-restore, and p95 quarantine age.
- Prioritize test groups with the largest risk-weighted coverage gaps.
- Measure CI resource contention and eliminate flakes via isolation and readiness.
- Archive expired/verified waivers cleanly once checks pass.
- Review catalogs whenever architectures, owners, chapters, or release cadences change.

### 28.1. Do Not Roll Out Everything at Once

A monorepo with 2,000 integration tests may lack stable IDs initially; start by building the catalog from discovery and mapping critical risks, then enforce validation incrementally. During transition, report coverage gaps and shadow-policy results honestly rather than claiming full governance from a dashboard alone.

### 28.2. Success Criteria

Zero unowned required tests; zero quarantines without expiry; every `ACTIVE` record has an owner, issue, reviewer, and mitigation; expired quarantines BLOCK gates per policy; first-failure artifacts are preserved; tests reinstate after verified fixes. Above all, critical risks never lose protection simply because CI saw too much red.

## 29. Practice Exercises

These exercises fit a hypothetical Spring Boot/JUnit repository with PostgreSQL Testcontainer, Kafka, Redis, and an HTTP payment simulator. No production credentials or live external calls are needed. Each solution should provide **both a governance decision and supporting evidence**, not just "quarantine or not."

### Exercise 1 — Failing Test with No Owner

`OrderEventIT` repeatedly fails on PRs; `CODEOWNERS` lists only broad file globs and nobody claims the ticket.

**Task:** design `primaryOwner`, `backupOwner`, risk owner, and actions when acknowledgement misses SLA.

**Hint:** one accountable owner by test ID; backup escalation rather than blaming stack-trace committers.

### Exercise 2 — Critical Payment Test Passes on Rerun

`PaymentIdempotencyIT` showed two provider charges on attempt 1; rerunning the same SHA passes.

**Task:** may you quarantine to unblock the PR? Distinguish flakiness from a safety regression.

**Hint:** preserve attempt-1 provider ledger and critical risk; passing reruns never erase business violations; BLOCK per policy.

### Exercise 3 — Kafka Assignment Race

Test times out in `PENDING` after 12s; producer ACK succeeded yet the consumer group had no assigned partitions at send time.

**Task:** write the observation timeline, hypothesis, and proposed fix.

**Hint:** await listener assignment/position; avoid same-group observer consumers; do not merely raise timeouts.

### Exercise 4 — Indefinite `@Disabled`

A test carries `@Disabled("flaky")` from six months ago with no ticket or expiry.

**Task:** how must the catalog and gate treat it?

**Hint:** missing required evidence; fail validation if critical; assign owner/ticket and triage instead of treating it as approved quarantine.

### Exercise 5 — Quarantined in PR Yet Excluded in Release

A record with `stages=[pull-request]` is active; the release pipeline sees the test unexecuted.

**Task:** may the release gate reuse the PR waiver?

**Hint:** no, stage mismatch; enforce required evidence or formal review per release policy.

### Exercise 6 — Expiry Clock Boundary

Expiry is `2026-12-20T00:00:00Z`.

**Task:** evaluate eligibility at `23:59:59.999Z` and exactly `00:00:00Z`, and write a Java unit test.

**Hint:** `Instant.isBefore(expiry)`; inject `Clock`, no sleep.

### Exercise 7 — Ambiguous "Tomorrow" SLA

A high-risk ticket is assigned Friday evening with deadline "tomorrow."

**Task:** define business-day vs 24-hour calendars, timezones, and escalation rules.

**Hint:** UTC/calendar policy and explicit due types; critical issues may run continuously.

### Exercise 8 — Reassigning Owners to Dodge Overdue Metrics

An issue 3 days overdue moves from Order to Platform and the system resets `firstFailureAt`.

**Task:** identify the metric flaw and how to preserve accountability.

**Hint:** retain `firstSeen` and `previousDue`; include evidence and old/new assignees in handoffs.

### Exercise 9 — Retries Do Not Equal Double Charges

The HTTP payment stub logs 3 requests yet 1 successful charge due to the idempotency key.

**Task:** what should the test report record, and was the risk violated?

**Hint:** separate `requestAttempts` from provider business effects; never infer double charges purely from HTTP attempt count.

### Exercise 10 — Missing Report in the Quarantine Lane

`quarantine-it` runs yet the runner OOMs before uploading XML.

**Task:** how should dashboards report it, and may the required gate pass?

**Hint:** `REPORT_MISSING`/`INFRA_FAILED` for the quarantine lane; gate follows per-stage policy without faking PASS. If required evidence is missing, BLOCK.

### Exercise 11 — Quarantine Request Lacking Mitigation

High-risk `OrderConsumerReplayIT` flakes; the record has owner and expiry yet zero replacement tests or recovery plans.

**Task:** approve or reject?

**Hint:** reject and request mitigation; missing business protection cannot be waived silently.

### Exercise 12 — One `@Tag` Sweeping Too Many Tests

A team proposes excluding `@Tag("messaging")` to isolate one flaky test.

**Task:** explain the risk and the proper filtering mechanism.

**Hint:** stable logical IDs and exact method/class selectors with discovery reconciliation; never drop an entire domain.

### Exercise 13 — Quarantine Lane Turning Red Unnoticed

A nonblocking test fails nightly for 10 straight days with zero ticket updates.

**Task:** design alerts and escalations.

**Hint:** owner + backup notifications, first/last failures, overdue fix/expiry alerts, prominent dashboard visibility.

### Exercise 14 — Re-Enabling After a Fix

The fix PR merges; the test passes 10 times isolated yet fails in the parallel suite.

**Task:** can the quarantine be closed?

**Hint:** no, because full/parallel suite exit criteria failed; investigate shared state and test ownership.

### Exercise 15 — Uncommitted Spring `@Transactional` Fixture

A `@Transactional` test seeds an order and emits a Kafka event; the listener cannot see the row.

**Task:** does the root cause lie in tests or production, and how do you fix it?

**Hint:** commit fixtures before triggering via API/`TransactionTemplate`; triage should not blame Docker generically.

### Exercise 16 — Stale Redis Cache

PostgreSQL order is `CONFIRMED` v3 while Redis still holds v2 after 3 seconds; convergence SLA is 5 seconds.

**Task:** did the assertion genuinely fail the contract, and what evidence should be captured?

**Hint:** bounded await up to deadline with per-source timestamps/versions; do not declare a regression at second 3.

### Exercise 17 — Owner on Leave

A critical test fails while the primary owner is offline and no backup is listed.

**Task:** fix the registry and routing design.

**Hint:** team/rotation backups, severity-based incident escalation, explicit coverage ownership.

### Exercise 18 — Wrong Environment Quarantine

A test flakes only on Windows while Linux CI is stable; waiver scope is `platforms=[windows]`.

**Task:** may Linux PRs skip the test?

**Hint:** no; enforce exact platform/stage matching so Linux keeps the test required.

### Exercise 19 — Author Self-Approving Their Own Waiver

A feature author edits code and writes `approvedByRole=quality-owner` into the YAML.

**Task:** prevent privilege escalation.

**Hint:** trusted approval sources, signatures/role checks, protected policy files, independent reviewers.

### Exercise 20 — Clarifying Ownership of Shared Infra Bugs

`OrderEventIT` fails from a shared Kafka Testcontainers startup bug; Order wants to close its ticket and hand it off to Platform.

**Task:** hand off without losing test coverage tracking.

**Hint:** Platform owns infra remediation while Orders remains accountable test owner until reinstated; link tickets and preserve dates.

### Exercise 21 — SLA Metrics Creating Perverse Incentives

Dashboards measure only days from issue creation to closure; tests failed 8 days before tickets were filed.

**Task:** define better metrics.

**Hint:** `firstFailedAt` → ack/triage/verified restore; track both revised deadlines and original breaches.

### Exercise 22 — Missed Nightly Scans

Scheduled quarantine scans fail to run for 4 days; expired waivers still display as active on dashboards.

**Task:** how should expiry architecture survive missed schedules?

**Hint:** enforce validation directly inside required CI gates; daily scans trigger alerts, never act as the sole enforcer.

### Exercise 23 — Renamed Test

`OrderEventIT` moves packages while keeping its logical ID; the quarantine record still references the old class.

**Task:** detect the mapping error.

**Hint:** reconcile catalog against JUnit discovery; never silently drop missing classes.

### Exercise 24 — Designing a Weekly Report

A project has 12 quarantines, 3 overdue, 2 high-risk, and 1 unowned test.

**Task:** design the dashboard summary and priority actions.

**Hint:** unowned required tests are urgent, followed by overdue/high-risk items; show risk coverage and re-enable plans.

### Exercise 25 — Quality Gate Green When a Critical Test Skips

JUnit XML reports `skipped=1`, `failures=0` for `TenantAuthorizationIT`; outer build exits 0.

**Task:** what code must the gate return?

**Hint:** `REQUIRED_TEST_NOT_EXECUTED`/`CRITICAL_COVERAGE_MISSING`; never treat `failures=0` as PASS.

### Exercise 26 — Building a Complete Quarantine Record

You receive an email: "Kafka flaky, disable for a few days."

**Task:** convert into a valid record with minimum fields and approval states.

**Hint:** logical test, owner, risk, evidence, scope, first failure, mitigation, reviewer, three due dates, expiry, nonblocking lane.

### Exercise 27 — Quarantine Expiring Right as a PR Starts

A PR starts tests at 23:50Z and the gate evaluates at 00:05Z after a 00:00Z expiry.

**Task:** specify policy timestamps and gate decision.

**Hint:** pick a consistent reference instant—typically validity at gate decision time; never reuse decisions across different SHAs.

### Exercise 28 — Securing CI Artifacts

First-failure evidence leaked JWTs and request bodies containing customer addresses in a public issue.

**Task:** incident response and collector fixes.

**Hint:** revoke/remove exposed data per incident policy, redact/allowlist, tighten access/retention, and use synthetic fixtures.

## 30. Daily and Weekly Operational Playbook

### 30.1. Whenever CI Hits a New Failure

1. Verify test ID and run SHA; preserve first failure.
2. Look up primary/backup owner and risk tier.
3. If a critical safety invariant broke, BLOCK and triage immediately.
4. Classify as functional, test, infra, or unknown using evidence—never guess.
5. Open/update the issue and set acknowledgement/triage deadlines.
6. If quarantine is needed, submit an explicit request with mitigation and approval.
7. Never alter JUnit results or raise timeouts blindly.

### 30.2. Every Business Day

- Audit unowned tests and unacknowledged tickets.
- Check quarantines nearing expiry and overdue triage/fix deadlines.
- Review quarantine-lane failures and new first-failure evidence.
- Verify scheduled jobs actually ran with complete XML reports.
- Escalate high/critical or expired records via defined routes.
- Monitor resource contention driving flakiness.

### 30.3. Every Week

- Review oldest aged quarantines, recurring causes, and owner capacity.
- Reconcile catalogs against JUnit discovery and risk coverage.
- Audit extended waivers, reasons, and residual risks.
- Prioritize early re-enabling once isolated + parallel verification passes.
- Report SLA breaches across both original and revised deadlines.
- Assign concrete actions to every high/critical item rather than just presenting charts.

### 30.4. Before Release

- Confirm all `critical risks` have valid passing integration evidence.
- Confirm PR-scoped quarantines do not leak into release gates.
- Verify zero expired waivers are applied.
- Evaluate exact artifact SHAs, digests, and configurations.
- Never ignore missing infra, 0 executed tests, or disabled required tests.
- Require real approvals and mitigations for any policy-permitted noncritical exceptions.

### 30.5. When Closing an Issue

Close only after verification completes, required lanes are restored, and the risk owner confirms. Archive first-failure evidence, fix PRs, and timeline events; keep watching for recurrence. Merging a code fix while leaving the test excluded does not close the gap—**coverage must be restored**.

## 31. Review Checklist for Ownership, Quarantine, and Deadlines

### 31.1. Ownership and Catalog

- [ ] Every required integration test has a stable logical ID.
- [ ] One primary accountable owner and a backup team/rotation exist.
- [ ] Risk/domain owners are declared separately from test-file owners where needed.
- [ ] Owner teams still exist with valid contact/escalation routes.
- [ ] Test catalogs are version-controlled and reviewed on code changes.
- [ ] Mapping from logical ID to JUnit class/method/tag is reconciled against discovery.
- [ ] Renamed, deleted, and disabled tests have catalog entries.
- [ ] Tests guarding critical risks declare explicit oracles and required stages.
- [ ] `CODEOWNERS` is not used as the sole incident-ownership mechanism.
- [ ] Triage assignees receive full context without hunting for run IDs from scratch.

### 31.2. First-Failure Evidence and Triage

- [ ] First-failure evidence is preserved rather than overwritten by reruns.
- [ ] Commit SHA/ref and CI run/lane/shard IDs are recorded.
- [ ] Risk IDs, expected/actual values, and failure categories are recorded.
- [ ] Safe correlation keys (`testRunId`/`tenantId`/`orderId`/`eventId`) are captured.
- [ ] Read-only DB snapshots query exact keys rather than `SELECT *`.
- [ ] Messaging evidence separates broker ACK from consumer commit.
- [ ] Payment retries separate HTTP attempts from successful charges.
- [ ] Redis absent/stale is distinguished from Redis connection unavailable.
- [ ] Testcontainers running is distinguished from service/listener readiness.
- [ ] Multi-system snapshots record per-source timestamps.
- [ ] Diagnostic collectors create no side effects altering test behavior.
- [ ] Evidence is captured before cleanup where needed.
- [ ] No raw JWTs, secrets, PII, or event payloads appear in tickets/logs.
- [ ] Root-cause hypotheses are kept separate from observed facts.
- [ ] Passing reruns never erase first-failure evidence.

### 31.3. Quarantine Eligibility and Approval

- [ ] Issue, root-cause hypothesis, and observed flake/repro evidence exist.
- [ ] `REQUESTED` quarantines are never treated as `ACTIVE`.
- [ ] An independent reviewer authorized for the risk tier granted approval.
- [ ] Critical safety tests do not lose protection in violation of policy.
- [ ] Mitigation or replacement tests exist when required.
- [ ] Scope narrows strictly to exact test ID, stage, ref, platform, and environment.
- [ ] Entire classes/tags/modules are not excluded for one method unless necessary.
- [ ] Test code stays executable in the quarantine lane where feasible.
- [ ] Quarantine lanes emit XML, actual executed counts, and owner alerts.
- [ ] `@Disabled` never substitutes for registry/waiver governance.
- [ ] JUnit `FAILED` is never rewritten to `PASSED` due to a waiver.
- [ ] Candidate SHA and policy version are verified when applying waivers.
- [ ] Malformed, revoked, expired, or out-of-scope records are rejected.
- [ ] High/critical waivers are never auto-approved by bots.
- [ ] Approval, reapproval, and scope-change histories are retained.

### 31.4. Deadlines, Expiry, and Escalation

- [ ] `firstFailureAtUtc`, `acknowledgedAtUtc`, and triage due dates are recorded.
- [ ] Fix due, verification due, or pre-expiry buffers exist.
- [ ] Expiry is an unambiguous UTC timestamp with timezone/format.
- [ ] Business-day vs 24-hour SLAs are defined by severity.
- [ ] Checkers enforce `now < expiresAtUtc` consistently at boundaries.
- [ ] Expired quarantines become ineligible in required gates automatically.
- [ ] Scheduled scans notify upcoming/overdue records without serving as the sole guard.
- [ ] Owners/backups are alerted when acknowledgements miss deadlines.
- [ ] Escalations trigger when RCA/fix deadlines pass.
- [ ] Reassigning tickets never resets original first failures or SLA breaches.
- [ ] Extensions require justification, approval, and audit—never auto-renewal.
- [ ] Notification outages never extend expirations.
- [ ] Immediate revocation exists when risk severity escalates.
- [ ] Dashboards show overdue days and accountable owners.

### 31.5. CI, Reporting, and Quality Gates

- [ ] Required lanes execute logical tests matching selection manifests.
- [ ] `0 tests executed` never yields PASS on a required lane.
- [ ] Missing shards/XML/reports are never treated as zero failures.
- [ ] `continue-on-error` in quarantine lanes preserves raw test outcomes.
- [ ] CI gates evaluate risk tiers, waiver scopes, and current policy time.
- [ ] PR quarantines do not automatically apply to merge groups, `main`, or releases.
- [ ] Docker/Testcontainers profiles and resources are test-owned.
- [ ] Parallel tests isolate tenants, topics, groups, and Redis keys.
- [ ] Background tasks settle/stop before fixture cleanup.
- [ ] CI artifact retention fits triage needs and data policies.
- [ ] Gates return BLOCK/REVIEW/PASS with explicit reason codes, not just colors.
- [ ] Unowned critical tests constitute governance violations.
- [ ] Selected tests marked `@Disabled` count as missing evidence.
- [ ] Passing reruns on another SHA never replace first failures on the original SHA.
- [ ] Branch protection required checks evaluate the exact target ref/commit.
- [ ] Trusted evaluators are separated from PR-edit permissions where needed.

### 31.6. Restoring Coverage and Tracking Effectiveness

- [ ] Fixes address causal root causes rather than merely bumping timeouts.
- [ ] Regression tests protect original invariants.
- [ ] Real JUnit execution is verified, excluding cached or disabled results.
- [ ] Both isolated and impacted/parallel/full suites pass verification.
- [ ] Required lanes re-enable tests and remove waivers cleanly.
- [ ] Owners/risk reviewers confirm effective coverage is restored.
- [ ] Quarantine records archive with history rather than deleting audit trails.
- [ ] Post-reinstate recurrence monitoring is active.
- [ ] Dashboards surface unowned tests, active/expired quarantines, and ages.
- [ ] Metrics anchor on first failures, preserving original and revised deadlines.
- [ ] Risk-weighted coverage gaps are reported alongside quarantine percentages.
- [ ] Teams are never incentivized to delete tests to improve KPIs.
- [ ] Weekly reviews prioritize the highest-impact items.

## 32. Summary

**Managing ownership, quarantined tests, and remediation deadlines sustains integration test quality over time.** Red integration tests must never linger as unowned noise, and quarantined tests must never vanish from measurement. Make explicit who is accountable for bringing the test back, which risk currently lacks protection, what evidence was observed, and when the exception expires.

An operational model flows: **stable logical test ID → accountable owner/backup/risk owner → first-failure evidence → SLA-bound triage → eligible quarantine request → independent approval with narrow scope → monitored nonblocking quarantine lane → UTC expiry and automated escalation → root-cause fix → isolated + full-suite verification → restored required coverage and archived audit**.

Across JUnit, Spring TestContext, and Testcontainers, curing flakiness requires understanding transaction commits, listener readiness, fixture scoping, Redis namespaces, Kafka consumer groups, and dependency lifecycles. A green rerun never erases a critical failure; `@Disabled` never substitutes for a waiver; expiration never auto-renews; handing off a ticket never erases the accountable coverage owner.

Ultimately, measure success by **time from first failure until the invariant is protected again**—not by closed ticket counts or green pipelines achieved by removing hard tests. Sound maintenance governance lets teams keep shipping at reasonable CI cost while always knowing which risks remain open, who owns them, where the evidence lives, and when quality gates must block.
