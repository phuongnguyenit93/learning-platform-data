# Turning Business Scenarios into Use Case Lists and Acceptance Criteria

## 1. Why Start from Scenarios Before Designing Classes?

In **Clean Architecture**, entities, use cases, boundaries, adapters, and the composition root have value only when they express real **business goals**. Starting from UI screens, database tables, or API endpoints pushes teams toward building CRUD features before answering: who wants to do what, when is it allowed, what counts as success, and which cases must be rejected.

This lesson belongs to the **Business Analysis** chapter of module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. The module focuses on applying Clean Architecture to separate business policies from UI, databases, and frameworks per the **Dependency Rule**; learners design entities, use cases, boundaries, adapters, composition roots, and dependency tests so systems are easier to refactor and evolve.

The goal of this lesson is to turn **descriptions of real user activities** into three deliverables ready for design and testing teams:

1. **A clearly bounded use case list:** named after actor goals, not mere data operations.
2. **Flow specifications per use case:** entry conditions, main flow, alternative flows, error paths, and postconditions.
3. **Testable acceptance criteria:** every important rule paired with concrete inputs, actions, and observable results.

> Guiding principle: **a scenario describes a situation**, **a use case describes a goal**, and **acceptance criteria define proof that the goal and rules were satisfied accurately**. These three artifacts connect closely, yet they are not synonymous.

## 2. Distinguishing Commonly Confused Concepts

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Business scenario** | Who encounters what situation, how does it unfold, and under what conditions? | "A learner enrolls in a course with one seat left while another learner enrolls simultaneously." |
| **Actor goal** | What meaningful outcome does the participant want? | "I want a valid enrollment." |
| **Use case** | Through which interactions and rules does the system help the actor achieve that goal? | `UC-01 Enroll in Course`. |
| **User story** | What value is desired from a role's perspective? | "As a learner, I want to enroll in an open course so I can attend." |
| **Business rule** | Which conditions and invariants must always be respected? | Never more than `capacity` `ACTIVE` enrollments on a course. |
| **Acceptance criterion** | What must hold true for a requirement to be accepted? | With one seat left and two concurrent enrollments, at most one succeeds. |
| **Acceptance test** | Which concrete test proves the criterion? | Dispatch two competing requests and verify both outcomes and persisted data. |

**One use case can have many scenarios.** "Successful enrollment," "course full," "duplicate enrollment," and "two learners racing for the last seat" are scenarios for **the same course-enrollment goal**. They do not need to become four separate use cases.

**One long scenario can contain multiple goals.** If a description walks through enrolling, checking status, and cancelling enrollment, those are three independent goals and usually warrant three separate use cases. Never treat every click, form, or SQL query as its own use case.

A **use case in business analysis** is a goal-oriented behavioral model; a **use-case interactor in Clean Architecture** is one way to implement application policy. They often align closely, though not rigidly one-to-one between every specification bullet and a class.

## 3. Scoping with a Realistic Scenario

Consider an online training platform offering free courses with limited capacity. The Product Owner provides an initial description:

> "Learners log in, pick an open course, and click enroll. If seats remain, the system records it; if already enrolled, do not create another. Learners can view their status and cancel before the start date. Administrators can close registration. Occasionally two learners grab the last seat together, so the system must avoid exceeding capacity."

This description **is insufficient to write safe code**: it does not define what "already enrolled" means, how duplicates respond, exact cancellation limits, or how concurrent transactions are handled. The analyst must convert those ambiguities into transparent assumptions and questions for confirmation.

### 3.1. Locking Down the Example's Glossary and Conventions

To make this lesson actionable, **the rules below are illustrative assumptions for this scenario**, not universal rules across every training platform:

| Term | Definition Used in Example |
| --- | --- |
| **Learner** | Authenticated learner account. Identity comes from the login session; client-supplied ID fields are not trusted. |
| **Course** | Course with `published`, `registrationOpen`, `startsAt`, and `capacity`. |
| **Enrollment** | Learner–course relationship with status `ACTIVE` or `CANCELLED`. |
| **Remaining seats** | `capacity - count of ACTIVE enrollments`; `CANCELLED` enrollments hold no seats. |
| **Open for enrollment** | Course is published, `registrationOpen = true`, and current time is **before** `startsAt`. |
| **Duplicate enrollment** | Learner–course pair already has an `ACTIVE` enrollment. |
| **Valid cancellation** | Learner owns an `ACTIVE` enrollment and cancels **before** `startsAt`. |
| **Re-enrollment** | A `CANCELLED` enrollment may transition back to `ACTIVE` if the course is still open and has seats. |
| **Timestamp comparison** | Compare timestamps in one standard, e.g., UTC; rule is `now < startsAt`. |

The example excludes tuition fees, vouchers, waitlists, manual approvals, emails, and payment integrations. Those capabilities are **out of scope** here. Never invent a "send email" use case merely because enrollment succeeded.

### 3.2. Actors, System, and Supporting Actors

- **Learner:** primary actor for enrolling, viewing, and cancelling enrollments.
- **Course administrator:** primary actor for closing registration.
- **Authentication / identity provider:** supporting system determining identity and permissions; this is an integration detail, not automatically an independent business use case.
- **Scheduler or system clock:** supports evaluating `startsAt`; not a human user pursuing a "check time" goal.

The **system boundary** in this example is the "course enrollment management platform." Clicking "Enroll" is an external interaction; "checking remaining seats" or "inserting a row" is internal system behavior.

```mermaid
flowchart LR
    Learner["Learner"]
    Admin["Administrator"]
    subgraph Platform["Course Enrollment Management Platform"]
      UC1["UC-01 Enroll in Course"]
      UC2["UC-02 View Enrollment Status"]
      UC3["UC-03 Cancel Enrollment"]
      UC4["UC-04 Close Registration"]
    end
    Learner --> UC1
    Learner --> UC2
    Learner --> UC3
    Admin --> UC4
```

This diagram shows only **actors and system usage goals**, not a source-code import graph or deployment topology.

## 4. Seven-Step Workflow from Scenarios to Use Cases

This can be executed in seven steps with clear deliverables.

### Step 1 — Write Down the Event Sequence in Business Language

Before mentioning controllers or databases, write:

1. A learner browses a course.
2. The learner decides to enroll.
3. The system checks course status and existing enrollments.
4. If eligible and seats remain, the enrollment becomes active.
5. The learner views the outcome.
6. Before the course starts, the learner may request cancellation.
7. An administrator may stop accepting new enrollments.

Each sentence should name **actor/system, action, and outcome**. Flag unverified facts explicitly instead of turning them into code rules.

### Step 2 — Find Goals with Standalone Value

Ask: "If only this action completes, has the actor achieved a meaningful result?"

- Successful enrollment → a meaningful business outcome.
- Viewing status → provides information guiding the learner's decisions.
- Cancelling enrollment → releases participation right and seat.
- Closing registration → changes the course's admission policy.
- Running `SELECT`, computing `capacity - activeCount`, converting JSON to a DTO → **internal steps**, not independent actor goals.

### Step 3 — Group Main and Exception Paths Under the Right Goal

One goal has multiple branches: seats available, full, already enrolled, closed, infrastructure failure. All belong to **enrolling in a course**, so keep them under **UC-01** instead of splitting every branch into a new use case.

### Step 4 — Define Preconditions and Postconditions

Every use case must answer:

- What must hold when starting? E.g., the learner is authenticated.
- What is the **success postcondition**? E.g., exactly one `ACTIVE` enrollment exists for the learner–course pair.
- When rejected or errored, what **must remain unchanged**? E.g., active enrollment count does not rise and no seat is taken.

### Step 5 — Separate Business Rules from Interfaces

Stating "must not exceed capacity" is a business rule; "return HTTP 409" is an API interface decision testable separately. Write rules in domain language first, then map errors to HTTP, GraphQL, or CLI.

### Step 6 — Assign Identifiers and Traceability

Assign consistent IDs: `UC-01`, `BR-01`, `AC-01.1`, etc. Every acceptance criterion links back to the use case and rules it guards. IDs do not create policy; they help manage changes and prevent missed tests.

### Step 7 — Confirm with Business Decision-Makers

Ask the Product Owner or stakeholders about points that alter outcomes, such as:

- Should an already `ACTIVE` learner still count as "already registered" even if an admin just closed registration?
- After cancelling, is re-enrolling permitted?
- Are there exceptions for cancelling after the start time?
- If an enrollment commits yet the response is lost, how should retries behave?
- Do cancelled enrollments count toward capacity?
- When racing for the last seat, which fairness rule wins (commit order or waitlist)?

In this lesson, answers are **explicitly assumed in Section 3.1** so specification can proceed. On real projects, stakeholders must confirm them and record decisions alongside ownership.

## 5. Resulting Use Case List

| ID | Goal-Oriented Use Case | Primary Actor | Preconditions | Success Postcondition | Illustrative Priority |
| --- | --- | --- | --- | --- | --- |
| **UC-01** | Enroll in course | Learner | Authenticated; course exists | Valid `ACTIVE` enrollment within capacity | High |
| **UC-02** | View own enrollment status | Learner | Authenticated | Returns only caller's status; mutates nothing | Medium |
| **UC-03** | Cancel enrollment | Learner | Authenticated; owns enrollment | Enrollment transitions `ACTIVE → CANCELLED` if allowed; seat released | High |
| **UC-04** | Close course registration | Administrator | Authorized for course | `registrationOpen = false`; existing enrollments preserved | Medium |

Priorities here illustrate backlog organization; **they are not an approved project commitment**. Real release planning weighs value, risk, dependencies, capacity, and product roadmap.

### 5.1. Why Not Create a Separate Use Case for Every Technical Step?

| Action in Scenario | Proper Classification | Where Handled in Clean Architecture |
| --- | --- | --- |
| Verify login permission | Entry condition / security; part of API boundary and authorization policy | Authentication adapter + application authorization |
| Check if course is open | Step and rule within UC-01 | Use case / domain policy; adapter fetches data |
| Compute remaining seats | Rule / condition within UC-01 | Business policy over consistent data |
| Write enrollment to PostgreSQL | Implementation detail of postcondition | Output port + persistence adapter |
| Return JSON status | UI/transport formatting | Presenter / controller |
| Record audit log if required | Cross-cutting / supporting requirement or separate use case if goal-driven | Port/adapter matching confirmed requirements |

**Use-case granularity** should be coarse enough to capture a valuable goal and fine enough to state clear triggers, rules, and postconditions—rather than mechanically making "one use case per endpoint" or "one use case per table."

## 6. Detailed Specification of UC-01: Enroll in Course

| Attribute | Details |
| --- | --- |
| ID / Name | `UC-01 — Enroll in Course` |
| Primary Actor | Learner |
| Trigger | Learner submits an enrollment request for a course |
| Inputs | Learner ID from authenticated context; validated course ID |
| Preconditions | Learner is authenticated; system can resolve requested course |
| Main Flow | Check existing enrollment, verify admission rules, atomically reserve seat and activate enrollment, return outcome |
| Success Postcondition | Exactly one `ACTIVE` enrollment for the learner–course pair; `activeCount ≤ capacity` |
| Rejection Postcondition | No new enrollment added or activated; no extra seat held |
| Consistency Constraint | Seat-availability check and enrollment write must execute atomically under concurrency |

### 6.1. Main Success Flow

1. **Learner** requests enrollment in course `clean-101`.
2. **System** identifies `learner-42` from the authenticated context and validates the course ID.
3. **System** confirms the learner does not already have an `ACTIVE` enrollment for this course.
4. **System** confirms the course is published, open for registration, before its start time, and has at least one seat left.
5. **System** creates or reactivates the enrollment in an operation upholding the capacity invariant.
6. **System** records `ACTIVE` status and returns "enrolled successfully."
7. **Learner** views the enrollment status.

**Never** split step 4 and step 5 into an unlocked read followed by an unprotected write. Two learners could both see one seat and exceed the limit. The business spec states the **invariant**, while choosing transactions, locks, or unique constraints belongs to implementation design and must be proven via integration tests.

### 6.2. Alternative and Exception Flows

| Branch ID | Situation | Expected Outcome |
| --- | --- | --- |
| **A1** | Learner already holds an `ACTIVE` enrollment | Return `already_registered`; add no rows, take no seats. |
| **A2** | Course does not exist or is unpublished | Reject as course unavailable; modify no enrollments. |
| **A3** | Registration is closed or `startsAt` has arrived | Reject new enrollment; modify no enrollments. |
| **A4** | Course is open but `ACTIVE` count reached capacity | Return `course_full`; create no enrollment. |
| **A5** | Prior enrollment was `CANCELLED`; course is open with seats | Reactivate enrollment; `ACTIVE` count rises by exactly one. |
| **E1** | Unauthenticated / invalid identity | Reject before writing; never trust arbitrary IDs in requests. |
| **E2** | Database error / timeout on write | Do not report success; leave no half-written state. |
| **E3** | Multiple learners race for the last seat | At most remaining seats become `ACTIVE`; others get `course_full` or retry per explicit policy. |

**Precedence when conditions overlap:** For a learner **already `ACTIVE`**, this example returns `already_registered` even if an admin just closed registration; only non-`ACTIVE` learners check open/capacity conditions. Document this convention explicitly because it governs idempotent client retries.

In this example, when `now = startsAt`, **both enrolling and cancelling are disallowed**; that boundary requires dedicated tests. Having a `CANCELLED` record does not guarantee re-enrollment: all open and capacity rules still apply upon re-enrolling.

### 6.3. Decision Flow Diagram

```mermaid
flowchart TD
    Start["Receive request from authenticated learner"]
    Exists{"Already has ACTIVE enrollment?"}
    Already["Return already_registered"]
    Available{"Published, open, before start?"}
    Reject["Return course_unavailable"]
    Atomic{"Atomic seat allocation + write"}
    Success["Activate ACTIVE, return created"]
    Full["Return course_full"]
    Failure["Infrastructure failure, do not report success"]

    Start --> Exists
    Exists -->|"Yes"| Already
    Exists -->|"No"| Available
    Available -->|"No"| Reject
    Available -->|"Yes"| Atomic
    Atomic -->|"Success"| Success
    Atomic -->|"Full under contention"| Full
    Atomic -->|"Write error"| Failure
```

This diagram illustrates **business decisions**, not specific SQL statements or APIs. Pre-transaction checks are only preliminary; at `Atomic`, concurrent requests may alter state, so conditions must be re-verified/enforced in reliable storage.

## 7. Standardizing Business Rules to Prevent Contradictions

A shared list of business rules across use cases:

| Code | Rule | Affected Use Cases |
| --- | --- | --- |
| **BR-01** | Only authenticated learners may enroll, view, or cancel their own enrollments. | UC-01, UC-02, UC-03 |
| **BR-02** | Only published courses with `registrationOpen=true` and `now < startsAt` accept new enrollments. | UC-01 |
| **BR-03** | At all times: `activeEnrollmentCount(course) ≤ capacity(course)`. | UC-01, UC-03 |
| **BR-04** | At most one `ACTIVE` enrollment per learner–course pair; retrying enrollment while `ACTIVE` takes no extra seat. | UC-01 |
| **BR-05** | A `CANCELLED` enrollment may revert to `ACTIVE` if BR-02 and BR-03 hold. | UC-01 |
| **BR-06** | Learners may cancel their `ACTIVE` enrollment only when `now < startsAt`; successful cancellation releases one seat. | UC-03 |
| **BR-07** | Only administrators authorized for the course may set `registrationOpen=false`. | UC-04 |
| **BR-08** | Closing registration does not automatically delete or cancel `ACTIVE` enrollments. | UC-04 |
| **BR-09** | Other learners' enrollment statuses must not be disclosed through UC-02. | UC-02 |
| **BR-10** | On write/transition failure, never claim success; atomicity and capacity invariants must hold. | UC-01, UC-03, UC-04 |

Invariant BR-03 is a **business policy** regardless of whether implementation uses locks, transactions, or version comparisons. An unlocked `COUNT(*)` followed by `INSERT` will fail under concurrent load. Align with business owners before choosing consistency levels and contention behavior.

This step surfaces **conflicting requirements**: if stakeholders ask for "cancel anytime" alongside "no cancellations after start time," force an explicit decision. Never carry two contradictory interpretations into acceptance criteria.

## 8. Turning Rules into Testable Acceptance Criteria

### 8.1. Given–When–Then Structure

Common format:

```gherkin
Given <initial context and preconditions>
When <actor performs one action>
Then <observable or verifiable outcome>
And <related invariant or postcondition>
```

- **Given** prepares state and context; avoid UI-specific click steps when verifying business rules.
- **When** describes one meaningful action (learner enrolls, cancels, admin closes registration).
- **Then** states observable results and system state: outcome, `ACTIVE` count, access rights.
- **And** adds additional required assertions; not every scenario needs strictly four lines.

Criteria should remain **technology-independent** at the business level. For example, "system never exceeds 30 seats" is an acceptance criterion; "SQL must use `SELECT ... FOR UPDATE`" is a technical choice requiring separate technical tests, not a business requirement unless explicitly mandated as a constraint.

### 8.2. UC-01 — Acceptance Criteria for Course Enrollment

**AC-01.1 — Successful Enrollment When Seats Remain** (BR-02, BR-03, BR-04)

```gherkin
Scenario: Learner enrolls in an open course with available seats
  Given learner "learner-42" is signed in
  And course "clean-101" is published, open for registration, and has not started
  And the course has capacity 3 with 2 ACTIVE enrollments
  And "learner-42" has no ACTIVE enrollment in this course
  When the learner requests enrollment in "clean-101"
  Then the outcome is "created"
  And the learner's enrollment in this course is ACTIVE
  And the course has exactly 3 ACTIVE enrollments
```

**AC-01.2 — Duplicate Enrollment Takes No Extra Seat** (BR-04)

```gherkin
Scenario: Submitting enrollment again when already enrolled
  Given "learner-42" already has an ACTIVE enrollment in "clean-101"
  And the course currently has 3 ACTIVE enrollments
  When "learner-42" requests enrollment in "clean-101" again
  Then the outcome is "already_registered"
  And only one ACTIVE enrollment exists for this learner in the course
  And total ACTIVE enrollments remain 3
```

**AC-01.3 — Course Closed or Start Time Reached** (BR-02)

```gherkin
Scenario Outline: Reject enrollment when registration is no longer accepted
  Given the learner is not enrolled in the course
  And the course is published with registrationOpen = <registrationOpen>
  And current time is <timeRelation> the start time
  When the learner requests course enrollment
  Then the outcome is "course_unavailable"
  And no new ACTIVE enrollment is created

  Examples:
    | registrationOpen | timeRelation |
    | false            | before       |
    | true             | equal to     |
    | true             | after        |
```

Unpublished courses must also have their own rejection scenario or row in the table; do not omit the `published` check just because the outline above spotlights `registrationOpen` and timestamps.

**AC-01.4 — Course Full** (BR-03)

```gherkin
Scenario: Course has reached capacity
  Given the course is accepting registrations with capacity = 2
  And 2 ACTIVE enrollments already exist
  And the requesting learner has no ACTIVE enrollment
  When the learner requests course enrollment
  Then the outcome is "course_full"
  And total ACTIVE enrollments remain 2
```

**AC-01.5 — Racing for the Last Seat Never Exceeds Capacity** (BR-03, BR-10)

```gherkin
Scenario: Two learners race concurrently for the final seat
  Given the course is accepting registrations with capacity = 2
  And 1 ACTIVE enrollment already exists
  And two distinct un-enrolled learners submit requests
  When both request enrollment concurrently
  Then exactly one request creates an ACTIVE enrollment
  And the other receives course_full
  And final ACTIVE enrollment count is 2
```

This outcome describes two valid requests while storage operates normally. Network timeouts or system errors must be tested on separate failure paths; never merge infrastructure errors into "course full."

**AC-01.6 — Re-Enrolling After Cancellation** (BR-02, BR-03, BR-05)

```gherkin
Scenario: Re-enrolling after a previous cancellation
  Given the learner's enrollment in the course is CANCELLED
  And the course is published, open, before start time, with one seat left
  When the learner requests re-enrollment
  Then the outcome is "created"
  And the learner's enrollment transitions to ACTIVE
  And ACTIVE enrollment count increases by exactly one
```

**AC-01.7 — Unauthenticated Learner** (BR-01)

```gherkin
Scenario: Reject requests without an authenticated user
  Given a request with no authenticated learner attached
  When the caller requests course enrollment
  Then the system rejects the request
  And no enrollment is created or activated
```

At the HTTP API layer, the adapter can map this to `401 Unauthorized`; that is an **interface contract** tested separately. The business requirement simply ensures invalid requests never grant participation rights.

**AC-01.8 — Write Failure Leaves No Half-Baked State** (BR-10)

```gherkin
Scenario: Failure while committing seat reservation and enrollment write
  Given learner and course meet all enrollment conditions
  And storage fails during commit
  When the learner requests enrollment
  Then the system does not return "created"
  And no committed seat reservation exists without its matching enrollment saved
```

This is a consistency criterion verified via integration/failure tests. In distributed systems with asynchronous steps, the postcondition might be a `pending` state plus an explicit compensation workflow; **never assume** a single database transaction can roll back side effects in external systems.

### 8.3. Acceptance Criteria for UC-02, UC-03, and UC-04

**UC-02 — View Enrollment Status**

- **AC-02.1:** When a signed-in learner requests their own enrollment status, the system returns only enrollments belonging to that identity with status `ACTIVE`/`CANCELLED`, modifying no data.
- **AC-02.2:** When a user attempts to inspect someone else's enrollment by altering an ID in the URL or payload, the system discloses nothing and rejects per authorization policy.
- **AC-02.3:** When the learner has never enrolled in the course, the outcome reflects "not enrolled" rather than assuming an `ACTIVE` default.

**UC-03 — Cancel Enrollment**

```gherkin
Scenario: Learner cancels enrollment before course start time
  Given "learner-42" has an ACTIVE enrollment in "clean-101"
  And current time is before the course's startsAt
  And the course currently has 2 ACTIVE enrollments
  When the learner cancels their enrollment
  Then the enrollment transitions to CANCELLED
  And the course has exactly 1 ACTIVE enrollment left
  And the system confirms cancellation succeeded
```

- **AC-03.2:** If current time equals or exceeds `startsAt`, cancellation fails and enrollment remains `ACTIVE`.
- **AC-03.3:** If enrollment is already `CANCELLED`, repeated cancellation returns "already cancelled" without freeing a seat a second time.
- **AC-03.4:** Other learners cannot cancel the current user's enrollment.
- **AC-03.5:** If the database fails while updating status and seat counts, the system never returns partial success.

**UC-04 — Close Course Registration**

```gherkin
Scenario: Administrator closes registration
  Given an administrator authorized to manage "clean-101"
  And the course is currently open for registration
  And 2 ACTIVE enrollments exist
  When the administrator closes registration
  Then the course's registrationOpen becomes false
  And the 2 existing ACTIVE enrollments remain intact
  And any new enrollment requests evaluated after the change takes effect are rejected
```

- **AC-04.2:** Users lacking course admin rights are rejected and course state remains unchanged.
- **AC-04.3:** Repeating a close command when already closed causes no harmful change; the system returns current state.
- **AC-04.4:** If closing registration and a new enrollment execute concurrently, outcomes must follow a consistent transaction order: enrollments committed **before** closing takes effect may succeed; enrollments decided **after** closing takes effect must be rejected.

These criteria describe behavior; clarify what "takes effect" means at the commit point of reliable persistence. Never promise that every request sent slightly before a close action is guaranteed acceptance.

## 9. Traceability Matrix: From Scenarios to Tests

Well-structured requirements allow tracing backward from any test to the original business decision.

| Initial Need / Scenario | Rules | Use Case | Acceptance Criteria | Expected Test Evidence |
| --- | --- | --- | --- | --- |
| Learner enrolls in open course with seats | BR-01, BR-02, BR-03 | UC-01 | AC-01.1 | Use-case test + adapter integration |
| Learner clicks enroll multiple times | BR-04 | UC-01 | AC-01.2 | Duplicate request test asserting one `ACTIVE` |
| Admin closes registration | BR-02, BR-07, BR-08 | UC-04 and UC-01 | AC-04.1, AC-04.2, AC-01.3 | Authorization test + post-close enrollment test |
| Two learners race for the last seat | BR-03, BR-10 | UC-01 | AC-01.5 | Real-DB concurrency integration test |
| Learner views own status | BR-01, BR-09 | UC-02 | AC-02.1, AC-02.2 | API authorization test |
| Learner cancels before class starts | BR-06 | UC-03 | AC-03.1, AC-03.2 | Policy unit test + integration state transition |
| Cancel then re-enroll | BR-05, BR-06 | UC-03, UC-01 | AC-01.6, AC-03.1 | End-to-end two-use-case flow |
| Enrollment write fails | BR-10 | UC-01 | AC-01.8 | Fault injection / transaction rollback test |

```mermaid
flowchart LR
    Scenario["Business scenario"]
    Goal["Actor goal"]
    UC["Use case UC-xx"]
    Rule["Business rule BR-xx"]
    AC["Acceptance criterion AC-xx"]
    Test["Acceptance / integration test"]

    Scenario --> Goal
    Goal --> UC
    Scenario --> Rule
    UC --> AC
    Rule --> AC
    AC --> Test
```

This graph illustrates **requirement traceability**, not source-code Dependency Rule direction. One rule can participate in multiple use cases, and one acceptance criterion can verify multiple rules. The matrix does not require "one ID per cell"; it needs enough detail to show which tests are impacted when a rule changes.

### Using the Matrix When Requirements Change

Suppose the Product Owner updates a rule: "Learners may cancel up to 24 hours before start time" instead of anytime before start time.

1. Update **BR-06** to `now ≤ startsAt - 24 hours` (confirm exact boundary equality).
2. Update UC-03, AC-03.1/03.2, and boundary tests.
3. Review UX displaying the cancellation cutoff.
4. Check whether UC-01 depends on this cutoff (in our example, **not directly**).
5. Update domain/application policies and presentation adapters accordingly—avoid modifying SQL before clarifying the rule.

This is business analysis's payoff for Clean Architecture: **software changes along explicitly stated policies**, not scattered conditionals inside controllers or persistence mappers.

## 10. Translating Use Case Specifications into Clean Architecture

The UC list and rules serve as inputs for deciding **where policies live**, **which ports are needed**, and **which adapters implement technology**.

### 10.1. Separating Responsibilities from Requirements

| Analysis Output | Typical Design Home | Example |
| --- | --- | --- |
| Simple enrollment invariants | **Entity / domain** | Valid statuses, non-empty learner/course IDs |
| Capacity and eligibility rules | **Domain policy + use case** | `activeCount ≤ capacity`, course must be open |
| Orchestration of one goal | **Application use case** | Verify permissions and policy, write result, return outcome |
| Consistent lookup/write needs | **Output boundary / port** | `RegistrationGateway` with atomic operation contract |
| JSON parsing and principal extraction | **Inbound adapter / controller** | `course_id → courseId`; extract trusted `learnerId` |
| Data mapping and database operations | **Outbound persistence adapter** | Transactions, row mapping, unique constraints |
| Formatting outcomes | **Presenter** | `created` → HTTP 201; `course_full` → appropriate API error |
| Wiring implementations | **Composition root** | Bind `RegistrationGateway` to PostgreSQL implementation |

**Dependency Rule:** application may import domain and inner-owned ports; SQL adapter imports the port to implement it; composition root knows concrete adapters. Runtime calls from use case to port do not imply the use case imports PostgreSQL drivers.

### 10.2. Designing Contracts from Business Outcomes

From AC-01.*, we can define a technology-neutral application contract:

```ts
// application/EnrollInCourse.ts — contract illustration
export type EnrollInCourseCommand = Readonly<{
  learnerId: string;      // from authenticated context
  courseId: string;
}>;

export type EnrollInCourseResult =
  | { kind: "created"; enrollmentId: string; status: "ACTIVE" }
  | { kind: "already_registered"; enrollmentId: string; status: "ACTIVE" }
  | { kind: "course_unavailable" }
  | { kind: "course_full" };

export interface EnrollInCourseInputBoundary {
  execute(command: EnrollInCourseCommand): Promise<EnrollInCourseResult>;
}
```

These outcomes carry meaning in business language, **containing no HTTP responses, ORM rows, or PostgreSQL error codes**. Infrastructure errors can throw standardized application errors or return a distinct error result—never masquerading as `course_full` or `created`.

An output port can state the consistency guarantee the use case requires:

```ts
// application/ports.ts — conceptual contract
export interface RegistrationGateway {
  // Guarantees eligibility, seat counts, and enrollment mutation are
  // evaluated/persisted atomically per agreed business policies.
  attemptEnrollment(
    learnerId: string,
    courseId: string
  ): Promise<EnrollInCourseResult>;
}
```

This is **one design option**. Arbitrarily burying all open-course, duplicate, and capacity checks inside an SQL adapter risks **pushing business policy down into infrastructure**. Port contracts must express semantics defined by domain/application; you can isolate pure domain policy for independent unit testing and require adapters to evaluate it on a consistent transactional snapshot.

Another option provides a **unit-of-work / transaction boundary** in the application so the use case applies domain policies within a locked/synchronized context while adapters execute storage mechanics. The final choice depends on storage capabilities, concurrency volume, and complexity cost, while upholding the same **invariant BR-03** and **AC-01.5**.

### 10.3. Boundary-Crossing Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    actor Student as Learner
    participant API as HTTP Controller
    participant UC as EnrollInCourse Use Case
    participant Policy as Domain Policy
    participant Port as RegistrationGateway Port
    participant Adapter as SQL Adapter

    Student->>API: Send enrollment request
    API->>UC: execute(neutral command)
    UC->>Policy: Apply rules once data is consistent
    UC->>Port: Request atomic enrollment
    Port->>Adapter: Invoke injected implementation
    Adapter-->>UC: Domain/application outcome
    UC-->>API: EnrollInCourseResult
    API-->>Student: Mapped response
```

This diagram illustrates **roles and runtime flow**, where the port represents an abstraction; at runtime calls dispatch directly to the adapter instance. Domain policies may execute inside the transactional scope supplied by the adapter; actual placement in code must ensure stale reads never precede unguarded writes. Do not infer from the diagram that running a pre-DB check in the application automatically makes concurrency safe.

### 10.4. Mapping Tests by Layer and Criteria

| Evidence | Verification Objective | Related Acceptance Criteria |
| --- | --- | --- |
| Domain policy unit tests | Open-course, start-time, capacity, and status rules | AC-01.1, AC-01.3, AC-01.4, AC-03.2 |
| Use case unit tests with fake ports | Orchestration order, outcome mapping, no false success | AC-01.1, AC-01.2, AC-01.7, AC-01.8 |
| Persistence integration tests | Atomicity, unique constraints, last-seat contention, rollbacks | AC-01.2, AC-01.5, AC-01.8, AC-03.5 |
| API / inbound adapter tests | Identity, authorization, request/response schemas | AC-01.7, AC-02.2, AC-04.2 |
| Business end-to-end | Create → view → cancel → re-enroll; close → reject enrollment | AC-01.6, AC-02.1, AC-03.1, AC-04.1 |
| Architecture / dependency checks | Core avoids HTTP/SQL/ORM imports; adapters implement ports | Architectural quality gate, not a standalone business AC |

**Never equate "tests pass with fakes" to "concurrency invariant holds."** Fakes verify policy flow, whereas only integration tests against reliable storage and transactions prove the last seat cannot be double-booked.

## 11. Making Acceptance Criteria Strong Before Development

Strong acceptance criteria typically exhibit:

- **Clear actors and preconditions:** authenticated learner, open course, exact seat counts.
- **Single, repeatable action:** enroll, view status, cancel, or close registration.
- **Verifiable outcome:** concrete result, status, or accurate record counts.
- **Negative paths and boundary cases:** full course, closed, exact `startsAt` boundary, duplicate enrollment, commit failures.
- **Freedom from unnecessary technical choices:** no mandated frameworks, drivers, or SQL syntax.
- **Traceability to rules/use cases:** clarity on which requirement is guarded.
- **Internal consistency:** BR-02, BR-03, and BR-06 align without contradictions.

### 11.1. Adding Measurable Quality Requirements

Performance, reliability, and security requirements should stay separate from functional criteria, yet still be measurable. Instead of "enrollment must be fast," specify:

> "At 100 enrollment requests/second in the agreed test environment, 95% of requests complete within 500 ms without exceeding capacity or raising infrastructure error rates above the agreed threshold."

**The numbers 100 and 500 ms are illustrative assumptions showing how to write measurable criteria**, not platform SLAs. Stakeholders and engineering must confirm real targets before using them as release gates.

Security, auditing, availability, observability, retry, and deduplication needs also require concrete quality criteria when in scope. They shape adapter and deployment design without replacing business goal descriptions.

### 11.2. What Makes an Acceptance Criterion Weak?

| Poorly Written Statement | Problem | Improvement |
| --- | --- | --- |
| "System handles enrollment properly." | Missing preconditions and outcomes | Specify course status, seats left, enrollment outcome, and invariants |
| "Controller calls repository three times." | Locks implementation, ignores outcomes | Specify persisted postconditions and test adapters separately |
| "Learners cannot enroll twice." | Ambiguous response and seat impact | Specify `already_registered`, single `ACTIVE`, unchanged seat count |
| "Enrolling when full must error." | Unclear error, data impact, and concurrency | Specify `course_full`, no new `ACTIVE`, always `activeCount ≤ capacity` |
| "Cancel before start date." | Exact boundary unspecified | `now < startsAt`; at `now = startsAt`, reject |
| "System must run fast." | No workload or threshold | Confirm p95 target, load, and test environment |

## 12. Facilitating Refinement and Handing Off to Design

When analyzing requirements with Product Owners, QA, and engineers, this template works well per use case:

```text
USE CASE: UC-xx — <verb + goal>
ACTOR: <who initiates>
TRIGGER: <initiating event>
PRECONDITIONS: <conditions already true>
MAIN SUCCESS FLOW: <core interactions and decisions>
ALTERNATE FLOWS: <duplicate enrollment, closed course, full...>
FAILURE FLOWS: <unauthenticated, infrastructure errors...>
POSTCONDITIONS: <success / rejection state>
BUSINESS RULES: BR-xx, BR-yy
ACCEPTANCE CRITERIA: AC-xx.1, AC-xx.2...
OPEN QUESTIONS: <items awaiting stakeholder confirmation>
OUT OF SCOPE: <capabilities not requested>
```

### Suggested Refinement Session Sequence

1. **Read the scenario verbatim** so participants recognize the problem and goal.
2. **Align on actors and system boundary**; avoid mixing user actions with DB operations.
3. **Break into use cases** by goal and state postconditions.
4. **Walk through every failure branch** from user and system viewpoints: what is guaranteed, what changes?
5. **Write Given–When–Then** with concrete data, watching for duplicates, concurrency, time boundaries, and permissions.
6. **Confirm business rules**, assign IDs, and build the traceability matrix.
7. **Hand off to architecture/QA** to design domain/use cases/ports and tests with shared semantics.

An artifact is **ready for implementation** when actors, triggers, scope, rules, postconditions, and high-risk criteria are clear enough that implementers do not have to invent policies. Unanswered questions must be flagged alongside their impact—never treated as silently decided.

Even a clear specification requires **review upon change**; when a rule shifts, update use cases, acceptance criteria, tests, and designs together. Finishing code without checking these criteria is insufficient to claim the business goal is met.

## 13. Common Mistakes and Remedies

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Turning a list of endpoints or DB tables into all use cases | Missing goals, overlooked states/exceptions | Start with actors, triggers, and postconditions |
| Writing a separate use case for every error branch | Fragmented backlog and duplicated logic | Group branches under their parent goal |
| Writing only the happy path | Duplicate, full, auth, and concurrency bugs surface late | Capture alternate/exception paths during analysis |
| Leaving `ACTIVE`/`CANCELLED` undefined | Teams calculate seat counts differently | Build a glossary and state transition rules |
| Checking capacity only in the UI | Two concurrent requests oversell capacity | State invariant, require atomicity and integration tests |
| Tying criteria to Express/SQL/ORM | Hard to swap adapters, misses business rules | Express neutral outcomes first, map APIs afterward |
| Failing to establish trusted identity | Learners can mutate others' enrollments | Bind verified principal to input boundary and policy |
| Tests asserting only HTTP 201 | Can return success while DB writes wrong state | Assert postconditions and data invariants |
| Omitting quality requirements | Cannot evaluate load, latency, or reliability | Agree on measurement targets, environments, and scenarios |
| Treating open questions as official rules | Developers invent policy | Document assumptions, owners, and confirmed decisions |

## 14. Practice Exercises

### Exercise 1 — Separate Goals from Operations

A stakeholder says:

> "The user clicks buy, the system checks the cart, calls inventory, writes an invoice, sends an email; afterward the customer can look up and cancel orders."

Identify actors, goals, and a sensible use-case list. Distinguish internal steps like "calls inventory" from use cases with standalone value. Write at least two clarifying questions—for example, when cancellation is allowed and whether email failure fails the order.

### Exercise 2 — Write Capacity Rules and Acceptance Criteria

A course has `capacity = 20` with 19 `ACTIVE` enrollments. Two new learners submit enrollment requests simultaneously. Write `BR-xx` and at least two ACs covering normal and concurrent contention cases. Do not say "the database handles it automatically."

### Exercise 3 — Uncover Conflicts

Business stakeholders state two rules: "Allow cancellation before start time" and "Once the instructor finalizes the roster, no cancellations are allowed," without specifying when roster finalization happens. List clarifying questions and state postconditions to uphold if both rules apply.

### Exercise 4 — Connect to Clean Architecture

From UC-01, propose entities, application use cases, input commands/results, output ports, inbound/outbound adapters, and the composition root. Draw **source-code dependency arrows** and explain why `EnrollInCourse` must not import `PgEnrollmentRepository` even though it persists enrollments at runtime.

### Exercise 5 — Evaluate Acceptance Criterion Quality

Critique the statement: "When clicking Enroll, the controller must call `save()` and return 201." Rewrite it in Given–When–Then to verify **business outcomes**, including when the learner was already enrolled.

### Self-Check Questions

1. **Is a failure scenario always a separate use case?** No. It is usually a branch within an existing goal/use case.
2. **Must one use case map to strictly one class?** Not strictly. Analysis use cases describe goals; design may use interactors and multiple domain/adapter collaborators.
3. **Should acceptance criteria only state "HTTP 200/201"?** No. Verify business postconditions; HTTP status is a supplementary interface contract.
4. **How do you recognize a business rule?** It states a limit, invariant, or condition required by the business, not just a technical step.
5. **Who confirms ambiguous rules?** Authorized stakeholders/Product Owners, analyzing risks alongside engineering and QA.
6. **Why aren't fake-based use-case tests enough for last-seat contention ACs?** Because fakes do not verify that transactions, locks, or unique constraints behave properly under real concurrency.
7. **How does traceability help when requirements change?** It shows which BRs, UCs, ACs, tests, and design parts need review so nothing is missed.

## 15. Handoff Checklist from Analysis to Design

- **Scenario descriptions:** actors, goals, triggers, preconditions, expected outcomes.
- **Boundaries:** what the system owns vs. what external providers supply.
- **Use case inventory:** goal-oriented verb names without splitting error branches needlessly.
- **Pre/postconditions:** covering both rejections and failed writes.
- **Business rules:** unambiguous, consistent, and assigned IDs.
- **States and data:** glossary, state transitions, trusted identity sources.
- **Acceptance criteria:** Given–When–Then with concrete data covering happy/alternate/error/edge/concurrency paths.
- **Traceability:** scenario → UC/BR → AC → test.
- **Implementability:** identified transaction boundaries, consistency levels, authorization, and external integrations.
- **Dependency Rule:** planned entities/use cases independent of HTTP/SQL/ORM; ports owned by the policy side needing capability, adapters implementing outside.
- **Open decisions:** unresolved items tagged with owners, priority, and impact.

**Conclusion:** Turning business scenarios into use cases is the practice of **identifying actor goals, stating rules and postconditions, and expressing them as verifiable examples**. When UC lists, business rules, and acceptance criteria align, teams have a solid foundation for designing entities, use cases, boundaries, and adapters conforming to the Dependency Rule—while knowing precisely what "done" means from a business perspective.
