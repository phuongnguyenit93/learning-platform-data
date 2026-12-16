# Concrete Examples Help Align Understanding of Requirements

A requirement statement can be read the same way grammatically by everyone yet understood differently when it must be implemented. For example, "students can enroll in courses with available seats" sounds clear. However, the team still needs to answer: can a student who enrolled previously enroll again, at what moment are seats counted, how are two people competing for the last seat handled, and how does the system respond when the course is full?

Concrete examples help stakeholders turn implicit assumptions into situations they can review together. When business analysts, developers, and testers agree on inputs, conditions, and expected outcomes together, the team reduces late debates, catches omitted cases early, and creates a reliable basis for testing.

This lesson belongs to the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing error, defect, and failure to verification, validation, test levels, and test types. Learners practice designing test cases, preparing data and environments, choosing manual or automated testing, logging defects, and evaluating risk-based coverage. In this lesson, the focus is on using examples to clarify requirements and acceptance criteria before designing and executing tests.

After this lesson, learners can:

- Explain why natural-language requirements often lead to multiple interpretations.
- Distinguish requirements, business rules, acceptance criteria, illustrative examples, and test cases.
- Ask questions to clarify actors, conditions, data, timing, outcomes, and exceptions.
- Use success, failure, boundary, and abnormal scenarios to check requirement completeness.
- Write observable and verifiable acceptance criteria, including Given–When–Then form where appropriate.
- Use decision tables, data tables, and counterexamples to align rules with multiple conditions.
- Link requirements with examples, test cases, and test evidence; manage assumptions and changes to avoid contradictions.

## 1. Why Are Concrete Examples Needed?

Requirements are usually written in natural language so many people can read and discuss them. This strength is also a source of ambiguity: words such as "fast," "valid," "eligible," "on time," "user," "success," or "processed" can carry different meanings across roles.

For example, the sentence "the system sends a notification after successful enrollment" does not specify:

- Does "successful enrollment" mean when the user clicks the button, when the server receives the request, or when the transaction is durably persisted?
- Does the notification appear immediately on screen, get sent via email, or both?
- If the email service is temporarily down, is the enrollment cancelled?
- Are multiple notifications sent if the user clicks the button twice?
- What information must the notification contain, and must sensitive data be withheld?

A fully described example exposes these questions. It creates a shared situation for everyone to analyze together instead of relying on personal mental models.

Examples are helpful because they:

1. **Clarify wording:** replace "valid enrollment" with concrete conditions on account status, prerequisites, and deadlines.
2. **Expose hidden rules:** looking at two users enrolling for the last seat forces the team to define concurrency handling.
3. **Create testable outcomes:** stating input data and expected states helps testers know what to observe.
4. **Detect exceptions early:** failure examples and boundary data reveal where requirements lack rules.
5. **Create shared language:** business, development, and testing can reference the same concrete situation.

Examples do not automatically make a requirement right or complete. An example may reflect a wrong assumption, a happy case only, or just part of a rule. The team must ask which general rule the example represents, what exceptions exist, and who has authority to confirm.

## 2. Distinguishing Requirements, Rules, Criteria, Examples, and Test Cases

These concepts are related but serve different purposes.

| Concept | Role | Example in Course Enrollment |
| --- | --- | --- |
| **Requirement** | Describes a need or capability the product must meet. | Eligible students can enroll in courses currently open for enrollment. |
| **Business rule** | States conditions or policies governing behavior. | Only active students who have completed prerequisite courses are eligible to enroll. |
| **Acceptance criteria** | Defines observable conditions to confirm the requirement is met. | When an eligible student submits a request during the enrollment window and the course has seats, the system creates exactly one confirmed enrollment. |
| **Illustrative example** | Shows a concrete instance that the rule must handle. | Student A has completed prerequisites; the course has one seat left; A's request is confirmed and remaining seats become 0. |
| **Test case** | Instructions to execute a check with data, steps, and expected results. | Create account A, mark prerequisites complete, create a course with one seat left, submit enrollment request, verify response and system records. |

One requirement can have multiple rules; each rule can need multiple examples; one example can support multiple test cases. Acceptance criteria define conditions for evaluating outcomes, whereas test cases specify how to collect evidence in a concrete run.

Do not turn every example into an isolated separate requirement. State the general rule clearly, then use examples to illustrate key scenario groups. Having only a list of examples without general rules may lead readers to think the system only needs to handle the exact listed values.

## 3. Structure of a Verifiable Example

A useful example needs enough information for others to understand and verify. You can use this framework:

| Component | Question to Answer |
| --- | --- |
| Context and goal | What is the user trying to accomplish? |
| Actor | Who performs or is affected? What are their roles and permissions? |
| Preconditions | What state are the system and data in before the operation? |
| Event or action | What triggers processing? |
| Input data | Which specific values are sent or read? |
| Applicable rules | Which conditions determine the outcome? |
| Expected result | What must the response, state, data, and side effects be? |
| Exceptions | What happens if conditions are missing, data is wrong, or dependencies fail? |
| Evidence | Where can the result be observed—UI, API, logs, database, or metrics? |

A sketch like "A enrolls in a course and succeeds" lacks preconditions, course state, capacity, and evidence. A better description is:

> Before the action, student A is active, has completed prerequisite courses, and is not enrolled in course K. K is open for enrollment, has exactly one seat remaining, and has no waitlist. A submits a valid enrollment request. The system creates one confirmed enrollment for A, creates no duplicate records, and remaining seats become 0. The result is reflected in the response and the enrollment status can be queried after the transaction.

This description is still an example, not the entire specification. It provides enough detail for the team to verify whether they agree on conditions, outcomes, and how to observe them.

### 3.1. Clarifying Ambiguous Terms with Questions

When encountering phrases open to multiple interpretations, ask using concrete scenarios.

| Ambiguous Phrase | Clarifying Question | Outcome to Record |
| --- | --- | --- |
| "Valid user" | Which roles? What account status must it be in? Is email verification needed? | List of roles and account conditions. |
| "Seats available" | Are temporarily held seats counted? Are cancelled seats freed immediately? | Formula or rule defining remaining capacity. |
| "Before deadline" | Is a timestamp exactly on the deadline accepted? Which time zone? | Time boundary rule and time zone. |
| "Send notification" | Which channel, when, what content, how are retries handled? | Trigger event, channel, content, and error behavior. |
| "Fast" | Measured from where to where, at what load, for what percentage of requests? | Metric, measurement condition, and acceptance threshold. |
| "Access denied" | Which error response? Does it reveal whether the resource exists? Is it logged? | Denial behavior, permitted disclosure, and security evidence. |

Avoid asking "is that clear now?" because answering "yes" does not prove everyone shares the same interpretation. Ask each stakeholder to predict the outcome of several different scenarios, then compare answers. Differing predictions signal a need for clarification.

## 4. How to Build an Example Set Covering Rules

Do not pick only easy success cases. A good example set should represent different kinds of situations. You can follow this sequence:

### 4.1. Start with the Normal Case

Pick a common situation with valid data and no exception conditions. For example: an eligible student enrolls in an open course with plenty of seats. This case aligns the team on the main flow and baseline outcome.

### 4.2. Add Condition-Violation Cases

Vary one condition at a time to understand when the system must reject. For example: locked account, incomplete prerequisites, course not yet open, or enrollment closed. Each case needs defined error messages, data states, and side effects.

### 4.3. Check Boundary Values

Points just before, exactly at, and just after a boundary often expose different interpretations. With an enrollment deadline of 17:00:

- How is a request arriving at 16:59:59 handled?
- Is a request timestamped exactly 17:00:00 accepted or rejected?
- How is a request arriving at 17:00:01 handled?

The team must specify time source, clock precision, time zone, and comparison rule. Implementers cannot be left to guess `>` vs. `>=`.

### 4.4. Consider States and Event Ordering

An operation valid in one state may be invalid in another. Consider clicking twice, retrying after timeout, cancelling then re-enrolling, or one operation happening concurrently with another's.

For example, if a user sends an enrollment request and loses connection before receiving a response, they may resend. The team must agree on whether the system detects duplicate requests and prevents creating two enrollments.

### 4.5. Consider Permissions and Other Users' Data

Do not test only authorized roles. Check cases where a user attempts to access another account's resources by changing identifiers, calling the API directly, or reusing old links. Expected results must state which data is denied and which data may be displayed.

### 4.6. Consider Dependencies and Operational Conditions

If the flow depends on email, payment, queues, or external services, ask what happens when a dependency is slow, disconnected, or returns errors. A concrete example helps determine whether the main action completes, retries, queues, or must roll back.

### 4.7. Consider Quality Requirements

Examples should express measurement conditions for performance, reliability, security, usability, and compatibility. "The enrollment page must be fast" is insufficient; describe request type, load, metric, threshold, and collection method. Do not mix unrelated quality goals into a single undiagnosable criterion.

## 5. Running Example: Aligning Course Enrollment Requirements

Suppose the team receives a user story:

> As a student, I want to enroll in a suitable course so that I can attend classes next term.

The user story states the user and goal, but does not define enough rules. The team needs clarification before treating the story as ready for development and testing.

### 5.1. Listing Questions Before Writing Criteria

| Topic | Questions to Align |
| --- | --- |
| Account | Which accounts can enroll? How are pending-verification or locked accounts handled? |
| Academic criteria | Where are prerequisites defined? Which statuses count as "completed"? |
| Timing | Do courses have separate enrollment windows? Is the closing timestamp inclusive? |
| Capacity | Is capacity counted by confirmed enrollments, temporary holds, or both? |
| Duplication | Can a student submit multiple requests for the same course? Does retrying after timeout create a new record? |
| Full capacity | Reject, place on a waitlist, or allow hold requests? |
| Concurrency | Two students submit requests simultaneously when one seat remains—what is the outcome? |
| Feedback | Where do users see status and rejection reasons? |
| Notifications | When are emails or in-app notifications sent? What if sending fails? |

Policy questions must be confirmed by someone with business authority. Developers or testers may propose options and point out risks, but should not decide policy on behalf of the requirement owner.

### 5.2. Recording Agreed Rules

Suppose business stakeholders confirm these illustrative rules for the exercise:

1. Only active student accounts may submit enrollment requests.
2. Students must have completed all prerequisites configured for the course.
3. The course must be open for enrollment and processing time must fall within the published window.
4. A student may have at most one confirmed enrollment for the same course.
5. When seats remain, the system confirms enrollment and maintains consistent seat counts within the transaction.
6. When full, the system rejects with a clear reason; this example assumes no waitlist exists.
7. If a request is resent, the system creates no duplicate enrollment.
8. Sending notifications is a secondary action; notification failure does not discard a confirmed enrollment.

This is a hypothetical rule set illustrating the method. Real projects may have waitlists, temporary holds, payments, or other policies. Such differences must be recorded as explicit business decisions.

### 5.3. Writing Examples in Given–When–Then

Given–When–Then is a way to present a scenario in three parts:

- **Given:** context, preconditions, and initial data.
- **When:** action or event being tested.
- **Then:** observable and verifiable outcomes.

Success example:

```gherkin
Scenario: Eligible student enrolls in a course with available seats
  Given an active student account
    And the student has completed all prerequisite courses
    And the course is open for enrollment with 2 seats remaining
    And the student does not yet have a confirmed enrollment for the course
  When the student submits a valid enrollment request
  Then the system creates exactly 1 enrollment with status CONFIRMED
    And remaining seats decrease from 2 to 1
    And the student sees the enrollment status as confirmed
```

Missing prerequisite example:

```gherkin
Scenario: Reject enrollment when a prerequisite course is incomplete
  Given an active student account
    And the student has not completed one prerequisite course
    And the course is open for enrollment with seats remaining
  When the student submits an enrollment request
  Then the system rejects the request due to unmet prerequisites
    And creates no CONFIRMED enrollment
    And remaining seats remain unchanged
```

Full capacity example:

```gherkin
Scenario: Reject enrollment when course reaches full capacity
  Given an eligible student for enrollment
    And the course is open for enrollment
    And confirmed enrollments equal maximum capacity
  When the student submits an enrollment request
  Then the system rejects because the course is full
    And creates no CONFIRMED enrollment
    And confirmed enrollments do not exceed capacity
```

Examples align both context and outcomes. However, Given–When–Then does not resolve missing rules on its own. If the team has not agreed on what "active" means, writing that phrase into Given merely moves the ambiguity into another format.

### 5.4. Using Decision Tables for Multiple Conditions

When outcomes depend on multiple conditions, decision tables reveal combinations and corresponding actions. For the enrollment example, consider three basic conditions: active account, prerequisites met, and seats available.

| Rule | Active Account | Prerequisites Met | Seats Available | Outcome |
| --- | --- | --- | --- | --- |
| R1 | Yes | Yes | Yes | Confirm enrollment if other conditions are also valid. |
| R2 | No | Yes | Yes | Reject because account is inactive. |
| R3 | Yes | No | Yes | Reject due to unmet prerequisites. |
| R4 | Yes | Yes | No | Reject because course is full. |
| R5 | No | No | Yes | Reject; message precedence rule must be defined. |
| R6 | Yes | No | No | Reject; message precedence rule must be defined. |

This table illustrates only notable combinations. Three Boolean conditions yield eight combinations; the team must decide which combinations are impossible, which must be tested, and whether the system shows one or multiple reasons when several conditions fail.

An often-overlooked question is **message priority order**. If a student has both a locked account and missing prerequisites, which reason does the system show? It can display all safe and helpful reasons, or only one according to priority order. Whichever option is chosen, results must be consistent and captured in criteria.

### 5.5. Clarifying Time Boundaries

Suppose the published enrollment window is from 09:00 on 01/06 to 17:00 on 10/06. The phrase "within the enrollment window" still needs clarity on whether endpoints are inclusive.

| Processing Timestamp in Agreed Time Zone | Question | Example Outcome If Interval Is `[start, end)` |
| --- | --- | --- |
| 08:59:59 on 01/06 | Before opening time? | Reject because enrollment is not open yet. |
| 09:00:00 on 01/06 | Exact opening time? | Accept if other conditions pass. |
| 16:59:59 on 10/06 | Before closing time? | Accept if other conditions pass. |
| 17:00:00 on 10/06 | Exact closing time? | Reject because enrollment is closed. |
| 17:00:01 on 10/06 | After closing time? | Reject because enrollment is closed. |

Notation `[start, end)` means inclusive of start time and exclusive of end time. This is only one policy choice. If the business wants to permit enrollment at the exact closing timestamp, a different rule must be used and time precision handling specified.

The team must also agree on which clock is authoritative: server time, business system time, or user device time. For critical operations, client device time should generally not be the sole basis because it can skew or be altered.

### 5.6. Clarifying Retries and Concurrent Processing

Two seemingly similar situations differ fundamentally:

- **Retry (resending):** the same person resends a request after receiving no response. The system must identify whether that request was already processed to avoid duplicate transactions.
- **Concurrency:** two different people submit requests simultaneously when one seat remains. The system must ensure only one transaction gets the last seat.

Retry example:

```gherkin
Scenario: Resending request does not create duplicate enrollment
  Given the student already has a CONFIRMED enrollment for the course
  When the student resends the same enrollment request
  Then the system returns the existing enrollment status or agreed equivalent response
    And creates no additional enrollment
    And remaining seats are not decremented a second time
```

Concurrency example:

```gherkin
Scenario: Two students compete for one final seat
  Given the course has exactly 1 seat remaining
    And student A and student B are both eligible
  When A and B submit enrollment requests nearly simultaneously
  Then only one request is confirmed
    And the other request is rejected because the course is full
    And total CONFIRMED enrollments do not exceed capacity
```

When testing, check data state after both requests finish, not only the returned messages. This example turns a generic requirement about "seats available" into a testable rule under resource contention.

## 6. Turning Examples into Good Acceptance Criteria

Acceptance criteria are conditions for stakeholders to verify that a requirement or user story meets agreed goals. Good criteria should have these traits:

- **Unambiguous:** avoid subjective words or undefined terminology.
- **Observable:** state behaviors, data, states, or metrics testers can collect.
- **Verifiable:** have expected results and a source to determine them.
- **Scoped:** specify applicable conditions and boundaries.
- **Consistent:** do not contradict other rules or criteria.
- **Business-valuable:** check user goals and key consequences, not mere UI minutiae.

Comparison:

| Weak Criterion | Problem | More Verifiable Criterion |
| --- | --- | --- |
| Students can enroll easily. | "Easily" cannot be measured; lacks conditions and outcomes. | Eligible students can submit enrollment requests during open hours; system returns confirmation status or rejection reason per rule. |
| Page must load fast. | No load, metric, threshold, or measurement point. | Under agreed load and environment, p95 response time of the course-list API does not exceed the approved threshold. |
| Others cannot see info. | "Others" and "info" are undefined. | Students without permission for an enrollment record cannot read protected fields via UI or API. |
| Send notification on successful enrollment. | Unclear success event, channel, and failure behavior. | After the enrollment transaction is durably confirmed, the system creates an in-app notification; email failure does not roll back the enrollment transaction. |

### 6.1. Writing Readable and Stable Given–When–Then

A Given–When–Then criterion should focus on one rule or one main outcome. Avoid stuffing unrelated conditions into one long Scenario. When multiple cases differ only in data, Scenario Outline and Examples can avoid repetition.

```gherkin
Scenario Outline: Reject enrollment when timestamp is outside allowed window
  Given an eligible student and a course open per enrollment schedule
  When the request is processed at "<thoi_diem>"
  Then the system returns "<ket_qua>"
    And creates no CONFIRMED enrollment if result is "TU_CHOI"

Examples:
  | thoi_diem              | ket_qua  |
  | 08:59:59 ngày 01/06    | TU_CHOI  |
  | 09:00:00 ngày 01/06    | CHAP_NHAN|
  | 16:59:59 ngày 10/06    | CHAP_NHAN|
  | 17:00:00 ngày 10/06    | TU_CHOI  |
```

In automated tests, use standard date-time formats, explicit time zones, and controllable clocks in the test environment. The Vietnamese strings in the table above help readers understand the example and are not mandatory machine data formats.

### 6.2. Do Not Turn Criteria into Overly Detailed UI Instructions

Acceptance criteria should focus on behavior and value. Unless business requirements mandate a specific presentation, avoid locking down colors, button positions, or UI widget names. Those details belong to UI design and may change without changing business behavior.

However, when presentation affects usability, accessibility, or safety, it needs specific verifiable criteria. For instance, error messages must be associated with the corresponding input field and readable by assistive technology, if that is an agreed requirement.

## 7. Using Examples for Non-Functional Requirements

Non-functional requirements also need concrete examples. The difference is that outcomes are typically measurements, levels, or behaviors under operating conditions rather than just a single business response.

### 7.1. Performance

"The system responds quickly" needs clarification on:

- Which feature or endpoint is measured?
- Measured from request send until when: first byte, full response, or UI finished rendering?
- What are concurrent load and dataset size?
- Use p50, p95, p99, or average time?
- What are environment, cache, warm-up time, and measurement duration?
- What is the maximum error rate?

Example criterion:

> In a performance test environment configured per the approved load profile, with 300 concurrent user sessions and representative course data size, p95 response time of the course-list API does not exceed 1.5 seconds during the steady measurement phase; server error response rate is below 1%.

Numbers in the example are hypothetical for illustration. Teams must derive thresholds from user needs, usage data, infrastructure, and service commitments. A measurement report lacking load configuration and environment details is difficult to use as evidence.

### 7.2. Security

"Only the account owner can view enrollments" should have examples for both authorized and unauthorized users:

- Student A accesses A's enrollment record: system returns allowed data.
- Student A replaces record ID with B's ID: system denies and does not leak protected data fields.
- Appropriately authorized training staff access within assigned scope: system permits per role policy.
- An account whose permissions were revoked continues using an old session: system enforces agreed session invalidation rules.

Examples must cover both UI and API if both can access data. Merely hiding a button on the UI is not enough to prove access rights are protected.

### 7.3. Reliability and Recovery

"Enrollments are not lost when the notification service fails" must specify transaction boundaries. Example: after an enrollment is durably saved, the email service goes down; the enrollment remains CONFIRMED, the notification is queued or retried per policy, and resending the notification creates no extra enrollment.

### 7.4. Usability and Accessibility

Replace "the enrollment process must be easy to use" with an observable scenario: participants from the target user group are tasked with completing enrollment in a test environment; the team records completion rate, time, operational errors, and points where users needed help. If accessibility requirements exist, define concrete criteria such as keyboard navigation, accessible names for controls, focus order, and error message readability.

Do not invent usability metrics without agreeing on methodology. Results depend on participant group, familiarity, devices, tasks, and how the test session is conducted.

## 8. Running a Requirements Clarification Workshop Using Examples

A short clarification session can produce useful outcomes if the right people attend and stay focused on decisions.

### 8.1. Participants

- **Business representative or Product Owner:** explains goals, rules, and policy decisions.
- **Developer:** highlights technical conditions, states, integrations, and areas with multiple implementation options.
- **Tester:** finds boundary cases, exceptions, data, and evidence-collection methods.
- **User or domain expert:** confirms whether the process reflects actual work when needed.

Not every session needs a large crowd. You need people who understand the business and people who can evaluate feasibility and verifiability of criteria.

### 8.2. Suggested Process

1. **State the goal:** identify what the user needs to accomplish and why.
2. **Read current requirements:** mark ambiguous words, undefined conditions, and overloaded terms.
3. **Provide normal cases:** align on input data, actions, and expected results.
4. **Vary one condition at a time:** create invalid, boundary, alternate-state, and concurrency examples.
5. **Compare predictions:** each person states what the system should do; any disagreement is logged as a question needing a decision.
6. **Finalize rules:** authoritative owner confirms policy; team logs undecided assumptions.
7. **Write criteria:** convert outcomes into observable statements or Given–When–Then scenarios.
8. **Check testability:** identify test basis, data, oracle, environment, and evidence.
9. **Review traceability:** link requirements, rules, examples, and planned test cases.

### 8.3. Example Mapping

Example Mapping is a visual discussion technique commonly used to break down a user story into groups of information:

- **Story:** goal or story being clarified.
- **Rules:** business rules governing behavior.
- **Examples:** concrete situations illustrating each rule.
- **Questions:** unanswered questions or items needing authoritative decision.

Text-based record example:

```text
STORY
Eligible students enroll in a suitable course.

RULES
R1: Account must be active.
R2: Student must complete prerequisite courses.
R3: Course must be within open enrollment period.
R4: Do not exceed capacity and do not create duplicate enrollments.

EXAMPLES
E1: Eligible, seats available -> confirm enrollment.
E2: Missing prerequisite -> reject, do not deduct seat.
E3: Exact closing timestamp -> result per agreed boundary rule.
E4: Two people compete for last seat -> at most one confirmed.
E5: Resend same request -> do not create duplicate record.

QUESTIONS
Q1: Is there a waitlist when full?
Q2: Is the closing timestamp inclusive?
Q3: If multiple rejection reasons apply, display one or all?
```

This technique helps the team spot rules without examples and examples without explaining rules. Unresolved questions must have an owner and due time; never silently turn them into developer assumptions.

## 9. From Examples to Test Cases and Evidence

Once requirements are clarified, testers can convert examples into test cases. However, do not mechanically copy one example into one test case while skipping test design techniques.

The example "course has one seat left" suggests testing capacity boundary values. From the general rule, cases can be created:

| Remaining Seats Before Request | Behavior to Check | Point to Confirm |
| --- | --- | --- |
| Greater than 1 | Valid enrollment is confirmed. | Seat count decreases by exactly one. |
| Exactly 1 | Valid enrollment is confirmed. | After transaction, zero seats remain. |
| 0 | Request rejected per full-capacity policy. | No confirmed enrollment created. |
| Invalid value in data | System handles safely and detects inconsistency. | Does not silently accept bad data. |

Examples help identify partitions and boundaries; concrete test cases add preconditions, data, execution steps, and expected results. Testers can apply equivalence partitioning, boundary value analysis, decision tables, state transitions, or combinatorial testing depending on rule structure.

### 9.1. Simple Traceability Matrix

A traceability matrix shows which requirements have examples, test cases, and evidence. A minimal structure:

| Requirement ID | Rule | Example | Test Case | Evidence / Status |
| --- | --- | --- | --- | --- |
| REQ-ENR-01 | Only active accounts can enroll. | E1, E6 | TC-ENR-ACTIVE, TC-ENR-LOCKED | API response and record state |
| REQ-ENR-02 | Must meet prerequisites. | E1, E2 | TC-ENR-PREREQ-PASS, TC-ENR-PREREQ-FAIL | Academic data and response |
| REQ-ENR-03 | Must be within enrollment window. | E3 | TC-ENR-TIME-BOUNDARY | Processing timestamp and outcome |
| REQ-ENR-04 | Do not exceed capacity. | E4 | TC-ENR-CAPACITY, TC-ENR-CONCURRENT | Enrollment records and post-tx seats |
| REQ-ENR-05 | No duplicate enrollments. | E5 | TC-ENR-RETRY | Record count and retry response |

ID names in the table are illustrative examples. Projects should use consistent naming conventions and link to real requirement sources.

The matrix helps answer:

- Which important requirements lack examples or test cases?
- Which examples are not yet explained by agreed rules?
- Which test cases no longer link to active requirements?
- Which evidence was collected on which version and environment?
- Which risks remain due to missing data, environment, or verification methods?

Do not merely count test cases. A high-risk requirement may need many examples and test types; a simple requirement may need few test cases. Coverage must reflect risk level and verification scope, not document count.

### 9.2. Determining the Test Oracle

Examples only have testing value when expected results have a sound basis. A test oracle can be:

- Business rules confirmed by an authoritative owner.
- Approved acceptance criteria or API contracts.
- Independent calculations or validated reference data.
- Defined data states and invariants.
- Metrics and thresholds in quality requirements.
- User or expert evaluation under an agreed methodology.

Do not derive expected results simply by observing the software under test. If the same buggy logic generates reference data and calculates actual outcomes, testing may fail to uncover the bug.

## 10. Recording Assumptions, Questions, and Decisions

During clarification, not every question can be answered immediately. Teams need to distinguish three kinds of information:

- **Confirmed decisions:** policies or behaviors agreed upon by authoritative owners.
- **Temporary assumptions:** things the team temporarily uses to proceed, not yet confirmed.
- **Open questions:** issues needing answers before a milestone or before testing can conclude.

Decision log example:

| ID | Issue | Status | Confirmer / Owner | Impact If Unresolved |
| --- | --- | --- | --- | --- |
| DEC-01 | Does the enrollment window include the closing timestamp? | Confirmed: exclusive | Product Owner | Time boundary tests |
| ASSUMP-02 | Temporarily assume no waitlist exists. | Unconfirmed | Business rep | Full-capacity flow might change |
| Q-03 | When multiple conditions fail, show one or multiple reasons? | Open question | Product Owner | Message criteria and tests |

When logging decisions, store confirmation date, requirement version, rationale, and affected artifacts. A changed decision must trigger review of related examples, criteria, test cases, data, and automation.

Do not turn an assumption into fact merely because it appears across multiple documents. Until confirmed, keep the "unconfirmed" label so readers know the limits of conclusions.

## 11. Handling Contradictory Examples and Requirement Changes

Two examples may yield different results for seemingly similar situations. Do not pick one example intuitively. Instead:

1. Compare preconditions and data to spot differences.
2. Check whether they apply two different rules or two requirement versions.
3. Identify the authoritative requirement source and responsible decision-maker.
4. Record the chosen rule, which examples need revision, and rationale.
5. Update acceptance criteria, test cases, and the traceability matrix.
6. Assess impact on data, APIs, integrations, documentation, and automated suites.

For example: one document says the enrollment closing timestamp is accepted, while another example rejects at that exact timestamp. This is a boundary-rule conflict and should not be solved by letting each team pick its own. The business owner must confirm one policy, and all documents and tests must reflect it.

When requirements change, old examples can become wrong or incomplete. Manage them as part of the test basis: version or link to requirements, review examples on policy changes, and remove or clearly mark obsolete cases. Do not delete decision history if needed to understand why behavior changed.

## 12. Common Mistakes When Using Examples

- **Providing only success examples:** happy path is understood, while rejection conditions, exceptions, and boundaries are missed.
- **Examples lacking concrete data:** "an eligible student" still hides what eligible means.
- **Omitting preconditions:** readers do not know initial states, causing different execution results.
- **Omitting observable outcomes:** describing actions without stating data states or expected responses.
- **Confusing examples with the full specification:** a few illustrative scenarios do not cover every case of a rule.
- **Letting examples dictate policy:** an unauthorized example writer may inadvertently impose an unapproved rule.
- **Using Given–When–Then to mask ambiguity:** neat formatting does not clarify undefined terms.
- **Skipping timing and concurrency:** situations near boundaries or happening simultaneously are often missed.
- **Not updating after changes:** criteria and test cases keep testing an outdated policy.
- **Not linking to evidence:** the team has examples but doesn't know which version, data, and environment were tested.

## 13. Practice Exercise

A team receives a requirement: "Students can cancel enrollment before the course starts and receive an appropriate refund." Clarify the requirement using examples.

Before writing criteria, identify the questions:

1. Which enrollment statuses are permitted to cancel?
2. Which clock and time zone determine "before the course starts"?
3. Is cancelling at the exact start time accepted?
4. Does the refund amount depend on cancellation timing, course type, or payment status?
5. If payment is pending or partially refunded, how is it handled?
6. If the refund request to the payment gateway fails, what happens to enrollment status?
7. If the user submits cancellation requests multiple times, are multiple refund transactions created?

An initial set of examples could include:

| Scenario | Data to Specify | Outcomes to Align |
| --- | --- | --- |
| Cancel well before start time | Cancellation time, course type, amount paid | Allowed to cancel, and what is the refund percentage? |
| Cancel right near start time | Timestamp right before boundary | Does refund policy change by milestone? |
| Cancel at exact start time | Timestamp and time zone | Accepted or rejected? |
| Cancel after course starts | Course status | Allowed to cancel, defer, or another workflow? |
| Payment incomplete | Transaction status | Does a refund need to be created? |
| Payment gateway error | Error code and transaction status | Does enrollment become cancelled? Retry refund? |
| Duplicate cancel requests | Same request ID or same enrollment | Prevent double refund? |

Given–When–Then example for a case needing business confirmation:

```gherkin
Scenario: Resending cancellation request does not refund twice
  Given the enrollment is already cancelled and the refund transaction is recorded
  When the student resends the same cancellation request
  Then the system returns the existing cancellation result
    And creates no additional refund transaction
    And total refunded amount does not exceed the eligible refund amount
```

The point of the exercise is not guessing refund percentages. Learners must recognize this as a business policy needing confirmation, list situations needing examples, and state which outcomes must be verified.

## 14. Checklist Before Finalizing Requirements

Before moving requirements to development and testing, check:

- [ ] Goal, actors, and scope of the requirement are clear.
- [ ] Key terms are defined or linked to a glossary source.
- [ ] Business rules have specific conditions and outcomes.
- [ ] Examples cover normal, failure, boundary, state, and high-risk scenarios.
- [ ] Each example has context, preconditions, action, data, and expected outcome.
- [ ] Timing, time zones, concurrency, retries, and access rights are considered where relevant.
- [ ] Acceptance criteria are observable, verifiable, and non-contradictory.
- [ ] Authoritative owners confirmed policies; assumptions and open questions are labeled.
- [ ] Test oracles and evidence collection methods are identified.
- [ ] Requirements, rules, examples, test cases, and results have traceability links.
- [ ] Requirement changes have a way to update related examples and tests.

## Conclusion

Concrete examples are tools for turning implicit understanding into situations stakeholders can examine together. A valuable example states context, conditions, data, actions, and observable outcomes; the example set must cover normal, invalid, boundary, and high-risk scenarios. From confirmed examples, teams can write acceptance criteria, design test cases, and build a traceability matrix. By clearly recording decisions, assumptions, and open questions, teams reduce the risk of each role interpreting requirements differently and gain test evidence tied to real needs.
