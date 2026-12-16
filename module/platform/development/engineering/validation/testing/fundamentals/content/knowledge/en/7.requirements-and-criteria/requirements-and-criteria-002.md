# Identifying Ambiguous, Incomplete, or Contradictory Requirements

> **Chapter: Requirements and Criteria** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> Effective testing starts before running software: testers must understand **what the system needs to do, under what conditions, and how to know the result is right**. An ambiguous, incomplete, or contradictory requirement can lead to source code differing from expectations, test cases without valid expected results, disputes during acceptance, and defects slipping into delivered software. This lesson guides you in identifying those issues, asking clarifying questions, and turning requirements into verifiable criteria.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **ambiguous requirements**, **incomplete requirements**, and **contradictory requirements**, even when they coexist in a single sentence.
2. Spot signs of vagueness regarding actors/objects, actions, scope, timing, units, boundary values, authorization, and exception conditions.
3. Detect two rules that cannot both be satisfied in the **same situation**, and distinguish real conflicts from differences in scope or version.
4. Ask neutral questions of business decision-makers; record decisions instead of arbitrarily altering requirement meaning.
5. Rewrite requirements in **condition → behavior → observable outcome** form, and design acceptance criteria, test cases, test data, and test oracles.
6. Link requirements to verification, validation, risks, test prioritization, and release decisions.

## 2. What Does a "Testable" Requirement Need?

A **requirement** describes a need, capability, or constraint that a solution must satisfy. It may be a business requirement, user requirement, functional requirement, or non-functional requirement. **Acceptance criteria** clarify the situations and outcomes so stakeholders agree on how to determine whether the requirement has been met.

For example, "The application must search fast" states a useful expectation, but is not yet enough to test because we do not know:

- Search **which object** and by which data fields?
- With **how many records**, how many concurrent users, and in which environment?
- What is the maximum **time** for "fast," measured from when to when?
- What percentage of requests must meet the threshold and how are failed requests handled?
- Who is the user and in which workflow?

When clarified, a criterion might be: "With a test dataset of 100,000 products and an agreed performance configuration, **95%** of valid search requests complete within **at most 800 ms**, measured at the API boundary in a predefined load test." These numbers are **illustrative examples only**, not a universal standard; product owners and engineering teams must approve targets.

A high-quality requirement typically has the following attributes:

| Attribute | Verification Question | Issue Example |
| --- | --- | --- |
| **Clear, few interpretations** | Do two readers identify the same behavior? | "Automatically send notifications when appropriate" |
| **Complete within scope** | Are actors, conditions, data, exceptions, and outcomes known? | Only describes successful login |
| **Consistent** | Does any rule contradict another in the same circumstance? | One place "forbids overlapping bookings," another "allows overlapping bookings" |
| **Verifiable** | Is there an observable outcome or objective evaluation method? | "The UI must look pretty" has no observable criterion |
| **Feasible and bounded** | Can the rule be implemented within technology, authority, time, and budget? | "Never encounter any error whatsoever" |
| **Traceable** | Has ID, decision source, version, and relation to tests? | Unclear reason and approver for a change |
| **Fit for need** | Do users actually accomplish their work with this behavior? | Searches orders accurately by ID, but staff usually do not have the ID |

**Verification** asks "Does the solution satisfy the specified requirements?"; **validation** asks "Do those requirements and the solution meet the intended usage need?". A **very clear** specification can still fail to fit the need; conversely, a valid real-world need written **ambiguously** remains difficult to implement and verify.

## 3. Three Problem Categories to Identify

### 3.1. Ambiguity: One Sentence Has Multiple Plausible Interpretations

An ambiguous requirement is not merely hard-to-read prose. The issue is that **two different interpretations both appear consistent with the wording**, yet produce different behaviors or tests.

| Sign | Ambiguity Example | Divergent Interpretations | Clarifying Question |
| --- | --- | --- | --- |
| **Qualitative words** | "The system responds quickly." | Under 500 ms or 5 seconds? | Which metric is measured, what threshold, and under what conditions? |
| **Vague quantifiers** | "Most users are supported." | 70%, 90%, or 99%? | Which user group and what target ratio? |
| **Pronouns / references** | "When staff edits a customer's order, the system sends them a notification." | Is "them" the staff member or the customer? | Sent to whom, via which channel? |
| **Timing words** | "Send email right after payment." | When user clicks pay, gateway confirms, or reconciliation finishes? | What is the exact trigger event, and how long is the processing deadline? |
| **Units and rounding** | "10% off for orders above 500." | 500 VND / thousand VND / USD? Before or after tax? | Unit, calculation base, rounding rule? |
| **Modifier scope** | "Staff have permission to edit all undelivered and cancelled orders." | Does "undelivered" modify edit only, or cancelled too? | Which verbs apply to each status? |
| **Boundary operators** | "Orders from 500,000 get free shipping." | Is exactly 500,000 included? | Use `>=` or `>`, calculated before or after discount? |
| **Inconsistent terms** | "Completed order" on screen A, "closed order" in API B. | Same state or two different states? | Is there a glossary and state mapping? |

For example, "The system displays the **most recent order**" is also very ambiguous: most recent by **creation date**, **payment date**, **update date**, or most recently delivered order? If two orders share the same timestamp, what secondary tie-breaker sorts them? Without an answer, two different implementations could both appear "right" under different readings.

**How to handle:** list at least two interpretations leading to different outcomes; provide **one concrete distinguishing dataset**; ask the authoritative owner to decide, then update the requirement source. Do not assume one interpretation as default just because "systems usually do it that way."

### 3.2. Incompleteness: Missing Necessary Scenarios or Rules

A requirement may be **clear for the happy path** yet insufficient to implement or test important scenarios.

> "When the user enters a valid promo code, the system deducts 10% of the total."

This sentence leaves unanswered: who can use the code; which items it applies to; time limits; reusability; before or after tax/shipping; rounding; empty cart handling; what if the code expires during confirmation; if the promo service fails, is the order still created?

A systematic review checks:

| Condition Group | Questions to Ask | Defects That Slip Through If Missing |
| --- | --- | --- |
| **Actors and permissions** | Who can perform it? Must they log in / hold a specific role? | Unauthorized users viewing or editing data |
| **Preconditions** | What are the data states, configs, and dependencies before the action? | Confirming an order with an empty cart or expired code |
| **Trigger events** | On button click, on callback receipt, or once transaction is settled? | Sending duplicate notifications or double charging |
| **Data domain and limits** | Which values are allowed, what units, are boundaries inclusive? | Negative values, overflow, wrong boundary equality |
| **Exceptions and rejections** | What if data is wrong, expired, not found, or connection drops? | Returning wrong messages, writing partial data |
| **States and transitions** | Task already completed, cancelled, pending, or retried? | Cancelling a delivered order or charging twice |
| **Ordering and concurrency** | Two simultaneous requests, repeated actions, retries? | Overbooking inventory, lost updates |
| **Time, time zone, and performance** | Which timestamp, whose clock, what cutoff? | Errors across day boundaries, non-reproducible tests |
| **Postconditions and side effects** | Which values are saved, which events emitted, is rollback done? | API returns success while DB was not updated |
| **System boundaries** | What rules govern UI, API, external services, and related data? | Blocked in UI while API still permits execution |

**Not every requirement sentence needs to cram every condition into one paragraph.** A shared rule or another requirement can be explicitly referenced. The core need is that information must **exist, be authoritative, consistent, and traceable**.

### 3.3. Inconsistency (Contradiction): Two Rules Demand Mutually Exclusive Outcomes

Two requirements genuinely contradict when there is **at least one situation within their shared scope** where satisfying one violates the other.

Example:

- **R-A:** "Do not allow booking a room overlapping with an already confirmed schedule."
- **R-B:** "For urgent meetings, the system still allows confirming a room booking even if it overlaps with an already confirmed schedule."

For an urgent meeting overlapping an existing confirmed schedule, R-A requires **rejecting**, while R-B requires **accepting**. Both rules cannot hold simultaneously without an **approved exception/priority** or an alternative design such as selecting a replacement room.

To determine whether a conflict is real, ask three questions:

1. **Same object and scope?** Same room, same user type, same operation, and same policy version?
2. **Can conditions occur simultaneously?** Is there concrete data triggering both rules?
3. **Are outcomes mutually exclusive?** Does one rule require accepting while the other requires rejecting in the same scenario?

If scopes differ, it may be a **valid exception** rather than a contradiction. For instance, "regular users cannot view others' profiles" and "administrators may view profiles per duty" can both hold when roles/scopes are defined. However, never **invent** an unapproved exception on your own.

| Conflict Type | Example | What to Compare |
| --- | --- | --- |
| **Business rules** | "No discount over 20%" and "VIP code gives 30% off" | Scope and exception precedence |
| **Authorization** | "Only order owner can cancel" and "Support staff cancel any order" | Roles, states, delegation, audit logs |
| **Values / units** | "Timeout 5 seconds" and "Timeout 10 seconds" | Same API, timeout type, environment? |
| **State** | "Delivered orders cannot be cancelled" and "Any order can be cancelled within 24 hours" | If delivered before 24 hours, which rule wins? |
| **Non-functional** | "All requests ≤ 100 ms" and "Must wait synchronously for a service with a 2-second SLA" | Same measurement point, request ratio, architecture, feasibility? |
| **Document versions** | Old spec threshold 500,000, new document 600,000 | Effective date, authoritative source, release version |

**Some contradictions are semantic; others are feasibility contradictions.** Present evidence, scope, and resolution options to the responsible decision-maker.

## 4. Distinguishing All Three Issues Using One Example

Consider the sentence: **"Staff can cancel recent orders, unless the order is completed, and may always cancel within 24 hours."**

| Issue Type | Signs in the Sentence | Key Questions |
| --- | --- | --- |
| **Ambiguous** | "Recent" by creation date or payment date? Is "completed" delivered or paid? | Need terminology definitions and reference timestamps. |
| **Incomplete** | Does not state who can cancel whose orders, how 24 hours is calculated, pending refund state, postconditions. | What permissions apply, what rule governs refunds in progress? |
| **Potentially contradictory** | "Cannot cancel if completed" vs. "always cancel within 24 hours." | If an order completes after 2 hours, can it be cancelled or not? |

A single sentence can suffer from **all three** problem groups. When logging them, create separate clarification items, stating an **illustrative scenario** and **test impact** for each item. Labeling only aids handling; the goal is achieving **consistent and verifiable behavior**.

## 5. Running Example: Meeting Room Booking System

The rest of this lesson uses a **hypothetical** product: company employees book meeting rooms via UI or API. Policies, roles, times, and numbers in this lesson are **for learning purposes only**, not rules of any specific enterprise.

### 5.1. Initial Problematic Requirement Set

The team receives these statements from multiple stakeholders:

| Original ID | Received Statement |
| --- | --- |
| RAW-01 | "All employees can book any meeting room quickly." |
| RAW-02 | "One room must not have two overlapping meetings." |
| RAW-03 | "If a meeting is urgent, allow booking even when the room already has a schedule." |
| RAW-04 | "Rooms may only be booked during working hours." |
| RAW-05 | "The system allows booking 24/7." |
| RAW-06 | "Employees can cancel a booking at any time." |
| RAW-07 | "Each booking is at most two hours." |
| RAW-08 | "Inactive rooms must be hidden from the list." |

If developers and testers interpret each sentence from personal experience, divergent behaviors arise: one group reads RAW-05 as **request submission time**, another reads it as **room usage hours**. RAW-03 could result in two meetings occupying one room at the same hour. RAW-01 does not say whether broken/under-maintenance rooms can be booked.

### 5.2. Evidence-Based Analysis of Each Requirement

| ID | Identified Issues | Distinguishing Scenario | Questions to Confirm |
| --- | --- | --- | --- |
| RAW-01 | "All," "any," "quickly" are vague; lacks auth/room availability | Unauthenticated user books a room under maintenance | Who can book which rooms? How is "fast" measured? |
| RAW-02 | Lacks definition of "overlapping" and which states block a room | Meeting A 09:00–10:00, B 10:00–11:00 | Are back-to-back intervals valid? Do cancelled bookings block? |
| RAW-03 | Direct conflict with RAW-02 if a confirmed booking exists | Urgent meeting 09:30–10:30 on a room booked 09:00–10:00 | Is there a real exception or must another room be suggested? Who approves? |
| RAW-04 | "Working hours" lacks schedule, time zone, and semantics | Booking at 22:00 for a meeting at 09:00 tomorrow | Restriction on **submission time** or **room usage time**? |
| RAW-05 | "24/7" could mean UI/API availability or usage hours; potential conflict with RAW-04 | Employee submits request at 23:00 | Can requests be sent after hours? Is absolute uptime guaranteed? |
| RAW-06 | "At any time" lacks permissions, states, and cutoff | Cancelling an already-started meeting, or a colleague's booking | Who can cancel? Until when? What postconditions? |
| RAW-07 | Lacks minimum duration, exact 120-minute boundary rule, end time | Booking 0 minutes, 120 minutes, 121 minutes | Is 120 minutes accepted? Can it end the next day? |
| RAW-08 | "Hidden" only refers to UI; lacks API and room-state rules | Sending an under-maintenance room ID directly via API | Is confirmation rejected even when bypassing the UI? |

**The strongest review technique:** craft **one concrete dataset** where two interpretations yield **two different outcomes**. Without a distinguishing example, feedback like "this sentence is vague" may not help the author fix the actual gap.

### 5.3. Asking Business Decision-Makers

Instead of asking "Do you mean it the way I think?", present options and consequences:

> "With schedule A from 09:00 to 10:00 and schedule B from 10:00 to 11:00 in the **same room**, should the system accept B or reject B? If accepted, we will treat the end boundary as no longer occupying the room."

> "RAW-04 says 'working hours,' RAW-05 says '24/7.' Can an employee submit a request **at 22:00** to use a room at **09:00 on the next working day**? What about requesting to use a room at 22:00?"

> "When a room is already booked 09:00–10:00, how must an urgent meeting request for 09:30–10:30 be handled? If double-booking is permitted, who is responsible for resolving two meetings in the same room?"

> "If a booking starts at 10:00 and the creator submits a cancellation at exactly 10:00, should it be accepted or rejected? Are there admin exceptions?"

These are **decision-seeking questions**, not suggestions for testers to redesign policy themselves. Record the answer, decision-maker, version, and applicable situations clearly.

## 6. A Clarified Requirement Set to Continue Testing

Suppose after review, the **business owner approves** these illustrative decisions:

- "24/7" only means **booking/cancellation requests can be submitted outside office hours when the service is available**; room usage hours remain restricted.
- Urgent meetings **cannot overwrite confirmed bookings**; users must pick another slot or room. RAW-03 is **replaced by the new rule**, not kept alongside it.
- Schedules follow local time **Asia/Ho_Chi_Minh**, from **08:00 to 18:00, Monday to Friday**. The example excludes public holidays; if a real product needs holidays, a separate requirement is required.
- Time intervals are **[start, end)**: occupies the room at start, no longer occupies the room at end. Two adjacent bookings sharing a boundary are allowed.
- Only **CONFIRMED** bookings block the room; **CANCELLED** bookings do not block. The example scope has no temporary hold state.
- Only **authenticated employees with active accounts** can create active bookings. The creator may cancel **before the start time**; special admin handling must be separately specified if actually needed.

**These are hypothetical decisions to illustrate the outcome of clarification**, not mandatory rules for every system.

### 6.1. Requirements with IDs, Scope, and Verifiable Behavior

| New ID | Defined Requirement |
| --- | --- |
| **REQ-ROOM-01** | Authenticated employees with active accounts may create bookings for **ACTIVE rooms**. The API rejects unauthorized operations or INACTIVE rooms; the UI does not present INACTIVE rooms as selectable options for new bookings. |
| **REQ-ROOM-02** | The booking interval must fall **within a single local working day, Monday–Friday, 08:00–18:00 Asia/Ho_Chi_Minh**; duration from **15 to 120 minutes, inclusive of both boundaries**; start time must be in the future relative to when the system confirms the request. |
| **REQ-ROOM-03** | For a given room, the system **does not confirm** a new booking if its interval **overlaps** with any **CONFIRMED** booking. Two intervals touching only at end/start times are permitted; CANCELLED bookings do not block. |
| **REQ-ROOM-04** | If there is a conflict, including for urgent meetings, the system **rejects confirmation on the conflicting room/time**, leaving confirmed bookings unchanged. Alternatives may be suggested, but overlapping bookings are not auto-confirmed. |
| **REQ-ROOM-05** | The creator employee can cancel their own CONFIRMED booking **before the start time**; a successful operation changes status to CANCELLED and frees availability in that interval. Cancellation requests from unauthorized users or at/after start time must be rejected without changing status. |
| **REQ-ROOM-06** | Users can submit booking/cancellation requests at any hour **when the service is available**; submission time does not alter usage-hour rules in REQ-ROOM-02. This requirement makes no absolute uptime guarantee. |

A real implementation specification also needs policies for untrusted source clocks, handling timestamps without time zones, public holidays, booking persistence timing, and behavior when dependencies fail. The table above contains only rules assumed consistent **within the problem scope**; undefined aspects must be managed separately.

### 6.2. Formalizing Intervals to Avoid Boundary Bugs

For two meetings A and B in the **same room**, let:

\[
A=[a_s,a_e),\quad B=[b_s,b_e)
\]

Two intervals **overlap** when:

\[
a_s < b_e \quad\text{and}\quad b_s < a_e.
\]

Examples:

| Schedule A | Schedule B | Overlaps? | Expected Outcome When A Is CONFIRMED |
| --- | --- | :---: | --- |
| 09:00–10:00 | 09:30–10:30 | **Yes** | Reject B confirmation |
| 09:00–10:00 | 10:00–11:00 | No | May confirm B if other conditions pass |
| 09:00–10:00 | 08:00–09:00 | No | May confirm B if other conditions pass |
| 09:00–10:00 | 09:00–10:00 | **Yes** | Reject B confirmation |
| 09:00–10:00 | 09:59–10:14 | **Yes** | Reject B confirmation |

Explicitly specifying **[start, end)** eliminates the debate "do back-to-back meetings overlap?". However, real business assumptions might exist—such as **requiring 5 minutes for room cleanup between meetings**: if so, a buffer rule must be added; do not insert it into tests unless approved in the specification.

### 6.3. Code Example for Overlap Checking and Unit Test Limits

```python
# interval_rules.py — illustrates overlap rule; inputs are pre-normalized
from datetime import datetime


def overlaps(
    first_start: datetime,
    first_end: datetime,
    second_start: datetime,
    second_end: datetime,
) -> bool:
    """Assumes all four timestamps share a reference frame and each interval has start < end."""
    return first_start < second_end and second_start < first_end
```

The precondition is stated right in the docstring. The function **does not** authenticate roles, check working hours, filter CONFIRMED bookings, or protect database writes. Those conditions belong to other system requirements and must be verified at appropriate levels.

Illustrative unit tests with timestamps on the **same day, same time zone**:

```python
# test_interval_rules.py
from datetime import datetime, timedelta, timezone
from interval_rules import overlaps

ICT = timezone(timedelta(hours=7))


def at(hour: int, minute: int = 0) -> datetime:
    return datetime(2029, 1, 8, hour, minute, tzinfo=ICT)


def test_adjacent_meetings_do_not_overlap():
    assert overlaps(at(9), at(10), at(10), at(11)) is False


def test_intersecting_meetings_overlap():
    assert overlaps(at(9), at(10), at(9, 30), at(10, 30)) is True


def test_identical_intervals_overlap():
    assert overlaps(at(9), at(10), at(9), at(10)) is True
```

This is **illustrative test-design code**, not evidence executed against a real system. Using timezone-aware timestamps in the example avoids comparing timestamps lacking a reference frame. In a real system, standardize timestamps and storage conventions, especially if users span multiple time zones.

### 6.4. Another Conflict: Concurrent Bookings

Even when REQ-ROOM-03 is clear, implementing a "read schedule → check no overlap → create booking" flow **does not guarantee** correctness under concurrency:

1. Employee A reads room P's schedule and sees 09:00–10:00 available.
2. Employee B reads the **same stale state** and also sees it available.
3. A creates a CONFIRMED booking for 09:00–10:00.
4. B also creates a CONFIRMED booking for 09:00–10:00.

If persistence lacks race-condition control, both can succeed and violate the requirement even though each individual request passed the check. That is why a criterion like **"never have two overlapping CONFIRMED bookings on the same room"** must be evaluated at the transaction/integration layer with **concurrent requests**, rather than only unit testing the comparison function.

The specific technical solution might be a transaction with locks or conditional updates, appropriate database constraints, or another synchronization mechanism. Testers do not need to dictate a single solution; they need to identify the **business invariant**, scenarios that can break it, and postcondition checks.

## 7. Writing Acceptance Criteria After Clarification

**Acceptance criteria** should specify reproducible circumstances and observable outcomes. **Given–When–Then** format is often helpful:

```gherkin
Feature: Non-overlapping meeting room booking

  Scenario: Reject overlapping booking on the same room
    Given an authenticated employee with permission to book room P
    And room P is ACTIVE
    And room P already has a CONFIRMED booking from 09:00 to 10:00
    When the employee requests to book room P from 09:30 to 10:30 on the same working day
    Then the new request is rejected due to schedule conflict
    And no new CONFIRMED booking exists for 09:30 to 10:30
    And the original CONFIRMED booking remains unchanged

  Scenario: Allow back-to-back meetings
    Given an authenticated employee with permission to book room P
    And room P is ACTIVE
    And room P already has a CONFIRMED booking from 09:00 to 10:00
    When the employee requests to book room P from 10:00 to 11:00 on the same working day
    Then the system may confirm the new booking if remaining rules pass
    And the original CONFIRMED booking remains unchanged
```

These scenarios implicitly assume a **future working day**, duration within limits, and no other constraints; in real tests, set up these preconditions explicitly. "May confirm" in the second scenario should not be used as a final test oracle: when data satisfies **all** remaining conditions, the expected result must be stated decisively as **"confirm successfully."**

To avoid missing preconditions in real test suites, the second scenario can be phrased more completely:

```gherkin
Scenario: Confirm adjacent booking when all conditions are valid
  Given the current system time is 07:00 on Monday 08/01/2029 in Asia/Ho_Chi_Minh
  And an active, logged-in employee with permission to book room P
  And room P is ACTIVE
  And the only booking blocking room P is CONFIRMED from 09:00 to 10:00 on the same day
  When the employee books room P from 10:00 to 11:00 on the same day
  Then the new booking is created with status CONFIRMED
  And the existing booking remains CONFIRMED
  And no two CONFIRMED bookings overlap on room P
```

Setting a simulated clock lets tests be re-run years later without failing because dates have passed. Environments using a real clock must select future dates and record the execution timestamp.

## 8. Designing Test Cases from Revised Requirements

After clarification, testers can build an **input – precondition – expectation** matrix. The table below assumes a future working day relative to the test clock, Vietnam time, within a single day.

| Test ID | Requirement | Key Conditions | Expected Result |
| --- | --- | --- | --- |
| TC-ROOM-01 | REQ-ROOM-01 | Authorized employee, ACTIVE room, valid time, available slot | Booking confirmed |
| TC-ROOM-02 | REQ-ROOM-01 | Unauthenticated user sends booking request | Rejected, no booking created |
| TC-ROOM-03 | REQ-ROOM-01 | INACTIVE room sent directly via API | Rejected, no booking created |
| TC-ROOM-04 | REQ-ROOM-02 | 08:00–08:15 on a future working day | Valid for hours and duration |
| TC-ROOM-05 | REQ-ROOM-02 | 07:59–08:14 | Rejected as before allowed hours |
| TC-ROOM-06 | REQ-ROOM-02 | 17:45–18:00 | Valid for hours and duration |
| TC-ROOM-07 | REQ-ROOM-02 | 17:46–18:01 | Rejected as exceeding end hour |
| TC-ROOM-08 | REQ-ROOM-02 | Duration 14 minutes | Rejected as below minimum |
| TC-ROOM-09 | REQ-ROOM-02 | Duration exactly 120 minutes within 08:00–18:00 | Valid for duration |
| TC-ROOM-10 | REQ-ROOM-02 | Duration 121 minutes | Rejected as exceeding limit |
| TC-ROOM-11 | REQ-ROOM-02 | Saturday 09:00–10:00 | Rejected as not an allowed day |
| TC-ROOM-12 | REQ-ROOM-02 | Request starts at a past timestamp | Rejected |
| TC-ROOM-13 | REQ-ROOM-03 | CONFIRMED booking 09:00–10:00, book 09:30–10:30 | Rejected as overlapping |
| TC-ROOM-14 | REQ-ROOM-03 | CONFIRMED booking 09:00–10:00, book 10:00–11:00 | Confirmed if other conditions pass |
| TC-ROOM-15 | REQ-ROOM-03 | Only CANCELLED booking 09:00–10:00, book same slot | Confirmed if other conditions pass |
| TC-ROOM-16 | REQ-ROOM-04 | Meeting tagged "urgent," overlaps CONFIRMED booking | Still rejected, does not overwrite old booking |
| TC-ROOM-17 | REQ-ROOM-05 | Creator cancels CONFIRMED booking before start time | Status becomes CANCELLED, no longer blocks room |
| TC-ROOM-18 | REQ-ROOM-05 | Creator requests cancel at exact start time | Rejected, status unchanged |
| TC-ROOM-19 | REQ-ROOM-05 | Non-creator without special permission requests cancel | Rejected, status unchanged |
| TC-ROOM-20 | REQ-ROOM-06 | Submit request at 22:00 for room at 09:00 next working day | Processed under normal rules if service available |
| TC-ROOM-21 | REQ-ROOM-06 | Submit request at 22:00 for room immediately at 22:30 | Rejected because usage hour is out of range |
| TC-ROOM-22 | REQ-ROOM-03 | Two concurrent requests booking 09:00–10:00 on same room | At most one booking CONFIRMED; no overlap |

**Note when implementing tests:** rows saying only "valid for duration" check **one rule**, and cannot imply the entire booking succeeds. System tests must include preconditions such as ACTIVE room, authorized employee, future time, and no conflicts.

### 8.1. Equivalence Partitioning and Boundary Values

For REQ-ROOM-02, partitions include:

- **Day:** Monday–Friday vs. Saturday/Sunday.
- **Duration:** less than 15; 15 to 120 (inclusive); greater than 120 minutes.
- **Time window:** before 08:00; within [08:00, 18:00]; after 18:00. Evaluate **both start and end**.
- **Timestamp:** past/present vs. future; exact definition relative to test clock.
- **Data type:** valid timezone-aware timestamp vs. malformed or timezone-naive, per API contract.

For REQ-ROOM-03, key partitions are **disjoint – boundary-touching – partially overlapping – enclosing – identical**, combined with CONFIRMED/CANCELLED states.

A common mistake is testing only "10:00–11:00" assuming it represents valid intervals well enough, while skipping **08:00, 18:00, 15 minutes, and 120 minutes**. Boundaries are where `<` vs. `<=` differences often cause failures.

### 8.2. Decision Table for Booking Confirmation

When multiple conditions combine, a decision table helps expose **omitted cases or unclear precedence rules**:

| Condition / Rule | R1 | R2 | R3 | R4 | R5 |
| --- | :---: | :---: | :---: | :---: | :---: |
| Valid, authorized employee? | No | Yes | Yes | Yes | Yes |
| Room ACTIVE? | — | No | Yes | Yes | Yes |
| Valid time interval? | — | — | No | Yes | Yes |
| Overlapping CONFIRMED booking? | — | — | — | Yes | No |
| **Decision** | Reject: auth | Reject: room | Reject: time | Reject: overlap | Confirm |

A "—" means **does not affect the decision in that column under the illustrative priority order**. If a request is both unauthorized and has an invalid time, agree on **priority response** (e.g., not leaking room info to unauthorized users). Error precedence, when important, must be an approved rule rather than imposed by tests.

### 8.3. Tests Differ from Execution Evidence

A **test case** defines conditions, steps, and expected results. A **test run** is one execution of a test on a **specific version and environment**, with actual results. "TC-ROOM-13 is written" **does not mean** "TC-ROOM-13 passed on the release."

When executing, record at least:

| Attribute | Example |
| --- | --- |
| Test ID | TC-ROOM-13 |
| Requirement ID | REQ-ROOM-03 |
| Build | Exact commit / artifact |
| Environment | Staging, timezone config, DB, and API version |
| Pre-run data | Room P ACTIVE, one CONFIRMED booking 09:00–10:00 |
| Input | Request 09:30–10:30 same room P |
| Expected | Reject, no overlapping booking created |
| Actual | API response, record count, related logs/traces |
| Result | Pass/fail/block and reason, defect ID if any |

## 9. Finding Contradictions Through Review and Logic Checks

Checking for contradictions does not necessarily require running the program. **Static testing** via document review can be done:

1. **Group requirements by shared object** (same feature, state, permission, data, or timestamp).
2. **Normalize terms and conditions** into comparable form: "when X," "unless Y," "user with role Z."
3. **Find condition intersections:** does a case exist where both rules apply?
4. **Compare mandatory outcomes:** does one allow while the other forbids, one write while the other does not, or do two thresholds differ?
5. **Check source and version:** it could be a superseded policy, an approved exception, or two different environments.
6. **Send distinguishing scenarios** to decision-makers, record conclusions, and update all related artifacts.

### 9.1. Example of a Counterexample Scenario

To prove RAW-02 and RAW-03 conflict:

> Room P has a CONFIRMED booking 09:00–10:00. An employee creates an urgent meeting in room P, 09:30–10:30. RAW-02 requires **rejecting**; RAW-03 requires **accepting**. What must the system do?

This example is better than a generic comment like "two sentences seem mismatched" because it includes **object, preconditions, time, and two mutually exclusive outputs**.

### 9.2. Precedence Rules Must Be Transparent

In real projects, documents vary in authority: contracts, legal/security policies, product requirements, design rules, meeting notes. If two values differ, identify **authoritative source, version, and effective date**. Do not assume "newer document always wins" or "more specific clause always wins" unless the project has change governance rules stating so.

Within the same policy, if an exception is needed, document it **in a controlled requirement** or explicitly link the two rules and their precedence order. Avoid leaving two contradictory statements side by side and hoping testers remember verbal clarifications.

## 10. When Requirements Are Unclear: File a Defect or a Requirement Issue?

Testers should distinguish three situations:

| Observation | Initial Assessment | Appropriate Action |
| --- | --- | --- |
| Agreed requirement says "exact 120 minutes allowed," yet system rejects | **Failure/defect against requirement** | Log defect with reproduction steps and evidence on specific build |
| Doc only says "at most two hours"; team hasn't agreed whether 120 minutes is inclusive | **Requirement clarification item** | Send question, record decision; do not assert boundary pass/fail yet |
| Two active docs both allow and forbid overlapping bookings in same case | **Specification contradiction** | Escalate to owner for decision and update authoritative source |
| Product matches booking spec, yet employees often need bookings outside specified window | **Potential need gap** | Validate with users, evaluate policy change |
| Test waits 3 seconds although spec has no performance threshold | **Test oracle lacks basis** | Agree on measurement criteria and environment before evaluating |

**Error – defect – failure** are related but distinct: someone may **misunderstand a requirement** (error), put the wrong rule into code (defect), and then the system returns a wrong result in a specific situation (failure). However, **contradictions in documentation** are also quality issues requiring early resolution, even before runnable software exists.

An unclear requirement **must not be "resolved" by editing assertions to make tests green**. If a defect exists in a real system, analyze both execution results and requirement sources; update expectations only after confirmation.

## 11. Managing Questions and Decisions to Prevent Recurring Ambiguity

A requirement clarification record can follow this template:

| Field | Example |
| --- | --- |
| Issue ID | CLARIFY-ROOM-03 |
| Source | RAW-02 and RAW-03, requirement version under review |
| Type | Contradiction |
| Distinguishing scenario | Room P CONFIRMED 09:00–10:00; urgent meeting 09:30–10:30 |
| Interpretations / options | A: reject; B: allow overlap; C: suggest another room or time |
| Impact / risk | Two meetings in one room; acceptance disputes; unclear oracle |
| Decision-maker | Assigned business/room-booking owner |
| Decision and rationale | Do not allow overlapping, even for urgent meetings; may suggest alternatives |
| Artifacts to update | Replace RAW-03 with REQ-ROOM-04, related tests, and UI guidance |
| Status | Approved / pending decision / needs more info |

For each issue, explicitly record **impact severity**: billing, security, access control, data loss, or double-booking resources generally deserve higher priority than wording differences that do not affect behavior.

### 11.1. Role-Based Requirement Review Process

| Role | Useful Perspective |
| --- | --- |
| **Product / business owner** | User jobs, policies, exceptions, goals |
| **Tester / QA** | Verifiable outcomes, boundary data, invalid conditions, oracles |
| **Developer / architect** | Inputs, states, concurrency, integration points, technical feasibility |
| **UX designer** | Operational context, error messages, user misunderstandings |
| **Security / ops when applicable** | Authorization, privacy, availability, logging, environment limits |

Early review is usually cheaper than late discovery: clarifying requirements before implementation allows aligning design, code, tests, and documentation together. Still, **having full review signatures** does not prove requirements meet user needs; combine with **validation** in usage context.

### 11.2. Post-Clarification Traceability Matrix

| New Requirement | Decision Source | Primary Tests | Key Risks to Watch |
| --- | --- | --- | --- |
| REQ-ROOM-01 | Clarifying RAW-01, RAW-08 | TC-ROOM-01, 02, 03 | Unauthorized booking, booking inactive room |
| REQ-ROOM-02 | Clarifying RAW-04, RAW-07 | TC-ROOM-04 to 12 | Hour/duration/timezone boundary bugs |
| REQ-ROOM-03 | Clarifying RAW-02 | TC-ROOM-13, 14, 15, 22 | Overlapping schedules and concurrency races |
| REQ-ROOM-04 | Decision replacing RAW-03 | TC-ROOM-16 | Urgent meetings overwriting confirmed schedules |
| REQ-ROOM-05 | Clarifying RAW-06 | TC-ROOM-17, 18, 19 | Unauthorized cancel or cancel after start |
| REQ-ROOM-06 | Separating RAW-04 and RAW-05 | TC-ROOM-20, 21 | Confusing submission time with usage hours |

This is a **design matrix**, not certification that tests have run. In practice, add test run status, commit/build, environment, and related defects.

## 12. Impact on Test Planning and Delivery

Ambiguous or contradictory requirements create end-to-end consequences:

```mermaid
flowchart TD
    A["Initial requirements"] --> B{"Clear, complete, consistent?"}
    B -->|"Not yet"| C["Provide distinguishing scenarios & questions"]
    C --> D["Authoritative decision"]
    D --> E["Update requirements, criteria, version"]
    E --> B
    B -->|"Passed within scope"| F["Design test cases & oracles"]
    F --> G["Boundary data, states, auth, exceptions"]
    G --> H["Execute by level on specific build"]
    H --> I["Report results, defects, residual risks"]
    I --> J["Delivery decision & monitoring"]
```

### 12.1. Choosing Test Levels and Types

- **Static review:** suited for spotting qualitative words, conflicting rules, and undefined cases before code exists.
- **Unit tests:** suited for duration operators, interval overlap math, small state-transition functions.
- **Integration tests:** needed for booking API, DB, authorization, race-condition control, freeing slots on cancellation.
- **System / end-to-end tests:** verify employees can search rooms, book/cancel, and view consistent schedules in the UI.
- **Acceptance / validation:** confirm working-hour policies and booking workflows solve user needs; may require testing in real workday contexts.
- **Non-functional tests:** if latency/availability is required, clear criteria, load, and environment are needed; "quickly" is not an oracle.

**Automation** fits clarified boundaries, rules, and regressions. **Manual/exploratory testing** helps uncover usage contexts and unthought-of conditions. Neither method replaces **having agreed requirements**.

### 12.2. Risk-Based Coverage Evaluation

Test count is not the sole metric. A report can track:

| Metric | Meaning | Limitation |
| --- | --- | --- |
| **Requirement coverage** | Which requirements have linked test activities | Linking does not prove all exceptions were tested |
| **Test pass rate** | Ratio of executed tests that passed on specific build/env | Excludes unwritten scenarios; oracle might be wrong |
| **Code/branch coverage** | Code or branches executed | Does not prove time thresholds or business conditions are right |
| **Risk coverage** | High-impact scenarios have commensurate tests/evidence | Depends on thorough risk identification |
| **Open clarification issues** | How many important business questions lack decisions | 100% test pass cannot erase these open questions |

For example, **100% test pass** on "no overlapping bookings" is still insufficient if **two concurrent requests** were not tested or it was not agreed whether CANCELLED bookings block rooms. For major risks, state what remains **untested**, its impact, and who owns the decision.

### 12.3. Delivery Readiness Criteria

Before delivering a feature, know:

1. Key requirements have **authoritative sources, versions, and approvals**.
2. High-impact ambiguities/contradictions have been **resolved or explicitly risk-accepted**.
3. Acceptance criteria state **inputs, preconditions, outcomes, exceptions, and postconditions**.
4. Core tests ran on the **exact artifact/build** being delivered, with recorded data and environment.
5. Critical defects are fixed or have appropriate handling/monitoring plans.
6. User docs, limitation notices, and operational procedures reflect **agreed behavior**.

Do not mark a test **pass** just because the requirement was "unclear" and system behavior "wasn't wrong under some interpretation." Use statuses like **blocked / pending clarification** per project convention until a reliable oracle exists.

## 13. Quick Practice Workflow to Review a Requirement

You can apply the cycle **Read → Counterexample → Ask → Decide → Rewrite → Test**:

1. **Read verbatim and spot fuzzy words:** "fast," "usually," "all," "reasonable," "most recent," "when needed," "ASAP."
2. **Identify actors, data, conditions:** who, doing what, on which object, when, in what state, with what outcome?
3. **Create counterexamples:** two datasets or two situations where the requirement yields multiple interpretations.
4. **Cross-check related rules:** look for condition intersections to spot mutually exclusive outcomes.
5. **Ask neutral questions:** present options and impacts, avoiding leading questions.
6. **Record formal decisions:** approver, source, effective date, ID, and superseded requirements.
7. **Write acceptance criteria:** specific inputs and states, observable outcomes, exception rules, and postconditions.
8. **Design risk-based tests:** boundaries, authorization, bad data, states, duplicate events, and concurrency.
9. **Trace changes:** update tests, code, user docs, release notes, and risk reports.

### Quick Check Checklist for a Requirement Statement

- [ ] Terms and units have agreed definitions?
- [ ] Actor, role, and data scope are clear?
- [ ] Trigger event and preconditions are known?
- [ ] Exact boundary equality, minimum/maximum values are defined?
- [ ] Invalid, not found, expired, dependency failure cases have clear expected behavior?
- [ ] Postconditions and side effects are checkable?
- [ ] Timestamps, time zones, and performance metrics (if any) are defined?
- [ ] Before/after states and repeated/concurrent operations are considered?
- [ ] No related requirement yields conflicting outcomes in the same scenario?
- [ ] Decision-maker, ID, version, and acceptance criteria exist?
- [ ] A test oracle can be written without guessing policy?

## 14. Practice Exercises and Reference Answers

### Exercise 1 — Categorizing Issues

Given the requirements:

1. "Reports must load very fast."
2. "Allow employees to edit confirmed bookings."
3. "No one may edit confirmed bookings," while another active document states "Employees may edit confirmed bookings."
4. "Notify them when the schedule changes" in a context with creators and attendees.

**Question:** Which are ambiguous, incomplete, or contradictory? Can one sentence fall into multiple categories?

**Suggested answer:** (1) ambiguous and missing measurement metrics/load conditions; (2) missing target object, authorization, edit cutoff, and postconditions; (3) contradictory if covering the same object, state, role, and version; (4) ambiguous recipient and missing timing/notification channel. A single sentence can be both ambiguous and incomplete.

### Exercise 2 — Identifying Boundary Values

Requirement: "Each meeting lasts 15 to 120 minutes, inclusive, and must fall within 08:00–18:00 of a working day."

**Question:** Select at least six tests with clear outcomes.

**Suggested answer:**

- Duration 14 minutes → reject.
- Duration 15 minutes → valid for duration.
- Duration 120 minutes → valid for duration.
- Duration 121 minutes → reject.
- 08:00–08:15 → valid for time window.
- 07:59–08:14 → reject as before window.
- 17:45–18:00 → valid for time window.
- 17:46–18:01 → reject as past 18:00.

For each test that is "valid for one rule," concluding **booking succeeds** requires ensuring permissions, ACTIVE room, schedule state, and future time.

### Exercise 3 — Distinguishing Real Contradictions from Valid Exceptions

Rule A: "Regular users cannot view others' private calendars." Rule B: "Authorized administrators may view private calendars to resolve incidents."

**Question:** Do these two rules definitely contradict?

**Suggested answer:** Not necessarily. If "regular users" excludes "authorized administrators" and the exception's purpose/scope is defined, both rules can hold. Explicitly document permissions, usage conditions, and access limits; do not assume every employee is an exception.

### Exercise 4 — Conflict Between Two Cancellation Policies

- R1: "Cannot cancel once the meeting has started."
- R2: "Creators can cancel within 30 minutes after creating the booking."

**Question:** Provide data proving conflict and write a question for the owner.

**Suggested answer:** A meeting starts at 10:00 and was created at 09:50; the creator sends a cancellation request at 10:05. By R1 it must be rejected; by R2 it is still within 30 minutes so cancellation is allowed. Precedence must be agreed, e.g., "cancellable only before start time, even within 30 minutes of creation" if approved.

### Exercise 5 — Proposing Tests for Concurrency Bugs

REQ-ROOM-03 disallows two overlapping CONFIRMED bookings. Two employees send simultaneous requests to book room P from 09:00 to 10:00.

**Question:** Which test matters beyond unit testing the `overlaps` function?

**Suggested answer:** Integration/concurrency tests across API and DB, coordinating or issuing two concurrent requests from an empty room state, then verifying **at most one CONFIRMED booking** for that interval, responses matching contract, and no inconsistent records left behind. Tests must tie to build, data state, and transaction config.

### Exercise 6 — Rewriting a Non-Functional Requirement

Requirement: "The booking system must not be slow when many users use it."

**Task:** Propose what to ask before writing performance criteria.

**Suggested answer:** Need to know measured action (view schedule, search rooms, or create booking), concurrent user count, dataset size, environment, measurement point (API or UI), desired percentile (p95/p99), time threshold, allowable error rate, and how rejected requests are handled. Only then propose figures, get owner confirmation, build load tests, and measure in a representative environment. Do not invent thresholds and call them business criteria.

### Exercise 7 — Evaluating an "All Tests Green" Report

A team runs 60 automated tests for room booking: 60/60 pass. Yet two questions remain undecided: whether CANCELLED bookings block rooms, and whether admins can cancel started meetings.

**Question:** What can and cannot be concluded?

**Suggested answer:** You can state that **the 60 tests in the executed set passed on the recorded version/environment**. There is no basis to conclude that the two unclear behaviors are correct; do not report "all requirements complete" while questions affecting the oracle remain. Clarify policy, add/adjust tests, and assess impact and risk before delivery.

---

## Takeaways

**Ambiguous requirements** make multiple interpretations seem plausible; **incomplete requirements** leave necessary scenarios unaddressed; **contradictory requirements** demand outcomes that cannot simultaneously hold in the same circumstance. An effective detection method is **producing concrete counterexamples**, asking systematically about actor – state – time – scope – postcondition, and comparing related rules. Testers **do not decide policy in place of business stakeholders**: log questions, authoritative decisions, update specifications, write acceptance criteria with clear oracles, and select tests by risk. That way, verification checks what was agreed, validation evaluates what users truly need, and delivery carries reliable quality evidence.
