# Gathering User Goals, Actors, and Core Business Scenarios

## 1. Why Must Business Analysis Come Before Architecture Design?

When starting to build a feature, development teams often receive requests such as "add a register button," "create an enrollment API," or "save learners to the `enrollment` table." These descriptions implicitly choose an implementation approach, yet they fail to answer more important questions:

- What outcome does the user actually want to achieve?
- Who is allowed to initiate or participate in the workflow?
- What conditions cause the business operation to succeed, be rejected, or wait?
- Which systems provide the required data?
- When a step fails, what must happen to the data and business state?

**Business analysis** clarifies the problem, goals, actors, scope, and scenarios before turning them into software design. In **Clean Architecture**, the analysis output serves as the input for identifying Domain policies, Use Cases, boundaries, ports, and adapters. If a team uses the UI or database schema as its starting point, business rules easily scatter into controllers, queries, or framework callbacks.

This lesson focuses on how to **gather user goals, identify actors, and describe core business scenarios** using a learning platform example. After completing it, readers will be able to:

1. Identify stakeholders, actors, and the system boundary.
2. Write user goals at the level of meaningful outcomes.
3. Gather information through interviews, observation, documents, and workshops.
4. Describe the main success scenario along with alternative and exception branches.
5. Distinguish business rules from UI or technical requirements.
6. Translate analysis results into use cases and boundaries aligned with Clean Architecture.

## 2. Distinguishing Stakeholders, Actors, and User Goals

These three concepts are related, not synonymous.

| Concept | Meaning | Example in a Learning Platform |
| --- | --- | --- |
| **Stakeholder** | A person or organization with an interest, responsibility, influence, or impact from the system | Learners, instructors, academic affairs office, support team, operations unit |
| **Actor** | A role outside the system under analysis that interacts with the system to achieve a goal or provide/receive information | A learner enrolling in a course; an academic staff member opening a class; a profile service returning account status |
| **User goal** | A meaningful outcome an actor wants to achieve through an interaction or a workflow | A learner completes enrollment in an eligible course |

A stakeholder is not necessarily a direct actor. For instance, the executive board may request completion rate reports without ever using the enrollment feature; they remain stakeholders because they make decisions based on and are affected by the outcomes. Conversely, an authentication service can be a supporting actor even though it is neither human nor the end beneficiary.

### 2.1. Defining the Right System Boundary

Before listing actors, explicitly state which system is being analyzed. For example:

> The system under consideration is the **course enrollment service** of the learning platform. The service receives enrollment requests, validates eligibility, creates enrollments, and returns results. The learner profile service, payment gateway, and notification system are external systems.

Once the boundary is clear, an actor is a role or system located **outside** the boundary that interacts with it. An internal module such as `EnrollmentRepository` is not a use-case actor; it is an internal implementation component. If the analysis scope changes from the entire platform to only the enrollment service, a previously internal module may become an external system. Therefore, always state the diagram's boundary explicitly.

~~~mermaid
flowchart LR
  LEARNER["Learner"] --> ENROLL["Course Enrollment Service"]
  STAFF["Academic Staff"] --> ENROLL
  ENROLL <--> DIRECTORY["Learner Profile Service"]
  ENROLL <--> COURSE["Course Catalog"]
  ENROLL --> NOTICE["Notification Service"]
  ENROLL --> REPORT["Reporting System"]
~~~

The context diagram shows who interacts with the enrollment service and which systems lie outside its scope. It does not yet describe classes, databases, or source-code dependency directions.

### 2.2. Classifying Actors

- **Primary actor:** initiates the use case to achieve a goal. Example: a learner requesting course enrollment.
- **Supporting actor:** provides a service or data so the use case can complete. Example: the learner profile service returning account active status.
- **Offstage stakeholder:** has an interest or regulation that must be respected but does not interact directly in the scenario. Example: the academic affairs office defining prerequisites.

An actor is a **role**, not necessarily a specific person's name, job title, or account. One staff member may hold multiple roles; one role may be held by multiple people. Writing "Learner" rather than a specific person's name keeps scenarios reusable and testable.

### 2.3. Actor Table for the Course Enrollment Example

| Actor/Stakeholder | Type | Goal or Contribution | Questions to Confirm |
| --- | --- | --- | --- |
| Learner | Primary actor | Enroll in an eligible course | Can they cancel or re-enroll? |
| Academic Staff | Primary actor in admin flows | Assist with enrollment or handle exceptions | Which permissions and class scope are allowed? |
| Learner Profile Service | Supporting actor | Provide account status | Which statuses count as eligible? |
| Course Catalog | Supporting actor or data source | Provide schedule, status, and course prerequisites | Which source is authoritative for seat counts? |
| Notification Service | Supporting actor | Send confirmation after enrollment | Sent synchronously or processed in the background? |
| Academic Affairs Office | Stakeholder | Define enrollment policies | Who approves condition changes? |

An external system can be both a supporting actor in one use case and the system under analysis in another analysis. Its role depends on the boundary and goal being examined.

## 3. Gathering Goals and Requirements from Multiple Sources

Requesters often present their desired solution, whereas the analyst needs to uncover the underlying problem and actual outcome. "Add an Enroll Now button" may be a solution; the real goal might be "learners complete enrollment on their own without staff re-entering data." These two phrasings lead to different designs and success criteria.

### 3.1. Information-Gathering Techniques

| Technique | Appropriate When | How to Conduct | Risks to Watch For |
| --- | --- | --- | --- |
| **Interviews** | You need to understand motives, implicit rules, and exception cases | Ask practitioners, decision-makers, and those affected | Answers may reflect imperfect memory or personal opinions |
| **Job shadowing / observation** | Actual workflows differ from documentation or verbal descriptions | Observe several end-to-end executions | Avoid disrupting work; pay attention to private data |
| **Document analysis** | Existing forms, policies, API contracts, or reports exist | Cross-check versions, owners, and effective dates | Documents may be outdated or describe an idealized process |
| **Workshops** | Multiple teams have differing viewpoints or dependencies | Collaboratively map flows, align terminology, and resolve open decisions | Vocal participants may overshadow other groups |
| **Data / incident analysis** | You need frequencies, bottlenecks, and failure causes | Review authorized logs, tickets, reports, and metrics | Correlation does not prove causation |
| **Prototyping** | User experience or step ordering is hard to articulate | Let users try a draft and ask about expected outcomes | Do not confuse UI feedback with policy confirmation |

Do not interview only the project sponsor. Frontline users, exception handlers, operations teams, and owners of integrated systems often know conditions that formal documentation omits.

### 3.2. Elicitation Interview Questions

For goals:

- When completing this task, what outcome do you want to achieve?
- Why is that outcome important? What obstacles exist today?
- What makes you consider a single execution successful?
- Without the new feature, how would you handle it?

For actors and permissions:

- Who initiates the process, who approves it, and who receives the outcome?
- Are there roles permitted to handle cases that regular users are not?
- Which external systems supply data or receive information?
- Who is responsible when source data is wrong or a service is unavailable?

For scenarios:

- Before starting, which conditions must be satisfied?
- After each step, what state or data changes?
- Which cases are commonly rejected, delayed, or escalated?
- If the exact same request is sent twice, how must the system respond?
- If a supporting system times out after receiving a request, how do we know whether the operation succeeded?

For policies:

- Which regulation defines this condition, and who has authority to change it?
- Are there differences by course type, time period, learner group, or location?
- If two rules conflict, which one takes precedence?
- Is there an effective date or transition rule for existing enrollments?

### 3.3. Recording Sources and Certainty Levels

Do not turn assumptions into confirmed requirements. Every finding should record its source, confirmer, update date, and status:

| Finding | Source | Status | Needs Clarification |
| --- | --- | --- | --- |
| Learners only enroll in currently open courses | Current academic regulations | Confirmed | No |
| Account must be active | Profile service owner | Confirming | Definition of "suspended" status |
| When full, place on waitlist | Staff interview | Hypothesis | Does this apply to every course? |
| Confirmation email must be sent within a few minutes | Operations requirement | Pending agreement | Define SLA threshold and measurement method |

Clearly marking findings as **confirmed**, **hypothesis**, **conflict**, or **open question** prevents the team from building architecture on details that lack an owner.

## 4. Writing User Goals at a Meaningful Level

A good goal describes **the outcome the actor needs to achieve**, not a list of UI actions or screen names.

| Weak Description | Better Goal | Why |
| --- | --- | --- |
| Open the course page | Find a course matching their eligibility criteria | States a meaningful outcome |
| Click the Enroll button | Complete enrollment in an eligible course | Does not tie the goal to a specific UI |
| Insert a row into the `enrollment` table | Create a valid enrollment and receive confirmation | States the business outcome |
| Call the learner check API | Verify the learner is eligible to enroll | States the purpose of the required data |

### 4.1. Goal Levels

Goals can be grouped by scope:

- **Strategic goal:** broad organizational outcomes, such as increasing the rate of learners completing self-service registration.
- **User goal:** a complete outcome an actor wants to achieve in one interaction, such as successfully enrolling in a course.
- **Subfunction:** a smaller step serving a larger goal, such as searching for a course, verifying status, or viewing a class schedule.

Use cases should typically focus on a user goal or a meaningful system behavior. Do not turn every click or every data field into a separate use case if they are merely minor steps within the same goal.

### 4.2. Goal Capture Template

~~~text
Primary Actor:
Goal:
Value Delivered:
Entry Conditions:
Expected Outcome:
Scope / Boundaries:
Related Stakeholders:
~~~

Example:

~~~text
Primary Actor: Authenticated Learner
Goal: Complete enrollment in a course that is still accepting enrollments
Value Delivered: Secures a seat and knows their enrollment status
Entry Conditions: Course exists and allows enrollment
Expected Outcome: A valid enrollment is recorded with a reference code
Scope / Boundaries: Excludes tuition payment and enrollment cancellation
Stakeholders: Learner, academic affairs office, learner profile owner
~~~

Scope/boundaries are critical. Without explicitly stating "excludes payment," teams might pull payment gateways into the use case without proper requirements or ownership.

## 5. Building Core Business Scenarios

A **scenario** describes a concrete path through interactions between actors and the system toward achieving—or failing to achieve—a goal. One use case can have one main success scenario and multiple alternative or exception branches.

A useful specification typically includes:

1. Use case name and goal.
2. Primary actor, supporting actors, and related stakeholders.
3. Trigger (initiating event).
4. Preconditions (conditions true before starting).
5. Main success scenario.
6. Alternative flows (valid alternate paths that remain meaningful).
7. Exception/error flows (errors or conditions preventing continuation).
8. Postconditions (state after completion).
9. Business rules and open questions.

### 5.1. Main Success Scenario

The main flow describes the most common path when all necessary conditions are satisfied. Each step should state the actor or system performing an action and its observable result.

**UC-ENR-01 — Enroll in Course**

| Attribute | Description |
| --- | --- |
| Goal | Learner completes enrollment in an eligible course |
| Primary Actor | Learner |
| Supporting Actors | Learner Profile Service, Course Catalog |
| Trigger | Learner submits a course enrollment request |
| Preconditions | Learner is authenticated; course can be looked up |
| Postconditions on Success | Exactly one enrollment exists; system returns enrollment code and status |

**Main Success Flow:**

1. Learner selects a course and submits an enrollment request.
2. System identifies the learner from the authentication context and validates input data.
3. System retrieves course information and verifies that the course is accepting enrollments.
4. System queries the profile service for the learner's active status.
5. System checks the remaining business conditions.
6. System creates an enrollment for the learner–course pair.
7. System returns the enrollment code along with a success status.
8. System records a confirmation notification request per the agreed policy.

This scenario specifies **what happens**, without prescribing a React screen, Express controller, or specific PostgreSQL table.

### 5.2. Alternative and Exception Flows

Never document only the happy path. Branches express critical policies and often expose unclear boundaries.

| Branch ID | Condition | Expected Behavior | Final State |
| --- | --- | --- | --- |
| A1 | Learner is already enrolled in the course | Return "already enrolled" or respond per idempotency policy | No second enrollment created |
| A2 | Course has not opened enrollment yet | Reject with reason that enrollment is not open yet | No new enrollment |
| A3 | Course is closed | Reject per business rule | No new enrollment |
| A4 | Learner is inactive | Reject per eligibility policy | No new enrollment |
| E1 | Profile service does not respond | Report integration error or place request in pending state per policy | Do not falsely conclude the learner is suspended |
| E2 | Database rejects write due to unique constraint | Map to already-exists result if matching that constraint; report other errors separately | At most one enrollment |
| E3 | Connection drops after DB write succeeds but before response reaches client | Allow client to query status or safely retry using an idempotency key | No duplicate record created |
| E4 | Notification recording fails after enrollment succeeds | Keep the created enrollment; handle redelivery via notification mechanism | Do not lose the business outcome |

**Alternative flows** are not always errors. "Already enrolled" can be a valid outcome if the operation is designed to be idempotent. Conversely, "profile service timeout" is a technical error and must not be conflated with "learner ineligible."

### 5.3. Preconditions and Postconditions

- **Precondition** is a condition that must be true before the use case begins, such as an authenticated identity. If the system must perform that step itself, represent it as a step or separate use case rather than silently assuming it.
- **Postcondition** describes what must be true after the use case finishes, both on success and on failure.

For course enrollment:

- On success: at most one enrollment record exists for the learner/course pair; the result includes a reference code.
- When rejected because the course is closed: no new record is created.
- When the profile service is unavailable: the system must not turn a technical error into an inactive-account conclusion.
- When notification has not been sent yet: the committed enrollment state remains preserved, and there is a retry path if the notification request was accepted.

Writing postconditions helps define transaction boundaries, idempotency requirements, and recovery responsibilities. This is vital before deciding between synchronous HTTP, a message queue, or an outbox.

## 6. Separating Scenarios, Business Rules, and Quality Requirements

These categories complement one another, yet keeping them separate prevents turning a technical solution into a policy.

| Category | Question Answered | Example |
| --- | --- | --- |
| **User goal** | What outcome does the actor want to achieve? | Enroll in a course |
| **Scenario** | How do the actor and system interact to achieve the outcome? | Select course → verify → create enrollment → receive code |
| **Business rule** | What must hold true according to policy? | A learner cannot have two enrollments for the same course |
| **Functional requirement** | What behavior must the system provide? | The system must return the enrollment status and reference code |
| **Quality attribute / non-functional requirement** | What quality level must the behavior meet? | 95% of requests complete within the agreed latency threshold |
| **Constraint** | What limit or mandatory condition governs the solution? | Must integrate with the existing profile system |

For example, "must use PostgreSQL" is typically a constraint or technical decision; it is not a business rule. "Each learner has at most one enrollment per course" is a business rule. "At most one record" may be enforced with a unique constraint, but the implementation mechanism does not change who owns the rule's meaning.

Quality requirements need measurable criteria and test conditions. Saying "the system must be fast" is insufficient. Define load, latency percentiles, measurement points, error scope, and infrastructure conditions before using it to make architectural decisions.

## 7. From Business Analysis to Clean Architecture

Only after understanding goals, actors, and scenarios does the team have a basis for identifying software components. Avoid mechanically mapping each actor to a class, each scenario step to a service, or each noun to an entity. Examine **rules, states, and responsibilities** first.

### 7.1. Transformation Map

| Analysis Output | Design Question | Resulting Clean Architecture Component |
| --- | --- | --- |
| Goal "enroll in course" | Which workflow must the system execute? | `EnrollStudent` Use Case |
| Rule "course must be open" | Which concept owns this invariant? | `Course` Entity / Domain policy |
| Learner initiates via HTTP | How is the request translated into input? | Inbound HTTP controller / adapter |
| Needs to read course data | What read behavior does the use case need? | `CourseReader` port |
| Needs to check learner status | What does the use case need to ask? | `StudentStatus` port |
| Needs to record a unique enrollment | What must the persistence contract guarantee? | `EnrollmentWriter` port |
| Prisma implements persistence | How is the contract translated into DB operations? | Persistence adapter |
| Profile service has its own API | How are protocols and errors translated? | Integration adapter |
| Selects implementations at startup | Who instantiates and wires objects together? | Composition root |

### 7.2. Post-Analysis Dependency Diagram

In the diagram below, an arrow `A → B` means source code `A` depends on `B`:

~~~mermaid
flowchart TB
  subgraph OUT["Outer Layer / Adapters and Drivers"]
    HTTP["HTTP Controller"]
    DB["Prisma Enrollment Adapter"]
    STUDENT["Student Directory HTTP Adapter"]
    ROOT["Composition Root"]
  end
  subgraph APP["Application"]
    UC["EnrollStudent Use Case"]
    COURSEPORT["CourseReader port"]
    STATUSPORT["StudentStatus port"]
    WRITEPORT["EnrollmentWriter port"]
  end
  subgraph DOMAIN["Domain"]
    COURSE["Course / Enrollment policies"]
  end
  ROOT --> HTTP
  ROOT --> DB
  ROOT --> STUDENT
  ROOT --> UC
  HTTP --> UC
  UC --> COURSEPORT
  UC --> STATUSPORT
  UC --> WRITEPORT
  UC --> COURSE
  DB --> COURSEPORT
  DB --> WRITEPORT
  STUDENT --> STATUSPORT
  COURSEPORT --> COURSE
~~~

The use case knows the goal and the contracts it needs, without knowing Express, Prisma, or the profile service's API format. Adapters know external technologies and internal contracts. The composition root selects implementations and wires the object graph. The business scenario thereby becomes a workflow testable with fake ports without running the entire system.

### 7.3. Do Not Let Actors or UI Dictate the Domain Model

An actor is an external role, whereas an entity is an internal model protecting policy. You do not necessarily create a `StudentActor` class just because "Learner" is an actor. You may have a `Student` entity if the domain needs to manage learner state and behavior. Likewise, never pass `HttpRequest`, `UserSession`, or SDK responses into an entity merely because they carry user-related data.

Similarly, a scenario step like "send email" can be represented by an outbound port if the application needs to request notifications. However, the email provider and SDK details belong to the adapter. Whether sending an email is a mandatory part of the enrollment goal or a side effect handled after commit must be confirmed during analysis.

## 8. Managing Scope, Priority, and Traceability

Not every scenario carries equal weight. To define release scope, record:

- **Frequency:** how often does the actor perform it?
- **Value:** what does the outcome contribute to users or the organization?
- **Risk:** would defects cause data loss, policy violations, or major impact?
- **Dependencies:** are other systems or teams required before completion?
- **Uncertainty:** which rules have not yet been confirmed by an owner?

A simple prioritization matrix:

| Scenario | Value | Risk | Uncertainty | Action |
| --- | --- | --- | --- | --- |
| Valid course enrollment | High | High | Medium | Clarify and implement early |
| Send confirmation email | Medium | Low | Medium | Confirm SLA threshold and retry mechanism |
| Staff manual enrollment edit | Medium | High | High | Hold workshop on permissions and audit |
| Cancel enrollment | High | High | High | Analyze seat-release and refund policies separately |

### 8.1. Traceability Matrix

Each requirement should link to its source, goal, scenario, rule, and verification method. Example:

| ID | Requirement / Rule | Source | Scenario | Expected Component | Verification |
| --- | --- | --- | --- | --- | --- |
| BR-01 | Only open courses accept enrollments | Academic Affairs | UC-ENR-01, A2/A3 | Domain policy | Unit test open/closed course |
| BR-02 | Account must be active | Profile Owner | UC-ENR-01, A4 | Application + `StudentStatus` port | Test true/false and integration errors |
| BR-03 | One enrollment per learner/course pair | Enrollment Policy | UC-ENR-01, A1/E2 | Application contract + DB constraint | Integration/concurrency test |
| FR-01 | Return reference code on successful enrollment | Product Users | UC-ENR-01 | Use case output + presenter | API acceptance test |
| NFR-01 | Response time within agreed threshold | Operations | UC-ENR-01 | Adapter, DB, runtime | Performance test |

Bidirectional traceability answers: "Where did this requirement come from and who confirmed it?" as well as "If this rule changes, which scenarios and tests must be updated?" When a requirement is removed, the team can identify components that are no longer needed.

## 9. Common Analysis Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Starting with screens or endpoints | Workflow gets locked into one channel | Ask about the goal and outcome the actor wants |
| Calling every stakeholder an actor | Confusing interaction diagrams, unclear boundary | Identify who actually exchanges data with the system |
| Goals are tiny UI operations | Use cases become overly fragmented | Elevate descriptions to a complete, valuable outcome |
| Documenting only the success flow | Missed policies and error behavior | Analyze alternative branches, exceptions, and postconditions |
| Assuming external APIs are always available | Technical errors get treated as business outcomes | Specify timeouts, retries, and indeterminate states |
| Confusing business rules with technology | Domain depends on framework/database | Separate rules from implementation mechanisms |
| Not recording decision owners | Team guesses when conflicts arise | Record sources, confirmers, and open questions |
| Committing to microservices from day one | Increases operational cost prematurely | Start with module boundaries; split processes when justified |

## 10. Hands-On Exercise

A learning platform wants to add a feature allowing learners to enroll in courses. Currently, learners send requests to academic staff; staff check the course, ask the profile department about learner status, and then enter data into the system. The product team wants learners to perform the workflow themselves.

**Tasks:**

1. List stakeholders, primary actors, and supporting actors; clearly state the system boundary.
2. Write at least two user goals, distinguishing complete goals from UI operations.
3. Prepare interview questions for learners, academic staff, and the profile service owner.
4. Write the main success scenario for the course enrollment goal.
5. Identify at least four alternative/exception branches and their corresponding postconditions.
6. Classify the information into business rules, functional requirements, quality attributes, and constraints.
7. Map the results into use cases, Domain policies, inbound adapters, outbound ports, and adapters.
8. Create a traceability matrix from requirements to scenarios and tests.

**Self-assessment hints:** A solid analysis must state who has authority to confirm enrollment conditions; must not treat a profile service timeout as an inactive learner status; must not create a second enrollment when a request is retried; and must not force the use case to depend on HTTP or an ORM. When facts are missing, record open questions instead of inventing answers.

## 11. Conclusion

Business analysis starts from **outcomes stakeholders need**, identifies **actors actually interacting with the system**, and describes **scenarios from trigger to final state**. Interviews, observation, documents, and operational data complement one another; every finding needs a source and confirmation status. The main success scenario is only part of a use case: alternative branches, exceptions, business rules, and postconditions give the team a complete picture of behavior.

When transitioning to Clean Architecture, goals and scenarios guide Use Cases; invariants guide Domain; interaction needs guide ports; UI and external technologies sit in adapters; and the composition root wires implementations. Clarifying these elements before choosing a framework or schema helps the architecture protect the right policies and change in the right places when requirements actually change.
