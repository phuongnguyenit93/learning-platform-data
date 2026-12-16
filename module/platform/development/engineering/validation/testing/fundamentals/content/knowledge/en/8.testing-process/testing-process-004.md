# Analyzing the Test Basis to Identify What Needs to Be Tested

**Chapter:** Testing Process  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After this lesson, learners can:

1. Explain the role of the **test basis** in the testing process and distinguish the basis from test objects, conditions, scenarios, and test cases.
2. Collect, version-check, and evaluate the quality of basis sources such as requirements, acceptance criteria, designs, API contracts, data models, regulations, and operational data.
3. Analyze the basis to identify functions, rules, states, data, interfaces, and quality characteristics to test.
4. Detect ambiguous, missing, contradictory, or untestable requirements; raise questions and responsibly record assumptions and risks.
5. Apply equivalence partitioning, boundary values, decision tables, state transitions, and risk analysis to derive test conditions.
6. Link requirements to test conditions and test cases, assess coverage, and update scope when the basis changes.

## 1. Why Analyze the Test Basis Before Writing Test Cases?

Imagine a team developing an online course enrollment feature. The requirement document only says: "Learners can enroll in courses with available seats." If a tester immediately writes a single happy-path enrollment test case, many vital questions remain unanswered:

- Is "available seats" checked when the learner opens the page or when the system commits the enrollment?
- If two people simultaneously enroll for the last seat, who gets it?
- Can learners with unverified emails enroll?
- Can one person enroll twice in the same course?
- When a course is full, does the system reject the request or place the learner on a waitlist?
- If a learner cancels, who receives the freed seat?
- If the UI displays "seats available" but the enrollment fails because someone else just took the last seat, what should the system display?

These questions cannot be solved by writing more test cases. First, you must **analyze the test basis** to understand what the product must do, under what conditions, by which rules, and with what risks.

**Test basis analysis** is the systematic examination of information describing the product and its expectations in order to identify testable aspects, conditions to verify, evaluation criteria, and ambiguities requiring clarification. It bridges requirements/design and test design/execution.

Testers do not just read a document and turn each sentence into a test case. They must understand meanings, relationships, exceptions, states, boundaries, and rule impacts—while evaluating whether the basis is clear enough to establish verifiable expected results.

## 2. The Test Basis and Related Concepts

| Concept | Meaning | Course Enrollment Example |
|---|---|---|
| **Test basis** | Information used to determine what to test and what counts as a correct result. | Enrollment requirements, acceptance criteria, capacity rules, waitlist design. |
| **Test object** | The product, component, or artifact being evaluated. | Enrollment feature, enrollment API, seat management service. |
| **Test condition** | A testable aspect derived from the basis. | Course capacity must not be exceeded. |
| **Test scenario** | A flow-level or situational description to evaluate. | Last learner claims the remaining seat while another submits a request. |
| **Test case** | A specific combination of preconditions, data, execution steps, and expected results. | Capacity 30, 29 enrolled; two concurrent requests; only one confirmed. |
| **Test procedure** | Sequence for executing one or more test cases, including setup, run, and teardown. | Create test course, create 29 enrollments, send two requests, check DB, clean up data. |
| **Test oracle** | Reliable method or source for determining the expected result. | Capacity rule approved by business owner and enrollment state per contract. |

One basis item can yield multiple conditions; one condition can be tested by multiple test cases. For instance, "do not exceed capacity" requires testing with plenty of seats, exactly one seat left, full capacity, two competing requests, and after someone cancels.

**Basis analysis is thinking work, not copying documents.** Its value lies in surfacing what is unstated, unexamined combinations, and risks a simple happy path cannot expose.

## 3. Common Test Basis Sources

Not every project has every type of document. Testers must locate relevant sources and verify applicable versions.

| Basis Source | Information to Extract | Things to Watch For |
|---|---|---|
| Business requirements, functional specs | Objectives, rules, conditions, exceptions | Is wording clear, consistent, and verifiable? |
| User stories, acceptance criteria | Needs and target behaviors | Do criteria include negative, boundary, and error cases? |
| Wireframes, prototypes, UI designs | Input fields, messages, states, and user flows | Do visuals reflect accurate rules and states? |
| Architecture, component/sequence diagrams | Components, boundaries, call order, dependencies | Are there single-point failures or alternate paths? |
| API contracts, schemas, integration docs | Structure, data types, status codes, versions | Are there discrepancies between docs and implementation? |
| Data models, storage rules | Relationships, keys, constraints, uniqueness | Could duplicate records or invalid states arise? |
| Regulations, policies, standards | Legal, security, privacy, retention constraints | What is the effective scope and version? |
| SLO/SLA, non-functional requirements | Performance, availability, recovery, capacity | Are thresholds and measurement conditions concrete? |
| Logs, metrics, traces, past incidents | Real behavior, frequent defects, operational weak spots | Is data representative and stripped of sensitive info? |
| User feedback, customer support | Pain points, expectations, real-world flows | Which user group does the feedback represent? |
| Existing product and live behavior | Compatibility behavior, legacy features, regression risk | Current behavior may be a defect; do not treat it as an approved requirement. |

### 3.1. Identifying Versions and Provenance

A test case is only meaningful when we know what basis it rests on. For each major source, record:

- Document name or ID and owning person/team.
- Version, effective date, approval status, or related commit.
- Applicable feature scope and environment.
- Links to related requirements, decisions, or contracts.
- Changes since the previous analysis.

For example, API v1 uses `course_status` with value `OPEN`, whereas API v2 uses `enrollment_state` with value `ENROLLING`. Without recording the version, a tester might create expected results valid for old docs but wrong for the implementation under test.

### 3.2. When Basis Sources Disagree

Suppose acceptance criteria say full courses put learners on a waitlist, whereas the wireframe shows "Sold out" with no action. Current code rejects enrollment. Do not arbitrarily pick one of the three as the standard just because it is easiest to test.

Instead:

1. Record the conflicting statements and the source of each.
2. Identify the impact of each interpretation on users, data, and operations.
3. Ask the business/design owner for an authoritative decision.
4. Record the decision, version, and approver; update relevant basis docs.
5. Finalize expected results only once the rule is clear enough.

While waiting for clarification, continue analyzing independent areas and record risks/blockers. Never turn personal assumptions into official requirements.

## 4. Evaluating Test Basis Quality

A good basis lets you derive verifiable expected behavior. When reading documents, assess at least these qualities:

| Quality | Assessment Question | Example of Failure Sign |
|---|---|---|
| **Correctness** | Do rules reflect approved needs and decisions? | Spec describes the wrong enrollment policy. |
| **Completeness** | Are important conditions, exceptions, states, and outcomes included? | Only describes successful enrollment, silent on full courses. |
| **Consistency** | Do documents and rules contradict each other? | One doc allows waitlisting, another forbids it. |
| **Unambiguity** | Do different readers interpret the same meaning? | "Fast registration," "seats available," "earliest" lack definitions. |
| **Testability** | Can data, actions, and expected results be defined? | "System must be user-friendly" with no evaluation criteria. |
| **Traceability** | Are IDs, provenance, and links to design/tests present? | Unknown which requirement produced a limit rule. |
| **Feasibility** | Can it be executed with available environments and permissions? | Requires load testing with no load environment or data. |
| **Versioned** | Is it clear which basis applies to the build/release? | Old and new docs shared together with no effective status. |

### 4.1. Linguistic Red Flags Requiring Questions

These words often hide undefined conditions:

- "Fast," "easy to use," "stable," "secure," "reasonable."
- "Frequently," "rarely," "immediately," "as soon as possible."
- "Valid," "eligible," "active," "completed."
- "May," "should," "normally," "if necessary."

For instance, "page must load fast" is not enough to write a performance test. Clarify the metric (response time vs. render time), percentile (p95/p99), threshold, load, network region, device, cache state, and environment.

Similarly, "valid user enrolls" must be decomposed into conditions like verified account, open course, no prior active enrollment, and seats available. Never infer unconfirmed business rules on your own.

### 4.2. Assessing Testability

A requirement is testable when you can specify:

1. **Preconditions:** what initial state is required?
2. **Trigger:** what action does the user, API, or event perform?
3. **Expected:** what must the system return, change, or preserve?
4. **Observation:** inspect UI, API, DB, logs, metrics, or user feedback?
5. **Scope:** which roles, data, devices, environments, and versions apply?

If any element is missing, log a question or propose criteria for the owner to confirm. Static testing directly on documents can uncover issues before code is written.

## 5. Process for Analyzing the Basis into Test Conditions

A practical workflow can follow seven steps. Depending on the project, steps repeat when the basis changes.

### Step 1. Define Scope and Objectives

Clarify the feature, release, user groups, platforms, environments, and decisions test results must support. Read service descriptions and release criteria to know boundaries.

Example: analyze enrollment for web and mobile in the upcoming release; focus on capacity accuracy, access permissions, and concurrent enrollment handling.

### Step 2. Gather Basis and Verify Versions

Collect requirements, user stories, acceptance criteria, UI designs, API contracts, data models, architecture, policies, and incident info. Confirm which documents are effective and which remain drafts.

You don't need to read every project document. Pick sources directly tied to scope and risk; record missing sources.

### Step 3. Break Down the Basis into Rules and Testable Elements

Highlight:

- Actors/roles: guest, learner, administrator.
- Inputs: course, account, quantity, timestamp.
- Conditions: course state, account verification, capacity.
- Actions: enroll, cancel, join waitlist.
- Outcomes: state, messages, stored data, emitted events.
- Exceptions: full, duplicate enrollment, connection drop, invalid permissions.
- Quality attributes: performance, security, usability, recovery.

Each rule should have an ID or reference for linking to conditions and test cases later.

### Step 4. Identify Test Conditions

Convert rules into evaluable statements. Examples:

- Accounts with unverified emails cannot enroll.
- Already-enrolled learners do not create a second active enrollment for the same course.
- Confirmed enrollments do not exceed capacity.
- When a course is full, behavior follows the approved waitlist policy.
- Canceling an enrollment updates status and frees a seat per rules.

A condition should describe one aspect clearly enough to design tests, without becoming a full step-by-step script.

### Step 5. Expand with Analysis Techniques

Apply suitable techniques to uncover missing data, combinations, states, and paths. Core techniques are detailed in Section 6.

### Step 6. Assess Risk and Prioritize

Prioritize by likelihood, impact, exposure, detectability, and recovery cost. Put high-risk condition tests into mandatory scope; schedule the rest by time and residual risk level.

### Step 7. Check Completeness and Traceability

Cross-check conditions against the basis to spot important requirements lacking conditions, conditions lacking test cases, or tests lacking a clear basis. Document open questions, approved assumptions, and testing limitations.

~~~mermaid
flowchart TD
    A["Define scope and objectives"] --> B["Gather versioned basis"]
    B --> C["Evaluate quality and ambiguities"]
    C --> D{"Major conflicts or missing basis?"}
    D -- "Yes" --> E["Log questions, risks, and request decision"]
    E --> C
    D -- "No / clarified" --> F["Decompose rules and states"]
    F --> G["Derive test conditions"]
    G --> H["Expand with analysis techniques"]
    H --> I["Prioritize by risk"]
    I --> J["Trace and review coverage"]
    J --> K["Input to test case design"]
~~~

## 6. Analysis Techniques to Find Test Conditions

Not every requirement needs every technique. Choose techniques based on rule structure and risk.

### 6.1. Equivalence Partitioning

Divide input data into groups whose values are expected to be processed similarly. Pick one or a few representatives to test.

For example, a registration form requires age from 18 to 65:

| Partition | Representative Data | Expected Outcome |
|---|---:|---|
| Age under 18 | 17 | Reject per age rule |
| Valid age | 30 | Accept if other conditions pass |
| Age over 65 | 66 | Reject per age rule |
| Non-numeric / invalid DOB | Non-date string | Report data error |
| Missing DOB | Empty | Report missing required field |

Partitioning reduces test counts without guaranteeing every value in a group behaves identically. If boundary risks or special values exist, add separate tests.

### 6.2. Boundary Value Analysis

Defects often cluster at boundaries between partitions. For a valid age range of 18 to 65, test at least:

- Just below lower bound: 17.
- At lower bound: 18.
- Just above lower bound: 19.
- Just below upper bound: 64.
- At upper bound: 65.
- Just above upper bound: 66.

For dates/times, money, capacity, and quantities, specify exact units, precision, and rounding rules. "One day before deadline" depends on timezones and day-calculation rules; do not use arbitrary timestamps and call it boundary testing.

### 6.3. Decision Tables

When outcomes depend on multiple combined conditions, decision tables reveal combinations.

Suppose confirmed enrollment rules are:

- Account must be verified.
- Course must be in `OPEN` state.
- Learner has no active enrollment yet.
- Course must have seats available.
- If the first three hold but the course is full, the system adds the learner to the waitlist.

| Condition / Rule | R1 | R2 | R3 | R4 | R5 |
|---|---|---|---|---|---|
| Account verified? | No | Yes | Yes | Yes | Yes |
| Course OPEN? | Yes | No | Yes | Yes | Yes |
| Active enrollment exists? | No | No | Yes | No | No |
| Seats available? | Yes | Yes | Yes | Yes | No |
| **Outcome** | Reject | Reject | Reject / return existing status | Enroll | Waitlist |

The table only illustrates key combinations. Before using it, clarify precedence when multiple conditions fail simultaneously—for example, if the account is unverified and the course is full, which message is returned? If error messages are also a requirement, test that precedence rule.

### 6.4. State Transition Testing

Suitable when behavior depends on current state and transition events.

Example enrollment states:

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Confirmed: eligible and seat available
    Requested --> Waitlisted: eligible but full
    Requested --> Rejected: ineligible
    Waitlisted --> Confirmed: seat allocated
    Confirmed --> Cancelled: learner cancels
    Waitlisted --> Cancelled: leaves waitlist
    Rejected --> [*]
    Cancelled --> [*]
~~~

Test questions:

- Can `Cancelled` transition to `Confirmed`? If so, under what condition?
- Can the seat-allocation event execute twice?
- When a course closes, how are `Waitlisted` users handled?
- Can a stale callback revert `Confirmed` back to `Requested`?
- Who is authorized to trigger each transition?

Do not check only valid states; test valid transitions, forbidden transitions, terminal states, and duplicate/out-of-order events.

### 6.5. Use Case and Business Flow Analysis

For a user goal, identify:

- Main flow.
- Alternative flows.
- Exception flows.
- Decision points.
- Preconditions and postconditions.

For example, "cancel course enrollment" has a main flow of successful cancellation; an alternative flow when the course has started; exceptions when network drops or cancellation is submitted twice. Flow scenarios connect multiple rules into meaningful journeys.

### 6.6. Pairwise and Data Combinations

When there are many configuration factors (browser, OS, role, course type, language), full combinations grow rapidly. Pairwise testing selects a set such that every pair of values between any two factors appears at least once.

Pairwise helps shrink configuration combinations, but it does not replace testing high-risk business combinations or known three-way+ interactions. Add critical risk-driven combinations explicitly.

### 6.7. Defect Analysis and Past Experience

Examine defects, incidents, logs, and user feedback to identify:

- Which conditions were previously missed?
- Which changes frequently cause regressions?
- Which components often time out or change contracts?
- Which data is hard to reproduce in test environments?
- Are there assumptions frequently misunderstood across teams?

Past experience informs hypotheses and priorities, not proof that old bugs will necessarily recur.

## 7. End-to-End Example: Basis Analysis for Course Enrollment

### 7.1. Assumed Approved Basis Set

To illustrate, suppose the business owner confirms these rules:

1. Maximum course capacity is **30 learners**.
2. Only email-verified accounts may enroll.
3. Only courses in **OPEN** status accept enrollments.
4. Each account may have only one active enrollment per course.
5. If seats are available, a valid request enrolls and takes one seat.
6. If 30 learners are already enrolled, a valid request enters the waitlist by receipt order.
7. When a confirmed learner cancels, the seat goes to the first eligible person on the waitlist.
8. The system must not confirm enrollments beyond capacity when multiple requests arrive concurrently.

This is a hypothetical basis for the lesson, not a universal rule for all learning platforms. A real product must confirm rules for fees, cancellation deadlines, waitlist priorities, and admin overrides.

### 7.2. Decomposing Requirements into Conditions

| Basis ID | Rule | Derived Test Condition |
|---|---|---|
| ENR-01 | Max capacity 30 | At no time do Confirmed enrollments exceed 30 |
| ENR-02 | Account must be verified | Unverified account cannot create Confirmed or Waitlisted enrollment |
| ENR-03 | Course must be OPEN | CLOSED course rejects new enrollments |
| ENR-04 | One active enrollment per account/course | Duplicate request does not create a second active enrollment |
| ENR-05 | Enroll if seats available | Valid request at 29 capacity creates one Confirmed enrollment |
| ENR-06 | Waitlist when full | Valid request at 30 enrolled creates Waitlisted status |
| ENR-07 | Cancel frees seat for first eligible waitlister | First person in queue gets the seat; status and ordering stay consistent |
| ENR-08 | Concurrent requests do not exceed capacity | Two requests competing for one seat cannot both be Confirmed |

### 7.3. Boundary Data Design for Capacity

| Initial State | New Requests | Expected Result |
|---:|---:|---|
| 0/30 | 1 | 1 Confirmed |
| 29/30 | 1 | 30 Confirmed |
| 30/30 | 1 | 1 Waitlisted |
| 29/30 | 2 concurrent requests | At most 1 Confirmed; remaining request follows waitlist rule |
| 30/30, one cancels | 1 eligible person waiting | Seat allocated to first in line per confirmed order |

Observation points are actual Confirmed record counts, each request's status, and queue ordering. Checking only a UI message saying "Enrollment successful" is insufficient.

### 7.4. Decision Table Example for Selected Conditions

| Condition | T1 | T2 | T3 | T4 | T5 |
|---|---|---|---|---|---|
| Email verified | Yes | No | Yes | Yes | Yes |
| Course OPEN | Yes | Yes | No | Yes | Yes |
| Active enrollment exists | No | No | No | Yes | No |
| Seats available | Yes | Yes | Yes | Yes | No |
| **Outcome** | Confirmed | Rejected | Rejected | No duplicate created | Waitlisted |

From the table, separate test cases can be built for each rule. Add tests combining multiple failing conditions to verify error message priority if the product specifies exact messaging.

### 7.5. A Derived Detailed Test Case

| Attribute | Content |
|---|---|
| ID | ENR-CAP-002 |
| Basis | ENR-01, ENR-05 |
| Objective | Verify the final enrollment does not exceed capacity |
| Preconditions | Course OPEN, capacity 30; 29 Confirmed already; test user email verified and not yet enrolled |
| Data | One valid unenrolled account |
| Steps | Submit enrollment request; query enrollment status and total Confirmed count |
| Expected | New request is Confirmed; total Confirmed equals 30, not greater than 30 |
| Evidence | API response, enrollment record, Confirmed count, log/trace with correlation ID |
| Cleanup | Cancel test enrollment or reset course per test environment procedure |

A test case does not need to repeat every basis detail if it clearly links to requirement IDs and source versions. What matters is that others can tell where expected results came from.

## 8. Risk Analysis to Decide What to Test First

It is impossible to test every combination in every environment. Risk analysis focuses attention on conditions capable of severe impact.

### 8.1. Assessing Likelihood and Impact

An illustrative scoring scale:

- Likelihood: 1 (low), 2 (medium), 3 (high).
- Impact: 1 (minor), 2 (significant), 3 (severe).
- Reference priority score = likelihood × impact.

| Risk | Likelihood | Impact | Score | Priority |
|---|---:|---:|---:|---|
| Exceeding capacity via concurrent enrollment | 2 | 3 | 6 | Very high |
| Unverified user enrolls anyway | 2 | 2 | 4 | High |
| Enrolled user creates duplicate record | 2 | 2 | 4 | High |
| Email notification delayed a few minutes | 2 | 1 | 2 | Lower, if rights are unaffected |

Scores help the team discuss and rank. If legal, financial, or safety impacts are high, do not let a moderate score dilute mandatory controls.

### 8.2. Factors Increasing Priority

- Sensitive data, money, access permissions, or irreversible states.
- High usage frequency or large affected user base.
- Recent changes to critical components/dependencies.
- History of similar defects or incidents.
- Hard to detect if occurring in production.
- High recovery cost or cascading impact.

### 8.3. Prioritization Does Not Mean Ignoring

Low-priority conditions may still need testing when:

- They are mandatory under regulations or contracts.
- A new change directly affects them.
- They are prerequisites for an important flow.
- New incident evidence changes the risk level.

When time is insufficient, document tested scope, untested scope, and residual risks so accountable stakeholders can decide.

## 9. Traceability and Assessing Basis Coverage

Traceability connects basis sources with conditions and test cases. It helps answer:

- Which requirements have test conditions?
- Which conditions have test cases?
- Which test cases cover multiple requirements?
- Which tests are affected by a requirement change?
- Are there tests with no basis or an outdated basis?

### 9.1. Simple Traceability Matrix

| Basis | Test Condition | Test Case | Status |
|---|---|---|---|
| ENR-01 capacity | Must not exceed 30 | ENR-CAP-001, ENR-CAP-002, ENR-CAP-003 | Covered by tests |
| ENR-02 email verification | Unverified account rejected | ENR-AUTH-001 | Covered by test |
| ENR-03 OPEN status | CLOSED course rejects enrollments | ENR-STATE-001 | Covered by test |
| ENR-04 no duplicate | No second active record created | ENR-DUP-001 | Covered by test |
| ENR-07 waitlist | First eligible gets freed seat | Not created | Missing test |
| ENR-08 concurrency | Capacity not exceeded under competition | ENR-CONC-001 | Covered by test |

This matrix is an example. Real projects may use requirement/test management tools to store many-to-many relationships and change history.

### 9.2. Coverage Types Should Not Be Equated

| Metric | Shows | Does Not Prove |
|---|---|---|
| Requirement coverage | How many requirements link to tests | Whether tests are deep enough or requirements fit user needs |
| Test condition coverage | How many conditions have tests | That all data, combinations, or states were tried |
| Risk coverage | Which key risks have testing/evidence | That risks have vanished completely |
| Code coverage | Which code/branches executed | That behavior is correct or expected results are right |
| Scenario coverage | Which business flows were evaluated | That all variants of the flows were checked |

For example, 100% requirement coverage can still miss boundary values, concurrency races, and dependency failures. Coverage must be read alongside basis quality, oracle quality, and risk levels.

### 9.3. Updating Traceability When the Basis Changes

When requirements or contracts change:

1. Identify the version and modified content.
2. Locate linked conditions and test cases.
3. Assess whether the change impacts other flows, data, UI, or risks.
4. Update expected results, data, and environments if needed.
5. Flag outdated tests, tests needing re-runs, or missing tests to add.
6. Preserve history to show which tests came from which basis version.

Never modify a test to PASS under new behavior before confirming the new behavior is an approved decision.

## 10. Handling Ambiguities, Assumptions, and Gaps

### 10.1. Distinguishing Questions, Assumptions, and Decisions

- **Open question:** information needing owner clarification; not yet a rule.
- **Assumption:** temporary interpretation to unblock partial work; must record acceptor, scope, and review deadline.
- **Decision:** answer agreed upon by an authorized person; must update the official basis.
- **Risk:** potential impact if the ambiguity remains unresolved.

Example:

| Type | Content |
|---|---|
| Question | If two users enroll for the last seat simultaneously, is order determined by API receipt time or DB commit time? |
| Temporary assumption | Use atomic system-recorded order to test the internal prototype. |
| Decision needed | Business owner and architect confirm fairness rule and timing measurement. |
| Risk | Both users see success or the earlier sender loses the seat. |

### 10.2. Clarification Question Template

~~~text
ID: CLARIFY-ENR-004
Source: Course enrollment user story, version 1.3
Issue: Priority order undefined when two concurrent requests claim the last seat.
Question: Does the system choose by API receipt timestamp, DB write timestamp, or another criterion?
Impact: Correctness, fairness, enrollment data, and test reproducibility.
Decision owner: Business owner + enrollment service architect.
Status: OPEN
Affected scope: ENR-01, ENR-08, concurrency tests.
~~~

### 10.3. When Immediate Clarification Is Unavailable

Continue testing independent conditions that already have a clear basis. For blocked parts:

- Explicitly note which tests cannot be designed or lack expected results.
- Describe impact if misunderstood.
- Propose options with pros/cons if requested.
- Add to the risk register and escalate appropriately.
- Never silently skip or convert personal assumptions into release criteria.

## 11. Outputs of Basis Analysis

At the end of analysis, the team should have outputs ready for test design:

| Output | Content |
|---|---|
| Basis inventory | Sources, versions, statuses, and owners |
| Scope / test items list | Components, interfaces, platforms, and related flows |
| Test conditions | Rules and aspects to evaluate |
| Quality risks | Likelihood, impact, priorities, and planned controls |
| Questions / assumptions | Ambiguities, decision-makers, resolution status |
| Analysis techniques | Partitioning, boundaries, decision tables, states, flows, combinations |
| Coverage criteria | Which requirements/conditions/risks must be linked and checked |
| Traceability matrix | Links across basis, conditions, and test cases |
| Constraints and dependencies | Unavailable environments, data, permissions, external systems |

Outputs may live in test management tools, analysis docs, backlogs, or traceability matrices. What matters is that relevant teams can view, update, and trace decision provenance.

## 12. Common Mistakes in Basis Analysis

| Poor Practice | Why It Causes Problems | Improvement |
|---|---|---|
| Reading only the happy path | Misses negative, boundary, exception, and error states | Decompose each rule into valid/invalid conditions and related states |
| Copying requirement sentences verbatim into test cases | Lacks concrete data, steps, and expected results | Derive preconditions, inputs, triggers, and evidence |
| Using current behavior as the standard | Can legitimize existing defects | Check authoritative basis and resolve conflicts |
| Ignoring document versions | Tests may rely on obsolete rules | Record source, version, and effective date |
| Guessing on ambiguous requirements | Expected results lack approval; test results lose credibility | Raise clarification questions and log assumptions/risks |
| Measuring coverage only by test counts | Duplicate tests inflate percentages | Assess links, quality, risks, and untested conditions |
| Over-analyzing details before understanding risks | Wastes time on low-value cases | Prioritize by impact, likelihood, and change |
| Failing to update tests when the basis changes | Test suite no longer represents requested product | Use traceability and change impact analysis |

## 13. Applied Exercises

### Exercise 1 — Finding Ambiguities in a Requirement

**Requirement:** "The system must send early notifications to learners when a course is about to start."

Identify at least five points needing clarification before writing test cases and state one test condition that can be created once decided.

**Suggested Answer:**

- How early is "about to start"? 24 hours, 1 hour, or configurable?
- Which timezone is used: course, learner, or server?
- Sent via email, push, or both?
- What if contact info is missing or the learner disabled push?
- Are duplicate sends allowed? How is "already sent" tracked?
- If the course reschedules or cancels after notification, how are updates sent?
- Are there latency, delivery success rate, or retry requirements?

After decisions, a condition could be: "For a course starting in exactly 24 hours under the specified timezone, eligible learners receive exactly one notification via registered channels within the agreed SLA window."

### Exercise 2 — Selecting Analysis Techniques

**Scenario:** A password-change API requires new passwords to be 12–64 characters long, contain at least one uppercase letter and one digit; the verification token must be valid and unused.

Select techniques to derive conditions and propose test data.

**Suggested Answer:**

- Equivalence partitioning: valid/invalid passwords, valid/expired/used/nonexistent tokens.
- Boundary values: lengths 11, 12, 13, 63, 64, 65 characters; clarify Unicode counting rules if unclear.
- Decision table: passing/failing password combined with valid/invalid token.
- State transitions: token moves from unused to used; second use must be rejected.
- Expected results must cover both API outcome and whether the password actually updated; never log real passwords/tokens.

### Exercise 3 — Evaluating Coverage

**Scenario:** A story has 8 requirements. The traceability matrix shows all 8 have test cases, but tests only run happy paths with no checks for timeouts, authorization, or boundary data.

Assess whether full coverage can be claimed and what to do next.

**Suggested Answer:**

Completeness cannot be claimed solely from requirement coverage. Decompose each requirement into conditions, risks, and negative/boundary cases; add authorization, timeout, and boundary data tests based on the basis; define expected results and evidence; update the traceability matrix; and explicitly state residual risks.

## 14. Self-Check Questions

**Question 1.** How do the test basis and test object differ?  
**Answer:** The object is what is evaluated; the basis is the information used to determine what to test and what counts as correct.

**Question 2.** Why shouldn't current system behavior be used as the sole test oracle?  
**Answer:** Current behavior may contain defects or fail to match approved requirements.

**Question 3.** When a requirement says "must be fast" without thresholds, what should you do?  
**Answer:** Clarify metrics, thresholds, percentiles, load, devices/networks, and environments before defining performance expected results.

**Question 4.** What is the benefit of boundary value analysis?  
**Answer:** It targets boundaries between partitions, where comparison operators and threshold handling commonly fail.

**Question 5.** Does 100% requirement coverage mean all risks have been tested?  
**Answer:** No. One requirement may require multiple conditions, data, states, and risks; depth and test quality must be evaluated.

**Question 6.** When two documents contradict each other, should the tester pick the easiest interpretation to test?  
**Answer:** No. Record the contradiction, identify the authoritative owner, and obtain a decision before finalizing expected results.

## Key Takeaways

Test basis analysis answers **"what needs to be tested and why?"** before the team decides to write test cases or choose tools. Identify sources and versions, evaluate correctness/completeness/consistency/testability, decompose rules into conditions, expand with analysis techniques, and prioritize by risk.

A trustworthy test suite must trace back to an authoritative basis, specify clear expected results, and disclose both tested scope and remaining unknowns. When the basis changes, conditions, test cases, and coverage assessments must be revisited too.
