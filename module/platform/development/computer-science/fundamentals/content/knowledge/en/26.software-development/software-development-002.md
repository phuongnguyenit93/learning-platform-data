# Functional Requirements, Quality Requirements, and Context of Use

A development team receives a prompt: "Build a medical appointment booking app for patients." Engineers may immediately picture a calendar screen, a booking API, and a database. Yet **a one-sentence prompt is not enough to build a right system**. What if a patient books the exact same slot as someone else? Can older adults using small phones read the screen? When the network drops intermittently, how should the app behave? Must patient A's appointment never be disclosed to patient B? Can the clinic cancel a shift and notify booked patients?

Those questions span three interconnected perspectives:

1. **Functional requirements:** what behaviors, rules, data, and responses must the system provide?
2. **Quality requirements:** what levels of performance, reliability, security, availability, usability, maintainability, etc. must those behaviors achieve, and by what verification criteria?
3. **Context of use:** who uses it, to accomplish what goal, on what devices, and under what real-world environment and constraints?

Within the **Software Development** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** platform, this lesson bridges problem-decomposition thinking, conditional logic, state models, algorithm design, data structures, operating systems, networking, and databases. The goal is not merely writing a feature list; it is learning how to **turn vague needs into clear, feasible, and testable statements**.

**After this lesson, you can:**

- Distinguish **business goals, user needs, functional requirements, quality requirements, constraints, and design decisions**.
- Describe **stakeholders, users, tasks, devices, and physical/social/technical environments** in a context of use.
- Write user stories, use cases, business rules, data requirements, and concrete error scenarios.
- Turn vague words like "fast," "secure," "easy to use," and "stable" into **measurable scenarios with thresholds and conditions**.
- Choose appropriate **acceptance criteria, test cases, traceability**, and validation methods.
- Assess requirement conflicts, priorities, assumptions, risks, change impact, and product scope.
- Apply the full process across examples in appointment booking, e-commerce, learning platforms, and data-processing systems.

**Scope note:** Performance thresholds and numbers in this lesson are **illustrative assumptions**, not standards applicable to every product. Real legal regulations, security, privacy, accessibility, SLAs, and operational business rules must be established for each deployment context. This lesson focuses on **requirements specification and verification techniques**, not substituting for a complete product quality audit.

## 1. Right software solves the right problem

A program can run without crashes and have every unit test pass, yet still **fail to meet needs**. For instance, a booking app prevents double-booking technically, yet prevents users from selecting a doctor—even though that is the clinic's top requirement. Conversely, a massive requirements list might detail every button while ignoring that the system loses data when the network disconnects.

We must distinguish two questions:

- **Are we building the product right?** Does the implementation match the required specification and quality?
- **Are we building the right product?** Does the specification/product solve the real need and context of use?

In practice, these correspond to **verification** (checking conformance to requirements/specs) and **validation** (confirming the product fits real usage needs), though exact terminology varies by process.

### Short example

```text
Initial statement:
    "The app must allow booking medical appointments."

After discovery:
    - Users can select facility, specialty, doctor, and time.
    - Each slot has a defined capacity.
    - The system returns an appointment code on successful transaction.
    - When two users compete, capacity is never exceeded.
    - Users can view or cancel per policy.
    - Users on mobile phones over weak networks still get clear feedback.
```

These additions do more than "add features"; they transform the initial request into **a problem with observable true/false conditions**.

### Requirements are a communication contract

Good requirements build shared understanding across users, product decision-makers, developers, QA, operations, and security. They must be clear enough to:

1. Design a suitable solution.
2. Estimate cost, risks, and dependencies.
3. Write verification tests.
4. Recognize when work is complete.
5. Detect the impact of changes.

Requirements are not "immutable truths." They evolve as new needs surface, yet changes must be **recorded and impact-assessed**, rather than passed verbally while each person interprets them differently.

## 2. Six layers to separate: goals, needs, requirements, quality, constraints, and design

A product story often blends several layers:

| Layer | Question | Medical booking example |
| --- | --- | --- |
| **Goal** | Why is the organization investing? | Reduce manual booking phone calls |
| **User need** | What is the user trying to accomplish? | Find a suitable appointment time without calling repeatedly |
| **Functional requirement** | What behavior must the system execute? | Search open slots and confirm an appointment |
| **Quality requirement** | How well must it perform, under what conditions? | 95% of slot searches respond under 1.5 s at target load |
| **Constraint** | What bounds/conditions must not be violated? | Must integrate with the clinic's existing scheduling system |
| **Design decision** | How to build it to satisfy requirements? | Cache by doctor and use DB transactions when booking |

Do not treat the six layers as totally isolated: an authentication mechanism can simultaneously be a **functional behavior to provide** and serve a **security quality attribute**; a constraint can directly shape architecture.

### A common communication pitfall

A stakeholder says:

> "I need Redis."

This may be a **proposed solution**, not the root need. Follow-up questions:

- What problem is occurring: slow responses, overloaded DB, or shared sessions needed?
- Which task is slow, and when?
- What are the target latency and load?
- Is there a genuine mandatory technology constraint?

If Redis is an organizational **mandatory technology standard**, it can become an **architectural constraint**. Otherwise, keep solution selection in the design and measurement phase.

### Avoid reversing causality

```mermaid
flowchart LR
    A["Problem in real context"] --> B["Needs + goals"]
    B --> C["Verifiable requirements"]
    C --> D["Design and implementation"]
    D --> E["Measure, test, observe in reality"]
    E --> F["Feedback and adjustment"]
    F --> B
```

The starting point of a good solution is normally **evidence of problems and desired outcomes**, not necessarily the trendiest technology.

## 3. Who is a stakeholder, user, or decision-maker?

A **stakeholder** is any individual or group with an interest in, affected by, or holding authority over the product. Not all stakeholders directly use the UI.

In a booking system:

| Group | Primary concern | What can be overlooked |
| --- | --- | --- |
| Patient | Convenient search and booking | Older devices, small text, weak networks |
| Receptionist | Coordinating schedule changes | Rescheduling, exception handling |
| Doctor | Accurate schedule, sufficient exam time | Overlapping slots, late schedule updates |
| Clinic manager | Capacity, operating costs | Reports and approval permissions |
| InfoSec team | Identity and data controls | User permissions, audit trails |
| Technical ops | Monitoring, recovery, deployment | Backups, alerts, integration failures |
| Integration partners | APIs and data contracts | API versions, retries, consistency |

### The buyer may not be the user

An enterprise buys software for its employees. Buyers want management reports, whereas daily users need fast, clear workflows. Interviewing only the buyer can yield a design that hits reporting goals while slowing employee tasks down.

### Decision-makers vs. impacted users

Administrators may set password policies; everyday users feel the friction of logging in. Security may want short sessions; support teams want to avoid users re-authenticating too often. These are **valid requirement conflicts** needing clarification and explicit decisions, not one side being "wrong."

### Stakeholder map

A helpful taxonomy:

- **Direct users:** people operating the product.
- **Indirect users:** people receiving outputs/reports or otherwise affected.
- **Decision makers:** people approving budget, scope, and risk levels.
- **Domain experts:** people knowing business rules.
- **Operational stakeholders:** people running, maintaining, supporting, and monitoring.
- **External stakeholders:** partners, vendors, regulators/applicable rules.

Avoid lumping everyone into one persona named "User." Different groups usually carry **different goals and permissions**.

## 4. What does *context of use* encompass?

**Context of use** is the set of conditions in which the product is used: users, goals, tasks, resources, technical/physical/social environments, and other constraints.

Survey it with a structured set of questions:

- **Who?** Skill level, experience, accessibility needs, responsibilities, and permissions.
- **Doing what?** Tasks, frequency, complexity, and consequences of errors.
- **Where?** Office, home, hospital, transit, outdoors.
- **When?** Peak hours, shifts, emergencies, interrupted sessions.
- **With what?** Devices, screens, keyboards, touchscreens, networks, operating systems.
- **With whom/what else?** Collaborators, integrated systems, data, or paper workflows.
- **What counts as success?** Task completion, duration, error rate, reliability, and properly measured satisfaction.

### Example: same feature, different contexts

| Context | What booking design must consider |
| --- | --- |
| Patient at home on stable Wi-Fi | Clear search and confirmation flow |
| Older adult using large-font phone | Touch target size, contrast, accessibility |
| Receptionist at busy front desk | Keyboard navigation, speed, quick comparison |
| User on spotty 3G mobile data | Loading/retry states, no duplicate bookings |
| Doctor checking schedule on shift | Fresh updates, change alerts, privacy |

Saying "intuitive UI" covers none of the above. **Context supplies the verification conditions** for many quality requirements.

### Environment means more than hardware

A warehouse worker using a tablet with gloves under bright sunlight faces different conditions from an office worker using the identical tablet at a desk. An app used during **emergencies**, noisy spaces, or varying motor abilities requires distinct criteria.

## 5. Writing usage scenarios from context

A **usage scenario** describes an actor in a specific situation attempting to achieve a goal:

```text
User:
    First-time patient, using a small-screen Android phone.

Context:
    Riding a bus, intermittent cellular data, only 3 minutes available.

Goal:
    Book an appointment near home on Monday morning.

Expected flow:
    Filter facility -> choose doctor -> pick time -> confirm -> receive booking code.

Exception:
    Network drops right after tapping Confirm.

Success criteria:
    User can tell whether the appointment was created or not,
    and does not create a second appointment by tapping again.
```

### From scenario to requirements

- **Functional:** filter slots by facility/doctor/date, create and look up appointment status.
- **Quality:** UI easy to use on small screens with clear in-progress feedback.
- **Correctness:** never create two bookings on retries of the same booking intent.
- **Context:** connectivity loss can occur after the server commits.
- **Candidate design:** idempotency key and status lookup endpoint, though this choice must undergo technical evaluation.

### Adverse scenarios matter too

Users do not walk only the "happy path." They change their minds, hit Back, close browsers, let sessions expire, enter invalid dates, or double-tap buttons. Complete requirements describe **situations likely to occur in reality**, not just demo success flows.

## 6. What is a functional requirement?

A **functional requirement** specifies behavior or services the system must provide, responses to inputs/events, data operations, processing rules, or external interactions.

Example:

> `FR-001`: When an authenticated patient selects an available slot and confirms a valid booking, the system must create an appointment linked to the chosen patient, doctor, facility, and timestamp; the response must include the appointment code and confirmation status.

This statement beats "Have a booking feature" because it names **conditions, actions, results, and data**. Yet to implement and test, we still need to define "available," valid states, when creation counts as committed, and concurrency handling.

### Input → processing → output model

```mermaid
flowchart LR
    I["Inputs + current state"] --> R["Business rules / algorithm"]
    R --> O["Outputs + new state"]
    R --> E["Controlled errors / exceptions"]
```

Functional requirements should help answer:

1. **Trigger:** what event initiates the behavior?
2. **Precondition:** what must hold beforehand?
3. **Input:** what data is accepted; types and value ranges?
4. **Processing rule:** what does the business logic compute or decide?
5. **Output:** what response, notification, or artifact is produced?
6. **Postcondition:** how does state change upon success?
7. **Failure behavior:** how are bad inputs, contention, insufficient permissions, or external failures reported?

### Behaviors do not always have screens

Functions can include:

- A worker calculating total charges and exporting reports.
- The system automatically releasing expired holds.
- An API rejecting unauthorized requests.
- A process synchronizing data with a partner.
- The system emitting an event after a transaction commits.

A list of UI screens cannot capture all functional requirements of a product.

### Business rules are functional components

"A patient cannot hold two overlapping appointments in the same service" is a logical constraint enforceable by code. It is not merely a "bug-free" quality attribute; overlap conditions and exceptions must be specified precisely.

## 7. Requirement levels: business → user → system

One goal can be refined across layers:

```text
BR-01 [Business]:
    Reduce booking call handling duration and manual entry errors.

UR-01 [User]:
    Patients find open slots and book appointments themselves.

FR-01 [System]:
    API returns available slots filtered by facility, doctor, and date.

FR-02 [System]:
    API creates an appointment if the slot retains capacity at commit time.

QR-01 [Quality]:
    95% of slot search requests complete under 1.5 seconds at design load
    and defined test environment.
```

### Why maintain multiple levels?

If the team implements `FR-01` and `FR-02` correctly yet phone calls do not drop, revisit **user research, usability, product communication, or goal scope** rather than declaring victory just because two endpoints run.

### Avoid turning goals into vague technical requirements

"Boost efficiency" is a goal, untestable on its own. "Create an appointment with right person/time/doctor" is a function. "p95 under threshold" is a quality criterion. Layers link via traceability IDs so the reason for building a feature is never lost.

### Distinct accountable owners

Product managers typically own **value and priority**; domain experts define **business rules**; engineers evaluate **feasibility and measurability**; QA designs verification checks; ops defines **real-world conditions and recoverability**. Sign-off needs explicit owners.

## 8. User stories: expressing needs, not replacing full specs

Common template:

> As a **[role]**, I want **[action/capability]**, so that **[benefit]**.

Example:

> As a patient, I want to cancel an appointment before the allowed cutoff, so I can adjust my plans and free the slot for others.

A good story prompts conversation and questions. Still, a story **leaves much unsaid**:

- When is the cancellation cutoff measured from?
- Can an appointment be canceled during check-in?
- Is authentication required?
- Does canceling trigger a refund?
- When can a receptionist cancel on a patient's behalf?
- Must who canceled and why be recorded?

### Splitting stories into acceptance criteria

```gherkin
Feature: Appointment cancellation

  Scenario: Patient cancels within allowed window
    Given the patient is logged in
      And the appointment belongs to the patient
      And the appointment status is CONFIRMED
      And cancellation occurs before the allowed cutoff
    When the patient requests cancellation
    Then appointment status becomes CANCELLED
      And the slot is released per policy
      And the patient receives cancellation confirmation
```

This uses **Gherkin-style** syntax, yet still requires concrete definitions for "allowed cutoff" (e.g., 12 vs. 24 hours), authoritative clock, race conditions, and behavior when notifications fail.

### Stories are not programming tasks

"Add `status` column to DB" is usually an **implementation task**, whereas "Patients know whether their appointment is confirmed" is a user need/capability. Keeping them separate stops teams from losing sight of goals when implementation approaches shift.

## 9. Use cases: primary flow and exception flows

A **use case** describes interaction between an actor and the system to achieve a meaningful outcome. For booking:

| Element | Description |
| --- | --- |
| ID | `UC-BOOK-01` |
| Primary actor | Authenticated patient |
| Goal | Book an available exam slot |
| Trigger | Clicks "Confirm booking" |
| Precondition | Facility, service, doctor, time chosen; valid credentials |
| Main flow | Validate input → check availability → create appointment → confirm |
| Success postcondition | Appointment committed as `CONFIRMED` with unique booking code |
| Exception A | Slot just filled → report unavailable, suggest alternatives |
| Exception B | Session expired → prompt re-authentication, create nothing |
| Exception C | Client timeout post-commit → query result by request key, no duplicate |

### Describe invariants under concurrent users

Suppose a slot has `capacity=1`. Two patients click confirm together. If both bookings succeed:

\[
\operatorname{confirmedCount}(slot)=2>\operatorname{capacity}(slot)=1.
\]

This is an **invariant violation**. The requirement cannot merely say "check slot free before writing," because two requests can both read 1 free spot and both write. Specify **correctness at the commit point**, then let architecture pick transactions, locks, unique constraints, or fitting mechanisms.

### Use cases can span multiple systems

One booking may cross:

- Authenticated client.
- API validating rules.
- Database persisting the appointment.
- Queue sending notifications.
- Doctor's calendar system.

Use cases must pinpoint the **business success boundary** and what happens asynchronously afterward. An undelivered email should not necessarily fail the booking transaction, depending on the contract.

## 10. Business rules, data, and state models

Functional requirements often contain rules best expressed through **logic** and **state**.

### Value domain rules

```text
duration_minutes ∈ {15, 30, 45, 60}
appointment_start uses explicit timezone/UTC convention.
doctor_id must reference an active doctor at the selected facility.
patient_id must be the authenticated/authorized principal or legal representative.
```

### State rules

A simple state machine:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CONFIRMED: Confirmed successfully
    PENDING --> EXPIRED: Hold expired
    CONFIRMED --> CANCELLED: Valid cancellation
    CONFIRMED --> CHECKED_IN: Patient arrived
    CHECKED_IN --> COMPLETED: Exam finished
    CONFIRMED --> NO_SHOW: Past window without arrival
```

From this diagram, tests follow naturally:

- Is `COMPLETED→CANCELLED` allowed? By default no unless policy permits.
- Is `PENDING→CHECKED_IN` allowed? Confirm with domain rules.
- What if a cancellation retry arrives when already canceled?
- Who is authorized to trigger each transition?

### Logical condition rules

A booking precondition could read:

\[
\operatorname{MayBook}(u,s)=
\operatorname{Authenticated}(u)
\land\operatorname{Eligible}(u,s)
\land\operatorname{SlotActive}(s)
\land\operatorname{CapacityAvailable}(s).
\]

This model aids reasoning, yet `CapacityAvailable` must hold **at the effective update point**. A logical check evaluated on a stale snapshot still suffers concurrency races at runtime.

### Data requirements

Requirements should identify:

- Fields to store: `appointment_id`, `patient_id`, `doctor_id`, `start_at`, `status`.
- Meaning, type, units, nullability, and relationships for each field.
- Sensitivity, retention, and access permissions.
- Which system serves as **source of truth**.
- Whether change history is required or only current state.

**DB table design** comes later; first clarify **what data means** and what must never go wrong.

## 11. Interface requirements and integrating external systems

Software rarely stands alone. It accepts user inputs and connects to APIs, databases, queues, devices, OSes, or partner systems.

### External interface requirements

Example booking service integrating with a clinic calendar system:

```text
IF-01:
    The system must fetch active doctors from the directory
    service under the agreed versioned contract.

IF-02:
    On successful booking, the system emits an
    AppointmentConfirmed event with appointment_id and version.

IF-03:
    When the notification service is unavailable, the committed
    appointment persists and notifications retry per policy.
```

### Illustrative HTTP contract

```http
POST /api/appointments
Content-Type: application/json
Authorization: Bearer <token>
Idempotency-Key: <unique-intent-id>

{
  "doctor_id": "D-12",
  "slot_id": "S-250",
  "service_id": "CONSULT"
}
```

Success response:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "appointment_id": "A-7001",
  "status": "CONFIRMED"
}
```

To make the contract fully testable, add:

- Error states: `400` invalid input, `401` unauthenticated, `403` unauthorized, `409` slot unavailable or conflict.
- Response rules when repeating requests with the same idempotency key.
- Token/key expiration, authorization, and validation.
- API version, schema, and compatibility.
- Guarantees around post-commit event emission.

The HTTP snippet is a **design example**, not a live production API definition. Specific status codes must match endpoint semantics and published contracts.

### Do not confuse endpoints with needs

"Expose `POST /appointments`" describes an interface. "Patients can book an eligible slot without exceeding capacity" is the **functional outcome**. Implementations can vary; requirements should stay measurable against goals.

## 12. Error behavior, edge cases, and exceptions are requirements too

Specs covering only "when everything goes right" are rarely enough for reliable software. State abnormal inputs and states.

### Example error classes

| Scenario | Behavior/response to define |
| --- | --- |
| Missing `doctor_id` | Reject with coded validation error |
| Non-existent `slot_id` | Return not-found/unavailable per contract |
| Unauthenticated user | Create nothing; prompt login |
| Unauthorized user | Never leak sensitive slot/patient details |
| Slot filled by concurrent request | Only one valid operation succeeds per capacity |
| Client retries same request | Return prior result or suitable status, no duplicate |
| Database unavailable | Never report "created" without confirmed commit |
| SMS gateway fails post-commit | Keep appointment; retry/alert per policy |
| System clock drift | Never miscompute cancellation deadlines under time rules |

### One observed failure, multiple possible server states

Example client timeout after sending a booking request:

```text
Client sees: no response within timeout.

Server reality may be:
    - Never received the request.
    - Received and rejected before commit.
    - Committed successfully, response lost in transit.
```

If specs say "on timeout, create a new booking," the system can create **two appointments**. Functional specs must explain **how to identify the same intent** and query previous outcomes.

### Negative requirements

Some requirements state what the system **must never do**:

> `FR-NEG-01`: The system must never confirm more than one appointment for the same capacity-1 slot, even under concurrent booking requests.

> `FR-NEG-02`: The system must never return cross-tenant patient data to unauthorized users.

**Negative** statements are crucial; they frequently express **invariants to protect**, translating directly into concurrency, authorization, and property-based tests.

## 13. Writing clear requirements with conditional templates

"The system shall..." is easy to write yet often vague. **Event/condition** phrasing aligns closely with established requirements-engineering patterns:

| Pattern | Phrasing template |
| --- | --- |
| Ubiquitous | The system shall ... |
| Event-driven | When [trigger], the system shall [response] |
| State-driven | While [state], the system shall [behavior] |
| Unwanted/conditional | If [condition], then the system shall [behavior] |
| Optional feature | Where [feature enabled], the system shall [behavior] |
| Sequential | After [event], the system shall [behavior] |

### Comparing vague vs. verifiable statements

| Original statement | Clarified statement |
| --- | --- |
| "System should be fast" | "At load T and environment E, slot search p95 is under 1.5 s in window W" |
| "App must be easy to use" | "At least 85% of target users complete task X unaided in test Y" |
| "Store data securely" | "Users lacking permission for record R are denied at API; sensitive reads audited per policy Z" |
| "Notify on booking" | "Post-commit of a new booking, create a notification request with ID and workflow status" |
| "Never lose data" | "Under failure model F, max RPO is 5 minutes and max RTO is 30 minutes" |

Values like 85%, 5 minutes, and 30 minutes are **illustrative assumptions** showing measurement form, not default recommendations.

### Never equate "shall" with testability

Adding `must` or `shall` does not make "The system shall be user-friendly" testable. Specify **conditions, results, measurement thresholds, and verification methods**.

### One requirement, one main idea

The sentence:

> "The system shall support login, report export, fast execution, email sending, security, and all devices."

bundles too many unrelated commitments. Split into distinct requirement IDs so each gets:

- Dedicated owner and priority.
- Dedicated tests and evidence.
- Dedicated trade-off discussion.
- Change-impact traceability.

## 14. What are quality requirements?

**Quality requirements** describe properties the system must achieve while performing functions under stated conditions: performance, reliability, availability, usability, security, compatibility, maintainability, portability, observability, and others per the chosen quality model.

These categories correspond to themes in software quality models such as **ISO/IEC 25010**, yet **category names never substitute for measurement criteria**, nor do all standards/editions share identical label taxonomies.

### Two dimensions of one feature

Function:

> "The system allows users to search open slots."

Quality:

> "At up to 500 concurrent users under workload W, p95 slot-search API response time is under 1.5 seconds, with under 1% server errors, in test environment E."

A system can **perform the function right** yet take 30 seconds, driving users away. Conversely, answering in 50 ms with wrong slots is **functionally broken**.

### Quality is not always strictly "non-functional"

People often call them *non-functional requirements (NFR)*. That label is convenient yet misleading:

- "Supports login" is functional behavior.
- "Every admin action requires step-up authentication" blends control behavior with **security quality**.
- "Write audit logs on every permission change" is a function supporting security/auditability.

Classify by **intent and verification method**, rather than debating endlessly which single box a requirement belongs in.

## 15. Quality categories to consider

| Attribute | Core question | Example measurement condition |
| --- | --- | --- |
| **Performance** | Speed, throughput, resources | p95 latency at 500 concurrent users |
| **Scalability** | Under rising load, does service hold? | Scaling from 100 to 1,000 req/s within allowed config |
| **Availability** | Ready to serve when needed? | Percentage of serving minutes per reporting period |
| **Reliability** | Continues correctly under faults? | Failed transactions / invariant violations |
| **Recoverability** | How fast to restore, how much data lost? | RTO/RPO under explicit failure model |
| **Security** | Resists unauthorized access/edits? | BOLA, MFA, tenant-isolation tests |
| **Privacy** | Data collected/stored/shared properly? | Minimization/retention policies |
| **Usability** | Target users complete tasks effectively? | Task success rate and interaction errors |
| **Accessibility** | Usable across diverse abilities? | Keyboard, screen-reader, contrast tests |
| **Compatibility/interoperability** | Connects/exchanges with other systems? | Contract tests across API versions |
| **Maintainability** | Easy to modify and assess impact? | Modular tests, lead time/change failure metrics |
| **Testability** | Can states/behaviors be verified? | Observable interfaces, deterministic test hooks |
| **Portability** | Runs on target environments? | Defined OS/browser/device matrix |
| **Observability** | How are bugs and quality investigated? | Logs/metrics/traces free of secrets |

### Availability vs. usability

Do not confuse **availability** (the system is up and ready to serve) with **usability** (ease of completing user tasks). Clarify exact English terms when ambiguity threatens.

### Quality depends on operational scope

"99.9% uptime" measured at load balancers, API health checks, or **successful bookings** yields three different numbers. Acceptance requires specifying **units, measurement points, windows, error types, and exclusions if any**.

## 16. Performance requirements: latency, throughput, load, and resources

**Performance** is not a single scalar. Distinguish at least:

- **Latency/response time:** how long one request takes at a measurement point.
- **Throughput:** operations completed per unit time.
- **Concurrency:** simultaneously active jobs/users/requests.
- **Resource utilization:** CPU, RAM, disk I/O, network bandwidth, connections, pools.
- **Tail latency:** slow requests in the upper distribution tail, such as p95/p99.
- **Error rate:** fraction of requests failing success criteria.

### Example clear requirement

> `QR-PERF-01`: With 100,000 simulated doctors/slots in test dataset D, 500 concurrent clients running an 80% search / 15% view / 5% book mix, the slot-search API must achieve p95 under 1.5 seconds from gateway receipt to final response byte over a 30-minute load test on infra config E; server error rate below 1%.

Details requiring agreement:

- 500 **concurrent clients** do not automatically equal 500 requests/second.
- How is slot search paginated and filtered?
- Is the test run on warm or cold caches?
- Are DB/partner calls mocked or live?
- Is browser/client network wait included?
- Does a `404` on nonexistent data count as a system error?

### p95 is not maximum latency

Across 100 requests, p95 marks roughly where 95% of durations stay within the bound per the chosen percentile definition. It **does not mean** the slowest request took 1.5 s. Strict-deadline apps may need **max/timeout bounds or exceedance percentages**.

### Load–time–in-flight relationship

In a stable model meeting **Little's Law** conditions, average work in the system is:

\[
L=\lambda W,
\]

where `L` is average in-flight items, `\lambda` is long-run arrival/completion throughput (items/second), and `W` is average time spent in the system (seconds).

Example: if a system handles 100 requests/s and each stays 0.2 s on average:

\[
L=100\times0.2=20\ \text{average requests}.
\]

This is an estimation tool **under appropriate assumptions**, not a formula converting "100 users" directly to latency. Queuing, bursty load, and errors shift real numbers.

### Do not pick round numbers arbitrarily

Thresholds like 1 s or 2 s should rest on **task type, user expectation, competitive norms, empirical measurements, and cost**. Urgent interactions, payments, and batch jobs carry distinct expectations.

## 17. Distinguishing SLI, SLO, SLA, and error budgets

When describing operational quality, key concepts include:

- **SLI (Service Level Indicator):** a metric measuring one aspect of service.
- **SLO (Service Level Objective):** a quantitative target on an SLI over a defined scope/window.
- **SLA (Service Level Agreement):** a formal agreement carrying contractual commitments and remedies when missed.
- **Error budget:** allowable shortfall under an SLO and window, balancing release velocity against reliability.

### SLO example

SLI:

\[
\text{availability}=
\frac{\text{valid bookings processed successfully}}
{\text{total valid bookings in measurement scope}}.
\]

Illustrative SLO:

> Over every 30-day rolling window, at least 99.9% of valid booking requests hitting the endpoint during service hours under measurement definition M must return a valid result within time T.

If the SLO is 99.9%, the **fractional** error budget is:

\[
1-0.999=0.001=0.1\%.
\]

For 1,000,000 requests in the sample, the budget corresponds to about **1,000 failed requests**. This applies strictly to the **defined measurement sample and target**, rather than granting blanket business permission to fail 1,000 bookings.

### Uptime-style availability

Assuming a continuous 30-day window, 99.9% time availability yields an outage budget of:

\[
30\times24\times60\times0.001=43.2\ \text{minutes}.
\]

Yet **43.2 minutes is meaningless** if actual requirements measure transaction success rates, exclude maintenance windows, or cover limited business hours. Always align units and formulas.

### Do not let SLOs replace business design

A ticketing system can achieve 99.99% availability while overselling the last seat. Operational uptime never substitutes for the **no overbooking** invariant. Quality must accompany **functional correctness**.

## 18. Reliability, recovery, and post-incident correctness

**Reliability** concerns sustaining correct behavior under given conditions over time; **recoverability** concerns returning to service after failure. They relate without being identical.

### Metrics to define

- **MTTR:** mean time to recovery under the selected measurement definition.
- **RTO (Recovery Time Objective):** target duration to restore service to agreed levels after an incident.
- **RPO (Recovery Point Objective):** target bound on acceptable data loss, typically expressed as time prior to failure in a scenario.
- **Failure rate:** errors per event, request, or time interval.
- **Integrity invariants:** business rules never to be broken, such as sold seats never exceeding physical seats.

### A clear scenario

> `QR-REC-01`: Upon total loss of a single application node in cluster N, the system must keep serving reads within at most 30 seconds, losing zero DB-committed transactions, under failure model and config E.

Contrast with:

> "The system must stay up continuously under all circumstances."

The second statement lacks physical or risk bounds for sign-off. Specify **which failures are in scope**, whether degraded mode is acceptable, and what counts as recovered.

### Data synchronization and "unknown" outcomes

A client timing out after sending payment cannot conclude the server rolled back. Requirements must define **idempotency**, status queries, and reconciliation. "Never lose transactions" needs an explicit **commit/durability definition**, not just a "Retry" button.

### Backups are not recovery capability

Having backup files does not prove restores work. If RTO is 30 minutes, **test the restore procedure** using realistic data volume, permissions, encryption keys, and infrastructure.

### Reliability and state design

Each business step needs explicit states:

```text
PENDING -> CONFIRMED -> COMPLETED
        -> CANCELLED

UNKNOWN/RETRYING are technical handling states needing their own contract;
never assume FAILED when the server has not answered.
```

State modeling bridges **functional requirements** and **reliability**.

## 19. Security and privacy need verifiable requirements

"The system must be secure" omits **assets, adversaries, capabilities, permissions, and verification checks**.

### From context to threat model

For the booking app:

- **Assets:** patient info, appointments, credentials, doctor schedules.
- **Principals:** patients, receptionists, doctors, admins, integration services.
- **Trust boundaries:** browsers, APIs, internal services, DB, notifications.
- **Threats:** user A reading user B's schedule, stolen sessions, staff exceeding roles, notifications sent to wrong recipients.

### Example requirements

```text
QR-SEC-01:
    Every appointment read/write API must authenticate requests and enforce
    server-side permissions by principal, action, resource, and tenant.

FR-SEC-02:
    The system must emit audit records whenever patient-data access
    is granted, denied, or modified per defined taxonomy.

QR-SEC-03:
    Secrets like passwords, session cookies, and access tokens
    must never appear in application logs per logging policy.
```

These still require **test matrices, scopes, and policies**, yet at least pinpoint verifiable behaviors and risks.

### Privacy is more than encryption

Privacy also involves:

- Why data is collected.
- Who may read, write, or share it, and under what conditions.
- Retention limits and deletion/anonymization workflows.
- Field restrictions in exports, logs, and backups.
- Whether data crosses national, organizational, or tenant borders.
- What rights and disclosures users receive under applicable rules.

Encryption protects certain **confidentiality and integrity** aspects, yet never fixes over-collection or overly broad read permissions.

### Never guess legal constraints

For medical/financial data or multi-country users, legal/security specialists must specify **applicable rules and compliance evidence**. Never use "complies with all laws" as an acceptance criterion; translate obligations into concrete verifiable conditions and owners.

## 20. Usability: measuring task completion, not just visual polish

A visually polished, color-consistent app still fails if users cannot tell which button to click. **Usability** measures how effectively, efficiently, and satisfactorily target users finish tasks **in a defined context**.

### Example test scenario

> `QR-USE-01`: In a usability study of at least 20 participants representing first-time smartphone patients under test conditions U, at least 85% complete "find an open slot and book a valid appointment" without step-by-step coaching within 5 minutes; researchers log interaction errors, friction points, and confidence.

The values **20, 85%, 5 minutes** merely illustrate measurable requirements. Real studies must examine **sample reliability**, participant recruitment, task design, and product risk.

### Three measurement types

| Metric | Example | Limitation |
| --- | --- | --- |
| **Effectiveness** | Task completion rate | Requires defining "complete" |
| **Efficiency** | Time or steps to finish | Varies by user and device |
| **Satisfaction** | Perceived clarity, trust ratings | Subjective; needs validated scales and neutral prompts |

### Do not ask only "Do you like this UI?"

Users might say they like it while still failing to find the Cancel button. Observing real tasks, timings, errors, and post-task interviews beats single opinion questions.

### Error prevention and recovery

Usability requirements can include:

- Clearly display doctor, facility, date, and time before confirming.
- Warn before canceling non-refundable appointments.
- On network errors, state whether data was saved, pending, unsaved, or unknown.
- After field validation errors, preserve valid entries rather than clearing the form.
- Allow going back or editing where workflow permits.

Usability ties tightly to **functional requirements and data correctness**, not final cosmetic polish.

## 21. Accessibility: context includes users with diverse abilities

**Accessibility** is the ability for people with varied needs and abilities to use a product—including keyboard-only users, screen-reader users, varied contrast needs, assistive hardware, and temporary situational impairments.

### Booking form examples

Requirements may include:

- Proper **programmatic labels** on form inputs.
- Full keyboard operability with logical focus order.
- Status, progress, and error updates exposed to assistive technologies.
- Touch targets meeting chosen size criteria.
- Never using **color alone** to convey booked vs. open states.
- Clear timeout warnings and time adjustments per accessibility policy.

### Standard-referenced requirement example

> `QR-ACC-01`: Screens in the booking/cancellation list S must be evaluated against the agreed WCAG criteria, version, and conformance level; keyboard and screen-reader checks in matrix M must pass prior to release.

Avoid claiming "100% compatible with all assistive technologies," which is impossible to bound or test. List supported **platforms/browsers/assistive tech/versions** and criteria, never mistaking automated scans for full accessibility audits.

### Accessibility benefits broader contexts

High contrast helps outdoors in sunlight; keyboard shortcuts speed up busy receptionists; clear error text aids tired or distracted users. Accessibility frequently helps far beyond a narrow group.

## 22. Compatibility, portability, maintainability, and testability

Not every quality attribute is visible onscreen.

### Compatibility and interoperability

Systems may interact with:

- Diverse browsers and operating systems.
- Versioned partner APIs.
- Barcode scanners or receipt printers.
- EHR, billing, and scheduling systems.

Example:

> `QR-COMP-01`: The booking API must remain compatible with V1 and V2 consumers over a 30-day upgrade window per published contract tests; schema changes breaking deserialization require approved versioning and migration.

### Portability

If software must run on specific Windows/Linux or Android/iOS targets, specify **supported versions**, hardware dependencies, networks, and environments. "Runs on every device" cannot be signed off.

### Maintainability

Maintainability is how easily teams understand, modify, test, and deploy changes at reasonable cost and risk. A requirement like:

> "The team must be able to adjust cancellation window rules via controlled configuration without editing logic across multiple services, with tests verifying the change."

beats "clean code." Still, picking exact module/class/config mechanics is a **design solution** to refine with engineers.

### Testability

Systems become hard to test when:

- No isolated test data or test identities can be created.
- Logic couples tightly to live unmockable clocks.
- Network/load errors cannot be simulated.
- No observable state or traces verify outcomes.
- All logic sits tangled in one monolithic endpoint.

Testability requirements can include **contract test environments, data seeding, fault injection, and timestamp abstraction**, bounded so production security is never weakened.

## 23. Observability, operations, and user supportability

A feature is rarely complete if operations cannot **detect and diagnose** failures in production.

### Observability

Three standard signal types:

- **Metrics:** success rates, latency, queue depth, DB pools, bookings/cancellations.
- **Logs:** structured events with error codes and correlation context.
- **Traces:** request spans across services.

Never log full payloads containing patient records or credentials. Enforce **data minimization, log access controls, retention, and correlation IDs**.

### An observable requirement

> `QR-OPS-01`: When server-side booking error rates exceed 2% over a 5-minute window per defined SLI, monitoring alerts on-call with dashboards showing request rate, error reasons, latency, and dependency health; events contain no verbatim patient records.

In live ops, avoid mistaking **missing telemetry** for a **healthy system**: collectors can fail, data can lag, and server clocks can drift.

### Supportability

Support staff need to inspect appointment statuses by ID within authorized scope without reading full clinical notes. Support tools require **diagnostic views, escalation paths, scoped permissions, and audit trails**, never blanket admin access.

### Deployment and rollback

Shipping to production may require:

- Business-meaningful health checks, not just open ports.
- Two-version-compatible database migrations.
- Tested feature flags and rollbacks.
- Fault isolation when dependencies degrade.
- Policy-compliant backup/restore.

These are **operational/quality requirements**, not necessarily end-user stories.

## 24. Data requirements: right meaning, right scope, and right time

Requirements can reference data without specifying schemas. For example, "the system stores the exam date" leaves open:

- Which **timezone** does the date/time belong to?
- Can doctors in clinics across different local timezones create schedules?
- Are dates interpreted by facility timezone, patient timezone, or UTC?
- When rescheduled, must history stay or only the latest state?
- After how long may data be deleted?
- Who may read patient information?

### Separating four responsibilities

| Responsibility | Question |
| --- | --- |
| **Data definition** | What meaning and units does each field carry? |
| **Integrity** | Which invariants must never be violated? |
| **Access/privacy** | Which principal may view/edit, and for how long is data retained? |
| **Consistency/freshness** | Which version does the user see, and with what max staleness? |

### Timestamp accuracy example

```json
{
  "appointment_id": "A-7001",
  "start_at": "2026-12-07T09:00:00+07:00",
  "clinic_timezone": "Asia/Ho_Chi_Minh",
  "status": "CONFIRMED"
}
```

The example pairs an offset timestamp with the clinic's named timezone. Named timezones aid future scheduling and calendar rules, yet you must standardize **serialization contracts, timezone conversion rules, and timezone database sources**; a single point-in-time offset does not capture all future DST transitions in every region.

### Stale data is not a parser bug

A distributed replica may return `PENDING` while the primary already holds `CONFIRMED`. If the UI requires **read-your-writes consistency**, specify session guarantees, reading from an authoritative source, or waiting for the committed version. This is a **freshness/consistency quality requirement**, not merely a JSON field type.

### Deleting or editing data is functional behavior too

"Let users request account deletion" requires defining which data gets deleted, which must be retained for legitimate obligations, processing SLAs, backups/logs, and how confirmation works. Deleting only the `users` row in a DB rarely satisfies the full requirement.

## 25. Real-world context: weak networks, offline use, constrained devices, and interrupted users

Context of use shapes requirements **invisible in idealized task models**.

### Unreliable networks

An app used by doctors in low-connectivity clinics may drop offline while saving notes. Define:

- When is "Saved" shown?
- Are local drafts stored? Do drafts hold sensitive data?
- On reconnect, in what order does syncing occur?
- If someone else edited the same record offline, how are conflicts resolved?
- Can we verify whether the user still holds edit permission at sync time?

Never write "works offline" as a single vague requirement: **which functions work, what data persists locally, retention limits, sync rules, protection, and recovery** must be specified.

### Constrained devices

An older tablet has:

- Low RAM/CPU.
- Nearly full storage.
- Low battery.
- Small screen or unusual resolution.
- Older OS/assistive tool versions.

Replace "lightweight app" with a **supported device matrix**, test actions, and measurable memory/storage/battery budgets where testable.

### Human context

Users get interrupted by calls, step away to grab records, or switch devices mid-task. State retention and session timeouts must balance **usability against privacy/security**.

### Timezone and cultural differences

Multilingual/multi-region apps must handle:

- Text expansion room in layouts.
- Number, currency, date/time, and address formats.
- Phone number conventions.
- Timezones, holidays, and local calendars.
- Region-appropriate help content.

Never confuse **translating UI strings** with fulfilling **localization/internationalization** requirements.

## 26. Requirements discovery and *elicitation*

Needs rarely arrive neatly packaged in a complete spec. Gather evidence from diverse sources.

| Method | Best for discovering | Risks or limitations |
| --- | --- | --- |
| **Interviews** | Goals, pain points, business exceptions | Respondents misremember or forget rare edge cases |
| **Contextual observation** | Real workflows, interruptions, workarounds | Observer effect alters behavior |
| **Cross-role workshops** | Conflicts, cross-team flows | Authority figures may dominate actual end users |
| **Surveys** | Broad trend patterns | Leading questions or biased samples |
| **Log/metric analysis** | Drop-off points, current behavior | Data can lack root reasons and carry selection bias |
| **Prototypes/usability tests** | What users understand and can operate | Prototypes do not prove production architecture |
| **Legacy doc/process audits** | Existing rules and integrations | Docs may be outdated |
| **Incident/support ticket audits** | Real bugs and edge exceptions | Overweights failures among users who file tickets |

### Running an effective interview

Instead of:

> "You want a Cancel Appointment button, right?"

ask:

> "Walk me through the last time you had to reschedule or cancel an appointment from start to finish. Which step forced you to call support? When it couldn't be completed, what happened?"

Asking about **concrete past behaviors and situations** uncovers far deeper insight than leading questions confirming one pre-baked solution.

### Spotting workarounds

Clinic staff maintain a separate spreadsheet tracking canceled slots because the current system hides cancellation reasons. That signals:

- The system lacks required data.
- Real workflows diverge from documented ones.
- Staff built manual compensating processes outside the app.

Yet do not rush to build "an in-app spreadsheet" before finding the **root need**: categorizing reasons, tracking reopened slots, or reconciling payments?

### Triangulating evidence

If managers claim "everyone books in 2 minutes," logs show a 4-minute median, and observations catch patients calling receptionists, investigate **why accounts, metrics, and observed behavior diverge**. No single source is infallible.

## 27. Personas and Jobs-To-Be-Done are not decorative labels

A **persona** models a user group sharing similar goals, behaviors, and needs—ideally grounded in research data. **Jobs-To-Be-Done (JTBD)** focuses on the job/outcome a user seeks in a specific circumstance.

### A useful persona

```text
Persona: First-time patient booking via smartphone
Goal: find a suitable slot within a few minutes.
Skill: basic app familiarity, little medical booking experience.
Context: small phone, potentially unstable mobile connection.
Risk: misreading confirmation status, fearing double-booking or double-charging.
```

This is an **illustrative persona**, not real research output. Avoid stereotyping all older adults or regions with fixed capabilities; validate personas with data.

### JTBD

> "When scheduling a checkup before work, I want to quickly see which slots are genuinely open and whether booking succeeded, so I can plan my day reliably."

This connects **situation → motivation → outcome**, surfacing required features:

- Time-based slot search.
- Trustworthy availability display.
- Confirmation with a booking code.
- Re-checking status after network drops.

### Use personas for validation, not access-control design

Personas are not security roles. "Support staff" in UX research may span multiple principals with distinct permissions. Systems still require exact **roles, tenants, and policies** for authorization.

## 28. Separating facts, assumptions, hypotheses, and decisions

During discovery, teams frequently blur four distinct statements:

| Type | Example | How to handle |
| --- | --- | --- |
| **Observed fact** | Out of 50 recorded sessions, 14 dropped off at payment | Record source and measurement conditions |
| **Assumption** | Most users have stable internet | Verify before relying on it |
| **Hypothesis** | Showing fees before the final step will cut drop-off | Design an experiment/measurement |
| **Decision** | V1 supports pay-at-clinic only | Record approver, rationale, and scope |

### Assumption log

A helpful assumption table:

| ID | Assumption | Impact if wrong | Verification method | Owner |
| --- | --- | --- | --- | --- |
| A-01 | Users always have email | Confirmations fail to deliver | Audit signup data and interview users | Product |
| A-02 | Every doctor uses 30-min slots | Wrong schedules/booking limits | Doctor scheduling workshop | Domain |
| A-03 | Partner API responds under 500 ms | End-to-end SLO missed | Benchmark/contract with partner | Tech |

### Clarify high-risk assumptions early

If your entire timeline rests on an untested partner API, run a prototype or spike before committing firm launch dates. This avoids finishing the app only to learn the partner **lacks required data or service levels**.

### Never "clean up" ambiguity by guessing

If a stakeholder says "data must be kept long-term," requirements authors must not unilaterally write "keep 7 years" unapproved. Log an **OPEN QUESTION**, owner, and deadline; surface unknowns rather than inventing plausible numbers.

## 29. Evaluating requirement quality

A good requirement generally exhibits:

1. **Accuracy:** reflects verified needs and rules.
2. **Clarity:** leaves minimal room for misinterpretation.
3. **Atomicity:** expresses one primary verifiable intent.
4. **Verifiability:** defines how outcomes are checked.
5. **Feasibility:** respects known technical, physical, and resource bounds.
6. **Necessity:** serves a goal or obligation.
7. **Traceability:** links to origin, rationale, tests, and changes.
8. **Consistency:** never contradicts other requirements under identical conditions.
9. **Completeness of conditions/exceptions:** states critical edge cases.
10. **Prioritized and owned:** clear who approves and modifies it.

### Conflicting requirements

```text
QR-A: Every request must finish under 100 ms.
QR-B: Every request must synchronously replicate confirmation across three data centers on separate continents.
```

If 100 ms is an **end-to-end hard bound including network**, physical propagation latency across distant continents makes satisfying both simultaneously impossible. Adjust **conditions or targets** rather than telling developers to "optimize harder."

### "Complete" means sufficient for current decisions

Early drafts need not specify every byte of every protocol. Detail must match **decisions needed now**, risks, and delivery phase—without omitting core safety invariants or acceptance criteria.

## 30. Acceptance criteria: turning requirements into pass/fail evidence

**Acceptance criteria** specify conditions determining whether an item is accepted. One feature often spans multiple criteria across state branches.

Example "patient cancels appointment":

| ID | Test condition | Expected result |
| --- | --- | --- |
| AC-01 | `CONFIRMED` appointment, right patient, before cutoff | Transitions to `CANCELLED`; returns confirmation |
| AC-02 | Another patient's appointment, unauthorized user | Rejects; leaves state untouched |
| AC-03 | `COMPLETED` appointment | Must not transition to `CANCELLED` |
| AC-04 | Cancel same appointment twice consecutively | Defined response, never duplicates refunds/notifications |
| AC-05 | Disconnect after DB commit | Status retrievable, no duplicate side effects |
| AC-06 | Small-phone UI in matrix M | Status and errors perceivable in testing |

### Given–When–Then

```gherkin
Scenario: Reject canceling a completed appointment
  Given appointment A-102 is in COMPLETED status
    And the user is validly authenticated
  When the user requests cancellation of appointment A-102
  Then appointment status remains COMPLETED
    And no new refund request is created
    And the API returns business error code APPOINTMENT_NOT_CANCELLABLE
```

This is not a database design; it specifies **observable inputs and outcomes**. If QA and users interpret a scenario differently, refine acceptance criteria before implementing.

### Test oracles

A **test oracle** determines what counts as right:

- DB state post-transaction.
- Events committed to an outbox.
- Response body and HTTP status.
- Confirmed bookings vs. capacity.
- Audit log entries for denied actions.

Never test merely "button displays success toast," as UI may show success while the DB saved nothing.

### Verification is not always 100% automated

Usability and accessibility requirements may require **human observation and expert audits** alongside automated checks. Operational qualities require load, resilience, chaos, backup-restore, or threat-based tests within scope.

## 31. Quality attribute scenarios: contextual quality templates

For many quality attributes, an effective template includes:

1. **Source of stimulus:** who/what triggers the event?
2. **Stimulus:** what event occurs?
3. **Environment:** what state/load is the system under?
4. **Artifact:** which component/boundary is targeted?
5. **Response:** how must the system react?
6. **Response measure:** how is the response measured and what threshold holds?

### Performance example

```text
Source: 500 simulated clients following workload W.
Stimulus: request to search open slots.
Environment: dataset D, server E, warm-up cache per rules.
Artifact: API search endpoint.
Response: returns accurately paginated slot list.
Measure: p95 latency <= 1500 ms; error rate < 1%.
```

### Availability example

```text
Source: application node terminates abruptly.
Stimulus: one cluster node becomes unreachable.
Environment: 3-node cluster, 1 healthy DB, load 200 req/s.
Artifact: slot search API.
Response: remaining nodes continue serving traffic.
Measure: within 30 seconds restores success level S,
         zero committed data lost per defined failure model.
```

### Security example

```text
Source: validly logged-in user in tenant B.
Stimulus: GET /appointments/{id} belonging to tenant A.
Environment: normal system operation.
Artifact: appointment detail API.
Response: denies without leaking object contents;
          writes audit entry per policy.
Measure: 100% of defined cross-tenant test cases
         return zero out-of-scope data.
```

Note that "100% of chosen test cases pass" **does not prove** every reachable system state is secure; assess risks and expand test suites as the system changes.

### Usability example

```text
Source: first-time target user.
Stimulus: needs to book a new appointment on a small phone.
Environment: device and network conditions in test plan U.
Artifact: search/select/confirm workflow.
Response: completes accurately without observer coaching.
Measure: task success >= 85% with zero critical errors
         on the release-blocking error list.
```

This template forces teams to state **what the system must respond to**, instead of pasting bare attribute labels into a table.

## 32. Requirements traceability

As software evolves across releases, teams must know **why a feature exists**, **where it is implemented**, and **which tests verify it**.

A simple traceability matrix:

| Origin/need | Requirement | Design/implementation point | Tests |
| --- | --- | --- | --- |
| Users avoid double booking | `FR-BOOK-02` | Booking transaction + idempotency protocol | `T-BOOK-07`, `T-BOOK-08` |
| Receptionists need fast updates | `QR-PERF-01` | Search query/cache strategy | `T-PERF-01` |
| Records visible only to authorized readers | `QR-SEC-01` | Auth middleware + object policy | `T-SEC-01..T-SEC-12` |
| Patients on weak networks | `UR-MOBILE-03` | UI states + result lookup | `T-OFFLINE-01` |

### Bidirectional traceability

- **Forward traceability:** from needs/requirements to design, code, and tests.
- **Backward traceability:** from features/code/tests back to the requirement/value justifying their existence.

If a change removes `FR-BOOK-02`, the matrix reveals impacted tests and artifacts; if code houses complex machinery with no supporting requirement, ask what goal it serves.

### Not every line of code needs a requirement ID

Traceability should never become a ritual of tagging every tiny line. Link at **granularity suited for impact analysis**: epics, features, interfaces, policies, test plans, and ADRs. What matters is a practical investigative trail.

### Tracing quality requirements

A quality like "p95 under 1.5 s" may touch **DB indexes, caches, API pagination, and load tests**. Tracing by **scenario and measurement results** beats writing "NFR performance → all modules."

## 33. Prioritizing requirements: value, risk, cost, and dependencies

Not every requirement fits in a single release. Prioritize by:

- **User/business value** gained.
- **Cost of omission** when absent.
- **Security, legal, and data-correctness risk**.
- **Confidence level** (measured vs. assumed).
- **Implementation cost and capacity**.
- **Technical or external dependencies**.
- **Target delivery milestones**.

### MoSCoW as a discussion tool

| Bucket | Typical meaning | Example |
| --- | --- | --- |
| **Must** | Without it, the release misses minimal goals | Never book beyond capacity |
| **Should** | Very important, though temporary workarounds exist | Automated appointment reminders per policy |
| **Could** | Valuable yet non-essential for v1 | Favorite-doctor recommendations |
| **Won't (this time)** | Out of scope for this release | Automated diagnosis suggestions |

MoSCoW is a **classification aid**, not an infallible formula. Labeling everything `Must` defeats scope control.

### Some quality requirements are non-negotiable

Examples:

- Never leak patient data across tenants.
- Never oversell capacity if that invariant is mandatory.
- Never write passwords into logs.

Never downgrade core safety conditions to `Could` simply because they are hard to estimate. If capacity is insufficient, **adjust product scope or timelines** instead of shipping known flaws.

### Prioritization goes beyond ROI

Requirements serving **compliance, safety, or catastrophic risk avoidance** may generate zero direct revenue. Priority must weigh failure impact and obligations, not just click counts.

## 34. Trade-offs among quality requirements

Legitimate requirements often compete for resources or pull in opposite directions:

| Trade-off pair | Why they can conflict | Decision question |
| --- | --- | --- |
| Performance ↔ data freshness | Caching speeds reads yet can serve stale data | What max staleness is acceptable? |
| Availability ↔ strong consistency | Under partitions, coordination protects invariants | Can certain writes be rejected? |
| Security ↔ convenience | Step-up auth boosts safety yet adds friction | Which actions justify extra verification? |
| Features ↔ maintainability | Customizations complicate policy logic | Does value justify long-term cost? |
| Audit detail ↔ privacy | Rich logs aid forensics yet store more sensitive data | What minimal metadata suffices? |
| Release speed ↔ test depth | Rushing risks skipping high-risk checks | Which risks must block release? |

### Not every trade-off is an equal swap

A patient-record system cannot say "skip tenant checks to save 20 ms" when isolation is mandatory. Instead, **optimize design or trim other scope**—never silently relax safety conditions.

### Trade-offs can be quantified

A cache option might show:

- Uncached: p95 = 1.2 s; freshest source data.
- 30 s cache: p95 = 150 ms; data up to ~30 s stale under simple TTL assumptions.

Numbers are illustrative; examine **invalidation paths, replica lag, workloads, and timestamp sources**. If a listing view tolerates 30 s staleness, caching fits; when selling **the last remaining slot**, booking confirmation must enforce consistency at commit.

### Documenting decisions

When picking a trade-off, record:

1. Affected requirements.
2. Alternatives considered.
3. Measured evidence or assumptions.
4. Decision and approver.
5. Consequences and post-deploy measurement plan.

This helps future teams see **why a quality level was chosen** rather than treating past trade-offs as sacred dogma.

## 35. Feasibility, prototypes, and technical spikes

Before committing to a requirement, evaluate whether it is **achievable** within real limits:

- **Technical feasibility:** do protocols/infra support it? Physical limits?
- **Economic feasibility:** do dev, ops, integration, and risk costs fit?
- **Operational feasibility:** can support, training, maintenance, and recovery sustain it?
- **Organizational/legal feasibility:** who authorizes data access, what obligations apply?
- **Schedule feasibility:** external dependencies, realistic dates?

### Prototypes vs. technical spikes

- **Prototypes** test which flows users understand and interact with before building full backends.
- **Technical spikes** are time-boxed investigations gathering evidence on integration feasibility, performance benchmarks, or technical risks.

Example:

```text
Risk:
    Partner calendar API lacks atomic slot-check-and-hold.

Spike:
    In an authorized sandbox, test two concurrent requests
    claiming the same slot, measure responses, and document findings.

Output:
    API call paths, limits, assumptions, workarounds,
    remaining risk, and impact decision on FR-BOOK-02.
```

### Prototypes do not prove production readiness

A quick UI prototype may mock DBs and omit transactions. Good usability scores **do not prove** invariants hold under thousands of concurrent bookings. Conversely, a spike proving 100 req/s API throughput **does not prove** users understand the screen.

### Use evidence to update requirements

If a partner calendar refreshes only every 15 minutes, "all displayed slots are guaranteed live" is infeasible. Options:

1. Renegotiate the partner contract.
2. Move final slot verification to checkout commit.
3. Show **estimated availability** labeled clearly as unconfirmed.
4. Change scope or launch timing.

That is an evidence-backed product/business decision, not merely "optimizing code."

## 36. Managing requirement changes and spec versions

Once requirements stabilize, reality still shifts: new regulations, user research insights, partner API updates, or market changes.

### Changes ripple widely

Example: changing cancellation cutoff from **24 hours** to **12 hours**.

Inspect:

- UI policy text.
- API validation and commit-time policy.
- Reminders and scheduled jobs.
- Refund/fee logic.
- Timezone calculations.
- Exact-boundary tests.
- Help center documentation.
- Bookings created prior to the policy change.

Changing a constant `24` to `12` alone misses most of those impacts.

### What a change request should contain

| Field | Content |
| --- | --- |
| Change ID | `CR-017` |
| Original requirement | `FR-CANCEL-03` |
| Proposal | Change cancellation window 24h → 12h |
| Rationale | User research / regulation / business decision |
| Proposer/approver | Roles and accountability |
| Impact | UX, API, DB, tests, ops, support |
| Rollout plan | Versioning, migration, feature flag if needed |
| Verification | Boundary tests at 11h59 / 12h00 / 12h01 per convention |
| Rollback | Conditions and plan |

### Baselines are not permanent freezes

A **baseline** is an approved spec snapshot serving as a reference for design, testing, or sign-off. Changes can still be approved, accompanied by **history, impact analysis, and decision origin** so teams know which product version meets which spec version.

### "Done" requirements are not yet measured in production

Passing acceptance tests in staging differs from validation under live traffic. Distinguish:

- **Implementation complete:** code finished per criteria.
- **Verification passed:** tests passed in defined environments.
- **Release ready:** release gates satisfied.
- **Production outcome validated:** live metrics hit user/business goals.

Each stage carries distinct owners and evidence.

## 37. Minimum sufficient requirements artifacts

Not every project needs hundred-page binders. A lean artifact set might include:

| Artifact | Purpose | Notes |
| --- | --- | --- |
| **Problem statement** | Goals and target impact | Not a tech wishlist |
| **Stakeholder/context map** | Users, environments, constraints | Updated from research |
| **User journeys/scenarios** | Real tasks and branches | Include adverse cases |
| **User stories/use cases** | Functional behaviors and outcomes | Do not replace rule/data contracts |
| **Business rules/state model** | Invariants, conditions, transitions | Vital for concurrency |
| **Data/API contracts** | Interfaces and data semantics | Versions, errors, auth, compatibility |
| **Quality scenarios** | Measurable load/env/threshold specs | State methods and bounds |
| **Acceptance criteria/tests** | Pass/fail evidence | Positive, negative, boundary |
| **Assumption/risk log** | Unknowns and risk levels | Owners and deadlines |
| **Decision/change log** | Rationale for trade-offs | Linked to requirement IDs |
| **Traceability map** | Needs → tests linkage | Scaled to project size |

### Useful requirement metadata

```yaml
id: FR-BOOK-02
title: Confirm an available appointment
source: "Workshop clinic operations + patient interviews"
owner: "Product owner"
priority: Must
status: Approved
version: 2
context:
  actor: authenticated_patient
  trigger: confirm_selected_slot
statement: >
  The system shall confirm an appointment only when
  capacity is available at the commit boundary.
acceptance_tests:
  - T-BOOK-07
  - T-BOOK-08
related_quality_requirements:
  - QR-PERF-01
  - QR-SEC-01
open_questions: []
```

This is an **illustrative metadata structure**. `status: Approved` here represents a hypothetical requirement lifecycle, unrelated to any lesson file metadata.

### Documentation quality means usability

One concise page with use cases, invariants, open questions, and solid tests beats 50 pages of boilerplate. Good requirements help **others make consistent decisions**; length alone proves nothing.

## 38. Case study 1: clinic medical appointment booking

### Initial problem

The clinic takes bookings by phone. At peak hours, receptionists flip through logs repeatedly and sometimes double-book; patients cannot be sure their slot is secured.

A target goal might be:

> Within three months post-launch, reduce double-booking rates and receptionist rescheduling time relative to the legacy-process baseline.

Before committing to exact percentage cuts, measure the baseline and verify data sources; never write "cut by 80%" just to look impressive.

### Stakeholders and context

| Group | Need | Context |
| --- | --- | --- |
| Patient | Find right time, clear confirmation | Mobile, possibly weak network |
| Receptionist | Fast view/edit/cancel | Front-desk PC, busy queue |
| Doctor | Accurate, non-overlapping schedule | Shifts, sudden changes |
| Manager | Capacity and cancellation visibility | Summary reports |
| Security/ops | Privacy, post-failure recovery | Multi-user and integrations |

### Functional requirements

| ID | Requirement | Special cases |
| --- | --- | --- |
| `FR-CLINIC-01` | Search slots by facility, doctor, date | Flag staleness/version if cached |
| `FR-CLINIC-02` | Book valid slot within capacity | Two users racing for one slot |
| `FR-CLINIC-03` | Patients view/cancel own bookings | Reject others' bookings |
| `FR-CLINIC-04` | Receptionists modify per role/policy | Completed or locked bookings |
| `FR-CLINIC-05` | Record and send post-create/cancel notifications | SMS/email failures |
| `FR-CLINIC-06` | Look up booking status by request ID | Lost response after commit |

### Illustrative quality requirements

| ID | Scenario | Hypothetical target |
| --- | --- | --- |
| `QR-CLINIC-01` | Search slots under defined workload/env | p95 under 1.5 s |
| `QR-CLINIC-02` | One app node crashes | Reads/search recover within 30 s |
| `QR-CLINIC-03` | Tenant A user reads tenant B record | 100% of defined tests deny |
| `QR-CLINIC-04` | First-time user books on device matrix U | Completion meets study threshold |
| `QR-CLINIC-05` | Backup recovery after DB node loss per model F | Tested RPO/RTO |

### A transaction model

```mermaid
sequenceDiagram
    participant U as Patient
    participant API as Appointment API
    participant DB as Database
    participant N as Notification worker
    U->>API: Confirm(slot, request_id)
    API->>API: Verify identity + policy + input
    API->>DB: Conditional booking + idempotency record
    DB-->>API: Commit success, appointment_id
    API-->>U: CONFIRMED + appointment_id
    API-->>N: Event via reliable contract mechanism
    N-->>U: Notification on success
```

This diagram expresses **design intent** and does not automatically guarantee lossless event delivery post-commit. Stronger guarantees may require transactional outboxes alongside idempotent publishers and consumers.

### Essential acceptance tests

1. Single user books valid slot: creates one booking, returns ID.
2. Two users race on capacity=1 slot: only one confirms per invariant.
3. Client retries after timeout: zero duplicate bookings for same intent.
4. User A queries B's booking ID: denied read/edit.
5. SMS fails after DB commit: booking persists, retry/alert triggers.
6. Mobile browser on weak network: UI never declares "failed" on timeout alone.

### Decision boundaries

Are temporary holds allowed? For how long? Is prepayment required? What refund policy applies to cancellations? These are **business questions DB choices cannot answer**, requiring stakeholder sign-off.

## 39. Case study 2: e-commerce, payment, and consistency

### Problem

A store wants "fast one-click checkout." Engineering risks streamlining checkout steps while overlooking **retries after lost responses** and **finite inventory**.

### Context of use

- Shoppers on mobile with spotty connections.
- Flash-sale surges on the same SKU.
- External payment gateway with independent latency/availability.
- Inventory system managing stock and holds.
- Customer support needing order/refund reconciliation.

### Requirement decomposition

```text
BR-01:
  Reduce checkout cart abandonment.

UR-01:
  Shoppers know clearly whether their order and payment succeeded.

FR-01:
  Show itemized total, fees, shipping address, and payment method
  before confirmation.

FR-02:
  Create one order per valid checkout intent;
  retries never create duplicate orders per idempotency policy.

FR-03:
  Confirm quantities only within defined inventory rules.

FR-04:
  Track order/payment states via an explicit state machine.

QR-01:
  Display outcomes within target latency under defined load/env.

QR-02:
  Never write sensitive payment credentials to application logs.
```

### Payment state machine

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PAYMENT_PENDING
    PAYMENT_PENDING --> PAID: Payment confirmed
    PAYMENT_PENDING --> PAYMENT_FAILED: Definitive failure
    PAYMENT_PENDING --> RECONCILING: Response unknown/timeout
    RECONCILING --> PAID: Verified success
    RECONCILING --> PAYMENT_FAILED: Verified failure
    PAID --> REFUNDED: Refund completed
```

`PAYMENT_PENDING` or `RECONCILING` **must never arbitrarily flip to failed** merely because a client timed out. Account for delayed callbacks and payment-provider reconciliation.

### Quality and trade-offs

Product catalog caching speeds browsing, yet **inventory checks at commit** demand strong guarantees. Accepting orders during network partitions can clash with "never oversell."

System choices:

- Reject or defer confirmation when authoritative stock is unreachable.
- Pre-allocate regional inventory quotas.
- Allow bounded oversell backed by compensation rules if business accepts.

These are **requirement and risk decisions**, not default cache settings.

### Key tests

| Test | What must be proven |
| --- | --- |
| Double-click checkout | One intent triggers no duplicate side effects |
| Gateway timeout post-charge | Retrying never double-charges |
| Two buyers race on last item | Outcome honors inventory invariant |
| Post-delivery refund | Only valid states and roles permitted |
| True payment failure | Order never reports `PAID` |
| Order export | Zero cross-tenant buyer data leaks |

### Lessons learned

"Checkout" works only when **workflows, uncertain states, and invariants** are specified. "Fast and available" must pair with **transactional correctness** and external payment realities.

## 40. Case study 3: cross-device learning platform

### Initial request

"Learners view lessons and complete exercises on the learning platform."

Ignoring context can produce a great desktop website while learners actually:

- Use smartphones in brief sessions.
- Lose signal while reading or watching video.
- Switch from phone to laptop.
- Resume exactly where they left off.
- Use screen readers or keyboard navigation.
- Hold varying permissions across courses or organizations.

### User task

```text
As a learner,
I want to resume an unfinished lesson on another device,
so that I don't lose my progress.
```

### Requirement breakdown

| Group | ID | Requirement |
| --- | --- | --- |
| Functional | `FR-LRN-01` | Save lesson completion per user/course/lesson |
| Functional | `FR-LRN-02` | On reopen, display versioned saved progress |
| Functional | `FR-LRN-03` | Allow downloading permitted content offline per policy |
| Functional | `FR-LRN-04` | Sync offline progress once connectivity returns |
| Functional | `FR-LRN-05` | Restrict gated course content to authorized learners |
| Quality | `QR-LRN-01` | Reading flow works across device/browser matrix |
| Quality | `QR-LRN-02` | Keyboard and screen-reader navigation pass test plan |
| Quality | `QR-LRN-03` | Syncing preserves confirmed progress per conflict policy |
| Quality | `QR-LRN-04` | Resume API meets p95 latency under defined workload |

### Questions requiring confirmation

When two devices study the same lesson simultaneously:

- Is "progress" page position, percentage read, quiz score, or a **completed** flag?
- Can completed status revert to incomplete?
- If a learner edits quiz answers offline after submitting online, which policy wins?
- Is actual study duration audited or only completion state?
- Must offline downloads expire when course access is revoked?

### Modeling data and ordering

Example logical schema:

```json
{
  "learner_id": "U-42",
  "course_id": "CS-101",
  "lesson_id": "L-02",
  "progress_version": 7,
  "completed": true,
  "last_observed_at": "2026-11-29T09:00:00Z"
}
```

`last_observed_at` alone **is not** a complete conflict-resolution mechanism when device clocks skew. Define versions, merge semantics, authoritative sources, and legal state transitions.

### Context-driven tests

1. Learner completes reading and quiz on small smartphone.
2. Loses connection mid-completion; UI shows clear `LOCAL_PENDING_SYNC` state.
3. Switches to laptop post-sync; progress reflects rules cleanly.
4. Two offline devices produce conflicting edits; policy resolves without silent data loss.
5. Course access revoked; app prevents unauthorized offline access per policy.
6. Keyboard-only navigation; proper labels and focus order throughout.

### The true goal

Not just "a progress bar." The goal is **letting learners resume reliably** across changing devices and networks. Functional, quality, and context requirements jointly shape the design.

## 41. Case study 4: sensor telemetry in unstable networks

### Problem

An operations team places temperature sensors in warehouses reporting periodically to a server. Managers want charts and threshold alerts.

### Sources of requirements

- Operations managers want timely alerts.
- Technicians must distinguish offline sensors from slow networks.
- Data teams need measurement history for analysis.
- Security requires source authentication and facility-scoped viewing.
- Hardware faces low bandwidth and tiny RAM.

### Functional requirements

```text
FR-IOT-01: Every reading must include sensor_id, sequence/epoch,
           measured_at, unit, value, and quality flags.

FR-IOT-02: Gateway accepts valid records, authenticates source,
           and stores per defined data protocol.

FR-IOT-03: Dashboard shows temperature and data freshness,
           distinguishing stale readings from current ones.

FR-IOT-04: System triggers alerts when valid readings satisfy
           threshold and duration policies.

FR-IOT-05: When sensors resend readings after lost ACKs,
           pipeline deduplicates per dedup policy.
```

### Quality requirements

```text
QR-IOT-01: Message size stays within byte limit defined for
           the chosen link/protocol configuration.

QR-IOT-02: Under connectivity outages up to X hours in failure model F,
           sensor/gateway buffers at least Y valid samples
           and drains on reconnect per retention policy.

QR-IOT-03: Alerts for valid events dispatch within T
           assuming source clocks and network stay within bounds B.

QR-IOT-04: UI marks a sensor STALE if no fresh readings arrive
           within window W, never presenting old values as live.
```

Variables `X, Y, T, B, W` are **open questions requiring accountable owners** prior to acceptance—never fill them with ungrounded numbers.

### Time ordering

A sensor may record an earlier `measured_at` that arrives late due to outages. Sorting charts purely by arrival time distorts temperature history; trusting skewed sensor clocks blindly also distorts charts.

Therefore, specify:

- **Event time vs. ingestion time**.
- Clock-skew and late-event policies.
- Deduplication keys by sensor/epoch/sequence.
- Watermarks/retention or windowed updates.
- Display freshness and alert latency bounds.

### Invariant questions

"Never miss a threshold breach within the failure model" is testable only after defining **max latency, offline behavior, broken sensors, and duplicate alerts**. "Never lose data under any circumstances" is unrealistic without resource bounds and a failure model.

### Lessons learned

"Collect temperature data" is insufficient. Understand **hardware/network constraints**, schemas and units, clock trustworthiness, alert rules, and recovery. These directly drive architecture, memory budgets, protocols, and acceptance testing.

## 42. Common misconceptions

### "Requirements are a list of screens"

No. System behavior spans APIs, background jobs, business rules, data, exceptions, and external integrations. Screens show only part of it.

### "If users ask for technology X, we must use X"

Not if X is merely a proposed solution. Understand the underlying problem, goals, and true constraints. Record X as a **constraint** only when contractually or organizationally mandated.

### "Longer specifications are more accurate"

No. Length never substitutes for clarity, necessity, consistency, and verifiability.

### "Functional and non-functional are strictly mutually exclusive"

No. Audit logging is both concrete behavior and serves security/auditability; categorization matters less than verification quality.

### "Functional specs only need the happy path"

No. Bad inputs, dropped networks, races, missing permissions, invalid states, and retries usually determine real correctness.

### "Green unit tests mean we built the right product"

No. Unit tests verify code matches the implemented understanding—not that user needs were discovered accurately.

### "User stories replace use cases, rules, and API contracts"

No. Stories prompt conversation and state value; detailed rules and acceptance conditions still need backing specs.

### "The buyer is the only user"

No. Staff, end customers, operations, auditors, and indirect stakeholders hold distinct needs.

### "Every user of a feature shares the same context"

No. Networks, devices, environments, accessibility, goals, frequency, and error impact vary widely.

### "Usability is subjective and untestable"

False. Test it with defined tasks, completion rates, timings, errors, and user studies stating participants and conditions.

### "Pretty UI equals high usability"

No. Users can admire aesthetics while still making errors or failing tasks.

### "Accessibility serves only a tiny minority"

No. Accessible design aids users in harsh lighting, keyboard workflows, or temporary impairments; verify against target groups and assistive tools.

### "NFRs just need 'fast, secure, stable'"

No. Specify measurement points, workloads, failure models, thresholds, and acceptance conditions.

### "500 concurrent users = 500 requests per second"

No. Concurrency and throughput are distinct quantities shaped by processing latency and user request patterns.

### "p95 = 1 s means every request finishes under 1 s"

No. Upper-tail requests can be far slower; add timeouts, p99, or max bounds when needed.

### "Summing service p99s gives end-to-end p99"

Not in general. Tail latencies of sums depend on distributions and correlations; measure end-to-end under realistic models.

### "99.9% uptime always equals 43.2 minutes downtime"

No. `43.2` minutes holds only for **continuous 30-day time-based SLIs**, not request-based SLOs, business-hour windows, or exclusions.

### "SLO and SLA are identical"

No. SLOs are internal quantitative quality targets; SLAs carry formal contractual commitments and consequences.

### "Having backups means RTO is met"

No. Verify restore duration, keys, permissions, data integrity, hardware, and service dependencies.

### "Security is just turning on HTTPS"

No. It requires authentication, resource-level authorization, credential management, audits, data minimization, retention, and boundary checks.

### "Encrypted data automatically complies with privacy"

No. Systems can still over-collect, misuse data, or grant decryption access to wrong parties.

### "Translated UI strings mean complete localization"

No. Account for dates/times, numbers, currencies, workflows, string expansion, addresses, and cultural/system context.

### "Runs on the developer's laptop means portable"

No. Test across the target OS/browser/device matrix and peripherals.

### "Lots of logs equals good observability"

No. Logs lacking correlation IDs, leaking secrets, or missing diagnostic fields raise risk without helping troubleshoot.

### "Everything users say is fact"

No. Self-reports mix assumptions and memory gaps; triangulate with observation and metrics.

### "Fill vague numbers yourself to keep coding"

No. Inventing "99.99%" or "7-year retention" unapproved creates false commitments. Log open questions and get sign-off.

### "Persona roles equal security roles"

No. Personas model user needs/behaviors; security permissions belong in explicit authorization policies.

### "Testing for HTTP 200 proves the API works"

No. Verify postconditions, transactions, side effects, data integrity, permissions, and failure paths.

### "Client timeout means the server changed nothing"

No. The server may have committed before the response dropped. Use idempotency and status lookup contracts.

### "Seeing an open slot guarantees booking succeeds"

No. Concurrent bookings shift state; enforce capacity at the commit boundary.

### "Quorums or tech buzzwords guarantee invariants"

No. Correct protocols, conditional updates, and concurrency/failure testing are still needed.

### "Every ticketed requirement shares the same priority"

No. Weigh value, risk, obligations, dependencies, cost, and release goals.

### "Marking everything Must is safest"

No. Without prioritization, teams cannot scope feasibly, increasing delays and risking skipped critical tests.

### "A requirement change touches only one function"

No. Policy shifts like cancellation windows ripple through UI, API, DB, schedulers, migrations, support, docs, and tests.

### "Staging acceptance tests replace production monitoring"

No. Staging differs in load, data, faults, and user behavior. Monitor real outcomes and drift post-release.

### "Traceability means tagging every line of code"

No. Link at useful levels for impact and risk analysis without pointless administrative bloat.

### "Working prototype means the system scales"

No. Prototypes mock DBs, skip auth, omit concurrency, and use tiny datasets; prove technical feasibility separately.

### "Approved requirements can never change"

No. Baselines govern change; updates may be vital when new evidence or context emerges, with approved impact assessment.

## 43. Practice exercises

These exercises reinforce **functional – quality – context of use** alongside logic, data, performance, networking, and databases. Open-ended exercises allow multiple valid solutions when assumptions and verification conditions are clear. Attempt them before checking solutions.

**Exercise 1 — Classification.** Given three statements: (A) "Allow searching products by keyword"; (B) "Search API p95 under 1 s under workload W"; (C) "Buyers mostly use phones over weak mobile data." Which layer is each?

**Exercise 2 — Goal vs. feature.** How do "Cut front-desk phone calls" and "Add a cancel button" differ in level? Why does having the button not prove the goal was met?

**Exercise 3 — Stakeholders.** Name five stakeholder groups for warehouse inventory software and one differing need among them.

**Exercise 4 — Context.** A barcode scanner app is used outdoors in bright sunlight while wearing gloves. Name three requirements that shift compared to desk use.

**Exercise 5 — User story.** Write a user story for support staff looking up a customer's request status; note what the story leaves ambiguous.

**Exercise 6 — Use case.** A patient books an appointment slot. State trigger, precondition, postcondition, and two failure branches.

**Exercise 7 — Business rule.** A ticketing system has one seat per slot. Write the mathematical invariant that must hold even under concurrent requests.

**Exercise 8 — State machine.** A `COMPLETED` order receives a `CANCEL` command. Why not allow the transition blindly without policy? Write one acceptance criterion.

**Exercise 9 — API contract.** A booking endpoint takes `slot_id` and an idempotency key. Beyond `201`, name at least four cases the contract must define.

**Exercise 10 — Negative requirement.** Write a negative requirement barring tenant A users from reading tenant B documents.

**Exercise 11 — Vague phrasing.** Rewrite "The system must run fast" as a measurable quality requirement, noting assumptions to confirm.

**Exercise 12 — Concurrency vs. throughput.** Why do 300 concurrent clients not automatically equal 300 req/s? Name one factor linking them.

**Exercise 13 — Little's Law.** In a steady-state model, average throughput is 200 req/s and average time in system is 0.15 s. Calculate average in-flight requests.

**Exercise 14 — p95.** Does a p95 SLO under 500 ms mean zero requests exceed 500 ms? What extra measurements guard tail UX?

**Exercise 15 — Error budget.** With 500,000 SLI-counted requests and a 99.9% success SLO, how many failed requests correspond to the 0.1% budget?

**Exercise 16 — Uptime.** Over a continuous 30-day window, how many downtime minutes correspond to 99.95% time availability? When does this calculation not apply?

**Exercise 17 — RTO/RPO.** A node fails completely and must restore from backups. Distinguish a 20-minute RTO from a 5-minute RPO.

**Exercise 18 — Security.** An authenticated API returns orders by ID without checking owner/tenant. What bug class is this? Write a negative acceptance test.

**Exercise 19 — Privacy.** Does "All data is encrypted" suffice to claim privacy compliance? Ask three follow-up questions.

**Exercise 20 — Usability.** "Easy-to-use UI" is untestable. Write a user-study scenario with task, participant group, metric, and conditions.

**Exercise 21 — Accessibility.** List four checks when a booking form is operated solely via keyboard and screen reader.

**Exercise 22 — Localization.** An app's UI strings are translated to Vietnamese. Name four remaining considerations for the usage context.

**Exercise 23 — Maintainability.** Why is "code must be clean" vague? Propose a concrete criterion tied to changing cancellation window rules.

**Exercise 24 — Observability.** When the slot search API fails in production, name three telemetry types needed and one item never to log.

**Exercise 25 — Data semantics.** What conventions is `timestamp=1700000000` missing for two systems to interpret it consistently?

**Exercise 26 — Offline.** Learners complete lessons offline and sync on another device. Name at least three mandatory requirement decisions beyond "supports offline."

**Exercise 27 — Elicitation.** A stakeholder claims "All users want automated doctor recommendations." Name two ways to verify before scoping it in.

**Exercise 28 — Assumptions.** Product assumes all patients have email. Write one assumption log row with risk if wrong and verification method.

**Exercise 29 — Requirement quality.** Which quality criteria does "The app must run ultra-fast on all devices, use tiny resources, and be 100% secure" violate?

**Exercise 30 — Acceptance criteria.** Write two Given–When–Then scenarios for cancellation: one valid and one rejected for being past cutoff.

**Exercise 31 — Quality scenario.** Write the six parts of a scenario where the search service loses one application node.

**Exercise 32 — Traceability.** Why link `UR-01→FR-02→T-07`? If `FR-02` rules change, what must be checked?

**Exercise 33 — MoSCoW.** Classify three ticketing requirements: no overbooking, favorite-seat suggestions, reminder emails. Explain why priority depends on goals.

**Exercise 34 — Trade-offs.** Caching cuts p95 from 1 s to 100 ms while showing up to 20 s stale data. Can listing views and final-seat purchase decisions share the same caching rule?

**Exercise 35 — Technical spike.** A partner API has not proven atomic slot holds. Define the spike question, expected output, and risks to report.

**Exercise 36 — Change impact.** Cancellation cutoff changes from 24 hours to 12 hours. List at least five system or doc areas to review.

**Exercise 37 — Test scope.** Unit tests for cancellation cutoff pass, yet production sees late cancellations due to races. What extra testing/guarantees are needed?

**Exercise 38 — E-commerce case study.** A client times out after the payment gateway already charged. Write one functional requirement preventing double-charging on retry and one requirement on result status.

**Exercise 39 — Learning platform case study.** Two offline devices edit progress concurrently with skewed device clocks. Why is wall-clock last-write-wins not automatically right?

**Exercise 40 — Synthesis.** An organization asks: "Build a mobile lab-results viewer app for patients." Outline three stakeholders, four functions, four contextual/measurable qualities, three open questions, and two key acceptance tests.

## 44. Answers and solutions

### Exercise 1 — Three layers

- **A:** functional requirement — keyword search capability.
- **B:** performance quality requirement — p95 bound under workload W.
- **C:** context of use — users, device class, and real network conditions.

All three link together: search functionality must achieve quality targets **within the relevant context**, not unconditionally.

### Exercise 2 — Goal vs. feature

"Cut phone calls" is a **business goal/outcome**; "Cancel button" is a UI feature. Users may miss the button, ignore it, or still call for confirmation. Measure **actual call volume, self-service completion rate, and reasons users contact support**.

### Exercise 3 — Warehouse stakeholders

Examples:

1. Warehouse clerks: fast scanning without manual typing.
2. Warehouse managers: accurate inventory counts and reports.
3. Procurement: early low-stock alerts.
4. Shipping team: packing and dispatch status.
5. IT/security: permissions, backups, hardware, and integrations.

Direct users and decision-makers often hold differing priorities; interview **multiple groups**.

### Exercise 4 — Gloves and sunlight

Expect **larger touch targets**, **high contrast/brightness readable in direct sun**, **resilient scanning under vibration/drops**, and **audio/haptic feedback** if the environment permits. Verify on **real devices** under scenario conditions, not just desktops.

### Exercise 5 — User story

> As a support agent, I want to look up a customer's request status by reference code so I can explain progress clearly.

Needs clarification: who may query, role/tenant scoping, whether private details appear, which statuses exist, max staleness, and whether viewing history or editing is permitted.

### Exercise 6 — Use case

- **Trigger:** patient clicks confirm on selected slot.
- **Precondition:** authenticated, valid slot, required info present.
- **Postcondition:** creates appointment with unique ID/confirmed status within capacity.
- **Exceptions:** (1) slot filled; (2) session expired or network timeout post-commit.

Timeouts require status-lookup/idempotency protocols rather than assuming the request failed.

### Exercise 7 — Slot invariant

For each slot `s`:

\[
0\le \operatorname{confirmedCount}(s)\le \operatorname{capacity}(s).
\]

When capacity=1, `confirmedCount` never exceeds 1 across committed states. **Check-before-write** on stale snapshots fails against races; enforce with transactions/concurrency controls.

### Exercise 8 — State machine

Never allow `COMPLETED→CANCELLED` arbitrarily, as it corrupts billing, records, and audits. Acceptance criterion:

> Given an order in `COMPLETED` status; When the user requests cancellation; Then the system rejects with the defined error code, preserves state, and creates no refund.

If policy permits post-completion returns, specify a separate **refund workflow**.

### Exercise 9 — API contract

At least:

1. Non-existent slot.
2. Slot out of capacity or concurrent race.
3. Missing authentication/authorization.
4. Missing/invalid `slot_id` type.
5. Retry with same idempotency key and payload.
6. Same key with differing payload.
7. DB dependency error or uncertain commit outcome.

Each case needs **responses/statuses and postconditions**, not just an HTTP code.

### Exercise 10 — Negative requirement

> `FR-SEC-01`: For any authenticated user in tenant A lacking explicit authorization to tenant B, the API must never return tenant B document contents across detail, list, search, or export endpoints, per defined policy and test matrix.

Explicit **actions, resource scopes, and boundaries** beat "Never leak data."

### Exercise 11 — Measurable performance

> Under a 70% search / 30% detail mix with 300 concurrent clients, dataset D, and environment E, search API p95 latency measured at the API gateway must be under 1.2 seconds over a 20-minute run with error rate below 1%.

Verify assumed figures, arrival patterns, environment, cache state, and measurement points. **Never treat 1.2 s as a universal standard** without real goal research.

### Exercise 12 — Concurrency differs from throughput

300 clients might send one request every 10 seconds or 10 req/s continuously—yielding vastly different req/s. Throughput depends on **time in system, request patterns, think time, and bottlenecks**. Under steady state, averages relate via Little's Law.

### Exercise 13 — Little's Law

\[
L=\lambda W=200\times0.15=\boxed{30\ \text{average requests}}.
\]

Key condition: steady-state/valid statistical window with both quantities measured across the exact same boundary.

### Exercise 14 — p95

**No.** p95 under 500 ms allows the slowest 5% to exceed 500 ms. Pair with p99, exceedance rates, deadlines/timeouts, or defined maximums.

### Exercise 15 — Error budget

\[
500000\times(1-0.999)
=500000\times0.001
=\boxed{500\ \text{failed requests}}.
\]

This is a **ratio-based SLI budget**, not an allowance to arbitrarily fail 500 business transactions.

### Exercise 16 — Time-based availability

\[
30\times24\times60\times(1-0.9995)
=43200\times0.0005
=\boxed{21.6\ \text{minutes}}.
\]

Holds strictly for **continuous 30-day time-based SLIs** under the assumed sample. Does not apply directly to request-based SLIs or business-hours schedules.

### Exercise 17 — RTO/RPO

**20-minute RTO:** target to restore service to agreed operational state within 20 minutes of an in-scope incident. **5-minute RPO:** maximum data loss measured backward in time from the incident under the defined failure model. Neither replaces real backup/restore tests or incident boundary definitions.

### Exercise 18 — Object authorization

This is **Broken Object Level Authorization / IDOR**. Acceptance test:

> Given authenticated user A and record R belonging to user B / tenant B; When user A sends `GET /records/R`; Then the API returns none of R's data, causes no unauthorized side effects, and logs an audit event per policy.

### Exercise 19 — Privacy

**No.** Ask: for what purpose is data collected; who may read or share it; how long is it retained and how is it deleted? Are copies sent to logs, exports, backups, or third parties? Encryption alone does not solve data minimization, authorization, and retention.

### Exercise 20 — Usability scenario

Example:

> First-time smartphone patients are asked to find and confirm an appointment under test plan U on defined devices/networks; unaided task completion reaches at least 85% within 5 minutes.

Numbers are **illustrative**; verify sample size, recruitment, test conditions, completion criteria, and statistical confidence beforehand.

### Exercise 21 — Accessibility

Four examples:

1. All controls reachable and operable via keyboard with zero focus traps.
2. Focus moves in logical flow order.
3. Inputs carry programmatic labels linked to errors for screen readers.
4. Status updates, errors, and confirmations are announced without relying solely on color.

Verify across browser/screen-reader matrices and applicable accessibility criteria rather than automated tools alone.

### Exercise 22 — Localization

Beyond translated strings, examine **date/time and timezone formats**, number and currency formats, string length/layout expansion, address/phone conventions, holidays, measurement units, and local payment methods.

### Exercise 23 — Maintainability

"Clean code" is subjective and unmeasurable. A more concrete requirement:

> Cancellation window policy must live in a single version-controlled source; changing from 24 hours to 12 hours requires no scattered logic edits across services, and boundary/regression tests must pass in the pre-release pipeline.

This remains a design/quality condition to align with the engineering team—not every system needs identical configuration machinery.

### Exercise 24 — Observability

Include **metrics** (error rate, latency, queue depth), **structured logs** (error codes, request IDs), and **distributed traces** across dependencies. Never log passwords, session tokens, sensitive record bodies, or unnecessary personal data.

### Exercise 25 — Timestamps

Specify **epoch** (e.g., Unix epoch), **units** (seconds vs. milliseconds), signed/unsigned bounds, **timezone/UTC convention**, clock source, and semantic meaning (`created_at`, `measured_at`, or `ingested_at`). A bare number can parse cleanly yet carry the wrong meaning.

### Exercise 26 — Offline study progress

Clarify:

1. Which content/actions work offline.
2. How device-stored data is protected and retained.
3. When progress counts as saved locally vs. server-committed.
4. How concurrent, duplicate, or out-of-order updates resolve.
5. Content access when enrollment is revoked.
6. How pending sync and errors surface to users.

"Supports offline" leaves all of these policies undefined.

### Exercise 27 — Validating user wishes

Interview/observe actual booking tasks to measure **how often recommendation needs arise**, then run prototype usability tests or controlled trials measuring **task success, duration, and suggestion adoption**. Check sample representativeness; never treat "everyone wants it" as statistical data.

### Exercise 28 — Assumption log

| ID | Assumption | Risk if wrong | Verification |
| --- | --- | --- | --- |
| `A-EMAIL-01` | All patients have usable email | Miss confirmations, drop out of signup, exclude non-email users | Audit real signup data; interview patients and receptionists |

Include an owner and deadline; if false, prepare SMS, paper, or alternative confirmation policies.

### Exercise 29 — Violated criteria

Too vague on "ultra-fast," "all devices," "tiny," and "100% secure"; lacks **measurement points, thresholds, workloads, contexts, and threat models**. Goals may conflict on resources/cost, and feasibility is unproven. Split into scoped, owned requirements.

### Exercise 30 — Given–When–Then

```gherkin
Scenario: Cancel appointment within window
  Given appointment A belongs to the authenticated user
    And A is CONFIRMED
    And more than 12 hours remain per defined clock/policy
  When the user requests cancellation of A
  Then A transitions to CANCELLED
    And no duplicate refund triggers

Scenario: Reject cancellation past cutoff
  Given appointment B belongs to the authenticated user
    And B is CONFIRMED
    And 2 hours remain before the appointment
  When the user requests cancellation of B
  Then the API rejects with APPOINTMENT_CANCELLATION_WINDOW_CLOSED
    And B stays CONFIRMED
```

The 12-hour cutoff is assumed for the exercise. Implementation must pin **exact boundary equality**, timezones, and concurrent requests.

### Exercise 31 — Quality scenario for node loss

Sample solution:

- **Source:** fault injection by test team.
- **Stimulus:** one application node killed.
- **Environment:** 3-node cluster, healthy DB, 200 req/s workload W.
- **Artifact:** slot search API.
- **Response:** traffic fails over to healthy nodes without returning wrong data.
- **Measure:** within ≤30 seconds error rate and latency return inside test-plan thresholds.

Agree on all thresholds beforehand and measure **time from fault injection to recovery**.

### Exercise 32 — Traceability

`UR-01→FR-02→T-07` connects **user need → system requirement → test evidence**. When `FR-02` changes, review UX/domain rules, designs/APIs, `T-07` and sibling tests, dependent quality requirements, compatibility, and sign-offs.

### Exercise 33 — MoSCoW

Illustrative split:

- No overbooking: **Must** if mandatory invariant.
- Favorite-seat suggestions: **Could** when v1 prioritizes accurate booking.
- Reminder emails: **Should** if reducing no-shows without blocking core booking.

In another product, reminders might be `Must` if contractually required. Priority depends on **release goals, risks, and legal terms**, not intrinsic feature traits.

### Exercise 34 — Cache vs. inventory correctness

A 20 s cache works for **showing tentative listings** if UX communicates freshness and staleness is acceptable. Yet confirming the **final seat sale** must protect the invariant at commit against coordinated authoritative state—never rely solely on stale cache data.

### Exercise 35 — Technical spike

Question: "Does the partner API provide a way to reserve a slot without exceeding capacity under concurrent requests and retries?" Output: API contract, race/failure trials, latency, error semantics, rollback rules, and limits. If lacking, report risks and propose protocol/partner changes or scope adjustments.

### Exercise 36 — Change impact

Check at least:

1. UI cutoff notices.
2. API validation/cancellation logic.
3. DB transactions/rules at commit.
4. Scheduled jobs/reminders and timezones.
5. Refund/fee policies.
6. Boundary and regression tests.
7. Customer support documentation.
8. Bookings created before the effective date and migration policies.

Owners must decide when the **new rule takes effect** and whether it applies retroactively.

### Exercise 37 — Unit tests are insufficient

Add **integration/concurrency tests** racing cancellations and state changes against DB postconditions inside transactions; apply **conditional updates, optimistic locking/versions, or appropriate locking** at commit. A single-threaded `may_cancel` check still reads stale state.

### Exercise 38 — Checkout timeout

Examples:

> `FR-PAY-01`: Each payment intent carries a stable idempotency key scoped by customer/order and contract; when a client retries the same key, the system returns the durably recorded outcome/status or in-progress state without triggering an independent second charge.

> `FR-PAY-02`: When the gateway response is indeterminate due to timeout, the order enters `PAYMENT_RECONCILING` or equivalent with provider reconciliation; never declare `PAID` or `FAILED` without evidence.

Design must also address **provider idempotency, key scoping, unique constraints, and late callbacks**.

### Exercise 39 — Cross-device progress conflicts

Two device clocks can skew, and timestamps reflect **local device time**, not business causal ordering. Wall-clock last-write-wins can erase valid progress. Define per-**progress-type** version/merge rules—for example, completion may be monotonic in some flows while quiz answers may retain versions or resolve conflicts explicitly.

### Exercise 40 — Lab results app

An outline could include:

**Stakeholders:** patients, clinicians/lab staff, security/operations. Optionally legal representatives, managers, and accessibility specialists.

**Functional requirements:**

1. Authenticated patients view their own authorized result list.
2. Open result details showing values, units, reference ranges, and test date.
3. Download permitted result reports per policy.
4. Receive notifications when results release without leaking sensitive clinical text in push payloads beyond policy.

**Illustrative quality/context requirements:**

1. On smartphone matrix M and test network N, list p95 loads under 1.5 s at workload W.
2. Account A cannot access B's results by swapping object IDs; cross-account/tenant tests within policy scope pass.
3. Result viewing works via keyboard/screen reader per selected accessibility criteria.
4. Under failure model F, backup/restore meets confirmed RPO/RTO; raw lab results never appear in logs.

Thresholds/matrices are **formal templates**, not automatic clinical software standards.

**Open questions:**

- When may results publish: immediately from the lab or after clinician sign-off?
- When may legal proxies/parents view another person's results?
- Can released results be amended or retracted, and how is history displayed?

**Acceptance tests:**

1. Logged-in patient A queries patient B's result ID → API denies/hides B's data and audits per policy.
2. Approved, released result → authorized patient views exact value, unit, status, and source; unreleased results never leak via list, detail, or export.

Real medical systems require clinical user research, release-regulation review, security testing, and risk-matched controls. **"Has a results app" never suffices to define a right, safe product.**

**Exercise summary:** Whenever stating a requirement, identify **the problem it serves, applicable conditions, target behavior or quality, measurement levels, and verification evidence**. Technical choices can then be judged by real outcomes rather than gut feeling.

## 45. Checklist for reliable, verifiable requirements

A requirements document helps only when it drives **decisions and verification**. Apply this checklist across discovery, design, implementation, acceptance, and operations.

### A. Problems, goals, and requirement sources

1. **What is the current problem?** Are there concrete examples or evidence of real impact?
2. **What is the desired outcome?** Separated business outcomes from buttons, APIs, or tech solutions?
3. **Who decides and who is impacted?** Included direct/indirect users, domain experts, QA, ops, and security?
4. **What is each requirement's source?** Interviews, metrics, contracts, or assumptions?
5. **Which statements are facts vs. assumptions?** Do high-risk assumptions have owners and deadlines?
6. **Were real users interviewed/observed?** Not just managers or buyers?
7. **Are product success criteria defined?** Beyond merely clearing a backlog?

### B. Context of use

8. **Who uses it?** Skills, accessibility needs, roles, goals, and consequences of error?
9. **How do tasks unfold?** Real workflows, offline/manual steps, and exceptions?
10. **Where and when?** Lighting, noise, time pressure, interruptions?
11. **Which devices/networks are in scope?** Support matrix and real-world measurements?
12. **Are there offline/weak-network cases?** Which functions stay available, what syncs?
13. **Multiple languages, timezones, locales?** Formats and display rules specified?
14. **Can one user use multiple devices/sessions?** Conflict and state policies defined?
15. **Non-UI stakeholders depending on outputs?** API consumers, reports, ops, partners?

### C. Functional requirements

16. **Does each function state actor, trigger, input, and output?**
17. **Are preconditions and postconditions clear?**
18. **Can business rules be expressed as logic/invariants?**
19. **Are state transitions valid and complete?**
20. **Are resources, actions, and permissions separated?** Read does not grant delete/export.
21. **Does data specify schemas, units, identifiers, and versions?**
22. **Do external integrations specify contracts and failure semantics?**
23. **Are bad inputs, unauthorized access, timeouts, retries, and races covered?**
24. **Is there a way to resolve "unknown" states?** Never treat timeout as failure.
25. **Are negative requirements present to guard invariants?**
26. **Does each requirement have one main intent, an ID, and an owner?**

### D. Quality requirements

27. **Where is performance measured?** API, browser, E2E, DB, or external system?
28. **Are workload, dataset, environment, and measurement window stated?** No contextless p95s.
29. **Are latency, throughput, error rate, and resources covered as needed?**
30. **Is availability measured in minutes or transaction ratios?** With SLI/SLO and scope?
31. **Do reliability/recoverability have tested failure models, RTOs, and RPOs?**
32. **Does security define assets, threat models, and object-level policies?**
33. **Does privacy define data minimization, retention, and access rights?**
34. **What users/tasks/contexts measure usability?**
35. **Does accessibility specify criteria/versions, assistive tech, and test matrices?**
36. **Do compatibility/portability list OS/browser/API version scopes?**
37. **Do maintainability/testability specify change and verification criteria?**
38. **Does observability capture metrics/logs/traces without leaking sensitive data?**
39. **Does every quality scenario have stimulus, environment, response, and measure?**

### E. Checking conflicts and trade-offs

40. **Do any two requirements conflict on latency, consistency, security, or cost?**
41. **Are mandatory invariants separated from optimization goals?**
42. **Are trade-offs backed by measurements and explicit approvers?**
43. **Are hard constraints (contractual, legal, hardware, integration) identified?**
44. **Did tech solutions sneak into requirements prematurely?** Constraint or mere proposal?
45. **Were technical feasibility assumptions tested via spikes/prototypes?**
46. **Can release scope shrink without breaking core safety or minimal goals?**

### F. Acceptance, traceability, and change

47. **Does each function have positive, negative, and boundary acceptance criteria?**
48. **What is the test oracle?** UI toast vs. DB transaction/outbox/real business state?
49. **Do quality requirements have repeatable measurements, data, and test environments?**
50. **Are load, security, usability, accessibility, and resilience tested per risk?**
51. **Does traceability connect needs to tests and system components?**
52. **Are accountable owners assigned to open questions?**
53. **Are requirement versions/baselines and change logs managed?**
54. **When requirements shift, is impact analyzed across UX, API, DB, tests, docs, and ops?**
55. **Are passed tests distinguished from validated product outcomes?**
56. **Is there a post-release feedback loop to adjust requirements?**

### Quick self-check table

| If the prompt only says... | Ask immediately |
| --- | --- |
| "Has search" | Search which fields, filters/pagination, bad inputs, empty results? |
| "App must be fast" | Which task's latency, measured where, p95/p99, under what workload/env? |
| "Never lose data" | Under which failures, when committed, what RPO/RTO? |
| "Must be secure" | Which assets, principals, actions, resources, tenants, and threat model? |
| "Easy to use on mobile" | Which users, devices, networks, tasks, and success rates? |
| "Supports all browsers" | Exact browser/version support matrix? |
| "Works offline" | Which offline functions, local storage, sync/conflict/retention/permissions? |
| "Real-time sync" | Max latency, source of truth, clock/consistency model? |
| "Has reports" | Recipients, formulas, tenant filtering, freshness, export formats? |
| "Every requirement is top priority" | Release goals, Must criteria, risks, and dependency order? |
| "We'll accept it when it's done" | Where are Given–When–Then scenarios, test oracles, and sign-off owners? |

### A practical requirement template

```text
ID:
Title:
Source / stakeholder:
Related goal:
Actor / resource / context:
Preconditions:
Trigger / action:
Outcome and postconditions:
Errors / exceptions / invariants:
Quality / thresholds / applicable environment:
Dependencies and constraints:
Acceptance criteria / test oracle:
Priority / owner / status:
Assumptions / open questions:
Version / change history:
```

Not every ticket needs every field filled. Scale detail **proportionally to risk and decisions required**.

## 46. Glossary and summary big picture

### Key terminology

| Term | Meaning |
| --- | --- |
| **Requirement** | A commitment, behavior, or condition a system or process must satisfy within scope |
| **Business goal** | An outcome the organization seeks, rather than one concrete feature |
| **User need** | What users must accomplish in a given situation |
| **Stakeholder** | Person/group impacted by, interested in, or holding authority over the system |
| **Context of use** | Users, tasks, environments, devices, and real-world usage circumstances |
| **Functional requirement** | Behaviors, services, responses, and rules the system must provide |
| **Quality requirement** | Attributes/quality levels required under stated conditions |
| **Non-functional requirement (NFR)** | Common label for qualities/constraints beyond functional behavior; boundaries blur |
| **Constraint** | Mandatory technical, organizational, legal, or environmental bound |
| **Design decision** | Solution/architecture choice made to satisfy requirements |
| **User story** | Need expression via role, capability, and benefit |
| **Use case** | Actor–system interaction achieving a goal, including main/exception flows |
| **Precondition / postcondition** | Required prior state / guaranteed resulting state after an operation |
| **Business rule** | Logic or business-process rule governing valid behavior |
| **Invariant** | Condition that must always hold at defined states/checkpoints |
| **State machine** | Model of valid states and transitions for an entity or workflow |
| **API contract** | Communication, data, error, auth, and semantic agreement between components |
| **Latency / throughput** | Duration of one task / tasks completed per unit time |
| **p95 / p99** | Percentiles characterizing distribution tails under a chosen calculation |
| **SLI / SLO / SLA** | Service indicator / quantitative target / contractual service commitment |
| **Error budget** | Allowable SLO shortfall over a defined scope and window |
| **Reliability / availability** | Sustaining accurate operation / readiness to serve requests |
| **RTO / RPO** | Recovery time objective / recovery point data-loss objective |
| **Usability** | Effective, efficient, satisfactory task completion in context |
| **Accessibility** | Usable by people with diverse abilities and assistive needs |
| **Localization / internationalization** | Adapting for a locale / engineering for multi-locale support |
| **Maintainability / testability** | Ease of modifying safely / ease of verifying behavior |
| **Elicitation** | Gathering and uncovering needs/requirements from stakeholders and evidence |
| **Persona / JTBD** | User-group archetype / job-and-outcome sought in context |
| **Acceptance criteria** | Concrete conditions for accepting a requirement or work item |
| **Test oracle** | Reference determining whether test outputs are right or wrong |
| **Quality attribute scenario** | Stimulus–environment–response–measure template quantifying quality |
| **Traceability** | Linking origins, requirements, designs, and verification tests |
| **Technical spike / prototype** | Time-boxed technical investigation / trial model testing assumptions |
| **MoSCoW** | Prioritization grouping Must/Should/Could/Won't |
| **Tradeoff** | Balancing competing goals/requirements when not all can maximize together |
| **Baseline / change request** | Approved reference spec version / controlled modification proposal |

### Big-picture diagram

```mermaid
flowchart TD
    A["Real problem and goals"] --> B["Stakeholders + context of use"]
    B --> C["User needs / business rules"]
    C --> D["Functional requirements"]
    C --> E["Quality requirements"]
    B --> F["Constraints and assumptions"]
    D --> G["Acceptance criteria / tests"]
    E --> G
    F --> H["Design options / prototypes"]
    D --> H
    E --> H
    H --> I["Implementation and observability"]
    G --> I
    I --> J["Verification + validation in context"]
    J --> K["Feedback, prioritization, change"]
    K --> C
```

### Five principles to remember

1. **Start from the problem, not the technology.** Know who is impacted, what goals matter, and how tasks actually occur.
2. **Functions are behaviors with true/false conditions.** Cover not just screens, but inputs, outputs, states, invariants, permissions, errors, and concurrency.
3. **Quality requires measurement conditions.** "Fast, secure, usable" means nothing without workloads, environments, users, thresholds, and evaluation methods.
4. **Context defines what "good" means.** Weak networks, tiny screens, urgent situations, or multi-service flows alter requirements drastically.
5. **Requirements are verifiable hypotheses/contracts managed through change.** Acceptance tests, traceability, user research, and live metrics continuously check whether you built the right product.

### Final conclusion

A software product delivers value not merely because it **implements a list of features**. It must achieve **necessary quality** under **conditions users and systems actually face**, honoring rules of data, permissions, timing, and errors.

To move from "build feature X" to a verifiable product, start with stakeholders and context, model behaviors and invariants, set measurable quality criteria, account for adverse conditions, and link every requirement to design and acceptance evidence. When facing unknowns, record them as assumptions or open questions and **gather evidence** rather than inventing confident-looking numbers.

That is the foundation for developing software that is **functionally accurate, high quality, and fit for real-world users**.
