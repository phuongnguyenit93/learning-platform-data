# Error Guessing from Experience and Product History

A testing team prepares to release a new version of a ticket booking platform. Requirements clearly describe trip search, seat reservation, and payment flows; all documented test cases pass. However, an experienced tester remembers that previous versions suffered defects when two buyers picked the same seat, when payment callbacks arrived twice, and when departure dates crossed timezones. The tester proactively designs extra tests for these scenarios. A bug where expired seat holds still accepted payment is caught prior to release.

That is an example of **error guessing**: using experience, product familiarity, domain knowledge, and defect/incident history to anticipate where defects may hide, then designing tests to expose them. This technique is especially helpful when documentation omits scenarios, when the product has defect history, or when teams need to prioritize easily overlooked scenarios.

Error guessing is not blind guessing or random clicking. A solid guess is grounded, explicitly stating the condition likely to trigger the defect, its impact if it occurs, and how to observe the outcome. Once tested, the hypothesis is confirmed, refuted, or turned into a question needing clarification. When a defect is confirmed, the team should capture the lesson and add suitable regression tests.

This lesson belongs to the **Test Design Mindset** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. It explains how to leverage experience and product history in test design, distinguish error guessing from other techniques, craft testable hypotheses, prioritize by risk, and avoid biases that cause teams to miss defects.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain error guessing and its role in test design.
2. Distinguish grounded error guessing from random testing or purely spec-driven testing.
3. Mine defect reports, incidents, operational logs, user feedback, and recent changes to find risk areas.
4. Recognize common failure patterns across data, boundaries, states, concurrency, integrations, security, and configuration.
5. Turn an educated guess into a test condition, test scenario, and test case with clear expected results.
6. Prioritize tests by impact, likelihood, exposure, and detectability.
7. Combine error guessing with requirement analysis, structured test design, exploratory testing, and regression testing.
8. Record results, update product knowledge, and apply defect history to improve subsequent test cycles.

## 2. What Is Error Guessing?

**Error guessing** is a test design technique rooted in experience, professional intuition, product familiarity, understanding how humans commonly make mistakes, and historical problems. The tester anticipates where defects likely reside or which conditions readily expose failures, then constructs targeted tests.

A guess typically starts with questions:

- Where might developers or spec authors have misunderstood something?
- Which data values are easy to overlook?
- What happens when users act quickly, repeat actions, or change their minds?
- Which components caused bugs in earlier versions?
- When dependent services run slowly, drop connections, or return odd data, how does the system react?
- Which rules work for normal cases yet fail at boundaries?
- Which rare states would cause major damage if they ever occurred?

For example, if the product previously miscalculated discounts by including shipping fees in the discount base, the tester can predict new pricing formulas carry similar risk. They pick positive shipping fees, valid promo codes, and totals below the cap to distinguish the right formula from the wrong one.

### 2.1. Sources of an Error Guess

Guesses can come from:

- Personal experience testing similar products.
- Domain knowledge and error-prone business rules.
- Defect reports, bug backlogs, and fix histories.
- Incidents, postmortems, logs, metrics, and operational alerts.
- Customer feedback, support tickets, and user reviews.
- Recent changes in code, architecture, data, or dependencies.
- High-complexity areas with many states or branches.
- Touchpoints between humans, devices, services, and external systems.

Personal experience is helpful, though never the sole source. Blending multiple sources prevents a tester from checking only bugs they personally remember while missing new risks.

### 2.2. Output of Error Guessing

Output is not merely an idea list. Each guess should turn into:

1. **Failure hypothesis:** what could go wrong?
2. **Basis:** why suspect this?
3. **Triggering condition:** which data, state, or action sequence surfaces the issue?
4. **Expected result:** how must the system behave per the test basis?
5. **Observation point:** which responses, data, states, logs, or metrics to check?
6. **Priority:** what are the consequences and likelihood?
7. **Outcome:** confirmed, not observed under tested conditions, or needs further investigation.

If a guess lacks a reliable expected outcome, log it as an open question or risk to clarify instead of inventing rules.

## 3. How Does Error Guessing Differ from Random Testing?

Random testing can stumble upon unexpected cases, yet often lacks direction, justification, and repeatability. Error guessing is purposeful: the tester anticipates a specific failure mechanism and constructs data/conditions to probe it.

| Approach | Characteristics | Example |
|---|---|---|
| Error guessing | Uses experience and history to anticipate defects | Duplicate payment callbacks might issue two tickets |
| Random/ad hoc testing | Unstructured actions without explicit hypotheses or goals | Entering arbitrary strings into a form |
| Exploratory testing | Simultaneously learns product, designs, and executes tests based on observation | Exploring checkout flow and adapting direction upon spotting anomalies |
| Specification-based testing | Designs tests from requirements, rules, and contracts | Testing quantity field per specified domain bounds |
| Risk-based testing | Prioritizes by risk level | Allocating heavier testing to payments and authorization |

These approaches combine naturally. An exploratory session uses error guessing to steer exploration; risk-based testing decides which guesses run first; specification-based testing supplies expected results and valid boundaries.

### 3.1. A Good Guess Needs Justification

Example weak guess:

> Maybe the payment page breaks if you click around randomly.

Better guess:

> In the prior release, clicking submit payment twice on a slow connection generated two requests. After changing the confirm button and retry logic, one booking risks spawning two transactions. Send two nearly simultaneous requests with the same idempotency key and verify only one logical transaction exists.

The second guess cites history, the relevant change, the triggering condition, and a testable expectation.

### 3.2. Guesses Do Not Replace the Test Basis

A tester may suspect a behavior is buggy, yet still needs a basis to determine right vs. wrong. When policy is unclear, ask the product owner, BA, architect, or authorized stakeholder.

For example, can customers refund tickets after departure time? Experience from another app does not settle the issue. Find the current product's rule, then use experience to anticipate easily missed branches.

## 4. Mining Defect and Incident History

Product history is rich knowledge because it reveals under which conditions, in which components, and through which mechanisms the system previously failed. Do not read only bug titles; inspect reproduction conditions, root causes, impacts, and fixes applied.

### 4.1. Reading Defect Reports to Spot Failure Patterns

When reviewing a past defect, look for:

- **Symptom:** what did users or systems observe?
- **Conditions:** which data, state, timing, and action sequence occurred?
- **Scope:** which modules, APIs, devices, roles, or dependencies were involved?
- **Cause:** logic, data, race condition, configuration, or misunderstood requirement?
- **Impact:** how were data, money, permissions, availability, or UX affected?
- **Fix:** what change resolved it?
- **Post-fix test:** which test was added to prevent recurrence?
- **Repeatability:** does the same pattern appear in other modules?

One defect may signal a broader failure pattern. If a bug stemmed from inconsistent null handling, inspect other endpoints or components sharing the same pattern.

### 4.2. Reading Incidents and Postmortems

Incidents often expose dimensions that dev-environment tests fail to capture:

- Real production load and user distribution.
- Event timing or ordering.
- External dependencies and network glitches.
- Retry, timeout, and queue behaviors.
- Production configuration.
- Detection and recovery capabilities.
- Real customer impact.

Good postmortems focus on systems and conditions rather than blaming individuals. Testers can translate findings into new tests, monitoring checks, runbook validations, or non-functional tests.

### 4.3. Grouping Defects by Component and Mechanism

Group defects by:

| Dimension | Mining question |
|---|---|
| Component/module | Which modules accumulate defects frequently? |
| Failure type | Wrong logic, data, permissions, integration, or configuration? |
| Triggering condition | Boundary, state, load, timing, or specific action? |
| Detection stage | Requirement, code review, integration, system, or production? |
| Impact level | Does it touch money, data, security, or service availability? |
| Recurrence frequency | Do bugs with the same mechanism appear repeatedly? |
| Root cause | Process, architecture, design, code, test data, or operations? |

Grouping highlights areas needing extra tests. Still, high defect counts can mean a module was tested more thoroughly rather than being inherently lower quality. Interpret counts alongside usage, complexity, and test scope.

### 4.4. Turning One Incident into New Hypotheses

Example incident: the system sent duplicate confirmation notifications when the notification provider responded slowly.

Follow-up questions:

- What if the provider receives the message yet the response drops?
- What if a worker reprocesses the same message after restart?
- What if two workers pull the same message?
- What if the user clicks resend from the UI?
- What if a callback arrives after the booking was cancelled?

Each question can yield a separate test condition. Select scenarios by contract and risk rather than forcing every variant into E2E tests.

## 5. Common Failure Patterns to Inspire Tests

The patterns below are heuristics—not an exhaustive list, and not every system suffers all of them. Use them to ask questions, then verify against your product's architecture, requirements, and risks.

### 5.1. Empty Data, Nulls, and Missing Fields

Bugs often appear when code assumes every field always holds a value.

Guesses:

- Optional field omitted.
- Value is `null` instead of an empty string.
- Collection has zero elements.
- API returns an object missing a field.
- Linked record has been deleted.

Example: customer profile lacks a phone number; checkout still invokes a phone-formatting helper and crashes.

Test idea: create an account missing optional fields, open the page, and run related actions; expected is rule-compliant handling without crashes or fake data.

### 5.2. Boundary Values and Limits

Bugs can hide in `<`, `<=`, `>`, `>=`, lengths, quantity limits, or timeouts.

Guesses:

- Values just below, at, and just above limits.
- Values `0`, negative, or very large.
- String lengths at max and max + 1 character.
- Start/end of periods, month ends, leap years.
- Exact deadline or just expired timestamps.

Example: seats are held for 7 minutes; the system may compare wrongly right at the expiration boundary.

Test idea: test before, at, and after the boundary using a controlled clock; expected outcomes come from approved expiration rules.

### 5.3. Special Values and Formatting

Characters or values that can break processing:

- Unicode, Vietnamese diacritics, emoji, and combining characters.
- Quotes, slashes, control characters.
- Leading/trailing whitespace or multiple spaces.
- Very long strings.
- Date formats, decimals, and locale separators.
- Filenames with spaces or special characters.

Do not assume every unusual character must be rejected. Expected behavior depends on contract: accept and process properly, normalize, or reject with a clear message.

### 5.4. Invalid States or Wrong State Transitions

Bugs occur when operations run in disallowed states or transition out of order.

Guesses:

- Paying for a cancelled booking.
- Cancelling an already-refunded transaction.
- Unlocking a deleted account.
- Delivering a success callback after terminal failure.
- Performing the same operation twice.

Test idea: set up each state, send allowed/forbidden actions, and verify final state, side effects, and audits.

### 5.5. Repeated Actions, Retries, and Idempotency

Users double-click buttons; clients retry after timeouts; message brokers redeliver messages.

Guesses:

- Double-clicking the pay button.
- Submitting the same request twice.
- Duplicate callbacks/events delivered.
- Client loses response after server processed.
- Worker restarts mid-processing.

Test idea: resend with the same idempotency key or event ID; expected is one logical transaction, one resource issuance, and contract-compliant consistent state.

### 5.6. Concurrency and Race Conditions

Contention defects appear when multiple tasks read/write the same resource nearly simultaneously.

Guesses:

- Two buyers hold the last seat.
- Two staff edit the same order.
- Two requests redeem a single-use promo code.
- One request cancels while another pays.
- Two workers process the same job.

Test idea: use barriers or synchronization to fire near-simultaneous requests, then check final data invariants. Inspecting individual responses alone can miss two transactions both succeeding.

### 5.7. Time, Timezones, and Calendars

Timing defects are hard to reproduce because they depend on clocks, locales, DST, or day rollovers.

Guesses:

- Users in different timezones.
- Transactions exactly at midnight.
- Month-end or leap-year dates.
- Just-expired deadlines.
- Clock skew between app server and database.
- Delayed job rerun.

Test idea: check the same instant across UTC and display timezones; verify storage, comparison, and rendering against rules.

### 5.8. Rounding and Monetary Calculations

Bugs surface in precision, operation ordering, units, and rounding modes.

Guesses:

- Percentage computed before or after taxes/fees.
- Rounding per line item vs. final total.
- Currencies with different decimal digits.
- Values right at caps/limits.
- Currency or unit conversions.

Test idea: pick amounts with fractional parts and positive fees to distinguish formulas; expected values are computed independently per approved rules.

### 5.9. Authorization and Data Boundaries

Bugs arise when systems check permissions only in the UI, trust client-supplied IDs, or confuse resource owners.

Guesses:

- Customer A swaps IDs to read customer B's resources.
- Low-privilege user calls admin APIs.
- Old tokens still work after revocation.
- Account moves groups yet old permissions stay cached.
- Exports/reports leak out-of-scope data.

Test idea: use two independent identities and separate resources, invoke APIs directly, and verify both responses and side effects.

### 5.10. Integrations and Network Failures

Systems often assume dependencies answer quickly and cleanly. In reality, timeouts, transient errors, schema mismatches, or disconnects happen.

Guesses:

- Service returns 5xx or times out.
- Response misses a required field.
- Callback arrives late or out of order.
- DNS/network interruption.
- Integration token expires.
- Partner API version changes.

Test idea: simulate dependency failures in test environments; expected is controlled handling without half-baked states, recovering per policy.

### 5.11. Caches and Stale Data

Caches can hold stale data or fail to invalidate upon updates.

Guesses:

- Price or stock changed yet UI still serves cached info.
- Permission revoked yet cache still grants access.
- One user sees data from a prior session.
- Cache key omits tenant/user/locale.

Test idea: mutate source data, re-fetch per cache policy, and verify updated data; test cache isolation across users.

### 5.12. Configuration, Feature Flags, and Migrations

Bugs may lie not in business code, but in environment config or data upgrades.

Guesses:

- Flag enabled in staging yet off in production.
- Wrong secret or endpoint.
- Different defaults across environments.
- Migration fails on legacy/null data.
- Rollback incompatible with new schema.
- Overly permissive default access config.

Test idea: verify deployed config, migrations on representative data copies, and planned rollback paths.

### 5.13. Resources and Load

Bugs surface under resource exhaustion or load spikes.

Guesses:

- Connection pool exhausted.
- Queue backlog grows unprocessed.
- Memory leaks over time.
- File handles or threads not released.
- Long-running requests starve workers.

Test idea: run suitable workloads and durations while observing latency, throughput, error rate, queue depth, and resource usage—not just whether responses return.

## 6. Crafting Failure Hypotheses from Product History

One past defect can inspire multiple new hypotheses. The workflow below prevents mechanically copying old tests without grasping the mechanism.

### 6.1. Workflow from Defect to Test Idea

1. **Read the defect:** understand symptoms and reproduction conditions.
2. **Identify the mechanism:** boundary, state, permission, concurrency, data, or dependency?
3. **Locate similar areas:** do other modules reuse the same pattern or component?
4. **Formulate hypotheses:** where else could this mechanism fail?
5. **Define triggering conditions:** data, timing, ordering, role, or environment.
6. **Identify the oracle:** which rule defines correct behavior?
7. **Design the test:** pick level, data, and observation points.
8. **Prioritize:** assess impact, likelihood, and exposure.
9. **Record outcomes:** confirmed, not observed under tested conditions, or needs investigation.
10. **Update knowledge:** link test to defect/risk and add regression where suitable.

### 6.2. Example: Invoice Rounding Bug

Past defect: cart total drifted by 1 unit when multiple line items had fractional values.

Expanded hypotheses:

- Shipping fees with fractional parts may round wrongly.
- Tax calculated on rounded subtotal vs. per line may be inconsistent.
- Partial refunds may use a different rounding formula.
- Reconciliation reports may sum rounded lines differently from invoices.

Test conditions:

- Multiple line items with fractions.
- Positive shipping fee with fractions.
- Partial refund.
- Cross-check invoice, payment amount, and report.

Expected outcomes must come from approved currency rules, not inferred from old version behavior.

### 6.3. Example: Late-Callback Incident

Incident: successful payment callback arrived after the booking expired and released the seat. The system still marked the booking PAID while the seat was sold to someone else.

Guesses:

- Success callback arrives after CANCELLED state.
- Failure callback arrives after success callback.
- Callback for an old booking arrives after buyer creates a new booking.
- Callback duplicated during retry.
- Two callbacks arrive concurrently.

Tests must check invariants: a booking cannot be simultaneously cancelled/released and confirmed paid inconsistently; handling must follow defined policies for late transactions and refunds/reconciliation.

## 7. Converting Guesses into Test Conditions and Test Cases

A guess becomes verifiable only with conditions, expected results, and observation methods.

### 7.1. Guess Recording Template

| Field | What to record |
|---|---|
| Hypothesis ID | Unique hypothesis identifier |
| Source | Which defect/incident/change/experience prompted it |
| Suspected failure | What might go wrong |
| Triggering condition | Data, state, timing, or actions that trigger it |
| Impact | Consequences if it occurs |
| Test basis/oracle | Rule or requirement used to judge |
| Observation | Responses, states, data, logs, metrics to inspect |
| Priority | Priority level and rationale |
| Result | Confirmed, not observed, inconclusive, or needs clarification |
| Follow-up | Defects, test cases, regression, requirements, or monitoring to update |

### 7.2. Example Verifiable Guess

**Source:** past incident involving duplicate callbacks.

**Hypothesis:** processing a success callback twice might issue two tickets for the same booking.

**Condition:** valid booking, same event ID delivered twice, second arrives after the first finished processing.

**Expected:** only one logical transaction and one valid ticket; consistent booking/payment state.

**Observation:** transaction count, ticket count, booking state, event logs, and callback responses.

**Test level:** integration to check event handling; system if full ticket-issuance journey needs verification.

### 7.3. From Test Idea to Test Case

~~~text
Test idea:
  Two successful bookings might be created for the same seat under concurrent requests.

Test condition:
  Two distinct buyers confirm the same seat/trip nearly simultaneously.

Preconditions:
  Seat available; two independent accounts; environment supports request synchronization.

Actions:
  Send two confirmation requests for the same seat via a barrier.

Expected:
  At most one booking confirmed; inventory holds one valid owner;
  no two tickets issued for the same seat/trip.

Evidence:
  Both request responses, booking records, inventory state, ticket records.
~~~

This test case can run repeatedly with reset data. Judge outcomes by final state rather than individual request responses alone.

## 8. Prioritizing Guesses by Risk

Testers can generate more hypotheses than time permits testing. Select by risk and information value.

### 8.1. Prioritization Factors

- **Impact:** consequences if it fails: financial loss, data exposure, wrong decisions, downtime, or poor UX.
- **Likelihood:** probability of occurrence given complexity, history, changes, and triggers.
- **Exposure:** number of users, transactions, or records affected.
- **Detectability:** ability to spot the defect before impact occurs.
- **Change relevance:** how closely current changes touch the suspected area.
- **Evidence gap:** how much existing evidence already guards this risk?
- **Test cost:** time and setup needed to verify.

### 8.2. Example Matrix

The 1–5 scale below merely aids discussion. Numbers are not statistical probabilities and must be calibrated to your organization's risk framework.

| Guess | Impact | Likelihood | Exposure | Reference priority | Rationale |
|---|---:|---:|---:|---|---|
| Duplicate callback issues two tickets | 5 | 3 | 4 | Very high | Risks double charge/issuance |
| Customer A reads B's ticket | 5 | 2 | 4 | Very high | Privacy and security risk |
| Two customers hold same seat | 5 | 4 | 4 | Very high | Race condition affecting ticketing |
| Wrong date format in rare locale | 3 | 3 | 2 | Medium | Depends on market and config |
| Minor secondary label misaligned | 1 | 2 | 2 | Low | Small impact unless blocking actions |

Severe risks may require testing even when likelihood is low. Do not let simple multiplication replace professional judgment, security obligations, or mandatory criteria.

### 8.3. Prioritizing by Change

A guess may be broadly important yet weakly tied to current changes. Conversely, a small tweak in a sensitive module can merit deep testing.

Examples:

- Editing authorization logic: prioritize roles, ownership, tokens, and permission caches.
- Upgrading a date/time library: prioritize timezones, DST, month ends, and serialization.
- Changing a database driver: prioritize transactions, nulls, precision, ordering, and connection failures.
- Modifying payment callbacks: prioritize retries, duplicates, ordering, timeouts, and reconciliation.

Impact analysis focuses hypotheses on changed areas and their dependencies.

## 9. Combining Error Guessing with Test Design Techniques

Error guessing usually generates ideas on where to probe. Structured techniques specify concrete data and scope.

| Technique | How to combine |
|---|---|
| Equivalence partitioning | Guess which data classes are failure-prone, then partition them |
| Boundary value analysis | Use limit defect history to choose values hugging borders |
| Decision tables | Analyze easily overlooked business condition combinations |
| State transition testing | Use old state bugs to uncover bad transitions or invalid states |
| Pairwise/combinatorial testing | Combine configuration factors likely to interact |
| Use-case/scenario testing | Build journeys with failure conditions inspired by incidents |
| Exploratory testing | Use hypotheses to guide exploration and adapt from observations |
| Risk-based testing | Order hypotheses by impact and likelihood |

### 9.1. Example Combining Boundary Analysis

History shows bugs arose at max quantity 99. Rather than trying only 99, apply boundary value analysis:

| Value | Target |
|---:|---|
| 0 | Below valid domain |
| 1 | Valid lower boundary |
| 2 | Near lower boundary |
| 98 | Near upper boundary |
| 99 | Valid upper boundary |
| 100 | Above valid domain |

Expected outcomes must reflect the contract. If integer-typed, also examine null, strings, and decimals per input rules.

### 9.2. Example Combining State Transitions

Past defect: cancelled orders still accepted success payment callbacks and transitioned to PAID.

Model the states:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PAID: payment confirmed
    PENDING --> CANCELLED: cancel / hold expired
    PAID --> REFUNDED: refund accepted
    CANCELLED --> PAID: callback late (suspected invalid)
    PAID --> PAID: duplicate callback
~~~

The diagram highlights areas to question without declaring transitions valid or invalid on its own. Confirm the late-transaction policy. Then design tests for callbacks arriving before/after cancellation, duplicate callbacks, and concurrent events; expected outcomes must state final state and financial handling per contract.

## 10. Using User Feedback and Operational Data

Not every problem gets logged as a defect in a bug tracker. Users report "screen froze," "never got my ticket," or "charged twice" without reproduction steps.

### 10.1. Feedback Sources

- Support tickets and complaints.
- App reviews and surveys.
- Properly collected session replays or analytics.
- Error logs and distributed traces.
- Latency, error rate, queue depth, and resource metrics.
- SRE alerts and incident timelines.
- Refund, cancellation, or failed-transaction data.

### 10.2. From Symptom to Hypothesis

Feedback "customer didn't get a ticket" could stem from:

- Payment succeeded yet callback was lost.
- Booking failed to transition state.
- Notification provider delayed.
- Wrong or bounced email address.
- Ticket issued yet hidden by cache.

Do not jump immediately to testing only the first guess. Gather correlation IDs, transaction states, and logs to narrow down causes. Then design tests for the confirmed mechanism and related scenarios.

### 10.3. Protect Operational Data

When mining logs, tickets, or telemetry:

- Follow access controls and retention policies.
- Mask or scrub PII, tokens, and secrets.
- Never copy real customer data into test environments without authorization and safeguards.
- Do not infer personal identities or behaviors from insufficient data.
- Use only data necessary for the testing objective.

## 11. Biases and Limitations of Experience

Experience spots familiar failure patterns fast, yet can also bias testers toward what they already know.

### 11.1. Availability Bias

A defect that caused a major outage stays top of mind, leading testers to test for it everywhere while missing newer risks.

**Mitigation:** combine defect history with requirements, change impact, risk assessment, and operational data; never let one incident dictate the whole scope.

### 11.2. Confirmation Bias

Believing a module is buggy, a tester may look only for supporting evidence while ignoring contrary outcomes.

**Mitigation:** pre-define expected results, falsification criteria, and evidence to collect; ask peers to review interpretations.

### 11.3. Familiarity Bias

Testers who know the product well may unconsciously skip setup steps or assume users follow happy steps.

**Mitigation:** test with fresh accounts, clean states, varied roles, and newcomers; walk flows from a user perspective.

### 11.4. Anchoring

An initial guess can blind the team to other causes. For instance, seeing slow checkout and blaming the gateway while an internal queue is the real bottleneck.

**Mitigation:** list competing hypotheses and use logs/traces and isolated probes to distinguish them.

### 11.5. Overgeneralization

A defect in module A does not prove module B uses the same implementation or shares the same defect.

**Mitigation:** verify patterns, dependencies, and code paths before transferring hypotheses elsewhere.

### 11.6. Experience Does Not Replace Users and Domain Experts

Testers may know technology while missing business policy, industry regulations, or how real users work.

**Mitigation:** collaborate with BAs, product owners, developers, security, operations, and representative users when needed. Clarify rules before locking expected results.

## 12. Recording Outcomes of a Guess

Not every guess uncovers a defect. Recording outcomes clearly separates what was checked from what remains unproven.

### 12.1. Result Statuses

| Result | Meaning |
|---|---|
| **Confirmed defect** | Test showed actual violates grounded expected |
| **Not observed** | Could not reproduce under tested conditions |
| **Inconclusive** | Conditions, data, or evidence insufficient to decide |
| **Needs clarification** | Expected behavior or policy unclear |
| **Accepted risk** | Authorized stakeholder accepted risk with documented rationale |
| **Improvement idea** | Opportunity for improvement, not a defect by current criteria |

"Could not reproduce" does not mean "defect-free." Record exact test conditions, run counts, environment, and limitations.

### 12.2. Error Guessing Record Template

| Field | Example |
|---|---|
| Hypothesis ID | EG-PAY-004 |
| Source | Incident where callback arrived twice |
| Suspected issue | Two tickets issued for the same booking |
| Trigger | Resend event ID after first completed processing |
| Test basis | Idempotency rule and payment contract |
| Expected | One logical transaction, one valid ticket |
| Observation | Two events received, one transaction and one ticket persisted |
| Result | Not observed under tested conditions |
| Limitation | Concurrent processing across two workers was not tested |
| Follow-up | Add concurrency test |

This example shows how even a run that fails to reproduce the issue uncovers another gap: concurrency remains untested.

### 12.3. When a Guess Uncovers a Defect

Bug reports need:

- Symptom-focused title.
- Build, environment, and configuration.
- Preconditions and data.
- Reproduction steps.
- Expected vs. actual.
- Redacted/sanitized evidence.
- Impact and severity per project criteria.
- Links to hypothesis, past defect, or source incident.

Do not state unverified guesses as root cause facts. Separate "observations" from "suspected cause."

## 13. Turning Outcomes into Regression Tests and Reusable Knowledge

A guess that confirms a defect should yield reusable lessons.

### 13.1. Closing the Loop

1. Confirm defect with expected basis and evidence.
2. Investigate root cause or failure mechanism.
3. Choose the right test level to guard the mechanism.
4. Create a test case with clear ID and objective.
5. Link test to requirement/risk/defect.
6. Run against the buggy version if safely reproducible.
7. Run confirmation testing after the fix.
8. Select regression tests for related areas.
9. Update checklists, heuristics, or docs when patterns can recur.

### 13.2. Save Lessons, Not Only Tests

Test cases record how to verify one specific condition. Heuristics capture reusable thinking patterns.

Example:

- **Specific test:** sending callback ID EVT-123 twice does not create two tickets.
- **Heuristic:** for every event/message flow with retries or at-least-once delivery, test duplicates, ordering, and idempotency.

Saving both guards past defects while reminding teams how to spot similar bugs in new features.

### 13.3. Updating Knowledge Without Bloating Suites

When a pattern has coverage across levels:

- Keep tests with distinct defect-detection value.
- Merge exact duplicates without losing coverage.
- Match unit/integration/system levels to the mechanism.
- Write reusable heuristics instead of copying dozens of identical tests.
- Review old tests when requirements or architectures evolve.

## 14. Running an Effective Error-Guessing Session

A brief session helps teams catch risks missed by spec-based tests.

### 14.1. Preparation

- Pick a specific feature, release, or module.
- Review recent changes and related defect/incident history.
- Prepare flow diagrams, state models, and dependency maps.
- Identify test basis and stakeholders who can clarify rules.
- Select safe environments and test data.
- Set session duration and hypothesis logging format.

### 14.2. During the Session

1. Change authors describe what changed.
2. Testers and experts call out failure-prone zones backed by evidence.
3. Group translates each idea into triggering conditions and expected results.
4. Evaluate impact/likelihood/exposure.
5. Select feasible checks and assign owners.
6. Log questions needing owner answers before concluding.

### 14.3. After the Session

- Execute prioritized tests.
- Record results and evidence.
- Log defects or clarification requests where needed.
- Add regression tests for confirmed defects.
- Update risk registers and checklists.
- Record untested hypotheses along with reasons and owners.

Do not use idea counts as a success metric. Value lies in hypothesis quality, risk levels examined, and lessons turned into action.

## 15. End-to-End Example: Error Guessing in a Ticket Booking System

Suppose the team prepares to release changes touching seat holds and payment. History records three incidents: double-sold seats, duplicate callbacks, and wrong displayed departure times.

### 15.1. Hypothesis Map

| Source | Hypothesis | Verification condition | Key expected outcome |
|---|---|---|---|
| Double-sold seat incident | Two requests confirming the same seat could both succeed | Two buyers, same trip/seat, concurrent requests | At most one valid booking/ticket |
| Duplicate callback incident | Repeated events create extra transactions or tickets | Send same event ID multiple times | Idempotent per contract |
| Wrong-time ticket | Display timezone differs from stored timezone | Users in different locales/timezones | Displayed time matches rules |
| Expired-hold defect | Expired booking still accepts payment | Act just before, at, and just after deadline | Never confirm expired states unlawfully |
| Payment adapter change | Timeout leaves half-finished state | Payment succeeds yet client loses response | Consistent state and reconciliation |

### 15.2. Detailed Concurrency Test Case

**Objective:** detect whether two buyers can both confirm the same seat.

**Preconditions:**

- Seat A12 on trip T01 is available.
- Buyers A and B hold independent accounts.
- No prior hold booking exists.
- Environment supports synchronizing request submission timing.

**Steps:**

1. Create two independent sessions.
2. Prepare two requests confirming seat A12.
3. Use a barrier to send both requests nearly simultaneously.
4. Capture both responses.
5. Query booking, inventory, and ticket states.

**Expected:**

- No more than one valid confirmed booking exists for A12/T01.
- Inventory links the seat to at most one valid booking.
- Two tickets are not issued.
- The other request receives rejection/unavailable status per contract.

**Evidence:** responses, booking IDs, inventory state, ticket IDs, and correlation IDs.

One passing run does not prove race conditions do not exist in all scenarios. Repeated runs, varying delays, and testing at the right integration level may be needed.

### 15.3. Distinguishing Hypotheses from Conclusions

If two concurrent requests produce only one booking, the accurate conclusion is:

> No double-sold seat was observed across the executed runs with the recorded data, build, and environment.

Do not conclude:

> The system cannot double-sell seats.

The second conclusion overreaches the evidence. Reports must state run counts, concurrency conditions, limitations, and accompanying tests.

## 16. Common Mistakes When Using Error Guessing

| Mistake | Consequence | Improvement |
|---|---|---|
| Guessing randomly without basis | Many actions, little useful evidence | Anchor hypotheses in defects, changes, architecture, or risks |
| Checking only previously seen bugs | Misses new risks and areas lacking history | Pair with requirements, change impact, and risk analysis |
| Treating guesses as expected rules | Imposes unapproved behavior | Check test basis or mark needs clarification |
| Testing only UI | Misses APIs, data, side effects, and permissions | Choose observation points matched to risks |
| Failing to record reproduction conditions | Cannot repeat or convert to regression | Record data, states, build, environment, and steps |
| Jumping to root causes too early | Misdirects investigation | Separate observations from hypotheses |
| Treating "not reproduced" as "no bug" | Ignores rare or uncontrolled conditions | Record limits, rerun targeted tests, collect more evidence |
| Using defect history to rank individuals | Discourages sharing and breeds blame | Analyze mechanisms and systems, never blame people |
| Turning every idea into an E2E test | Slow, redundant, hard-to-maintain suite | Pick lowest level capable of checking the mechanism |
| Failing to update heuristics after incidents | Same pattern keeps slipping through | Close loop with regression tests and reusable lessons |

## 17. Practice Exercises

### Exercise 1 — Generating Guesses from an Old Defect

Old defect: system applied discounts to shipping fees even though requirements allowed discounting merchandise only. Generate three related hypotheses and specify data to distinguish right vs. wrong formulas.

**Hint:** positive shipping fee; discount near cap; multiple fractional line items; compute expected values independently per approved rules.

### Exercise 2 — From Incident to Test Conditions

Incident: users were charged yet received no ticket when payment callbacks arrived late. State at least four test conditions.

**Hint:** callback after timeout, callback after booking expiration, duplicate callbacks, out-of-order callbacks, client retry with same idempotency key, and booking service temporarily unavailable.

### Exercise 3 — Distinguishing Guesses from Expected Results

A tester believes locked accounts should unlock automatically after 30 minutes, though requirements state no duration. Can this be written as an expected result?

**Answer:** No. It is an assumption requiring owner clarification. Log a hypothesis/question and test confirmed rules; never turn experience from another product into expected behavior.

### Exercise 4 — Selecting Relevant Failure Patterns

A change upgrades the date/time library. List guesses to check.

**Hint:** timezones, DST, month ends, leap years, serialization, UTC/local conversions, exact deadline timestamps, and clock skew across services.

### Exercise 5 — Prioritizing Hypotheses

You have three ideas: misaligned icon color, customer viewing another user's order, and duplicate callback double-charging. Rank them and explain.

**Hint:** typically prioritize data exposure and double-charging due to high impact; still weigh mandatory rules and likelihood. UI color bugs usually rank lower unless impacting usability or accessibility.

### Exercise 6 — Writing a Test Case from a Hypothesis

Hypothesis: two buyers might both reserve the last seat. Write objective, preconditions, actions, expected results, and evidence.

**Hint:** two accounts, same trip/seat, concurrent requests; expected at most one valid booking; evidence includes responses, inventory, booking, and ticket records.

### Exercise 7 — Interpreting Results

A duplicate-callback test ran 20 times without reproducing duplicate tickets. Can you declare the bug eliminated completely?

**Answer:** No. Conclude only "not observed under the recorded conditions and run count." Consider concurrency, timing, queue/restarts, and other bounds.

### Exercise 8 — Spotting Bias

A tester tests only timezone bugs because they once hit a timezone outage, even though the current change alters authorization. Which bias may be operating and how do you correct it?

**Hint:** availability bias or familiarity bias. Use change impact and risk assessment to cover permissions/ownership while retaining timezone checks if impacted.

## 18. Error-Guessing Checklist

- [ ] Guesses tie to concrete sources: experience, defects, incidents, feedback, changes, or architecture.
- [ ] Clearly describes what could fail and its impact.
- [ ] Specifies triggering conditions: data, state, timing, permissions, or ordering.
- [ ] Has a test basis/oracle to verify right behavior.
- [ ] Logs questions when expected behavior is unclear instead of inventing rules.
- [ ] Selects appropriate test level and observation points.
- [ ] Prioritizes by impact, likelihood, exposure, and evidence gaps.
- [ ] Checks relevant patterns: nulls, boundaries, states, retries, concurrency, timezones, money, permissions, integrations, caches, and configuration.
- [ ] Uses data capable of separating right behavior from wrong behavior.
- [ ] Records build, environment, data, steps, expected, actual, and evidence.
- [ ] Distinguishes confirmed, not observed, inconclusive, and needs clarification.
- [ ] Avoids asserting unverified hypotheses as root cause.
- [ ] Converts confirmed defects into regression tests at suitable levels.
- [ ] Updates heuristics/checklists and shares lessons.
- [ ] Checks for biases and seeks other specialist perspectives when needed.

## 19. Takeaway

**Error guessing from experience and product history is a purposeful way to anticipate failure-prone areas and turn predictions into verifiable tests.** Strong sources include defect reports, incidents, user feedback, operational logs, recent changes, architecture, and domain knowledge.

Look for patterns like null data, boundaries, bad states, retries, concurrency, timing, rounding, authorization, integrations, caches, and configuration. Each guess needs triggers, a test-basis-grounded expected outcome, observation points, and risk-based priority. Pair error guessing with structured test design techniques to turn ideas into clear test cases.

Experience guides us yet also creates bias. Failure to reproduce never proves absence of defects; baselines or history never replace current requirements; and cause hypotheses are not confirmed facts. When a defect is proven, save evidence, add regression tests, and update shared knowledge so the team catches issues faster in upcoming changes.
