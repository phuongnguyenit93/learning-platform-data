# Linking Business Examples to Observable Behavior

In the `VALIDATION_TESTING_STRATEGY` module, product acceptance must be based on evidence showing that the product properly solves the business work. A requirement such as "customers can book appointments" or "staff can issue refunds" is usually not enough to determine exactly what the system must do in each situation. Concrete examples from actual operations help parties understand the same rules, recognize exceptions, and turn expectations into testable behavior.

A **business example** describes a meaningful situation in the work of users or the organization. **Observable behavior** is an outcome that users, related systems, or testers can perceive and verify when that situation occurs. Linking these two elements helps the team avoid speculative testing or merely confirming a UI action without knowing whether the business outcome was achieved.

This lesson presents how to collect business examples, uncover the rules behind them, turn them into scenarios with clear conditions and outcomes, select suitable observable evidence, and maintain linkage among examples, acceptance criteria, and tests. The goal is for every product acceptance conclusion to be explainable through a real-world situation and concrete evidence.

## 1. Why Must Business Examples Be Linked to Observable Behavior?

### 1.1. General Requirements Often Hide Multiple Interpretations

A short requirement statement can be interpreted differently by users, business experts, developers, and testers.

Example: "Customers can cancel appointments."

This statement does not tell us:

- How far in advance of the appointment can the customer cancel?
- Is cancellation allowed once staff have started serving?
- When canceled, does the slot reopen immediately?
- Does a notification need to be sent to staff or the customer?
- If the appointment was prepaid, is the money refunded automatically or does it need separate handling?
- How are two simultaneous cancellation requests resolved?

If each person fills in the gaps based on experience, the product may be implemented one way and tested another. A concrete example clarifies conditions and consequences: "A customer cancels an appointment 24 hours before the scheduled time; the appointment moves to canceled status, the slot reopens, and the customer receives cancellation confirmation."

A concrete situation does not automatically become a complete specification, but it provides a starting point for asking the right questions and agreeing on behavior.

### 1.2. From Examples to Acceptance Evidence

Basic linkage chain:

~~~text
Business Goal
    -> Real-World Example
        -> Business Rule
            -> Expected Behavior
                -> Observable Evidence
                    -> Acceptance Conclusion
~~~

Example:

- Goal: customers can cancel appointments when policy permits.
- Example: a customer cancels 24 hours before the appointment time.
- Rule: only appointments that have not started and are within the allowed cancellation window can be canceled online.
- Expected behavior: appointment moves to canceled status; slot is released; notification is sent.
- Evidence: appointment status, available slot count, and notification dispatch record.
- Conclusion: the scenario meets policy if all required outcomes are confirmed.

If the team only observes that the Cancel button disappears, they do not yet have evidence that the appointment was properly canceled, the slot released, or the notification sent.

### 1.3. Business Examples Are Not Just Sample Data

A valuable business example usually describes context, actors, conditions, actions, and consequences. For instance, "an order worth 500,000" is just data. "A customer paid 500,000, then canceled one item worth 100,000 before delivery; the system must refund the exact eligible amount and update the order total" is a situation that can be used to discover rules and design tests.

Sample data becomes a useful example only when it illustrates a business rule or decision.

## 2. Collecting Examples from Real Work

### 2.1. Start from the Actor's Goal

Identify who performs the work and what outcome they want to achieve. An actor may be a customer, operations staff, administrator, partner, or another system.

For each actor, ask:

- Under what circumstances do they start the work?
- What information or permissions do they need?
- What actions do they take?
- What result do they expect to receive?
- Who or what system continues processing afterward?
- What makes the work considered complete?

Example with a refund workflow:

| Actor | Goal | Example to Look For |
|---|---|---|
| Customer | Receive eligible refund amount | Cancel a paid order and request a refund |
| Support staff | Resolve valid requests | Check reason, order status, and handling permission |
| Finance department | Reconcile refunded amounts | Compare original transaction, refund transaction, and reports |
| Payment gateway | Process refund request | Accept, decline, or respond slowly |

### 2.2. Find Examples from Multiple Sources

Do not rely solely on requirements documents. Real-world examples can come from:

- Interviews with users or operations staff.
- Observation of actual workflows.
- Support tickets and handled complaints.
- Incident reports and exception situations.
- Regulations, policies, and contracts.
- Authorized business records or operational reports.
- Workshops among Product Owner, business experts, developers, and testers.

When using real data or situations, protect personal and confidential information. Replace identifiers, amounts, or dates with synthetic data if replacement does not lose the meaning of the rule being illustrated.

### 2.3. Ask About Normal and Abnormal Cases

Users usually describe the happy path first. Testers need to ask further about other cases:

- Which cases occur frequently?
- Are there exceptions requiring staff intervention?
- What happens when data is missing or wrong?
- Are there cases where policy changes by role, time, or customer type?
- When two people act simultaneously, what outcome is considered valid?
- Have any incidents occurred that the current process does not handle well?

For instance, when exploring appointment booking, besides successful booking, ask about full slots, late customers, last-minute cancellations, staff rescheduling, discontinued services, and two customers picking the last slot at the same time.

### 2.4. Record Examples in a Consistent Structure

A simple template:

| Field | Content to Record |
|---|---|
| Example ID | Unique identifier for traceability |
| Actor | Who performs or is affected |
| Goal | Work to be completed |
| Context | Initial state and conditions |
| Action | What the actor or system executes |
| Expected Outcome | What must happen in the business |
| Exceptions | Conditions that could alter the outcome |
| Source | Person, document, or data confirming it |
| Open Questions | Unclear or unagreed rules |

Example:

| Field | Booking Example |
|---|---|
| Example ID | EX-BOOK-01 |
| Actor | Logged-in customer |
| Goal | Book an available time slot |
| Context | Time slot has one available spot |
| Action | Customer confirms booking |
| Expected Outcome | One appointment is created, spot count decreases by one, and customer receives confirmation |
| Exceptions | Another customer may book at the same time |
| Source | Booking process and confirmation from business owner |
| Open Questions | How long is a spot held before payment? |

This example helps the team spot questions about concurrent booking and spot holding before turning it into formal criteria.

## 3. Finding the Business Rules Behind Examples

### 3.1. Do Not Infer a Rule from a Single Example

An example shows how a specific case is handled. It does not always reveal the boundaries of the rule.

Example: a customer cancels 24 hours ahead and receives a refund. One cannot yet conclude that every appointment canceled 24 hours ahead gets a full refund. There may be non-refundable service types, non-refundable deposits, or different conditions by booking channel.

Look for contrasting examples:

- Case right before the time threshold.
- Case right at the threshold.
- Case right after the threshold.
- Case with different payment amounts.
- Case executed by staff.
- Case where the appointment has already started or finished.

Contrasting examples help define the boundaries and exceptions of the rule.

### 3.2. Distinguish Event, Rule, and Decision

When discussing a situation, separate three layers:

- **Event:** what happened or the actual condition.
- **Rule:** the policy or condition governing how to handle it.
- **Decision:** the outcome the system must produce in that situation.

Example:

| Layer | Content |
|---|---|
| Event | Customer submits cancellation request 10 hours before appointment time |
| Rule | Online cancellation is only permitted at least 12 hours before appointment time |
| Decision | Online cancellation request is rejected |
| Expected Behavior | Appointment remains confirmed; customer receives rejection reason and instructions to contact support if policy provides |

Separating them this way avoids confusing current software behavior with approved business rules.

### 3.3. Use Examples to Find Conditions and Exceptions

A rule may depend on multiple factors:

- Role or customer group.
- Time and time zone.
- Current state.
- Transaction value or quantity limits.
- Region, service type, or payment method.
- Data ownership.
- Results from external systems.

Use a decision table when multiple conditions combine:

| Condition | Case A | Case B | Case C |
|---|---|---|---|
| At least 12 hours remaining | Yes | Yes | No |
| Appointment already started | No | No | No |
| Role is booking owner | Yes | No | Yes |
| Online cancellation allowed | Yes | No | No |
| Outcome | Allow cancellation | Reject due to lack of permission | Reject due to past deadline |

The table above illustrates splitting conditions. Actual rules must be confirmed by the business owner, especially when there is precedence or exceptions among conditions.

### 3.4. Clarify Rules When Examples Conflict

If two people give examples with different outcomes, do not rush to pick one example as the standard. It may be that:

- The two examples belong to two different policy versions.
- Roles or customer types differ.
- One example is an approved exception.
- Actual workflow differs from documentation.
- The current system has a bug and does not reflect the desired rule.

Record the source, timing, and context of each example. Ask the authorized person to confirm the active rule. If agreement cannot yet be reached, mark the question as open and do not turn an individual interpretation into an acceptance criterion.

## 4. Turning Examples into Observable Behavior

### 4.1. What Is Observable Behavior?

Observable behavior is a change or response perceptible from outside the system or via an authorized evidence source. It may include:

- Feedback displayed to users.
- API status codes and payloads.
- Business object states.
- Data created, updated, or left unchanged.
- Events emitted or consumed.
- Notifications sent.
- Reports or reconciliation results.
- Access granted or denied.
- Completion times or measured limits.

Not every behavior needs to be visible on the UI. For example, when a customer cancels an appointment, reopening the available slot may only be observable via appointment data or the slot management API. That is still an important business behavior.

### 4.2. Describe Outcomes via State and Impact

A description like "system processes successfully" is too general. Make it specific:

- Which object is created or changed?
- What are the before and after states?
- What data must be updated?
- What side effects must occur or must not occur?
- What feedback does the actor receive?
- Which related systems must receive events or information?
- Within what time limit must the outcome appear?

Examples:

| General Description | Observable Behavior |
|---|---|
| Appointment canceled successfully | Appointment transitions from CONFIRMED to CANCELLED; no longer counted toward active appointments |
| Release slot | Available slot count increments by exact one per rule |
| Send confirmation | One cancellation notification is recorded for the rightful recipient |
| Reject unauthorized user | API returns error per contract; appointment and related data remain unchanged |
| Refund | Refund transaction is recorded with exact amount and original transaction reference |

### 4.3. Identify Authoritative Observation Sources

Each outcome needs an appropriate verification source. Do not use a convenient indicator if it does not prove what needs checking.

| Behavior to Confirm | Appropriate Observation Source |
|---|---|
| User receives notification | UI or test receiving channel; notification delivery status |
| Order was created | API or order record with identifier |
| Payment was recorded | Transaction from payment system and reconciliation |
| Inventory changed | Authoritative inventory data or API |
| Access was denied | API response and confirmation that data was not returned |
| Event was processed | Event ID, consumer status, or result record |
| Report updated | Report or aggregated data per defined schedule |

Observation sources must be chosen based on architecture and environment permissions. When data is processed asynchronously, define valid intermediate states and wait timeouts before concluding failure.

### 4.4. Distinguish External Behavior from Implementation Details

Acceptance criteria should typically describe business outcomes, without locking into an internal implementation approach.

Example:

- Behavior: "Customer receives booking confirmation after appointment is created."
- Implementation detail: "Service A calls function B, writes table C, then sends a message to queue D."

Implementation details can be helpful for technical testing, but acceptance criteria should remain stable when architecture changes while business outcomes stay the same. If a technical detail is a mandatory requirement, such as recording an audit trail by regulation, clearly describe the reason and required evidence.

## 5. Writing Scenarios from Examples with Given–When–Then

Given–When–Then helps turn situations into readable scenarios with clear expected outcomes.

### 5.1. Basic Structure

- **Given:** context, initial state, and relevant data.
- **When:** triggering action or event.
- **Then:** observable behavior and expected outcome.

Example:

~~~gherkin
Feature: Cancel Appointment

  Scenario: Customer cancels appointment within allowed deadline
    Given the customer owns a confirmed appointment
      And current time is at least 12 hours before appointment time
    When the customer submits a cancellation request
    Then the appointment moves to CANCELLED status
      And the slot is reopened per policy
      And the customer receives cancellation confirmation
~~~

This scenario states conditions, action, and outcomes. To complete it, the team needs to confirm the 12-hour threshold, slot release rules, and notification channels against real rules.

### 5.2. Writing Rejection Scenarios

Example:

~~~gherkin
Scenario: Customer cancels appointment too close to start time
  Given the customer owns a confirmed appointment
    And current time is 10 hours before appointment time
  When the customer submits an online cancellation request
  Then the system rejects the request per policy
    And the appointment remains in CONFIRMED status
    And the customer receives instructions for next steps
~~~

Negative scenarios must also verify what does not happen. For example, the appointment must not change status and the slot must not be reopened when the request is rejected.

### 5.3. Keep Scenarios Focused on One Rule

A scenario with too many actions and outcomes can be hard to diagnose. Split when:

- Outcomes can fail independently.
- Conditions represent different rules.
- One scenario involves multiple roles or unrelated journeys.
- Initial data or state is too complex.

Multiple checks can remain in the same scenario when they are mandatory effects of the same business action, such as canceling an appointment simultaneously updating status and releasing the slot.

### 5.4. Using Examples Tables for Multiple Variations

When the same rule has multiple representative data sets, use an examples table to avoid repeating content:

~~~gherkin
Scenario Outline: Check appointment cancellation deadline
  Given the customer owns a confirmed appointment
    And <hours_before> hours remain before appointment time
  When the customer submits an online cancellation request
  Then the result is <decision>

Examples:
  | hours_before | decision |
  | 48           | ALLOWED  |
  | 12           | ALLOWED  |
  | 10           | REJECTED |
  | 1            | REJECTED |
~~~

This table is only accurate if policy includes the exact 12-hour mark. If the threshold is strictly greater than 12 hours, the result at the boundary must be changed. Boundary values must be confirmed rather than inferred from how examples are written.

## 6. Choosing Example Types to Cover Rules

A single happy-path example usually covers only part of the behavior. Choose example types aligned with risk.

### 6.1. Happy Path

Illustrates the user achieving their goal when all conditions are valid.

Example: the customer has permission, the slot has availability, data is valid, and booking is confirmed. Observable behaviors include appointment created, spot count updated, and confirmation sent.

### 6.2. Alternative Flow

Illustrates another valid way to achieve the same goal.

Example: customer pays by card or e-wallet; customer books through staff instead of self-booking on the app. The two flows may differ in steps but must achieve equivalent business outcomes per policy.

### 6.3. Rejection and Failure Flow

Illustrates when conditions are not met or the system cannot complete.

Example: slot is full, user lacks permission, payment method is declined, or dependency service times out. Feedback, data state, and recovery methods must be defined.

### 6.4. Boundary Values

Illustrates cases at the boundaries of rules:

- Exact cancellation deadline.
- Quantity equal to maximum limit.
- Amount equal to free-shipping/fee-free threshold.
- Time immediately before or after session expiration.
- Order with exactly one item or minimum quantity.

Boundary values help distinguish conditions like greater than, greater than or equal to, and less than or equal to. Clearly note units, time zones, and rounding rules if any.

### 6.5. Concurrency and Repetition

Illustrates when multiple actors or requests affect the same resource:

- Two customers booking the last spot simultaneously.
- Customer resending a request after receiving no response.
- Staff and customer updating an appointment simultaneously.
- Payment webhook sent multiple times.

Behaviors to observe include final record count, state, side effects, and cross-system consistency.

### 6.6. Recovery Flows

Illustrates how the system returns to a valid state after failure:

- Payment times out though the provider already processed it.
- Notification failed to send and needs retry.
- One update step fails after a previous step succeeded.
- Operator performs reconciliation or manual intervention.

These examples are especially important for asynchronous systems and multi-service integrations.

## 7. Comprehensive Example: Booking and Last-Spot Handling

Suppose a platform lets customers book service appointments. Each time slot has limited spots. Customers can self-book, cancel, or ask support staff for help.

### 7.1. Set of Business Examples

| ID | Situation | Rule to Clarify |
|---|---|---|
| EX-01 | Customer books a slot with many spots left | Booking succeeds when customer is eligible |
| EX-02 | Customer books the last spot | Does not exceed available spot count |
| EX-03 | Two customers book the last spot simultaneously | Only one request is confirmed |
| EX-04 | Customer cancels before deadline | Appointment cancels and spot is released |
| EX-05 | Customer cancels after deadline | Rejected or routed to support workflow |
| EX-06 | Staff cancels appointment on customer's behalf | Permissions and audit trail must be accurate |
| EX-07 | Notification service temporarily fails | Appointment still has clear status; notification handled per retry policy |

### 7.2. Turning Examples into Observable Behavior

| Example | Behavior to Observe | Evidence Source |
|---|---|---|
| EX-01 | One new appointment is created and spot count decreases by exactly one | Appointment record and slot data |
| EX-02 | Appointment is confirmed if last spot is still valid at processing time | Appointment status and spot count |
| EX-03 | No two appointments are confirmed for the same last spot | Appointment records and resource update history |
| EX-04 | Appointment moves to CANCELLED; slot reopens per policy | Appointment status and spot count |
| EX-05 | Appointment unchanged; customer receives rejection reason | Response and appointment record |
| EX-06 | Action is recorded under the right staff member; permissions and history saved | Audit trail and appointment status |
| EX-07 | Appointment is not recreated; notification is retried or failure logged for handling | Event ID, notification status, and appointment record |

### 7.3. Concurrency Scenario

An example needs clearer expression:

~~~gherkin
Scenario: Two customers book the last spot simultaneously
  Given the time slot has only one spot remaining
    And customer A and customer B are both eligible to book
  When both customers submit booking requests nearly simultaneously
  Then only one request is confirmed
    And available spot count is non-negative
    And the remaining request receives a full or conflict result per contract
~~~

Do not only check the responses of the two requests. Check the final state in authoritative data to ensure no two confirmed appointments occupy the same spot.

### 7.4. Consolidated Acceptance Criteria

From the examples, the team may agree on several criteria:

- A time slot cannot have confirmed appointments exceeding capacity.
- A booking request succeeds only when the customer is eligible and a spot remains at confirmation time.
- Cancellations occur only according to defined state, deadline, and permissions.
- Every significant state change can trace actor and timestamp.
- Notification failures do not lose or duplicate appointments.
- Results returned to customers accurately reflect confirmed business state.

Criteria must be confirmed by the product owner before being used as acceptance standards.

## 8. Linking Examples, Criteria, Tests, and Evidence

### 8.1. Traceability Matrix

An example should link to rules, acceptance criteria, test cases, and evidence sources.

| Field | Meaning |
|---|---|
| Example ID | Business example identifier |
| Source | Person, document, or data confirming it |
| Business rule ID | Rule derived from the example |
| Acceptance criteria ID | Corresponding acceptance condition |
| Test case ID | Test case |
| Observable behavior | Behavior that can be observed |
| Evidence source | API, data, event, log, or UI |
| Status | Needs clarification, confirmed, designed, executed |
| Open question | Missing or unagreed point |

Example:

| Example ID | Rule ID | Acceptance Criteria | Test Case | Behavior / Evidence |
|---|---|---|---|---|
| EX-01 | BR-BOOK-01 | AC-01 | TC-BOOK-01 | Appointment created; spot count drops by one |
| EX-03 | BR-BOOK-02 | AC-02 | TC-BOOK-03 | Only one appointment confirmed; spot count non-negative |
| EX-05 | BR-CANCEL-01 | AC-03 | TC-CANCEL-02 | Request rejected; appointment unchanged |
| EX-07 | BR-NOTIFY-01 | AC-04 | TC-NOTIFY-02 | Notification status is traceable and reprocessable |

### 8.2. Bidirectional Traceability

- From examples to tests: ensures important business situations are translated into behavior and evidence.
- From tests to examples: helps detect tests lacking business basis or checking unconfirmed assumptions.
- From defects to examples: when incidents occur, locate related examples and rules to assess gaps in criteria or scope.
- From requirement changes to tests: identify which examples and expected outcomes need updating.

One example may lead to multiple test cases; one test case may verify multiple related behaviors if the objective is clearly stated.

### 8.3. Recording Evidence Sufficient for Others to Review

Evidence should indicate:

- Scenario and data used.
- Version and environment.
- Action or event executed.
- Actual outcome.
- Observation source and correlation ID if any.
- Expected outcome and discrepancies.
- Limitations or simulated dependencies.

There is no need to store all raw data if unnecessary. Evidence must be sufficient to reproduce or evaluate the conclusion, while complying with data and access-control policies.

## 9. Running a Clarification Session with Examples

A requirements clarification session can use Example Mapping to structure discussion around a story or business goal.

### 9.1. Four Content Groups

- **Story or goal:** the work the user needs to complete.
- **Rules:** conditions governing behavior.
- **Examples:** concrete situations illustrating each rule.
- **Questions:** unclear items, conflicts, or decisions needed.

Example with the story "Customers can cancel appointments":

| Group | Content |
|---|---|
| Goal | Customer cancels a booked appointment when policy permits |
| Rule 1 | Only unstarted appointments can be canceled online |
| Example | Customer cancels before appointment time; appointment moves to CANCELLED |
| Rule 2 | Last-minute cancellation requires handling per separate policy |
| Example | Customer sends request 2 hours before appointment time |
| Question | What is the cancellation cutoff? Who can grant exceptions? |
| Rule 3 | Spot is released after valid cancellation |
| Example | Time slot has one available spot again |
| Question | If calendar service updates successfully but notification fails, how is it handled? |

### 9.2. How to Facilitate

1. Pick a goal or story with a sufficiently small scope.
2. Invite people who understand the process, decision-makers, and those building or testing the product.
3. Read the goal and ask what outcome counts as success.
4. Collect normal, exception, and boundary-value examples.
5. Group examples by rule.
6. Record unanswered questions rather than debating based on speculation.
7. Identify the authorized person and deadline to answer.
8. Turn agreed rules into criteria and tests.

There is no need to try to resolve every question in one session. Prioritize questions that could alter behavior, risk, or the acceptance decision.

### 9.3. When to Stop Collecting Examples?

You can move to test design when:

- Goals and actors are clear.
- Main rules have representative examples.
- High-consequence exceptions are clarified.
- Outcomes are observable and have evidence sources.
- Remaining questions have owners and priority levels.
- Parties understand and agree on acceptance scope.

If continuing to collect examples does not change rules or risk scope, they can be placed in the backlog for later handling.

## 10. Common Mistakes

1. **Using only happy-path examples:** failing to seek rejection, boundary, error, and recovery cases.
2. **Treating one example as the entire rule:** generalizing from one situation without checking contrasting cases.
3. **Confusing current behavior with desired behavior:** what the system currently does is not necessarily what the business requires.
4. **Describing outcomes too broadly:** using words like "success," "correct," or "done" without specifying state and evidence.
5. **Checking only the UI:** failing to verify data, events, or related impacts.
6. **Tying criteria to implementation details:** making criteria unstable when architecture changes even though business outcomes do not.
7. **Not defining evidence sources:** relying on non-authoritative logs or screens for conclusions.
8. **Ignoring exceptions and conflicts:** picking one interpretation without confirmation.
9. **Not managing open questions:** letting unverified assumptions become implicit rules.
10. **Lack of traceability:** not knowing which examples were tested or which tests lack basis.
11. **Using real data inappropriately:** putting personal or confidential information into examples and evidence.
12. **Creating too many duplicate scenarios:** increasing count without increasing rule coverage.

## 11. Checklist for Linking Business Examples to Observable Behavior

- [ ] Identified actors and business goals of the journey.
- [ ] Collected examples from suitable sources and recorded context.
- [ ] Distinguished sample data, events, rules, and decisions.
- [ ] Found contrasting examples to clarify conditions and boundaries.
- [ ] Recorded exceptions, boundary values, concurrency, and recovery by risk.
- [ ] Important rules are confirmed by authorized personnel.
- [ ] Each important example is translated into specific expected behavior.
- [ ] Behavior is described via observable state, data, feedback, or impact.
- [ ] Each outcome has a suitable and authoritative evidence source.
- [ ] Scenarios have clear preconditions, actions, and expected outcomes.
- [ ] Open questions have owners and resolution timelines.
- [ ] Examples, rules, criteria, test cases, and evidence are traceable.
- [ ] Illustrative data and evidence comply with information protection requirements.
- [ ] Acceptance conclusions are limited to verified behaviors and environments.

When business examples are translated into observable behavior, parties share a common basis for understanding requirements, designing tests, and evaluating the product. A reliable acceptance conclusion must indicate which situations were checked, which outcomes were confirmed, and where the evidence came from.
