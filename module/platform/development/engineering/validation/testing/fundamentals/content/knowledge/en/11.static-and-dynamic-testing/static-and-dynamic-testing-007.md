# Dynamic Testing and Observing Behavior Under Specific Conditions

**Chapter:** Static and Dynamic Testing  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what dynamic testing is, when software execution is needed, and why results must be evaluated under defined conditions.
2. Distinguish dynamic testing from static testing, while understanding how both complement each other.
3. Identify preconditions, inputs, states, environments, dependencies, and timing that can affect observed behavior.
4. Establish expected results, test oracles, data, and observation points to compare against actual results.
5. Select dynamic testing approaches, levels, and techniques suited to objectives and risks.
6. Record PASS, FAIL, BLOCKED, or INCONCLUSIVE accurately with clear evidence and limitations.

## 1. Why Must We Observe Software While It Runs?

A summation function can look sound when reading source code, yet still return wrong values at boundary inputs. An API can have a valid schema, yet time out when running in an integration environment. A UI can be thoroughly reviewed, yet on small-screen devices users cannot complete the action.

To understand those situations, the software must be executed with chosen data and conditions, and its actual behavior observed. This is the core of **dynamic testing**.

Dynamic testing is the activity of evaluating software or components by executing them, supplying inputs or triggering events, observing outputs/states/side effects, and comparing results against expected criteria. Execution can occur at the level of a single function, a component, a group of services, or the complete product.

For example, a promotion rule states orders with item subtotal of 200,000 VND or more receive a 10% discount. The tester prepares a cart of exactly 200,000 VND, applies the code, and observes:

- What discount amount does the UI display?
- What total amount does the API return?
- How is the discount persisted in order data?
- Does the system send the right amount to the payment service?

If expected is a 20,000 VND discount yet actual is 0 VND, that is a recordable discrepancy to investigate. Reading source code alone might make a tester suspect a wrong comparison operator; running with exact threshold data demonstrates that the behavior actually manifests under tested conditions.

**Dynamic testing produces evidence about behavior when software runs within a concrete set of conditions.** Results are always tied to the data, state, version, environment, and observation points used.

## 2. Dynamic Testing vs. Static Testing

Both approaches answer different questions and are commonly used together.

| Perspective | Static Testing | Dynamic Testing |
|---|---|---|
| Is the software executed? | Does not run the software to evaluate artifacts. | Executes the software or component under test. |
| Common objects | Requirements, designs, source code, test cases, docs, configs. | Running functions, modules, APIs, services, applications, systems. |
| Activities | Reviews, walkthroughs, inspections, static analysis, linting, type checking. | Running tests, entering data, triggering flows, observing responses and states. |
| Detectable issue types | Ambiguities, contradictions, missing rules, coding standard violations, some structural bugs. | Runtime failures, wrong outputs, integration errors, performance, stateful behaviors. |
| Evidence | Review comments, code analysis results, finding lists. | Test results, actual/expected, logs, responses, traces, metrics, screenshots or videos. |
| Limitations | Does not prove real behavior in a runtime environment. | Only checks executed conditions; cannot run every possible input and state. |

Example with a login feature:

- Requirements review can spot an undefined maximum failed-attempt limit.
- Static analysis can spot an unprotected null-handling branch.
- Dynamic testing can verify accounts lock after the agreed failure count, expired tokens are rejected, and login sessions are created properly.

A good review does not replace running the software. A good dynamic test suite also does not replace requirements reviews, because tests may faithfully pass against an incomplete or mistaken specification. Combining both finds issues early and produces multi-angle evidence.

## 3. What Conditions Does Observed Behavior Depend On?

The outcome of a run does not depend solely on the executed lines of code. It also depends on data, initial state, configuration, external dependencies, and execution timing.

### 3.1. Inputs

Inputs can be:

- Values entered by users in forms.
- Requests sent to APIs.
- Messages or events pushed into queues.
- Imported files, query inputs, or database records.
- Signals from devices, sensors, or external systems.

Select inputs representing valid partitions, invalid partitions, empty, null, oversized, boundaries, and key combinations. Record units and formats explicitly. For example, 200,000 VND differs from 200,000 minor currency units; the date `01/02` means different dates under different regional formats.

### 3.2. Initial State

Prior state before running can determine the outcome:

- Is the user logged in or not?
- Is the order PENDING, PAID, or CANCELLED?
- How much inventory remains?
- Has the token already been used or expired?
- Does the cache hold stale data?
- Has the message already been processed by a consumer?

Without controlling initial state, the same test can yield different results across runs. Clearly specify preconditions and data setup procedures.

### 3.3. Environment and Configuration

Commonly influential factors:

- Application version, build, commit, and schema.
- Operating system, browser, device, resolution.
- Endpoints, feature flags, environment variables, and access permissions.
- Database, message broker, runtime, and library versions.
- Timezone, locale, system clock, encoding.
- CPU, memory, network connections, and service limits.

A test passing on a local laptop does not automatically prove it will pass on staging or production. When results differ, compare environment conditions before concluding root causes.

### 3.4. Dependencies and Interactions

Software may call other services, read/write databases, emit events, or send requests to external providers. Dependencies may:

- Return unexpected data.
- Respond slowly or time out.
- Reject authentication or rate-limit calls.
- Deliver duplicate or out-of-order callbacks.
- Change schemas/versions.

When testing an integration point, specify which dependencies are real, which are mocked/stubbed, and the boundaries of the resulting evidence.

### 3.5. Timing and Concurrency

Some failures only appear when:

- A token just expired.
- A job runs right at midnight rollover.
- Two users update the same record simultaneously.
- A callback arrives before the synchronous response.
- A timeout occurs after the receiver already processed the request.
- Queues back up or services face high load.

Do not rely solely on sequential tests for features carrying contention risks. Create controlled concurrent conditions and observe final states.

## 4. Steps for Conducting Dynamic Testing

A practical workflow can be divided into eight steps:

### Step 1. Define Objective and Scope

Clearly state what must be verified or evaluated, which object will run, and which risks require evidence. Example: verify an API blocks users from viewing another account's profile.

### Step 2. Identify Basis and Expected Results

Derive expected results from approved requirements, acceptance criteria, API contracts, or business rules. If the basis is contradictory or ambiguous, clarify before concluding PASS/FAIL.

### Step 3. Select Conditions and Data

Define inputs, initial states, roles, boundary values, dependencies, and error conditions to induce. Data must suffice to trigger the behavior under test.

### Step 4. Prepare the Environment

Verify build, configs, dependent services, credentials, seed data, access rights, and observability. Record notable differences from the target environment.

### Step 5. Determine Execution Approach

Choose manual actions, scripts, automated frameworks, or a mix. For automated tests, ensure repeatable setup and teardown, sensible timeouts, and diagnostic failure outputs.

### Step 6. Execute and Observe

Follow defined steps. Gather observations at necessary layers: UI, API, persisted data, logs, metrics, traces, or events. Record timestamps and IDs to link evidence.

### Step 7. Compare Expected vs. Actual

Evaluate every criterion rather than checking just one high-level message. If multiple criteria apply, state which passed, which failed, or which could not be verified.

### Step 8. Log, Resolve, and Re-Run as Needed

If actual differs from expected, file a defect with reproduction steps and evidence. If blocked, document the blocker. After a fix arrives, retest and run regression across the risk scope.

~~~mermaid
flowchart TD
    A["Objective and basis"] --> B["Conditions, data, state"]
    B --> C["Prepare environment"]
    C --> D["Execute software"]
    D --> E["Observe actual and collect evidence"]
    E --> F{"Compare vs. expected"}
    F -- "Match" --> G["Record PASS within tested scope"]
    F -- "Mismatch" --> H["Record FAIL and file defect"]
    F -- "Cannot evaluate" --> I["BLOCKED / INCONCLUSIVE"]
    H --> J["Fix, retest, regression"]
    J --> C
~~~

## 5. Expected, Actual, and Test Oracles

### 5.1. Expected Results Must Come from a Reliable Basis

**Expected result** is the anticipated outcome under stated conditions. It can be:

- A concrete value.
- A post-action state.
- An API response or message.
- An invariant that must always hold.
- A latency, throughput, or resource threshold.
- A rejection behavior or absence of side effects.

**Test oracle** is the source or method used to determine expected results. Examples: approved business specification, independent spreadsheet, verified formula, API contract, standard, or authoritative reference output.

Never use the function under test itself to compute expected results and compare against its own output. If the same bug lives in both calculations, the test can falsely PASS.

### 5.2. Actual Must Reflect What the System Truly Did

Actual is the behavior observed during execution. Depending on the test, check multiple layers:

- Content rendered on UI.
- API status code and body.
- Persisted database state.
- Side effects such as emails sent, inventory deducted, or transactions created.
- Emitted or consumed events.
- Response times and resource usage.

For example, an API returns HTTP 200 yet the order was never saved, or the UI shows success while the transaction rolled back. Observing only one layer risks missing discrepancies.

### 5.3. Result Statuses

| Status | Meaning | Example |
|---|---|---|
| **PASS** | All defined criteria met under executed conditions | API returns 403 for unauthorized account; data unchanged |
| **FAIL** | At least one criterion not met and discrepancy observed | Unauthorized user receives private profile data |
| **BLOCKED** | Cannot execute due to missing prerequisite conditions | Payment sandbox down; no valid credentials |
| **INCONCLUSIVE** | Executed, yet evidence is insufficient to conclude | Logs lost; unstable environment prevents verification |
| **NOT RUN** | Not yet executed | Planned test whose turn has not arrived |

PASS does not mean the entire product is bug-free; it only states tested criteria passed under specific conditions. Never count BLOCKED or INCONCLUSIVE as PASS.

## 6. Choosing Dynamic Testing Approaches and Levels

### 6.1. By Knowledge of Internal Structure

| Approach | Focus | Example |
|---|---|---|
| **Black-box** | Testing inputs/outputs and behavior per requirements without knowing internal structure | Sending API requests and verifying responses against contract |
| **White-box** | Using knowledge of internal structure, branches, paths, or states to design tests | Testing every conditional branch and exception path |
| **Grey-box** | Combining external behavior with partial internal knowledge | Calling API while inspecting DB, queues, and traces |

These are test design perspectives, not three isolated product categories. One testing activity can combine multiple perspectives.

### 6.2. By Level

| Level | Execution Scope | Primary Question |
|---|---|---|
| **Unit** | Small function or unit, usually isolating dependencies | Does this logic return right results for chosen data? |
| **Component** | Component/module possibly comprising several units | Does the component fulfill its responsibilities and internal contract? |
| **Integration** | Interaction between two or more components | Are data, protocols, states, and errors exchanged correctly? |
| **System** | Integrated system as a whole product | Are functional and non-functional requirements satisfied? |
| **Acceptance** | Behavior against stakeholder needs and acceptance criteria | Is the product fit for agreed intended use? |

Do not conflate testing level with testing technique. For instance, performance testing can run at component or system level; security testing can appear across multiple levels.

### 6.3. By Testing Objective

- **Functional testing:** verifying features and business rules.
- **Non-functional testing:** evaluating performance, usability, compatibility, reliability, security, and other quality attributes.
- **Confirmation testing / retesting:** re-running previously failed conditions to verify a fix.
- **Regression testing:** checking whether existing behavior was broken by changes.
- **Exploratory testing:** tester simultaneously learns the product, designs experiments, and observes outcomes, documenting charters and findings.

One test can serve multiple objectives, yet clearly state which criteria are evaluated to avoid overbroad conclusions.

### 6.4. Manual and Automated

**Manual testing** fits when exploring behavior, assessing UX, trying new interactions, or observing scenarios hard to script completely.

**Automated testing** fits stable rules, frequent repetition, clear expected results, and machine-observable checks. Automation speeds up feedback and cuts repetitive work, yet requires investment in data, environments, maintenance, and diagnostics.

The two approaches complement each other. A team can explore manually to uncover bug conditions, then convert stable cases into automated tests at the appropriate level.

## 7. Dynamic Test Design Techniques

Choose techniques based on data types, rules, states, and risks.

### 7.1. Equivalence Partitioning

Divide inputs into groups expected to be processed similarly, then pick representative values.

Example for product quantity field allowing 1 to 10:

| Partition | Test Value | Expected |
|---|---:|---|
| Below valid range | 0 | Reject |
| Within valid range | 5 | Accept if in stock |
| Above valid range | 11 | Reject |
| Non-numeric | abc | Report data error |
| Blank | empty | Report missing field |

### 7.2. Boundary Value Analysis

Test just below, at, and just above boundaries. For quantities 1 to 10, test 0, 1, 2, 9, 10, and 11. For money, time, and capacity, define units, precision, and rounding rules.

### 7.3. Decision Tables

When outcomes depend on multiple conditions, build a table to see combinations.

Example for report viewing permissions:

| Condition / Rule | R1 | R2 | R3 | R4 |
|---|---|---|---|---|
| Logged in | Yes | Yes | Yes | No |
| Has REPORT_VIEW permission | Yes | No | Yes | Yes |
| Report within allowed scope | Yes | Yes | No | Yes |
| **Expected** | Allow | Deny | Deny | Require login |

### 7.4. State Transition Testing

Suited to orders, payments, login sessions, workflows, and queues.

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Approved: valid approval
    Pending --> Declined: declined
    Pending --> Expired: expired
    Approved --> Refunded: valid refund
    Declined --> [*]
    Expired --> [*]
~~~

Test valid states, forbidden transitions, duplicate events, and event ordering—not merely whether each state can be reached.

### 7.5. Exploratory Testing

Set an exploration charter, e.g., "find ways to make displayed total diverge from stored total." In an exploratory session:

1. Define scope and duration.
2. Prepare data and environment.
3. State hypotheses or questions to explore.
4. Try flows, variants, and abnormal conditions.
5. Record actions, observations, and findings.
6. Create reproducible test cases for significant failures.

Exploratory testing does not mean unlogged random clicking. It requires goals, observation, and converting findings into repeatable evidence.

### 7.6. Error and Resilience Testing

Induce controlled fault conditions:

- Timeouts before or after dependency processing.
- Connection drops between steps.
- Schema-invalid data or missing fields.
- Duplicate or out-of-order messages.
- Dependent services returning 429, 500, or auth errors.
- Resource exhaustion or growing queues.

Expected results do not always mean succeeding. Expected can mean rejecting safely, keeping state consistent, avoiding duplicate side effects, and returning helpful info.

## 8. Observing Behavior: Where to Look?

A test only has value if actual behavior can be determined. Choose observation points by risk and architecture.

| Observation Point | Information | Example |
|---|---|---|
| UI | State, messages, copy, interactions | Pay button switches to processing state |
| API | Status, headers, body, schema, latency | API returns 403 for unauthorized user |
| Database | Records, states, constraints, consistency | No PAID order while transaction stays PENDING |
| Events/messages | Emitted events, payloads, IDs, delivery counts | One `OrderPaid` event processed idempotently |
| Logs | Errors, execution branches, warnings | Timeout from Payment Gateway |
| Metrics | Error rates, latency, throughput, resources | API p95 under agreed threshold |
| Traces | Cross-service path and per-span duration | Pinpointing which service slowed the flow |
| Physical devices/outputs | Signals, hardware states | Device actually turns on/off per command |

### 8.1. Logs, Metrics, and Traces Complement Each Other

- **Logs** record events or details at a point in time.
- **Metrics** aggregate measurements over time such as error rate, latency, and resource usage.
- **Traces** connect steps of a request across multiple components.

For integration errors, correlation IDs or trace IDs link a request end-to-end. Synchronize clocks or record timezones for accurate comparison. Never log passwords, tokens, secrets, or unnecessary personal data.

### 8.2. Observations Must Have Criteria

Do not collect everything hoping to spot issues. Before running, determine:

- Which variables to observe?
- Which source is authoritative?
- When to capture?
- What values count as passing?
- Are temporary discrepancies between UI, API, and DB legitimate?
- Can observed data be cached or delayed?

For example, the UI may update asynchronously after the API returns. If requirements permit eventual consistency within 3 seconds, tests should poll under defined conditions and deadlines rather than demanding instant UI updates.

## 9. Preparing Environments and Data for Reproducible Results

### 9.1. Checking Environment Before Running

Preparation checklist:

- Build and version match testing target.
- Configurations, feature flags, and endpoints confirmed.
- Required dependencies active or intentionally mocked.
- Test credentials and permissions valid.
- Database/schema compatible with build.
- Clocks, timezone, and locale match conditions.
- Seed data created, isolated, and cleanable.
- Logs/metrics/traces sufficient for observation without exposing sensitive data.

### 9.2. Test Data

Prefer synthetic or anonymized data. Each test should own isolated data where possible, especially when running in parallel.

For critical data, record:

- ID or generation method.
- Initial state.
- Fields affecting expected results.
- Cleanup or reset rules.
- Whether prior runs could have mutated the data.

### 9.3. Controlling Dependencies

Decide between real dependencies, sandboxes, or test doubles:

- Test doubles give deterministic responses and simulate rare faults.
- Sandboxes verify real protocols and integration within provider limits.
- Internal integration environments test real cooperating components.
- Production should only use monitoring or approved safe checks.

Explicitly record what was mocked. Passing with mocks does not prove the real provider works; sandbox tests also do not prove all production loads and faults are covered.

## 10. Practical Example: Dynamic Testing of a Payment Flow

### 10.1. Basis and Objective

Suppose business rules are approved:

1. When gateway confirms APPROVED, the order transitions to PAID.
2. When gateway returns PENDING, the order stays awaiting confirmation.
3. When gateway returns DECLINED, the order does not become PAID.
4. One payment operation must not create two successful charges due to retries or duplicate callbacks.
5. Callbacks must be verified before updating state.

Objective: observe Order Service and Payment Adapter behavior across normal and error outcomes, while verifying order state and actual transaction counts.

### 10.2. Dynamic Test Cases

| ID | Condition | Action | Expected |
|---|---|---|---|
| PAY-DYN-01 | Gateway returns APPROVED | Send valid payment request | One successful transaction; order moves to PAID |
| PAY-DYN-02 | Gateway returns PENDING | Send valid request | Order stays pending; not marked PAID |
| PAY-DYN-03 | Gateway returns DECLINED | Send valid request | Order not PAID; appropriate message |
| PAY-DYN-04 | Timeout before gateway receives request | Simulate early disconnect | No charge recorded; retry per policy |
| PAY-DYN-05 | Gateway processed yet response lost | Simulate post-processing timeout | Safe lookup/retry; no second charge |
| PAY-DYN-06 | Valid callback delivered twice | Replay same event ID in sandbox | State and side effects applied idempotently once |
| PAY-DYN-07 | Callback with invalid signature | Send invalid payload | Rejected; order state unchanged |
| PAY-DYN-08 | Stale callback arrives after APPROVED | Send out-of-order event | State does not regress against rules |

### 10.3. Detailed Test Case

| Attribute | Content |
|---|---|
| ID | PAY-DYN-02 |
| Objective | Verify PENDING is not misinterpreted as successful payment |
| Preconditions | Order in AWAITING_PAYMENT state; sandbox configured to return PENDING |
| Data | Test Order ID, valid amount/currency, unique idempotency key |
| Step 1 | Send payment initiation request |
| Step 2 | Observe response from gateway adapter |
| Step 3 | Check order status in API and DB |
| Step 4 | Check emitted events and related logs/traces |
| Expected | Response represents PENDING; order remains waiting; no `OrderPaid` emitted; no successful charge |
| Evidence | Redacted request/response, sandbox transaction ID, DB state, trace ID |
| Cleanup | Cancel or close sandbox transaction per test procedure |

### 10.4. Multi-Layer Observation

Never conclude solely from the gateway response. Cross-check:

1. Did the adapter map PENDING state properly?
2. Did Order Service keep the waiting status?
3. Did the database update the right record and timestamp?
4. Was `OrderPaid` erroneously emitted?
5. Does the UI show a suitable "confirming" message?

If the UI looks right yet the DB already turned PAID, the test still FAILS. If the DB is right yet the event is wrong, the integration test also FAILS per defined criteria.

### 10.5. Limitations of the Example

Tests using a sandbox only prove behavior within contract and sandbox simulation capabilities. If the sandbox cannot simulate post-processing timeouts, use test doubles/fault injection at the right layer and explicitly note provider behavior in that scenario was not directly verified.

Never create real financial charges or send heavy loads on production to test failures without approval and safety safeguards. Dynamic testing must control impact on users and data.

## 11. Reading Results and Handling Discrepancies

### 11.1. When a Test FAILS

Record:

- Test ID, build, environment, and timestamp.
- Preconditions and data.
- Expected and actual results.
- Reproducibility frequency.
- Evidence and correlation ID.
- Observed scope/impact.

Next determine whether it is reproducible, and whether failure lies in UI/API/DB/dependency or test setup. Never declare root cause from a single symptom.

### 11.2. When a Test Is BLOCKED

For example, the sandbox environment is down or credentials expired. Document missing conditions, who can restore them, affected tests, and unverified risk. Never mark PASS just to finish a report.

### 11.3. When a Test Is INCONCLUSIVE

A test may have run, yet:

- Logs were missing.
- Final state could not be determined.
- Environment changed mid-run.
- Results fluctuated without knowing whether product or environment caused it.
- Expected result was insufficiently clear.

Record available evidence and questions to resolve. Re-running after restoring the environment, adding observability, or clarifying the basis may be needed.

### 11.4. Retesting and Regression

After a fix arrives:

- Retest the exact condition that originally failed.
- Check boundary data and nearby branches.
- Run regression across affected flows.
- Confirm the version/build actually contains the fix.
- Record new actual results and evidence.

A passing retest only confirms the original failure disappeared under run conditions; regression provides further evidence that the change did not break related behavior.

## 12. Issues That Make Dynamic Test Results Unreliable

### 12.1. Flaky Tests

Flaky tests yield different results across runs despite supposedly identical code and conditions. Causes include race conditions, shared data, timing, external dependencies, test ordering, resources, or unstable assertions themselves.

Never ignore intermittent failures. Record frequency, build, environment, timestamp, traces, and pass/fail runs. Then isolate data, control concurrency, substitute dependencies, or adjust waits using justified deadlines.

### 12.2. False Positives and False Negatives

- **False positive:** test reports a failure even though actual product behavior meets requirements—often due to wrong expected results, environment, or unstable tests.
- **False negative:** test PASSES even though the product has a bug—often due to weak assertions, data failing to trigger the defect, or test oracles sharing flawed logic.

For example, a test only checking HTTP 200 misses an order saved with a wrong total. This test creates a false negative for the billing requirement.

### 12.3. Non-Representative Environments

A test passing with an empty database, one user, and zero load does not prove correct behavior with large datasets, many concurrent users, or slow dependencies. Document environmental limitations and add risk-based testing.

### 12.4. Overly Weak or Overly Brittle Assertions

- Too weak: checking only status code without business state.
- Too brittle: comparing full error strings or JSON key ordering unspecified by contract.

Assertions should focus on contract requirements. Avoid asserting meaningless or unstable details.

### 12.5. Tests Mutating Shared Data

A test can create orders, send emails, or deduct inventory. Without cleanup or account isolation, subsequent tests get skewed results. Use dedicated namespaces/test accounts, per-run identifiers, and safe cleanup procedures.

## 13. Safety and Responsibility During Execution

Dynamic testing can cause real effects. Before running:

- Confirm target environment and authorization.
- Use synthetic or approved data.
- Never send real emails/SMS to external users outside test scope.
- Never create real financial transactions outside approved procedures.
- Never run load or fault injection in production without controls.
- Protect tokens, cookies, secrets, personal data, and payment details.
- Have ways to halt, roll back, clean up data, and contact owners when needed.

In production, appropriate activities are typically monitoring, safe smoke checks, controlled synthetic transactions, or procedural canaries. Intentional disruption requires explicit approval, scope, timing, and recovery plans.

## 14. Checklist Before, During, and After Running Tests

### Before Running

- [ ] Testing objective and basis are clear.
- [ ] Expected results and test oracle have reliable sources.
- [ ] Preconditions, data, and roles are prepared.
- [ ] Build, environment, config, and dependencies are confirmed.
- [ ] Observation points and required evidence are defined.
- [ ] Test impact and cleanup methods are evaluated.

### During Execution

- [ ] Follow steps accurately and log deviations.
- [ ] Record timestamp, test ID, build, and correlation ID.
- [ ] Observe relevant layers, not just UI or status codes.
- [ ] Never ignore failures or alter data to force a PASS.

### After Running

- [ ] Classify outcome as PASS/FAIL/BLOCKED/INCONCLUSIVE/NOT RUN.
- [ ] Archive expected and actual results with evidence.
- [ ] File or link defects when discrepancies occur.
- [ ] Clean up/restore test data per procedure.
- [ ] Clearly state environmental limitations and untested risks.

## 15. Practice Exercises

### Exercise 1 — Designing Dynamic Tests for Boundary Values

**Scenario:** An API allows product quantities from 1 to 10. Design inputs and expected results to test the valid range.

**Suggested answer:**

- 0: reject because below range.
- 1: accept if product is in stock.
- 2: accept.
- 9: accept.
- 10: accept if sufficient inventory.
- 11: reject because above range.
- Non-numeric string, null, and missing field: handle per validation contract.

Beyond responses, verify order or inventory data remains unchanged when requests are rejected.

### Exercise 2 — Distinguishing PASS and BLOCKED

**Scenario:** A payment test is properly designed, yet the provider's sandbox is under maintenance. A developer suggests marking it PASS because the adapter code passed unit tests.

**Suggested answer:**

The integration test cannot be marked PASS. The integration result is BLOCKED due to an unavailable dependency. Adapter unit tests can PASS as separate evidence, yet do not replace sandbox communication testing. Document what was verified and what remains missing.

### Exercise 3 — Multi-Layer Observation

**Scenario:** API returns 200 and UI displays "Enrollment successful," yet the database has no enrollment record.

Classify the result and list evidence to collect.

**Suggested answer:**

This is FAIL if the basis requires persisting enrollment before reporting success. Collect request/response, build, correlation ID, transaction logs, DB state, traces, and check timestamp. Check for asynchronous updates or reading a stale replica before concluding the failure mechanism. Expected/actual must state allowed wait times if the system uses eventual consistency.

## 16. Self-Check Questions

**Question 1.** What is the core difference between dynamic testing and static testing?  
**Answer:** Dynamic testing executes software and observes behavior; static testing evaluates artifacts without running the software.

**Question 2.** Why must environmental conditions be recorded when reporting results?  
**Answer:** Because behavior can depend on build, configuration, data, dependencies, devices, and timing; missing context makes results hard to reproduce.

**Question 3.** Is HTTP 200 enough to mark a payment test PASS?  
**Answer:** No. Business status, transaction, persisted data, and side effects must be checked per contract.

**Question 4.** When should a test be marked BLOCKED?  
**Answer:** When execution cannot proceed due to missing prerequisites such as environment, permissions, data, or dependencies; never count it as PASS.

**Question 5.** Why retest after fixing a defect?  
**Answer:** Retesting verifies the original failure is resolved; regression checks that the fix did not break related behavior.

**Question 6.** What does a passing test prove?  
**Answer:** The specific checked criteria passed under recorded conditions, data, version, and environment; it does not prove the entire software is defect-free.

## Key Takeaways

Dynamic testing evaluates software by **executing it under defined conditions, observing actual behavior, and comparing against a justified expected result**. Results are only trustworthy when testers control data, state, environment, dependencies, timing, and observation points.

Select levels, approaches, and techniques by objective/risk; combine UI, API, DB, events, logs, metrics, and traces as needed. Record PASS, FAIL, BLOCKED, or INCONCLUSIVE accurately, protect data, and bound side effects. Dynamic testing provides evidence of executed behavior, while static testing and other quality activities broaden product evaluation coverage.
