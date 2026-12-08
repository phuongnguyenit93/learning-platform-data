# Development Lifecycle: Integrating Risk Analysis and Acceptance Criteria into Requirements Refinement

## 1. Why Integrate Risk Analysis and Acceptance Criteria into the Requirements Stage?

Many hard-to-fix defects start with an unclear requirement. Descriptions like "the system must process payments fast," "users can manage appointments," or "data must be secure" do not state what behavior is expected, what cases must be rejected, what level of latency is acceptable, or what evidence proves the requirement has been met. If development team members interpret these statements in different ways, the product may be built accurately according to each person's understanding yet still fail to address the actual need.

In **VALIDATION_TESTING_STRATEGY**, requirements refinement is the starting point for determining what needs validation. Risk analysis indicates which deviations have severe consequences and need priority. Acceptance criteria turn business expectations into observable, testable, and evaluable conditions. When these two activities happen early, the team can:

- Detect ambiguous requirements, missing error cases, or contradictions before designing and writing code.
- Focus discussions on scenarios with major impact on users, data, and business operations.
- Identify the data, states, dependencies, and environmental conditions needed for testing.
- Design test oracles and evidence from the outset instead of trying to infer expected results after the product is finished.
- Estimate effort based on real risk and complexity.
- Establish traceability links from user goals to requirements, risks, acceptance criteria, and tests.

Risk analysis and acceptance criteria are not one-time formalities performed only at project kickoff. They must be revisited whenever requirements, architecture, dependencies, data, or usage patterns change.

## 2. Understanding Goals Before Writing Criteria

### 2.1. Starting from the User's Problem

A good requirement describes the problem or desired outcome, the relevant users, and the usage context. Before writing acceptance criteria, the team needs to clarify:

1. Who encounters this problem or needs to perform this task?
2. What outcome is that person trying to achieve?
3. Under what circumstances do they perform the action?
4. What counts as a successful outcome?
5. If the system cannot complete the action, what does the user need to know or do next?
6. Are there rules, policies, obligations, or constraints limiting the solution?

Distinguish the underlying need from a proposed solution. For example, "need a resend payment button" is an assumed solution; the real need might be "the user needs to know what state the transaction is in after the connection drops." Clarifying the need helps the team consider alternative solutions and exception states before committing to a single design.

### 2.2. Describing Journeys and States

For each business capability, identify the starting point, main steps, input data, results, and end states. For multi-step workflows, clarify intermediate states and state transition conditions.

Example of a booking requirement:

- An authenticated user selects a service and time slot.
- The system checks whether the time slot is still available at confirmation time.
- The system creates the appointment in a pending-payment or confirmed state depending on business rules.
- Payment results may arrive immediately or via an asynchronous callback.
- The user receives the final status and can review the booked appointment.

If the requirement only says "user books an appointment successfully," the team does not yet know what happens when two people choose the same slot, payment times out, a callback is delivered twice, or a notification fails to send. Those situations must be clarified because they directly affect design and testing.

### 2.3. Defining Scope and Assumptions

A requirement must clearly state which parts belong to the product, which parts depend on external systems, and which conditions are being assumed. For example, the team may be responsible for handling payment callbacks without controlling the provider's response time.

For each assumption, record:

- The content of the assumption and why it is used.
- The person or group validating the assumption.
- The consequences if the assumption is incorrect.
- How to verify it or when to revisit it.

Unverified assumptions can become hidden risks. Never turn an assumption into an acceptance criterion without identifying a validation source.

## 3. Performing Risk Analysis During Requirements Refinement

### 3.1. Identifying Risks from Behavior and Consequences

Risk analysis starts with the question: what could go wrong in this journey, and if it happens, what are the consequences? Consider the following scenario categories:

- **Business logic:** miscalculating prices, applying wrong policies, invalid state transitions, or skipping mandatory conditions.
- **Data:** data loss, duplicate writes, corruption, inconsistency, or inability to recover.
- **Permissions and security:** users viewing or modifying unauthorized data, leaking secrets, or bypassing access controls.
- **Integration:** API or event contract changes, dependency timeouts, duplicate callbacks, or out-of-order events.
- **Performance and load:** response times exceeding thresholds, resource exhaustion, or degradation under concurrent users.
- **Resilience:** service outages, retries causing side effects, or inability to resume after errors.
- **Experience and accessibility:** users not understanding status, being unable to complete the journey, or being unable to use assistive devices/technologies.
- **Compliance and privacy:** processing data beyond intended purpose, retention period violations, or failing applicable legal requirements.

Not every category applies to every feature. Use product context, data, and users to select well-founded risks.

### 3.2. Describing Risks with a Clear Structure

A useful risk record should include:

| Component | Question to Answer |
| --- | --- |
| Condition or cause | Under what circumstances can the deviation occur? |
| Event or failure | What could the system do wrong or fail to do? |
| Consequence | How are users, data, finances, or operations affected? |
| Existing controls | What rules, validations, checks, or recovery mechanisms currently reduce the risk? |
| Gap | What has not yet been confirmed or controlled? |
| Owner | Who is responsible for deciding on and handling the risk? |

Example:

> When two users confirm the same time slot almost simultaneously, the system may create two appointments for the same resource. This causes customers to arrive at overlapping times and disrupts operations. Uniqueness must be enforced at the final write operation, not only when displaying the available slots list.

This description identifies the condition, deviation, consequence, and suggested control. It also helps QA design appropriate concurrency scenarios and oracles.

### 3.3. Ranking Risks to Prioritize Discussion

Teams can use qualitative or quantitative scales. A simple model uses three factors:

- **Impact:** severity if the defect occurs.
- **Likelihood:** frequency or probability of triggering the defect condition.
- **Detectability:** difficulty of noticing the defect before it causes consequences; a higher score indicates harder detection.

A reference priority score can be calculated as:

\[
R = I \times L \times D
\]

With each factor scored from 1 to 5, R ranges from 1 to 125. Scales and thresholds must be agreed upon by the team; this is a discussion aid, not a statistical probability or universal standard.

| Reference Priority Level | Meaning | Handling at Requirements Stage |
| --- | --- | --- |
| Low | Minor impact, easy to detect and recover | Clarify basic behavior and keep baseline checks |
| Medium | Significant impact under certain conditions | Add boundary cases, common error cases, and observability criteria |
| High | Potentially major impact on users, data, or business | Require specific criteria, multi-boundary tests, and independent verification when needed |
| Very High | Severe consequences or hard to detect, possibly tied to mandatory requirements | Prioritize clarification before implementation; define controls, risk accepter, and release conditions |

Do not let a composite score obscure an especially severe impact. Risks related to safety, privacy, financial transactions, or legal obligations may require mandatory treatment even if likelihood is rated low.

### 3.4. Asking Risk-Driven Questions

In requirements refinement workshops, use specific questions instead of asking generally "are there any error cases?":

- If a user sends the same request twice, what must the outcome be?
- If a dependent service does not respond, what status is displayed?
- If input data is missing, malformed, or exceeds limits, how does the system respond?
- If two users operate concurrently on the same resource, what is the precedence rule?
- If an event arrives late or is delivered multiple times, what invariants must the system preserve?
- Who is permitted to view, create, modify, or cancel data?
- Can the user recover an action after losing network connectivity?
- Are there limits on time, load, capacity, or accuracy that must be met?
- What evidence shows the final outcome has been recorded?

These questions turn risks into verifiable business decisions.

## 4. Writing Testable Acceptance Criteria

### 4.1. Characteristics of Good Acceptance Criteria

Acceptance criteria describe the conditions under which a requirement is considered to meet its goal. Good criteria should be:

- **Specific:** clearly state roles, conditions, actions, and outcomes.
- **Observable:** outcomes can be verified via UI, API, business state, or appropriate evidence.
- **Testable:** input data and conditions exist to reproduce them.
- **Consistent:** aligned with business rules and related criteria.
- **Clearly bounded:** define thresholds, timeouts, scope, or exception conditions if needed.
- **Outcome-focused:** describe what the product must do, avoiding imposing implementation details unnecessarily.

Avoid undefined words like "fast," "easy," "secure," "stable," or "reasonable" unless explained with evaluable conditions or thresholds.

### 4.2. Given–When–Then Structure

A common writing style is Given–When–Then:

- **Given:** initial context or state.
- **When:** triggering action or event.
- **Then:** observable outcome.

Example:

~~~gherkin
Feature: Appointment booking

  Scenario: User books an available time slot
    Given the user is logged in
      And the selected time slot is available
    When the user confirms the booking
    Then the system creates an appointment for that user
      And the appointment has a unique reference code
      And the time slot is no longer available for duplicate booking requests
~~~

Given–When–Then helps stakeholders discuss the same scenario. It does not mandate automation with a specific BDD framework. Its primary value is clarifying conditions, actions, and outcomes.

### 4.3. Adding Negative and Boundary Cases

Criteria describing only the happy path often leave many gaps. For each important behavior, consider:

- Invalid input or missing required fields.
- Unauthenticated user or insufficient permissions.
- Non-existent, deleted, or no longer available resources.
- Current state not permitting the action.
- Minimums, maximums, expiration times, and boundary values.
- Duplicate requests, concurrent operations, timeouts, and retries.
- External dependencies returning errors, delayed responses, or invalid data.
- Interrupted actions mid-flow and how to resume or recover.

You do not need a separate scenario for every data combination. Select representative cases based on risk, business rules, and test design techniques.

### 4.4. Non-Functional Criteria Must Have Measurable Conditions

Some requirements cannot be described solely as true/false states. They need specific measurable conditions:

| Vague Requirement | Testable Clarification |
| --- | --- |
| The page must load fast | Specify page type, device/network, data volume, concurrent load, and target response time percentile |
| The system must be stable | Specify observation window, maximum error rate, availability level, and behavior when dependencies fail |
| Data must be secure | Specify roles, permissions, sensitive data, permitted operations, and controls to demonstrate |
| Must recover on failure | Specify failure types, data to preserve, recovery time, and post-recovery state |
| Interface must be easy to use | Specify user group, tasks, completion conditions, and experience evaluation method |

Specific thresholds must come from product goals, usage data, service agreements, or mandatory requirements. Do not pick arbitrary numbers and treat them as product commitments.

## 5. Linking Risks to Acceptance Criteria and Tests

A risk is only genuinely addressed when it has a control decision and corresponding evidence. Connect elements along the chain:

**User goal → requirement → risk → acceptance criterion → test oracle → test scenario → evidence → decision.**

~~~mermaid
flowchart TD
    GOAL["User goal"] --> REQ["Clarified requirement"]
    REQ --> RISK["Risk scenario"]
    RISK --> CTRL["Required rule / control"]
    CTRL --> AC["Acceptance criteria"]
    AC --> ORACLE["Test oracle and data"]
    ORACLE --> TEST["Test scenario"]
    TEST --> EVIDENCE["Results and evidence"]
    EVIDENCE --> DECISION["Pass / fail evaluation<br/>and remaining risk"]
    DECISION -->|"Gaps discovered"| REQ
~~~

### 5.1. Sample Traceability Matrix

| Goal / Requirement | Risk | Acceptance Criteria | Tests and Evidence |
| --- | --- | --- | --- |
| User books an available slot | Two concurrent requests create duplicate bookings | At any time only one booking is confirmed per resource and the slot disallows double booking | Concurrency test; verify API responses and final state |
| Transaction is recorded accurately | Duplicate payment callback creates duplicate transaction | One transaction ID updates business state only once per contract | Send duplicate callbacks; check idempotency and reconciliation |
| User sees only their own data | Unauthorized access to another user's data | Unauthorized users cannot receive data or act on another user's resources | Role-based negative tests; verify responses and access logs |
| User receives timely status | Delayed event prolongs pending state | Status updates within the agreed deadline or displays pending state with clear guidance | Asynchronous test; measure timing and verify final state |

This matrix helps identify rows lacking criteria or tests. It also supports impact analysis when a requirement changes: the team can determine which risks, scenarios, and evidence must be re-evaluated.

### 5.2. Defining Oracles Before Execution

An oracle is the basis for concluding whether an actual result is correct. An oracle can be:

- Expected values or states.
- Business rules or decision tables.
- Data invariants, such as unique transaction IDs.
- API/event contracts and error codes.
- Timing conditions or performance limits.
- Evidence from an independent system, such as reconciliation results.

If an oracle cannot be determined, the requirement is not yet clear enough to produce reliable pass/fail results. Consult the product owner or domain expert before inferring outcomes on your own.

## 6. Organizing Requirements Refinement Workshops

### 6.1. Participants

An effective refinement session should include enough perspectives to align on behavior and validation methods:

| Role | Contribution |
| --- | --- |
| Product owner / domain expert | Goals, policies, rules, and risk tolerance |
| User representative | Usage context, obstacles, and expected outcomes |
| Business analyst | Clarifying scope, flows, terminology, and open questions |
| Architect / developer | Technical feasibility, dependencies, data, and architectural impact |
| QA / test engineer | Error cases, oracles, data, and testability |
| Security / operations when appropriate | Access risks, data risks, observability, and recovery |

Not every role is required in every meeting. Invite those who can resolve open questions or accept related risks.

### 6.2. Suggested Agenda

1. State the user problem and desired business outcome.
2. Confirm terminology, actors, scope, and assumptions.
3. Walk through the main flow and key states.
4. List failure scenarios, boundary cases, and consequences.
5. Rank risks and identify items needing decisions.
6. Write or refine acceptance criteria.
7. Identify required oracles, data, dependencies, and environments.
8. Record open questions, owners, and due dates.

### 6.3. Outputs to Capture

After the refinement session, the team should have:

- Agreed requirements and defined terminology.
- Business flows along with key states.
- Risk list, priority levels, and owners.
- Acceptance criteria for success behavior, failures, and key boundary cases.
- Assumptions, dependencies, and scope limits.
- Unresolved questions, owners, and deadlines.
- Traceability links to test scenarios or work items to be created.

A meeting ending without owners for critical open questions still leaves risk behind. Clearly record what conditions are blocking design or testing and how to proceed.

## 7. Complete Example: Clarifying a Booking and Payment Requirement

### 7.1. Initial Requirement

> Users can book appointments and pay online. The system must process fast and not produce errors.

This description does not specify when the slot is held, when the appointment is confirmed, how undetermined payment states are handled, what "fast" means, or what "not produce errors" means.

### 7.2. Clarification Questions

- Is the time slot held before payment or only after successful payment?
- If two people select the same slot, what is the decision rule?
- Does payment have a pending state? Who confirms the final state?
- If the user closes the browser or loses network after submitting a request, how can they look up the transaction?
- Can callbacks be delivered multiple times or arrive late?
- When payment fails, when is the slot released?
- Under what conditions may the user cancel or reschedule?
- On what basis are response time milestones and status update deadlines determined?

### 7.3. Risks and Acceptance Criteria

| Risk | Priority | Proposed Acceptance Criteria Requiring Business Confirmation |
| --- | --- | --- |
| Two people get confirmed for the same slot | High | A time slot cannot be confirmed for two overlapping bookings per resource rules |
| Duplicate callbacks record payment twice | High | Duplicate callbacks for the same transaction cause no second business side effect |
| Timeout is mistaken for payment failure | High | Undetermined states are held and reconciled per process; final failure is not recorded without basis |
| Appointment is paid but not updated | High | System updates within agreed deadline or shows pending status with support guidance |
| User does not know appointment was created | Medium | After the operation, user receives a reference code and can look up status |

Priority levels in the table are examples. The product owner and risk owner must confirm actual levels and time thresholds before finalizing specifications.

### 7.4. Given–When–Then Criteria Example

~~~gherkin
Feature: Payment for appointment

  Scenario: Successful callback is delivered twice
    Given an appointment is awaiting payment confirmation
      And the transaction has a unique reference code
    When the system receives the same success callback twice
    Then the appointment transitions to paid status only once
      And the transaction is not recorded in duplicate
      And both processing attempts can be traced via correlation ID

  Scenario: Provider has not returned a final result
    Given the user has submitted a payment request
      And the provider has not confirmed success or failure
    When the synchronous response wait timeout expires
    Then the system keeps an undetermined status according to rules
      And the user can look up status or receives next-step guidance
      And the system does not automatically create a second payment transaction
~~~

### 7.5. Test Scenarios and Evidence

- Component tests verifying state transition rules and duplicate callback handling.
- Integration tests verifying transactions, idempotency, and data states.
- Contract tests verifying callback schemas and response codes.
- System tests verifying the journey from slot selection to appointment lookup.
- Asynchronous tests verifying delayed callbacks, retries, and reconciliation.
- Performance tests verifying response thresholds under agreed representative load.

Evidence must be tied to product version, data, environment, transaction ID, and correlation ID. A successful HTTP response alone is not enough to prove the entire appointment and payment are in the correct state.

## 8. Managing Changes to Requirements and Acceptance Criteria

Requirements often change as the team learns more about users, discovers technical constraints, or receives operational feedback. Each change can alter risks and test suites.

When a requirement changes:

1. Record the version and reason for change.
2. Identify affected journeys, components, and dependencies.
3. Re-score risks if impact, likelihood, or detectability has changed.
4. Update acceptance criteria and oracles.
5. Evaluate which scenarios, data, and evidence must be re-run.
6. Notify relevant owners and record the decision.

Do not alter acceptance criteria merely to make a failing test pass. If business expectations change, require confirmation from an authorized person, a rationale, and an assessment of user or contract impact.

### 8.1. Managing Open Questions

A requirement may not yet be fully clarified. Classify questions:

- **Blocking design:** architecture or contracts cannot be chosen until answered.
- **Blocking testing:** oracles, data, or expected outcomes cannot be determined.
- **Conditional assumption accepted:** work can proceed with a documented assumption, owner, and verification deadline.
- **Does not affect current scope:** can be placed in the backlog with rationale and review timing.

Each question needs an owner, a due date for the answer, and the impact if delayed. This prevents the team from treating an unclear requirement as ready simply because it is in the plan.

## 9. Defining Requirement Readiness

Before moving a requirement to design or development, the team can use a readiness checklist:

- [ ] User problem and desired outcome are clear.
- [ ] Actors, scope, and terminology are agreed upon.
- [ ] Main flow, states, and business rules are described.
- [ ] Error scenarios and significant risks have been reviewed.
- [ ] Acceptance criteria are specific, observable, and testable.
- [ ] Non-functional requirements have measurable conditions or threshold sources.
- [ ] Required oracles and data are identified or have a creation plan.
- [ ] Dependencies, assumptions, and constraints are recorded.
- [ ] Blocking questions have owners and resolution deadlines.
- [ ] Requirements are traceable to risks and test plans.

If an essential condition is missing, the team must decide explicitly whether to proceed with controlled assumptions or clarify first. Do not use a generic "ready" label to hide unanswered points.

## 10. Risk Analysis and Acceptance Criteria Capture Template

The following template can be used during refinement or workshops:

~~~text
Requirement ID / Name:
User Goal:
Actors and Context:
Main Flow:
States and Business Rules:
Scope / Dependencies:

Risk Scenario:
Condition or Cause:
Possible Deviation:
Consequence:
Impact / Likelihood / Detectability:
Existing Controls:
Risk Owner:

Acceptance Criteria:
Given:
When:
Then:
Error / Boundary Cases:
Oracle and Data:
Evidence to Collect:

Assumptions:
Open Questions:
Owner and Deadline:
Linked Test Scenarios:
Version / Change History:
~~~

This template should be short enough for daily work while still capturing key decisions. Link to detailed documents rather than duplicating the same content in multiple places.

## 11. End-of-Refinement Checklist

- [ ] The team understands the user's problem instead of merely recording a proposed solution.
- [ ] Journeys, states, data, and system boundaries are clarified.
- [ ] Risks are described with specific conditions, deviations, and consequences.
- [ ] Significant risks have priorities and owners.
- [ ] Acceptance criteria include happy paths, failure paths, and meaningful boundaries.
- [ ] Criteria are observable and have appropriate oracles.
- [ ] Non-functional requirements have agreed thresholds or measurement methods.
- [ ] Assumptions and open questions have owners and deadlines.
- [ ] Test scenarios and evidence trace back to requirements.
- [ ] Requirement changes have a way to re-evaluate risks and test scope.

Integrating risk analysis and acceptance criteria into the requirements refinement stage helps the team align early on what matters, what could go wrong, and what evidence is needed for confirmation. When these decisions are documented and maintained across the development lifecycle, testing becomes part of defining the product, supporting early issue detection and evidence-based release decisions.
