# Quality Requirements Need Clear Measurement or Observation Conditions

## 1. From "Fast, Stable, Easy to Use" to Verifiable Requirements

A development team receives a requirement: "The room booking page must load fast, the system must be stable, and be easy to use." Developers may optimize the API, testers may measure response time, and the product owner may expect users to complete tasks smoothly. Yet without defining what "fast," "stable," and "easy to use" mean in this specific context, everyone evaluates them differently. The team struggles to agree on **when the requirement is met**.

Quality requirements typically describe attributes such as performance, reliability, security, usability, accessibility, compatibility, or maintainability. To be testable, a requirement must specify **evaluation conditions, measurable metrics or observable behaviors, acceptance thresholds, and evidence-collection methods**.

In the **Requirements and Criteria** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module, this lesson helps you turn vague adjectives into measurable or observable requirements. After this lesson, you can:

1. Distinguish functional requirements from quality requirements and spot untestable wording.
2. Write quality requirements with target object, conditions, metrics/behaviors, thresholds, and evaluation methods.
3. Choose appropriate metrics such as p95 latency, error rate, recovery time, task completion rate, or accessibility behaviors.
4. Distinguish targets, acceptance thresholds, baselines, and test conditions.
5. Build test oracles for quantitative and qualitative requirements, including boundary handling.
6. Trace quality requirements to test conditions, test cases, evidence, and residual risks.

**Running scenario (learning assumption):** A meeting room booking application with a web UI, API, and database. Numbers and thresholds in this lesson are only examples for learning how to write requirements; they are not universal standards or commitments for any real system.

## 2. What Are Quality Requirements and Why Need Clear Criteria?

### 2.1. Functional and Quality Requirements Answer Two Different Questions

- **Functional requirement:** what must the system do, which rules does it process, which inputs does it take, and what results does it produce?
- **Quality requirement:** how well must the system perform that function, under what conditions, and within what acceptance bounds?

Examples:

| Type | Statement | What Needs Checking |
| --- | --- | --- |
| Functional | Users can book an available room | Valid booking creates schedule per rules |
| Performance quality | Booking API responds within agreed limit at reference load | Response time by percentile, load, and error rate |
| Reliability quality | After service restarts, confirmed bookings remain intact | Data integrity after recovery |
| Usability quality | First-time users can complete booking without help exceeding criteria | Task observation, operational errors, and completion rate |
| Security quality | Unauthorized users cannot read or cancel others' bookings | Permission checks on API and returned data |

A feature can be **functionally correct yet fail on quality**. For instance, an API creates bookings accurately yet takes 15 seconds to respond during peak hours. Conversely, a page can load very fast yet create double bookings. Separate test bases are needed for both groups.

### 2.2. Quality Cannot Be Measured by a Single Number

Different quality attributes require different methods:

| Attribute | Quality Question | Common Evidence |
| --- | --- | --- |
| **Functional suitability** | Are functions complete, accurate, and fit for purpose? | Business test cases, oracles, output checks |
| **Performance efficiency** | How are response time, throughput, and resource usage? | Load tests, latency percentiles, throughput, resource metrics |
| **Reliability** | How does the system maintain and recover operation upon failure? | Soak/failover/recovery tests, availability, error logs |
| **Security** | How are confidentiality, integrity, authentication, and authorization protected? | Security tests, threat-based checks, audit logs |
| **Usability** | Can users complete tasks effectively and understandably? | Usability tests, task success, duration, and observation |
| **Accessibility** | Can users with diverse needs and interaction modes access features? | Keyboard, screen reader, chosen accessibility criteria |
| **Compatibility** | Does the system work properly across required environments/devices? | Browser, device, API matrices and execution results |
| **Maintainability** | Can the system be modified, analyzed, and tested effectively? | Reviews, code structure, complexity, fix time, and tests |
| **Portability** | Can the system deploy/run in other target environments? | Installation, configuration, and environment-migration checks |

This table is a suggested grouping, not an exhaustive list for every product. Choose attributes based on **goals, users, architecture, and consequences of failure**.

## 3. Structure of a Verifiable Quality Requirement

### 3.1. Six Components to Clarify

A useful quality requirement usually includes these components:

1. **Object / attribute:** which component, flow, or user group is evaluated?
2. **Conditions:** which load, data, device, network, time, state, or configuration?
3. **Observable metric / behavior:** which duration, rate, count, outcome, or specific behavior is evaluated?
4. **Threshold / acceptance criterion:** which values pass and which fail?
5. **Method and measurement source:** which tool, start/end points, sampling method, and data source?
6. **Scope and exclusions:** which environments, versions, and flows are in scope; what is excluded?

You can use this template:

> **Under [conditions and scope], [object] must [achieve metric/behavior] with [threshold or criterion], evaluated by [method/measurement point] over [time window or trial count].**

This template does not force one long sentence. It can be split into a requirement and an accompanying measurement-criteria table, as long as everyone shares the same understanding.

### 3.2. Examples Turning Vague Statements into Verifiable Ones

| Vague Statement | Problem | Verifiable Version (Hypothetical) |
| --- | --- | --- |
| Page must be fast | Unclear which page, what load, measured from where | Under 50 concurrent virtual users, p95 duration from sending room-search request to receiving response must be ≤ 2 seconds in a 10-minute test |
| System must be stable | Does not define failures or evaluation duration | In an 8-hour soak test at reference load, request error rate does not exceed agreed threshold and no uncontrolled memory growth is detected |
| Easy to use | Does not identify users, tasks, or criteria | At least 9/10 participants from the target group complete the room-booking task without direct assistance in the described scenario |
| Good security | Does not name assets or forbidden actions | Accounts without manager rights cannot read or cancel another person's booking via UI or API; data state remains unchanged |
| Compatible with all browsers | "All" has no finite scope | Room-booking functionality passes the defined test suite on browser and OS versions listed in the support matrix |
| Fast recovery | Unclear which component recovers and from when | After killing the primary API process in a test recovery environment, the service must resume accepting requests successfully in ≤ 5 minutes, with confirmed booking data intact |

Thresholds like 2 seconds, 8 hours, 9/10, or 5 minutes only **illustrate how to write**. Do not treat them as standards for every application. Product, architecture, operations, and relevant stakeholders must agree on thresholds based on needs, risks, costs, and technical capacity.

### 3.3. Testable Requirements Do Not Always Require Numbers Only

Some attributes cannot be fully described by a single number. Examples:

- Users can navigate the form via keyboard and perceive focus clearly.
- When booking fails, the UI does not falsely show a Confirmed status.
- Users know how to recover when a slot was just taken by someone else.
- Error details do not expose sensitive data.

These statements remain verifiable if they describe **observable behavior, context, pass criteria, and evidence-collection methods**. Quantification is one way to increase clarity, not the only condition for testability.

## 4. Measurement: Pick the Right Metric Before Picking the Threshold

### 4.1. Do Not Use One Metric for Multiple Goals

For example, "fast page" could mean:

- Initial HTML document load time.
- API response time.
- Time until critical content renders.
- Time for a user to finish a task.
- End-to-end transaction processing time.

These measurements are not interchangeable. The API may return fast while the UI remains slow due to JavaScript, images, extra requests, or layout choices.

### 4.2. Common Performance Metrics

| Metric | Meaning | Notes |
| --- | --- | --- |
| **Response time / latency** | Time from start point to end point of a request or operation | Must define measurement boundaries and units |
| **p50 / median** | 50% of samples take no longer than this value | Represents typical middle, hides slow tail |
| **p95 / p99** | 95% / 99% of samples take no longer than this value | Useful for seeing slow tail of distribution; needs sufficient samples |
| **Throughput** | Completed requests/transactions per unit time | Must state whether successful requests or total requests |
| **Error rate** | Ratio of failed requests or transactions as defined | Classify client errors, server errors, timeouts, and business errors |
| **Resource utilization** | CPU, memory, disk I/O, network, connection pools | Measure alongside load and duration; high usage is not automatically a failure without criteria |
| **Queue depth / lag** | Pending jobs or background processing delay | Important in asynchronous architectures |
| **Saturation** | Degree to which the system hits resource/service limits | Helps spot bottlenecks and scalability limits |

**Averages can hide very slow requests.** For instance, 95 requests take 0.5 seconds and 5 requests take 8 seconds; the average can still look acceptable while users in the tail suffer poor experience. Therefore, choose metrics reflecting risk.

### 4.3. Example of Defining a p95 Measurement

An illustrative requirement:

> In a 10-minute test with 50 concurrent virtual users in the performance-test environment configured to baseline B, p95 of the time from when the API receives `POST /v1/bookings` until it sends the response must not exceed 2 seconds; 5xx and timeout rates are reported separately.

To test this requirement, also clarify:

- Do the 50 virtual users apply steady load or ramp up? Is there a warm-up period?
- How many requests does each user send and under what script?
- Are failed requests included in the latency sample? How are timeouts counted?
- Does the environment share the same DB/cache config and representative data?
- Measured at client or server? Does it include network?
- How many samples are needed for a meaningful percentile?
- If p95 passes while error rate spikes, what is the overall pass/fail rule?

Do not pick thresholds before understanding **user goals and operational load**. A lightly used internal API may have different targets than a high-traffic checkout API.

## 5. Targets, Acceptance Thresholds, Baselines, and Test Conditions

### 5.1. Distinguishing Four Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Target** | Desired level to aim for | Target p95 of 1.5 seconds |
| **Acceptance threshold** | Limit deciding pass vs. fail | p95 must be ≤ 2 seconds |
| **Baseline** | Reference result or configuration for comparison | Current build p95 = 1.8 seconds at 50 users |
| **Test condition** | Load, data, environment, version, and duration of measurement | 50 virtual users, 10 minutes, dataset X, build Y |

The target need not equal the acceptance threshold. If the target is 1.5 seconds and acceptance threshold is 2 seconds, a result of 1.8 seconds **meets the threshold** without yet hitting the optimal target. Report its exact meaning rather than vaguely writing "good" or "bad."

A baseline is also not an absolute correctness standard. If an old build was slow, a 20% improvement on a new build might still miss the user-required threshold.

### 5.2. Test Conditions Must Be Stable and Reproducible

Measurements are comparable only when critical factors are recorded:

- Build/commit, runtime, configuration, feature flags.
- CPU/RAM specs, DB, cache, dependent services.
- Dataset volume and distribution.
- Load, virtual user count, request rate, duration.
- Network, client/server placement, simulated latency.
- Execution timestamp, warm/cold start state.
- Sample collection/processing, percentiles, errors, and exclusions.

If build A is measured on a small environment and build B on a large environment, results cannot be compared directly without analyzing environmental effects.

## 6. Writing Observable Criteria for Quality Attributes

### 6.1. Performance Efficiency

A performance requirement should specify **flow, load, metric, threshold, duration, and conditions**.

Hypothetical examples:

| ID | Quality Requirement | Evidence |
| --- | --- | --- |
| Q-PERF-01 | With 50 concurrent virtual users for 10 minutes, room-search API p95 ≤ 2 seconds | Load test report, latency distribution, error rate |
| Q-PERF-02 | Under the same reference load, successful throughput ≥ 40 requests/second | Successful transactions over time, error logs |
| Q-PERF-03 | After an 8-hour soak test at 30 virtual users, memory does not continuously grow past agreed baseline/limit | Memory trend, GC/resource metrics, error logs |

Do not simply write "CPU under 80%" without explaining why that threshold relates to user experience or infrastructure limits. A system may run high CPU yet still respond fast; conversely, low CPU waiting on DB locks causes high latency.

### 6.2. Reliability

Reliability concerns maintaining and recovering service under defined conditions. Some criteria:

- **Availability:** uptime ratio over a measurement window and downtime definition.
- **Failure rate:** frequency or ratio of failures in a transaction set.
- **Recovery time:** duration from incident detection until service recovers per criteria.
- **Data integrity:** confirmed data is neither lost nor corrupted after recovery.
- **Fault tolerance:** behavior when a dependent component fails.

Illustrative requirement example:

> In a drill stopping one API instance in the resilience-test environment, the system continues serving requests via remaining instances; zero Confirmed bookings are lost; booking-flow recovery time does not exceed 5 minutes.

To evaluate, state which fault is injected, start timestamp, "recovered" criterion, state of in-flight transactions, and data reconciliation checks. Do not use one simple failover test to conclude the system survives every fault type.

### 6.3. Security

Security requirements should describe **assets, subjects, actions, permissions, conditions, and observable outcomes**.

| Vague Requirement | More Observable Requirement |
| --- | --- |
| Data must be safe | Accounts without manager rights cannot read or cancel another person's booking via UI or API |
| Must not leak info | Responses/logs in specified flows do not contain tokens, passwords, or fields prohibited by policy |
| Must log in securely | Designated endpoints reject requests lacking valid credentials; token expiry and revocation follow contract |

Security tests must rest on threat models, authorization rules, sensitive data, and authoritative policies. **HTTP 403 alone is not enough**: verify data state did not change, no side effects occurred, and response payloads do not leak data.

### 6.4. Usability

"Easy to use" should be expressed as tasks, users, and observation criteria. Example:

> In a usability test with 10 participants from the target employee group who have not used the feature before, at least 9 complete the room-booking task without direct assistance; record duration, operational errors, and points of confusion.

Participant count and ratios are **illustrative targets**, not research thresholds applicable to every project. When writing requirements, define "completion," "assistance," and participant recruitment criteria.

### 6.5. Accessibility

Observable criteria:

- Users can complete the booking flow using only a keyboard, with logical focus order.
- Input fields have proper accessible names; errors are associated with corresponding fields.
- Major status updates are announced to assistive technologies per chosen criteria.
- Contrast ratios and content structure satisfy the accessibility standard version chosen by the project.

If referencing WCAG or another standard, state **version, conformance level, scope, and applicable criteria**. Automated tool reports alone do not prove all accessibility criteria pass; manual assessment and testing with relevant interaction modes are needed.

### 6.6. Compatibility

Do not write "works well on all devices." Build a support matrix:

| Platform | Supported Versions in Scope | Flows to Verify |
| --- | --- | --- |
| Chrome desktop | Versions supported by product at release time | Search, book, cancel |
| Safari desktop | Agreed supported versions | Booking, date/time, and timezone |
| Mobile Safari | Devices/iOS versions in matrix | Forms, keyboard, state |
| Chrome Android | Devices/Android versions in matrix | Search, book, view schedule |

Specific versions must be finalized by product based on user data and support policies. A **clearly scoped matrix** makes testing repeatable; "all" is not an executable criterion without a finite support domain.

### 6.7. Maintainability

Some observable or measurable criteria:

- Changing a booking rule can be isolated to the appropriate module without modifying unrelated components.
- The test suite runs within the agreed target duration on CI.
- Defects produce logs and IDs sufficient to localize the component.
- API docs and test basis are updated alongside the changed version.

Do not set a single code-complexity threshold as a proxy for maintainability. Code metrics are only signals; combine architectural review, modification experience, test stability, and diagnosability.

## 7. Writing Qualitative Requirements That Remain Verifiable

### 7.1. Qualitative Does Not Mean Ambiguous

Some requirements should not be forced into numbers if numbers strip away meaning. Example:

> "When a time slot has just been booked by someone else, the system must clearly explain that the slot is no longer available and provide a way to find another slot without losing valid information the user already entered."

This can be tested by:

1. Setting up the situation where the slot gets taken after the user opens the screen.
2. Having the user submit the booking request.
3. Observing the message, preserved form values, and path/suggestion to continue.
4. Verifying whether users understand the state and can select another slot.
5. Defining acceptance criteria: does not report Confirmed, does not unexpectedly clear valid data, provides a clear next step.

### 7.2. Creating an Observation Rubric

Example rubric for error messages:

| Level | Observable Criteria |
| --- | --- |
| **Pass** | Clearly states slot is full, does not report booking success, preserves appropriate input, and guides next step |
| **Partial pass** | Does not report success, yet message is generic or user cannot tell how to proceed |
| **Fail** | Falsely reports Confirmed, loses critical data, or provides no recovery path per requirement |

Rubrics should be defined before evaluation and applied consistently across evaluators. User comprehension checks or live task observation can be added.

### 7.3. Distinguishing Compliance Criteria from Experience Evaluation

- **Technical compliance:** form has labels, focus order, error messages bound to fields.
- **Experience:** do users understand the error and find how to continue?

A form passing technical label checks can still confuse users with business jargon. Conversely, one participant completing a task does not prove all accessibility criteria are met. Both lenses are needed when risk warrants.

## 8. Defining Oracles and Measurements to Avoid Post-Test Debates

### 8.1. Define Pass/Fail Before Running

Each quality requirement must answer:

- Which metric or behavior is measured?
- Which sample scope is counted?
- What units and precision apply?
- Which comparison operator (`<`, `<=`, `>`, `>=`) evaluates the threshold?
- How are errors or timeouts counted in the denominator?
- Which data points are excluded and why?
- Which tool/data source is authoritative?

For example, "p95 ≤ 2 seconds" must specify whether p95 covers **all requests or only successful requests**. If 20% of requests time out and are dropped from latency calculation, p95 of the rest might look nice while overall quality fails. Report latency and error rate separately, or define a sounder combined metric.

### 8.2. Test Case for Q-PERF-01

**TC-PERF-BOOK-01 — Measure room-search API p95 at reference load**

- **Test basis:** Q-PERF-01 and performance baseline B configuration.
- **Objective:** evaluate p95 under agreed load conditions.
- **Environment:** performance-test, build and config recorded; representative room dataset.
- **Conditions:** 50 concurrent virtual users, approved ramp-up script, 10-minute measurement window after warm-up.
- **Steps:** seed data → run room-search workload → collect request/response timestamps → classify responses into success, error, timeout → aggregate latency distribution.
- **Expected:** p95 does not exceed 2 seconds; error rate is reported and compared against separate criteria if defined.
- **Actual:** leave blank prior to execution.
- **Evidence:** load tool report, config, build, sample count, latency percentiles, error rate, resource metrics.
- **Limitations:** results represent only the described workload and environment.

If p95 = 1.8 seconds yet timeout rate = 10%, you cannot mark "Pass" if quality goals also require low error rates. Apply the agreed **multi-criteria aggregation rule**.

### 8.3. Test Case for Q-USABILITY-01

**TC-USE-BOOK-01 — Target users independently complete room-booking task**

- **Test basis:** Q-USABILITY-01, script, and participant recruitment criteria.
- **Objective:** see whether new users can complete the task and understand final status.
- **Participants:** participants matching target employee group, not pre-coached on UI steps.
- **Context:** device and network per defined study environment; simulated room data.
- **Task:** "Find a suitable room for tomorrow's meeting and book it from 09:00 to 10:00."
- **Expected:** participant selects valid room/time, finishes booking, and recognizes Confirmed status without help exceeding criteria.
- **Observations:** completion yes/no, duration, errors, assistance points, how users interpret messages.
- **Evidence:** anonymized observation sheets, script, device, version, notes with proper consent.
- **Limitations:** small sample results do not automatically generalize to all users.

For usability studies, the test oracle can be a **predefined rubric** rather than a single numeric value. State who evaluates, how disagreements are resolved, and potential bias factors.

## 9. From Quality Requirements to Test Plan

### 9.1. Example Traceability Matrix

| Requirement ID | Attribute | Criterion | Test Condition / Test ID | Evidence |
| --- | --- | --- | --- | --- |
| Q-PERF-01 | Performance | Room-search API p95 ≤ 2 seconds at reference load | TC-PERF-BOOK-01 | Latency distribution, workload, build |
| Q-REL-01 | Reliability | After failover, Confirmed bookings intact | TC-REL-RECOVERY-01 | Before/after state, recovery time, logs |
| Q-SEC-01 | Security | Non-owners cannot read/cancel others' bookings | TC-SEC-OWNER-01 | Response, state unchanged, audit |
| Q-USE-01 | Usability | Target users complete task per rubric | TC-USE-BOOK-01 | Task result, duration, observations |
| Q-ACC-01 | Accessibility | Booking flow operable via keyboard per chosen criteria | TC-ACC-KEYBOARD-01 | Focus sequence, accessible names, manual findings |
| Q-COMP-01 | Compatibility | Core flows pass across support matrix platforms | TC-COMP-MATRIX-01 | Results by browser/device/version |
| Q-MAINT-01 | Maintainability | Regression suite runs within agreed CI duration | TC-CI-DURATION-01 | Pipeline duration, flaky rate, test reports |

IDs are illustrative. Each row needs an owner, requirement version, priority, and execution status in the project.

### 9.2. Choosing Manual vs. Automated Testing

| Automation Fits When | Manual / Observation Helps When |
| --- | --- |
| Metrics, thresholds, and reproducible data exist | Evaluating how users understand messages |
| Performance regression runs at fixed workload | Exploring confusing points in new flows |
| Checking permissions and final state via API | Assessing accessibility with real interaction modes |
| Repeating compatibility checks across device matrix | Observing behavior on real devices and contexts |

The two approaches are complementary. You can automate p95 measurement and API checks, then run usability testing to learn why users still take too long completing the whole task.

### 9.3. Risk of Picking Only Easy-to-Measure Metrics

A team might focus on API p95 because numbers are easy to collect, while missing:

- Users not knowing whether the room was actually booked.
- Keyboard-only users unable to complete the form.
- System storing schedules in the wrong timezone.
- Bookings disappearing after failover despite fast API responses.
- Rare yet high-impact security defects.

**Easy to measure does not mean most important.** Choose quality requirements from goals, consequences, and user groups; choose metrics after understanding risks.

## 10. Test Conditions and Repeatability

### 10.1. Record the Environment for Every Measurement

A quality requirement may pass only under specific conditions. When running tests, save:

- Build/commit and dependency versions.
- Server, DB, cache, and feature-flag config.
- Device, browser, OS, runtime.
- Network location, latency, bandwidth caps if any.
- Dataset and data size.
- Virtual users, rate, duration, script.
- Timestamps, time zones, and reference clock.
- Tools, metric formulas, excluded samples, and reasons.

Without saving these details, others cannot reproduce results or explain why a new build yielded different measurements.

### 10.2. Avoid "Gaming the Metric" at the Cost of the Goal

For example, a team lowers p95 by returning "OK" before persisting the booking. The API looks faster, yet the system can lose bookings if the process crashes. This is optimizing a metric wrongly because it measures latency while ignoring **integrity and reliability**.

Every metric should be paired with necessary guardrail metrics:

- Latency paired with error rate and transaction correctness.
- Throughput paired with successful transaction count and final data state.
- Availability paired with task completion and recovery capability.
- Task completion paired with critical errors, misread states, and accessibility.

Do not make one metric a sole goal if it can be improved by degrading other quality attributes.

## 11. Handling Vague or Non-Directly-Measurable Quality Requirements

### 11.1. When Requesters Use Only Adjectives

Example: "the system must be very secure." Ask:

- Which assets need protection?
- Which subjects may access them?
- Which actions are allowed/forbidden?
- Which threats or risks are of concern?
- Where are erroneous outcomes observed?
- Which test scope, environment, and version apply?
- Which policies or decisions ground acceptance criteria?

Do not automatically translate "very secure" into "zero security vulnerabilities" or an arbitrary numeric score.

### 11.2. When a Single Threshold Cannot Be Stated

Some requirements need **multi-level rubrics**, expert review, or qualitative evidence. For example, usability can have criteria:

- No user in the sample is misled into a false booking-success state.
- Most target users complete the task without direct assistance.
- Major friction points are logged and addressed.
- Users understand the right next step when no rooms are available.

These remain verifiable criteria when sample, task, evaluation method, and stop conditions are defined. Merely saying "friendly UI" is not enough.

### 11.3. When Stakeholders Have Not Agreed on Thresholds

Record:

- Original requirement and owner source.
- Threshold options along with consequences.
- Baseline evidence or user data.
- Risks of setting too high or too low.
- Authoritative decision-maker and decision deadline.

Testing can continue on clarified conditions, while tests depending on unagreed thresholds must stay **Pending Clarification** or equivalent. Never invent a threshold and use it to file defects.

## 12. Common Mistakes When Writing Quality Requirements

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Using "fast," "stable," "easy to use" undefined | Authors and testers interpret differently | Specify metrics/behaviors, conditions, and criteria |
| Stating threshold without stating load | Tests do not represent operational targets | Record workload, duration, and environment |
| Using average instead of percentile for slow tail | Hides a group of very slow requests | Choose p95/p99 and report error rate |
| Not defining measurement start/end points | Results cannot be compared | Define measurement boundaries |
| Merging latency and error rate into one conclusion | Slowness/errors can be masked | Define separate criteria and aggregation rules |
| Writing "supports all devices" | No finite execution matrix | Finalize supported platforms and versions |
| Using only automated tools for accessibility/usability | Misses issues requiring human observation and judgment | Combine automated, manual, and user checks |
| Not versioning requirements | Tests pass/fail against outdated basis | Baseline versions and trace changes |
| Using easy metrics as sole targets | Optimizes one metric while breaking other qualities | Pair metrics with guardrails and risks |
| Writing expecteds without oracle sources | Debates when results differ | Record source and confirmer |

## 13. Practice Exercise: Rewriting Quality Requirements for a Booking Service

### 13.1. Prompt

The product team receives these statements:

- "Searching rooms must be fast."
- "Must not lose schedules."
- "UI must be easy to understand."
- "Security must be good."
- "Support popular browsers."

Rewrite these into at least **five quality requirements** with clear measurement or observation conditions. Each requirement must state:

1. ID and quality attribute.
2. Object/flow.
3. Environment/load/user group conditions.
4. Metric or observable behavior.
5. Threshold/acceptance criterion or rubric.
6. Method and evidence.
7. Residual risks if criterion passes.

### 13.2. Reference Answer Example

| ID | Hypothetical Quality Requirement | Check |
| --- | --- | --- |
| Q1 — Performance | At 50 virtual users for 10 minutes on performance-test, room-search API p95 ≤ 2 seconds; error rate reported separately per agreed threshold | Load test, latency and error report |
| Q2 — Reliability | After stopping one API instance in failover drill, Confirmed bookings are not lost; service resumes accepting requests within ≤ 5 minutes | Fault injection, recovery timing, before/after data comparison |
| Q3 — Security | Non-owner accounts cannot read/cancel bookings via UI or API; data remains unchanged | Authorization tests, response, state verification |
| Q4 — Usability | At least 9/10 target-group users complete booking task without direct help and understand final status | Usability task test, rubric, observation |
| Q5 — Compatibility | Search, book, and cancel flows pass core test suite across browsers/devices/versions listed in support matrix | Compatibility matrix and test results |

Thresholds and participant counts in the example only illustrate how to write. Solutions should explain why levels fit or mark **needs product owner/architect confirmation**.

### 13.3. Self-Check Questions

1. "API is fast" while timeout rate rises—can performance be concluded as passing? **No**, latency criteria and error rate must be evaluated together.
2. Does a 10-person usability test where all succeed prove the product is easy for every user? **No**, results apply only to the scope of the tested sample and context.
3. Why record load and environment? **To know measurement conditions and allow reproducing/comparing results.**
4. If the requirement only says "supports popular browsers," can you file a bug when any version fails? **Insufficient basis**, a support matrix and active versions are needed.
5. Are qualitative requirements testable? **Yes**, if observable behaviors and clear rubrics/acceptance criteria exist.
6. Who decides quality thresholds? **Authoritative stakeholders per product governance**, based on needs, risks, and operational capacity; testers do not set thresholds for them.

## 14. Short Template for Project Use

This structure can be used for each quality requirement:

~~~text
Requirement ID:
Quality attribute name:
Object / flow:
User purpose or risk:
Test conditions (load, data, environment, user group):
Observable metric / behavior:
Units and measurement method:
Threshold / acceptance criteria:
Oracle source / approver:
Test method / level:
Evidence to retain:
Exclusions / residual risks:
Version / effective date:
~~~

This template helps product, developers, testers, and operations speak a shared language. For complex requirements, split criteria into multiple lines or tables to avoid overly long sentences.

## 15. Summary: Quality Must Be Described by Evaluable Conditions

A quality requirement becomes truly useful for testing only when stakeholders understand **which attribute is evaluated, under what conditions, how it is measured/observed, and what level is acceptable**. Not every attribute needs a number; qualitative behaviors remain verifiable when context, criteria, and evidence are clear.

When receiving "fast, stable, easy to use, secure," turn it into concrete questions:

- Fast **on which flow, at what load, p95 or task duration, measured from where to where?**
- Stable **over what interval, under what faults, with what recovery and final data state?**
- Easy to use **for whom, on what tasks, with what completion and assistance criteria?**
- Secure **for which assets, which roles, which forbidden actions, and verified where?**
- Compatible **across which platforms/versions and which feature set?**

Then trace each requirement through **test condition → test case → results and evidence → residual risks**. Doing so keeps testing from stopping at "tests ran," providing solid grounds to evaluate quality and make responsible release decisions.
