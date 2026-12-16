# Modeling Interactions Between Users, Systems, and Dependencies

## Objective

A feature rarely operates in isolation. A user sends a request through an interface; the system validates data and business rules; then the system may call an external service, query a data store, send a message to a queue, or await a response from another component. The final outcome the user sees depends on that entire chain of interactions.

Within the scope of `VALIDATION_TESTING_TEST_DESIGN`, interaction modeling helps the test designer understand who sends information to whom, in what order, under which conditions, and how the system reacts when a link succeeds or fails. This model provides a foundation for building traceable test cases that test the main flow, alternative branches, dependency errors, and post-action effects.

The service's goal is to turn requirements and business rules into test cases with clear inputs, expected results, and traceability. Therefore, interaction diagrams must depict verifiable behaviors rather than merely describing high-level architecture.

## 1. Components of an Interaction Model

### 1.1. User or initiating actor

A user is someone directly interacting with the feature, such as a customer, support agent, or administrator. An actor can also be another system initiating a request via an API, a scheduled job, or an event emitted from another component.

When modeling, determine:

- Which role is permitted to perform the action?
- From which screen, API, or event does the actor start the interaction?
- What data is sent and what data can the actor observe?
- At which steps can the actor cancel, retry, or resume the flow?

Do not merge multiple roles into one generic actor if their permissions or behaviors differ. For example, a customer and a support agent may both view an order yet have different update permissions.

### 1.2. System under test

The system under test (SUT) is the boundary the test aims to verify. This boundary can be a screen, an application, an API, or a business service. State the boundary clearly before drawing a diagram, because a component considered internal in one test may become a dependency in another test.

For example, when testing a scheduling API, the web UI is an external actor and the appointment service is the SUT. When testing the end-to-end flow from UI to appointment service, the UI, API, and internal components may all lie within the system boundary.

### 1.3. Dependency

A dependency is a component with which the SUT must interact to complete a behavior. Depending on the product, a dependency may be:

| Dependency type | Example | What to verify |
|---|---|---|
| Internal service | Appointment service, inventory management, pricing | API contract, sent and received data, business errors |
| External provider | Payment gateway, maps service, email provider | Valid responses, provider errors, timeouts, and rate limits |
| Data store | Database, file storage | Data read or written, consistency, and access errors |
| Queue or event stream | Message broker, event stream | Messages produced, format, duplicate handling, and consumption status |
| Identity system | Authentication or authorization service | Identity, permissions, expired tokens, and rejection results |
| Device or environment | Printer, sensor, card reader | Readiness state, device response, and connection errors |

For each dependency, specify its purpose, protocol or interaction channel, input data, possible return results, and which party handles errors. Do not include every library or technical component in the diagram unless it affects the behavior under test.

### 1.4. Messages and outcomes

An interaction typically has a request message and a response message. Messages should be described clearly enough to identify business-relevant data, such as user ID, resource ID, timestamp, quantity, status, or error code.

Interaction outcomes may be:

- Success response with data or an identifier.
- Business response rejecting the request, such as a resource already booked.
- Technical error, such as inability to connect to the dependency.
- No response within the timeout window.
- Event emitted and processed later, with no direct synchronous response.

Distinguish clearly among "data not found", "ineligible", "dependency failed", and "request sent but outcome unknown". These situations can lead to different messages, states, and retry behaviors.

## 2. Defining Boundaries and Responsibilities Before Drawing

Before modeling, identify the question the test needs to answer. For example: "When a user books an available slot, does the app create the booking exactly once and display the confirmation code?" This question keeps the diagram scoped to interactions that directly influence that behavior.

List actors and dependencies in a table:

| Component | Role in flow | Data sent or received | Inside SUT? |
|---|---|---|---|
| Customer | Selects date and requests booking | Date, time slot, required info | No |
| Booking app | Validates inputs, orchestrates, and displays results | Booking request, booking result | Yes |
| Appointment service | Returns slots and confirms hold | Date, slot ID, booking result | Depends on test scope |
| Notification service | Sends confirmation after successful booking | Recipient address, booking code | Usually a dependency |

This table is an illustrative example. In an actual project, define boundaries according to components and responsibilities agreed upon in product documentation.

A useful diagram captures at least:

1. Which action the actor uses to initiate the flow.
2. Which conditions the SUT checks before calling a dependency.
3. Which dependency is called, with what data, and in what order.
4. Which types of responses can occur.
5. Which state or outcome the SUT turns the response into for the user.
6. Side effects such as saving data, emitting events, or sending notifications.

## 3. Choosing How to Represent Interactions

No single diagram type suits every question. Pick a representation that lets readers see the behavior to verify.

| Representation | When to use | Question answered |
|---|---|---|
| Context diagram | Starting analysis of a feature | Who or which system interacts with the SUT? |
| Use case diagram | Identifying goals and roles | What goal does the actor want to achieve? |
| Sequence diagram | Analyzing call and response order | Which component messages which component, before or after which event? |
| Activity diagram | Describing branching flows and conditions | On which condition does the next action depend? |
| Interaction table | Listing contracts, outcomes, and branches | For each call, what are the data and expected results? |
| State model | Behavior depending on current state | Which event causes an object to change state? |

In test case design, sequence diagrams are often useful when testing integration across multiple dependencies. An interaction table adds concrete data and expected results so testers can execute tests. If a flow has many branches, combine a sequence diagram with a condition table instead of making the diagram overly complex.

## 4. Building a Sequence Diagram

A sequence diagram depicts messages in chronological order from top to bottom. Each vertical line represents an actor or component; each arrow represents a message or call.

### 4.1. Commonly used notations

| Notation | Meaning in test analysis |
|---|---|
| Lifeline | Component participating in the interaction |
| Call arrow | Request or call sent out |
| Return arrow | Response or result returned |
| `alt` | Mutually exclusive branches based on conditions |
| `opt` | An interaction occurring only when a condition is true |
| `loop` | One or more repeated interactions |
| `par` | Interactions that can occur in parallel |
| Note | Rules, assumptions, or limits to watch for |

When drawing, name messages with meaningful business verbs such as `getAvailableSlots`, `reserveSlot`, or `sendConfirmation`. Include just enough important data; do not put secrets, tokens, or unnecessary personal data into diagrams or test evidence.

### 4.2. Example: appointment booking

Suppose illustrative requirements confirm the following rules:

- The user selects a date and requests to view available slots.
- The application validates the date before calling the appointment service.
- When the user picks a slot, the application sends a reservation request to the appointment service.
- If the slot is still available, the service returns a booking code and the application displays confirmation.
- If the slot has just been booked by someone else, the application asks the user to select another slot.
- After successful booking, the application emits a confirmation notification request via the notification dependency.

The following diagram depicts the main flow and key branches:

```mermaid
sequenceDiagram
    actor User as User
    participant App as Booking App
    participant Schedule as Appointment Service
    participant Notify as Notification Service

    User->>App: Select date and request schedule
    App->>App: Validate date and input data
    alt Invalid date
        App-->>User: Display input error
    else Valid date
        App->>Schedule: getAvailableSlots(date)
        alt Slots available
            Schedule-->>App: List of slots
            App-->>User: Display slots
            User->>App: Select slot
            App->>Schedule: reserveSlot(slot, requestId)
            alt Reservation succeeded
                Schedule-->>App: Booking code
                App-->>User: Display confirmation
                App->>Notify: sendConfirmation(bookingCode)
                Notify-->>App: Request accepted for delivery
            else Slot just taken
                Schedule-->>App: SLOT_UNAVAILABLE
                App-->>User: Ask user to choose another slot
            end
        else No slots available
            Schedule-->>App: Empty list
            App-->>User: Notify no slots available
        end
    end
```

The diagram surfaces several points to test: an invalid date must be blocked before calling the dependency; an empty list differs from a service error; a slot can run out after being displayed; and notification is requested only after booking succeeds. In the example, the `Request accepted for delivery` response confirms only that the dependency accepted the request. It does not prove the email or message has reached the recipient.

If actual requirements state that notifications are sent synchronously, have a retry mechanism, or cancel the booking when notification sending fails, update the diagram according to that contract. Do not infer such behaviors from the example.

## 5. Analyzing Each Type of Interaction

### 5.1. Validating inputs before calling dependencies

Identify conditions the SUT must verify locally, such as date format, required fields, access permissions, or current state. For each condition, specify:

- Valid and invalid data.
- Whether processing may proceed or must stop.
- Whether the dependency is called or not.
- Error message or code returned.
- Whether data state changes.

An important test is verifying that an invalid request is rejected before calling the dependency if that is a confirmed rule. Mocks or call counters can be used in component tests to verify the dependency is not invoked unintentionally.

### 5.2. Synchronous and asynchronous calls

**Synchronous** means the SUT waits for a response within the same processing flow before returning the corresponding result. For example, the app asks the appointment service whether a slot is still available.

**Asynchronous** means the SUT sends a message or event for later processing. The sender may receive only an acknowledgment of receipt, while the final outcome arrives later via a callback, event, or updated state.

| Aspect | Synchronous | Asynchronous |
|---|---|---|
| Response | Usually within the same request | May only acknowledge message receipt |
| Completion timing | Before the call finishes | May happen later |
| Common failures | Timeout, error response, business rejection | Missing event, delayed processing, duplicate processing, malformed message |
| Verification approach | Check response and outcome right after the action | Check messages, final state, and convergence conditions |

For asynchronous processing, do not check final outcomes immediately after sending a message unless the contract guarantees it. Identify completion conditions, reasonable wait intervals, and evidence collection methods.

### 5.3. Business responses and technical errors

A business response is a valid contract outcome that does not fulfill the user's request, such as a slot already booked. A technical error is a situation where the system cannot complete the call as expected, such as failing to connect to the appointment service.

| Situation | Meaning | Test question |
|---|---|---|
| Success data returned | Dependency processed the request and has results | Does the SUT display or store the data properly? |
| Empty result | Call succeeded with no matching items | Does the SUT distinguish an empty list from an error? |
| Business rejection | Request cannot proceed under rules | Does the SUT preserve proper state and guide next steps? |
| Auth or permission error | Identity credentials or permissions invalid | Does the SUT handle per contract and avoid leaking info? |
| Timeout or connection loss | No response received within deadline | Does the SUT show appropriate state and handle indeterminate outcomes? |
| Malformed response | Returned data violates the contract | Does the SUT handle it safely and log traceable errors? |

Do not lump every error into a single "failure" case. Each type may require different messaging, recovery, and state handling.

### 5.4. Ordering, conditions, and parallel interactions

Dependency call order can affect outcomes. For example, the system must verify permissions before retrieving private data. One dependency is called only when a prior condition passes. If two calls can run in parallel, identify which results are mandatory before the system returns a response.

For each pair of calls, determine:

- Which call must happen first?
- Which call happens only when a condition is true?
- Are any calls allowed to run in parallel?
- If one call succeeds and the other fails, what must the final state be?
- Is there a requirement to cancel remaining calls when the flow terminates?

Record parallel relationships only when requirements or design confirm them. If order does not affect behavior, do not impose artificial ordering in test expectations.

## 6. Controlling Retries, Timeouts, and Duplicate Requests

Dependencies can be slow, lose connectivity, or return indeterminate results. Retries must be modeled because a repeated send can create business effects twice.

### 6.1. Timeout does not mean the operation never happened

If the SUT sends a hold request and receives no response on time, the appointment service may already have created the booking before the connection dropped. Thus, a "timeout" state can mean the SUT does not yet know the result, not necessarily that the transaction failed.

When designing tests, confirm how the contract defines handling: query status by request ID, resend with the same idempotency key, wait for a confirmation event, or ask the user to check again. Do not pick a handling approach if documentation has not specified one.

### 6.2. Idempotency and duplicate request handling

Idempotency is the property that resending the same request identified by an appropriate key produces no extra business effects beyond the defined result. For example, resending a request to book the same slot with the same `requestId` should not create two bookings if the contract defines that key as unique for the operation.

Cases to consider:

- Same key and same payload sent multiple times.
- Same key but different request payload.
- Different keys from the same user requesting the same resource.
- User clicks a button multiple times while the first request is still processing.
- First submission succeeded but the response was lost; a subsequent submission is made.

Expected results must be based on the key's uniqueness scope, retention period, and confirmed duplicate-handling rules.

### 6.3. Backoff and retry limits

If the system has a retry mechanism, specify trigger conditions, maximum attempts, wait intervals, and error groups eligible for retry. Not every error should be retried: invalid data errors usually do not change on retry, whereas transient connection errors may recover.

Tests should verify call counts, time intervals or backoff rules to the precision specified by requirements, final state after exhausting retries, and absence of duplicate effects. If real-time testing is unstable, use fake clocks or time-control mechanisms in the test environment where supported.

## 7. Converting Interaction Models into Test Cases

Once the diagram is agreed upon, convert each important path or branch into test conditions. Each test case should specify the following fields:

| Field | Content |
|---|---|
| Test case ID | Unique identifier |
| Source link | Acceptance criteria, rule, or related interaction diagram/branch |
| Actor and objective | Who initiates and what outcome is desired? |
| Preconditions | State of the SUT and dependencies before starting |
| Request data | Data sent by user and data returned by dependency |
| Interaction sequence | Calls, responses, and conditions in order |
| Expected result | User response, data state, and side effects |
| Evidence | Correlation ID, logs, events, UI screenshots, or permitted verification data |

Example test suite for appointment booking:

| Test case | Conditions and data | Expected result |
|---|---|---|
| TC-BOOK-01: Valid date | User picks valid date; service returns two slots | App calls appointment service with proper data and displays two slots |
| TC-BOOK-02: Invalid date | User picks date outside allowed rules | App displays input error and does not call appointment service |
| TC-BOOK-03: No schedule | Service returns empty list | App displays no-slots-available state; does not interpret as system error |
| TC-BOOK-04: Reservation succeeds | Slot available; service returns booking code | App displays confirmation and emits notification request per contract |
| TC-BOOK-05: Slot just taken | Service returns `SLOT_UNAVAILABLE` | App does not display success confirmation and prompts choosing another slot |
| TC-BOOK-06: Dependency timeout | Service does not respond within specified deadline | App handles per timeout rules; does not report booking failed if outcome remains unknown |
| TC-BOOK-07: Notification send fails | Booking succeeded; notification service returns error | Booking state and notification handling follow confirmed business rules |
| TC-BOOK-08: Duplicate request sent | Same `requestId` resent after first response was lost | Does not create duplicate booking if idempotency contract specifies so |

Test cases TC-BOOK-06 through TC-BOOK-08 must be concretized according to the product's timeout, notification, and idempotency policies. The table above states test objectives; it does not invent policy in place of requirements.

### 7.1. Verifying both direct results and side effects

One operation can produce multiple outcomes. For booking, verify the UI response, booking state in the system, and emitted notification request. Checking only the confirmation screen can miss data-persistence or event-emission defects.

Conversely, do not assert a side effect if acceptance criteria do not require it or it falls outside the test's scope. Clearly specify evidence sources and needed access permissions to avoid relying on untrustworthy data.

### 7.2. Using test doubles for the right purpose

A test double is a component replacing a real dependency in certain types of testing. Choose the replacement type based on the question to verify:

| Type | Purpose | Example |
|---|---|---|
| Stub | Return predefined responses | Appointment service always returns a list of two slots |
| Mock | Record and verify calls | Verify app does not call service when input date is invalid |
| Fake | Provide a simple implementation with working behavior | In-memory schedule store supporting slot reservation and release |
| Simulator | Mimic behavior of a system or device | Simulate notification gateway with latency or connection failures |

Test doubles help test error branches and rare conditions that are hard to reproduce with real dependencies. However, if testing uses mocks exclusively, the team may miss mismatches between the real contract and the integration. Therefore, appropriate integration or contract tests are needed to verify formats, protocols, and response interpretation.

## 8. Contract Testing Between SUT and Dependencies

An interaction contract defines how two components exchange information. A contract typically covers:

- Call address or channel and interaction method.
- Required fields, data types, formats, and limits.
- Success response structure and error codes.
- Authentication, authorization, and validity period rules.
- Timeouts, rate limits, retries, and idempotency if applicable.
- Versioning compatibility rules and handling of extended fields.

Contract tests verify that the SUT and dependency agree on the contract. For instance, if the SUT sends `slotId` while the appointment service expects `appointmentSlotId`, integration can fail even though each component works independently. Contract testing should cover both success responses and meaningful error responses.

When dependencies are provided by third parties, do not assume the test environment always has the same data, latency, or limits as production. Record environment, contract version, and simulated data used so results remain reproducible.

## 9. Observability and Traceability of an Interaction

A multi-component flow can be difficult to investigate without knowing which calls belong to the same user operation. When supported by the system, use correlation IDs or end-to-end request IDs to link logs, dependency calls, and events.

Useful evidence may include:

- Request ID or correlation ID of the operation.
- Timestamps when calls were sent and received, and processing duration.
- Dependency invoked and status-code-level result.
- Before and after states of the business object.
- Events emitted or consumed.
- Outcome visible to the user.

Collect only data necessary for verification. Do not put passwords, access tokens, sensitive payment data, or unnecessary personal data into logs, screenshots, or test reports.

A traceability matrix can link criteria, interaction branches, and test cases:

| Acceptance criteria | Branch or interaction | Test case |
|---|---|---|
| AC-BOOK-01: View available schedule | Valid date → call `getAvailableSlots` → receive list | TC-BOOK-01 |
| AC-BOOK-02: Block invalid date data | Invalid date → stop before dependency | TC-BOOK-02 |
| AC-BOOK-03: Display when no schedule | Dependency returns empty list | TC-BOOK-03 |
| AC-BOOK-04: Confirm booking | `reserveSlot` succeeds → display booking code | TC-BOOK-04 |
| AC-BOOK-05: Handle conflict | Dependency returns `SLOT_UNAVAILABLE` | TC-BOOK-05 |
| AC-BOOK-06: Handle integration errors | Timeout or notification error per contract | TC-BOOK-06, TC-BOOK-07 |

AC IDs in the table are example identifiers. In an actual project, replace them with approved source criterion IDs. One criterion can link to multiple branches, and one test case can verify multiple interaction points as long as objectives and outcomes remain clear.

## 10. Common Modeling Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Not defining SUT boundaries | Unclear which component is under test and which is a dependency | Specify scope explicitly for each test |
| Missing actors or dependencies | Real flow lacks a crucial link | Cross-check user goals against calls and side effects |
| Drawing only the happy path | No basis to test business errors and technical errors | Add empty-result, rejection, timeout, and malformed-response branches |
| Confusing receipt acknowledgment with completion | Checking at the wrong time or concluding wrong state | Distinguish synchronous responses, message receipt acks, and final outcomes |
| Not modeling duplicate requests | Risk of creating duplicate data or business effects | Confirm idempotency keys, scope, and retry policies |
| Imposing ungrounded call ordering | Test cases enforce behavior absent from requirements | Mandate ordering only when backed by confirmed business or technical constraints |
| Mocking every dependency in all tests | Fails to catch integration contract drift | Combine component tests, contract tests, and integration tests |
| Overly detailed diagrams | Hard to spot important branches and quickly becomes outdated | Show only messages affecting the behavior under test; split diagrams when needed |
| Not attaching source IDs | Hard to tell which test cases need updates when requirements change | Link criteria, interaction branches, and test cases bidirectionally |

## 11. Checklist Before Finalizing the Model

- [ ] Test objective and SUT boundaries are defined.
- [ ] Relevant actors and dependencies are listed with accurate roles.
- [ ] Every message has a sender, receiver, and meaningful data.
- [ ] Call order, branching conditions, and parallel interactions are properly justified.
- [ ] Happy paths, empty results, business rejections, and major technical errors are considered.
- [ ] Synchronous calls are distinguished from asynchronous processing.
- [ ] Timeouts, retries, duplicate requests, and indeterminate states are considered where relevant.
- [ ] Direct outcomes and side effects are identified per requirements.
- [ ] Test doubles and contract tests match verification goals.
- [ ] Test cases link to acceptance criteria or source rules.
- [ ] Test evidence is traceable and contains no unnecessary sensitive data.

Once the model is clear, the team can use each branch and call to build data, test cases, and result observation methods. If dependency contracts or error behaviors remain unconfirmed, record open clarification points before locking test expectations.
