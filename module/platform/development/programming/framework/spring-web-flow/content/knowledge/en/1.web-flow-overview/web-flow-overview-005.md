# Registration, Booking, and Pre-Save Confirmation Scenarios with Spring Web Flow

## Lesson Objectives

In the **Spring Web Flow** module, we learn how to model a multi-step web journey using **states**, **events**, **transitions**, and **subflows**, instead of having controllers check numerous parameters themselves and decide the next screen. The **Web Flow Map** chapter focuses on recognizing when to use this model.

Three scenarios very close to real-world applications are **registration**, **booking**, and **requiring user confirmation before saving**. They share one core principle: the user can move across multiple screens and modify temporary data, while the business data write operation only happens at a clearly designed step.

After completing this lesson, you can:

1. Sketch states and events for a registration or booking flow.
2. Distinguish **draft data inside the flow** from **committed records in the database**.
3. Design a **Review/Confirm** step before calling the save service, including going back to edit and canceling.
4. Choose `view-state`, `action-state`, `decision-state`, `end-state`, and `subflow-state` for their proper roles.
5. Place form binding, validation, authorization checks, transactions, and duplicate handling at the right layers.
6. Explain why "spots available at review time" does not guarantee "spots available when clicking Book."
7. Build test scenarios for success, failure, session expiration, duplicate submission, and concurrent contention.

## 1. Recognizing Common Ground Across the Three Scenarios

A page with a single simple action usually only needs a Spring MVC controller and a service. However, in a multi-step journey, the user can emit events such as **Next**, **Back**, **Edit**, **Confirm**, and **Cancel** and needs to return to the right place with already-entered data intact.

| Scenario | Typical steps | Key decisions | When durable persistence happens |
| --- | --- | --- | --- |
| **Event registration** | Enter details → Review → Confirm | Valid email? Already registered? Event still open for registration? | When the service processes `confirm` successfully |
| **Booking** | Choose time slot → Enter guest count → Review → Book | Valid guest count? Capacity still available **at commit time**? | When the service holds/writes the booking inside a transaction |
| **Confirmation before saving** | Edit → Review diff → Confirm → Result | Has data changed? Is user authorized? Any version conflict? | When the save action executes and the transaction commits |

Each scenario may include additional sub-steps such as identity verification, terms acceptance, or payment. What determines whether to use Web Flow is not the number of forms, but **the complexity of the journey, temporary state, and navigation paths**.

### Common Pattern: Enter → Review → Save

```mermaid
stateDiagram-v2
    [*] --> edit
    edit --> review: next (valid)
    edit --> edit: next (invalid)
    review --> edit: back / edit
    review --> persist: confirm
    edit --> cancelled: cancel
    review --> cancelled: cancel
    persist --> completed: saved
    persist --> problem: conflict / rejected
    problem --> edit: revise
    problem --> cancelled: cancel
    completed --> [*]
    cancelled --> [*]
```

`edit`, `review`, and `problem` are typically **`view-state`**s because the user needs to see a screen and emit an event. `persist` is typically an **`action-state`** because it calls a service and chooses a path based on the result. `completed` and `cancelled` are **`end-state`**s because the flow has ended.

**Key point to remember:** a `review → completed` transition is only navigation. Without an action or service writing data along the path, transitioning to an `end-state` named `completed` **does not automatically create a record in the database**.

## 2. Map of Spring Web Flow Concepts to Use

Before writing XML, separate four types of information:

- **Flow definition**: the journey blueprint describing states and transitions.
- **Flow execution**: a specific run for a user/tab, with a current state and draft data.
- **Event**: a signal such as `next`, `confirm`, `back`, typically coming from the user or an action outcome.
- **Transition**: the rule moving from one state to another upon an event.

| Component | Function | Example |
| --- | --- | --- |
| `<view-state>` | Renders a screen and waits for an event | Enter registration info, review order |
| `<transition on="next" to="review">` | Moves when the `next` event is received | From form to Review |
| `<action-state>` | Runs an action/service and branches by outcome | Save registration, reserve slot |
| `<decision-state>` | Branches based on a Boolean condition | Is an extra verification step needed? |
| `<subflow-state>` | Calls a child flow with input/output/outcome | Add attendee, verify address |
| `<end-state>` | Ends the execution with an outcome | `registered`, `cancelled`, `soldOut` |
| `flowScope` | Holds data across steps of the same flow | `registrationDraft`, `bookingDraft` |
| `viewScope` | Holds data belonging to the current screen | Currently displayed list of available slots |
| `FlowExecutionRepository` | Saves and restores the run across HTTP requests | Resume accurately at the Review step after clicking Confirm |

An important note: **an HTTP request does not stay open continuously while the user thinks**. When rendering a `view-state`, the server returns a response and then waits for a new request. Web Flow saves execution state via the repository to resume later, while a database transaction does not need to stay open during the wait.

### Timeline of an Execution

```mermaid
sequenceDiagram
    participant U as Browser
    participant W as Spring Web Flow
    participant S as Business Service
    participant DB as Database
    U->>W: Open registration flow
    W->>W: Create draft in flowScope
    W-->>U: Render form
    Note over U,W: Request ends; flow execution remains
    U->>W: Send next event + form data
    W->>W: Bind, validate, move to review
    W-->>U: Render review summary
    Note over U,W: Official record not yet written
    U->>W: Send confirm event
    W->>S: submit(draft)
    S->>DB: Check + INSERT/UPDATE in transaction
    DB-->>S: Commit succeeded
    S-->>W: Outcome saved
    W-->>U: End flow / result page
```

This is a conceptual model. Details of redirects, execution URLs, view resolvers, and draft storage mechanisms depend on application configuration.

## 3. Design Rule: "Reviewed" Is Not Yet "Saved"

Distinguish three business states:

| State | Meaning | Durable business record exists? |
| --- | --- | --- |
| **Draft in flow** | Data the user is entering/editing, may be abandoned | Not required |
| **Review** | User sees the summary and decides Confirm/Edit/Cancel | Not automatically |
| **Committed** | Service verified conditions and committed the data | Yes, per business contract |

For example:

```text
Click Next       → only changes state, carries data to Review.
Click Edit       → returns to form, not a database rollback.
Click Cancel     → ends flow, may discard draft.
Click Confirm    → begins save operation via service.
Service success  → ends in success state.
Service conflict/reject → moves to error resolution screen.
```

Never assume every Confirm click always succeeds. Data may have changed while the user was reviewing; permissions may have been revoked; a slot may have run out of capacity. Therefore, the service must re-verify **at the exact time the transaction executes**.

For applications requiring **draft autosave** or **temporary seat holds before Confirm**, that is a separate business requirement: it requires a database/cache, expiration time, release policy, and dedicated recovery operations. `flowScope` alone does not create a seat hold or a draft that survives HTTP session expiration.

## 4. Scenario A: Event Registration

### 4.1. Business Requirements

A user registers for a workshop:

1. Enters name, email, and selects a workshop session.
2. The system validates form syntax and required fields.
3. The user reviews the entered details.
4. The user can go back to edit or cancel.
5. Only upon clicking **Confirm** does the service check whether registration is still open, prevent duplicate registrations, and write the record.

```mermaid
flowchart TD
    S["enterRegistration: Enter form"] -->|"valid next"| R["reviewRegistration: Review"]
    S -->|"form error"| S
    R -->|"edit"| S
    R -->|"confirm"| A["submitRegistration: Call service"]
    A -->|"created"| C(["registered"])
    A -->|"duplicate"| D["duplicateRegistration: Duplicate notice"]
    A -->|"closed"| E(["registrationClosed"])
    D -->|"edit"| S
    S -->|"cancel"| X(["cancelled"])
    R -->|"cancel"| X
```

### 4.2. Sample Flow XML

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <evaluate expression="registrationDraftFactory.newDraft()"
                  result="flowScope.registrationDraft" />
    </on-start>

    <view-state id="enterRegistration"
                view="registration/edit"
                model="registrationDraft">
        <binder>
            <binding property="attendeeName" required="true" />
            <binding property="attendeeEmail" required="true" />
            <binding property="sessionId" required="true" />
        </binder>
        <transition on="next" to="reviewRegistration" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="reviewRegistration"
                view="registration/review">
        <transition on="edit" to="enterRegistration" bind="false" />
        <transition on="confirm" to="submitRegistration" bind="false" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <action-state id="submitRegistration">
        <evaluate expression="registrationFlowAction.submit(registrationDraft)" />
        <transition on="created" to="registered" />
        <transition on="duplicate" to="duplicateRegistration" />
        <transition on="closed" to="registrationClosed" />
    </action-state>

    <view-state id="duplicateRegistration"
                view="registration/duplicate">
        <transition on="edit" to="enterRegistration" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="registered" />
    <end-state id="registrationClosed" />
    <end-state id="cancelled" />
</flow>
```

This is a **reference example**, assuming beans `registrationDraftFactory` and `registrationFlowAction`, DTO `RegistrationDraft`, validators, a view resolver, and matching templates exist. `registrationFlowAction.submit(...)` is designed to return one of three `String` outcomes: `created`, `duplicate`, `closed`. Those outcomes must match the `on="..."` event names in XML.

### 4.3. Why Split Into Two View-States and One Action-State?

**`enterRegistration`** has `model="registrationDraft"`: when the `next` event is processed, Web Flow executes binding and validation per configuration before changing state. The `binding` entries restrict which fields are accepted from the form. In this example, the service/validator must still validate email format and whether `sessionId` is valid.

**`reviewRegistration`** only redisplays the existing DTO; it **does not invoke INSERT**. The user can take `edit` back to the previous screen and keep editing the data in `flowScope`.

**`submitRegistration`** is the data-writing point. The server-side service must:

- Retrieve the authenticated user if the business process requires login.
- Verify that the workshop session exists and is still open.
- Check for duplicate email/registration per business rules.
- Write the registration record inside a transaction.
- Use a unique constraint/idempotency to prevent two requests or two tabs from creating duplicate records.
- Return the `created` outcome only after the write operation has succeeded.

**Warning:** `@NotBlank`, `@Email` on the DTO, or view-level validation are helpful but insufficient to protect the entire service. A client can craft raw requests; therefore every critical constraint must be enforced at the business and database layers.

### 4.4. Example DTO to Keep in the Flow

```java
import java.io.Serializable;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public class RegistrationDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    @NotBlank
    private String attendeeName;

    @NotBlank
    @Email
    private String attendeeEmail;

    @NotNull
    private Long sessionId;

    // Getters/setters for fields allowed to be entered.
}
```

A DTO is used instead of keeping an `EntityManager`, a database connection, or an entire JPA object graph in flow scope. With Web Flow's default repository/snapshot mechanism, data stored in `flowScope` generally needs to be serializable. Do not put unnecessary secrets such as passwords or raw payment tokens into the draft.

## 5. Scenario B: Booking with Continuously Changing Capacity

### 5.1. Booking Differs from Registration That Only Checks Duplicates

Consider booking a restaurant table or a class seat. The user must select a time slot and guest count. At the moment the page opens:

```text
10:00 — 3 spots left
11:00 — 5 spots left
14:00 — 1 spot left
```

Two people can simultaneously see 3 spots left at 10:00 and both book 2 spots. If checked only on the Review screen, both requests may think they are valid, leading to **overbooking**.

```mermaid
sequenceDiagram
    participant A as User A
    participant B as User B
    participant DB as Database
    A->>DB: View 10:00 slot: 3 left
    B->>DB: View 10:00 slot: 3 left
    Note over A,B: Each requests 2 spots
    A->>DB: Confirm → hold 2 spots in transaction
    DB-->>A: Success; 1 left
    B->>DB: Confirm → check/reserve capacity atomically
    DB-->>B: Insufficient capacity; do not exceed limit
```

**Lesson:** displaying remaining spots is point-in-time read information. **Reserving capacity must be protected by transactions and concurrency controls at Confirm time.**

### 5.2. Sample XML for a Booking Flow

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <evaluate expression="bookingDraftFactory.newDraft()"
                  result="flowScope.bookingDraft" />
    </on-start>

    <view-state id="selectSlot"
                view="booking/select"
                model="bookingDraft">
        <binder>
            <binding property="slotId" required="true" />
            <binding property="guestCount" required="true" />
        </binder>
        <on-render>
            <evaluate expression="bookingQueryService.listAvailableSlots()"
                      result="viewScope.availableSlots" />
        </on-render>
        <transition on="next" to="reviewBooking" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="reviewBooking"
                view="booking/review">
        <on-render>
            <evaluate expression="bookingQueryService.preview(bookingDraft)"
                      result="viewScope.bookingPreview" />
        </on-render>
        <transition on="change" to="selectSlot" bind="false" />
        <transition on="confirm" to="reserveSlot" bind="false" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <action-state id="reserveSlot">
        <evaluate expression="bookingFlowAction.reserve(bookingDraft)" />
        <transition on="reserved" to="confirmed" />
        <transition on="full" to="slotFull" />
        <transition on="invalid" to="slotFull" />
    </action-state>

    <view-state id="slotFull" view="booking/full">
        <transition on="chooseAgain" to="selectSlot" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="confirmed" />
    <end-state id="cancelled" />
</flow>
```

In this example, `bookingFlowAction.reserve(...)` returns event `reserved`, `full`, or `invalid`. Invalid-slot handling can be designed as a dedicated view instead of sharing `slotFull`; here both outcomes point to one view to keep the diagram concise. What matters is that a real application must show clear feedback and never treat preview data as the final reservation decision.

### 5.3. Three Distinct Places to Put Logic

| Location | What is allowed? | What should not be done? |
| --- | --- | --- |
| `selectSlot/on-render` | Read available slots for display | Reserve capacity or create a reservation on every render |
| `reviewBooking/on-render` | Recompute slot name, time window, reference price | Guarantee availability until Confirm |
| `reserveSlot/action-state` | Call transactional write service to reserve | Rely solely on `available=true` previously stored in `flowScope` |

`on-render` can run multiple times when a user refreshes or hits a form error; therefore it must not contain non-idempotent write commands. The write transaction belongs to the service invoked when the `confirm` event reaches the action-state.

### 5.4. Protecting Capacity in the Service

One approach uses a conditional update in the database. Pseudocode:

```java
@Transactional
public String reserve(BookingDraft draft, String operationKey) {
    // 1. Authenticate the user and validate input on the server.
    // 2. If operationKey already has a reservation, return the previous result.
    // 3. Atomically update capacity:
    //    UPDATE slot
    //       SET reserved = reserved + :guestCount
    //     WHERE id = :slotId
    //       AND capacity - reserved >= :guestCount
    // 4. Only when exactly 1 row is updated, create Reservation
    //    with a unique constraint on operationKey.
    // 5. Commit both changes in the same transaction.
    // 6. If capacity is insufficient, return "full".
    return "reserved";
}
```

The snippet above is **only an illustrative algorithm**, not complete compilable code: validation steps, repositories, and error handling must be implemented. With JPA, you can use **optimistic locking `@Version`**, **pessimistic locks**, conditional updates, or concurrency mechanisms fitting your database and domain.

Crucially:

- Do not check `remainingSeats > 0` and then INSERT independently **without concurrency protection**.
- Updating capacity and inserting the reservation must share transactional consistency.
- If using `operationKey` to prevent duplicate submissions, it must be generated/controlled on the server and uniquely constrained per business rules.
- If booking triggers an external payment service call, add idempotency or compensation workflows; a local DB rollback does not automatically roll back external calls.

### 5.5. When Is a "Temporary Hold" Needed Before Confirm?

A ticketing system may require holding seats for 5 minutes as soon as the user picks seats. In that case, **a temporary hold is a real business operation**, different from merely keeping `bookingDraft` in the flow:

```text
Select seats → create hold with expiresAt → Review/Payment
     ├── Valid Confirm before expiry → convert hold to booking
     ├── Cancel → release hold
     └── Expired → system job releases hold
```

`FlowExecutionRepository` does not automatically release seats when a flow expires. You must design a hold table, `expiresAt`, state transition rules, cleanup/reconciliation, and behavior when the user returns after timeout.

## 6. Scenario C: Confirmation Before Saving Changes

Beyond registration or booking, many admin systems need an **"Are you sure you want to save?"** step. For instance, editing a business profile, configuring a campaign, or changing a shipping address.

### 6.1. Flow Pattern with a Diff Review Screen

```text
editSettings
  ├── next → reviewChanges
  │             ├── back → editSettings
  │             ├── cancel → cancelled
  │             └── confirm → persistChanges
  │                                 ├── saved → completed
  │                                 └── stale → resolveConflict
  └── cancel → cancelled
```

On `reviewChanges`, the template can show a **before/after** table:

| Field | Current value when form opened | Value user wants to save |
| --- | --- | --- |
| Display name | `Store A` | `Store A Plus` |
| Contact email | `old@example.com` | `new@example.com` |
| Data version | `version=7` | Draft based on `version=7` |

This is still only a **review preview**. If someone else updates the record to `version=8` before you click Confirm, the write service must detect the conflict instead of silently overwriting.

### 6.2. Core XML Snippet

```xml
<view-state id="reviewChanges" view="settings/review">
    <transition on="back" to="editSettings" bind="false" />
    <transition on="confirm" to="persistChanges" bind="false" />
    <transition on="cancel" to="cancelled" bind="false" />
</view-state>

<action-state id="persistChanges">
    <evaluate expression="settingsFlowAction.save(settingsDraft)" />
    <transition on="saved" to="completed" />
    <transition on="stale" to="resolveConflict" />
    <transition on="forbidden" to="accessDenied" />
</action-state>

<view-state id="resolveConflict" view="settings/conflict">
    <transition on="reload" to="editSettings" />
</view-state>

<end-state id="completed" />
<end-state id="accessDenied" />
<end-state id="cancelled" />
```

This is an **excerpt within a full flow**, not a standalone XML file; the flow must additionally define `editSettings`, initialize `settingsDraft`, and provide the beans/actions. When `reload` goes back to `editSettings`, the application needs an action to load fresh data and handle the user's entered changes; transitioning state alone does not resolve the conflict.

### 6.3. Why Are DTOs and Versions Needed?

If a flow stores a JPA entity directly in `flowScope`, that entity usually becomes **detached** after the read transaction finishes. Upon confirmation, the service should not rely on dirty checking of an entity from an earlier request.

Preferred model:

```text
First request:
  Service reads entity → creates SettingsDraft {id, expectedVersion, fields}
  → stores DTO in flowScope

Confirm request:
  Service @Transactional
  → reload managed entity
  → check authorization and expectedVersion
  → update only permitted fields
  → commit
```

JPA `@Version` helps detect concurrent modifications. The service must handle conflicts intentionally; never blindly `merge` a detached entity from a form without checking permissions, allowed updatable fields, and whether someone else modified the record.

## 7. Choosing Flow Components Matching Requirements

### When to Use `view-state`?

Use it when you need to **render and wait for the user**. States like `editRegistration`, `selectSlot`, `reviewBooking`, and `resolveConflict` have UIs and receive events.

### When to Use `decision-state`?

Use it to branch on a Boolean condition, typically without needing to display a separate screen:

```xml
<decision-state id="routeRegistration">
    <if test="registrationPolicy.requiresVerification(registrationDraft)"
        then="verifyIdentity"
        else="reviewRegistration" />
</decision-state>
```

The condition helps with routing, yet if the decision affects permissions or money, the write service must still re-verify at commit time.

### When to Use `action-state`?

Use it when you need to invoke business logic and branch on outcomes:

```xml
<action-state id="persistBooking">
    <evaluate expression="bookingFlowAction.reserve(bookingDraft)" />
    <transition on="reserved" to="confirmed" />
    <transition on="full" to="slotFull" />
</action-state>
```

`bookingFlowAction` returns well-defined outcome strings, never accepting an arbitrary `reserved` event sent by a client to bypass server checks.

### When to Use `subflow-state`?

When a step is an **independent child journey** with its own outcomes, such as adding a guest to a booking or verifying a contact person:

```xml
<subflow-state id="addGuest" subflow="guestDetails">
    <transition on="guestAdded" to="reviewBooking" />
    <transition on="guestCancelled" to="reviewBooking" />
</subflow-state>
```

The `guestDetails` flow must exist with appropriate inputs/outputs. The subflow's `end-state id="guestAdded"` emits an outcome to the parent flow; this is not how the entire booking flow terminates.

### When to Use `end-state`?

When an execution has reached a final outcome. For example `registered`, `confirmed`, `cancelled`. If the business process requires saving a registration, it must **succeed in writing before entering the success end-state**.

## 8. Passing Form Data and Avoiding Premature Saves

### 8.1. `flowScope` Is Where Drafts Live Between Steps

Declared in `<on-start>`:

```xml
<on-start>
    <evaluate expression="draftFactory.newDraft()"
              result="flowScope.registrationDraft" />
</on-start>
```

`registrationDraft` can be accessed across states of the same flow. When returning from Review, the data can still be there. However, `flowScope` **is not a database**, and by default does not guarantee drafts survive session timeouts or evicted flow executions.

With the default repository/snapshot setup, prefer small serializable DTOs. Do not put upload file streams, JPA connections, `EntityManager`, or unnecessary secrets into flow scope.

### 8.2. `viewScope` Is for Data Rendered Specifically in One State

For example, a list of time slots:

```xml
<on-render>
    <evaluate expression="bookingQueryService.listAvailableSlots()"
              result="viewScope.availableSlots" />
</on-render>
```

`viewScope.availableSlots` exists while inside `selectSlot` and can be re-prepared on every render. Leaving the state ends the old view scope. This works well for reference lists because the system should re-read fresh availability rather than permanently holding an "available" snapshot.

### 8.3. Form Binding and Validation Must Be Explicitly Defined

Example:

```xml
<view-state id="enterRegistration"
            view="registration/edit"
            model="registrationDraft">
    <binder>
        <binding property="attendeeName" required="true" />
        <binding property="attendeeEmail" required="true" />
        <binding property="sessionId" required="true" />
    </binder>
    <transition on="next" to="reviewRegistration" />
    <transition on="cancel" to="cancelled" bind="false" />
</view-state>
```

When the `next` event occurs, Web Flow can bind and validate the model per the configured mechanism. If binding/validation fails, the page is re-rendered for the user to correct. `bind="false"` on `cancel` expresses that canceling does not need to bind incomplete form data.

Use Bean Validation or application validators to check formats, limits, and cross-field rules. Conditions such as whether an event has closed, seats remain, or write permissions exist must be re-checked inside the service transaction.

## 9. The Service Layer Is the Real Data-Persistence Boundary

A simple pattern:

```java
@Service
public class RegistrationCommandService {
    private final RegistrationRepository repository;

    public RegistrationCommandService(RegistrationRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public RegistrationReceipt register(RegistrationDraft draft) {
        // Check that the event is still open for registration.
        // Verify user, email, and business data.
        // Prevent duplicate registration via appropriate unique constraint.
        // Create entity and persist through repository.
        // Return receipt after service call via transaction proxy succeeds.
        return receipt;
    }
}
```

`RegistrationRepository`, `RegistrationReceipt`, and the `receipt` variable are **illustrative components that the application must implement**, not complete ready-to-compile code. The core responsibility is that transactions and business rules live in the service, not scattered as SQL statements in view-states or templates.

When an `action-state` invokes a Spring-managed service bean, a `@Transactional` method running through Spring's transaction proxy typically keeps a short transaction for the write operation. Do not span a long-running transaction across multiple requests between the input screen and the confirmation screen.

### Ensure Success Is Reported Only After Commit

If the service throws an exception due to a unique constraint, optimistic lock, or database failure, never silently return `created`/`reserved`. An action adapter can translate **expected business failures** into events like `duplicate` or `full`, while letting transaction errors roll back properly and never masking infrastructure failures as success.

With payments or external system calls, a single-database transaction **does not automatically cover** remote APIs; where needed, design idempotency, outbox, retries, and compensation appropriately.

## 10. Handling Edge Cases Demos Often Skip

### 10.1. User Clicks Confirm Twice

Even when Web Flow locks a flow execution and removes it upon completion, the system should not treat that as an **exactly-once** business guarantee. A request can be retried, or the same operation can be invoked through another API path.

Solution: enforce a business idempotency key, unique constraint, and transaction in the service. If the operation has already completed, the service returns the appropriate existing result instead of creating a second record.

### 10.2. Two Users Book the Last Remaining Spot Simultaneously

Do not trust previously rendered `availableSlots` data. Inside the write transaction, use locking or conditional updates to prevent overbooking. When out of capacity, return the `full` outcome and let the user choose again.

### 10.3. Form Is Valid, but Business Data Has Gone Stale

For example, a user opens the form while the event is still open, yet by the time they click Confirm the event has closed. Earlier syntactic validation cannot solve this. The service must read the current status and reject the write with a `closed` outcome.

### 10.4. User Navigates Back Using the Browser Back Button

Browser history may contain an old execution key or snapshot. Never assume Back acts as an undo command for database records. Flow-defined `edit`/`back` events are far easier to control. For stale snapshots, handle expired sessions and unrecoverable states explicitly.

### 10.5. Session or Flow Execution Expires

If a user leaves a form open too long, the repository may no longer have an execution to resume. The application should show an expiration notice, allow starting over, or restore a **separately saved draft** if the business product supports it. Never fabricate a flow execution key to "continue" from lost state.

### 10.6. User No Longer Has Write Permission

Checking authorization when opening the form only improves UX. When executing the save action, the service must re-verify permissions on the target record and authenticated user. Form inputs or hidden fields like `userId` or `canConfirm` are not trustworthy authorization sources.

### 10.7. Flow Ends, Yet the User Still Wants to View the Result

Once a flow has finished, do not rely on `flowScope` to display permanent records. The service can return a registration/booking ID; the result page or lookup endpoint should read the committed record by ID with authorization checks. For subflows, an `end-state` can expose **outputs** to the parent flow; for top-level flows, how the result is displayed depends on handler/view configuration.

## 11. Design Checklist per Scenario

| Question | Event Registration | Booking | Settings Update |
| --- | --- | --- | --- |
| Form holds temporary data? | `RegistrationDraft` | `BookingDraft` | `SettingsDraft` |
| Review screen? | Yes, to confirm details | Yes, to review time/seats/price | Yes, to compare before–after |
| Re-check at Confirm? | Event open, no duplicate registration | Capacity/price/slot/hold | Permissions, data version |
| Write in `view-state`? | **No** | **No** | **No** |
| Where is write action? | `submitRegistration` | `reserveSlot` | `persistChanges` |
| Key concurrency risk? | Duplicate email/registration | **Overbooking** | **Lost update** |
| Required backend constraint | Unique constraint/transaction | Lock or conditional update | `@Version`, ACL, transaction |
| Cancel before Confirm | Discard flow draft | Discard draft; release hold if any | Do not save changes |
| Success output | Registration ID | Reservation ID | New ID/version |

**Table takeaway:** the same Web Flow diagram can reuse UI ideas, yet **data policies, transactions, and concurrency controls differ**. Never copy a simple registration service into booking and assume overbooking is already prevented.

## 12. Designing Errors and End States

Outcomes should carry clear semantics:

| Outcome | Meaning | Handling |
| --- | --- | --- |
| `created` / `reserved` / `saved` | Write command completed per contract | Go to success end-state |
| `duplicate` | Record already exists | Show error / allow viewing existing registration |
| `full` | Insufficient capacity remains | Allow choosing another slot or quantity |
| `closed` | No longer accepting registrations | Explain and finish per business rules |
| `stale` | Data changed since form opened | Reload latest data and handle conflict |
| `forbidden` | User lacks permission | Reject and do not write |
| `cancelled` | User actively cancelled before saving | End and release temporary data per policy |

Never catch every technical exception and return `saved`: when the database is unavailable, the server must handle the exception and optionally allow **controlled** retries. When uncertain whether a transaction completed (e.g., lost response), use an idempotency key to determine the actual state.

In particular, an `end-state` named `confirmed` does not prove writing succeeded. **The path entering it must have evidence of service success.**

## 13. Testing by Paths, Not Just by Screens

In Web Flow, you can test states/events with flow testing utilities and run Spring MVC integration tests to verify forms, binding, validation, and HTTP execution keys in realistic operation.

### Minimum Test Matrix

| Scenario | Action | Expectation |
| --- | --- | --- |
| Valid registration | Next → Review → Confirm | Service writes **one** registration; flow ends at `registered` |
| Unconfirmed registration | Next → Review → Edit | No new record; form preserves data |
| Cancelled registration | Cancel on form or Review | Save service is not called |
| Malformed email | Submit invalid form | Stay in `enterRegistration` with field message |
| Duplicate registration | Service returns `duplicate` | Go to duplicate notice view, no second record created |
| Event closed at Confirm | Service returns `closed` | No write; end/display closed status |
| Booking with capacity | Select → Review → Confirm | Reservation created, capacity updated accurately |
| Booking sold out | Two users confirm last spot concurrently | Only valid count recorded; no overbooking |
| Booking re-selection | Service returns `full` → `chooseAgain` | Return to slot selection, draft intact per design |
| Double-click Confirm | Send two requests close together | Does not create two records for one business action |
| Update stale version | Another user edits before Confirm | Service returns `stale`, does not overwrite |
| Revoked permission | Confirm after permissions change | Service rejects at write time |
| Expired flow | Submit old key | Show session error/allow restart, do not fake execution |
| DB commit failure | Service throws exception | Does not take success branch; transaction rolls back per contract |
| Return via Back event | Review → Edit | DTO data intact and editable |

### Which Layers Should Be Tested?

1. **Unit tests for policies/validators:** verify email, guest count, limits, and rules requiring verification.
2. **Flow tests:** verify `state ID`, transitions/events, and action outcomes without needing a real database for every case.
3. **Service integration tests:** verify transactions, unique constraints, optimistic locking, or atomic capacity updates against an appropriate database.
4. **HTTP/view tests:** verify form binding, CSRF, execution keys, redirects, session timeout, and UI error display.
5. **Concurrency tests:** simulate two requests booking the last spot, multiple tabs, and Confirm retries; never infer concurrency safety from a single happy-path unit test.

A test asserting only that the flow reaches `end-state id="registered"` **is not enough** to prove the database was written, no duplicate registration occurred, or the transaction succeeded without error.

## 14. Practice Exercise

You are tasked with implementing a **consultation booking** flow. Requirements:

- The user enters `customerName`, `email`, `slotId`, and notes.
- `next` leads to `reviewAppointment`, `back` returns to the form.
- Only `confirm` may create the appointment.
- The service can return `booked`, `slotTaken`, or `invalid`.
- The user may `cancel` before Confirm.
- Two guests cannot simultaneously hold a slot that allows only one appointment.

Complete the following:

1. Draw the diagram of states, events, and transitions.
2. Write an `AppointmentDraft` (prefer a simple `Serializable` DTO).
3. Declare the form `view-state` with binder and validation.
4. Create `reviewAppointment` with `back`, `confirm`, and `cancel` events.
5. Create an `action-state` calling `appointmentFlowAction.book(draft)`, wiring all three outcomes.
6. Explain which database mechanism will prevent two people from booking the same slot.
7. Design three tests: successful booking, slot just taken by someone else, and duplicate Confirm submission.

**Core XML hint:**

```xml
<view-state id="reviewAppointment" view="appointment/review">
    <transition on="back" to="enterAppointment" bind="false" />
    <transition on="confirm" to="bookAppointment" bind="false" />
    <transition on="cancel" to="cancelled" bind="false" />
</view-state>

<action-state id="bookAppointment">
    <evaluate expression="appointmentFlowAction.book(appointmentDraft)" />
    <transition on="booked" to="completed" />
    <transition on="slotTaken" to="chooseAnotherSlot" />
    <transition on="invalid" to="enterAppointment" />
</action-state>
```

Fill in the missing states, model, service, and a database unique constraint/locking strategy; never use a `flowScope.slotAvailable=true` variable as a substitute for concurrency checks.

## 15. Summary

Registration, booking, and pre-save confirmation can all be expressed clearly using the pattern:

```text
view-state (enter)
   → binding/validation
view-state (review)
   ├── back / edit → return to input
   ├── cancel → cancel end-state
   └── confirm → action-state calling write service
                      ├── success → success end-state
                      └── conflict / rejected → recovery branch
```

Spring Web Flow manages **navigation progress and drafts across requests**. The service and database decide **when data actually commits**, whether capacity remains, whether the user is authorized, and how duplicate writes are prevented. The Review step improves user experience, but does not replace business checks at Confirm time.

Once you understand this boundary, you can extend journeys with `decision-state`, `subflow-state`, authentication, authorization, testing, and error recovery without turning controllers into an unmaintainable tangle of `if/else` statements.

### References

- [Spring Web Flow 3.0.2 Reference Guide — Essential Language Elements](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/): `flow`, `view-state`, `transition`, `end-state`, and booking checkpoints.
- [Spring Web Flow 3.0.2 Reference Guide — Variables, Scopes, Calling Sub-flows](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/): `flowScope`, `viewScope`, snapshots, and subflow input/output.
- [Spring Web Flow 3.0.2 Reference Guide — Rendering Views](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/): model binding, validation, and render actions.
- [Spring Framework Reference — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): short transactions at the service layer.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): entity lifecycle, optimistic locking, and JPA transactions.
