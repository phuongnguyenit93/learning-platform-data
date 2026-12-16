# Finding Missing or Contradictory Conditions in a Specification

**Chapter:** Comprehensive Practice  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish missing conditions, ambiguous conditions, and contradictory conditions in a specification.
2. Review requirements across actors, states, data, timing, permissions, outcomes, and side effects.
3. Ask concise, neutral clarification questions tied to decisions that need confirmation.
4. Record assumptions, decision sources, approvers, and the impact if an assumption is wrong.
5. Use a decision table to detect undescribed condition combinations or conflicting outcomes.
6. Use boundary value analysis to find gaps at numeric, time, and limit thresholds.
7. Convert confirmed answers into testable acceptance criteria.
8. Prioritize clarification questions by risk and the cost of misunderstanding.
9. Produce a specification review record clear enough for testers, developers, and business owners to use together.

## 1. Why look for missing or contradictory conditions?

Test cases can only test reliably when the designer understands what the system must do under each relevant condition. Specifications usually describe the main flow first, but may omit rare states, users with different roles, boundary data, state transition moments, or how to handle two rules applying simultaneously.

For example, a requirement states:

> Customers can cancel an order within 24 hours. Delivered orders cannot be cancelled. Paid orders will be refunded.

This description seems easy to understand, yet it still leaves unanswered:

- Are the 24 hours counted from order creation, payment, or order confirmation?
- At the exact 24-hour mark, can the order still be cancelled?
- If an order is delivered within 24 hours, which rule takes precedence?
- How are partially delivered orders handled?
- Who is allowed to cancel: the order owner, support staff, or administrators?
- Is the refund executed immediately or does it create a refund request?
- If a customer clicks cancel twice, does it create two refund requests?

If the team guesses, everyone may understand it differently. Testers write tests based on one assumption, developers implement based on another, and users experience behavior never decided by the business owner.

Reviewing specifications exposes these gaps before they become code, wrong tests, or late debates during acceptance. The goal is not to make documents longer at all costs; the goal is to define enough rules for consistent, verifiable decisions.

## 2. Three types of issues in a specification

### 2.1. Missing condition

A missing condition occurs when the specification does not state what the system must do in a relevant situation.

Examples:

- There is a 24-hour cancellation rule, but no start timestamp is mentioned.
- Customer permissions are described, but it is not stated whether support staff can act on their behalf.
- Refunds are mentioned, but the case where the provider returns PENDING is not described.
- Account creation is described, but how an already existing email is handled is omitted.
- A file upload limit is mentioned, but whether the limit is measured in bytes, KiB, or MiB is not stated.

A missing condition is not necessarily the author's mistake. It may fall outside the initial scope or only emerge when the team considers real-world scenarios.

### 2.2. Ambiguous condition

An ambiguous condition occurs when a sentence can be reasonably interpreted in multiple ways, leading to different outcomes.

Examples:

- “Recent orders” has no specific time range.
- “Large quantity” states no threshold.
- “Fast response” has no measurable deadline.
- “Valid user” does not specify status, role, or verification state.
- “Can cancel before processing” does not define when processing starts.

Words like fast, recent, reasonable, eligible, frequent, or early must be turned into observable rules if they affect system decisions.

### 2.3. Contradictory condition

A contradictory condition occurs when two rules or two specification sources produce outcomes that cannot both be true in the same situation, or fail to state precedence when they conflict.

Examples:

- Rule A: all orders within 24 hours can be cancelled.
- Rule B: delivered orders cannot be cancelled.
- Situation: an order is delivered after 2 hours, and the customer requests cancellation at hour 3.

If “all orders within 24 hours” is taken literally with no exceptions, A permits cancellation while B rejects it. The specification must explicitly state whether B is a higher-priority exception, or whether rule A only applies to undelivered statuses.

Contradictions can also appear between:

- Two sections of the same document.
- Business documentation and acceptance criteria.
- API contracts and UI descriptions.
- A new specification and an older version not marked as superseded.
- Product rules and legal regulations or organizational policies.

### 2.4. Distinguishing the three types

| Type | Diagnostic question | Example | Action needed |
|---|---|---|---|
| Missing | Is this situation addressed? | Does not say whether partially delivered orders can be cancelled | Ask for the missing rule |
| Ambiguous | Is there more than one reasonable interpretation? | “Recent orders” | Request a measurable definition |
| Contradictory | Can two rules lead to conflicting outcomes? | Cancellable within 24 hours, yet delivered orders cannot be cancelled | Define exceptions and precedence order |

A single sentence can contain multiple problems at once. For instance, “recent” is both ambiguous and prevents the team from determining which cases fall inside or outside the cancellation window.

## 3. Specification review workflow

A systematic review avoids merely reading the wording along the main flow. You can follow this process:

1. Identify the business goal and scope of the feature.
2. Identify actors, permissions, and data objects.
3. List states before, during, and after the operation.
4. Extract conditions, thresholds, exceptions, and outcomes.
5. Find undescribed cases, ambiguous wording, and conflicting rules.
6. Formulate clarification questions with concrete examples and impacts.
7. Use a decision table to check condition combinations.
8. Use boundary analysis at thresholds and transition points.
9. Turn confirmed answers into acceptance criteria.
10. Record open assumptions, responsible owners, and decision deadlines.

~~~mermaid
flowchart TD
    A["Read goal and scope"] --> B["List actors, states, data"]
    B --> C["Extract conditions and outcomes"]
    C --> D["Find missing, ambiguous, contradictory"]
    D --> E["Decision table and boundary analysis"]
    E --> F["Ask questions with examples and impact"]
    F --> G["Owner confirms rules"]
    G --> H["Update acceptance criteria"]
    H --> I["Design test cases"]
~~~

### 3.1. Read by behavior, not just by paragraph

A single paragraph can pack multiple rules together. Break it down into parts:

- Who performs it?
- What action?
- On which object?
- When is it allowed?
- When is it rejected?
- How does the system respond?
- How does state change?
- What side effects occur?
- Are there limits or deadlines?

If any part lacks an answer, log the gap instead of filling it in yourself.

### 3.2. Check both normal and exception flows

Beyond the happy path, consider:

- Empty, missing, wrong-type, or out-of-bounds data.
- State no longer valid at the moment of the operation.
- User lacks sufficient permissions.
- Dependency timeout or rejection.
- Two operations occurring nearly simultaneously.
- Retried requests.
- One side effect succeeding while another fails.
- Data updated between display time and confirmation time.

There is no need to list every imaginable possibility. Select scenarios relevant to the feature's goals and risks.

## 4. Asking clarification questions

A good question clarifies a specific decision. It does not just say “the requirement is unclear”; it points out different interpretations and the consequences of each.

### 4.1. Question structure

You can use this template:

1. **Rule quote:** which sentence in the specification needs clarification?
2. **Scenario:** which specific condition is undefined?
3. **Interpretations:** what are the reasonable options?
4. **Impact:** how does each option affect outcomes or tests?
5. **Decision question:** which approach does the owner confirm?

Example:

> The specification allows cancelling an order within 24 hours but does not state the starting point. Could the team count from order creation, successful payment, or order confirmation? Choosing different starting points can yield different cancellation outcomes for a delayed-payment order. Please confirm the official reference timestamp.

### 4.2. Question categories to consider

| Category | Suggested questions |
|---|---|
| Actor | Who can perform it? Are there delegates or administrators? |
| Authentication | What login or verification does the user need? |
| Authorization | Are permissions checked by role, owner, or tenant? |
| State | Which states permit or forbid the operation? |
| Data | Which fields are required? What are valid values and limits? |
| Time | What are the start, end, timezone, and boundary-inclusivity rules? |
| Priority | When two rules both apply, which takes precedence? |
| Concurrency | What happens if two requests arrive concurrently? |
| Retry | Does a repeated request create repeated side effects? |
| Failure | If a dependency fails, what state and message are returned? |
| Side effect | Does it send emails, issue refunds, update inventory, or emit events? |
| Audit | Must actor, timestamp, and reason be recorded? |
| Non-functional | What are response time, load, security, and accessibility requirements? |

### 4.3. Neutral questions

Avoid questions that implicitly push a solution:

**Weak:** “Should we use 24 hours from payment?”

**Better:** “Which event starts the 24-hour window: order creation, order confirmation, or successful payment? What is the business goal of this window?”

Neutral questions help the owner decide based on business needs rather than simply agreeing with the first suggestion.

### 4.4. Ask specifically enough to be answered

Avoid overly broad questions like “How should the cancellation flow work?” Split them into distinct decisions:

- Which states allow cancellation?
- Where does the time window start?
- Is the 24-hour boundary inclusive?
- Can a partially delivered order cancel the remaining items?
- When paid, at what moment is the refund created?

One question can have sub-points if they belong to the same decision, but avoid bundling unrelated topics into a single ticket.

## 5. Recording assumptions and limits

When answers are not yet available, the team may need to continue analysis or test preparation. When doing so, clearly separate what is confirmed from what is assumed.

### 5.1. Assumptions

An assumption is a temporary interpretation used to proceed when full confirmation is pending. An assumption does not automatically become a requirement.

An assumption should include:

- Concrete content.
- Reason it is temporarily used.
- Person or group authorized to confirm.
- Risk level if wrong.
- Affected tests or implementation areas.
- Confirmation deadline.

Example:

~~~text
Assumption ID: ASM-ORDER-04
Content: Temporarily assuming the cancellation window starts when the order is confirmed.
Status: Unconfirmed
Reason: Specification does not state the start timestamp.
Impact: Boundary tests at 24 hours; handling of delayed-payment orders.
Confirmation owner: Product Owner
Decision due date: Before finalizing acceptance criteria.
~~~

### 5.2. Do not turn assumptions into facts across documents

If an assumption is copied into test cases, tickets, and technical docs without keeping its unconfirmed label, future readers may mistake it for an official rule.

Once an assumption is confirmed:

1. Record the confirmer and timestamp.
2. Update the official specification source.
3. Update acceptance criteria.
4. Update affected test cases.
5. Close or mark the clarification item as resolved.

### 5.3. When a decision cannot be made yet

Clearly note which parts cannot be tested yet, the risk level, and the conditions to proceed. Do not mark a test as PASS if it relies solely on an unapproved assumption.

## 6. Decision tables for spotting gaps and conflicts

A decision table represents combinations of conditions and their corresponding outcomes. It is especially useful when a decision depends on multiple factors.

### 6.1. Components

- **Conditions:** input conditions.
- **Rules:** combinations of condition values.
- **Actions/Outcomes:** outcomes the system must perform.
- **Unspecified:** combinations with no rule yet.
- **Conflict:** the same combination having incompatible outcomes.

### 6.2. Simple example

A discount code feature has conditions:

- Code is valid/unexpired.
- Order meets minimum value.
- Customer is a member.

A decision table helps the team spot unspecified cases:

| Rule | Valid code | Meets minimum | Member | Outcome |
|---|---|---|---|---|
| R1 | Yes | Yes | Yes | Discount amount unclear |
| R2 | Yes | Yes | No | Unclear whether applied |
| R3 | Yes | No | Yes | Unclear if member exception exists |
| R4 | Yes | No | No | Likely rejected, needs confirmation |
| R5 | No | Yes | Yes | Confirm if expired code is always rejected |
| R6 | No | No | No | Insufficient rules to conclude |

This table intentionally writes “unclear” where the specification provides no outcome. Do not fill in PASS/REJECT by intuition just to make the table look complete.

### 6.3. Finding duplicate and conflicting rules

If two rules have identical conditions but different outcomes, check:

- Was a condition omitted?
- Is one rule an exception to the other?
- Is precedence order defined?
- Do the two rules belong to different versions or different actors?

If a combination of conditions can match multiple rules, define a precedence order or clarify conditions so they are mutually exclusive.

### 6.4. Collapsing a decision table

After rules are confirmed, columns or combinations yielding the same outcome can be merged if doing so does not hide an important condition. Do not collapse a table before exceptions are fully understood.

## 7. Boundary value analysis

Many specifications use numeric or time thresholds. Defects often appear at transition points between two outcomes, especially when greater-than vs. greater-than-or-equal, or before vs. on-deadline is unclear.

### 7.1. Numeric thresholds

Suppose a requirement states an order gets free shipping when the total reaches 500,000.

Questions to confirm:

- Does “reaches 500,000” mean greater than or equal to, or strictly greater than?
- Is the total calculated before or after discounts?
- Are service fees or taxes included?
- How are multi-currency orders handled?

Once confirmed as post-discount total greater than or equal to 500,000, the boundary values to check are:

| Value | Purpose |
|---:|---|
| 499,999 | Just below threshold |
| 500,000 | Exactly at threshold |
| 500,001 | Just above threshold |

If the comparison operator or total calculation method is not yet confirmed, expected results cannot be finalized for all three cases.

### 7.2. Time thresholds

For a 24-hour cancellation window, ask:

- Which event starts the clock?
- Is cancellation still allowed at exactly 24 hours?
- Is UTC or the user's timezone used?
- Is time compared by seconds, minutes, or calendar days?
- If the system receives the request on time but processes it after the deadline, which timestamp applies?

Once rules are confirmed, you can check:

- 23 hours 59 minutes 59 seconds.
- Exactly 24 hours.
- 24 hours and 1 second.

### 7.3. Minimum and maximum limits

For a quantity field from 1 to 100:

- 0: below limit.
- 1: minimum valid value.
- 100: maximum valid value.
- 101: exceeds limit.

If the system allows decimal quantities, clarify the data type and rounding rules. Do not assume integers merely because the UI currently displays integers.

### 7.4. State boundaries

Numbers and times are not the only boundaries. State transitions also have boundaries:

- PENDING to CONFIRMED.
- CONFIRMED to SHIPPED.
- SHIPPED to DELIVERED.
- Is CANCELLED a terminal state or can it be restored?

Ask which operations are allowed before, at, and after state transitions, especially when asynchronous events arrive late.

## 8. Writing testable acceptance criteria

Acceptance criteria describe the conditions for behavior to be considered meeting the requirement. Good criteria have an actor, precondition, action, expected result, and relevant exceptions.

### 8.1. Given–When–Then structure

- **Given:** initial state and conditions.
- **When:** action or event.
- **Then:** observable outcome.

Example after rules are confirmed:

~~~gherkin
Scenario: Order owner cancels an undelivered order within the allowed window
  Given the order belongs to the current customer
  And the order has not been delivered
  And the time since order confirmation is less than 24 hours
  When the customer submits a cancellation request
  Then the system accepts the cancellation request
  And the order status transitions to CANCELLED
~~~

This example is only valid if the owner has confirmed the reference timestamp, ownership condition, and target state.

### 8.2. Expected outcomes must be observable

Avoid criteria like:

- “System handles it appropriately.”
- “User-friendly message.”
- “Cancels quickly.”
- “Data is updated properly.”

Replace with measurable or observable results:

- HTTP status and error code.
- Order state after the operation.
- Refund record created and its status.
- Whether an email/event is emitted once.
- Maximum response time under defined load conditions.
- Message content and display location.

### 8.3. Separating rules from examples

Illustrative examples help understand requirements, but do not always cover the whole domain. If a document states “Example: a 100,000 order gets 10,000 off”, do not infer every order gets 10% off unless the formula is stated.

Explicitly document:

- General rule.
- Illustrative examples.
- Exceptions.
- Boundary cases.

### 8.4. Rejection criteria matter too

Acceptance criteria should also describe disallowed behaviors:

- Non-owners are rejected.
- Delivered orders do not transition to CANCELLED if prohibited by policy.
- Repeated requests do not create a second refund.
- Provider errors do not transition an order into a false success state.

## 9. Worked specification review: reviewing an order cancellation requirement

This section illustrates going from an incomplete description to a question list and acceptance criteria. This is a hypothetical review exercise; policy answers must be confirmed by the business owner.

### 9.1. Initial specification

~~~text
Customers can cancel an order within 24 hours.
Delivered orders cannot be cancelled.
Paid orders will be refunded.
Recent orders are prioritized for processing.
~~~

### 9.2. Breaking down observed rules

| ID | Stated rule | What is known | What is unknown |
|---|---|---|---|
| S1 | Customer can cancel within 24 hours | There is a time limit | Start timestamp and boundary inclusivity |
| S2 | Delivered orders cannot be cancelled | DELIVERED state is prohibited | How SHIPPED, PARTIALLY_SHIPPED are handled |
| S3 | Paid orders are refunded | Payment is involved | Immediate vs. async refund; errors and pending states |
| S4 | Recent orders get priority processing | There is a priority concept | How long “recent” is; whether priority affects queue order or cancellation rights |

### 9.3. Classifying issues

**Missing conditions:**

- Roles other than customer are not mentioned.
- In-processing order states are not mentioned.
- Partial cancellation is not mentioned.
- Impact on inventory, shipping, and promotions is not mentioned.
- Handling failed or pending refunds is not mentioned.
- Duplicate requests and concurrent requests are not mentioned.

**Ambiguous conditions:**

- “Within 24 hours” lacks a reference timestamp and boundary rule.
- “Delivered” could mean only DELIVERED or include SHIPPED.
- “Recent orders” has no definition.
- “Will be refunded” does not state refund timing and status.

**Potentially contradictory conditions:**

- The 24-hour rule may allow a delivered order if it was delivered early.
- The rule banning cancellation of delivered orders rejects that same order.
- No precedence rule exists when both apply.

### 9.4. Asking clarification questions

| ID | Question | Why a decision is needed |
|---|---|---|
| Q1 | Are 24 hours counted from creation, confirmation, or payment? | Changes the eligibility window |
| Q2 | Is a request at exactly 24 hours still accepted? | Defines the boundary operator |
| Q3 | Can SHIPPED and PARTIALLY_SHIPPED be cancelled? | Distinguishes shipping states |
| Q4 | When an order is delivered within 24 hours, which rule takes priority? | Resolves the S1/S2 conflict |
| Q5 | Can support staff cancel on behalf of a customer? | Defines actors and permissions |
| Q6 | Is the refund created immediately or only after provider confirmation? | Defines states and side effects |
| Q7 | If refund is PENDING or failed, what status does the order have? | Avoids inconsistent financial states |
| Q8 | Does “recent orders” affect processing order or cancellation eligibility? | Clarifies the meaning of priority |
| Q9 | How are two concurrent cancellation requests handled? | Defines concurrency and idempotency |
| Q10 | Does cancellation return stock to inventory and cancel the shipment? | Defines cross-system side effects |

### 9.5. Decision table before receiving answers

While awaiting confirmation, the table must show what is unknown:

| Rule | Owner? | Within 24h? | Delivery state | Paid? | Outcome under current spec |
|---|---|---|---|---|---|
| R1 | Yes | Yes | Undelivered | No | Appears cancellable, but timestamp unclear |
| R2 | Yes | Yes | Undelivered | Yes | Cancel and refund, but refund state unclear |
| R3 | Yes | Yes | Delivered | Yes | Conflict between S1 and S2 |
| R4 | Yes | No | Undelivered | Yes | Appears outside window; confirm boundary and start |
| R5 | No | Yes | Undelivered | Yes | Appears disallowed per “customer” scope; other roles unclear |
| R6 | Yes | Yes | Partially delivered | Yes | Unspecified |
| R7 | Yes | Yes | Undelivered | Yes, refund PENDING | Unspecified |

Do not use this table to decide outcomes yourself. It serves as evidence of which combinations require owner confirmation.

### 9.6. Illustrative assumed answers

Suppose during a review session, the Product Owner confirms these rules:

1. The 24-hour window starts when the order transitions to CONFIRMED.
2. Cancellation is still allowed at the exact 24-hour mark.
3. Only orders that have not transitioned to SHIPPED can be cancelled.
4. The shipping state rule takes priority over the time window.
5. Only the order owner can cancel via the app; support staff use a separate audited flow.
6. If paid, the system creates a refund request; the order transitions to CANCELLED_REFUND_PENDING until the provider confirms.
7. Repeated cancellation requests with the same idempotency key do not create a second refund.

This is a hypothetical decision set for demonstrating documentation. It must not be applied to a real product without corresponding confirmation.

### 9.7. Acceptance criteria after confirmation

~~~gherkin
Scenario: Owner cancels a confirmed, unshipped order at the exact 24-hour mark
  Given the order belongs to the current customer
  And the order is in CONFIRMED status
  And the order has not transitioned to SHIPPED
  And the elapsed time from CONFIRMED to request receipt equals 24 hours
  When the customer submits a valid cancellation request
  Then the system accepts the cancellation request
  And the order transitions to the appropriate status for the refund outcome

Scenario: Reject cancellation of an order already in SHIPPED status
  Given the order belongs to the current customer
  And the order is in SHIPPED status
  When the customer submits a cancellation request
  Then the system rejects the request
  And the order remains in SHIPPED status

Scenario: Do not create a duplicate refund when a cancellation request is retried
  Given the order already has a cancellation request and a pending refund
  When the same request is sent again with the same idempotency key
  Then the system returns a consistent result
  And no additional refund is created
~~~

The criteria above must be supplemented with specific expected values for status codes, error codes, events, and audit data per the actual API contract.

## 10. Prioritizing clarification questions

Not every question needs to be answered at the exact same time. Prioritize by the consequence of misunderstanding, likelihood, and how much work is blocked.

### 10.1. Priority tiers

| Level | Characteristics | Examples | How to handle |
|---|---|---|---|
| P0 - Decision blocker | Can cause financial loss, wrong permissions, data loss, policy violations, or irreversible behavior | Who gets refunded? Can delivered orders be cancelled? | Clarify before locking design/tests or releasing |
| P1 - Main flow impact | Can alter main outcomes or leave acceptance criteria undefined | Where does the 24-hour window start? | Clarify early in refinement |
| P2 - Important edge cases | Affects a subset or a rare condition with notable impact | Cancelling partially delivered orders | Schedule confirmation before completing related scope |
| P3 - Enhancement/low impact | Does not block the main flow and can be handled later as planned | How priority lists are sorted on display | Log in backlog or decide per existing guidelines |

Priority levels must depend on product context. A rare case can still be P0 if the consequences are severe.

### 10.2. Simple risk scoring

You can use a 1–5 scale for:

- Impact: consequence if misunderstood.
- Likelihood: chance the situation occurs.
- Uncertainty: degree of ambiguity in the specification.

A simple screening score:

\[
\text{Clarification Risk} = Impact \times Likelihood \times Uncertainty
\]

This is a relative ranking tool, not a scientific probability or mandatory standard. For security, financial, or compliance risks, never let a low score waive mandatory confirmation.

### 10.3. Prioritizing by dependency

One question may block many other decisions. For example, the start time of the 24-hour window affects:

- Acceptance criteria.
- Boundary tests.
- State calculation.
- UI notifications.
- Audit reports.

Prioritize questions with many dependencies to reduce rework.

## 11. Clarification document template

A shared template can be used to record questions and decisions.

~~~text
SPECIFICATION REVIEW / CLARIFICATION

Feature:
Specification title/version:
Requirement ID:
Reviewer:
Review date:

Issue ID:
Issue type: MISSING / AMBIGUOUS / CONTRADICTORY
Priority: P0 / P1 / P2 / P3

Source text:
Observed scenario:
What is known:
What is unknown:
Possible interpretations:
Impact if misunderstood:

Clarification question:
Decision owner:
Decision due date:

Decision:
Decision source/link:
Confirmed by:
Confirmed date:

Updated acceptance criteria:
Affected test cases:
Affected implementation/API/data:
Remaining assumptions:
Status: OPEN / ANSWERED / DEFERRED / REJECTED
~~~

### 11.1. One issue should focus on one decision

If a specification paragraph has five independent gaps, create linked issues rather than one oversized ticket. Responders can address each decision individually, and the team can track which parts remain open.

### 11.2. Attach an authoritative source

When multiple documents exist, record:

- Document name and version.
- Requirement ID or path.
- Authorized decision maker.
- Whether the new decision supersedes an old rule.
- Effective date.

Do not rely on an informal chat message as the sole source if the decision needs to be recorded in the official specification.

## 12. From answers to test cases

After questions are answered, convert the results into testable rules.

### 12.1. Update the specification source

Add new rules or revise old ones, bump the version, and link the clarification. If a decision alters scope, update related documents.

### 12.2. Create acceptance criteria

Each criterion needs:

- Actor and permissions.
- Precondition.
- Action/event.
- Expected result.
- State transition.
- Side effects.
- Related boundaries or exceptions.

### 12.3. Generate test cases from the decision table

Once the decision table is complete:

1. Each rule with a distinct outcome needs a representative test.
2. Ensure tests exist for rejected conditions.
3. Test boundary values of numeric/time conditions.
4. Verify side effects and final states.
5. Test duplicate requests or concurrency if risky.
6. Record traceability from tests to requirements/decisions.

### 12.4. Verify expected results independently

Do not use the implementation's output as the sole expected result. Expected values must come from confirmed business decisions, independent formulas, or official contracts. If a test merely repeats the same logic as the code, it can repeat the same mistakes.

## 13. Common mistakes when reviewing specifications

| Mistake | Consequence | Improvement |
|---|---|---|
| Reading only the happy path | Misses rejections and rare states | Review actors, states, errors, and side effects |
| Filling in missing rules yourself | Testers and developers may understand differently | Ask questions and document assumptions |
| Accepting vague terms | Expected results are unmeasurable | Demand thresholds or observable definitions |
| Ignoring conflicts between two rules | System may produce conflicting outcomes | Use decision tables and verify precedence |
| Asking overly broad questions | Owners struggle to answer | Provide concrete scenarios and options |
| Asking leading questions | Receives answers confirming reviewer's bias | Use neutral questions |
| Recording answers only in chat | Decisions are untraceable | Update specification source and acceptance criteria |
| Treating examples as general rules | Misses parts of the domain | Separate rules, examples, and exceptions |
| Skipping boundaries | Bugs at exact thresholds | Test just below, at, and just above thresholds |
| Bundling multiple questions into one ticket | Hard to see which decisions remain open | Split issues by decision |
| Marking assumptions as confirmed | Tests rely on unapproved policy | Label status and owner clearly |
| Writing unobservable acceptance criteria | Cannot determine PASS/FAIL | State specific responses, states, and side effects |

## 14. Specification review checklist

### Scope and actors

- [ ] Goal and scope are defined.
- [ ] Relevant actors and roles are listed.
- [ ] Ownership, tenant, and authorization are clear.
- [ ] Actors outside the main flow are considered.

### Conditions and states

- [ ] Preconditions are stated.
- [ ] Initial and final states are defined.
- [ ] Allow and reject conditions are described.
- [ ] Exceptions and precedence order do not conflict.
- [ ] Repeated requests and concurrent operations are considered.

### Data and timing

- [ ] Required fields, types, and valid ranges are defined.
- [ ] Min/max and boundary values are clarified.
- [ ] Reference timestamps, timezones, and boundary inclusivity are stated.
- [ ] Rounding, currency, and units are defined where relevant.

### Outcomes and side effects

- [ ] Expected results are observable.
- [ ] Appropriate error codes and messages are described.
- [ ] Side effects and asynchronous states are stated.
- [ ] Retries, timeouts, and partial failures are considered.
- [ ] Audits or traces are defined if needed.

### Decision management

- [ ] Questions have an owner and deadline.
- [ ] Assumptions are marked unconfirmed.
- [ ] Decisions have a source and version.
- [ ] Acceptance criteria and test cases are updated after confirmation.
- [ ] Open risks are documented.

## 15. Practice exercises

### Exercise 1 — Finding ambiguous conditions

**Specification:** “Users can upload large files if their account is eligible.”

State at least five points needing clarification.

**Suggested answer:**

- How large is a “large file”?
- Is the unit bytes, KiB, or MiB?
- Does account eligibility depend on subscription tier, payment status, or permissions?
- Are there file type and MIME type restrictions?
- Does uploading multiple files at once count toward total size?
- When exceeding the limit, what error does the system return and is a partial file stored?
- Are there limits per user, tenant, or day?

### Exercise 2 — Finding contradictions

**Specification A:** “All authenticated users can view profiles.”  
**Specification B:** “HR profiles can only be viewed by HR department staff.”

Describe the conflict and the question to send.

**Suggested answer:**

The two rules can conflict on HR profiles. Confirm whether rule B is a priority exception, classify profiles by sensitivity level, and clarify which roles can view each type. Do not assume “authenticated” implies permission to read all profiles.

### Exercise 3 — Boundary analysis

**Specification:** “Transactions are fee-free when the value reaches 1,000,000.”

List test values and points needing clarification.

**Suggested answer:**

- 999,999.
- 1,000,000.
- 1,000,001.

Confirm currency unit, total before/after fees or discounts, rounding rules, greater-than vs. greater-than-or-equal, and multi-currency transactions.

### Exercise 4 — Building a decision table

**Specification:** “Members get a discount on orders over 500,000. Discount codes cannot be combined with other offers.”

Identify conditions and combinations needing clarification.

**Suggested answer:**

Conditions: membership, order total, valid discount code, presence of other offers. Ask whether “over 500,000” excludes exactly 500,000; whether the total is before or after fees; if a member enters a code, whether the member discount or the code takes priority; and whether “other offers” includes shipping vouchers or reward points. The decision table should leave unconfirmed combinations empty.

### Exercise 5 — Prioritizing clarifications

**Scenario:** There are three questions:

1. Who is authorized to refund a settled transaction?
2. Should the button label be “Save” or “Save changes”?
3. At what exact time and timezone does the trial window end?

Propose a priority order and explain.

**Suggested answer:**

1. Refund authorization is usually P0 because it involves money and access control.
2. Trial end timestamp is usually P1 or P0 depending on billing/lockout impact; timezone and boundary need clarification.
3. Button label is usually P2/P3 if it poses no serious confusion or accessibility risk.

Final priority must be based on product impact and context, not just the example.

## 16. Self-check questions

**Question 1.** How does a missing condition differ from an ambiguous condition?  
**Answer:** A missing condition is not described at all; an ambiguous condition is stated but has multiple reasonable interpretations.

**Question 2.** When are two rules considered contradictory?  
**Answer:** When the same situation can match both rules, yet they produce incompatible outcomes or fail to specify precedence.

**Question 3.** Why use a decision table?  
**Answer:** It reveals condition combinations, undefined outcomes, duplicate rules, and conflicts.

**Question 4.** Which values around a threshold should boundary analysis test?  
**Answer:** Usually just below, exactly at, and just above the threshold, once the boundary rule is confirmed.

**Question 5.** Is an assumption a requirement?  
**Answer:** No. It is a temporary interpretation and must be flagged and confirmed by an owner before becoming an official rule.

**Question 6.** What should good acceptance criteria include?  
**Answer:** Actor, precondition, action, expected result, and important observable states/side effects.

**Question 7.** Why prioritize clarifications?  
**Answer:** Some gaps can cause financial loss, wrong permissions, or block design; resolving them early reduces risk and rework.

## Key Takeaways

Reviewing specifications is the practice of finding what is unsaid, phrases with multiple interpretations, and rules that can lead to conflicting outcomes. Read across actors, permissions, states, data, timing, outcomes, and side effects; use neutral questions to clarify each decision; and log assumptions with status and approver.

Decision tables expose condition combinations lacking outcomes or containing rule conflicts. Boundary analysis inspects transition zones just below, at, and above thresholds. Once the owner confirms, convert decisions into observable acceptance criteria and test cases with clear expected results. Prioritize questions by impact, likelihood, and uncertainty; do not turn assumptions into policy, do not substitute examples for general rules, and do not resolve business conflicts on your own. A clear specification enables testers to design accurate tests, developers to implement consistently, and the team to share a common understanding of acceptable behavior.
