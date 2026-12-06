# Testing Commit, Cancellation, and Optimistic Locking Conflicts

In **Spring Web Flow**, a multi-step workflow can hold a JPA entity inside a persistence context across multiple requests. Users can edit fields, review them, go back to make adjustments, and only then confirm. When the flow ends, the application must ensure changes persist at the right time; if the user cancels, uncommitted changes must not be written to the database; if someone else modified the same record in the meantime, the system must detect the conflict and protect the newer data.

Under the **Flow-Managed Persistence Context (FMPC)** model, `JpaFlowExecutionListener` keeps an `EntityManager` attached to the flow execution and commits when the flow reaches an end-state marked `commit="true"`. This mechanism is commonly paired with optimistic locking via `@Version`. Accordingly, tests must prove three independent behaviors:

1. **Commit:** changes appear in the database only after the flow finishes at a committing end-state.
2. **Cancel:** uncommitted changes are discarded when the flow ends at a non-committing end-state.
3. **Conflict:** two flows edit the same entity from an older version; the later-committing flow receives a conflict rather than overwriting the earlier committed changes.

This lesson belongs to the **Integration Testing** chapter and focuses on fixture design, attaching `JpaFlowExecutionListener` to flow tests, inspecting data via a fresh persistence context, simulating two concurrent executions, verifying rollbacks, and building a recovery path for users when data has changed.

## 1. Behavior of Flow-Managed Persistence That Must Be Tested

FMPC creates a persistence context when the flow starts, stores it in `flowScope`, binds it to the thread while processing a request, and unbinds it when the flow pauses. When the flow ends:

- An end-state with `commit="true"` tells the listener to commit changes inside a transaction.
- An end-state without `commit="true"` ends the flow without asking the listener to commit.
- After completion, the listener unbinds and closes the persistence context.

Intermediate data operations should run non-transactionally or inside read-only transactions compatible with the JPA transaction manager/provider. A separate read-write transaction committed mid-flow can mutate the database even if the user later clicks Cancel.

```mermaid
flowchart TD
    A["Flow starts"] --> B["JpaFlowExecutionListener creates EntityManager"]
    B --> C["Load entity and edit across multiple requests"]
    C --> D{"End-state"}
    D -->|"commit=true"| E["Transaction + flush + commit"]
    D -->|"no commit"| F["Close context, discard uncommitted changes"]
    E --> G["Close EntityManager"]
    F --> H["Database retains previously committed data"]
    G --> I["Flow ends"]
    H --> I
```

**A test checking only that the flow reached the right end-state is insufficient.** You must re-read the database after the execution finishes to verify the persistence outcome.

## 2. Preparing the Right Configuration Before Writing Tests

The flow must declare a persistence context:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <persistence-context />
    <!-- states, transitions, and end-states -->
</flow>
```

The test's `FlowExecutor` must attach `JpaFlowExecutionListener` with the exact `EntityManagerFactory` and `PlatformTransactionManager`:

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

In tests, the real listener must execute. If a test only uses a mock service returning fake entities without attaching the listener, it fails to test FMPC's commit/cancel lifecycle.

Services/repositories invoked by the flow must share the same persistence unit. A Spring-managed DAO using `@PersistenceContext` can use the active `EntityManager` bound by the listener. Do not create an independent `EntityManager` in a service and expect its changes to belong to FMPC.

## 3. Sample Entity with Optimistic Version

Use a small entity so outcomes can be clearly observed:

```java
package com.example.booking;

import javax.persistence.Column;
import javax.persistence.Entity;
import javax.persistence.Id;
import javax.persistence.Version;

@Entity
public class Booking {

    @Id
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false)
    private String guestName;

    @Column(nullable = false)
    private Integer guestCount;

    protected Booking() {
    }

    public Booking(Long id, String guestName, Integer guestCount) {
        this.id = id;
        this.guestName = guestName;
        this.guestCount = guestCount;
    }

    public Long getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getGuestName() {
        return guestName;
    }

    public void setGuestName(String guestName) {
        this.guestName = guestName;
    }

    public Integer getGuestCount() {
        return guestCount;
    }

    public void setGuestCount(Integer guestCount) {
        this.guestCount = guestCount;
    }
}
```

The example uses `javax.persistence` to match Spring Web Flow 2.5.x and its corresponding JPA generation. `@Version` can use any numeric type supported by JPA; `Long` fits this example well. Each entity should have only one version attribute, declared on the root entity or mapped superclass. The persistence provider increments the version automatically when writing the entity; the application must never assign `version` like an ordinary form field.

Never bind `version` directly from an HTTP request. Version is concurrency-control metadata managed by the persistence provider.

## 4. Sample Flow with Confirm and Cancel Branches

The booking flow below loads a managed entity, applies permitted edits, and lets the user review:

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
            expression="bookingRepository.findForFlow(bookingId)"
            result="flowScope.booking" />
        <evaluate
            expression="bookingMapper.toForm(flowScope.booking)"
            result="flowScope.bookingForm" />
    </on-start>

    <view-state id="editBooking"
                view="booking/edit"
                model="bookingForm">
        <transition on="review" to="applyChanges" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <action-state id="applyChanges">
        <evaluate expression="bookingAction.apply" />
        <transition on="success" to="reviewBooking" />
    </action-state>

    <view-state id="reviewBooking" view="booking/review">
        <transition on="back" to="editBooking" />
        <transition on="confirm" to="confirmed" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="confirmed" commit="true" />
    <end-state id="cancelled" />
</flow>
```

`bookingAction.apply` simply copies valid fields from the DTO onto the managed entity. An action extending `MultiAction` to use the `success()` helper:

```java
import org.springframework.webflow.action.MultiAction;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

public class BookingAction extends MultiAction {

    public Event apply(RequestContext context) {
        Booking booking =
            (Booking) context.getFlowScope().get("booking");
        BookingForm form =
            (BookingForm) context.getFlowScope().get("bookingForm");

        booking.setGuestName(form.getGuestName());
        booking.setGuestCount(form.getGuestCount());

        return success();
    }
}
```

This action does not open its own read-write transaction. The listener still owns the persistence context and decides when to commit at the end-state. If a service/action is annotated with class-level default `@Transactional`, review transaction boundaries to avoid premature commits.

## 5. Separating Flow Tests, Persistence Tests, and HTTP Tests

A good test suite tests each layer appropriately:

| Layer | Objective | Common Tools |
| --- | --- | --- |
| Action/service unit test | Fields are applied properly, business rules hold | JUnit, mocks |
| Flow execution test | Events lead to right states/end-states, confirm/cancel branches work | `AbstractXmlFlowExecutionTests`, `MockExternalContext` |
| JPA integration test | Commit, rollback, and version checks affect the real database | JPA provider, transaction manager, test database |
| MVC/HTTP integration test | Requests go through adapter, redirects, and conflict messages render | MockMvc or servlet container |

Do not replace persistence tests with a mocked `EntityManager` when the goal is verifying optimistic locking. You need a real JPA provider and database executing version-checked updates.

## 6. Attaching `JpaFlowExecutionListener` to Flow Execution Tests

Spring Web Flow provides `AbstractXmlFlowExecutionTests` to test XML flows. This base class offers `setFlowExecutionListener(...)` and `setFlowExecutionListeners(...)` to attach listeners to test-created executions.

Skeleton test example:

```java
public class BookingFlowPersistenceTests
        extends AbstractXmlFlowExecutionTests {

    private EntityManagerFactory entityManagerFactory;
    private PlatformTransactionManager transactionManager;
    private BookingRepository bookingRepository;
    private BookingMapper bookingMapper;
    private BookingAction bookingAction;

    @Override
    protected void setUp() throws Exception {
        super.setUp();
        setFlowExecutionListener(
            new JpaFlowExecutionListener(
                entityManagerFactory, transactionManager));
    }

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory factory) {
        return factory.createClassPathResource(
            "flows/booking/booking.xml", getClass());
    }

    @Override
    protected void configureFlowBuilderContext(
            MockFlowBuilderContext builderContext) {
        builderContext.registerBean("bookingRepository",
                                    bookingRepository);
        builderContext.registerBean("bookingMapper", bookingMapper);
        builderContext.registerBean("bookingAction", bookingAction);
    }
}
```

This is an integration skeleton: `EntityManagerFactory`, the transaction manager, and business beans must be initialized from a real test fixture or injected from a Spring test context. The listener configuration must use the exact factory/transaction manager pair used by the repository.

When testing only flow paths without JPA, stub services work fine. However, the tests in this lesson require the real listener and persistence provider to verify database effects.

## 7. Seeding Data and Re-Reading with a Fresh Persistence Context

Seed initial data in an independent transaction. The example below assumes a resource-local test persistence unit; if using JTA, seed fixtures via the test's transaction manager rather than `EntityTransaction` directly:

```java
private void seedBooking(Long id, String guestName, int guestCount) {
    EntityManager entityManager =
        entityManagerFactory.createEntityManager();
    EntityTransaction transaction = entityManager.getTransaction();

    try {
        transaction.begin();
        entityManager.persist(
            new Booking(id, guestName, guestCount));
        transaction.commit();
    } catch (RuntimeException ex) {
        if (transaction.isActive()) {
            transaction.rollback();
        }
        throw ex;
    } finally {
        entityManager.close();
    }
}
```

When verifying results, open a fresh persistence context and return a simple snapshot:

```java
private BookingSnapshot readBooking(Long id) {
    EntityManager entityManager =
        entityManagerFactory.createEntityManager();
    EntityTransaction transaction = entityManager.getTransaction();

    try {
        transaction.begin();
        Booking booking = entityManager.find(Booking.class, id);

        BookingSnapshot snapshot = new BookingSnapshot(
            booking.getGuestName(),
            booking.getGuestCount(),
            booking.getVersion());

        transaction.commit();
        return snapshot;
    } finally {
        if (transaction.isActive()) {
            transaction.rollback();
        }
        entityManager.close();
    }
}
```

`BookingSnapshot` holds only values needed for assertions, not a managed entity; it is a small immutable DTO with a constructor and getters for `guestName`, `guestCount`, and `version`. Reading via a fresh context avoids first-level cache hits returning stale in-memory objects and misleading tests into thinking the database updated.

DTO structure example:

```java
public final class BookingSnapshot {
    private final String guestName;
    private final Integer guestCount;
    private final Long version;

    public BookingSnapshot(String guestName, Integer guestCount, Long version) {
        this.guestName = guestName;
        this.guestCount = guestCount;
        this.version = version;
    }

    public String getGuestName() { return guestName; }
    public Integer getGuestCount() { return guestCount; }
    public Long getVersion() { return version; }
}
```

## 8. Confirm Test: Commit Only When Reaching a Committing End-State

Scenario:

1. Seed booking with `guestCount = 2`.
2. Start flow with `bookingId`.
3. Update form to `guestCount = 4`.
4. Send `review` event; flow applies edits to the managed entity and pauses at `reviewBooking`.
5. Send `confirm` event; flow ends at `confirmed` with `commit="true"`.
6. Read booking using a fresh persistence context.

Flow driving example:

```java
public void testConfirmCommitsManagedChanges() {
    seedBooking(42L, "Lan", 2);
    Long initialVersion = readBooking(42L).getVersion();

    MutableAttributeMap<Object> input = new LocalAttributeMap<>();
    input.put("bookingId", 42L);
    startFlow(input, new MockExternalContext());

    BookingForm form = new BookingForm();
    form.setGuestName("Lan");
    form.setGuestCount(4);
    getFlowScope().put("bookingForm", form);

    MockExternalContext review = new MockExternalContext();
    review.setEventId("review");
    resumeFlow(review);
    assertCurrentStateEquals("reviewBooking");

    BookingSnapshot beforeConfirm = readBooking(42L);
    assertEquals(Integer.valueOf(2), beforeConfirm.getGuestCount());

    MockExternalContext confirm = new MockExternalContext();
    confirm.setEventId("confirm");
    resumeFlow(confirm);

    assertFlowExecutionEnded();
    assertFlowExecutionOutcomeEquals("confirmed");

    BookingSnapshot saved = readBooking(42L);
    assertEquals(Integer.valueOf(4), saved.getGuestCount());
    assertTrue(saved.getVersion() > initialVersion);
}
```

Tests must assert both outcome and database state. Reaching `confirmed` only proves navigation; reading `guestCount` and `version` from a fresh context proves the commit actually took place.

To inspect the pre-commit boundary clearly, query the database while the flow is paused at `reviewBooking` and assert the value is still `2`. Only after sending `confirm` should it change to `4`.

## 9. Cancel Test: Uncommitted Changes Are Not Saved

The cancel branch must terminate at an end-state without `commit="true"`. Test:

1. Seed booking with `guestCount = 2`.
2. Start flow and load managed entity.
3. Update form to `guestCount = 5`.
4. Send `review` event so the action applies changes onto the managed entity and pauses at `reviewBooking`.
5. Read database with a fresh context; value must still be 2 since the flow has not committed.
6. Send `cancel` event to reach `cancelled`.
7. Confirm flow ended and read booking using a fresh persistence context.

```java
public void testCancelDiscardsUncommittedChanges() {
    seedBooking(42L, "Lan", 2);

    MutableAttributeMap<Object> input = new LocalAttributeMap<>();
    input.put("bookingId", 42L);
    startFlow(input, new MockExternalContext());

    BookingForm form = new BookingForm();
    form.setGuestName("Lan");
    form.setGuestCount(5);
    getFlowScope().put("bookingForm", form);

    MockExternalContext review = new MockExternalContext();
    review.setEventId("review");
    resumeFlow(review);
    assertCurrentStateEquals("reviewBooking");

    BookingSnapshot pending = readBooking(42L);
    assertEquals(Integer.valueOf(2), pending.getGuestCount());

    MockExternalContext cancel = new MockExternalContext();
    cancel.setEventId("cancel");
    resumeFlow(cancel);

    assertFlowExecutionEnded();
    assertFlowExecutionOutcomeEquals("cancelled");

    BookingSnapshot unchanged = readBooking(42L);
    assertEquals(Integer.valueOf(2), unchanged.getGuestCount());
}
```

The database value remaining `2` proves edits lived only inside the flow's persistence context and were discarded when the flow ended without committing.

### Cancellation Cannot Undo a Previously Committed Transaction

If an intermediate action calls a service with a read-write transaction and that service commits changes, transitioning to `cancelled` cannot automatically roll back the already completed transaction. Tests should include a check on service wiring:

- Normal path creates no intermediate read-write transactions.
- No repository operation writes data before the confirming end-state.
- Additional queries needing transactions must use read-only transactions compatible with the transaction manager/provider.

Never use `cancelled` as an automatic compensation mechanism for side effects already committed in another service, sent emails, or external API calls.

## 10. Why Must You Read with a Fresh `EntityManager`?

A JPA persistence context maintains a first-level cache. If a test holds onto an entity or reads again using the same `EntityManager`, results may reflect the in-memory object rather than database state after commit/rollback.

The verification sequence should be:

```text
Flow's EntityManager
  → load Booking
  → edit guestCount
  → commit or cancel
  → listener closes EntityManager

Fresh verification EntityManager
  → open new transaction
  → SELECT Booking by ID
  → assert guestCount and version
  → close EntityManager
```

Do not just call `entityManager.clear()` on the flow's context and treat it as an independent check. Creating a brand-new context proves data was truly committed to the database by the transaction.

## 11. How Does Optimistic Locking Protect Data?

Optimistic locking assumes conflicts are rare, so it avoids locking rows for the entire time a user keeps a form open. The persistence provider loads the version alongside the entity and checks that version during updates or deletes.

Example:

1. Flow A loads booking at version `7`.
2. Flow B also loads booking at version `7`.
3. Flow A changes guest count and commits; provider updates version to `8`.
4. Flow B still holds the entity at version `7`.
5. Flow B commits; provider detects the database version is `8`, no longer matching version `7` read by B.
6. Provider throws `OptimisticLockException` and marks the active transaction for rollback.

```mermaid
sequenceDiagram
    participant A as Flow A / EntityManager A
    participant B as Flow B / EntityManager B
    participant DB as Database
    A->>DB: SELECT Booking, version=7
    B->>DB: SELECT Booking, version=7
    A->>A: Edit guestCount=3
    B->>B: Edit guestCount=4
    A->>DB: UPDATE ... WHERE id=42 AND version=7
    DB-->>A: 1 row, version becomes 8
    A->>DB: COMMIT
    B->>DB: UPDATE ... WHERE id=42 AND version=7
    DB-->>B: 0 rows, version mismatch
    B-->>B: OptimisticLockException
    Note over B,DB: Transaction B rolls back
```

Two flows do not need to run concurrently on two threads at the exact same instant to reproduce a conflict. Both simply need to hold entities read from the same version and then commit one after the other.

## 12. Testing Two Flow Executions Editing the Same Booking

To test a real conflict, create **two independent flow executions**, each with its own persistence context. You can share the same `SharedAttributeMap` as the session map for two `MockExternalContext` instances when testing the default HTTP-session-backed repository; the mock API provides `setSessionMap(SharedAttributeMap)`. That way both executions belong to the same test session while keeping distinct execution keys and `EntityManager` instances.

| Step | Flow A | Flow B |
| --- | --- | --- |
| 1 | Load booking version 7 | |
| 2 | | Load same booking version 7 |
| 3 | Edit guest count to 3 | Edit guest count to 4 |
| 4 | Pause at review screen | Pause at review screen |
| 5 | Confirm and commit successfully, version becomes 8 | |
| 6 | | Confirm and attempt committing version 7 |
| 7 | | Receives optimistic locking conflict and rolls back |

With a session-based execution repository, both test requests should share the same test session if the repository stores executions under that session. Each execution must still have its own execution key. If the test uses another repository, configure the two executions as required by that repository.

You can drive both executions via `FlowExecutor`:

```java
import org.springframework.webflow.core.collection.LocalAttributeMap;
import org.springframework.webflow.core.collection.MutableAttributeMap;
import org.springframework.webflow.core.collection.SharedAttributeMap;
import org.springframework.webflow.executor.FlowExecutionResult;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.webflow.test.MockExternalContext;

private MutableAttributeMap<Object> inputFor(Long bookingId) {
    MutableAttributeMap<Object> input = new LocalAttributeMap<>();
    input.put("bookingId", bookingId);
    return input;
}

private MockExternalContext event(
        String eventId, SharedAttributeMap<Object> sessionMap) {
    MockExternalContext context = new MockExternalContext();
    context.setSessionMap(sessionMap);
    context.setEventId(eventId);
    return context;
}

private MockExternalContext reviewEvent(
        int guestCount, SharedAttributeMap<Object> sessionMap) {
    MockExternalContext context = new MockExternalContext();
    context.setSessionMap(sessionMap);
    context.setEventId("review");
    context.putRequestParameter("guestCount",
                                Integer.toString(guestCount));
    return context;
}

public void testTwoExecutionsWithSameInitialVersion() {
    MockExternalContext externalContextA = new MockExternalContext();
    MockExternalContext externalContextB = new MockExternalContext();
    externalContextB.setSessionMap(externalContextA.getSessionMap());

    FlowExecutionResult a = flowExecutor.launchExecution(
        "booking", inputFor(42L), externalContextA);
    FlowExecutionResult b = flowExecutor.launchExecution(
        "booking", inputFor(42L), externalContextB);

    assertTrue(a.isPaused());
    assertTrue(b.isPaused());

    String keyA = a.getPausedKey();
    String keyB = b.getPausedKey();

    // Both executions are paused after loading the same version.
    // Bind different values onto each execution's form.
    FlowExecutionResult reviewA =
        flowExecutor.resumeExecution(
            keyA, reviewEvent(3, externalContextA.getSessionMap()));
    assertTrue(reviewA.isPaused());
    FlowExecutionResult confirmA =
        flowExecutor.resumeExecution(
            reviewA.getPausedKey(),
            event("confirm", externalContextA.getSessionMap()));
    assertTrue(confirmA.isEnded());

    // Then resume B from the older snapshot.
    FlowExecutionResult reviewB =
        flowExecutor.resumeExecution(
            keyB, reviewEvent(4, externalContextB.getSessionMap()));
    assertTrue(reviewB.isPaused());

    try {
        flowExecutor.resumeExecution(
            reviewB.getPausedKey(),
            event("confirm", externalContextB.getSessionMap()));
        fail("Expected an optimistic locking conflict");
    } catch (RuntimeException ex) {
        assertTrue(hasOptimisticLockCause(ex));
    }
}
```

This is an execution-driving skeleton; `event(...)` creates a `MockExternalContext` with the right event ID, and the test fixture must provide the shared session/repository context for both executions when using session-backed storage. Ensure A and B's forms hold different values before firing `review`.

Another option is running two independent test harness instances against the same database fixture. What matters is never sharing an `EntityManager` between A and B, since sharing contexts fails to simulate two users reading separate revisions.

## 13. Asserting Conflicts Without Coupling to Exception Wrappers

The JPA provider can detect version mismatches during an API call, upon `flush()`, or at transaction commit. Passing through the Spring transaction manager and Web Flow, exceptions may be wrapped in a `FlowException`, a transaction exception, or a Spring-translated exception.

Therefore, integration tests should not assert that every setup throws one exact wrapper class on one exact line. Instead:

1. Verify the commit operation failed.
2. Walk the cause chain looking for `javax.persistence.OptimisticLockException` or Spring's corresponding translated optimistic-lock exception.
3. Confirm the transaction rolled back.
4. Read the database via a fresh persistence context and confirm flow A's data remains intact.
5. Confirm flow B's edits did not overwrite A's data.

Example helper inspecting the cause chain:

```java
private boolean hasOptimisticLockCause(Throwable error) {
    Throwable current = error;
    while (current != null) {
        if (current instanceof javax.persistence.OptimisticLockException
                || current instanceof
                   org.springframework.dao.OptimisticLockingFailureException) {
            return true;
        }
        current = current.getCause();
    }
    return false;
}
```

If your project uses another exception translation hierarchy, include that stack's exception type. Do not assert solely on text messages, as wording depends on provider, database, and locale.

## 14. Verifying Transaction Rollback After Commit Errors

JPA requires the persistence provider to throw `OptimisticLockException` when a version check fails; the active transaction is marked for rollback. Tests should check database state after the failure:

| Data | Before Test | After A Commits | After B Conflicts |
| --- | --- | --- | --- |
| `guestCount` | 2 | 3 | 3 |
| `version` | 7 | 8 | 8 |

Flow B must not write `guestCount = 4` or increment the version again. This proves transaction B left no partial updates behind.

If commit fails due to another constraint, apply the same rule: verify transaction rollback and that data matches its pre-failure state. You can add unique-constraint or not-null-constraint violation tests to cover general commit failure paths.

## 15. Do Not Wrap the Entire Test in a Rollback-Only Transaction

A common mistake is putting `@Transactional` on the whole test and expecting `JpaFlowExecutionListener` to commit like in production. The test transaction may start an outer transaction, causing the listener's transaction to join or bind to it depending on propagation/config. Post-test observations may then fail to reflect real commit boundaries.

For commit/cancel/conflict tests:

- Create initial fixtures in a separate transaction and commit them before starting the flow.
- Let the listener open the final commit transaction just as in the real app.
- Read results using a new transaction/persistence context after the flow finishes.
- Avoid outer test transactions spanning the whole flow lifecycle when verifying real commits.
- If the test framework forces managed transactions, configure propagation and commit points explicitly; never draw conclusions from a rollback-only test.

This is especially vital for optimistic locking: flow A must genuinely commit the new version to the database before flow B tries to commit.

## 16. Testing Subflow Branches and Parent Commit Decisions

If a subflow declares `<persistence-context />` and reuses the context created by the parent, the listener ignores the commit flag on the subflow's end-state. The parent flow retains final commit authority.

Write two tests:

| Scenario | Expected Outcome |
| --- | --- |
| Subflow edits booking and ends; parent continues and confirms | Database updates only when parent reaches committing end-state |
| Subflow edits booking and ends; parent chooses cancel | Uncommitted changes are not saved |

If the subflow runs standalone as a root flow, it owns its own persistence context and its own end-state decides commits. Tests should distinguish those two invocation modes.

## 17. Handling Conflicts in the Application

When commit fails due to optimistic locking, data in the flow's persistence context is stale. Never automatically retry committing the same entity, because the transaction rolled back and the version still mismatches.

A sound handling path:

1. Record the conflict at the flow/service boundary and log the business ID plus correlation ID, avoiding personal data logs.
2. Inform the user that the record was updated by someone else.
3. Re-read the latest revision in a fresh persistence context/transaction.
4. Show the latest values alongside the user's submitted fields if safely held as a DTO.
5. Let the user compare, re-select, or deliberately reapply edits.
6. Launch a new flow execution or a new service operation based on the latest version.

Never treat "reload and silently overwrite" as conflict handling. Doing so can wipe out another user's changes—the exact problem optimistic locking exists to prevent.

Commit runs inside the lifecycle listener when the root flow reaches a committing state. Thus exceptions can surface at execution-end boundaries rather than inside the action that mutated the entity. Tests must cover exceptions from the final confirm step and the corresponding HTTP/flow response. Wrapper details and exception handlers vary by transaction manager, provider, and `FlowExecutor` setup.

## 18. Comprehensive Test Matrix

| Group | Scenario | Mandatory Assertion |
| --- | --- | --- |
| Commit | Confirm reaches `commit="true"` end-state | Database reflects changes after flow ends |
| Commit | Flow paused at review before confirm | Database shows no intermediate changes yet |
| Cancel | Cancel from edit screen | Database retains original values |
| Cancel | Cancel after returning from subflow | Parent does not commit shared context |
| Transaction boundary | Intermediate service invoked | No premature read-write transaction commit |
| Optimistic lock | Two flows load same version | Both hold identical initial version |
| Optimistic lock | Flow A commits first | Version increments and A's data is saved |
| Optimistic lock | Flow B commits second | Optimistic lock exception raised, transaction rolled back |
| Rollback | Read after conflict via fresh context | A's data intact, B's data absent |
| Commit failure | Constraint violated on commit | Transaction rolls back, no partial writes |
| Subflow | Child ends, parent continues | Child does not prematurely commit parent's context |
| Test isolation | Fixtures seeded prior to flow | Tests do not share persistence contexts for assertions |
| MVC integration | Commit conflict over HTTP | User receives actionable conflict feedback |

## 19. Common Mistakes When Writing Tests

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Cancel test still shows changed data | Intermediate service committed a read-write transaction | Inspect `@Transactional`, flushes, and transaction boundaries |
| Commit test writes nothing to database | Flow lacks persistence context, listener missing, or end-state lacks `commit="true"` | Inspect XML, `FlowExecutor`, and listener |
| Test reports data saved before confirm | Test reads same persistence context or service committed early | Read with a fresh context and inspect service |
| Two flows fail to conflict | Shared `EntityManager` or second flow loaded entity after A committed | Ensure both load the same version before the first commit |
| Conflict appears only at commit, not in action | Version check executes at flush/commit | Assert at flow completion boundary and inspect cause chain |
| Flow A commits yet B fails to resume | Execution key/session context not preserved in test repository | Use proper repository/session fixture and track paused keys |
| Optimistic lock test rolls back entire fixture | Test-managed transaction wraps both flows | Commit fixtures independently, remove outer transaction |
| Version fails to increment as expected | Entity lacks `@Version`, field set manually, or no update occurred | Check mapping and let provider manage version |
| Tests only pass with mock database | Mocks do not run real version predicates/transactions | Run JPA integration tests with real provider and DB |
| Parent cancels yet child data persists | Subflow opens separate read-write transaction or context not propagated | Check `<persistence-context>` in parent/child and service boundaries |

## 20. Practice Exercise: Verifying Commit, Cancel, and Conflict

Build a `booking` flow using `JpaFlowExecutionListener` and a `Booking` entity with `@Version`.

Requirements:

1. Seed a booking fixture with `guestCount = 2`.
2. Write the flow with `editBooking`, `reviewBooking`, a `confirmed` end-state with `commit="true"`, and a non-committing `cancelled` end-state.
3. Attach `JpaFlowExecutionListener` to the test execution or real `FlowExecutor`.
4. Write a confirm test changing count to 4 and verify using a fresh `EntityManager`.
5. Write a cancel test changing count to 5 while verifying the database remains 2.
6. Read the database at the review screen to prove intermediate edits are uncommitted.
7. Launch two independent flow executions loading the booking at the same version.
8. Have flow A change to 3 and commit; have flow B change to 4 and commit afterward.
9. Assert flow B hits an optimistic locking conflict, rolls back its transaction, and the database keeps 3.
10. Add a test for a subflow sharing the persistence context where the parent decides commit/cancel.
11. Add a commit-failure test triggered by a constraint violation and confirm no partial writes occur.
12. If exposed via MVC, add an integration test confirming conflicts render as actionable user messages.

Done when tests prove all three behaviors against a real database: confirmation saves changes, cancellation discards uncommitted edits, and a flow holding a stale version cannot overwrite newer data. Every persistence assertion must read from an independent transaction/persistence context after the flow completes the right end-state.

## 21. References

- [Spring Web Flow 2.5.1 Reference Guide — Flow Managed Persistence](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/): flow-scoped persistence context, `commit="true"`, intermediate transactions, and propagation to subflows.
- [JpaFlowExecutionListener API — Spring Web Flow 2.5.1](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/persistence/JpaFlowExecutionListener.html): EntityManager lifecycle, per-request bind/unbind, commit, and close when the flow finishes.
- [Spring Web Flow 2.5.1 Reference Guide — Testing flows](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/): `AbstractXmlFlowExecutionTests`, mock external context, flow startup, and event handling.
- [AbstractXmlFlowExecutionTests API — Spring Web Flow 2.5.1](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/test/execution/AbstractXmlFlowExecutionTests.html): test base for XML flows.
- [AbstractExternalizedFlowExecutionTests API — Spring Web Flow 2.5.1](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/test/execution/AbstractExternalizedFlowExecutionTests.html): `setFlowExecutionListener` and `setFlowExecutionListeners`.
- [Java EE 8 JPA — @Version](https://jakarta.ee/specifications/platform/8/apidocs/javax/persistence/Version.html): valid version types and version checking rules when persisting entities, matching the `javax.persistence` namespace.
- [Java EE 8 JPA — OptimisticLockException](https://jakarta.ee/specifications/platform/8/apidocs/javax/persistence/OptimisticLockException.html): exception that may arise on API calls, flush, or commit; active transaction marked for rollback.

Testing FMPC must go beyond verifying the flow hits the right state. Attach the real listener, observe data through a fresh persistence context, keep intermediate transactions from committing prematurely, and simulate two flows reading the same version. Doing so verifies the core guarantees of multi-step workflows: saving only on user confirmation and never overwriting changes committed by someone else.
