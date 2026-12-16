# Communicating Irreproducible Cases or Unagreed Requirements

> **Chapter: Results and Bug Reports** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> During testing, two situations commonly consume a lot of team time: a phenomenon is reported yet testers/developers cannot reproduce it; or stakeholders have not agreed on how the system should behave because requirements are ambiguous, lack conditions, or have conflicting sources. These two situations require different handling. For irreproducible bugs, the team must clarify conditions, data, environment, timing, and evidence to narrow down the phenomenon. For unagreed requirements, the team must find the right owner, confirm the oracle, and record the decision before concluding pass/fail. This lesson guides neutral communication, systematic investigation, hypothesis and decision management, while keeping test results and bug reports traceable.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish irreproducible bugs from dismissed defects, unstable tests, environment errors, and missing evidence.
2. Distinguish reproduction issues from unclear requirements or unagreed expected results.
3. Collect initial information and evidence in a neutral, verifiable manner.
4. Formulate hypotheses about triggering conditions and test each hypothesis under control.
5. Clearly record build, environment, data, timestamp, execution steps, frequency, and observation point.
6. Ask requirement clarification questions covering terminology, conditions, boundaries, exceptions, precedence, and states.
7. Identify the authorized decision owner and maintain a decision log/version as an agreed oracle.
8. Select appropriate reporting statuses such as fail, blocked, inconclusive, or cannot reproduce per workflow.
9. Write bug reports and clarification requests clear enough for recipients to know what to check or decide.
10. Collaborate across testers, developers, product owners, business analysts, and operations without assigning blame before evidence exists.

## 2. Distinguishing the Two Situations

### 2.1. Cannot Reproduce

This is when an individual or team receives a report of a phenomenon yet cannot recreate it under currently available conditions.

Examples:

- A user reports the app logs out on its own, yet testers try repeatedly without seeing it.
- An API occasionally times out, yet reruns in QA all succeed.
- An order was mischarged in production, yet current data and state no longer match when it occurred.
- A test fails in CI yet passes on a developer's machine.

"Cannot reproduce" describes only the current investigation state. It does not prove the defect does not exist or that the reporter made a mistake.

### 2.2. Unclear or Conflicting Requirement

This is when there is no sufficiently clear or authoritative basis to determine correct behavior.

Examples:

- A document says orders from 500,000 VND get free shipping, yet a decision table states strictly greater than 500,000 VND.
- One party interprets "lock account" as blocking login; another interprets it as blocking only transactions.
- The API contract allows an empty field, yet acceptance criteria require a mandatory field.
- It is unclear whether a deadline starts at order creation or payment success.

This is not merely a test error or implementation bug. The team must confirm the rule, owner, version, and applicability scope before locking down the expected result.

### 2.3. Comparison Table

| Situation | What Is Unclear | Primary Action |
| --- | --- | --- |
| Cannot reproduce | Under which conditions does the phenomenon occur? | Gather evidence, narrow conditions, and reproduce |
| Flaky test | Why do results vary between runs? | Check timing, shared state, races, and dependencies |
| Unstable environment | Did the test run under valid conditions? | Verify environment, dependencies, and configuration |
| Missing evidence | Is there enough info to investigate? | Request specific data, timestamps, and steps |
| Ambiguous requirement | How is correct behavior defined? | Clarify with owner and update test basis |
| Conflicting requirements | Which source has authority and which version is active? | Cross-check sources, request decision, and save decision log |

Do not use "cannot reproduce" to handle an unclear requirement. Conversely, do not ask a product owner to decide a technical issue that can be verified via logs, traces, or test data.

## 3. Why Might a Bug Be Irreproducible?

A phenomenon can depend on many factors. Consider the following groups before concluding.

### 3.1. Data and Initial State

- Record was subsequently updated or deleted.
- Account has a different role, status, or history.
- Data exists only within a specific time window.
- A prior request created a side effect.
- Cache, session, or token changed.
- Test data in QA does not represent data at failure time.

### 3.2. Environment and Configuration

- Different build or commit.
- Different feature flags.
- Different runtime, dependency, or schema version.
- Different endpoint, certificate, DNS, or network.
- Different access permissions and identity provider.
- Different timezone, locale, or time configuration.

### 3.3. Timing and Asynchrony

- Bug appears only within a time window.
- Background job or scheduler ran late.
- Events arrived out of order.
- Token expired or refreshed concurrently.
- Race condition appears only under load.
- Timeouts occur sporadically due to dependencies.

### 3.4. Actors and Actions

- User had multiple tabs or devices open.
- Request was sent repeatedly via double-click or retry.
- Different browser, device, network, or extension.
- A preceding action was omitted from the report.
- Different permissions or tenant context.

### 3.5. Observation Method

- Phenomenon occurs only in UI while test only calls API.
- Logs are sampled or lack correlation IDs.
- Evidence was captured after state already changed.
- An immediate response was mistaken for final state.
- An eventually consistent system had not finished when the tester observed.

### 3.6. Errors in Tests or Tools

- Test setup fails to recreate preconditions properly.
- Test runner retries or cleanup alters the phenomenon.
- Shared clock, random seed, or fixture.
- A mock replaces the very dependency causing the bug.
- Assertion inspects the wrong field or wrong timestamp.

## 4. Initial Response When Receiving a Cannot-Reproduce Report

The goal of the first response is to preserve information and agree on the next investigation step, not immediately decide who is right.

### 4.1. Acknowledge What Was Received

Record:

- The phenomenon the reporter described.
- Timestamp or time window of occurrence.
- Known impact level.
- Account/role/tenant used, with sensitive data masked.
- Build, environment, device, or client if known.
- Existing evidence and missing evidence.

Avoid responses like "works on my machine", "impossible", or "user error" before investigating. Such phrasing turns lack of evidence into a conclusion.

### 4.2. Neutral Response Template

> Thank you for reporting this. The team tried reproducing the phenomenon in the current QA environment and has not yet observed it again. This result is insufficient to conclude the phenomenon does not exist. To narrow down conditions, the team needs the occurrence timestamp, transaction/request ID, build or client version, and the steps immediately preceding the error. If possible, please provide screenshots/videos or error messages with sensitive data masked. The team will cross-check logs/traces using the provided identifiers and share an investigation update.

### 4.3. Ask Answerable Questions

Instead of asking "Can you describe it more clearly?", ask specific factual questions:

- Did the bug occur once or multiple times?
- When was the latest occurrence, and in which timezone?
- Is there a request ID, transaction ID, or order code?
- What action immediately preceded the error?
- Were multiple tabs/devices open or was a request retried?
- Which role/tenant did the account belong to?
- Did the symptom disappear after refreshing, logging back in, or retrying?
- Are there screenshots, videos, responses, or error messages?

Do not ask users to send passwords, tokens, cookies, or sensitive data. Use approved identifiers for tracing.

## 5. Workflow for Investigating Irreproducible Bugs

```mermaid
flowchart TD
    A["Receive phenomenon report"] --> B["Record impact and existing evidence"]
    B --> C{"Minimum conditions met to investigate?"}
    C -->|No| D["Request specific missing info"]
    D --> B
    C -->|Yes| E["Cross-check build, environment, data, and time"]
    E --> F["Formulate testable hypotheses"]
    F --> G["Controlled reproduction per hypothesis"]
    G --> H{"Phenomenon observed again?"}
    H -->|Yes| I["Save steps, actual result, and evidence"]
    I --> J["Classify, assess impact, and route for fix"]
    H -->|No| K["Expand checks to timing, concurrency, dependencies"]
    K --> L{"Valuable investigation leads remain?"}
    L -->|Yes| F
    L -->|No| M["Record not reproduced, tested scope, and monitoring conditions"]
```

### 5.1. Step 1 — Record Impact Before Reproducing

Determine:

- Which users or business flows are affected?
- Is there data loss, duplicate transactions, wrong permissions, or security risk?
- Is the phenomenon ongoing or a one-time occurrence?
- Is there a safe workaround?
- Do logs, audits, or transaction references need preservation before retention expires?

If there are signs of serious impact on data, transactions, or security, escalate to the owner/on-call per incident process even before reproducing. Do not wait for perfect reproduction to communicate risk.

### 5.2. Step 2 — Gather Metadata

| Category | Information Needed |
| --- | --- |
| Product | Service/module, build, commit, release, or client version |
| Environment | Production/QA/staging, region, tenant, feature flag |
| Time | Timestamp, timezone, occurrence window, and duration |
| Request | Authorized request ID, correlation ID, transaction/order ID |
| Account | Role, status, and tenant type; avoid unnecessary identity exposure |
| Device/client | OS, browser/app version, device/network if relevant |
| Data | Before/after state and redacted data |
| Actions | Steps before, during, and after the phenomenon |
| Evidence | Screenshots/video, responses, logs, traces, metrics, or audits |

Missing one field does not mean stopping the entire investigation. Clearly note which fields exist, which are missing, and which cannot be collected.

### 5.3. Step 3 — Recreate the Closest Possible Context

Align build, config, role, data, dependencies, and timing. If production data cannot be used, create synthetic data sharing relevant characteristics:

- Same business state.
- Same permission type.
- Same feature flag config.
- Same request sequence or transition state.
- Same scale/frequency if risk relates to load.

Do not copy sensitive production data to QA without authorization and safeguards.

### 5.4. Step 4 — Formulate Hypotheses

Each hypothesis should state:

- Condition that might cause the phenomenon.
- Supporting or refuting evidence.
- Safe test method.
- Predicted result if the hypothesis is true.

Examples:

| Hypothesis | Evidence to Look For | How to Test |
| --- | --- | --- |
| Session expires while request is processing | Token expiry, refresh logs, timestamps | Reproduce with controlled clock/session |
| Request sent twice | Duplicate request ID, idempotency key | Resend under control in sandbox |
| Event arrives late | Event timestamp, consumer lag | Track correlation ID across producer/consumer |
| Only one feature flag triggers the bug | Config snapshot and rollout history | Compare configs, test in safe environment |
| Bug caused by special data | Redacted record state and data shape | Create equivalent synthetic data |

Do not formulate too many untestable hypotheses. Prioritize hypotheses likely to explain the phenomenon, high impact, and safe to verify.

### 5.5. Step 5 — Vary One Factor at a Time

When reproducing, change one factor at a time if possible:

- Same build, change data.
- Same data, change role.
- Same role, change feature flag.
- Same config, change concurrency.
- Same conditions, change client/browser.

If multiple factors change simultaneously, when the result differs it is hard to know which factor caused the difference.

### 5.6. Step 6 — Record Results Even When Not Reproduced

Record:

- Attempt count and time window.
- Environment/build/config used.
- Data and conditions created.
- Hypotheses checked.
- Evidence collected.
- Limitations of the check.
- Monitoring or next investigation direction.

Do not write "checked everything" if actual scope only covered one environment and a few runs.

## 6. Reproducing Intermittent Bugs and Flaky Behavior

An intermittent bug may occur probabilistically or only when concurrent conditions coincide. Repeating runs helps, yet requires deliberate design.

### 6.1. Distinguishing Intermittent Defects from Flaky Tests

| Phenomenon | Characteristics | Investigation Direction |
| --- | --- | --- |
| Intermittent product defect | Product behavior occasionally fails under certain conditions | Data, load, concurrency, dependencies, and state transitions |
| Flaky test | Same build/conditions yet test passes/fails due to test or environment | Timing, shared state, cleanup, randomness, selectors, and wait conditions |
| External instability | External dependency responds unstably | Provider status, rate limits, network, and sandbox |
| Environment drift | Environment config or version changed | Config diff, deployment history, and runtime |

Do not label something flaky merely because it is hard to reproduce. Determine whether the product actually misbehaves or the test harness creates noise.

### 6.2. Controlled Repetition

When repeating:

- Keep build and config fixed.
- Use isolated data or reset per workflow.
- Record seed and execution order.
- Record run count, failure count, and time window.
- Collect evidence on every failed run.
- Avoid retries that erase the first failure.

If a test fails 1 time in 100 runs, record the observed rate and run conditions; do not extrapolate true production probability from that small sample alone.

### 6.3. Concurrency and Race Conditions

If concurrency is suspected:

- Identify the contended resource.
- Use barriers/latches or load tools to create controlled simultaneous timing.
- Record request IDs and event ordering.
- Check final invariants, not just individual responses.
- Bound load and avoid impact beyond authorized scope.

Do not run load tests or destructive actions in production without approval and safeguards.

### 6.4. Eventual Consistency

If the system processes asynchronously, identify which milestone is expected to complete and within what time limit. Use SLA/contract-based polling; record start time, time state is reached, and correlation ID. Do not conclude a bug simply because a read model has not updated immediately if the contract permits delay.

## 7. When to Transition from "Cannot Reproduce" to Another Status?

Do not leave a ticket in an ambiguous state indefinitely. Record status per team workflow:

| Status | When Used | Notes |
| --- | --- | --- |
| New/Open | Report just received | Not yet investigated sufficiently |
| Needs information | Missing necessary facts from reporter or system | Explicitly list info to add |
| In investigation | Has hypotheses and actively checking | Record owner and next step |
| Reproduced | Reproduced and evidence stored | Can move to defect triage |
| Cannot reproduce | Tried within recorded scope without observing again | Does not mean defect does not exist |
| Blocked | Cannot proceed due to dependency/permissions/environment | State condition to unblock |
| Resolved / Fixed | Fix change available | Needs retest and regression per scope |
| Closed / Not a defect | Grounded basis shows no discrepancy per active requirement | Cite oracle and reason |
| Deferred / Monitoring | Not yet reproducible but needs tracking due to impact or risk | State owner, signals, and review deadline |

Status names depend on the tool. Follow project workflow and preserve transition history. Do not close as "not a defect" just because one retry did not encounter it.

## 8. When Requirements Are Unagreed

If you do not know which behavior is right, the team lacks a solid enough oracle to judge actual results.

### 8.1. Signs of Unclear Requirements

- Qualitative words lacking measurable criteria.
- Missing input conditions or initial state.
- Unspecified boundary: greater-than vs. greater-than-or-equal.
- Missing exceptions by role, tenant, region, or transaction type.
- Unspecified precedence between rules.
- Unclear start/end points of an SLA or deadline.
- Acceptance criteria and API contract conflict.
- Two stakeholders express differing expectations.
- A requirement changed yet test basis was not updated.

### 8.2. Classifying Ambiguities

| Category | Example | Clarification Question |
| --- | --- | --- |
| Terminology | "Active user" | Active over what period and by which action? |
| Boundary | "From 500,000 VND" | Is 500,000 included? |
| Scope | "Applies to domestic orders" | Are remote zones, bulky items, or any tenants excluded? |
| Timing | "Within 24 hours" | Measured from creation, payment, or confirmation? In UTC or which timezone? |
| Precedence | Two policies both apply | Which rule takes priority if they conflict? |
| State | "Order cancelled successfully" | From which order statuses, and how are payments/reservations handled? |
| Non-functional | "Fast response" | Which workload, percentile, environment, and threshold? |
| Permissions | "Admins can view" | Which roles, which tenants, and which fields? |

### 8.3. Do Not Pick One Interpretation Yourself

Testers can propose interpretations and state impacts, yet must not turn an assumption into an official requirement. If testing must proceed before a decision arrives, record:

- Assumption being used.
- Person/team who confirmed or has not confirmed it.
- Which tests are affected.
- Which scope of interim results cannot be used to sign off release.
- Milestone by which decision is needed.

## 9. Requirement Clarification Workflow

```mermaid
flowchart TD
    A["Detect ambiguous or conflicting requirement"] --> B["Cite relevant source and version"]
    B --> C["Describe possible interpretations"]
    C --> D["Show examples, boundaries, and impact of each"]
    D --> E["Identify authorized owner"]
    E --> F["Discuss and finalize decision"]
    F --> G["Update requirement/acceptance criteria/contract"]
    G --> H["Update expected results and test cases"]
    H --> I["Save decision log and traceability"]
```

### 9.1. Step 1 — Cite Specific Sources

Record document/requirement ID, version, section, and effective date if available. If the source was verbal discussion, record participants and timestamp; request confirmation via a project-recognized channel.

### 9.2. Step 2 — Describe Interpretations

Do not just say "requirement is unclear". Write concrete options:

- Interpretation A: threshold is inclusive.
- Interpretation B: threshold is exclusive.
- Interpretation C: threshold applies differently by customer type.

### 9.3. Step 3 — Provide Decisive Examples

Pick inputs that expose differences between interpretations:

- Just below boundary.
- Exactly at boundary.
- Just above boundary.
- Exception states.
- Risky role/tenant/region combinations.

Concrete examples help stakeholders see which behavior the decision governs.

### 9.4. Step 4 — Identify the Decision Owner

Depending on the question type:

- Product owner/business owner: goals and business rules.
- Business analyst: interpretation, scope, and requirement consistency.
- Security/privacy owner: permissions, data, and protection policies.
- Architect/technical owner: technical contracts, compatibility, and system limits.
- Operations/SRE: SLAs, operations, recovery, and observability.

Testers provide examples, risks, and testability; only the role authorized by organizational governance finalizes the rule.

### 9.5. Step 5 — Record the Decision and Update Test Basis

Once agreed:

- Record the decision, decision maker, and date.
- Update versioned requirements/acceptance criteria or contracts.
- Note the superseded rule if any.
- Update expected results, test data, and traceability.
- Assess impacted tests/regressions.

Do not edit only test expected results while ignoring requirement sources; otherwise, next time the team will not know why the test changed.

## 10. Asking Effective Clarification Questions

A good question enables the authorized person to make a concrete decision.

### 10.1. Questions on Terminology

- Is an "active account" defined by latest login or any transaction?
- Is a "completed order" delivered, confirmed received, or past the dispute window?
- Is a "new customer" counted by account, phone number, or transaction history?

### 10.2. Questions on Conditions and Boundaries

- Does the condition include the exact boundary value?
- Is comparison before or after discounts/taxes?
- How are null, empty, 0, or negative values handled?
- If two conditions are both true, which rule takes precedence?

### 10.3. Questions on Timing

- Which event starts the countdown?
- Is UTC or a business timezone used?
- Are weekends/holidays counted?
- How does the system handle events arriving late or duplicated?

### 10.4. Questions on State and Side Effects

- When an operation is rejected, is any data modified?
- Are events emitted or notifications sent?
- If the provider times out yet the transaction may have succeeded, what state is saved?
- Are duplicate callbacks accepted and handled idempotently?

### 10.5. Questions on Acceptance Criteria

- What evidence suffices to confirm completion?
- Are there quantitative thresholds?
- Which environment, load, and data apply?
- Who confirms the final outcome?
- Which cases are permitted exceptions?

## 11. When Requirement Sources Conflict

Not all documents carry equal authority. Determine:

- Which source is official?
- Which version is currently effective?
- Was there a recent change decision?
- From which requirement was the contract derived?
- Is there a recorded exception or temporary decision?
- Who has authority to resolve priority when two sources conflict?

### 11.1. Conflict Example

Suppose:

- Acceptance criterion AC-12: free shipping when order total is from 500,000 VND.
- API contract v2: free shipping when order total is greater than 500,000 VND.
- Product owner verbally mentioned: wants to apply for every order reaching 500,000 VND.

Do not pick one of the three yourself. Instead:

1. Cite both versioned sources.
2. Highlight the difference at value 500,000 VND.
3. State impact: fees miscalculated or applied inconsistently across UI/API.
4. Ask product owner/authorized owner to confirm the rule.
5. Update contract/acceptance criteria and test basis per decision.

### 11.2. Do Not Use Chronological Order as the Sole Rule

A newer document is not always more authoritative if it is a draft or unapproved. Conversely, an older document may have been superseded. Check approval status, owner, and effective version per governance.

## 12. Decision Logs and Assumption Management

A decision log helps the team understand why expected results or test cases changed.

### 12.1. Fields to Record

| Field | Content |
| --- | --- |
| Decision ID | Decision identifier |
| Question | Issue to resolve |
| Context | Requirements, contracts, versions, and scope |
| Options | Interpretations/alternatives |
| Decision | Selected option |
| Rationale | Reason and trade-offs |
| Owner | Authorized person/team |
| Date | Decision timestamp |
| Effective version | Version or milestone where it takes effect |
| Impact | Affected tests, APIs, data, operations, or users |
| Follow-up | Items to update and responsible owner |

### 12.2. Distinguishing Decisions from Assumptions

- **Decision:** confirmed by an authorized person.
- **Assumption:** temporary premise to keep work moving.

Do not record assumptions as decisions. Every test relying on an assumption must mark its scope and be reviewed once an official decision exists.

### 12.3. Decision Log Template

```text
Decision ID: DEC-SHIP-014
Question: Does the free shipping threshold include 500,000 VND?
Sources: AC-12 v1.3; Shipping API Contract v2.0
Options:
  A. total >= 500000
  B. total > 500000
Decision: Awaiting Product Owner confirmation
Owner: Product Owner
Status: OPEN
Impact: Boundary tests, UI quote, checkout API
Next action: Finalize rule and update contract/acceptance criteria
```

This is an illustrative example. Once decided, replace status with the confirmed conclusion, record rationale, effective date, and updated documents.

## 13. Communication and Bug Report Templates

### 13.1. Request for More Information Template (Cannot Reproduce)

```text
Title: Additional info needed to investigate [brief symptom description]

Reported phenomenon:
- [Neutral description]
- Timestamp: [timestamp + timezone]
- Known impact level: [impact]

Checked so far:
- Build/environment: [version, environment]
- Tried conditions: [data, role, config]
- Outcome: [not observed again yet / observed under conditions ...]

Information needed:
- [Request/transaction/correlation ID]
- [Steps immediately preceding phenomenon]
- [Redacted screenshot/video/logs if available]

Next steps:
- [Responsible person]
- [Investigation direction]
- [Next update time]
```

### 13.2. Unagreed Requirement Template

```text
Title: Rule confirmation needed for [rule name]

Existing sources:
- [Requirement ID + version + section]
- [Contract/policy ID + version + section]

Disagreement point:
- [Interpretation A]
- [Interpretation B]

Distinguishing example:
- Input/condition: [...]
- Expected under A: [...]
- Expected under B: [...]

Impact:
- [Test/API/UI/data/release risk]

Decision owner needed:
- [Role/owner]

Decision needed:
- [Specific question]
- [Target deadline if any]
```

### 13.3. Bug Report Once Reproduced

A good bug report should include:

- Title describing conditions and discrepancy.
- Build, environment, and configuration.
- Preconditions and test data.
- Clear, numbered steps to reproduce.
- Expected result and oracle source.
- Actual result and observation point.
- Reproduction frequency/rate.
- Redacted evidence.
- Impact and affected scope.
- Limitations or unconfirmed hypotheses.

Do not put unverified root causes in the title or description as facts.

## 14. Cross-Role Collaboration

| Role | Main Contribution When Cannot Reproduce | Contribution When Requirement Unclear |
| --- | --- | --- |
| Tester/QA | Steps, data, expected/actual, evidence, and reproduction | Points out ambiguities, boundary cases, and test impact |
| Developer | Logs/traces, code paths, build, and technical hypotheses | States technical feasibility and consequences of each interpretation |
| Product owner/business owner | Confirms business impact and priority | Finalizes business rules within authority |
| Business analyst | Clarifies workflows, terminology, and traceability | Consolidates requirements, acceptance criteria, and exceptions |
| Architect/technical owner | Analyzes dependencies, concurrency, and contracts | Finalizes/proposes technical contracts per governance |
| Operations/SRE | Logs, metrics, incident timelines, and environment | Clarifies SLAs, operations, recovery, and observability |

### 14.1. Evidence-Based Communication

During triage:

1. Review the phenomenon and impact.
2. Confirm what was observed, what is unknown, and hypotheses.
3. Review evidence by timeline/correlation ID.
4. Assign owners for each investigation lead.
5. If requirements are ambiguous, identify the decision owner.
6. Record actions, deadlines, and close/reopen criteria.

### 14.2. Avoid Assigning Blame

Avoid conclusions such as:

- "Tester wrote the wrong test."
- "Developer broke it."
- "User acted wrong."
- "Environment is always broken."

Instead, state facts and open questions. Example: "The phenomenon has not reproduced in QA-2 on build 2.8.1; we do not yet have a correlation ID from the production occurrence. Gateway logs and timestamp are needed to cross-check."

## 15. Investigation Priority and Deadlines

Not every irreproducible bug has the same urgency. Prioritize by impact and risk, not solely by reproducibility.

### 15.1. Assessment Factors

- Degree of impact on users and business flows.
- Number of affected users/tenants/regions.
- Whether there is data loss, wrong transactions, security, or compliance risk.
- Observed frequency and increasing/decreasing trend.
- Whether a safe workaround exists.
- Whether monitoring can detect it.
- Recurrence likelihood and cost if it recurs.

### 15.2. When Escalation Is Needed

Escalate immediately per incident/security workflows if there are signs of:

- Unauthorized access or data exposure.
- Duplicate/wrong financial transactions or data loss.
- Many users impacted or service outage.
- Data integrity threatened.
- Risk to safety or compliance obligations.

Do not wait until reproduced in QA to report a production incident. Preserve evidence and follow access controls.

### 15.3. Time-Boxing Investigation

For hard-to-reproduce bugs, agree on:

- Initial investigation time box.
- Priority investigation leads.
- Needed additional evidence and provider.
- Next status update milestone.
- Conditions to transition to monitoring, blocked, or escalation.

Time-boxing keeps investigation rhythmic and transparent; it is not an excuse to close a severe risk without controls.

## 16. Common Mistakes

| Anti-Pattern | Consequence | Improvement |
| --- | --- | --- |
| Fails to reproduce once then close ticket | Can miss intermittent or production-only bugs | Record tried scope, impact, and monitoring plan |
| Asking reporter to "send more info" vaguely | Unclear what to supply | Ask specifically for timestamp, ID, preceding steps, and evidence |
| Changing multiple conditions at once | Unknown which factor had an effect | Vary one variable under control |
| Retrying repeatedly without saving first fail | Loses failure evidence | Record each run, seed, timestamp, and trace |
| Calling phenomenon flaky immediately | Can overlook real defects | Distinguish test instability, product intermittency, and environment |
| Picking a requirement interpretation yourself | Creates unapproved oracle | Present options, impact, and ask decision owner |
| Picking newest document without checking validity | May use draft or wrong authority | Verify approval, owner, and effective version |
| Editing expected to make tests pass | Hides conflicts or defects | Update test basis after official decision |
| Blaming users/devs/testers | Degrades collaboration quality | Describe evidence, hypotheses, and next steps |
| Waiting for reproduction before escalating | Delays handling severe risk | Escalate by impact even before reproducing |
| Not keeping a decision log | Team interprets differently next time | Save owner, rationale, version, and effective date |

## 17. Practice Exercises and Reference Answers

### Exercise 1 — Cannot Reproduce

A user reports an order was cancelled after payment. The tester tries many times in QA without seeing it.

**Question:** What should be collected before concluding?

**Suggested answer:** Authorized order/transaction ID, timestamp and timezone, build, environment, payment status, callback history, state transitions, logs/traces/correlation ID, and immediately preceding actions. Assess financial impact and escalate if needed; do not conclude no defect exists just because QA did not reproduce.

### Exercise 2 — Intermittent Bug

An API occasionally times out under high load, yet single-user tests always pass.

**Question:** How should reproduction be designed?

**Suggested answer:** Record workload, concurrency, latency percentiles, dependencies, timeouts/retries, build, and resource metrics. Use an authorized performance environment, controlled workload, and correlation IDs. Distinguish client, service, and provider timeouts.

### Exercise 3 — Conflicting Requirements

Acceptance criteria say "18 years and older", while API contract says "over 18 years old".

**Question:** What is the expected result for someone exactly 18 years old?

**Suggested answer:** Cannot lock down until the authoritative source and effective version are confirmed. Present both interpretations, impact, and the boundary example at age 18; ask product/business owner to confirm, then update requirements/contract and test basis.

### Exercise 4 — Missing Evidence

A bug report says only "sometimes fails to save" with no request ID.

**Question:** Write a specific request for additional information.

**Suggested answer:** Ask for timestamp, timezone, steps performed, data type, redacted account/role, build/client, environment, response/error, request/correlation ID, and frequency. Explicitly state not to send tokens/passwords or sensitive data.

### Exercise 5 — Status Classification

A payment test cannot run because the provider sandbox is down.

**Question:** Record fail or blocked?

**Suggested answer:** Blocked if dependency unavailability prevented the test from executing. Record timestamp, health/error, and conditions needed to rerun. Only evaluate as fail if a request was sent and wrong actual behavior was observed per contract.

### Exercise 6 — Hypothesis and Conclusion

A duplicate callback appears in logs and the order transitions to PAID twice in audit history.

**Question:** What is observation and what is hypothesis?

**Suggested answer:** Observation: two callback/log records and two audit transitions exist in current data. Hypothesis: idempotency is not enforced or the two events had distinct identifiers. Cross-check transaction reference, event ID, state history, and contract before confirming root cause.

### Exercise 7 — Authoritative Source

A newer draft document conflicts with approved acceptance criteria.

**Question:** Should the newer document take precedence?

**Suggested answer:** Not based solely on date. Check approval status, owner, effective version, and change decisions. Ask the decision owner to confirm, then update official sources.

### Exercise 8 — Blameless Communication

Developer says "don't see any bug", tester says "there's definitely a bug", with no shared evidence.

**Question:** What should a facilitator do?

**Suggested answer:** Align on phenomenon, build, environment, data, and timing; separate observations from hypotheses; list missing evidence; assign owners per lead; set an update milestone. Do not force conclusions when oracles/evidence are insufficient.

## 18. Cannot-Reproduce Handling Checklist

### Intake

- [ ] Phenomenon description and impact recorded neutrally.
- [ ] Timestamp, timezone, and frequency asked.
- [ ] Build, environment, client, and request identifiers collected if available.
- [ ] Evidence protected and redacted appropriately.
- [ ] Severe risks escalated per workflow.

### Investigation

- [ ] Preconditions, data, and initial state recreated as closely as possible.
- [ ] Hypotheses backed by evidence and concrete verification methods.
- [ ] Factors varied one at a time under control.
- [ ] Timing, concurrency, async, and external dependencies considered.
- [ ] Attempt counts, seeds, and per-run results saved.
- [ ] Environment and check limitations clearly recorded.

### Conclusion and Follow-Up

- [ ] Ticket status accurately reflects verification level.
- [ ] "Cannot reproduce" is not interpreted as "no defect".
- [ ] Owner, next steps, and update milestone are clear.
- [ ] Impact and risk reviewed before closing/monitoring.

## 19. Unagreed Requirement Clarification Checklist

- [ ] Cited source, version, section, and approval status.
- [ ] Clearly described conflicting interpretations.
- [ ] Provided boundary or exception examples illustrating differences.
- [ ] Identified impact on users, APIs, data, tests, and release.
- [ ] Identified decision owner per governance.
- [ ] Assumptions marked temporary, not recorded as decisions.
- [ ] Decisions include owner, rationale, date, and effective version.
- [ ] Requirements/contracts/test basis and test cases updated in sync.
- [ ] Traceability exists from tests to confirmed decisions.

---

## Key Takeaways

"Cannot reproduce" is an investigation status, not proof that a defect does not exist. Preserve impact and evidence, collect build/environment/data/timestamp/correlation IDs, formulate testable hypotheses, and vary one factor at a time under control. For intermittent bugs, inspect timing, concurrency, async behavior, and dependencies; record every failure rather than letting retries hide signals. When requirements are ambiguous or conflicting, there is no solid enough oracle to decide pass/fail: cite sources and versions, present interpretations with impacts, obtain confirmation from the decision owner, then update requirements, contracts, and test basis. **Good communication helps the entire team distinguish what is known, what is assumed, and what decisions are still needed.**
