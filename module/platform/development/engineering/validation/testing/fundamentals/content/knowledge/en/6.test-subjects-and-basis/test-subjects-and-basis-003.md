# Test Basis: Requirements, Contracts, Models, and Documentation

## 1. Testing Requires a Basis: "Correct" According to What?

Suppose you test a meeting room booking feature. A user selects Room A from 09:00–10:00, and the system displays **Booking successful**. Can you conclude the feature works properly?

Not yet. You need to know: was the room actually available; who is permitted to book; what rule governs overlapping schedules; which timezone the displayed time uses; whether the action actually persisted a record; and how the system must respond if two people book simultaneously. **You cannot reliably judge right or wrong without first establishing the basis used to compare actual behavior.**

In the **Test Subjects and Basis** chapter of module **VALIDATION_TESTING_FUNDAMENTALS**, this lesson focuses on the **test basis** — the source of information that helps testers determine *what to test* and *what determines an acceptable result*. Key sources include requirements, contracts, models, and related documentation.

After this lesson, you can:

1. Distinguish **test object**, **test basis**, **test condition**, **test case**, **test oracle**, and **test evidence**.
2. Identify suitable basis sources across functional/non-functional requirements, API contracts, data structures, state models, architecture, and business documentation.
3. Turn a clearly versioned basis into verifiable conditions, data, actions, and expected results.
4. Handle ambiguous, incomplete, or conflicting requirements without fabricating expected results.
5. Establish bidirectional traceability across basis, risks, test cases, defects, and quality decisions.
6. Choose manual/automated tests, test levels, and depth based on the basis source and residual risk.

**Running scenario:** an enterprise meeting room booking service with a web UI and API. Rules, responses, and thresholds in this lesson are **assumptions agreed solely for the learning example**, not a real product's contract.

## 2. What Is a Test Basis, and How Does It Differ from a Test Object?

### 2.1. Concept and Role

A **test basis** is the body of information used as the foundation for analyzing, designing, and evaluating tests. A basis may be approved documents, models, regulations, technical contracts, confirmed business examples, or other appropriate sources. It does not have to be a single file, nor must it be written as lengthy prose.

The test basis helps answer:

- **What is the feature expected to do?** Example: prevent double-booking a room already in use.
- **Which conditions alter behavior?** Example: another account booking concurrently.
- **What do system interfaces commit to?** Example: API returns code 409 for an occupied slot.
- **What data and states are valid?** Example: start time must precede end time.
- **Which quality requirements must be measured?** Example: response time under agreed load.
- **What is out of scope?** Example: the current version does not yet support recurring bookings.

### 2.2. Terminology That Must Not Be Confused

| Concept | Question answered | Room-booking example |
| --- | --- | --- |
| **Test object** | Which part of the system is being checked? | Overlap-checking function, booking API, web UI, schedule persistence service |
| **Test basis** | Based on what information do we define what is right? | Rule that one room has at most one Confirmed booking at a given time |
| **Test condition** | Which aspect/property needs verification? | No two Confirmed bookings overlap for the same room |
| **Test case** | Which specific data and actions are run, and what is expected? | Two accounts submit requests for Room A at 09:00–10:00 nearly simultaneously |
| **Test procedure/script** | How and in what sequence is the case executed? | Seed room, send requests, wait for completion, query final state |
| **Test oracle** | Why is the expected result considered right? | Room capacity rule and locked API contract |
| **Test evidence** | What was observed on which build and environment? | Responses, request IDs, DB state, timestamps, logs, assertion outcomes |

**Key takeaway:** the test basis often **contains or points to information serving as an oracle**, yet not every line of documentation is a complete oracle. A user story might say "fast and convenient room booking" — that provides direction, yet is insufficient to determine which response time passes.

### 2.3. Chain from Basis to Evidence

~~~mermaid
flowchart TD
    A["Test basis: requirements, contracts, models, docs"] --> B["Clarify rules and risks"]
    B --> C["Test conditions to verify"]
    C --> D["Test cases: input, state, steps, expected"]
    D --> E["Test procedure: run on build and environment"]
    E --> F["Actual result and test evidence"]
    F --> G{"Compare against valid oracle"}
    G -- "Matches" --> H["Pass within tested scope"]
    G -- "Diverges" --> I["Fail and investigate defect"]
    G -- "Insufficient conditions" --> J["Blocked / request clarification"]
~~~

**Pass** here does not prove the product has zero defects: it only shows that the executed checks satisfied expected results derived from a valid basis under those execution conditions.

## 3. Requirements Are a Key Group of Test Basis

### 3.1. Common Requirement Forms

| Basis form | Typical contents | What can be derived for testing |
| --- | --- | --- |
| **Business goals** | Why the product exists, expected value | Meaningful scenarios and risks, validation criteria |
| **User story / use case** | Who does what, in which context and for what goal | Main flows, alternate flows, pre/postconditions |
| **Acceptance criteria** | Conditions required for a story to be accepted | Concrete test conditions and business expected results |
| **Functional requirements** | Input rules, permissions, states, calculations, error handling | Valid, invalid, boundary, and state-transition cases |
| **Non-functional requirements** | Performance, reliability, security, usability, accessibility | Load measurements, recovery, authorization, keyboard, usability tests |
| **Data rules** | Value domains, uniqueness, relationships, integrity | Constraint tests, duplicate data, consistency checks |
| **Applicable regulations/policies** | Obligations or limits the product must meet | Compliance checks per confirmed version and context |

Requirements may appear in tickets, acceptance criteria, BRD/SRS documents, recorded meetings, backlogs, or approved design decisions. **Where something is stored does not make it automatically accurate**: check version, approval status, and authorized owners.

### 3.2. Testable Requirements Must Be Specific Enough

Compare two statements:

> "The system allows fast room booking without double-booking."

This states intent yet lacks evaluation criteria. Refine it into example requirements:

- **REQ-01:** For a room with capacity for one meeting at a time, at most one booking in **Confirmed** state may occupy any given time interval.
- **REQ-02:** If a new interval overlaps an existing Confirmed booking in the same room, the service rejects the request and creates no additional Confirmed booking.
- **REQ-03:** At a reference load of 50 concurrent virtual users for 10 minutes in the designated performance environment, the **p95 response time** of the booking API must not exceed 2 seconds; error rate is measured and reported separately.

REQ-03 uses **illustrative threshold assumptions for the example**. In a real project, lock down load, data, percentile, measurement method, counted error statuses, and environment before using it as Pass/Fail criteria.

### 3.3. Elements to Clarify Before Writing Expected Results

- **Object and scope:** which rooms, which accounts, which organization, which product version?
- **Preconditions:** room available, authenticated permissions, initial order/booking state.
- **Core rules:** valid times, occupancy rules, precedence rules.
- **Exceptions:** no availability, lost connectivity, missing or invalid data.
- **Outputs:** messages, status codes, record counts, stored data, post-action state.
- **Boundaries and units:** 08:00–18:00 in which timezone; is the end timestamp inclusive?
- **Confirmation authority:** who holds authority to resolve ambiguities?

An unclear requirement remains an **input for analysis**, yet should never be arbitrarily turned into expected results that label actual behavior a defect when it differs from personal assumptions.

## 4. Technical Contracts as Test Basis at System Boundaries

### 4.1. What Does an API Contract Specify?

An **API contract** can specify:

- Paths, methods, path/query/header parameters.
- Authentication and authorization requirements.
- Request/response structures, data types, required fields, enums.
- Status codes and business error codes.
- Retry, idempotency, timeout, and protocol versioning rules.
- Size limits, pagination, date-time formats.
- Compatibility behavior across client and server versions.

For example, the contract may specify **POST /v1/bookings** with fields `roomId`, `startAt`, `endAt`, and header `Idempotency-Key`. If `roomId` is missing, the system must reject it as specified; if the room is taken, it must return the conflict response per contract.

### 4.2. Schemas Verify Shape; Business Rules Verify Meaning

An illustrative request:

~~~json
{
  "roomId": "ROOM-A",
  "startAt": "2027-03-05T09:00:00+07:00",
  "endAt": "2027-03-05T10:00:00+07:00"
}
~~~

A schema can verify `roomId` is a non-empty string and `startAt`/`endAt` are date-time strings in the specified standard. Yet **matching schema does not mean matching business rules**:

- `endAt` must follow `startAt`.
- Booking hours must fall within allowed hours.
- The room must exist and be bookable.
- The interval must not overlap a Confirmed booking.
- The caller must be authorized to act on that room/organization.

Therefore, **combine technical contract basis with business basis**. An API test checking only HTTP 201 does not prove the final booking state is right.

### 4.3. Illustrative API Contract Table

Throughout the examples below, the team assumes the following is agreed:

| Situation | Response contract | What to verify |
| --- | --- | --- |
| First valid booking creation | **201 Created**, returns `bookingId`, `status=CONFIRMED` | Exactly one valid booking persisted |
| Resending **same key and same payload** for same user | **200 OK**, returns previous `bookingId` | No additional booking created |
| Reusing same key with different payload | **409 Conflict**, error code `IDEMPOTENCY_KEY_REUSED` | No unexpected booking created or modified |
| Room occupied in overlapping slot | **409 Conflict**, error code `SLOT_UNAVAILABLE` | No additional Confirmed booking created |
| Invalid data per time rules | **422 Unprocessable Content**, error code `INVALID_TIME_RANGE` | Data remains unchanged |
| Account unauthorized to cancel another's booking | **403 Forbidden** per example contract assumption | Does not cancel or modify another's booking |

In other projects, APIs may return different codes or structures. **The status codes here are conventions of the example contract, not universal rules every service must copy identically.**

### 4.4. Contract Testing and End-to-End Testing Complement Each Other

- **Contract testing:** verifies provider and consumer interact per the agreed interface, including structure and documented behaviors.
- **Integration testing:** tests components interacting in a real or near-real integrated configuration.
- **System/end-to-end testing:** evaluates how a complete user flow behaves, covering UI, API, data, and dependencies.

A contract test passing against mocks **does not prove** external services in real environments handle timeouts, errors, data, or event ordering identically to mocks. Conversely, a happy-path end-to-end flow passing does not ensure every error code is honored.

## 5. Models as Test Basis for Identifying States and Transitions

### 5.1. Why Are Models Needed Alongside Requirements?

Prose requirements easily omit branches. Models help visualize:

- **States:** Draft, Confirmed, Cancelled.
- **State transitions:** which actions are valid and which are rejected.
- **Data relationships:** rooms, bookings, bookers, ownership.
- **Data flows:** requests passing through API, booking service, DB, notification system.
- **Concurrency:** how two requests reading "available" concurrently can race.

A model serves as test basis when it **aligns with locked requirements**. If a model is unapproved or conflicts with business rules, log open questions rather than treating the diagram as absolute truth.

### 5.2. Room-Booking State Model

For the example:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Confirmed: Valid booking created
    Draft --> Draft: Invalid data / slot unavailable
    Confirmed --> Confirmed: Retry same key / no extra booking
    Confirmed --> Cancelled: Owner cancels before cutoff
    Confirmed --> Confirmed: Unauthorized cancel or past cutoff
    Cancelled --> Cancelled: View cancelled booking
~~~

Remember that `Draft` in the diagram may only be a **UI-side state**, not necessarily a persisted DB record. If the real design has no Draft state, tests must use the actual states defined by the system.

A useful model enables deriving **valid state-transition tests** and **invalid state-transition tests**:

| Prior state | Event | Expected result per model |
| --- | --- | --- |
| Draft | Valid room booking | Confirmed |
| Draft | Book occupied slot | No Confirmed created |
| Confirmed | Resend same key and payload | Same Confirmed booking |
| Confirmed | Owner cancels early enough | Cancelled |
| Confirmed | Non-owner requests cancel | Remains Confirmed, rejected |
| Confirmed | Cancel past cutoff | Remains Confirmed, rejected |
| Cancelled | View details | Shows cancelled booking, does not re-occupy slot |

### 5.3. Time Models Help Design Boundary Tests

Suppose the example rules state:

- Rooms can be booked from **08:00 to 18:00 Asia/Ho_Chi_Minh**.
- Earliest allowed start is 08:00; latest allowed end is 18:00.
- Booking intervals are represented as **[startAt, endAt)**: inclusive of start, exclusive of end.
- Valid duration is **30 to 120 minutes**, inclusive at both boundaries.
- Owners may cancel when **start time is at least 120 minutes from current time**, measured in absolute instants.

With half-open intervals [start, end), booking A from **09:00–10:00** and booking B from **10:00–11:00** **do not overlap**. If B starts at **09:59:59**, the two bookings overlap.

Checking cancellation for a 10:00 start time on the same day:

| Cancel request time (Vietnam time) | Time remaining before start | Expected |
| --- | --- | --- |
| 07:59:59 | 120 minutes 1 second | Allowed |
| **08:00:00** | **120 minutes** | **Allowed** |
| **08:00:01** | **119 minutes 59 seconds** | **Rejected** |

Illustrative thresholds help identify boundary cases. To execute them, tests must control the clock or supply simulated time cleanly without mutating shared clocks that interfere with other tests.

### 5.4. Data and Architecture Models Are Also Test Basis

An assumed conceptual data model contains entities:

- `Room(roomId, name, capacity)`
- `Booking(bookingId, roomId, ownerId, startAt, endAt, status)`
- `IdempotencyRecord(ownerId, key, payloadFingerprint, bookingId)`

This is a **conceptual model**, not a mandatory implementation schema. It suggests test conditions:

- `roomId` must reference an existing room.
- Each booking belongs to one identified owner.
- Multiple retries with the same key/payload do not create multiple bookings.
- Final booking state must remain consistent with API results.
- Overlap checks must evaluate room and time range, including concurrent requests.

Testing data design goes beyond column types: **business invariants under concurrent updates** may require integration tests against a real database.

## 6. Documentation and Other Sources Can Also Serve as Test Basis

### 6.1. Not Limited to Specifications Titled "Requirements"

| Source | Example content | How to use | Caution needed |
| --- | --- | --- | --- |
| **Architecture docs** | API flows, queues, caches, service boundaries | Choose test levels and observation points | Diagrams may lag behind code |
| **UI design / prototypes** | Screen states, messages, journeys | Test UI and interactions | Mockups do not prove user needs |
| **User guides / ops docs** | Usage procedures, user expectations | Confirm workflows and spot doc drift | Old guides may document outdated behavior |
| **Security & auth policies** | Roles, resource permissions | Generate access-control and audit tests | Verify version and applicability scope |
| **Standards / regulations** | Obligations or criteria to satisfy | Identify compliance checks | Cross-check official text and consult specialists when needed |
| **Partner contracts** | Interfaces, deadlines, error states | Integration, contract, SLA testing | Sandboxes may differ from production |
| **Defect & incident history** | Past failures, causes, risky areas | Prioritize regression and exploratory tests | Old incidents do not automatically define current right behavior |
| **Logs / telemetry** | Flow frequencies, latencies, error rates | Pick representative scenarios and risks | Logs are **observed evidence**, rarely expected-result sources |

**Key distinction:** documents may serve as **rule sources** or merely **context/risk sources**. Behavior currently running in production does not automatically become correct simply because "that's how the system runs."

### 6.2. Can Source Code Serve as a Test Basis?

Source code and designs can serve as basis for **structural** checks, revealing untested branches or explaining why a defect triggers only under specific conditions.

However, when the goal is verifying **conformance to business rules**, using the code under test as an independent source of expected results risks **repeating the same error**. For instance, if expected values are computed by a function using the same flawed formula as production code, tests pass while both are wrong.

Distinguish:

- **Independent expected source:** approved business rules, independent reference calculations, API contracts.
- **Test-condition discovery source:** code, branches, models, defect history, logs.
- **Result-recording source:** responses, actual data, screenshots, traces, performance metrics.

## 7. Running Problem: Building a Test Basis Set for Room Booking

To design test cases without guessing, compile an **illustrative test basis set**.

### 7.1. Locked Business Requirements

| ID | Illustrative business rule | Common pitfalls |
| --- | --- | --- |
| **BR-01** | Book rooms only within 08:00–18:00 same day in Asia/Ho_Chi_Minh timezone | Confusing UTC or using server local time |
| **BR-02** | Duration 30–120 minutes inclusive; interval must have end after start | Wrong comparison operators and duration rules |
| **BR-03** | No two Confirmed bookings **overlap** for the same room when room holds one meeting at a time | Race conditions, flawed overlap logic |
| **BR-04** | Owners may cancel **at least 120 minutes** before start; allowed exactly at 120 minutes | Off-by-one boundary or wrong timezone |
| **BR-05** | Users may not cancel another user's booking | Missing authorization checks |
| **BR-06** | Retries with same user, key, and payload create no extra bookings | Missing idempotency |
| **BR-07** | Failed responses must not unintentionally alter valid bookings | Transaction and state flaws |
| **BR-08** | Bookers must see clear final status after API processing | UI and server state mismatch |

### 7.2. Locked Technical Contracts for the Example

| Contract ID | Rule |
| --- | --- |
| **API-01** | POST /v1/bookings accepts `roomId`, `startAt`, `endAt` as offset date-times; requires auth and `Idempotency-Key` header |
| **API-02** | Valid initial creation returns 201 with `bookingId`, `status=CONFIRMED` |
| **API-03** | Resending same user/key/payload returns 200 with existing `bookingId`, creating no extra record |
| **API-04** | Occupied slot returns 409/`SLOT_UNAVAILABLE`; reused key with different payload returns 409/`IDEMPOTENCY_KEY_REUSED` |
| **API-05** | Invalid business time or payload structure returns 422/`INVALID_TIME_RANGE` |
| **API-06** | DELETE /v1/bookings/{id} allows owner only; rejects unauthorized with 403; late cancel per BR-04 returns 409/`CANCELLATION_CUTOFF`; successful cancel returns 200/`CANCELLED` |

### 7.3. Supporting Models and Documents

- **MODEL-STATE-01:** Draft → Confirmed → Cancelled; retry with same key creates no new booking.
- **MODEL-TIME-01:** Half-open interval [startAt, endAt); touching endpoints do not overlap.
- **MODEL-DATA-01:** bookings have roomId, ownerId, time range, and status; final data consistency conditions.
- **DOC-UI-01:** UI design displays Confirmed, Failed, and how users view bookings.
- **NFR-01:** Target API p95 ≤ 2 seconds at 50 virtual users for 10 minutes on reference environment, with error rate reported separately.

This rule set is treated as **agreed for the exercise**. In real projects, each item needs a version, approval status, and owner. Unresolved items should be marked "Open Question" instead of assigning arbitrary expected results.

## 8. From Test Basis to Test Conditions

### 8.1. Decomposing Rules into Testable Conditions

One requirement can yield multiple test conditions. Example BR-03:

> "No two Confirmed bookings overlap for the same room."

Can decompose into:

1. Book a normal empty slot.
2. Re-book the exact interval of an existing Confirmed booking.
3. Book an interval overlapping the **start** partially.
4. Book an interval overlapping the **end** partially.
5. Book an interval **enclosing** an existing booking.
6. Book an interval **contained within** an existing booking.
7. Book an **adjacent** interval without overlap.
8. Send **two nearly simultaneous requests** for the same room and interval.
9. Send the same request multiple times due to timeout.
10. Book the same time for a **different room**.

These conditions verify both time-comparison correctness and defects caused by state and concurrency.

### 8.2. Basis → Condition Mapping Table

| Source | Test condition (aspect described) | Representative data/condition | Observation point |
| --- | --- | --- | --- |
| BR-01, BR-02 | Accept exact hour and duration boundaries | 08:00–08:30; 17:30–18:00; 07:59–08:29 | Response and final booking |
| BR-03, MODEL-TIME-01 | Two touching intervals do not conflict | Booking A 09:00–10:00; B 10:00–11:00 | Both Confirmed if other rules pass |
| BR-03, MODEL-DATA-01 | No duplicate write under race | Two accounts book 09:00–10:00 concurrently | At most one Confirmed booking |
| BR-04, MODEL-STATE-01 | Cancel right at 120-minute boundary | Start 10:00; cancel at 08:00:00 and 08:00:01 | Cancelled or kept Confirmed per boundary |
| BR-05, API-06 | Non-owner cancel rejected | Account B cancels A's booking | 403, final state unchanged |
| BR-06, API-03 | Retry with same key/payload is idempotent | Send same request twice | Same bookingId, one record |
| API-04 | Return proper conflict error | Confirmed booking holds slot | 409 and specified error code |
| DOC-UI-01, BR-08 | UI reflects actual result | API errors or waits | Does not display false success |

**Note:** one test condition does not imply only one test case. To check cancellation boundaries, you need cases **just before, right at, and just after** the 120-minute mark.

## 9. From Conditions to Test Cases and Test Oracles

### 9.1. A Test Case Reproducible by Others

**TC-BOOK-OVERLAP-01 — Two touching intervals are not treated as overlapping**

- **Test basis:** BR-03, MODEL-TIME-01, API-02.
- **Objective:** verify handling of half-open intervals [start, end).
- **Preconditions:** ROOM-A has no other bookings; authorized account; environment and build recorded.
- **Data:** booking A 09:00–10:00, booking B 10:00–11:00 same day at +07:00 offset; two distinct idempotency keys.
- **Steps:** (1) Create booking A; (2) verify A is saved; (3) send request for B; (4) query final state.
- **Expected:** two valid non-overlapping bookings on the same room are Confirmed; response for B is 201 if all other conditions pass.
- **Actual:** blank at design time.
- **Evidence:** requests/responses, booking IDs, timestamps, final state query, build version.
- **Initial status:** Not Run.

Why are two bookings expected? Because **MODEL-TIME-01** defines half-open intervals. If the time model were unapproved, "are touching intervals valid?" would need clarification before locking the oracle.

### 9.2. Authorization Test Case

**TC-BOOK-AUTH-01 — Prevent others from cancelling a booking**

| Field | Value |
| --- | --- |
| Basis | BR-05, API-06, MODEL-STATE-01 |
| Preconditions | A owns booking `B123` in Confirmed state; B is another account lacking permission to manage A's bookings |
| Input | DELETE /v1/bookings/B123 with B's token |
| Expected response | HTTP 403 per example contract |
| Expected side effect | Booking B123 **remains Confirmed**; owner and times unchanged |
| Evidence | HTTP response, request ID, final state query of B123, anonymized test permission info |
| Postcondition | Clean up test data per procedure |
| Status | Not Run prior to execution |

Checking only the 403 response without verifying data state could miss a defect that updates the DB before rejecting.

### 9.3. Time-Boundary Test Case

**TC-BOOK-CANCEL-BOUNDARY-01 — Cancellation allowed at exact 120-minute boundary**

- **Basis:** BR-04, MODEL-STATE-01, API-06.
- **Data assumption:** A's Confirmed booking starts at 10:00 on test day, Vietnam time; test clock can be controlled via authorized mechanism.
- **Precondition:** Account A is owner, booking not yet cancelled.
- **Steps:** set cancel-execution time to **08:00:00**, send DELETE /v1/bookings/{id}, read response and final booking.
- **Expected:** 200/`CANCELLED`; booking transitions to Cancelled.
- **Companion case:** for an independent booking starting 10:00, cancel at **08:00:01** → 409/`CANCELLATION_CUTOFF`, state remains Confirmed.
- **Evidence:** reference clock, offset, request ID, response, final state, and build.

This illustrates combining **business rules + state model + technical contract** for a multi-layered oracle.

## 10. Ambiguous or Conflicting Test Basis: How to Handle It?

### 10.1. Common Conflicts

| Situation | Consequence of guessing | How to handle |
| --- | --- | --- |
| User story says cancel 1 hour prior; API design says 2 hours | Tests draw wrong conclusions due to inconsistent expected results | Open question, identify owner, lock change and version |
| UI mockup shows "Cancelled" before server confirms | Misleading state UX; tests follow mockup conflicting with business rule | Review UI/flow against authoritative final rules |
| OpenAPI uses 409; old response example uses 422 | Client and server mis-integrate | Identify contract governing the version under test |
| Model allows cancelling Confirmed; new spec allows undo-cancel | State model missing transition | Update model, test conditions, and acceptance criteria |
| BR-03 says "no overlap," without defining touching bounds | Easy to write wrong assertions | Lock [start, end) or other explicit representation |
| NFR says "fast response" | Cannot judge p95 Pass/Fail | Quantify load, percentile, environment, and measurement method |

### 10.2. Process for Resolving an Ambiguity

1. **Quote the issue verbatim**: cite IDs, versions, and the two diverging statements.
2. **Describe test impact**: which cases lack expected results, what customer impact could occur.
3. **Propose options with concrete examples**: at exactly 120 minutes, should the system allow or reject?
4. **Route to the authority**: product owner, API owner, architect, or compliance lead.
5. **Record the decision traceably**: who decided, date, change ID, effective version.
6. **Update related artifacts**: requirements, contracts, models, test cases, and test data.
7. **Re-run or design additional cases** affected by the decision.

**Never assume by default** that "API always beats user story" or "newest document is always right." Authority depends on requirement governance and decision scope. The newest document might merely be an unapproved draft.

### 10.3. When to Use Temporary Assumptions?

To proceed with design before a decision lands, record:

> **ASSUMPTION-A01 (unapproved):** booking intervals use [start, end); TC-BOOK-OVERLAP-01 is in *draft/pending clarification* state. Not yet valid for concluding product Fail or Pass against business requirements.

A temporary assumption helps prepare work, yet must be **clearly flagged** and never silently promoted to an official oracle just because a test was written.

## 11. Trustworthiness and Versioning of the Test Basis

### 11.1. Pre-Use Source Evaluation Checklist

| Attribute | Question |
| --- | --- |
| **Authority** | Who owns and approves the content? Is it within their decision authority? |
| **Status** | Draft, reviewed, approved, or obsolete? |
| **Version / effective scope** | Applies to which release/build/API version and starting when? |
| **Completeness** | Are preconditions, exceptions, data, thresholds, and permissions specified? |
| **Consistency** | Does it conflict with other binding sources? |
| **Testability** | Can Pass/Fail and observation points be determined? |
| **Traceability** | Are there stable IDs or source links and decision history? |
| **Risk** | If the rule is misunderstood, how severe is the consequence? |

An incomplete source does not mean all work stops. Continue tests with clear oracles and isolate tests awaiting clarification.

### 11.2. "Matches Documentation, Wrong Version" Is Still Wrong

Suppose API v1 returns 201 on create and 200 on retry; v2 changes response representation. A v1 test may Fail against v2 even though the product obeys the v2 contract. Or conversely, v2 tests Pass while the release build still serves v1.

Therefore attach test results to:

- **Requirement baseline**: version of requirements and acceptance criteria.
- **API contract version**: OpenAPI, schemas, compatibility decisions.
- **Model version**: effective state/data models.
- **Test version**: corresponding test cases/scripts and test data.
- **Build/environment**: application version, config, dependencies at execution time.

If the basis changes mid-sprint, conduct **test impact analysis**: which requirements changed, which cases need updates, and within what scope older results remain valid.

## 12. Bidirectional Traceability: From Requirements to Tests and Defects Back to Source

### 12.1. Illustrative Traceability Matrix

| Basis / requirement | Test condition | Test ID | Suggested level | Initial status |
| --- | --- | --- | --- | --- |
| BR-01, BR-02, API-05 | Outside hours / invalid duration | TC-TIME-INVALID-01 | API | Not Run |
| BR-03, MODEL-TIME-01 | Touching intervals do not overlap | TC-BOOK-OVERLAP-01 | API + integration | Not Run |
| BR-03, MODEL-DATA-01 | Two requests race for one slot | TC-BOOK-CONCURRENT-01 | Integration | Not Run |
| BR-04, API-06 | Cancel at exact 120-minute boundary | TC-BOOK-CANCEL-BOUNDARY-01 | API | Not Run |
| BR-05, API-06 | Non-owner cannot cancel | TC-BOOK-AUTH-01 | API + security | Not Run |
| BR-06, API-03 | Retry same key/payload | TC-BOOK-IDEMPOTENT-01 | API + integration | Not Run |
| BR-07, API-04 | Failure does not alter data | TC-BOOK-CONFLICT-01 | Integration | Not Run |
| BR-08, DOC-UI-01 | UI does not report success on API error | TC-UI-STATE-01 | System | Not Run |
| NFR-01 | p95 under agreed load | TC-PERF-01 | Performance | Not Run |

This is a **design matrix**, not execution results. "Has a linked test case" does not mean "tested and passed."

### 12.2. Why Bidirectional Traceability Matters

**Forward (basis to tests):** if BR-04 changes the cancel cutoff from 120 minutes to 90 minutes, we know which boundary tests, data, and expected results to update.

**Backward (test/defect to basis):** when TC-BOOK-AUTH-01 Fails, we trace back to BR-05 and API-06 to confirm expected behavior, describe impact, and support triage.

Traceability should capture at minimum:

~~~text
BR-04 (cancel req) ──┐
MODEL-STATE-01 ──────┼──> TC-BOOK-CANCEL-BOUNDARY-01
API-06 (response) ───┘               │
                                     ├──> Run 2027-03-01 / build X / Pass, Fail...
                                     └──> BUG-... (if any, with evidence)
~~~

Timestamps and build above are illustrative tracking structure. Small teams do not need heavy tooling, yet **IDs and versions must be clear enough** to avoid linking bugs to outdated requirements.

### 12.3. Requirement Coverage Does Not Equal Quality Coverage

You can calculate **the percentage of requirements with at least one linked test case**, yet that number does not tell you:

- Whether the test cases have executed.
- Whether the oracles are right.
- Whether boundary values and risky combinations were covered sufficiently.
- Whether results come from the latest or an older build.
- Whether requirements accurately reflect actual usage needs.

Add the dimensions **risk × execution status × untested gaps** instead of coloring every row green just because it holds a test ID.

## 13. Applying the Test Basis Across Test Levels and Types

### 13.1. Basis Often Varies by Level

| Level / activity | Typical basis | Object | Example |
| --- | --- | --- | --- |
| **Static review** | Requirements, design, API contract | Docs/code/design | Spotting that model omits unauthorized cancel |
| **Unit/component** | Algorithm design, functions, numeric rules | Function/logic unit | Checking overlap logic of two intervals |
| **Integration** | API/schema, architectural flows, data model | API–service–DB link | Two concurrent requests create only one Confirmed |
| **System** | Use cases, functional/non-functional reqs | Whole system | UI books room and reflects status accurately |
| **Acceptance/validation** | Business goals, user needs, acceptance criteria | System in usage context | Staff books room and recognizes confirmed booking |
| **Security** | Permission model, policies, threat model | Resources and trust boundaries | User B cannot cancel A's booking |
| **Performance** | NFRs, realistic load, architecture | Behavior under load | p95 and error rate at reference load |

There is no rigid mapping "each basis type works at only one level." One requirement BR-03 can lead to unit tests on overlap, concurrent integration tests, and UI system tests.

### 13.2. Manual and Automated Testing Share the Same Basis

- **Automation:** suits clear rules, computable expected results, stable seed data, and repeated runs per build.
- **Structured manual testing:** useful for human-interactive flows, message evaluation, and scenarios needing adaptive observation.
- **Exploratory testing:** uses test basis and risks as guides while uncovering scenarios missing from the basis.
- **Reviews/static evaluation:** catches missing or conflicting basis before running code.

A script can Pass repeatedly against a **wrong contract** if both service and test copy the same flawed assumption. Combine verification with validation to verify both **basis conformance** and **basis fitness for need**.

## 14. From Test Basis to Trustworthy Evidence

### 14.1. Two Tests with Identical Steps but Different Bases Yield Different Conclusions

Suppose the UI lets user B cancel user A's booking. If the system is a meeting-room app where only owners may cancel, this may be an **authorization failure** per BR-05.

Yet if another product allows authorized coordinators to cancel on a booker's behalf, expected behavior depends on specific roles and permissions. A test cannot conclude right/wrong from the action **"B cancels A's booking"** without **authorization basis and account preconditions**.

### 14.2. Execution Information to Record

| Info group | Purpose |
| --- | --- |
| Basis ID / version | Know which source backs expected results |
| Test ID / script revision | Know whether the executed case differs from current version |
| Build / config / environment | Link results to software version and execution conditions |
| Test data / initial state | Reproduce triggering conditions |
| Steps / timestamp / timezone | Reconstruct action sequence and time boundaries |
| Expected / actual / status | Explain Pass, Fail, Blocked, or Not Run |
| Request ID / logs / API / DB state | Prove behavior at proper observation points |
| Defect ID / decisions | Track fixes, retests, and residual risk |

Illustrative evidence may include responses or screenshots, yet **never place tokens, passwords, or real personal data in shared documents**. In sensitive environments, use synthetic data and organizational sanitization procedures.

### 14.3. Illustrative Execution Record

| Field | Example |
| --- | --- |
| Test | TC-BOOK-AUTH-01 |
| Basis | BR-05 v1, API-06 v1 |
| Build | booking-demo-X (assumed) |
| Preconditions | B123 Confirmed, owner A; account B lacks cancel permission |
| Expected | HTTP 403; B123 remains Confirmed |
| Actual (simulated) | HTTP 403; B123 remains Confirmed |
| Illustrative result | Pass |
| Evidence | Request ID, response, post-action state, environment/timestamp |
| Limitation | Did not test expired token or coordinator role |

**The Actual above is simulated data for learning how to record runs**, not real app output. Mark Pass for a real system only after actual execution and corresponding evidence.

## 15. Prioritizing Testing by Risk from the Basis

### 15.1. Not All Test Conditions Carry Equal Value

The basis defines **what must be true**, while risk determines **what should be checked first** under finite resources.

| Product risk | Basis source | Impact if wrong | Illustrative priority |
| --- | --- | --- | --- |
| Two people confirmed for same room/time | BR-03, MODEL-DATA-01 | Disrupted meetings, inconsistent booking data | High: concurrent/integration |
| Stranger cancels another's booking | BR-05, API-06 | Loss of resource control, schedule tampering | High: authorization/API |
| Wrong cancellation near 120-min cutoff | BR-04, MODEL-STATE-01 | Users blocked from cancelling per policy | Medium/high per policy |
| Wrong UI message after API error | BR-08, DOC-UI-01 | Users believe they hold a booking | High if causing missed meetings |
| Slow response at high load | NFR-01 | Hard to use, retries, overload | Per usage/real impact |

**No single numerical score fits every project**; weigh exposure, impact, change frequency, detectability, and recoverability. Missing basis items are themselves risks to record.

### 15.2. Treating Basis Gaps as Risk-Control Inputs

For example, there is no rule for **cancelling after a meeting room session has already started**. A tester should:

1. Log **GAP-01: post-start cancellation condition undefined**.
2. Link affected cases; mark pending clarification.
3. Request decision from product owner.
4. Once resolved, update contract/model/tests.
5. Never silently accept current behavior as standard.

Test basis gaps can cause design/implementation defects, so catching and resolving them early is as valuable as finding bugs after code exists.

## 16. Common Pitfalls in Thinking

| Misconception | Why it misleads | Better practice |
| --- | --- | --- |
| "Everything written in docs is right." | Drafts, outdated docs, and source conflicts exist | Check owner, version, status, and authority |
| "Test basis and test object are the same." | One is expected-result source, the other is what is tested | State object and basis explicitly in test cases |
| "A user story alone is enough to test." | Stories often omit errors, boundaries, states, or NFRs | Analyze acceptance, contracts, models, and risks |
| "API returning 200/201 means the feature works." | Response may look right while final data is wrong | Check side effects and authoritative state |
| "OpenAPI schema covers all business rules." | Schema mainly describes interface and format | Combine business rules, models, and data |
| "Drawn models are absolute truth." | Models may be unapproved or diverge from implementation and requirements | Review, confirm, and version models |
| "Current code is the best expected result." | Copying defects into tests yields false Passes | Use independent business sources for business claims |
| "Newest document always takes precedence." | Newest doc may still be an unapproved draft | Follow governing decision/baseline, never guess |
| "One test per requirement is enough." | One rule spans many boundaries, states, environments | Trace to conditions and risks, not raw count |
| "Having a test ID means it was tested." | Test may be Not Run or Blocked | Track outcomes by build, version, and status |
| "Without requirements, nothing can be done." | You can still analyze, review, ask questions, and explore risks | Separate assumptions from confirmed expected results |

## 17. Practice Exercise: Building a Test Basis for Room-Booking Cancellation

### 17.1. Prompt

You receive four **assumed** information sources:

- **User story US-07:** "As a room booker, I want to cancel a booking before the meeting starts so others can use the room."
- **Acceptance criteria AC-07:** "Only the owner may cancel; cancellation is allowed at least 120 minutes before start time."
- **API contract v1:** `DELETE /v1/bookings/{id}`; success returns 200 and status Cancelled; unauthorized returns 403; past cutoff returns 409.
- **UI mockup draft:** Cancel button still appears after the meeting has started, with no message explaining the cutoff.

Suppose account A owns booking ROOM-A from 10:00–11:00 on 2027-03-05 Vietnam time. Account B has no permission to manage A's bookings.

**Tasks:**

1. Identify **test object** and **test basis** separately, stating basis IDs/versions.
2. Point out at least **two ambiguities or items needing resolution** across sources.
3. Write **four test conditions**: exact boundary, past boundary, unauthorized, post-cancellation state.
4. Design **two test cases** with ID, precondition, input, steps, expected, evidence, and cleanup.
5. Write one case where **an oracle cannot be locked** because another decision is needed.
6. Build a small matrix linking AC-07/API v1 to test cases.
7. Suppose the API returns 200 yet the booking stays Confirmed; explain why this can be a Fail despite the right status code.
8. If API contract v2 changes the code from 409 to 422, describe how to assess impact on tests and clients.
9. List risks still untested when both test cases Pass.

### 17.2. Reference Test Cases for Comparison

**TC-CANCEL-EXACT-120 — Owner cancels at exact 120-minute mark**

| Field | Content |
| --- | --- |
| **Test object** | Booking cancellation API and authoritative final-state store |
| **Test basis** | AC-07, API contract v1, confirmed time rules |
| **Precondition** | Booking Confirmed, owner A, startAt = 2027-03-05T10:00:00+07:00 |
| **Data** | Send DELETE as account A when reference clock = 2027-03-05T08:00:00+07:00 |
| **Steps** | Seed booking → verify owner/state → invoke cancel → read response → read back booking |
| **Expected** | HTTP 200; state changes to Cancelled |
| **Actual** | Leave blank until real execution |
| **Evidence** | Build, clock, request ID, response, post-cancel DB/API state |
| **Cleanup** | Delete or mark test booking per authorized procedure |
| **Initial status** | Not Run |

**TC-CANCEL-NONOWNER — B cannot cancel A's booking**

- **Basis:** AC-07 and API contract v1.
- **Precondition:** A's booking is Confirmed; account B lacks related permissions.
- **Steps:** authenticate as B → call DELETE on A's booking → query state with authorized check account.
- **Expected:** HTTP 403 and booking remains Confirmed.
- **Evidence:** request ID, test role, response, anonymized final state.
- **Limitation:** this case does not test delegated coordinators or expired tokens; those roles require separate basis.

### 17.3. Hints for Handling Conflicting Information

- **US-07** "cancel before the meeting" is broader than **AC-07** "at least 120 minutes prior." If both are confirmed, acceptance criteria refine the story. Verify whether the decision authority approved the 120-minute rule.
- **UI mockup draft** showing Cancel after start time can mislead users. Ask: should the button be disabled, show an explanation, or be hidden? Do not treat a draft as final requirement.
- **Specific timestamps** need offsets/timezones and controllable clocks.
- **Unauthorized checks** must verify both HTTP response **and that data was not modified**.
- **Contract v2 changing response codes** impacts assertions, client docs, compatibility tests, and prior test results.

### 17.4. Self-Assessment Criteria

A solution meets expectations if it:

- States which **source and version** each expected result comes from.
- Distinguishes **approved** basis from **draft/assumption/needs confirmation**.
- Includes tests for **valid, invalid, boundary, and state** situations.
- Defines appropriate observation points beyond just HTTP codes.
- Includes traceability and describes post-test gaps.
- Enables others to reproduce without guessing time, data, or permissions.

## 18. Short Workflow for Daily Work

When assigned to test a new feature, follow this sequence:

1. **Identify test object:** which version, which components, which scope.
2. **Gather test basis:** requirements, contracts, models, UI, and related docs.
3. **Verify authority and versions:** distinguish approved baselines from drafts.
4. **Flag gaps:** ambiguities, conflicts, missing constraints, missing oracles.
5. **Define risk-based test conditions:** states, boundaries, errors, concurrency, permissions.
6. **Write traceable test cases:** data, preconditions, steps, expected, environment, and observation points.
7. **Execute and record evidence:** actual, Pass/Fail/Blocked, build, logs, request IDs.
8. **Maintain changes:** when requirements/contracts/models change, assess impact and update tests.
9. **Report limits:** which risks have evidence and which remain untested.

A strong test basis tells testers **"correct according to what"**, tells developers **"why actual is considered wrong"**, and tells product owners **"what has been verified"**. Always connect the three points: **trustworthy requirement source → test with clear oracle → traceable evidence**. That is how testing delivers value rather than merely producing a list of Pass results.
