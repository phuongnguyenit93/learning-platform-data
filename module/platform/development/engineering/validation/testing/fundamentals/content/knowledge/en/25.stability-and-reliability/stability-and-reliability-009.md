# Separating Test Instability Diagnosis from Product Defect Diagnosis

> **Learning Objectives:** After this lesson, learners can (1) distinguish flaky tests, test harness defects, environmental incidents, and nondeterministic product defects; (2) explain why an intermittent failure can still be a serious product defect; (3) preserve evidence from the first failure before retrying; (4) design controlled reproductions by fixing builds, data, seeds, order, parallelism, and dependencies; (5) interpret outcomes across standalone runs, suite runs, sequential runs, parallel runs, and reordered runs; (6) use logs, traces, correlation IDs, timestamps, and data state to locate root causes; (7) classify outcomes as product defects, test defects, environment issues, data/setup issues, requirement gaps, or unresolved; (8) decide whether to fix, retry, quarantine, and report based on evidence; and (9) monitor suite stability using well-defined metrics.

This lesson belongs to the **Stability and Reliability** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing *error – defect – failure*, *verification – validation*, test levels, and test types to test case design, data/environment preparation, manual vs. automated test selection, defect logging, and risk-based coverage evaluation. This lesson focuses on a common scenario in CI and regression testing: **a test sometimes passes and sometimes fails; the team needs to determine whether the test is unstable or the product is exposing a defect only under certain conditions**.

## 1. An Unstable Failure Is Not Automatically a Flaky Test

When a test fails once and passes on re-run, a common reaction is calling it a flaky test. That label can be premature and dangerous.

An unstable outcome can arise from:
- a test script with improper timing or assertions;
- shared test data or leftover state;
- a resource-starved CI environment;
- an intermittent external dependency;
- test execution order altering conditions;
- a product race condition or load-dependent defect;
- requirements allowing variable output while the test expects a fixed output;
- an imprecise oracle or expected result.

The key point is that **instability describes the execution symptom; it does not yet identify the source causing the symptom**.

A test failing 1 in 100 runs can still expose duplicate payment bugs, data loss, or authorization leaks. If the product contract requires an operation to be safe across all valid requests, even a single violation is evidence requiring investigation.

### 1.1. Distinguishing Concepts

| Concept | Meaning | Example |
|---|---|---|
| Flaky test | Outcomes vary across equivalent builds and conditions, typically due to test/harness or uncontrolled conditions | UI test occasionally clicks before button is ready |
| Test defect | Bug in script, fixture, setup, teardown, assertion, or test framework | Cleanup deletes another worker's record |
| Environment issue | Execution environment fails to meet defined conditions or infrastructure dependency fails | Runner runs out of disk, test database disconnects |
| Data/setup issue | Input data or initial state violates preconditions | Test uses an account locked from a prior run |
| Nondeterministic product defect | Product violates contract only under certain orders, timing, load, or states | Two concurrent requests spend the same balance |
| Requirement/oracle gap | Insufficient basis to determine right output in variable cases | Requirement omits tie-break priority for two simultaneous errors |
| Unknown | Insufficient evidence to conclude | Failure vanishes after logs and state are lost |

### 1.2. A Product Defect May Appear Only Occasionally

Booking system example:
- Two users book the same slot.
- Each request individually succeeds.
- When sent concurrently, both can receive confirmations.
- The database holds only one slot, yet two bookings are marked confirmed.

If the team retries and keeps only the final pass result, a concurrency defect gets masked. Low frequency does not make an invariant violation valid.

Distinguish:
- **Permitted nondeterminism:** the product may return multiple contract-valid results—for instance, sort order when two records tie on score without a defined tie-breaker.
- **Defect nondeterminism:** one observed outcome violates the contract—for instance, accepting two transactions when only one is allowed.
- **Test nondeterminism:** the test fails to control conditions or oracles, evaluating the same behavior differently.

### 1.3. A Passing Retry Is Merely Diagnostic Data

A passing retry tells you the failure did not repeat under those retry conditions. It does NOT prove:
- the product has no defect;
- the first failure was a false alarm;
- the environment is stable;
- the test is reliable;
- the initial data was valid.

Preserve both the first failure and subsequent re-runs, along with execution conditions for each.

## 2. Defining Diagnostic Boundaries

Before re-running, clarify what the test verifies and which components sit inside the conclusion's scope.

Example of an order-creation API test:
- If testing API validation, the database and queue may be required dependencies or substituted depending on test layer.
- If testing transactions between order and inventory, a real database and concurrent behavior may fall inside the scope under test.
- If testing payment provider availability, provider errors may be system results to report rather than mere environmental noise.

You cannot classify an environment issue without knowing whether that dependency is part of the system's contract or SLO.

### 2.1. Restate the Objective and Valid Conditions

Record:
- feature and behavior under test;
- test basis or acceptance criteria;
- inputs and preconditions;
- initial state;
- expected result;
- required or forbidden side effects;
- dependencies and versions;
- environment, config, and load limits;
- concurrency or timing conditions;
- how pass/fail is determined.

If expected results are unclear, mark a requirement/oracle gap. Never tweak expected values to make a test green without a business decision.

### 2.2. Distinguish In-Scope Failures from Out-of-Scope Failures

A test may fail because:
- the product returned a wrong result;
- the test runner failed to start;
- a provider sandbox rejected credentials;
- test data no longer exists;
- CI lacked sufficient memory;
- the test assertion compared the wrong timezone.

Each case requires different handling. If the test verifies provider fault tolerance, a provider timeout can be a valid test input. If the test verifies domain calculations only, a disconnected provider sandbox can be out-of-scope noise.

## 3. Preserving First-Failure Evidence

The first failure often contains the most crucial information. Retries, cleanup, or resets can erase state needed to identify the root cause.

Before re-running, save:
- test name and test ID;
- commit SHA, build number, and artifact version;
- start/end timestamps;
- runner, worker, and parallelism level;
- test order or random seed;
- inputs, fixture ID, and namespace;
- config, feature flags, and dependency versions;
- stdout/stderr, application logs, and test runner logs;
- screenshots, videos, or browser traces if applicable;
- redacted requests/responses;
- correlation ID, trace ID, and event ID;
- relevant database, queue, or resource state;
- retry history and cleanup results.

Never store secrets, tokens, personal data, or sensitive payment data in artifacts. Apply masking and appropriate access controls.

### 3.1. Create a Minimal Evidence Package

A failure record can follow a structure like:

~~~yaml
test:
  id: booking.concurrent-same-slot
  run_id: ci-8421
  attempt: 1
  result: failed
build:
  commit: 4f9a2c1
  artifact: booking-api-2.8.4
environment:
  runner: linux-medium
  workers: 8
  database: postgres-test-16
  timezone: UTC
execution:
  order_seed: 91827
  started_at: "2030-06-30T10:00:00Z"
  duration_ms: 1840
data:
  namespace: run-8421-worker-3
  slot_id: slot-test-77
correlation_ids:
  - req-a81
  - req-b42
failure:
  assertion: "expected one confirmed booking"
  observed: "two confirmed bookings"
artifacts:
  - test-log
  - service-trace
  - database-snapshot-reference
~~~

This is an illustrative example. Adapt fields to your system and omit sensitive data from snapshots/logs.

### 3.2. Do Not Reset Before Capturing State

If the failure involves data or concurrency:
1. keep resources inside a dedicated namespace;
2. read the final state;
3. save relevant events/logs/traces;
4. record whether cleanup ran or not;
5. reset only after evidence has been collected and safety is ensured.

If the test harness cleans up immediately on fail, consider a controlled mode that retains artifacts or snapshots for diagnostic runs.

## 4. Hypothesis-Driven Investigation Process

Never change multiple variables at once. A sound process forms hypotheses, chooses experiments that distinguish them, and records results.

### 4.1. Step 1 – Confirm the Failure Is Real

- Read the assertion and actual result.
- Check whether the test actually executed the intended test case.
- Verify setup completed.
- Verify expected results have a solid basis.
- Check whether exceptions were mistranslated by test frameworks or helpers.
- Inspect whether product state violated an invariant or merely differed in message/log formatting.

If assertions are wrong or expectations invalid, this is a test/oracle issue, not a product defect.

### 4.2. Step 2 – Hold Conditions Constant and Re-Run Controlledly

Re-run with the same:
- commit and artifact;
- inputs and test data;
- seed;
- configuration;
- dependency versions;
- runner class if possible.

Record the attempt number. If conditions cannot be kept identical, document which variables changed.

The goal is seeing whether the failure reproduces under equivalent conditions. Never treat a passing retry as a final conclusion.

### 4.3. Step 3 – Isolate the Test

Run the test alone on clean state and a dedicated namespace.

If the test passes reliably standalone yet fails in the suite, suspect:
- shared mutable state;
- order dependencies;
- overlapping cleanup;
- resource contention;
- global configuration;
- another test mutating data.

If the test still fails standalone with controlled data and environment, continue investigating product behavior, oracles, and dependencies.

### 4.4. Step 4 – Vary One Factor at a Time

Variables to toggle:
- sequential vs. parallel;
- worker count;
- test order;
- shared data vs. dedicated namespace;
- real dependency vs. stub;
- low load vs. high load;
- fixed clock vs. environment clock;
- browser/headless mode;
- network latency or timeouts.

Changing one variable at a time reveals which factor triggers or eliminates the failure. Changing several simultaneously makes results hard to interpret.

### 4.5. Step 5 – Narrow the Scope

- identify adjacent preceding/following tests;
- split the suite into smaller subsets;
- use binary search or test isolation to find the polluting pair;
- reduce request counts while preserving contention;
- shrink inputs;
- retain the seed and timing trigger;
- build a small test reproducing the failure.

A minimal reproducer turns "CI occasionally goes red" into a reviewable scenario.

### 4.6. Step 6 – Classify Based on Evidence

Conclude with one of:
- product defect;
- test defect;
- environment/dependency issue;
- data/setup issue;
- requirement/oracle gap;
- unresolved.

If evidence is insufficient, mark unresolved with hypotheses and next steps. Never force a failure into a bucket just to close a ticket.

## 5. Re-Run Matrix to Distinguish Root Causes

A controlled matrix helps compare conditions. You do not need every combination; select runs with the highest power to separate hypotheses.

| Run | Condition | Failure Suggests |
|---|---|---|
| A. Standalone, clean state | Single test, fresh namespace, same build | Test logic, product behavior, oracle, or dependency |
| B. Standalone, reused state | Single test on prior data/state | Pollution from previous run or setup |
| C. Sequential suite | Full suite, single worker | Order dependency or test pollution |
| D. Parallel suite | Multiple workers, recorded namespaces | Race in test or product, resource contention |
| E. Reversed order | Same test set, different order | Order dependence |
| F. Same seed | Randomized order with fixed seed | Sequence-based reproducibility |
| G. Isolated vs. shared data | Keep other conditions equivalent | Shared data/cleanup or product concurrency |
| H. Stub vs. real dependency | Same inputs and contracts | Adapter, provider, network, or real-semantics bug |

Interpretation:
- A passes, C fails: prioritize investigating order dependencies, shared state, and cleanup.
- C passes, D fails: investigate test races, resource contention, and product races.
- A fails consistently: likely product defect, test defect, or wrong expected result; examine actuals and contracts.
- Stub passes, real dependency fails: check adapters, protocols, credentials, configuration, and provider behavior.
- Only stale state fails: inspect leftover data and idempotency of setup/cleanup.

The matrix yields signals only. Conclusions must rest on logs, state, and observed behavior.

## 6. Identifying Flaky Tests Caused by the Test Harness

The test harness comprises scripts, fixtures, runners, setup, teardown, assertions, helpers, and result collection. Bugs in the harness can make tests fail even when the product works properly.

### 6.1. Timing and Fixed Sleeps

Symptoms:
- clicking before an element is ready;
- short sleeps insufficient when CI slows;
- animations or network requests incomplete;
- reading state before workers finish.

Improvements:
- wait on specific conditions;
- use explicit waits with deadlines;
- wait for required network/state transitions;
- never use fixed sleeps as proof of completion;
- record final state on timeout.

### 6.2. Selectors and UI Observation

Symptoms:
- DOM-position-based selectors;
- multiple elements sharing identical text;
- clicking the wrong element;
- screenshots changing across fonts or viewports;
- animations shifting coordinates.

Improvements:
- locators by role, label, or stable test ID;
- verify elements are visible/enabled before interacting;
- control viewports and locales;
- wait for UI state readiness;
- separate visual review from functional assertions when appropriate.

### 6.3. Shared State in Tests

Symptoms:
- shared accounts, emails, order IDs, or slots;
- shared cache keys;
- global queue purges;
- modifying global timezone/feature flags;
- cleanup deleting data not owned by the test.

Improvements:
- unique IDs/namespaces per run/worker/test;
- independent fixtures;
- ownership-based cleanup;
- never share mutable objects;
- test standalone and reversed execution.

### 6.4. Randomness and Unreproducible Data

Symptoms:
- tests generating random data without saving seeds;
- data fetched from changing public APIs;
- reliance on current date;
- hard-coded IDs or timestamps;
- collection orders not guaranteed by contract.

Improvements:
- recordable seeds;
- versioned fixtures;
- fake clocks;
- sorting by key only when the contract requires deterministic ordering;
- save generated inputs to reproduce failures.

### 6.5. Weak Assertions or Wrong Oracles

Symptoms:
- checking only HTTP 200 without verifying state;
- accepting overly wide tolerances;
- comparing timestamps as strings;
- deriving expected values from the output under test;
- catching all exceptions and checking only `false`.

Improvements:
- independent expectations;
- assertions tied to business invariants;
- checking side effects;
- explicit units and tolerances;
- distinguishing error types;
- failure messages containing actual/expected.

## 7. Identifying Nondeterministic Product Defects

A product can fail only under rare conditions. It is still a defect if output violates the contract.

### 7.1. Race Conditions

Example:
1. Request A reads balance 100.
2. Request B reads balance 100.
3. A debits 80 and writes balance 20.
4. B also debits 80 from its stale snapshot.
5. Both transactions succeed.

If the invariant states balance must stay non-negative and total debits cannot exceed available balance, the final state is a defect even if triggered only under concurrency.

Investigation steps:
- use barriers to synchronize two requests;
- keep distinct correlation IDs;
- save traces and database state;
- inspect transactions/isolation/locking;
- repeat in a controlled manner;
- assert invariants after all requests finish.

### 7.2. Retries and Idempotency

A timed-out request may have been processed by the server while the response was lost. Client retries:
- if idempotency works, only one transaction is recorded;
- if not, two charges or two bookings can be created.

Tests should simulate timeouts at various points:
- before server receives request;
- after server commit but before response;
- while callbacks arrive;
- during concurrent retries.

If the contract requires idempotency, duplicate side effects are a product defect.

### 7.3. Eventual Consistency

A record may not appear immediately in a read model after a command succeeds. That is not automatically a defect if the contract allows lag.

Verify:
- authoritative state;
- consistency SLA or deadline;
- event publication;
- consumer processing;
- final state satisfying invariants;
- no lost or duplicated side effects.

Never use an arbitrary sleep and declare the system broken. Nor should you stretch deadlines indefinitely to hide non-converging bugs.

### 7.4. Resource Exhaustion and Load

Failures can arise when:
- connection pools exhaust;
- queue lag grows;
- thread pools saturate;
- disks fill up;
- memory leaks;
- rate limits trigger;
- retry storms occur.

If the product must meet a load target or recover per SLOs, these failures are in-scope. If CI runners are constrained below spec and the test is not a performance test, separate runner constraints from service behavior.

## 8. When the Product Is Allowed to Return Variable Results

Some systems exhibit stochastic or order-dependent behavior:
- recommendations;
- load balancing;
- approximate search algorithms;
- picking one of several equivalent slots;
- asynchronous event processing;
- probabilistic algorithms.

In such cases, tests should not expect a single fixed output unless the contract guarantees it.

### 8.1. Check Invariants Instead of Exact Output

For example, recommendations can return many valid products. Verify:
- every item belongs to allowed categories;
- no blocked items appear;
- counts stay within bounds;
- ordering follows scoring rules if contracted;
- no duplicates appear.

### 8.2. Check Distributions When the Contract Is Statistical

If requirements state an option must appear within a probability range, statistical tests need:
- sufficient sample sizes;
- hypotheses and confidence levels;
- acceptance thresholds;
- recorded seeds or sampling methods;
- clear separation between statistical tests and deterministic regression tests.

Never use a tiny test with a handful of samples to claim a distribution is wrong. Nor should you widen tolerances so far that significant bias goes undetected.

### 8.3. Check Ordering Only When Ordering Is Contracted

If two results share equal priority and the contract specifies no tie-breaker, verify result sets or invariants. If the contract specifies tie-breaking by creation time or ID, assert that exact rule.

## 9. Distinguishing Environment Issues from Product Defects

The environment is part of the test system, yet not every environmental error is meaningless to the product.

### 9.1. Common Environment Issues

- CI runner loses connectivity;
- runner disk or memory runs out;
- container fails readiness;
- test certificate expires;
- sandbox provider enters maintenance;
- runner DNS or networking fails;
- test database restarts;
- browser binary mismatch;
- test environment quota exceeded.

### 9.2. When Is a Dependency Failure Product Behavior?

If the product is responsible for:
- retrying when a provider transiently fails;
- returning structured errors when dependencies time out;
- preserving data when brokers are unavailable;
- recovering after reconnect;
- protecting transactions during database failover;

then dependency failure is a test input. Tests must check how the product handles it.

If the runner cannot reach a provider due to misconfigured CI, the test never reached the product behavior under test. Log an environment issue, fix run conditions, and re-evaluate.

### 9.3. Discriminating Checks

- Check dependency health and logs independently.
- Run a small smoke test against the dependency.
- Compare the same artifact on another stable environment.
- Use stubs to verify failure-handling logic.
- Use sandboxes/containers to verify protocol and integration.
- Check configuration and secret versions.
- Verify precisely whether requests reached the service.

Never use a passing stub test to conclude the real provider is ready. The two checks answer different questions.

## 10. Reading Logs, Traces, and Data to Locate Root Causes

### 10.1. Correlation IDs

A request spanning multiple services needs a correlation ID or trace ID to link:
- incoming request;
- database operations;
- event publications;
- consumer processing;
- callbacks;
- notifications;
- retries.

If each test has its own namespace and correlation ID, the team can isolate one test's activity from another's.

### 10.2. Timestamps and Ordering

Wall-clock timestamps can skew across nodes. When investigating races:
- use trace spans and parent-child relationships;
- use sequences/offsets when provided by brokers;
- log monotonic durations within each process;
- never infer ordering solely from two timestamps with different precisions.

### 10.3. State Before and After

For invariant tests, save:
- initial state;
- command/request;
- response;
- events;
- final state;
- side effects;
- resource owner.

Payment test example:
- order status before;
- idempotency key;
- payment provider response;
- payment record count;
- event count;
- order/payment state after.

An HTTP 200 is insufficient when the invariant states "each idempotency key creates at most one payment."

### 10.4. Controlled Logging

Logs need enough context without:
- recording access tokens or secrets;
- logging full personal data;
- leaving sensitive payloads in public CI artifacts;
- retaining data longer than policy permits;
- exposing traces with sensitive info broadly.

Apply masking, retention limits, and access control.

## 11. Decision Workflow: Fix the Test, Fix the Environment, or Open a Product Defect?

Use the following flow to align classification.

~~~mermaid
flowchart TD
  A["Test reports failure"] --> B["Preserve logs, traces, inputs, and state"]
  B --> C{"Are expecteds and preconditions valid?"}
  C -- "No" --> D["Fix requirement, oracle, or test setup"]
  C -- "Yes" --> E{"Does failure violate product contract?"}
  E -- "Yes" --> F["Open or update product defect"]
  E -- "Unclear" --> G["Build controlled reproduction"]
  E -- "No" --> H{"Harness or environment caused fail?"}
  G --> I["Run standalone, suite, serial, parallel, same seed"]
  I --> E
  H -- "Harness" --> J["Fix test and add harness regression"]
  H -- "Environment" --> K["Restore conditions and re-run with record"]
  H -- "Undetermined" --> L["Keep unresolved, state evidence and owner"]
  F --> M["Verify fix and regression"]
  J --> N["Verify stability after fix"]
  K --> N
  L --> G
~~~

The diagram does not replace engineering judgment. It prevents the common wrong shortcut: passing on retry and closing the failure without preserving evidence.

## 12. Retries, Quarantine, and Failure-Handling Policy

### 12.1. Purposeful Retries

Retries can help to:
- check whether a failure repeats;
- gather extra traces;
- test timing sensitivity;
- distinguish transient infrastructure issues;
- reproduce with fixed seeds.

Retries must:
- preserve the first attempt's outcome;
- cap retry counts;
- log reason and conditions;
- never overwrite the initial pass/fail status;
- never mask product defects.

### 12.2. Never Use Retries as a Pass Criterion

A policy like "pass if one out of three runs succeeds" can hide low-probability defects. If a test verifies a critical invariant, one violation suffices to investigate.

If the contract permits transient errors, verify the product's retry policy and final outcomes per contract rather than substituting test-runner retries for product logic.

### 12.3. Quarantining Tests

Quarantine may be needed when a test disrupts the pipeline and needs time to fix. However, quarantine is a risk-management decision.

A quarantined test requires:
- concrete reason;
- suspected failure category;
- owner;
- tracking ticket or restoration plan;
- review deadline;
- affected pipeline scope;
- interim manual check or alternative test if risk is high.

Never delete failure history and never quarantine indefinitely. Disabling a critical test reduces real coverage.

### 12.4. When Must a Product Defect Be Opened?

Open or update a product defect when evidence shows:
- valid inputs and preconditions;
- actual behavior violates requirements/contracts/invariants;
- failure falls within system scope;
- supporting traces, state, or minimal reproducers exist;
- or severity/risk warrants immediate investigation even before reliable reproduction.

Defect reports can note observed frequency and trigger conditions. You do not need 100% reproduction to log an evidenced concurrency or data-corruption bug.

## 13. Classifying Severity and Investigation Priority

Not all flaky tests carry equal impact. Prioritize by the cost of ignoring them and the strength of the evidence.

| Situation | Risk | Action |
|---|---|---|
| UI test fails from animation; product state right | Pipeline noise | Fix waits/selectors, re-verify |
| Test cleanup deletes another worker's data | Cascading failures | Fix harness and isolate data |
| Runner runs out of disk before test starts | No product evidence | Restore runner, re-run |
| Payment double-charged on retry | High | High-priority product defect |
| Two bookings occupy one slot | High | Product concurrency/invariant defect |
| Product returns variable output vs. fixed expectation | Wrong oracle/test design | Check contract and fix oracle |
| Event arrives slowly yet within SLA | Not necessarily a defect | Assert against contract deadline |
| Event missing past deadline | Product defect or dependency issue | Trace to locate drop point |
| Insufficient logs and non-reproducible | Unclear | Keep unresolved, increase observability |

A flaky test checking a low-risk UI label matters less than a test failing 1 in 500 runs that guards transaction uniqueness.

## 14. Metrics for Monitoring Stability and Diagnostic Quality

Metrics require clear definitions and denominators. Never compare figures across teams using different formulas.

### 14.1. First-Attempt Failure Rate

Proportion of initial runs that fail:

\[
FirstAttemptFailureRate =
\frac{\text{Failed first attempts}}
{\text{Total first attempts}}
\times 100\%
\]

This metric captures product defects, test defects, and environment issues. It measures pipeline signal, not pure flake rate.

### 14.2. Retry Recovery Rate

Proportion of initial failures turning into passes on retry:

\[
RetryRecoveryRate =
\frac{\text{Initial failures passing on retry}}
{\text{Initial failures retried}}
\times 100\%
\]

This suggests instability without proving a test defect. A product race can also pass on retry.

### 14.3. Post-Adjudication Flake Rate

A narrower measure counts cases confirmed as test/harness instability across equivalent runs:

\[
FlakeRate =
\frac{\text{Runs confirmed as flaky}}
{\text{Total evaluated runs}}
\times 100\%
\]

Document adjudication rules and never lump stochastic product defects into flaky tests.

### 14.4. Triage Time

Measure duration from failure occurrence until classification into:
- product;
- test;
- environment;
- data/setup;
- requirement;
- unresolved.

High triage time can point to missing logs, traces, ownership, or process gaps.

### 14.5. Quarantine Rate and Quarantine Age

Track:
- count of quarantined tests;
- proportion relative to critical suites;
- time spent in quarantine;
- tests overdue for review;
- risks lacking substitute checks.

### 14.6. Do Not Game Metrics by Breaking Process

Examples:
- excessive retries to reduce red pipelines;
- quarantining every hard test;
- stretching timeouts to suppress failures;
- removing assertions to turn suites green;
- blaming every failure on environment.

These actions beautify metrics while degrading evidence quality. View metrics alongside escaped defects, incidents, risk coverage, and triage quality.

## 15. End-to-End Example: Payment Test Occasionally Records Two Transactions

### 15.1. Symptom

CI runs a test that:
- creates an order;
- sends a payment request;
- simulates timeout;
- retries with the same idempotency key;
- asserts only one payment record exists.

The test passes most of the time, yet occasionally observes two records or two `payment completed` events.

A passing test retry led the team to suspect a flaky test.

### 15.2. Do Not Conclude Before Inspecting Evidence

Preserve:
- request ID and idempotency key;
- send and retry timestamps;
- provider responses;
- database state;
- event IDs and consumer traces;
- commit and adapter version;
- concurrency and worker count.

### 15.3. Hypotheses

| Hypothesis | Evidence to Look For | Discriminating Check |
|---|---|---|
| Tests share idempotency key across workers | Duplicate key across different runs | Namespace keys per test/run |
| Cleanup recreates orders improperly | Reset records or reused IDs | Run in clean namespace |
| Adapter retries with a new key | Trace shows two keys | Inspect requests and retry policy |
| Provider handles idempotency unexpectedly | Different provider transaction references | Sandbox contract test |
| Database lacks unique constraint | Two records with same logical key | Integration test with real DB |
| Event consumer processes duplicates | Event IDs/offsets and side effects | Controlled event replay |
| Product race when two requests overlap | Overlapping requests, invariant violated | Barrier concurrency test |

### 15.4. Intentional Reproduction

1. Create an isolated order and idempotency key.
2. Let the server receive the request and commit payment.
3. Block or drop the response before client receipt.
4. Send retry with the same key.
5. Read payment records, events, and provider references.
6. Verify only one logical payment and contracted side effects exist.
7. Repeat with recorded timing and concurrency.

If two charges or two logical payments occur when the contract mandates idempotency, this is a product defect. If two workers unintentionally shared a key, the harness may also be at fault. Both causes can coexist.

### 15.5. Reporting the Outcome

A solid defect report states:
- violated invariant;
- observed frequency;
- trigger conditions;
- relevant requests/keys/traces;
- actual vs. expected;
- final data state;
- potential user impact;
- reproduction test;
- unverified boundaries.

Never close with "flaky test" until product races are ruled out.

## 16. Example: UI Test Failing Due to Timing or Product Not Updating?

A test updates a shipping address:
1. enter address;
2. click Save;
3. wait for toast;
4. read address on page.

Occasionally the test reads the old value and fails.

At least three possibilities exist:
- UI test reads before the request completes;
- backend persists properly, yet cache/read model updates slowly within contract bounds;
- backend fails to save or serves stale state past permitted limits.

How to distinguish:
- save browser traces and network requests;
- check Save response;
- check authoritative database state;
- check read model/cache;
- measure elapsed time from response to UI update;
- wait on contract conditions;
- check consistency deadlines.

If the test reads too early relative to the contract, fix the wait. If the product fails to update within the promised deadline, open a product defect. If the contract omits a deadline, clarify requirements before changing assertions.

## 17. Failure Report and Diagnostic Conclusion Template

~~~text
Title:
[Component/Test] Intermittent failure under <condition>

Test objective:
Behavior and invariant under test.

Expected:
Outcome per requirement/contract.

Observed:
Actual result and severity of violation.

Frequency:
Fail count / total runs, including attempt counts.

Environment:
Build, runner, dependencies, config, worker count.

Input and state:
Fixture ID, namespace, seed, initial/final state.

Evidence:
Logs, traces, request IDs, responses, screenshots, artifacts.

Reproduction:
Verified steps and conditions.

Classification:
Product defect / Test defect / Environment /
Data-setup / Requirement-oracle / Unresolved.

Reasoning:
Supporting evidence and eliminated hypotheses.

Impact and risk:
Users, data, security, transactions, or release.

Next action:
Owner, test/product/environment fix, deadline, and regression.
~~~

If inconclusive, mark **Unresolved**. State missing evidence, owner, and next experiment. That is more honest than labeling something flaky or environment without basis.

## 18. Practice Exercise: Classifying Failures in CI

### Context

A pipeline exhibits the following symptoms:
- `TC-01` occasionally times out waiting for a confirmation email.
- `TC-02` passes standalone yet fails after `TC-03`.
- `TC-04` occasionally creates two bookings for the same slot when run in parallel.
- `TC-05` fails when the runner runs out of disk.
- `TC-06` checks a recommendation against a fixed expectation though the contract allows multiple outcomes.
- `TC-07` occasionally reads stale state after a command succeeds.

### 18.1. Tasks

1. Classify initial hypotheses for each test.
2. Specify evidence to keep before retrying.
3. Propose a re-run matrix to distinguish causes.
4. Identify which tests could be product defects despite failing only intermittently.
5. Identify which tests need oracle/harness fixes.
6. Define when to retry and when to quarantine.
7. Write a failure report for `TC-04`.
8. Propose metrics to track post-fix.

### 18.2. Suggested Answers

**TC-01 – email timeout:**
- Could be dependency/environment issue, async delay, or product failing to send.
- Preserve email correlation ID, provider responses, queue events, deadlines, and traces.
- Poll on condition with contract deadline; inspect email capture service.
- If provider sandbox is unavailable, log environment issue; if event is unpublished or email unsent within SLA, investigate product defect.

**TC-02 – depends on TC-03:**
- Suspect test pollution or order dependency.
- Preserve resource IDs and execution order.
- Run standalone, sequential suite, reversed order, and isolated namespaces.
- Fix fixtures/cleanup or dependencies if not an intentional workflow.

**TC-04 – two bookings for same slot:**
- Potential product concurrency defect.
- Preserve request IDs, slot ID, database state, and traces.
- Use a barrier to reproduce two concurrent requests.
- If the invariant allows only one confirmed booking, a single violation justifies opening a defect.

**TC-05 – runner out of disk:**
- Environment issue if disk belongs to the runner and the test never reached target behavior.
- Preserve runner metrics and artifacts.
- Restore capacity and re-run; do not log a product defect without evidence.

**TC-06 – recommendation:**
- Oracle/test design mismatches contract.
- Check invariants or specified statistical properties rather than forcing one fixed item.
- If ordering is unguaranteed, do not assert exact order.

**TC-07 – reading stale state:**
- Could be valid eventual consistency, cache/read-model bug, or test reading too early.
- Check authoritative state, read model, deadline, and traces.
- Poll per contract; if still stale past deadline, investigate product.

**Retry/quarantine:** Retry to gather evidence and check reproducibility, always keeping attempt 1. Quarantine only with owner, reason, and review deadline; never use it to ignore `TC-04` given high data integrity risk.

**Metrics:** first-attempt failure rate, retry recovery rate, adjudicated flake rate, triage time, quarantine age, escaped defects, and reliable suite pass rate.

### Self-Check Questions

1. Why is a test failing then passing insufficient to label it a flaky test?
2. Under what conditions can a product defect appear only occasionally?
3. Why must evidence be saved before retrying?
4. What do standalone runs vs. suite runs distinguish?
5. How do you test for order dependencies?
6. When is a dependency failure an environment issue?
7. When is a dependency failure product behavior that must be tested?
8. Why do random seeds and worker IDs matter?
9. What should a test verify for variable recommendations?
10. Why is a "pass once is enough" retry policy dangerous?
11. What information and deadlines does quarantine require?
12. When should a product defect be opened without 100% reproduction?
13. How does first-attempt failure rate differ from flake rate?
14. Why shouldn't pipeline metrics be optimized by adding retries?
15. How do you distinguish a bad UI wait from a backend consistency defect?

**Answer Guidance:** (1) Passing retry describes only the later run, not the cause. (2) Concurrency, timing, load, retries, state, or dependency failures. (3) Resets can wipe crucial state and traces. (4) Expose shared state, order dependencies, and environmental conditions. (5) Run reversed order, fixed random seeds, and check shared resources. (6) When runner/external dependencies prevent reaching the behavior under test. (7) When the product must retry, degrade, or protect data on dependency faults. (8) To reproduce sequences and trace worker-owned resources. (9) Invariants, constraints, or contracted distributions. (10) Can mask rare bugs or product races. (11) Reason, owner, ticket, review deadline, risk, and interim mitigation. (12) When evidence shows invariant violations or severe impact. (13) First-attempt failure covers all causes; flake rate counts only instability adjudicated as test/harness. (14) Masks signals without fixing root causes. (15) Cross-check browser traces, responses, authoritative state, read models, and contract deadlines.

## 19. Instability Diagnosis Checklist

**Evidence Preservation**
- [ ] Is the first attempt preserved?
- [ ] Are build, commit, artifact, and dependency versions recorded?
- [ ] Are inputs, fixtures, seeds, workers, and execution order recorded?
- [ ] Are logs, traces, screenshots, responses, and final state saved?
- [ ] Are secrets and sensitive data redacted?

**Controlled Reproduction**
- [ ] Are expectations and preconditions grounded?
- [ ] Has the test been run standalone on clean state?
- [ ] Have sequential and parallel suite runs been compared?
- [ ] Have reversed orders or fixed seeds been tested?
- [ ] Was one variable changed at a time?
- [ ] Have namespaces, cleanup, and resource contention been checked?
- [ ] Was the issue narrowed to a minimal reproducer where possible?

**Classification and Action**
- [ ] Does product behavior violate contracts/invariants?
- [ ] Does the test harness have timing, assertion, or shared-state bugs?
- [ ] Did the environment/dependencies meet required conditions?
- [ ] Have data/setup and requirements/oracles been reviewed?
- [ ] If unclear, does the unresolved status have an owner and next step?
- [ ] Do retries preserve attempt 1 and avoid turning failures into passes?
- [ ] Is quarantine time-bounded with risk tracking?
- [ ] Was a regression test added for confirmed causes?

**Reliability Monitoring**
- [ ] Is first-attempt failure rate defined?
- [ ] Are retry recovery and flake rate separated?
- [ ] Are triage time and quarantine age tracked?
- [ ] Are product defects kept out of flaky test counts?
- [ ] Do disabled tests avoid distorting reported coverage?
- [ ] Post-fix, was the suite re-verified across relevant conditions?

---

**Key Takeaways:** Unstable failures are symptoms, not diagnoses. Preserve the first attempt, verify expectations and preconditions, and perform controlled reproductions across standalone, suite, sequential, parallel, reordered, and fixed-seed runs. A product race or retry bug remains a defect even if intermittent whenever it violates contracts or invariants. Label something a flaky test only after evidencing test/harness instability; environment, data, and requirement issues also require separate classification. Retry to investigate rather than erase failures; quarantine must have an owner and review deadline. **The goal is finding the true root cause, preserving evidence, and protecting trust in test results.**
