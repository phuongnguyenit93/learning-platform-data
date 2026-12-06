# Integrating Hibernate Based on Your Version Capabilities

## 1. Hibernate's role in a multi-step flow

Spring Web Flow (SWF) orchestrates a journey across multiple HTTP requests. For instance, a user edits booking details in steps:

1. Open the booking record.
2. Adjust check-in/check-out dates and guest count.
3. Review changes.
4. Confirm to save, or cancel to discard changes.

Hibernate maps Java objects to relational data and provides a **persistence context** to track entities. Spring manages creating `SessionFactory`, integrating Sessions with transactions, and providing transaction managers. Spring Web Flow can coordinate with those components in two ways:

- **Flow-managed persistence context (FMPC):** a persistence context is attached to the flow lifecycle; users can edit entities across requests and commit when the flow finishes at a marked end-state.
- **Service-layer persistence:** the flow holds only DTOs and IDs; services open transactions and read/write data per operation. This is usually easier to control for long flows, session timeouts, and multi-node deployments.

SWF includes dedicated listeners for both the native Hibernate API and JPA: `HibernateFlowExecutionListener` and `JpaFlowExecutionListener`. Which choice fits depends on **the versions of SWF, Spring Framework, Hibernate ORM, and the API style used by the application**.

## 2. Check compatibility before configuring

Do not take an old XML snippet and simply bump dependency version numbers. Generations of Spring/Hibernate differ in namespaces, APIs, and how Spring supports native Hibernate.

| Platform | Integration details to note |
| --- | --- |
| Spring Web Flow 2.5.x | Legacy line paired with Spring Framework 5 and Java 8+; 2.5 docs describe Hibernate 5. |
| Spring Web Flow 3.0.x | Requires Java 17+ and Spring Framework 6.0+; includes `HibernateFlowExecutionListener` and `JpaFlowExecutionListener`. |
| Spring Framework 6 + Hibernate ORM 5.5/5.6 | Spring supports native `LocalSessionFactoryBean` in package `org.springframework.orm.hibernate5`, typically paired with `HibernateTransactionManager`. |
| Spring Framework 6 + Hibernate ORM 6 | Spring supports Hibernate 6 primarily as a JPA provider; for new applications, use `LocalContainerEntityManagerFactoryBean`, `JpaTransactionManager`, and Web Flow's JPA listener. |

The Spring Framework 6 documentation states clearly that native `LocalSessionFactoryBean` is compatible with Hibernate ORM 5.5/5.6; Hibernate ORM 6 is officially supported as a JPA provider. Therefore, the presence of `HibernateFlowExecutionListener` in SWF **does not mean every Spring/Hibernate combination can use the native listener**. Check your dependency tree and version-matched documentation before choosing a configuration.

For the SWF 3.0 line, baseline requirements are Java 17+ and Spring Framework 6.0+. The SWF 2.5 line is the legacy option for applications still running Spring 5. When upgrading, upgrade the whole stack to a verified combination rather than bumping `spring-webflow` in isolation.

## 3. Two integration models and how to choose

| Criterion | Flow-managed persistence | Service-layer persistence |
| --- | --- | --- |
| Where persistence context lives | Attached to flow scope and flow lifecycle | Inside service transactions |
| Lifetime | Can span multiple requests | Typically only within a single service call |
| Commit point | End-state with `commit="true"` | Service command completes its transaction |
| Data held by flow | Can hold managed entities | Should hold DTOs, form data, and IDs |
| Best fit | Editing workflows intentionally committing once at the end | Long flows, multi-user, timeouts, retries, and multi-node clusters |
| Primary risks | Long-lived sessions, stale data, early flushes, session expiration | Must reload entities and handle updates between steps |

**Practical recommendation:** start with service-layer persistence unless there is a specific requirement to hold one persistence context throughout the flow. Choose FMPC only when the workflow needs to isolate intermediate edits and has a clear single commit point at the end.

### 3.1. Service-layer persistence

In this model, the flow does not declare `<persistence-context />` and does not need Web Flow's Hibernate listener. Services use their own transactions:

```java
@Service
public class BookingService {

    private final BookingRepository bookingRepository;

    public BookingService(BookingRepository bookingRepository) {
        this.bookingRepository = bookingRepository;
    }

    @Transactional(readOnly = true)
    public BookingForm loadForm(long bookingId, long currentUserId) {
        Booking booking = bookingRepository
            .findOwnedBooking(bookingId, currentUserId)
            .orElseThrow(BookingNotFoundException::new);

        return BookingForm.from(booking);
    }

    @Transactional
    public void update(long bookingId, long currentUserId,
                       BookingForm form) {
        Booking booking = bookingRepository
            .findOwnedBooking(bookingId, currentUserId)
            .orElseThrow(BookingNotFoundException::new);

        booking.changeDates(form.getCheckIn(), form.getCheckOut());
        booking.changeGuestCount(form.getGuestCount());
    }
}
```

This is a Spring Data/JPA-style example; the repository may use the native Hibernate API underneath. The key point is that read and write transactions close inside the service. The flow carries `bookingId` and `BookingForm` across view-states; when the user confirms, the service reloads the entity, checks permissions, and updates it.

The benefit is that the flow can pause for a long time without holding an active Hibernate Session managing entities. If data changes between steps, the service can verify the latest version/state before writing.

### 3.2. Flow-managed persistence context

FMPC fits when the application wants to:

- Create a persistence context when the flow starts.
- Load entities into that context.
- Perform edits across several view-states.
- Persist changes only when the flow finishes successfully at an end-state with `commit="true"`.
- Discard intermediate edits if the flow ends via a non-committing cancel branch.

SWF manages binding/unbinding the persistence context around request processing. This **does not mean keeping a database transaction open while the user reads pages and thinks**.

## 4. How does flow-managed persistence work?

With the Hibernate listener, the overall lifecycle is:

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Spring Web Flow
    participant L as HibernateFlowExecutionListener
    participant H as Hibernate Session
    participant DB as Database

    B->>F: Launch flow
    F->>L: Flow execution starts
    L->>H: Open new Session
    L->>F: Store persistenceContext in flow scope
    F->>H: Load entity and process first step
    L->>H: Unbind Session when flow pauses
    F-->>B: Render view + continuation URL
    B->>F: Next request / resume
    F->>L: Flow execution resuming
    L->>H: Bind Session as thread's current Session
    F->>H: Process event and edit entity
    L->>H: Unbind when flow pauses again
    B->>F: Confirm completion
    F->>L: Root flow ends at commit end-state
    L->>DB: Commit changes in transaction
    L->>H: Unbind and close Session
```

`HibernateFlowExecutionListener` performs these core responsibilities:

1. When a flow execution starts, creates a Hibernate `Session` and attaches it to flow scope under the persistence context attribute.
2. Before processing a request for a paused flow, binds the corresponding Session as the current Session for the processing thread.
3. When the flow pauses waiting for the user, unbinds the Session from the thread.
4. When the flow ends, commits if the end-state is a commit state; then unbinds the context and closes the Session.

The Session can be held for the flow's conversation, but it **does not tie up a thread or hold an open transaction/connection while the user waits**. The listener binds the Session to the thread only while processing a request.

## 5. Configuring native Hibernate with Spring Framework 6 and Hibernate 5.5/5.6

This section illustrates the native Hibernate stack supported by Spring Framework 6: `LocalSessionFactoryBean` and `HibernateTransactionManager` in `org.springframework.orm.hibernate5`.

### 5.1. Declaring SessionFactory and transaction manager

Spring XML example:

```xml
<bean id="sessionFactory"
      class="org.springframework.orm.hibernate5.LocalSessionFactoryBean">
    <property name="dataSource" ref="dataSource" />
    <property name="packagesToScan"
              value="com.example.booking.domain" />
    <property name="hibernateProperties">
        <props>
            <prop key="hibernate.hbm2ddl.auto">validate</prop>
            <prop key="hibernate.show_sql">false</prop>
        </props>
    </property>
</bean>

<bean id="transactionManager"
      class="org.springframework.orm.hibernate5.HibernateTransactionManager">
    <property name="sessionFactory" ref="sessionFactory" />
</bean>
```

`dataSource` must be a configured database connection bean. `packagesToScan` points to the entity package. `hibernate.hbm2ddl.auto=validate` is commonly used where schemas are managed separately; never use `create`/`create-drop` on production data.

`HibernateTransactionManager` manages transactions for a single `SessionFactory`. If the application uses container-managed JTA transactions or distributed transactions across multiple resources, choose `JtaTransactionManager` and configure Hibernate/JTA accordingly instead of copying this local configuration verbatim.

### 5.2. Registering HibernateFlowExecutionListener

The listener takes exactly two dependencies: `SessionFactory` and `PlatformTransactionManager`.

```xml
<bean id="hibernateFlowExecutionListener"
      class="org.springframework.webflow.persistence.HibernateFlowExecutionListener">
    <constructor-arg ref="sessionFactory" />
    <constructor-arg ref="transactionManager" />
</bean>

<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="hibernateFlowExecutionListener" />
    </webflow:flow-execution-listeners>
</webflow:flow-executor>
```

Ensure the listener is attached to the **flow executor that actually runs your flows**. Declaring the listener bean without adding it to `flow-execution-listeners` will not activate FMPC.

If you have multiple executors/registries, each executor can have its own listener list. Verify which executor is used by Spring MVC's `FlowHandlerAdapter`.

### 5.3. Flow definition enabling persistence context

In the flow XML, add `<persistence-context />` at flow level:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <persistence-context />

    <view-state id="editBooking" view="booking/edit">
        <transition on="confirm" to="confirmed" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <end-state id="confirmed" commit="true" />
    <end-state id="cancelled" />
</flow>
```

The `<persistence-context />` tag instructs Web Flow to apply a persistence context to the flow. The Hibernate listener manages creating and maintaining the Session. `commit="true"` marks the end-state at which changes are committed. The `cancelled` end-state has no commit flag, so it does not ask the listener to commit FMPC edits.

## 6. Business example: editing a booking and committing at the end

Suppose a user edits booking dates and guest count. The flow loads the entity, displays a form DTO containing only editable fields, and applies valid values to the Hibernate-managed entity.

### 6.1. DAO using current Session

With native Hibernate `LocalSessionFactoryBean`, a DAO can call `SessionFactory.getCurrentSession()`:

```java
public class BookingDao {

    private final SessionFactory sessionFactory;

    public BookingDao(SessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public Booking findForEdit(long bookingId) {
        return sessionFactory.getCurrentSession()
            .get(Booking.class, bookingId);
    }
}
```

`HibernateFlowExecutionListener` binds the flow's Session as the current Session during request processing. Thus, the DAO can obtain that Session via `getCurrentSession()` per Spring's native Hibernate setup.

Invoke the DAO only while the flow request is managed by the listener. Never access current Session from a background thread or after the flow has paused.

### 6.2. Form DTO and allowed update operation

Do not bind the entire Hibernate entity directly to the form. An entity may hold `id`, `ownerId`, `status`, `price`, administrative flags, or associations that the user must not change.

Use a form DTO:

```java
public class BookingEditForm {
    private LocalDate checkIn;
    private LocalDate checkOut;
    private int guestCount;

    // getters/setters
}
```

A component updating only permitted fields:

```java
public class BookingFlowUpdater {

    public void apply(Booking booking, BookingEditForm form) {
        if (form.getCheckOut().isBefore(form.getCheckIn())) {
            throw new IllegalArgumentException("Invalid date range");
        }
        if (form.getGuestCount() < 1 || form.getGuestCount() > 8) {
            throw new IllegalArgumentException("Invalid guest count");
        }

        booking.changeDates(form.getCheckIn(), form.getCheckOut());
        booking.changeGuestCount(form.getGuestCount());
    }
}
```

Under FMPC, `booking` is an entity managed by the Session. `apply` mutates state inside the persistence context; the database commit is executed by the listener at the commit end-state. This component must not open its own read-write transaction and commit early.

### 6.3. More complete flow XML

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <persistence-context />

    <var name="bookingForm"
         class="com.example.booking.BookingEditForm" />

    <on-start>
        <evaluate
            expression="bookingDao.findForEdit(requestParameters.bookingId)"
            result="flowScope.booking" />
        <evaluate
            expression="bookingFormFactory.from(flowScope.booking)"
            result="flowScope.bookingForm" />
    </on-start>

    <view-state id="editBooking"
                view="booking/edit"
                model="bookingForm">
        <binder>
            <binding property="checkIn" required="true" />
            <binding property="checkOut" required="true" />
            <binding property="guestCount" required="true" />
        </binder>

        <transition on="confirm" to="confirmed">
            <evaluate
                expression="bookingFlowUpdater.apply(flowScope.booking, flowScope.bookingForm)" />
        </transition>

        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <end-state id="confirmed" commit="true" />
    <end-state id="cancelled" />
</flow>
```

This is an illustrative skeleton; a real application needs typed flow inputs, ownership checks before loading the booking, validators for dates/guest counts, JSP/Thymeleaf views, exception handling, and result routing. `bookingFormFactory` copies only permitted values from the entity. Never take `bookingId` from a request and assume the user is authorized to edit that record.

**Note on variables:** the example declares `bookingForm` with `<var>` and re-initializes it in `<on-start>` to highlight that the form belongs to the flow. In real applications, you can omit `<var>` if the factory is the sole creator placing the form into `flowScope`.

## 7. Transaction boundaries: do not hold transactions while waiting for the user

FMPC keeps the Hibernate Session across the flow, but you should not open a database transaction and hold it across multiple requests. A transaction spanning user think time can:

- Hold connections or locks too long.
- Increase deadlock risk and degrade throughput.
- Cause stale reads inside the old transaction that miss updates from other users.
- Complicate rollback and recovery on session timeouts.

Under SWF's FMPC model, data operations inside the flow stay outside a read-write transaction by default until the final commit. The flow can call services to read data in read-only transactions; in that case, the Session uses manual flush mode to avoid prematurely flushing intermediate edits.

### 7.1. Avoid premature commits from services

Do not place a read-write `@Transactional` on a method invoked mid-flow if that method commits edits held in FMPC. If the service opens a transaction and commits before the user's final confirmation, the Cancel branch loses the ability to discard those writes.

Distinguish clearly:

| Activity | How handled in FMPC |
| --- | --- |
| Loading entity for editing | Use flow Session, or a read service in a configured read-only transaction |
| Updating managed entity properties | Changes stay in the persistence context, uncommitted |
| User moves across view-states | Session unbinds when flow pauses; no transaction kept open across wait time |
| User cancels | Exits at a non-committing end-state |
| User confirms successfully | Exits at an end-state with `commit="true"` |

### 7.2. Commits can fail

`commit="true"` does not guarantee data was saved if a database error occurs. Commit can fail due to:

- Optimistic locking conflict.
- Constraint violation.
- Database connection or transaction manager failure.
- Data no longer satisfying business rules.

The flow must have an exception-handling policy and never report success before commit completes. When retrying is needed, reload fresh state and ask the user to re-confirm conflicting data.

## 8. Optimistic locking when a flow spans multiple requests

While a user edits a booking in flow A, another user may edit the same record in flow B. Without concurrency control, the final commit can overwrite newer data.

Hibernate supports optimistic locking via a version field:

```java
@Entity
public class Booking {

    @Id
    private Long id;

    @Version
    private long version;

    private LocalDate checkIn;
    private LocalDate checkOut;
    private int guestCount;

    // domain methods
}
```

When Hibernate commits the edited entity, the version is checked to detect whether the record changed since the flow loaded it. If the version no longer matches, commit throws an optimistic locking exception instead of silently overwriting.

The flow must catch this error and route the user to an appropriate screen: reload fresh data, compare changes, or request re-editing. Do not automatically retry the exact same stale entity, because it still contains edits based on the old version.

## 9. Subflows and shared persistence contexts

A flow can call a subflow to select guests, enter an address, or confirm. FMPC can be passed to the subflow if the subflow also declares `<persistence-context />`.

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <persistence-context />

    <subflow-state id="editGuest" subflow="guestDetails">
        <input name="bookingId" value="flowScope.booking.id" />
        <transition on="updated" to="review" />
        <transition on="cancelled" to="review" />
    </subflow-state>

    <end-state id="confirmed" commit="true" />
</flow>
```

Subflow:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <persistence-context />

    <input name="bookingId" required="true" />

    <view-state id="guestDetails" view="booking/guest-details">
        <transition on="save" to="updated" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="updated" />
    <end-state id="cancelled" />
</flow>
```

When a subflow reuses the persistence context created by its parent, commit flags on the subflow's end-states are ignored; the parent flow retains the final commit decision. This avoids a subflow committing early while the parent workflow can still be cancelled.

Do not create an independent persistence context in the subflow if the goal is a single unit of editing shared with the parent. Verify that both parent and subflow declare persistence context per FMPC requirements.

## 10. Hibernate 6: integrating via the JPA listener

With Spring Framework 6 and Hibernate ORM 6, Spring recommends using Hibernate as a JPA provider for new applications. In that case, use `JpaFlowExecutionListener` instead of native `HibernateFlowExecutionListener`.

### 10.1. Configuring EntityManagerFactory and JpaTransactionManager

XML configuration example:

```xml
<bean id="entityManagerFactory"
      class="org.springframework.orm.jpa.LocalContainerEntityManagerFactoryBean">
    <property name="dataSource" ref="dataSource" />
    <property name="packagesToScan"
              value="com.example.booking.domain" />
    <property name="jpaVendorAdapter">
        <bean class="org.springframework.orm.jpa.vendor.HibernateJpaVendorAdapter" />
    </property>
</bean>

<bean id="transactionManager"
      class="org.springframework.orm.jpa.JpaTransactionManager">
    <property name="entityManagerFactory" ref="entityManagerFactory" />
</bean>

<bean id="jpaFlowExecutionListener"
      class="org.springframework.webflow.persistence.JpaFlowExecutionListener">
    <constructor-arg ref="entityManagerFactory" />
    <constructor-arg ref="transactionManager" />
</bean>

<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="jpaFlowExecutionListener" />
    </webflow:flow-execution-listeners>
</webflow:flow-executor>
```

The flow XML can still use:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <persistence-context />

    <view-state id="editBooking" view="booking/edit">
        <transition on="confirm" to="confirmed" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="confirmed" commit="true" />
    <end-state id="cancelled" />
</flow>
```

In the JPA case, the listener manages `EntityManager` in flow scope and exposes the special `persistenceContext` variable. Services/DAOs using JPA via Spring-managed data access can participate in that persistence context per the integration mechanism.

**Do not mix the Hibernate listener and the JPA listener on the same flow "just in case".** Choose one persistence API and one listener matching the factory and transaction manager your application uses.

### 10.2. Quick selection table

| Application stack | Persistence factory | Transaction manager | Web Flow listener |
| --- | --- | --- | --- |
| Spring 6 + native Hibernate 5.5/5.6 | `LocalSessionFactoryBean` | `HibernateTransactionManager` | `HibernateFlowExecutionListener` |
| Spring 6 + Hibernate 6 via JPA | `LocalContainerEntityManagerFactoryBean` | `JpaTransactionManager` | `JpaFlowExecutionListener` |
| Another JPA provider | `EntityManagerFactory` | `JpaTransactionManager` or matching manager | `JpaFlowExecutionListener` |
| JTA/container-managed transactions | Factory configured for JTA | `JtaTransactionManager` | Choose listener matching actual native Hibernate or JPA API |

If your application uses Spring Framework 7 or a newer Hibernate version, check the Spring ORM guide for that exact branch. Packages and native Hibernate baselines can change across major versions; do not copy Spring 6 class names blindly.

## 11. When should you avoid FMPC?

FMPC is useful, but it is not the default for every flow.

Avoid or carefully reconsider it when:

- Flows can last for hours or days.
- Users frequently abandon, close browsers, or switch devices.
- The application must persist execution state to external stores or replicate across multiple nodes.
- The Session holds many large entities/collections.
- Multiple flows edit the same entity with high conflict rates.
- Business rules require saving each step as a durable draft.

A Hibernate Session should not be treated as an arbitrarily serializable DTO for long-term storage. If workflows must be resumed after session timeouts or deployments, persist **draft data** in the database, carry the draft ID in the flow, and start a fresh execution when the user returns. Test repository serialization capabilities if you plan to store flow state containing a persistence context.

For long flows, service-layer persistence is usually safer: each request reads/writes in a short transaction, while the flow carries DTOs and business IDs.

## 12. Common integration errors

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `getCurrentSession()` reports no Session | Listener not registered or flow lacks `<persistence-context />` | Inspect flow executor, listener, and flow definition |
| Session already bound to thread | Combining FMPC with Open Session in View or another binding listener/filter | Check OSIV, filters, and listener list; avoid duplicate binding |
| Flow cancelled, yet data still saved | Service committed in its own transaction before flow ended | Search for read-write `@Transactional` or early DAO commits |
| Confirmed, yet data not committed | End-state missing `commit="true"` or listener did not run | Check end-state and executor listeners |
| `LazyInitializationException` | Lazy association accessed outside bound Session scope | Fetch needed data in service/DAO at the right time or use DTOs |
| Optimistic locking exception | Entity updated by someone else while flow was open | Use `@Version`, handle conflicts, and reload data |
| Incompatible Hibernate methods/classes | Spring ORM and Hibernate ORM not on a supported matching baseline | Check versions and pick native Hibernate or JPA |
| Error saving flow state to external store | Persistence context/session cannot be serialized by the repository | Do not persist Sessions arbitrarily; use service-layer persistence/drafts |
| Subflow commits too early | Child failed to reuse parent's FMPC or config lacks persistence context | Verify persistence-context declarations in parent and child |
| Long-held connections/transactions | Application holds transaction open across user wait time | Verify transaction boundaries; never span HTTP requests |

### 12.1. Debugging order

1. Identify exact versions of Spring Web Flow, Spring Framework, and Hibernate ORM running.
2. Confirm whether the app uses native `SessionFactory` or JPA `EntityManagerFactory`.
3. Verify the right listener is attached to the right `flowExecutor`.
4. Verify the flow has `<persistence-context />`.
5. Verify requests resume through the same flow execution and the listener binds the Session.
6. Verify the end-state has `commit="true"` when commit is expected.
7. Look for read-write transactions that may commit before the end-state.
8. Check optimistic locking, constraints, and database errors at commit time.

## 13. Integration testing Hibernate with flows

Do not test only that the final page returns HTTP 200. Verify database state matches the flow's outcome.

| Test case | Action | Expected result |
| --- | --- | --- |
| Flow launch | Launch flow with persistence context | Listener creates Session/EntityManager for the flow |
| Flow pause | Stop at view-state waiting for user | Persistence context unbound from thread |
| Flow resume | Send next event with active execution | Listener rebinds context for the request |
| Commit | Reach `commit="true"` end-state | Changes written inside transaction |
| Cancel | Reach non-commit end-state | Uncommitted FMPC edits not written |
| Validation error | Submit invalid form | Does not advance to commit state |
| Optimistic conflict | Update entity from another transaction before flow commits | Conflict detected, no silent overwrite |
| Subflow | Parent invokes child with persistence context | Child uses parent's context; parent decides commit |
| Session timeout | HTTP session expires before commit | Do not assume intermediate data was saved |
| Hibernate 6/JPA | Run with `JpaFlowExecutionListener` | EntityManager and JpaTransactionManager coordinate properly |
| Native Hibernate | Run with compatible 5.5/5.6 stack | Hibernate listener and HibernateTransactionManager share SessionFactory |

### 13.1. Testing commit and cancel against a real database

An integration test scenario:

1. Create a booking with `guestCount = 2`.
2. Launch the flow and update the form to `guestCount = 3`.
3. Send Confirm; once the flow ends, open a fresh transaction and re-read the booking.
4. Verify `guestCount = 3`.
5. Create a second booking, launch the flow, and edit to `guestCount = 4`.
6. Send Cancel; open a fresh transaction and re-read.
7. Verify the value is still `2`.

Tests must use an appropriate database/test transaction and re-read from a fresh persistence context. Reading from the same Session managing the entity may reflect in-memory values without proving the database committed.

### 13.2. Testing concurrency

Launch flow A and load booking version 1. Use an independent transaction to update the booking to version 2. Then confirm flow A. Expect the commit to detect an optimistic locking conflict.

This test verifies the system detects conflicts when a flow spans multiple requests. If business rules allow overwriting, define explicit merge rules instead of dropping version checks.

## 14. Hands-on exercises

### Exercise 1 — Choosing a listener

An application runs Spring Framework 6 and Hibernate ORM 5.6 using a native `SessionFactory`. Which listener should you choose?

**Hint:** use `HibernateFlowExecutionListener`, paired with compatible `LocalSessionFactoryBean` and `HibernateTransactionManager`.

### Exercise 2 — Upgrading Hibernate

An application upgrades from Hibernate 5.6 to Hibernate 6 while keeping Spring Framework 6's native `LocalSessionFactoryBean`.

**Question:** should you keep the configuration unchanged without checking?

**Answer:** no. Spring Framework 6 supports native `LocalSessionFactoryBean` with Hibernate 5.5/5.6; Hibernate 6 is officially supported via JPA. Switch to `LocalContainerEntityManagerFactoryBean`, `JpaTransactionManager`, and `JpaFlowExecutionListener` when adopting JPA integration.

### Exercise 3 — Cancel still writes data

A user edits an entity and clicks Cancel, yet the data still appears in the database.

**Hint:** check whether a service called mid-flow has a read-write `@Transactional` that commits independently. FMPC controls committing only the listener-managed persistence context; it does not undo a separate already-committed transaction.

### Exercise 4 — Subflow commit

A parent flow calls a subflow to enter an address. The subflow has an end-state with `commit="true"`; afterward, the parent still has a review step and can cancel.

**Answer:** when the child reuses the parent's persistence context and also declares `<persistence-context />`, the final commit decision is deferred to the parent. Verify the context-sharing configuration and commit only at the root flow's final end-state.

### Exercise 5 — Choosing a model for a long-running workflow

An approval record may be reopened after several days, requires draft saving, and allows switching devices.

**Hint:** prefer service-layer persistence and draft records in the database. Keep only the draft ID/DTO in the flow; each operation calls a service with a short transaction. Do not depend on a Hibernate Session held in flow scope for days.

## 15. Key takeaways

- Spring Web Flow integrates Hibernate via **Flow Managed Persistence Context** or via service-layer-managed persistence.
- For FMPC, add `<persistence-context />`, register the matching listener on `flowExecutor`, and mark the committing end-state with `commit="true"`.
- `HibernateFlowExecutionListener` creates the Session when the flow starts, binds it during request processing, unbinds it on pause, and commits/closes on flow exit per outcome.
- Never keep database transactions open while waiting for the user; avoid early read-write service commits that defeat the Cancel branch.
- With Spring Framework 6, native `LocalSessionFactoryBean` supports Hibernate ORM 5.5/5.6; Hibernate ORM 6 should be integrated via JPA with `JpaFlowExecutionListener`.
- FMPC can be shared across subflows when both parent and child declare persistence context; the parent retains the final commit decision.
- Use optimistic locking to detect conflicts when multiple users edit the same entity.
- For long flows, session timeouts, multi-node deployments, or durable drafts, **service-layer persistence and DTOs/IDs** are generally easier to operate.

## References

- [Spring Web Flow 3.0 Reference Guide — Flow Managed Persistence](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/index.html#flow-managed-persistence)
- [Spring Web Flow 3.0.1 API — HibernateFlowExecutionListener](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/persistence/HibernateFlowExecutionListener.html)
- [Spring Web Flow 3.0.1 API — JpaFlowExecutionListener](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/persistence/JpaFlowExecutionListener.html)
- [Spring Framework 6.2 API — LocalSessionFactoryBean](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/orm/hibernate5/LocalSessionFactoryBean.html)
- [Spring Framework Reference — Hibernate Integration](https://docs.spring.io/spring-framework/reference/data-access/orm/hibernate.html)
- [Spring Web Flow 2.5 Reference Guide — Flow Managed Persistence](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/flow-managed-persistence.html)
