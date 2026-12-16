# A Passing Retry Does Not Explain the Prior Failure

> **Learning Objectives:** After this lesson, learners can (1) distinguish an execution attempt, a logical operation, retry, replay, recovery, and retest; (2) explain why a subsequent passing attempt neither erases nor explains an earlier attempt's failure; (3) identify causes enabling a retry to pass, such as transient errors, timing, mutated state, committed requests with lost responses, or altered run conditions; (4) preserve evidence and link all attempts of the same operation; (5) determine whether retrying is safe based on idempotency, side effects, and error category; (6) design bounded retry policies with backoff, jitter, deadlines, and retry budgets; (7) test application retry behavior without letting test-runner retries mask defects; (8) analyze metrics to distinguish retry recovery from true reliability; and (9) write reports clearly stating what is known, unknown, and next investigative steps.

This lesson belongs to the **Stability and Reliability** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing *error – defect – failure*, *verification – validation*, test levels, and test types to test case design, data/environment preparation, manual vs. automated test selection, defect logging, and risk-based coverage evaluation. This lesson targets a very common fallacy in CI and distributed systems: **a passing retry only tells you the later run succeeded under its own conditions; it neither explains why the prior run failed nor proves the prior failure was harmless**.

## 1. What Does Success on a Later Run Tell Us?

Suppose a test calls a payment creation API. The first attempt times out. The test runner retries, and the second attempt receives a success result. We know that:
- the first attempt did not complete in a way observable by the test;
- the later attempt received a result considered successful;
- state or conditions between the two attempts may have changed.

We do NOT yet know:
- whether the first request reached the server;
- whether the server processed and committed the transaction before the response was lost;
- whether the later attempt sent the same logical operation or created a new transaction;
- whether the provider recovered from a temporary outage;
- whether test data changed after the first attempt;
- whether the first run failed due to the product, test harness, network, or environment;
- whether duplicate side effects or inconsistent data exist.

**A passing retry is a new observation, not an explanation for an old observation.**

### 1.1. Distinguishing Attempt and Logical Operation

A logical operation is a single business intent—for example, "charge order O-100." An attempt is a single transmission or execution of that operation.

One logical operation can have multiple attempts:

~~~text
Logical operation: charge order O-100
  Attempt 1: request sent, client timeout
  Attempt 2: request resent, received approved response
  Final observation: client sees success
~~~

Without distinguishing these two concepts, a team might count two attempts as two transactions, or assume a retry is a brand-new business operation. In systems with side effects, this distinction directly affects correctness and reconciliation.

### 1.2. A Passing Retry Does Not Prove the First Attempt Was a False Alarm

A first attempt may fail because of:
- a genuine transient error;
- a product race condition;
- a lost response after server commit;
- the test reading data too early;
- runner resource exhaustion;
- an unready dependency;
- a flawed assertion;
- data mutated by an earlier step.

Even if a later attempt passes, any of the possibilities above can still be true. Evidence is required to rule out each hypothesis.

### 1.3. A Single Success Does Not Prove System Stability

If an operation fails once and succeeds once, we only have two observations. They are insufficient to conclude that:
- failures are rare enough to ignore;
- the retry policy is appropriate;
- users are unaffected;
- data is free of duplicates;
- the system always recovers properly;
- the test suite is not flaky.

Stability must be evaluated through conditions, frequencies, consequences, invariants, and accumulated evidence.

## 2. Distinguishing Retry, Replay, Recovery, and Retest

These terms are related but not synonymous.

| Term | Meaning | Question Answered |
|---|---|---|
| Attempt | One execution | What happened this time? |
| Retry | Trying again after a failure or indeterminate result | Did the next try succeed? |
| Replay | Re-executing a recorded input/event under defined conditions | Can the behavior be reproduced with the same data? |
| Recovery | System returning to operational or contract-consistent state | Did the system recover properly after a fault? |
| Retest | Re-checking after a change or bug fix | Did the fix resolve the known bug? |
| Regression test | Checking existing behavior after changes | Did changes break other behaviors? |

### 2.1. A Retry Does Not Necessarily Repeat Identical Conditions

A retry may:
- run on a different worker;
- use a new connection;
- reach a provider after the provider recovered;
- operate on state mutated by the prior attempt;
- be sent with a different request ID or idempotency key;
- run after caches or queues have updated.

Therefore, a retry is not automatically a replay. For a replay to have diagnostic value, you must record and control inputs, state, versions, configuration, and relevant dependencies.

### 2.2. Retesting After a Fix Is Different Evidence

Suppose a test fails on build A, the team fixes code, and the test passes on build B. This supports concluding the fix may have resolved the checked scenario. However, it does not by itself prove the original failure's root cause if:
- there is no minimal reproducer;
- multiple changes were deployed together;
- data or environment also changed;
- test expectations were altered alongside the implementation;
- the original failure artifacts were not preserved.

Reports must distinguish "retest passed after fix" from "root cause identified."

## 3. Why Can a Retry Pass Even When the Original Cause Still Exists?

### 3.1. Dependency Temporarily Recovered

A service, database, or network might be unavailable during the first attempt and recover before the next attempt.

Examples:
- database failover lasting a few seconds;
- temporary DNS lookup failure;
- provider sandbox returning 503;
- queue broker closing a connection;
- runner experiencing network packet loss.

A passing retry shows the dependency responded on the later attempt. It does not reveal whether the initial incident was caused by the dependency, flawed application handling, or test environment.

### 3.2. Timing Shifted

The first attempt may have run when:
- UI had not finished rendering;
- cache had not updated;
- event had not been processed by a consumer;
- lock had not been released;
- background job had not finished.

The later attempt runs later and observes the expected state. Two distinct possibilities exist:
- the test observed too early while the product remained within contract deadlines;
- the product updated slower than the contract-promised deadline.

Never use retries to dodge the question of whether a deadline was violated.

### 3.3. The First Attempt Mutated State

This cause is especially critical. The first attempt may create data or side effects and then fail on an assertion. The subsequent attempt runs on new state and gets a different outcome.

Example:
1. Test creates a booking.
2. Server saves the booking successfully.
3. Response times out.
4. Test runner retries and creates another booking.
5. Later attempt passes because the test only checks the newly received booking ID.

A passing retry does not prove the first attempt was harmless. Two bookings may now exist.

### 3.4. Request Committed Yet Response Was Lost

In distributed networks, a client timeout does not mean the server never processed the request.

~~~text
Client                  Server / Provider
  | ---- charge -------> |
  |                      | validate
  |                      | commit payment
  | <--- response lost --X
  | timeout              |
  | ---- retry --------> |
  |                      | process again?
  | <--- approved -------|
~~~

If a retry creates a new charge, the user can be charged twice. If the same idempotency key is used and the provider supports the contract, the server can return the prior operation's result without creating a new side effect.

### 3.5. Retry Changed Test Conditions

The test may no longer check the same scenario because:
- fixture data was consumed;
- tokens were refreshed;
- caches were warmed;
- queues were drained;
- slots were booked;
- sequence numbers incremented;
- random seeds differed;
- the test runner used a different worker.

To compare attempts, you must know which conditions remained fixed and which changed.

### 3.6. Retries Mask Rare or Load-Dependent Bugs

A race condition may manifest only when two requests overlap. On retry, load drops or requests no longer overlap, so it passes. Keeping only the final outcome erases concurrency defects from reports even though they remain in the product.

## 4. Determining Operation State Before Retrying

Before retrying an operation with side effects, determine what state the operation is in. On a timeout, the client usually does not know how far server processing progressed.

A simple model:

| Observed State | Possible Meaning | Investigative Action |
|---|---|---|
| Request not sent | Client never put request onto the network | May retry if inputs remain valid |
| Sent, server receipt unknown | Outcome indeterminate | Query by operation ID or idempotency key |
| Server received, uncommitted | Possibly processing or failed | Check operation status |
| Committed, response unreceived | Side effect may have occurred | Do not create new operation; query result |
| Completed, response lost | Client lacks result but server finished | Retrieve result by key/reference |
| Confirmed failed | Operation failed per contract | Retry only if error is classified retryable |
| Final state unknown | Insufficient evidence | Keep unresolved and reconcile |

Not every system exposes all states. If a critical operation cannot be queried or reconciled, that can indicate an operational and testability gap.

### 4.1. Use Operation IDs and Idempotency Keys

- **Operation ID** links attempts belonging to the same business intent.
- **Attempt ID** distinguishes each individual try.
- **Idempotency key** lets the server recognize repeated requests for the same operation per contract.
- **Correlation ID/trace ID** links components and logs.

Do not overload a single ID for everything when semantics differ. One operation can have multiple attempt IDs while keeping the same idempotency key.

### 4.2. Idempotency Does Not Mean "Always Safe to Resend Anytime"

An idempotent operation, when repeated per contract, creates no effects beyond the intended outcome. However:
- keys can expire;
- uniqueness scope may be per account or endpoint;
- sending a different payload with an old key may be rejected;
- providers may guarantee idempotency only for certain operations;
- downstream side effects might sit outside the same transaction.

Read the contract and test at real boundaries. Never assume an HTTP POST is safe to retry.

## 5. Classifying Errors Before Deciding to Retry

Not every failure should be retried.

### 5.1. Errors Often Conditionally Retryable

Examples:
- temporary timeouts;
- connection resets;
- 429 when contract provides retry guidance;
- 502/503/504 from dependencies;
- temporary lock contention;
- leader election or failover errors;
- transient errors confirmed by the dependency.

Even then, check:
- whether the operation already caused side effects;
- whether the request carries idempotency;
- whether sufficient deadline remains;
- whether retries will worsen load;
- whether the response provides `Retry-After`.

### 5.2. Errors That Should Usually Not Auto-Retry

Examples:
- validation errors;
- invalid data;
- permission denied;
- resource nonexistent due to bad input;
- business rule conflicts;
- state disallowing the operation;
- schema or contract mismatches;
- deterministic programming bugs.

Retrying the same input normally produces the same failure, wastes resources, and slows feedback. Some errors may be retried after business conditions change, but that is a new operation or an explicit workflow.

### 5.3. Do Not Classify Solely by HTTP Status

HTTP status is one signal, not the entire semantics. Examples:
- 500 can occur after side effects committed;
- 409 can be a conflict requiring user resolution;
- 429 may include `Retry-After`;
- 202 can mean accepted asynchronously, not finished;
- timeouts can occur before or after commit.

Combine status, error codes, operation state, provider contracts, and traces.

## 6. Bounded, Explainable Retry Policies

A retry policy must define:
- retryable error types;
- maximum attempts;
- wait durations;
- backoff;
- jitter;
- overall deadline;
- idempotency;
- retry budget;
- behavior when retries are exhausted;
- logging and metrics.

### 6.1. Exponential Backoff

A common approach increases wait duration by attempt number:

\[
delay_n = \min(delay_{max}, delay_{base}\times 2^{n-1})
\]

Example with a 200 ms base delay:
- next attempt waits 200 ms;
- following waits 400 ms;
- next waits 800 ms;
- thereafter capped at configured maximum delay.

This is an illustrative example; parameters must reflect contracts, latency, and deadlines.

### 6.2. Jitter

If thousands of clients retry on the same schedule, they can create a load surge on the dependency right as it recovers. Jitter adds controlled variation to delays to reduce synchronization.

For instance, full jitter can pick a random delay from 0 up to the attempt's maximum backoff. Record seeds or config in tests for reproducibility.

### 6.3. Attempt Counts and Overall Deadlines

A policy should not specify retry counts alone. If each attempt takes 10 seconds across 5 attempts, the operation can breach business deadlines.

Specify:
- per-attempt timeout;
- overall logical operation deadline;
- backoff durations;
- remaining processing budget;
- behavior when the deadline expires.

### 6.4. Retry Budgets and Preventing Retry Storms

A retry budget caps total retries over a period or as a ratio of original requests. When a dependency degrades, excessive retries make things worse.

Combine with:
- concurrency limits;
- circuit breakers;
- rate limits;
- queues;
- backoff and jitter;
- retry budgets;
- load shedding;
- dead-letter queues for deferred work.

### 6.5. Exhausting Retries Must Produce Clear State

When attempts are exhausted:
- return a structured error;
- retain the operation ID for reconciliation;
- record attempt count;
- never report false success;
- never discard evidence;
- place work into pending/manual review if contracted;
- emit alerts proportional to impact.

Never turn "tried max times" into "operation definitely never occurred." State can still be indeterminate if responses were lost after commit.

## 7. Distinguishing Test Runner Retries from Application Retries

These two mechanisms have different goals and consequences.

| Characteristic | Test Runner Retry | Application Retry |
|---|---|---|
| Target | Entire test case or test step | A single request/job/operation |
| Goal | Gather extra observations or mitigate transient pipeline glitches | Complete operation per contract |
| State scope | May re-run setup and test side effects | May continue the same logical operation |
| Risk | Masks flaky tests or product defects; creates duplicate data | Duplicate charges/events if lacking idempotency |
| Evidence | Each test attempt, seed, worker, fixture | Operation ID, attempt ID, key, response, and state |
| Success criteria | Outcomes of every test attempt must be kept | Final operation outcome per business contract |

### 7.1. Test Runner Retries Do Not Replace Product Retry Behavior

If an application's API client must retry on transient provider failures, a unit test can stub a response sequence:
1. first attempt times out;
2. next attempt receives approved;
3. service returns success;
4. only one logical payment exists;
5. the same idempotency key is used.

That tests the product's retry behavior.

Conversely, if a test runner re-runs the entire scenario after an assertion failure, it may create another order. That does not verify application retry semantics.

### 7.2. Record Each Attempt's Outcome

Do not store only the test's final status. Reports should display:
- attempt 1: failed, failure category, and artifacts;
- attempt 2: passed, execution conditions;
- total attempts;
- whether data or worker changed;
- conclusion: recovered, unresolved, or confirmed defect.

A single line reading "passed after retry" is insufficient for critical tests.

## 8. Designing Tests to Verify Retries Without Masking Defects

### 8.1. Test Controlled Response Sequences

Use stubs or fault injection to produce sequences:
- timeout then success;
- 503 then success;
- 429 with `Retry-After`;
- non-retryable error;
- timeout after server commit;
- retries exhausted;
- deadline expiring before next attempt.

Expected checks must cover:
- attempt count;
- delay/backoff per contract;
- idempotency key;
- final state;
- side-effect count;
- returned error;
- required logs/metrics.

### 8.2. Verify Deterministic Errors Are Not Retried

For example, bad input or permission denied:
- client does not resend the same request repeatedly;
- returns appropriate error;
- creates no side effects;
- logs contain no secrets;
- attempt count matches policy.

### 8.3. Test Timeouts at Different Points

Timeouts can occur:
1. before the request reaches the server;
2. after server receipt but before processing;
3. mid-processing;
4. after commit but before response;
5. after response before client records outcome.

Each point carries different semantics. Simulate them when business risk is high enough.

### 8.4. Verify Idempotency and Duplicate Side Effects

Examples:
- sending the same logical operation twice with the same key;
- sending the same key with a different payload;
- sending two concurrent requests with the same key;
- retrying after a lost response;
- retrying after key expiration;
- receiving duplicate callbacks.

Expected results may be one payment, one booking, or one logical event per contract. Do not check HTTP responses alone.

## 9. Preserving Evidence Before and After Retries

A good process tracks which attempt produced which data.

### 9.1. Minimum Dataset per Attempt

| Group | Fields to Record |
|---|---|
| Identity | logical operation ID, attempt ID, test ID, run ID |
| Build | commit, artifact, config version |
| Timing | start/end, elapsed, deadline, timestamp |
| Environment | runner, worker, region, dependency version |
| Input | request hash or redacted data |
| State | before/after states, resource ID |
| Retry | attempt number, delay, reason, policy version |
| Outcome | status, error code, response reference |
| Observation | logs, traces, correlation ID, event ID |
| Side effects | count of records, charges, bookings, emails, or events |

### 9.2. Store Sensitive Data Safely

Never log:
- access tokens;
- secrets;
- card numbers or sensitive payment data;
- passwords;
- unnecessary personal data.

Use hashes/references or masking. Restrict artifact access and retention per policy.

### 9.3. Do Not Let Cleanup Delete Evidence

If tests automatically delete data right on failure:
- save resource IDs and state before cleanup;
- support preserving diagnostic data in an isolated namespace;
- defer cleanup per policy when needed;
- avoid retaining sensitive data longer than necessary.

Cleanup must be safe without wiping traces before investigation can occur.

## 10. How to Interpret Retry Results

An attempt outcome table prevents over-interpreting results.

| Attempt | Observed Outcome | What Can Be Concluded | What Cannot Be Concluded |
|---|---|---|---|
| 1 | Timeout | Client received no timely result | Server never processed it |
| 2 | Approved | Later attempt succeeded | Attempt 1 created no charge |
| 1 | Assertion fail | Actual mismatched expected in that run | Expected is definitely right |
| 2 | Pass after state mutated | Test passed under new state | Initial failure was a false alarm |
| 1 | Provider 503 | Provider/edge returned transient error | App retried properly |
| 2 | Provider 200 | Dependency succeeded on later attempt | Zero duplicates or lost events |

### 10.1. "Recovered Yet Unexplained" Is a Valid Conclusion

This is a valid finding:
- the operation eventually completed;
- the user or test received a successful outcome;
- the cause of the initial failure remains undetermined;
- monitoring or reconciliation must remain active if risk requires it.

You will not always have enough evidence to pinpoint root cause immediately. Stating the exact certainty level matters more than forcing a conclusion.

### 10.2. Distinguish Recovered, Resolved, and Explained

- **Recovered:** the system returned to operational state or the operation completed.
- **Resolved:** the cause was addressed by a verified change or action.
- **Explained:** sufficient evidence accounts for why the failure occurred.

An incident can be recovered yet unresolved and unexplained. A test can pass after retry yet still require investigation.

## 11. Scenario-Specific Diagnostics

### 11.1. Timeout Then Success

Check:
- whether the first request reached the server;
- whether the server committed;
- whether the response was lost;
- whether the retry used the same operation ID/key;
- whether duplicate side effects exist;
- whether processing exceeded deadlines;
- whether the dependency has traces for both attempts.

### 11.2. 503 Then Success

Check:
- whether 503 came from gateway, service, or provider;
- whether `Retry-After` was present;
- whether the app applied backoff and caps;
- whether load spiked due to synchronized retries;
- whether the provider recovered;
- whether the failure coincided with deployment or failover.

### 11.3. UI Timeout Then Pass

Check:
- whether the element appeared on time;
- whether network requests completed;
- whether UI waited for state transitions;
- whether backend responded within deadlines;
- whether the test retry reused the browser/session or data;
- whether clicking again created duplicate side effects.

### 11.4. Job Fails Then Passes on Next Run

Check:
- whether the job is idempotent;
- where checkpoints are recorded;
- whether the first run processed partially;
- whether retries resume from checkpoint or restart;
- message ack/visibility timeouts;
- whether outputs were overwritten or duplicated.

### 11.5. Test Passes After Service Restart

Restarting can:
- clear corrupted in-memory state;
- reset connection pools;
- drop in-memory queues;
- initialize fresh caches;
- hide memory leaks or resource exhaustion.

Passing after a restart shows that restarting altered state. It does not prove the root cause is fixed. If production requires continuous uptime, needing frequent restarts can itself be a reliability issue.

## 12. End-to-End Example: Payment Timeout Followed by Successful Retry

### 12.1. Context

Checkout submits a 500,000 VND charge for order `O-100`. The client times out after 5 seconds. The test runner retries and receives an approved response.

Two possible implementations:

**Approach A – each attempt generates a new key**
- attempt 1 uses key `K1`;
- provider may already have committed the charge;
- attempt 2 uses key `K2`;
- provider treats it as a new operation;
- risk of double charge.

**Approach B – same logical operation retains the key**
- both attempts use key `K1`;
- provider supports idempotency per contract;
- attempt 2 can return the already-committed result;
- only one logical charge is recorded.

### 12.2. Required Assertions

- same logical operation ID;
- same idempotency key;
- distinct attempt IDs;
- actual charge count is one;
- order transitions strictly per contract;
- payment record links properly to the order;
- completed event is not emitted redundantly per semantics;
- attempt 2 response matches the operation outcome;
- traces preserve both attempt 1 and attempt 2.

### 12.3. What a Passing Retry Still Does Not Prove

Even when final assertions pass, inspect traces to verify:
- whether attempt 1 committed;
- whether attempt 2 retrieved the old result or created a new charge;
- whether the provider recorded a duplicate request;
- whether webhooks arrived twice;
- whether reconciliation detects any discrepancy.

If provider state is unobservable, the report must explicitly state that evidence limitation.

## 13. Example: Asynchronous Job Redelivered After Timeout

A worker receives a report-generation message:
1. read message;
2. generate file;
3. save metadata;
4. send notification;
5. ack message.

If the worker dies after step 4 before acking, the broker may redeliver the message. The subsequent run succeeds and acks. However, the file or notification may have been created twice.

Design requirements:
- stable job ID;
- idempotency for every side effect;
- checkpoints or a state machine;
- safe write rules for output paths;
- notification deduplication;
- ack only after required state is committed;
- metrics for redeliveries and duplicate suppression.

Tests should simulate crashes between steps, not verify only single clean runs.

## 14. Common Mistakes When Interpreting Retries

| Mistake | Consequence | Improvement |
|---|---|---|
| "Retry passed so first fail doesn't matter" | Misses rare defects or existing side effects | Keep first attempt and check state |
| Storing only the final outcome | Loses root-cause evidence | Save every attempt |
| Retrying every error | Increases load and repeats deterministic failures | Classify retryable errors |
| New operation ID per retry | Duplicate side effects | Keep logical operation ID/key |
| Using runner retries to test app retries | Fails to verify product logic | Stub response sequences and check attempts |
| Timeout means uncommitted | Risk of duplicate charges/bookings | Query operation state |
| Retrying without deadlines | Requests drag indefinitely | Cap total duration |
| Backoff without jitter | Synchronized retries cause load spikes | Use jitter and retry budgets |
| Immediate cleanup on failure | Loses investigation data | Preserve evidence before cleanup |
| Indefinite quarantine | Unchecked risk | Owner and review date |
| Counting retry recovery as pure success | Hides first-attempt failures | Report first-attempt and final outcomes separately |
| Restart then pass means fixed | Unknown which state was reset | Investigate what the restart masked |

## 15. Process for Handling a Failure That Passed After Retry

1. **Preserve the first attempt:** save logs, traces, inputs, state, build, and environment.
2. **Link to the same logical operation:** tie attempts via operation ID; distinguish attempt IDs.
3. **Check side effects:** determine if the first attempt committed or emitted events.
4. **Verify retry semantics:** did key, payload, deadline, and policy follow the contract?
5. **Compare conditions:** did worker, seed, data, dependency, timing, or config change?
6. **Controlled reproduction:** replay or inject faults at the suspected point.
7. **Classify:** transient dependency, product defect, test defect, environment, data/setup, or unresolved.
8. **Reconcile final state:** verify invariants and duplicate side effects.
9. **Decide action:** fix code, fix test, adjust retry policy, improve telemetry, or monitor.
10. **Record bounded conclusion:** distinguish recovered, resolved, and explained.

### 15.1. When Can an Investigation Be Closed?

It can be closed when:
- the cause is identified and addressed;
- evidence confirms post-fix behavior;
- a regression test protects the scenario;
- side effects and data are reconciled;
- remaining risk is accepted with an owner.

If the operation recovered yet root cause remains unclear, close immediate triage while keeping a follow-up reliability issue open. Never mark "root cause fixed" based solely on a passing retry.

## 16. Metrics for Measuring Retries and Reliability

Report metrics separately instead of collapsing them into one final pass rate.

### 16.1. First-Attempt Success Rate

\[
FirstAttemptSuccessRate =
\frac{\text{Logical operations succeeding on first attempt}}
{\text{Total logical operations}}
\times 100\%
\]

This metric indicates the rate of completion without requiring retries.

### 16.2. Retry Recovery Rate

\[
RetryRecoveryRate =
\frac{\text{Operations initially failing yet completing on retry}}
{\text{Operations with at least one retry}}
\times 100\%
\]

This metric describes completion rate after retries among retried operations. It does not prove causes are transient or that zero duplicate side effects occurred.

### 16.3. Retry Amplification

\[
RetryAmplification =
\frac{\text{Total attempts}}
{\text{Total logical operations}}
\]

Higher values mean each operation generates more attempts on average. Slice by endpoint, dependency, build, region, and error type.

### 16.4. Exhausted Retry Rate

The proportion of logical operations exhausting attempt limits or deadlines without reaching a valid terminal state per contract. This is a stronger signal than raw retry counts.

### 16.5. Duplicate Side-Effect Rate

Track logical operations producing duplicate side effects:
- charges;
- bookings;
- emails;
- events;
- files;
- job outputs.

This is a correctness metric. High retry recovery paired with high duplicate side effects is a dangerous sign.

### 16.6. Recovery Latency

Measure duration from initial failure until the logical operation reaches a valid terminal state. Define start/end points clearly and separate backoff wait times from dependency processing time.

### 16.7. Do Not Optimize Final Pass Rate Blindly

A dashboard showing only "99.9% pass after retry" can hide:
- rising first-attempt failures;
- high retry amplification;
- duplicate charges;
- growing latency;
- numerous unresolved operations;
- test runners retrying excessively.

Inspect first-attempt success, retry recovery, exhausted retries, duplicate side effects, and recovery latency together.

## 17. Practice Exercise: Analyzing a Timeout Followed by a Passing Retry

### Context

A test verifies sending order confirmation emails:
- attempt 1 calls the create-order API and times out;
- attempt 2 re-runs the entire test and receives HTTP 201;
- the test passes upon finding one new order;
- the email inbox occasionally contains two identical emails;
- the dashboard displays only the final status as Passed.

### 17.1. Tasks

1. Distinguish logical operation, attempt 1, and attempt 2.
2. List what cannot be concluded from the Passed outcome.
3. Identify evidence to collect before retrying.
4. Propose how to check whether attempt 1 created an order.
5. Design an idempotency key for create-order if supported by contract.
6. Identify points where duplicate emails could arise.
7. Propose a test verifying retries without unintentionally creating new operations.
8. Propose a dashboard showing both first-attempt and final outcomes.

### 17.2. Suggested Answer

**Logical operation:** the intent to create one order and send a confirmation notification for a specific purchase request. Attempt 1 and attempt 2 are two executions that may belong to the same logical operation if the test/app preserves operation identity.

**Unknowns:** whether the first request reached the server; whether the order committed; where the response was lost; whether attempt 2 created a new order or fetched the existing result; whether emails were sent once or twice; whether duplicates stemmed from provider or app; whether final state holds one or two orders.

**Evidence:** request ID, operation/idempotency key, attempt ID, order ID, provider response, database state, event ID, email provider reference, traces, and timestamps.

**Checking attempt 1:** query orders by idempotency key or business reference; inspect audit/traces; check record and event counts.

**Idempotency:** keep one stable key for the same order-creation intent; change attempt IDs; server returns consistent results per contract. Never reuse a key for a different payload unless permitted by contract.

**Duplicate emails:** event published twice; consumer reprocessed after lost ack; notification provider timed out after sending; app resent with a new message ID; test runner created a new order.

**Testing retries:** simulate response timeout after commit; retry with same key; verify one order, one logical notification per semantics, and appropriate response.

**Dashboard:** display attempt 1 failed, attempt 2 passed, retry count, logical operation ID, final state, duplicate check, and root-cause investigation status.

### Self-Check Questions

1. What does a passing retry prove, and what does it NOT prove?
2. How does a logical operation differ from an attempt?
3. How does retry differ from replay and retest?
4. Why does a timeout not prove the server never committed?
5. How does an idempotency key help when a response is lost?
6. When should an error NOT be retried?
7. What problems do exponential backoff and jitter solve?
8. How do retry budgets protect dependencies?
9. How do test runner retries differ from application retries?
10. Why must attempt 1 be saved before cleanup?
11. How can an operation that recovered yet remains unexplained be reported?
12. What risks can retry recovery rate mask?
13. Why should duplicate side-effect rate be measured?
14. When is reconciliation or manual review needed?
15. Why does passing after a restart not prove the root cause is fixed?

**Answer Guidance:** (1) Only proves the later attempt succeeded under its own conditions; does not explain the first failure. (2) Operation is business intent; attempt is one execution. (3) Retry tries again, replay re-executes recorded inputs, retest verifies after changes/fixes. (4) Server may commit before response is lost. (5) Links repeated requests to the same operation to prevent new side effects per contract. (6) Validation, authorization, business conflicts, or deterministic errors unchanged by retry. (7) Reduces load surges and synchronized retries. (8) Caps total retries to avoid amplifying incidents. (9) Runner repeats tests; app retries one operation per business semantics. (10) Cleanup can erase state proving side effects. (11) Record recovered, root cause unresolved, and next action. (12) Duplicates, latency, first-attempt failures, and rare defects. (13) Because operations can succeed multiple times unintentionally. (14) When commit status is indeterminate or side effects carry high value. (15) Restart may merely clear temporary corrupted state.

## 18. Checklist for Evaluating Post-Retry Outcomes

**Identity and Evidence**
- [ ] Is the logical operation ID preserved across attempts?
- [ ] Does each attempt have its own ID?
- [ ] Are logs, traces, inputs, and state from the first attempt saved?
- [ ] Are build, config, worker, dependency, and timestamps recorded?
- [ ] Are secrets and sensitive data redacted?

**Retry Safety**
- [ ] Is the error type allowed for retry?
- [ ] Does the operation have side effects?
- [ ] Are idempotency/key semantics verified?
- [ ] Are payload and operation identity consistent?
- [ ] Are max attempts, deadline, backoff, jitter, and retry budget defined?
- [ ] Is exhaustion behavior defined?

**Result Interpretation**
- [ ] Are first-attempt and final results reported separately?
- [ ] Are state and side effects reconciled?
- [ ] Did the retry alter data, worker, or environment?
- [ ] Are recovered, resolved, and explained distinguished?
- [ ] Are unclear root causes marked unresolved rather than guessed?
- [ ] Are regression/fault-injection tests present for critical failure modes?

**Monitoring**
- [ ] Is first-attempt success rate tracked?
- [ ] Are retry recovery and amplification tracked?
- [ ] Are exhausted retries and recovery latency tracked?
- [ ] Is duplicate side-effect rate monitored?
- [ ] Do retries avoid masking product defects or faking green pipelines?
- [ ] Do open investigations have an owner and deadline?

---

**Key Takeaways:** A successful retry indicates the later attempt completed under new conditions; it does not explain why the earlier attempt failed and does not prove earlier side effects never happened. Distinguish logical operations from individual attempts, preserve initial evidence, determine commit state, and check idempotency before repeating side-effectful operations. Retry policies need error classification, attempt/deadline bounds, backoff, jitter, and retry budgets. Report first-attempt outcomes, final outcomes, duplicate side effects, and investigation status separately. **An operation can validly be concluded recovered while its root cause remains unresolved; state accurately what the evidence proves and keep investigating what is missing.**
