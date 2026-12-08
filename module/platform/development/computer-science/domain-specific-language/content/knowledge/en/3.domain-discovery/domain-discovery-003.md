# Use Case Scenarios

During the domain discovery phase of a Domain-Specific Language (DSL), the team needs to understand what work users want to accomplish, under what conditions they interact with the system, and how the system must respond. A **use case scenario** describes a specific situation in which an actor interacts with the system to achieve a goal. It turns a general business description into a sequence of actions, decisions, and outcomes that can be discussed and verified.

Use case scenarios are especially helpful during domain discovery because they help the team uncover concepts, data, rules, states, events, and exceptions that the DSL needs to express. Instead of starting with the question "What statements should the DSL have?", the team can start from actual work: who wants to do what, what starting conditions apply, what steps occur, and what counts as successful completion.

## 1. What Is a Use Case Scenario?

A **use case** describes a goal that an actor achieves by interacting with the system. A use case usually includes multiple scenarios: the main success scenario and alternative or exception cases.

A **scenario** is a specific sequence of interaction steps under a defined set of circumstances. The main success scenario describes the normal path leading to the goal. An alternative scenario describes another option or branch that can still achieve the goal. An exception scenario describes what happens when a condition is not met or a step fails.

For example, the "Book Meeting Room" use case might have the following scenarios:

- The user selects an available room and books it successfully.
- The selected room was just booked by someone else; the user chooses another time slot.
- The user lacks permission to book a room with specialized equipment.
- The calendar system does not respond; the request is kept in a pending state or rejected according to policy.

These scenarios all aim at understanding the room-booking goal and domain rules. They are not a list of individual mouse clicks on a UI. The team cares about business actions, decisions, and outcomes that are meaningful to the domain.

### Distinguishing Use Case and Scenario

| Concept | Meaning | Example |
|---|---|---|
| Use case | An interaction goal large enough to deliver a meaningful result to an actor. | Book a meeting room. |
| Main scenario | The typical sequence of steps leading to a successful outcome. | Choose room, choose time, check availability, confirm booking. |
| Alternative scenario | Another branch of the interaction flow, usually still achieving the goal. | The first room is unsuitable so the user picks another room. |
| Exception scenario | A handling branch when a condition or operation cannot continue as expected. | Calendar service fails so the booking cannot be confirmed. |

In practice, writers sometimes use "use case scenario" to refer to the entire use case description, including main and secondary flows. What matters is that the document makes clear whether it is describing an overall goal or a single specific path.

## 2. Why Use Scenarios in DSL Domain Discovery?

A DSL must express what users actually do and the rules governing that work. Scenarios provide concrete context to uncover this information.

**Clarifying goals and scope.** A scenario shows which goals the system must support and where work starts and ends. This helps avoid pulling activities outside the target domain into the DSL.

**Discovering domain terminology and concepts.** When describing steps, participants commonly use nouns such as room, time slot, booking request, organizer, equipment, and confirmation status. These are candidates for concepts, entities, or values in the domain model.

**Uncovering actions and events.** Verbs such as check availability, hold, confirm, cancel, and notify suggest operations or events that the DSL needs to describe.

**Clarifying business rules.** Conditions such as "only members of authorized departments may book rooms with specialized equipment" or "two meetings cannot overlap in time in the same room" can become constraints and validation conditions.

**Finding states and state transitions.** A request may move from newly created to awaiting confirmation, confirmed, rejected, or cancelled. Scenarios reveal which events cause transitions and who is allowed to perform them.

**Identifying non-functional requirements.** Scenarios also expose requirements for response time, traceability, security, reliability, availability, and recovery when dependent services fail.

**Creating a testing basis.** A clearly written scenario can be converted into test examples, acceptance criteria, or a semantic test suite for the DSL.

## 3. Components of a Use Case Scenario

A scenario can be documented at varying levels of detail. For domain discovery, record enough information for business stakeholders and technical teams to share understanding, while avoiding overly detailed UI interactions unrelated to domain rules.

| Component | Question to Answer |
|---|---|
| Use case name | What goal does the actor want to achieve? |
| Goal | What meaningful outcome does the actor need to reach? |
| System scope | Which system or domain is being described? |
| Primary actor | Who initiates the interaction and receives the direct benefit? |
| Secondary actors | Which people or systems support the interaction? |
| Stakeholders and interests | Who cares about the outcome, rules, or risks of the use case? |
| Preconditions | What must be true before the flow begins? |
| Trigger | What event starts the use case? |
| Main success flow | Which steps bring the actor to the goal? |
| Alternative flows | What other valid options exist during execution? |
| Exception flows | What happens when conditions are not met or operations fail? |
| Postconditions | What is the system state after completion? |
| Business rules | Which policies or constraints govern the steps? |
| Related data | What information is read, created, modified, or exchanged? |
| Assumptions and open issues | What content is unconfirmed or needs further decision? |

Not every use case needs every field. You can use a short template during interviews and fill in details after confirming with authorized individuals.

### Primary and Secondary Actors

An **actor** is a role outside the boundary of the system under consideration that interacts with the system to achieve a goal or support an interaction. An actor can be a human, an organization, or another software system.

- **Primary actor** initiates the use case to achieve a goal. Example: an employee wanting to book a meeting room.
- **Secondary actor** provides services or information to the use case. Examples: an identity service verifying the user, a calendar system checking conflicts, or a notification service sending emails.

The role of secondary actors depends on the chosen system boundary. If modeling only the room-booking service, an external calendar system is an actor. If modeling the entire calendar platform, the calendar component may lie inside the boundary and no longer be an external actor.

Do not confuse an actor with a specific individual. "Meeting organizer" is a role; one person might play that role in one situation and another role in another situation.

### Preconditions, Triggers, and Postconditions

- **Preconditions** are conditions that must be true before the use case begins. Example: the user is logged in and has permission to access the room list.
- **Trigger** is the event that initiates the interaction. Example: the user submits a room booking request for a time slot.
- **Postconditions** describe what must be true after the use case ends. Example: if booking succeeds, a reservation is recorded and the corresponding space is marked occupied for that time slot.

Postconditions should clearly distinguish success outcomes from failure outcomes. A rejected scenario may not create a reservation, yet the system still needs to record the rejection reason or store an audit trail.

## 4. How to Discover and Write Use Case Scenarios

### Step 1: Choose a Business Goal

Start with a goal a role wants to accomplish. The goal should express an outcome, such as "Book meeting room", "Cancel reservation", or "Approve purchase request". Avoid naming after screens or technical actions like "Open room screen" or "Click Save button".

A use case should be sized to produce observable value for the actor. If the goal is too small, documentation easily becomes UI specification. If too large, it may lump multiple independent goals together and obscure boundaries.

### Step 2: Define the System Boundary and Actors

Draw a boundary around the system or domain being explored. List external roles interacting with the system, including users and supporting systems. Note clearly who initiates, who supplies data, and who receives results.

Check actors in both normal flows and exception flows. A support department might appear only during disputes; an external system might be called only when authentication or payment is required.

### Step 3: Write the Main Success Flow

Describe the steps in order from when the actor initiates until the goal is achieved. Each step should express a meaningful action or response:

1. The actor performs an action or provides information.
2. The system checks conditions or performs processing.
3. The system returns a result or creates a change in the domain.
4. The actor proceeds based on that result.

Write in business language; avoid putting class names, database tables, endpoints, or function names into the flow if participants do not yet need those technical details.

### Step 4: Ask "What If Conditions Change?"

At each step, look for possible branches:

- What if data is invalid or missing?
- What if the actor lacks permission?
- What if a resource is no longer available?
- What if a supporting system does not respond?
- What if a business rule blocks the action?
- What if the actor changes their mind, cancels, or goes back to a previous step?
- What if two concurrent requests modify the same resource?

Record each branch at the step where it arises and describe the final outcome. Do not just write "an error occurs"; clarify whether the system preserves data, rolls back changes, enters a waiting state, or asks the user to act.

### Step 5: Extract Rules, Data, and Terminology

Highlight nouns, verbs, conditions, and states appearing in the scenario. For each item, ask domain experts:

- Does this concept have an official definition?
- Which attributes or values are mandatory?
- Who owns or has authority to change it?
- What conditions make it valid?
- Which actions can cause its state to change?
- Are there alternative names or differing interpretations across departments?

This is the step that shifts from business narrative to structured domain understanding. Do not automatically turn every noun into an entity or every verb into a DSL statement. Confirm their meaning and lifecycle first.

### Step 6: Validate with Domain Knowledgeable People

Read through the scenario with the actor or business expert. Ask them to recount a real case, point out missing steps, correct terminology, and confirm conditions. For high-impact decisions, identify who has authority to approve the rule.

Once agreed, convert representative scenarios into test examples or acceptance criteria. When the domain model or DSL changes, revisit the scenarios to ensure they remain supported.

## 5. Complete Example: Book Meeting Room

Suppose the domain under discovery is managing meeting room bookings in an organization. The DSL is intended to support describing booking policies and workflows. The use case below illustrates how to describe the business logic before deciding DSL syntax.

### Use Case Information

| Field | Description |
|---|---|
| ID | UC-01 |
| Name | Book meeting room |
| Goal | The organizer obtains a suitable room during the required time period. |
| Scope | Meeting room booking management service. |
| Primary actor | Employee organizing the meeting. |
| Secondary actors | Authentication service, calendar system, and notification service. |
| Stakeholders | Organizer, facilities manager, operations team, and access control department. |
| Preconditions | User is authenticated and authorized to request room bookings. |
| Trigger | User submits a request to book a room for a specified time range. |
| Success postcondition | Reservation is recorded, time slot is held for the meeting, and organizer receives confirmation. |
| Failure postcondition | No valid new reservation exists; failure reason is provided and logged per policy. |

### Main Success Flow

1. Employee provides start time, end time, attendee count, and equipment requirements.
2. System checks mandatory information and the employee's booking permissions.
3. System searches for rooms meeting capacity, equipment, and requested time range.
4. System displays matching rooms and relevant information.
5. Employee selects a room.
6. System re-checks room availability at confirmation time.
7. System creates the reservation and records organizer, time, room, and meeting purpose.
8. System sends confirmation to the employee and updates the room calendar.

### Alternative and Exception Flows

| Branch Point | Condition | Handling and Outcome |
|---|---|---|
| Step 2 | User lacks booking permission. | Reject request, explain missing permission, and do not create a reservation. |
| Step 3 | No room meets all requirements. | Suggest adjusting time, capacity, or equipment; user may modify the request. |
| Step 6 | Room was just booked by someone else. | Do not confirm that room; display remaining available options for the user to choose again. |
| Step 7 | Calendar data cannot be persisted. | Do not report booking success; handle transaction per consistency policy and provide clear status. |
| Step 8 | Notification service fails after reservation was recorded. | Retain booking outcome per policy; log notification failure and allow retry or alternative-channel notification. |
| After step 7 | User requests to cancel reservation. | Transition to the "Cancel reservation" use case and apply the corresponding cancellation policy. |

### Derived Business Rules

From the scenario, the team can ask questions and confirm the following rules:

- End time must be after start time.
- Room capacity must be at least equal to the attendee count.
- Room must satisfy mandatory equipment requirements.
- A room cannot have two overlapping reservations, unless policy permits a special exception.
- The booker must have permissions matching the room type and booking duration.
- Confirmation must check availability at record time to prevent two concurrent requests from booking the same room.
- Notification failure after successful booking does not necessarily invalidate the reservation; these are two separate outcomes to track independently.

The rules above are initial hypotheses for discussion. The team must confirm them with policy owners before treating them as official rules.

### Discovered Domain Concepts and Data

| Concept | Attributes or Meaning to Clarify |
|---|---|
| Meeting room | Room code, capacity, location, equipment, availability status. |
| Reservation | Booker, room, time, purpose, status, and creation timestamp. |
| Time period | Start time, end time, time zone, and overlap calculation rules. |
| Organizer | Identity, department, booking permissions, and contact info. |
| Equipment requirement | Equipment type, quantity, and mandatory vs. optional condition. |
| Booking policy | Duration limits, advance booking window, priority rights, and cancellation rules. |
| Notification | Recipient, delivery channel, content, delivery status, and retry count. |

### High-Level Flow Modeling

The diagram below shows the main interactions of the use case. It helps stakeholders align on scope and business flow before the team designs the detailed model or DSL syntax.

~~~mermaid
flowchart TD
    A[Employee submits booking request] --> B[Check permissions and data]
    B -->|Invalid| X[Reject and state reason]
    B -->|Valid| C[Find matching rooms]
    C -->|No rooms| D[Suggest adjusting request]
    D --> A
    C -->|Rooms available| E[Employee selects room]
    E --> F[Final availability check]
    F -->|Already booked| G[Show other options]
    G --> E
    F -->|Available| H[Record reservation]
    H --> I[Update calendar and send confirmation]
    I --> J[Booking complete]
~~~

The diagram is a simplified version. In the detailed model, the team can separate recording the reservation, updating the calendar, and sending notifications into operations with distinct statuses to handle errors and retries properly.

## 6. From Use Case Scenarios to Models and DSL

A use case scenario is not DSL syntax. It is an evidence source for deciding which concepts and rules the DSL needs to express. The transition should be carried out in a controlled manner.

| Scenario Element | Domain Modeling Question | Potential DSL Support |
|---|---|---|
| Domain nouns | Is this an entity, value, role, or composite concept? | Type declarations, attributes, or references. |
| Actions | Does the action mutate state or only query information? | Statements, operations, or expressions. |
| Conditions | What condition must hold and who confirms its meaning? | Conditional expressions, constraints, or policies. |
| States | What valid states does the object have? | Enumerations, state machines, or transition rules. |
| Events | What happened and which component needs to react? | Event declarations, handlers, or reactive rules. |
| Actors and permissions | Who is allowed to perform which action? | Roles, permissions, or authorization rules. |
| Exceptions | On failure, how does the system retain or roll back data? | Error mechanisms, alternative branches, compensation, or retries. |
| Supporting systems | Through where are data and operations exchanged? | Integration declarations, adapters, or communication contracts. |

For example, from the room booking scenario, an illustrative representation might take shape as follows:

~~~text
booking_policy MeetingRoomPolicy {
    require booking.end > booking.start
    require room.capacity >= booking.attendeeCount
    prevent overlapping_bookings(room, booking.period)

    authorize organizer to reserve room
    on booking.confirmed notify organizer
}
~~~

This is only a hypothetical example to illustrate how some rules can be expressed. Actual syntax, type names, and semantics must be designed based on a confirmed domain model. Do not copy scenarios verbatim into the DSL without clarifying consistency, scope, and meaning of each construct.

A helpful practice is maintaining traceability links between scenarios, rules, and DSL elements:

| Scenario Ref | Rule or Requirement | Model/DSL Element | Related Test |
|---|---|---|---|
| UC-01, step 2 | Booker must have appropriate permission. | Authorization rule. | Unauthorized user is rejected. |
| UC-01, step 3 | Room must have sufficient capacity. | `capacity` attribute and comparison condition. | Room smaller than attendee count is not suggested. |
| UC-01, step 6 | Must not confirm an already-booked room. | Non-overlap constraint. | Two concurrent requests cannot both confirm the same room. |
| UC-01, step 8 | Send notification after successful booking. | `booking.confirmed` event and notify action. | Notification failure does not report wrong booking status. |

These links allow tracing back from a DSL construct to the business need that created it, while identifying which scenarios need updating when rules change.

## 7. Relationship to Other Modeling Techniques

Use case scenarios are often combined with other techniques. Each technique answers a different kind of question.

| Technique | Focus | When to Use Alongside Scenarios |
|---|---|---|
| UML use case diagram | Actors and interaction goals with the system. | When an overall view of scope and use cases is needed. |
| Activity diagram | Workflows, conditional branches, and parallel processing. | When a flow has many decisions or complex branches. |
| Sequence diagram | Message order between actors and components. | When understanding interactions with supporting systems or concurrency. |
| Domain model | Concepts, attributes, and relationships in the domain. | When turning nouns and data in scenarios into domain structures. |
| Decision table | Combinations of conditions and corresponding outcomes. | When one step combines many business conditions. |
| State model | Valid states and events causing state changes. | When an object's lifecycle has many transitions and rules. |
| User story | Needs from user perspective and desired value. | When managing requirements via backlog; scenarios add interaction details and exceptions. |
| Business process (BPMN) | Workflows across multiple roles, departments, and systems. | When describing cross-organizational coordination or long-running workflows. |

### Use Case Scenarios and User Stories

A user story concisely expresses a need and value, such as: "As an organizer, I want to book a meeting room so I have a suitable space for my meeting." It is useful for capturing requirements at the backlog level.

Use case scenarios dive deeper into how the goal is accomplished: preconditions, main flow, alternative branches, exceptions, and postconditions. The two representations complement each other. User stories do not automatically replace discovering rules and complex edge cases.

### Use Case Scenarios and Business Processes

A business process usually describes a broader workflow that may span multiple roles and organizations. A use case focuses on an interaction goal with a system inside a chosen boundary. When a scenario spans multiple departments, the team may need a process model to show responsibilities and handoff points, then use use cases to describe concrete interactions with each system.

## 8. Level of Detail and Naming Conventions

A good use case focuses on the actor's goal. The level of detail depends on discovery objectives, but several practical guidelines apply:

- Use names starting with a verb and expressing an outcome, such as "Create booking request", "Approve request", or "Cancel booking".
- Keep a use case centered on one primary goal. Split independent goals into separate use cases when they have distinct outcomes and rules.
- Write flows in terms of business actions, without describing every UI interaction or implementation detail.
- Each step should clearly state who acts and how the system responds.
- Anchor alternative branches to the originating step so readers know where the flow returns or how it ends.
- Specify failure postconditions explicitly, especially if data changed before the error occurred.
- Use concrete data examples to clarify rules about time, currency, quantities, permissions, or states.

If a use case has only one or two steps without producing a distinct business outcome, it may be too granular. If a use case encompasses multiple unrelated goals, roles, and outcomes, it may be too coarse.

## 9. Common Mistakes When Writing Scenarios

**Describing the UI instead of the goal.** "User opens the screen, clicks the green button, and selects a tab" ties the description to a specific UI design. Describe the business action and outcome the user needs.

**Writing only the happy path.** This hides critical rules such as rejections, data conflicts, insufficient permissions, exhausted resources, and integration failures. Proactively ask about alternative and exception branches.

**Not defining the system boundary.** When boundaries are vague, the team struggles to separate actors from internal components and easily misassigns responsibilities.

**Using terminology inconsistently.** One word may carry different meanings across departments. Put terms into a glossary and ask authorized stakeholders to confirm.

**Mixing rules into interaction steps.** "User clicks confirm" is an action; "confirmation is only allowed when the room is available" is a rule. Record them separately so rules can be reused across multiple use cases.

**Introducing technical solutions too early.** Do not assume a business step must be implemented via a specific API, database table, or service. First understand the step's purpose and semantics.

**Ignoring post-error state.** If part of an operation succeeded before the next step failed, specify whether data is preserved, rolled back, or moved to a state requiring resolution.

**Not validating with practitioners.** Documentation inferred by the project team can miss manual steps and exceptions. Verify with real examples alongside people who understand the domain.

**Writing too many duplicate scenarios.** Variants differing only in input data can be consolidated into examples or decision tables. Keep scenarios separate when they differ in meaningful rules, flows, or outcomes.

## 10. Use Case Scenario Document Template

You can use the following template during discovery sessions or store it in the project documentation repository. Unclear fields should be marked as open questions rather than filled with assumptions.

~~~text
Use case ID:
Name:
Goal:
System scope:
Primary actor:
Secondary actors:
Stakeholders and interests:

Preconditions:
Trigger:

Main success flow:
  1.
  2.
  3.

Alternative flows:
  A1. At step ... when ...:
      1.
      2.

Exception flows:
  E1. At step ... if ...:
      1.
      2.

Success postconditions:
Failure postconditions:

Business rules:
Domain data and terminology:
Non-functional requirements:
Assumptions:
Open questions:
Verified by:
Version / last updated:
~~~

When a use case has multiple branches, assign codes to each branch such as A1, A2 or E1, E2 and reference those codes in the main flow. This makes communication and testing more precise.

## 11. Turning Scenarios into Test Examples

Scenarios can serve as sources for acceptance testing or DSL semantic tests. Every critical rule should have at least one valid example and one invalid example, where appropriate.

For the room booking example:

| Situation | Inputs or Conditions | Expected Outcome |
|---|---|---|
| Valid booking | Room has enough capacity, is available, user has permission. | Create reservation and emit confirmation event. |
| Invalid time | End time is before or equal to start time. | Reject request and specify the time condition. |
| Insufficient capacity | Attendee count exceeds room capacity. | Room is not considered a valid option. |
| Overlapping time | Room already has an overlapping reservation. | Do not confirm the new booking for that room. |
| Insufficient permission | User lacks permission to book the selected room type. | Reject and record the appropriate reason. |
| Notification failure | Reservation recorded but notification service fails. | Reservation keeps accurate status; notification error handled separately per policy. |

If the DSL supports static checking, some conditions can be detected before execution. Conditions that depend on runtime data, such as whether a room is available, typically need to be checked at execution time. This classification helps determine what belongs to the DSL validator and what belongs to the runtime environment.

## 12. Maintaining and Managing Scenario Changes

Scenarios reflect current understanding of the domain. When policies, workflows, roles, or integrated systems change, scenarios may become outdated. Therefore, every important use case should have an identifier, a designated verifier, an update date, and links to related rules or requirements.

When changes occur:

1. Identify affected use cases and rules.
2. Document the new situation, reason for change, and requesting stakeholder.
3. Update the corresponding main flow, alternative branches, exceptions, or postconditions.
4. Check impact on the domain model, DSL constructs, existing DSL programs, and stored data.
5. Update test examples and re-verify with authorized stakeholders.

If a change causes multiple scenarios to need the same new rule, consider placing that rule into the shared domain model instead of repeating its description in every scenario. This keeps DSL semantics consistent.

## 13. Checklist for Reviewing a Scenario

Before using a scenario as a basis for DSL design, confirm:

- Is the goal clear and does it deliver a meaningful business outcome?
- Have the system boundary and actors been identified?
- Can the main flow be confirmed by people who perform the work?
- Does each step clearly show the acting actor and system response?
- Have important alternative branches, exceptions, and error cases been recorded?
- Do preconditions and postconditions accurately describe domain states?
- Have terms, data, states, and rules been clarified or marked as open questions?
- Has the authority to confirm policies been identified?
- Can test examples be derived from the flows and rules in the scenario?
- Does the scenario link to corresponding requirements or DSL model elements?

The purpose of reviewing is to ensure the scenario is clear enough for discussion and verification. There is no need to turn every scenario into a lengthy document; the level of detail should be proportional to the complexity and risk of the rules being explored.

## 14. Process for Applying Scenarios in a DSL Project

A practical workflow can be organized into the following activities:

1. **Select discovery scope:** identify the domain, goals, and workflows to investigate.
2. **Collect real situations:** interview, observe, read documentation, and ask participants to recount past cases.
3. **Identify actors and goals:** distinguish initiators, supporting systems, and affected parties.
4. **Write main flow:** describe the interaction in business language.
5. **Explore variants and exceptions:** ask about permissions, missing data, conflicts, failures, and mid-process changes.
6. **Extract domain knowledge:** compile lists of terms, data, actions, events, states, and rules.
7. **Validate:** review with practitioners and business authorities.
8. **Link to model and DSL:** translate confirmed rules into appropriate models, language constructs, and tests.
9. **Update with changes:** maintain traceability across scenarios, rules, models, and DSL programs.

Use case scenarios help the team explore a domain through concrete situations that stakeholders can examine together. When goals, actors, main flows, exceptions, and outcomes are clearly described, the team can more accurately determine what the DSL needs to express, which rules it must check, and how it must react to real-world situations.
