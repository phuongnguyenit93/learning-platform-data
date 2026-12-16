# Preconditions, Postconditions, and Business Rules

## Learning Objectives

After this lesson, learners can:

1. Distinguish **preconditions**, **postconditions**, and **business rules** when reading a software requirement.
2. Identify **invariants** and understand why a constraint must remain true before and after multiple operations.
3. Describe initial state, actions, outcomes, and data impacts in testable language.
4. Translate conditions into positive, negative, boundary-value, and concurrency test cases.
5. Write clear acceptance criteria, identify test oracle sources, and record sufficient evidence for conclusions.

## 1. Why Separate the Three Concepts?

A requirement is often phrased briefly: "Customers can book a vehicle maintenance appointment if slots are available." This sentence does not specify:

- Must the booker be logged in? Does the vehicle need to belong to their account?
- Is "slots available" determined when opening the screen, clicking the button, or when the server persists the transaction?
- What booking code must a successful booking return, and how are slot counts updated?
- If slots fill up between viewing the schedule and confirming, how does the system respond?
- If the customer clicks twice or the network drops the response, are two appointments created?

If a tester only writes one test case—"open page, pick time, click book"—they can miss the most critical parts: **system state before the action, the policy governing the action, and what the system must guarantee afterward**.

The three concepts help divide the questions:

| Concept | Core Question | Example |
| --- | --- | --- |
| **Precondition** | Before the operation starts, what state or condition must hold? | Customer is logged in; vehicle is active; time slot is published. |
| **Business rule** | What policy decides whether the operation is accepted, rejected, or how it is processed? | Each time slot accepts at most 2 vehicles. |
| **Postcondition** | After the operation finishes, what state, data, and outcome must hold? | One confirmed appointment exists; used slots increase by exactly one; booking code returned. |

These concepts are related but not interchangeable. Business rules can dictate necessary conditions before an operation and define postconditions for each branch. A precondition can also describe data state needed to execute a test case, though not every precondition is a business policy.

## 2. Running Scenario: Vehicle Maintenance Booking

We construct a small example of a garage booking system. The rules below are **assumptions confirmed by the product owner for this lesson**, not universal regulations for every garage.

### 2.1. Context and Vocabulary

- Customers log in and select a vehicle from their account's vehicle list.
- The garage publishes intake time slots. Each slot has a maximum capacity of **2 confirmed appointments**.
- An appointment has status: **PENDING**, **CONFIRMED**, **CANCELLED**, or **REJECTED**.
- Capacity is counted from the number of **CONFIRMED** appointments in the slot. **CANCELLED** and **REJECTED** appointments do not occupy capacity.
- The server is the authoritative time source. All timestamps in the example use the **Asia/Ho_Chi_Minh** time zone.

The rules:

| Code | Business Rule |
| --- | --- |
| BR-01 | Only logged-in accounts with active vehicles belonging to that account may request a booking. |
| BR-02 | The time slot must be published by the garage and its start time must be **after the current server time**. |
| BR-03 | Each time slot has at most **2 CONFIRMED appointments**. Once full, new requests must be rejected. |
| BR-04 | Cancellations are accepted only if received by the server **at least 2 hours before the start time**. Exactly at the 2-hour mark is still permitted. |
| BR-05 | Resending the same booking request with the same **request_id** must not create an additional appointment; the system returns the result of the initial processing. |

### 2.2. Journey of a Booking Request

~~~mermaid
flowchart TD
    A["Customer sends booking request"] --> B{"Valid account and vehicle belongs to account?"}
    B -->|"No"| X["Reject: ineligible"]
    B -->|"Yes"| C{"Slot published and in the future?"}
    C -->|"No"| Y["Reject: invalid slot"]
    C -->|"Yes"| D{"Capacity available during transaction?"}
    D -->|"No"| Z["Reject: slot full"]
    D -->|"Yes"| E["Create one CONFIRMED appointment"]
    E --> F["Return booking code and confirmation details"]
~~~

The diagram shows the main branches, without covering all technical errors like timeouts, database failures, or request retries. Those cases must be specified separately in postconditions and test cases.

## 3. Preconditions

**Preconditions** describe the state or assumptions required before an operation executes so that the operation is meaningful and evaluable. In requirement documents and test cases, preconditions typically include account state, prepared data, access permissions, configuration, and initial object states.

For example, preconditions for a successful booking test case:

1. Customer **CUST-101** is logged in with an active session.
2. Vehicle **CAR-201** belongs to **CUST-101** and has status **ACTIVE**.
3. Time slot **SLOT-301** is published by the garage and starts after the current time.
4. The slot currently has 1 **CONFIRMED** appointment, out of a maximum capacity of 2.
5. No other in-flight booking request alters the slot state while preparing the case.

When writing preconditions, use verifiable states. "Suitable customer" is vague; "active account with booking permission, vehicle belongs to the account, and vehicle is ACTIVE" can be verified.

### 3.1. Test Case Preconditions Differ from Business Rules

This is the easiest point to confuse. In a successful booking TC, "slot has space" is a needed initial state. However, BR-03 is the policy stipulating the garage accepts at most two confirmed appointments.

When designing a TC for rejection due to full capacity, we intentionally prepare the state **2/2 confirmed appointments**. That state does not satisfy conditions for successful booking, yet it is valid setup data to verify the rejection branch under BR-03.

| Aspect | Used in Successful Booking Case | Used in Full-Capacity Rejection Case |
| --- | --- | --- |
| Initial state | 1/2 confirmed appointments | 2/2 confirmed appointments |
| Preconditions to execute case | Account, vehicle, slot, and environment prepared | Account, vehicle, and slot prepared; slot intentionally full |
| Rule verified | BR-01, BR-02, BR-03 | BR-03 |
| Expectation | Add exactly one confirmed appointment | Reject and do not increase confirmed appointment count |

If "slot has available space" is written as a blanket precondition for all booking cases, testers might inadvertently exclude the very full-slot situation needing verification.

### 3.2. Common Types of Preconditions

- **Identity and permission preconditions:** logged in, holds appropriate role, owns target object.
- **Data preconditions:** active vehicle, existing order, account has balance, profile created.
- **State preconditions:** appointment is **CONFIRMED**, ticket is **OPEN**, slot has capacity.
- **Time preconditions:** within enrollment window, before start time, session unexpired.
- **Environment preconditions:** dependent services running, test data isolated, server clock controllable.

Do not lump everything into one long sentence. Separating into independent conditions simplifies data prep, eases root-cause isolation when blocked, and makes bugs reproducible.

### 3.3. Preconditions Are Not Always Conditions the System May Trust

A test case may assume an account is logged in to focus on testing capacity rules. Yet the system must still authenticate permissions server-side; it cannot rely solely on hiding a UI button when users are logged out.

Similarly, a tester can prepare an available slot, yet at request receipt time, the server must re-check capacity. State can change between when the user opened the page and when they confirmed. A test case's precondition describes the **starting point**, not a guarantee that the state stays unchanged throughout the operation.

## 4. Postconditions

**Postconditions** describe what must be true after the operation completes, considering either the defined success branch or failure branch. Postconditions can address:

- Object state: appointment transitions to **CONFIRMED**.
- Created, updated, or preserved data: exactly one appointment record exists.
- Value relationships: confirmed count increases from 1 to 2, never exceeding capacity.
- Returned result: booking code, slot details, and status present.
- External side effects: confirmation notification queued or sent, if required.
- Rejection branch: no new confirmed appointment, capacity unchanged, appropriate rejection reason returned.

Postconditions must specify **when** they are evaluated. With asynchronous processing, an API response may return **PENDING** before the task completes; completion time, final state, and wait limits must be defined. Do not expect synchronous results unless system design commits to them.

### 4.1. Postconditions of the Success Branch

For a valid booking request when the slot has one seat left:

1. Exactly one new appointment exists linked to the selected customer, vehicle, and slot.
2. The appointment has status **CONFIRMED**.
3. The slot's **CONFIRMED** count increases by exactly one, from 1 to 2.
4. No slot exceeds capacity.
5. Response contains a unique booking code and data consistent with the persisted record.

### 4.2. Postconditions of the Rejection Branch

For a request when the slot is already at 2/2 capacity:

1. No new **CONFIRMED** appointment is created for this request.
2. **CONFIRMED** count remains 2.
3. No false successful booking code is returned.
4. Response indicates the slot is full per API contract or agreed UI message.

"No new appointment created" does not mean the system writes zero data whatsoever: it may record audit logs, request history, or a rejection record. What must be asserted is **no business side effect violating the rule**, such as adding a confirmed appointment or occupying extra capacity.

### 4.3. Postconditions When Technical Errors Occur

Suppose the server crashes while persisting an appointment. Requirements must define a safe behavior:

- Transaction not committed: no new confirmed appointment and capacity unchanged.
- Transaction committed but response lost: when resending with the same **request_id**, the system returns the first outcome without creating a second appointment.
- Indeterminate state due to dependency error: return intermediate state or error per contract; do not report success without commit evidence.

This is why postconditions must be defined for success, business rejection, and technical errors. Describing only the happy path leaves testers unsure how data must remain intact when an operation fails mid-way.

## 5. Business Rules

A **business rule** is a policy or constraint derived from organizational operations, domain logic, or user agreements. Rules determine what the system is allowed to do, under which conditions, and how exceptions must be handled.

A good rule has:

- Stable code or identifier, e.g., **BR-03**.
- Business owner or approval source.
- Clear applicable conditions and scope.
- Outcomes when conditions hold and when they fail.
- Relevant data, timestamps, and time zones if applicable.
- Verification method or acceptance criteria.

For example, BR-03 "each time slot has at most two confirmed appointments" must clarify counting: count only **CONFIRMED**, exclude **CANCELLED** and **REJECTED**. Without definition, two teams could write different calculations and both think they are right.

### 5.1. Business Rules Differ from Implementation Details

| Business Rule | Implementation Details That May Vary |
| --- | --- |
| Slot must not exceed 2 confirmed appointments. | Using transactions, row locks, database constraints, or an appropriate orchestration mechanism. |
| Cancellable if at least 2 hours remain before start time. | How the server reads time, date-time libraries, and API payload structure. |
| Resending same **request_id** creates no duplicate appointment. | Idempotency table, unique key, cache, or storing request results. |

Testers need to verify required behavior without tying expectations to a specific code structure unless a separate technical requirement mandates it. Multiple implementations can satisfy the same rule; conversely, a seemingly reasonable implementation can violate policy.

### 5.2. A Rule Can Appear at Multiple Points in the Flow

BR-03 may appear on the UI by hiding full slots, at the API by rejecting requests, and at the data tier by preventing transactions from exceeding capacity. These three points serve one rule, yet checking one point does not automatically prove the others are right.

For example:

- UI showing "Full" is evidence of what users see.
- API rejecting requests is evidence of service behavior.
- Stored data having exactly two confirmed appointments is evidence of business state after the action.

Concluding on BR-03 requires selecting observation points strong enough to prove what the rule promises.

## 6. Invariants: What Must Always Hold True

An **invariant** is a condition that must hold across all valid states of a system or an object. Invariants are usually broader than a single operation's postcondition: every successful operation must keep the system satisfying the invariant.

In the booking example:

- **0 <= confirmed_count(slot) <= 2**.
- One **request_id** does not map to multiple confirmed appointments.
- One booking code identifies a single unique appointment.
- **CANCELLED** appointments are not counted toward occupied seats.

Distinguish by questions:

| Concept | Question Scope |
| --- | --- |
| Precondition | Before this specific operation, what state is needed? |
| Postcondition | After this specific operation, what must hold true? |
| Business rule | What policy governs the decision or outcome? |
| Invariant | Across all valid state transitions, what must never be violated? |

BR-03 and the capacity invariant are closely linked. BR-03 states the policy of accepting at most two appointments; the invariant **confirmed_count <= 2** states the state property that must always hold. One rule can translate into multiple technical invariants or test criteria.

## 7. Modeling Operations with Precondition – Action – Postcondition

A concise way to express a test case:

**Given (precondition):** valid customer, active vehicle, published slot with one confirmed appointment.

**When (action):** customer submits a booking request for that slot.

**Then (postcondition):** exactly two confirmed appointments exist, the new one has a unique code, response succeeds; capacity does not exceed two.

This format helps check whether all three parts are present. However, Given–When–Then does not replace defining business rules, data, and oracles. If "valid time slot" is undefined elsewhere, Given remains ambiguous.

### 7.1. Acceptance Criterion Example for Success Branch

~~~gherkin
Feature: Book vehicle maintenance appointment

Scenario: Book the last slot of a time window
  Given customer CUST-101 is logged in
  And vehicle CAR-201 belongs to CUST-101 and has status ACTIVE
  And time slot SLOT-301 is published and in the future
  And SLOT-301 currently has exactly 1 CONFIRMED appointment
  When CUST-101 submits a booking request for CAR-201 at SLOT-301
  Then the system creates exactly 1 new CONFIRMED appointment
  And the CONFIRMED appointment count of SLOT-301 equals 2
  And the response contains a unique booking code
~~~

### 7.2. Acceptance Criterion Example for Rejection Branch

~~~gherkin
Scenario: Reject additional booking when time slot is full
  Given customer CUST-102 is logged in
  And vehicle CAR-202 belongs to CUST-102 and has status ACTIVE
  And time slot SLOT-302 is published and in the future
  And SLOT-302 currently has exactly 2 CONFIRMED appointments
  When CUST-102 submits a booking request for CAR-202 at SLOT-302
  Then the system rejects because the slot is full
  And creates no new CONFIRMED appointment
  And the CONFIRMED appointment count of SLOT-302 remains 2
~~~

### 7.3. Decision Table for Booking Rules

Decision tables show condition combinations and outcomes without long prose paragraphs:

| Condition | Case A | Case B | Case C | Case D |
| --- | --- | --- | --- | --- |
| Account logged in | Yes | Yes | Yes | No |
| Vehicle belongs to account & ACTIVE | Yes | Yes | No | Don't care |
| Slot published, in future | Yes | Yes | Yes | Yes |
| Current CONFIRMED count | 1 | 2 | 1 | 1 |
| Outcome | Accept | Reject: full | Reject: invalid vehicle | Reject: unauthenticated |
| Business postcondition | Increase to 2, code returned | Keep 2, no new booking | Capacity unchanged | Capacity unchanged |

"Don't care" means later conditions do not alter the outcome in that case; it does not mean the system may skip security checks. Decision tables help review branches, but must be supplemented with boundary values, timing, technical errors, and concurrency combinations when risk warrants.

## 8. Translating Conditions into Test Cases

### 8.1. Core Test Case Set

Each case below uses independent data or resets to the exact state before running. All timestamps use server clock.

| ID | Initial State / Preconditions | Action | Expected Postcondition |
| --- | --- | --- | --- |
| TC-01 | Valid customer, ACTIVE vehicle, future slot with 0/2 bookings | Book | One CONFIRMED appointment; capacity 1/2; code returned. |
| TC-02 | Valid customer, ACTIVE vehicle, future slot with 1/2 bookings | Book | One new CONFIRMED appointment; capacity 2/2. |
| TC-03 | Valid customer, ACTIVE vehicle, future slot with 2/2 bookings | Book | Reject; stays 2/2; no new booking. |
| TC-04 | Unauthenticated account or expired session | Send booking request | Reject authentication; no booking created. |
| TC-05 | Logged-in customer, vehicle not owned or not ACTIVE | Book | Reject per BR-01; no booking created. |
| TC-06 | Unpublished slot or start time not in future | Book | Reject per BR-02; no booking created. |
| TC-07 | Slot 1/2; two valid customers submit concurrently | Send two requests competing for last spot | Only one new booking confirmed; final state exactly 2/2. |
| TC-08 | One request persisted successfully but response lost | Resend same **request_id** | Return original outcome; only one booking and one confirmation code. |
| TC-09 | CONFIRMED booking starting in exactly 2 hours | Send cancel request | Cancel succeeds; status CANCELLED; one spot freed. |
| TC-10 | CONFIRMED booking starting in 1 hour 59 minutes 59 seconds | Send cancel request | Reject; booking stays CONFIRMED; spot still counted. |

TC-07 must send truly concurrent requests at the contention point. If the second request only goes out after the first finishes, it checks sequential execution and fails to verify last-spot contention. TC-08 must preserve the exact **request_id**; changing the ID tests a different request and does not prove idempotency.

### 8.2. Boundary Value Testing for Time Rules

BR-04 allows cancellation when **at least 2 hours** remain. Values near the boundary:

| Time Remaining When Server Receives Request | Expected Outcome |
| --- | --- |
| 2 hours 00 minutes 01 second | Allow cancellation |
| 2 hours 00 minutes 00 seconds | Allow cancellation |
| 1 hour 59 minutes 59 seconds | Reject cancellation |

Clarify whether "time remaining" is calculated at server **receipt** time or user click time. In this lesson, BR-04 chose server receipt time. If real requirements omit this, it is a question for the product owner before concluding PASS/FAIL.

For BR-02, "starts after current time" means a start time equal to the current server time must be rejected. When testing, use a simulated clock or controlled timestamps; uncontrolled wall-clock time can make boundary cases non-reproducible.

## 9. Writing a Test Case Detailed Enough to Reproduce

**TC-03 — Reject booking when time slot is full**

| Field | Content |
| --- | --- |
| Objective | Verify BR-03: do not create a third confirmed appointment in a slot with capacity 2. |
| Preconditions | Customer **CUST-102** logged in; vehicle **CAR-202** owned and ACTIVE; slot **SLOT-302** published, starting in future; slot has exactly 2 CONFIRMED bookings. |
| Data | One new booking request, **request_id=REQ-9003**; customer and vehicle have no existing booking in this slot. |
| Steps | (1) Read initial CONFIRMED count; (2) submit booking request; (3) record response; (4) re-read booking status and slot availability from authorized data source. |
| Expected result | API/UI indicates full slot per contract; no new CONFIRMED booking; count remains 2; no false success booking code returned. |
| Observation points | Service response, list of confirmed bookings, slot status. |
| Evidence | Case ID, request ID, timestamp, initial data, response, post-action data, and environment version. |
| PASS criteria | All expected conditions hold and preconditions were verified. |

If the UI shows "Full" yet post-action data reveals a third booking, the case must **FAIL**. If data inspection is unavailable and the requirement demands proving actual capacity, current evidence is insufficient to PASS; add verification hooks or record BLOCKED/inconclusive per workflow.

## 10. Test Oracle, Traceability, and Change Management

### 10.1. Choosing Sources to Determine Right/Wrong

Sources to determine expected results (test oracles) can be:

- Approved business rules, such as BR-01 through BR-05.
- Acceptance criteria agreed upon with the product owner.
- API contracts specifying response codes, schemas, and errors.
- State stored in an authoritative data source.
- Independent calculations or user observation when requirements involve experience.

Do not use the tested output itself as the sole source for expectations. For example, slot counts in the UI could be cached; proving actual capacity requires checking authoritative server-side state.

### 10.2. Traceability Table

| Need | Rule | Key Preconditions | Key Postconditions | Test Cases |
| --- | --- | --- | --- | --- |
| Customer books valid slot | BR-01, BR-02 | Valid account, vehicle, slot | Booking CONFIRMED with code | TC-01, TC-02 |
| Do not exceed capacity | BR-03 | Slot at 1/2, 2/2, or contended | Booking count never exceeds 2 | TC-02, TC-03, TC-07 |
| No duplicate booking on retry | BR-05 | First request committed, response lost | One booking, same code on retry | TC-08 |
| Cancel only before cutoff | BR-04 | Booking CONFIRMED; controlled clock | CANCELLED or kept CONFIRMED | TC-09, TC-10 |

Traceability shows which rules lack cases, which cases haven't run, and which results lack strong evidence. It also supports impact assessment when rules change: if capacity changes from 2 to 3, TC-02/03/07 and related oracles all need review.

### 10.3. When Rules Change, Update Both Preconditions and Postconditions

Suppose the product owner raises BR-03 from max 2 bookings to max 3 bookings. Do not edit just one number in documentation:

1. Update approved rules and acceptance criteria.
2. Review setup data: the "last remaining spot" case changes from 1/2 to 2/3.
3. Review postconditions: success reaches 3/3, full branch stays at 3/3.
4. Update test cases, test data, expected results, and invariant checks.
5. Identify bug reports, automated suites, or operational guides relying on the old limit.

Changing test expectations without updating the requirement source creates two conflicting "truths." Every change needs an owner, version, and decision trail.

## 11. Common Mistakes When Describing Conditions

| Wording or Practice | Problem | Improvement |
| --- | --- | --- |
| "Valid user" | Does not specify login, permissions, and required data state. | State each verifiable condition. |
| "Booking succeeds" | Does not describe post-action state, data, and response. | State CONFIRMED status, booking code, slot count, and observation points. |
| "If slots remain, can book" | Capacity, counting method, and check timing undefined. | Write concrete BR, e.g., max 2 CONFIRMED bookings at commit time. |
| Using "slots available" as precondition for all cases | Removes full-slot branch from test scope. | Prepare different states per each case's goal. |
| Checking only UI "Full" message | Does not prove business data wasn't wrongly modified. | Cross-check API and persisted state when needed. |
| Ignoring error and rejection branches | Unclear whether partial data gets written. | Describe postconditions for every branch, including failures. |
| Not recording time / time zone | Time boundary cases hard to repeat, causing flaky results. | Use controlled server time and record time zone. |
| Mixing same request ID and new requests | Fails to distinguish retry from new action. | Clearly specify request identifier and case goal. |

## 12. Practice Exercises

### Exercise 1 — Classify the Statements

Classify each statement as precondition, business rule, postcondition, or invariant:

1. Customer is logged in before sending the request.
2. One time slot has at most two confirmed appointments.
3. After successful booking, the system returns a booking code.
4. The confirmed appointment count of every slot always stays between 0 and capacity.
5. The time slot is published by the garage and starts in the future.

**Self-check hint:** (1) precondition; (2) business rule; (3) postcondition; (4) invariant; (5) precondition of the success case and simultaneously a condition governed by BR-02.

### Exercise 2 — Spot Ambiguities

Requirement states: "Customers can cancel appointments before appointment time." List at least four questions to clarify before designing test cases.

**Self-check hint:** How long before appointment time? Is cancelling at the exact mark allowed? Is timing measured at button click or server receipt? Which booking statuses can be cancelled? Does cancelling free the spot immediately? How are duplicate requests handled?

### Exercise 3 — Write Preconditions and Postconditions

For a successful booking TC on a 1/2 slot, write three verifiable preconditions and three observable postconditions.

**Self-check hint:** Preconditions may include logged-in account, ACTIVE vehicle owned by account, published slot with 1/2 bookings. Postconditions include exactly one new CONFIRMED booking, booking count increases to 2, response contains booking code matching persisted record.

### Exercise 4 — Interpret Results

A test sends a request when the slot is full. The API returns error "Full," but persisted data shows a third CONFIRMED booking appeared. What is the conclusion?

**Self-check hint:** **FAIL** per BR-03 and rejection-branch postconditions. UI/API reporting rightly is insufficient if business state violated capacity. Collect request ID, before/after states, timestamp, and the new record to investigate.

### Exercise 5 — Check Boundary Timestamps

BR-04 permits cancellation if at least 2 hours remain. List three timestamps to test and their expectations.

**Self-check hint:** 2 hours 00 minutes 01 second: allow; exactly 2 hours: allow; 1 hour 59 minutes 59 seconds: reject. All calculated when the server receives the request.

## Takeaways to Apply

When designing a test case, clearly describe **pre-operation state**, **governing rule**, **performed action**, and **post-operation state**. Preconditions help set up the right scenario; business rules determine required behavior; postconditions state observable evidence; invariants protect correctness across multiple operations.

A case can only be reliably evaluated when expectations have a clear basis, data and timestamps are reproducible, and observation points are strong enough to prove what needs testing. That is the foundation for turning requirements into executable test cases, analyzing results, and controlling software quality.
