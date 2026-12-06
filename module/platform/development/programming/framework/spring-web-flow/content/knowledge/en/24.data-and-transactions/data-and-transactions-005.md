# JpaFlowExecutionListener and Flow-Scoped EntityManager

In **Spring Web Flow**, a workflow such as booking a room, registering for a service, or processing an order can span multiple screens and multiple HTTP requests. Users load data, edit several fields, review, go back to adjust further, and only then confirm. If each request opened an independent `EntityManager` and returned entities detached from the persistence context, the application would have to manually manage reloading, synchronizing changes, and handling conflicts across steps.

Spring Web Flow provides the **Flow-Managed Persistence Context (FMPC)** pattern for this scenario. With JPA, `JpaFlowExecutionListener` creates and manages an `EntityManager` tied to the flow lifecycle; the persistence context is held in `flowScope`, bound to the thread when the engine processes a request, and unbound from the thread when the flow pauses. When the flow ends at an end-state marked for commit, the listener commits within a transaction and then closes the context.

This lesson belongs to the **Data and Transactions** chapter and focuses on configuring `JpaFlowExecutionListener`, using a flow-scoped `EntityManager`, defining commit points, coordinating subflows, preserving consistency when users navigate back, and testing success, cancellation, and data-conflict paths.

## 1. The multi-step persistence problem

Suppose a user edits a booking:

1. Launch the flow and load the `Booking` entity from the database.
2. Edit the check-in date and guest count.
3. Move to the review screen.
4. Go back to change the date or add a note.
5. Confirm to persist changes.

If the system wrote every edit to the database immediately after each request, **Cancel** could not simply discard previously committed edits. If each step kept only a detached DTO, the application would have to reload the entity, check versions, and apply changes repeatedly.

FMPC solves this by holding a persistence context within the scope of **a single flow execution**. Entities stay managed in the same context across steps; changes can accumulate while the user works and are committed only when the journey reaches an intentional commit point.

```mermaid
flowchart TD
    A["Start booking flow"] --> B["Create EntityManager<br/>in flowScope"]
    B --> C["Load Booking"]
    C --> D["User edits"]
    D --> E["Flow pauses<br/>unbound from thread"]
    E --> F["Next request<br/>rebound to thread"]
    F --> G{"Journey outcome"}
    G -->|"End-state commit=true"| H["Open transaction<br/>flush + commit"]
    G -->|"Cancel / non-commit end"| I["Close context<br/>do not commit flow edits"]
    H --> J["Close EntityManager"]
    I --> K["End"]
    J --> K
```

**Persistence context and transaction are two different concepts.** A persistence context can live across multiple flow requests; write transactions should be short and controlled by business boundaries. FMPC does not mean keeping a transaction or database connection open for the entire time a user reads and edits a form.

## 2. What does JpaFlowExecutionListener do?

`JpaFlowExecutionListener` is an implementation of `FlowExecutionListener` implementing the **Flow-Managed Persistence Context** pattern using the standard JPA API.

Overview of its lifecycle:

| Moment | Action performed by the listener |
| --- | --- |
| Flow starts | Creates a new `EntityManager` and places the persistence context in `flowScope` |
| Before processing an execution request | Makes the flow's persistence context the active persistence context on the thread |
| Flow pauses waiting for the user | Unbinds the persistence context from the thread; context remains with the flow |
| Flow resumes on a later request | Rebinds the flow's persistence context onto the thread before processing |
| Flow ends at a commit state | Commits changes inside a transaction, then unbinds and closes the context |
| Flow ends without commit | Cleans up the context without performing an FMPC commit |

The special variable name for accessing the context inside a flow is **`persistenceContext`**. The listener also stores the context under an internal attribute named `PERSISTENCE_CONTEXT_ATTRIBUTE`; normal applications should use the special variable provided by Web Flow rather than managing this internal attribute directly.

### Flow-scoped persistence context, not thread-scoped

A flow can be resumed by different requests, even handled on different servlet threads. The listener binds the same context to the thread currently processing the request and unbinds it when the flow pauses. Therefore:

- Never store `EntityManager` in a `static` variable or mutable field of a singleton bean.
- Never pass the flow's `EntityManager` to a background thread or parallel task.
- Never assume one specific servlet thread will serve every request of a flow.
- Never manually close the context inside an action or DAO while the listener still owns its lifecycle.

`EntityManagerFactory` is designed to be shared; an `EntityManager` manages a persistence context and is not safe for concurrent access across threads. The listener's bind/unbind mechanism lets Spring-managed data access use the right context during the active request.

## 3. Enabling flow-managed persistence in the flow definition

For a flow to use FMPC, declare the `persistence-context` element at **flow level**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <persistence-context />

    <!-- flow inputs, variables, states, and transitions -->
</flow>
```

This declaration tells the engine that the flow requires a flow-managed persistence context. **Adding `<persistence-context />` alone is not enough**: `FlowExecutor` must also have `JpaFlowExecutionListener` registered, and the listener must receive the matching `EntityManagerFactory` and `PlatformTransactionManager`.

When the flow starts, the listener creates a new `EntityManager` and stores it in `flowScope`. Inside the flow, you can use the `persistenceContext` special variable to invoke the JPA API directly or invoke Spring-managed services/DAOs sharing the active persistence context.

## 4. Registering the listener with FlowExecutor

In Spring Web Flow 2.x XML configuration, a typical setup looks like:

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="jpaFlowExecutionListener" />
    </webflow:flow-execution-listeners>
</webflow:flow-executor>

<bean id="jpaFlowExecutionListener"
      class="org.springframework.webflow.persistence.JpaFlowExecutionListener">
    <constructor-arg ref="entityManagerFactory" />
    <constructor-arg ref="transactionManager" />
</bean>
```

Meaning of the two constructor arguments:

| Dependency | Role |
| --- | --- |
| `entityManagerFactory` | Creates the persistence context/`EntityManager` for the flow |
| `transactionManager` | Controls the transaction used to commit when the flow ends at a commit state |

`transactionManager` must manage the exact persistence unit provided by `entityManagerFactory`. If the application has multiple databases or multiple `EntityManagerFactory` beans, wire the listener with the matching factory/transaction manager pair; otherwise, reads and commits may hit two different persistence units.

The example above assumes the project already defines `flowRegistry`, `entityManagerFactory`, and a compatible JPA transaction manager. Make sure the `FlowExecutor` actually used by `FlowHandlerAdapter` is the executor carrying this listener; configuring a listener on a different executor will not affect flows running through the active executor.

### Choosing the right JPA namespace for your version

Spring Web Flow 2.x and 3.x belong to two different generations of the persistence API:

| Reference version line | JPA type |
| --- | --- |
| Spring Web Flow 2.4/2.5 | `javax.persistence.EntityManagerFactory` |
| Spring Web Flow 3.0.x | `jakarta.persistence.EntityManagerFactory` |

Do not mix `javax.persistence.*` and `jakarta.persistence.*` in the same configuration just because class names match. Choose compatible versions of Spring Web Flow, Spring Framework, the JPA provider, and the transaction manager; the listener constructor must accept the exact `EntityManagerFactory` type used by those dependencies.

## 5. Using EntityManager inside a flow

Once FMPC is configured, the flow can access the special `persistenceContext` variable. Example loading an entity by input ID:

```xml
<input name="bookingId"
       type="java.lang.Long"
       required="true" />

<on-start>
    <evaluate
        expression="persistenceContext.find(T(com.example.booking.Booking), flowScope.bookingId)"
        result="flowScope.booking" />
</on-start>
```

`persistenceContext.find(...)` returns an entity managed by the flow's context. If the entity is modified in later steps, JPA tracks those changes in the persistence context; there is no need to call `merge()` after every screen transition just to retain the state of an already-managed entity.

You can use a Spring-managed service/DAO instead of calling `EntityManager` directly from flow expressions. That approach usually keeps business and data-access boundaries cleaner:

```java
package com.example.booking;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Repository;

@Repository
public class BookingRepository {

    @PersistenceContext
    private EntityManager entityManager;

    public Booking findForEditing(Long id) {
        return entityManager.find(Booking.class, id);
    }
}
```

The Java snippet uses the `jakarta.persistence` namespace for Spring Web Flow 3/Jakarta. For Web Flow 2.x using `javax.persistence`, adjust the imports to match your project dependencies.

A Spring-managed `@PersistenceContext`/DAO can obtain the `EntityManager` bound to the current thread by the listener, provided it uses the same `EntityManagerFactory` and compatible Spring JPA setup. Therefore, a singleton DAO holds a shared proxy injected by Spring; the DAO does not create a fresh `EntityManager` per method when the goal is to participate in FMPC.

## 6. Example flow editing a booking and committing only on confirmation

Suppose the application lets the user edit arrival date and guest count. The flow holds the managed `Booking` entity, while the UI uses a form DTO containing only user-editable fields.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <persistence-context />

    <input name="bookingId"
           type="java.lang.Long"
           required="true" />

    <on-start>
        <evaluate
            expression="bookingService.loadManaged(flowScope.bookingId)"
            result="flowScope.booking" />
        <evaluate
            expression="bookingMapper.toForm(flowScope.booking)"
            result="flowScope.bookingForm" />
    </on-start>

    <view-state id="editBooking"
                view="booking/edit"
                model="bookingForm">
        <binder>
            <binding property="arrivalDate" required="true" />
            <binding property="guestCount" required="true" />
        </binder>
        <transition on="review" to="applyChanges" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <action-state id="applyChanges">
        <evaluate
            expression="bookingService.applyAllowedChanges(flowScope.booking, flowScope.bookingForm)" />
        <transition on="updated" to="reviewBooking" />
    </action-state>

    <view-state id="reviewBooking" view="booking/review">
        <transition on="back" to="editBooking" />
        <transition on="confirm" to="bookingConfirmed" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="bookingConfirmed" commit="true" />
    <end-state id="cancelled" />
</flow>
```

Here:

1. `<persistence-context />` requests FMPC for the flow.
2. When the flow starts, `bookingService.loadManaged(...)` loads the entity into the active persistence context.
3. The form uses the `bookingForm` DTO, avoiding direct binding onto internal entity properties.
4. The `applyAllowedChanges(...)` action copies allowed fields onto the managed entity.
5. Users can navigate back to edit the form before confirming.
6. Only the `bookingConfirmed` end-state with `commit="true"` triggers FMPC's commit decision.
7. The `cancelled` end-state is not marked to commit; uncommitted edits in the flow's context are not persisted by this exit point.

The `bookingService`, `bookingMapper`, DTO, validator, and views are application components to implement. The flow XML expresses navigation and termination points; booking edit authorization rules and business invariants still belong in the service.

## 7. What does commit on an end-state mean?

In FMPC, **the commit point is part of the navigation model**. Mark an end-state with `commit="true"`:

```xml
<end-state id="bookingConfirmed" commit="true" />
```

When execution ends at this state, `JpaFlowExecutionListener` commits changes inside a transaction using the configured transaction manager, then unbinds and closes the persistence context.

An end-state without `commit="true"`:

```xml
<end-state id="cancelled" />
```

ends the flow without asking the listener to commit edits held in FMPC. The listener cleans up the context; edits not yet flushed/committed inside that context do not become persisted flow data.

| End-state | `commit` | Meaning |
| --- | --- | --- |
| `bookingConfirmed` | `true` | Accept changes and commit when the flow ends |
| `cancelled` | Default/omitted | End without committing FMPC changes |
| `expired` | Default/omitted | Do not commit if flow policy treats this as an unconfirmed exit |

**Do not mark every end-state with commit.** If both Cancel and Complete commit, users can accidentally save unintended changes. Name outcomes clearly and review each end-state as a transactional decision.

### Commit is not an event

An event such as `confirm` can transition the flow to the `bookingConfirmed` end-state; the `commit="true"` attribute on the end-state is the actual configuration telling FMPC to commit at exit. Naming an event `commit` or `save` does not automatically commit a transaction.

## 8. The persistence context spans requests; transactions do not

A flow may pause at a view waiting for the user for several minutes. During that time, the persistence context still belongs to the flow execution, while no database transaction should remain open.

```mermaid
sequenceDiagram
    participant Browser
    participant Flow as FlowExecution
    participant Listener as JpaFlowExecutionListener
    participant EM as EntityManager
    participant DB as Database
    Browser->>Flow: GET /booking
    Flow->>Listener: Initialize flow
    Listener->>EM: Create EntityManager
    EM-->>Flow: persistenceContext in flowScope
    Flow->>Listener: Process request
    Listener->>EM: Bind context to thread
    EM->>DB: SELECT Booking
    Flow-->>Listener: Flow pauses at view-state
    Listener->>EM: Unbind from thread
    Flow-->>Browser: Render form
    Browser->>Flow: POST review event
    Flow->>Listener: Resume execution
    Listener->>EM: Rebind context
    Flow->>EM: Mutate managed entity
    Flow-->>Listener: Pause at review state
    Listener->>EM: Unbind from thread
    Flow-->>Browser: Render review page
    Browser->>Flow: POST confirm event
    Flow->>Listener: Reach commit state
    Listener->>DB: Transaction + flush + commit
    Listener->>EM: Unbind and close
    Flow-->>Browser: Completion result
```

This model preserves managed entities between requests without holding an open transaction while the user is thinking. Transactions appear only at necessary boundaries, especially at the final commit.

## 9. Transaction rules while the flow is active

Under FMPC, data-access operations while the flow is running by default **do not use long-lived read-write transactions**. If you need to call a transactional service to read additional data, use a read-only transaction when your transaction manager and JPA provider support that coordination.

The Spring Web Flow documentation notes that with Spring's JPA transaction manager and certain providers like Hibernate, Spring can set an appropriate flush mode (such as `MANUAL`) during a read-only transaction so pending edits in the persistence context are not flushed prematurely when only reading fresh data.

| Phase | Recommended access approach | Reason |
| --- | --- | --- |
| Loading entity at start | Non-transactional per FMPC or supported read-only transaction | Avoids committing intermediate edits |
| Viewing data across steps | Read through the current persistence context | Keeps entities consistent within the flow |
| User editing entity | Mutate managed entity without committing | Allows going back or cancelling |
| Loading extra reference data | Read-only transaction if config/provider supports it | Prevents flushing pending changes |
| Final flow confirmation | Read-write transaction controlled by listener | Flushes and commits accepted changes |

### Watch out for default `@Transactional`

A service with a default `@Transactional` normally starts a read-write transaction. If the flow calls such a service mid-journey and the service commits entity changes, FMPC no longer preserves "save only upon completion."

Example to avoid for an intermediate edit step:

```java
@Transactional
public void updateAndSave(Booking booking, BookingForm form) {
    booking.setArrivalDate(form.getArrivalDate());
    booking.setGuestCount(form.getGuestCount());
}
```

If this method runs in its own read-write transaction and commits, cancelling at a later state cannot automatically undo that commit.

A better pattern for a read step:

```java
@Transactional(readOnly = true)
public List<RoomOption> findAvailableOptions(Long hotelId) {
    return roomRepository.findOptions(hotelId);
}
```

For edits on an entity already managed by FMPC, the service can apply allowed fields without opening an intermediate read-write transaction; the listener performs the final commit. Exact coordination must be tested against your application's transaction manager and JPA provider.

**Do not rely on `readOnly=true` as a security control or universal guarantee.** Flush-mode effects depend on the transaction manager and provider. Verify with integration tests that pending edits are not written to the database before the commit end-state.

## 10. Flow-scoped EntityManager and Spring-managed DAOs

FMPC works smoothly when DAOs use a Spring-managed shared `EntityManager`. For example:

```java
@Repository
public class BookingRepository {

    @PersistenceContext
    private EntityManager entityManager;

    public Booking findById(Long id) {
        return entityManager.find(Booking.class, id);
    }

    public void applyChanges(Booking booking,
                             BookingForm form) {
        booking.setArrivalDate(form.getArrivalDate());
        booking.setGuestCount(form.getGuestCount());
    }
}
```

In a proper Spring JPA setup, the proxy injected via `@PersistenceContext` looks up the `EntityManager` bound to the current thread. Once `JpaFlowExecutionListener` binds the flow's persistence context, DAOs sharing the same factory can work with that context.

Key guidelines:

- Share `EntityManagerFactory` at the application level; never create a new factory per flow.
- Singleton DAOs must not hold a manually created real `EntityManager` in a field.
- DAOs must not `close()` the shared `EntityManager` supplied by Spring via `@PersistenceContext`.
- Do not call `merge()` unconditionally on an already-managed entity; first determine whether the entity is managed or detached.
- Do not use a repository wired to a different `EntityManagerFactory` and expect it to participate in the same FMPC.

If a project intentionally calls `EntityManagerFactory.createEntityManager()` inside a DAO, that DAO owns the lifecycle of its separate context and will not automatically participate in the flow's FMPC. Only do that when you genuinely need an independent persistence context and have designed its transactions and lifecycle accordingly.

## 11. Use a DTO for forms, keep the entity managed in the flow

FMPC does not mean you should bind an entire JPA entity directly to a form. An entity may contain:

- Administrative fields such as `status`, `approvedBy`, `createdAt`.
- Lazy associations such as `customer`, `payments`, `items`.
- Version attributes for optimistic locking.
- Fields only services are allowed to update.

If requests bind directly to the entity, users may try submitting unexpected extra parameters. Prefer a DTO/form model with an allowlist of fields, then have an action/service apply allowed changes onto the managed entity.

```java
public class BookingForm {
    private LocalDate arrivalDate;
    private Integer guestCount;

    // getters/setters
}
```

```java
public void applyAllowedChanges(Booking booking,
                                BookingForm form) {
    booking.setArrivalDate(form.getArrivalDate());
    booking.setGuestCount(form.getGuestCount());
}
```

The service snippet updates only the two properties the form is permitted to change. Do not accept `status`, `version`, `ownerId`, or approval rights from the request just because those fields exist on the entity.

**The managed entity lives in the persistence context; the DTO is bound from HTTP.** The two objects serve different purposes. When the user returns to the form, the flow can rebuild the DTO from the entity or keep the DTO in `flowScope`, synchronizing edits under explicit rules.

## 12. Subflows can share the parent flow's persistence context

If a larger workflow calls a subflow to handle a subtask, FMPC can be propagated to the subflow. Both parent and child flows must declare:

```xml
<!-- Parent flow -->
<flow xmlns="http://www.springframework.org/schema/webflow">
    <persistence-context />

    <subflow-state id="editGuestDetails"
                   subflow="guestDetails">
        <input name="bookingId"
               value="flowScope.booking.id" />
        <transition on="updated" to="reviewBooking" />
        <transition on="cancelled" to="reviewBooking" />
    </subflow-state>

    <end-state id="confirmed" commit="true" />
    <end-state id="cancelled" />
</flow>
```

```xml
<!-- Subflow guestDetails -->
<flow xmlns="http://www.springframework.org/schema/webflow">
    <persistence-context />

    <input name="bookingId"
           type="java.lang.Long"
           required="true" />

    <!-- States using persistenceContext of the flow-managed context -->
    <end-state id="updated" />
    <end-state id="cancelled" />
</flow>
```

When a subflow declares `<persistence-context />` and reuses the context created by the parent flow, the persistence context is **propagated** down to the subflow. In this case, commit flags on the subflow's end-states are ignored so the parent flow retains the final commit decision.

This means:

1. The parent flow initializes the persistence context.
2. The subflow uses the same context to load or modify related entities.
3. The subflow finishes and returns an outcome to the parent flow; it does not commit merely because the subflow ended.
4. The parent flow continues or cancels; the final commit decision belongs to the parent flow's end-state.

If the subflow can also be launched standalone, test that mode separately: when acting as a root flow, it can create its own persistence context and commit at its own end-states.

## 13. Optimistic locking and conflicts at final commit

FMPC can keep an entity across user think time. Meanwhile, another user might update the same record. To prevent silent overwrites, pair FMPC with **optimistic locking** using `@Version`.

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class Booking {
    @Id
    private Long id;

    @Version
    private Long version;

    private Integer guestCount;
    // getters/setters
}
```

Scenario:

1. Flow A and flow B both load booking version 4.
2. Flow A updates guest count and commits successfully; version becomes 5.
3. Flow B still holds the entity at version 4.
4. When flow B reaches its `commit="true"` end-state, JPA detects the database version mismatch and the commit fails.

This is protective behavior, not a bug to ignore. The application should route the user to an appropriate handler: report that the data was updated by someone else, reload the latest version, and ask for re-confirmation. Never automatically retry the commit with the stale entity, as that can overwrite another user's changes.

## 14. Flow cancellation and non-JPA side effects

When the user selects Cancel and the flow finishes at a non-committing end-state, the listener does not commit changes held in FMPC. That works well for unsaved entity edits.

However, **FMPC does not automatically undo side effects already committed elsewhere**:

| Work performed during the flow | When the flow is cancelled |
| --- | --- |
| Editing fields on a managed entity, uncommitted | Not persisted by FMPC at a non-commit exit |
| Calling a service that opens its own read-write transaction and commits | Already-committed changes remain |
| Sending emails or calling external APIs | Cannot be recalled simply by closing the EntityManager |
| Writing files or publishing messages to other systems | Requires compensation or separate handling |
| Running an independent transaction for an intermediate step | That transaction has its own lifecycle, independent of the FMPC end-state |

Therefore, avoid executing irreversible actions during steps from which the user can still cancel. If side effects are required before final commit, design temporary business states, an outbox, saga/compensation, or an appropriate transactional pattern.

## 15. Sessions, execution persistence, and context lifetime

FMPC lives alongside the flow execution. If the application stores flow state in the HTTP session and the session expires before the user confirms, uncommitted progress can be lost. The Spring Web Flow documentation recommends using a **durable store for flow state** when workflows must be saved and resumed over long periods.

Before adopting FMPC for long-running processes, answer:

- Is the flow execution stored in the session or a durable repository?
- Can the user resume after logging out or after a server restart?
- Does the save/restore mechanism support objects in flow scope and the persistence context as required by the app?
- When an execution times out or is purged, who cleans up and handles uncommitted data?
- Is there a cap on open flows per user to avoid retaining too many entities and resources?

Do not assume an `EntityManager` can be safely serialized by every durable flow repository. Verify compatibility across your repository, provider, and deployment; if FMPC cannot be stored durably, consider saving drafts via DTOs/IDs in the service layer and opening a fresh persistence context when the user resumes.

## 16. When to choose FMPC vs. service-layer persistence?

Spring Web Flow also supports an alternative approach: **the service layer manages persistence contexts and transactions itself**, while the flow holds only DTOs or IDs across steps. Both models address different needs.

| Criterion | Flow-managed persistence | Service-layer-managed persistence |
| --- | --- | --- |
| Where persistence context lives | Tied to the flow execution | Managed per operation/service transaction |
| Entities across steps | Can keep entities managed across requests | Typically passes DTOs/IDs and reloads when needed |
| Commit point | End-state with `commit="true"` | Service transaction per use case |
| Cancelling intermediate edits | Can discard uncommitted FMPC edits | Needs drafts, commands, or compensating actions |
| Lifecycle complexity | Listener, flow scope, repository, and transaction manager must align | Transactions stay concentrated in the service layer |
| Best fit | Multi-step workflows isolating changes until completion | Applications wanting the web layer decoupled from persistence contexts |

You do not need to enable FMPC for every flow that touches a database. If each request completes an independent use case and services return DTOs, letting the service layer manage transactions is usually simpler. Choose FMPC when retaining managed entities and deferring commit genuinely fits the domain.

## 17. Testing JpaFlowExecutionListener and the commit lifecycle

Tests must run through a flow executor with the listener registered, using a real JPA provider and an appropriate test database. Unit testing a repository method alone does not prove FMPC initializes, binds/unbinds, or commits at the right time.

### Core test matrix

| Scenario | What to verify |
| --- | --- |
| Start a flow with `<persistence-context />` | Persistence context exists in `flowScope` |
| Flow pauses at view-state | Context is unbound from thread; no transaction stays open waiting for user |
| Next request resumes same execution | Flow's context is rebound prior to processing |
| Edit entity then pause at review screen | Changes remain in context; database has not received final commit |
| Transition to `commit="true"` end-state | Listener commits in a transaction and closes the context |
| Transition to non-commit end-state | Uncommitted FMPC changes are not persisted |
| Two flows concurrently edit an `@Version` entity | Second commit detects optimistic locking conflict |
| Service reads in a read-only transaction | Does not flush pending changes early if provider/config supports it |
| Session/execution expires | Uncommitted data and cleanup follow policy |
| Exception during commit | Transaction rollback/failure is observed and handled properly |

### Checking the database with a fresh persistence context

After a flow finishes, do not re-read the entity using the same `EntityManager` that held the modified entity and assume the database persisted it. The first-level cache may return the in-memory object. Verify using a fresh transaction/`EntityManager` or clear the context appropriately:

1. Create an initial booking with `guestCount = 2`.
2. Start the flow, change it to `guestCount = 4`, and pause at the review screen.
3. Query using an independent context and verify the database still has 2 before commit.
4. Send the confirm event to reach the `commit="true"` end-state.
5. Re-read using a new context and verify the database now has 4.

A separate test should change it to 5 and transition to the Cancel end-state; once the flow finishes, an independent context must still read 4. This proves uncommitted edits are discarded upon cancellation.

### Testing subflows and optimistic locking

- Parent loads entity; subflow edits entity; subflow ends; parent can still see the edits in the same persistence context.
- When the subflow finishes, the database has not committed if the parent has not reached a commit state.
- Start two executions loading the same `@Version` entity; commit the first execution, then attempt to commit the second and verify the conflict is detected.

## 18. Common configuration and design mistakes

| Symptom | Possible cause | What to inspect |
| --- | --- | --- |
| `persistenceContext` unavailable in flow | Flow lacks `<persistence-context />` or listener not registered | Inspect flow XML and executor listeners |
| Declared in flow, yet context is not created | Listener uses wrong `EntityManagerFactory` or bean failed to initialize | Check constructor args and JPA dependencies |
| DAO uses a different context | DAO uses a different factory or calls `createEntityManager()` directly | Compare factories and `@PersistenceContext` |
| Changes persisted before user confirmation | Intermediate service committed a read-write transaction | Inspect `@Transactional`, flushes, and transaction boundaries |
| Flow cancelled, yet data still changed | An independent transaction/side effect committed earlier | Separate tentative edits from irreversible writes |
| Final commit fails | Constraint, optimistic lock, transaction manager, or provider error | Inspect commit root cause and error-handling path |
| Subflow commits early | Subflow did not reuse FMPC as expected or used another transaction | Verify `persistence-context` on parent/child and test |
| Lazy loading error during rendering | Association accessed outside bound request or after flow ended | Fetch required data in the active request or switch to DTOs |
| Errors on server restart | Repository does not support saving/restoring FMPC state as assumed | Check durable store and context recovery support |
| `javax`/`jakarta` class errors | Mixed JPA generation with Web Flow version | Align dependencies and imports |

### Review checklist

```text
□ Flow declares <persistence-context /> at flow level.
□ FlowExecutor registers JpaFlowExecutionListener.
□ Listener receives the matching EntityManagerFactory and PlatformTransactionManager.
□ DAOs share the same EntityManagerFactory and Spring-managed EntityManager.
□ Intermediate steps do not inadvertently commit read-write transactions.
□ Confirmation end-state has commit="true".
□ Cancellation end-state does not have commit="true".
□ Subflows declare persistence-context if sharing context is required.
□ Entities include @Version when concurrent edits must be detected.
□ Sessions/repositories define policies for long flows and timeouts.
□ Integration tests verify the database using a fresh persistence context.
```

## 19. Hands-on exercise: editing a booking across requests and committing once

Build a `bookingEdit` flow with these steps:

1. Accept `bookingId` and load the `Booking` entity via a Spring-managed DAO.
2. Declare `<persistence-context />` and register `JpaFlowExecutionListener` on `FlowExecutor`.
3. Display a DTO containing arrival date and guest count; allow binding only these two fields.
4. When the user clicks **Review**, apply valid fields onto the managed entity and move to the review screen.
5. Allow navigating back to edit multiple times; confirm each subsequent request uses the same flow execution's context.
6. When the user clicks **Confirm**, exit at `<end-state id="confirmed" commit="true" />`.
7. When the user clicks **Cancel**, exit at a non-committing end-state.
8. Create a `guestDetails` subflow that also declares `<persistence-context />`, edits a booking property, and verifies the parent still controls the final commit.
9. Add `@Version` to the entity and simulate two users editing the same booking.
10. Write integration tests proving changes are absent from the database prior to commit, persisted after commit, and discarded on cancel.

This is complete when the flow keeps the entity managed across steps, transactions open only at necessary boundaries, the confirmation branch commits exactly once, and the cancellation branch does not persist FMPC edits. If the application needs to resume workflows after session timeouts or server restarts, add tests for execution save/restore before adopting FMPC as the primary persistence model.

## 20. References

- [Spring Web Flow Reference Guide 2.5.x — Flow Managed Persistence](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/flow-managed-persistence.html): declaring `<persistence-context />`, configuring `JpaFlowExecutionListener`, commit end-states, and sharing persistence contexts in subflows.
- [JpaFlowExecutionListener API — Spring Web Flow 3.0.1](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/persistence/JpaFlowExecutionListener.html): context lifecycle, per-request bind/unbind, and committing when reaching a commit state.
- [JpaFlowExecutionListener API — Spring Web Flow 2.4.5](https://docs.spring.io/spring-webflow/docs/2.4.5.RELEASE/api/org/springframework/webflow/persistence/JpaFlowExecutionListener.html): constructor using `javax.persistence.EntityManagerFactory` in the Web Flow 2.x line.

`JpaFlowExecutionListener` fits workflows where a flow needs to keep a persistence context so users can edit entities across steps and decide whether to commit at the end. Declaring `<persistence-context />`, registering the listener with the right factory and transaction manager, and clearly marking commit end-states are three inseparable parts of the configuration. By keeping transactions short, applying optimistic locking, sharing context intentionally with subflows, and testing with an independent persistence context, an application can preserve intermediate edits while retaining full control over when data is persisted.
