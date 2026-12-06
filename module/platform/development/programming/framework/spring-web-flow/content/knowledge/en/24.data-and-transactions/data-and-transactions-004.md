# Declaring persistence-context for a Flow in Spring Web Flow

In **Spring Web Flow** (`SPRING_WEB_FLOW`), users often step through multiple screens before confirming data changes: selecting a booking, entering guest information, reviewing, and then clicking **Confirm**. Each screen may correspond to a separate HTTP request. If the application uses JPA/Hibernate, you must decide when objects are loaded from the database, where temporary edits are held, and when data is officially persisted.

The **Data and Transactions** chapter introduces the *flow-managed persistence* mechanism: declaring **`<persistence-context/>`** in a flow definition so Spring Web Flow manages a persistence context across the lifecycle of a flow execution. Combined with a JPA/Hibernate listener and an `end-state` marked to commit, this model lets you edit entities across multiple steps and persist results only at an accepted terminal state.

This lesson focuses on declaring and operating that mechanism, avoiding premature database writes, session expiration limitations, and testing multi-step workflow behavior. Examples use Spring Web Flow XML syntax; artifact names and JPA versions must be chosen according to your application's Spring Web Flow/Spring Framework release line.

## 1. What is a persistence context and how does it differ from a transaction?

In JPA, a **persistence context** is the set of entities currently managed by an `EntityManager`. It tracks the identity and state of loaded entities. A managed entity can have its properties modified; when the persistence context is flushed inside an appropriate transaction, those changes can be synchronized to the database.

A **transaction** is the commit/rollback scope of data operations. A persistence context can outlive a single transaction, but that does not mean a database transaction is held open the entire time a user reads and fills out a form.

| Concept | Scope | In the booking journey |
| --- | --- | --- |
| `Flow execution` | A single run of a flow, including states, events, and scopes | User is editing a booking |
| `flowScope` | Data persisting across states within the execution | Referenced booking entity |
| `PersistenceContext` / `EntityManager` | Tracks entities and changes within a unit of work | Loaded and temporarily updated `Booking` entity |
| `Database transaction` | Commit/rollback boundary at the database layer | Persists confirmed edits |
| `FlowExecutionRepository` | Mechanism to store/restore flow executions between requests | Allows resuming the flow by execution key |

In **flow-managed persistence**, the persistence context is tied to the flow; when the user pauses at a `view-state`, the listener unbinds the context from the current thread and rebinds it when the execution resumes. This model does not keep a database transaction open across multiple HTTP requests.

## 2. When should you use a flow-scoped persistence context?

This pattern is suitable under the following conditions:

- The user needs to **view and edit the same entity** across multiple states.
- The application wants to retain intermediate edits prior to final confirmation.
- The entity and its associations need to be manipulated within a consistent persistence context.
- The workflow has clear **Confirm** and **Cancel** outcomes.
- The data access layer and session/repository infrastructure are compatible with Web Flow's listener mechanism.

Example: a `booking` flow has states `editBooking → reviewBooking → bookingConfirmed`, along with a `bookingCancelled` branch. The user edits `guestName` on the first screen, reviews it, and decides whether to confirm or cancel.

```mermaid
flowchart LR
    A["Start booking flow"] --> B["Create persistence context"]
    B --> C["Load managed Booking"]
    C --> D["editBooking: edit guestName"]
    D -->|review| E["reviewBooking"]
    E -->|back| D
    E -->|confirm| F["bookingConfirmed (commit=true)"]
    E -->|cancel| G["bookingCancelled (no commit)"]
    F --> H["Flush/commit and close context"]
    G --> I["End and close context"]
```

This is the **flow-managed persistence context** (*FMPC*) model. If the application simply collects a DTO from a form and calls a single `@Transactional` service on confirmation, the **service-layer transaction** model may be simpler. You do not need to declare a flow-scoped persistence context for every small CRUD flow or read-only flow.

## 3. Minimal configuration: three pieces that go together

For a flow to use JPA under this model, you must clearly connect the **flow definition**, the **executor/listener configuration**, and the **commit destination**.

| Configuration piece | Where it is declared | Responsibility |
| --- | --- | --- |
| `<persistence-context/>` | Inside the flow XML | Marks the flow as requiring a flow-scoped context |
| `JpaFlowExecutionListener` | Spring configuration for `FlowExecutor` | Creates, binds/unbinds, commits, and closes the `EntityManager` on execution events |
| `<end-state ... commit="true"/>` | An end-state in the flow | Indicates the terminal state intended to persist changes |

**Simply placing `<persistence-context/>` in the flow is not the whole configuration.** Without the corresponding listener, you cannot assume an `EntityManager` will be allocated and committed as intended. Likewise, if the listener is registered but the flow does not declare `<persistence-context/>`, do not assume the listener manages every flow.

### 3.1. Marking the flow with persistence-context

Example header of `booking-flow.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="editBooking">

    <persistence-context />

    <!-- input, on-start, states, and end-states below -->
</flow>
```

The `<persistence-context/>` element belongs to the **Spring Web Flow namespace** (`http://www.springframework.org/schema/webflow`). It is neither the Java `@PersistenceContext` annotation nor a bean named `persistenceContext` that you create yourself.

Depending on the library version, the standard XSD path may differ. Use the schema recommended by the reference documentation of your deployed release and let Spring resolve schemas through its standard mechanism.

### 3.2. Registering JpaFlowExecutionListener with FlowExecutor

A common Spring XML configuration for JPA:

```xml
<!-- Place in a Spring XML file declaring the webflow namespace. -->
<webflow:flow-registry id="flowRegistry">
    <webflow:flow-location
        path="/WEB-INF/flows/booking/booking-flow.xml"
        id="booking" />
</webflow:flow-registry>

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

This example assumes the application already defines two beans:

- `entityManagerFactory`: a Spring-configured JPA `EntityManagerFactory` aware of the persistence unit and entity mappings.
- `transactionManager`: a transaction manager **compatible with that factory**, typically `JpaTransactionManager` in a standard JPA setup.

By itself, the XML snippet above **does not create a database, configure a datasource, register full JPA**, or completely configure Spring MVC/`FlowHandlerAdapter`. It is the piece added to a Web Flow application that already has those foundations configured.

If the project uses Java/Boot configuration instead of XML, you still must register the proper listener on the executor via the Web Flow configuration API appropriate for your version. Do not mechanically guess a Java translation of the XML above.

### 3.3. Choosing which end-state actually commits

In the flow:

```xml
<end-state id="bookingConfirmed" commit="true" />
<end-state id="bookingCancelled" />
```

`commit="true"` signals the listener to commit when the flow ends at `bookingConfirmed`. The `bookingCancelled` branch is not marked to commit, so under standard FMPC behavior, temporary edits in the context are not committed by the listener along that branch.

**Critical condition:** no intermediate processing has proactively flushed/committed changes to the database outside the expected mechanism. If a service runs an early write transaction, cancelling the flow later **cannot automatically undo** data already committed earlier.

## 4. Illustrative flow XML: editing a booking across two screens

The example below combines the persistence context declaration, launch input, entity loading, and commit/cancel branches:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="editBooking">

    <persistence-context />

    <input name="bookingId" type="long" required="true" />

    <on-start>
        <evaluate expression="bookingService.findEditableBooking(bookingId)"
                  result="flowScope.booking" />
    </on-start>

    <view-state id="editBooking"
                view="booking/edit"
                model="booking">
        <binder>
            <binding property="guestName" required="true" />
        </binder>
        <transition on="review" to="reviewBooking" />
        <transition on="cancel"
                    to="bookingCancelled"
                    bind="false" />
    </view-state>

    <view-state id="reviewBooking" view="booking/review">
        <transition on="back" to="editBooking" />
        <transition on="confirm" to="bookingConfirmed" />
        <transition on="cancel" to="bookingCancelled" />
    </view-state>

    <end-state id="bookingConfirmed" commit="true" />
    <end-state id="bookingCancelled" />
</flow>
```

How to read each part:

1. When the flow starts, `<persistence-context/>` tells the listener to manage a persistence context for this flow.
2. `bookingId` is a declared input; the application must pass it into the appropriate flow input map when starting execution.
3. `bookingService.findEditableBooking(bookingId)` must fetch the entity **inside the listener-managed context** and verify the current user's edit permission.
4. The result is placed in `flowScope.booking`, which serves as the model for `editBooking`.
5. `<binder>` lets the form edit only `guestName`. Sensitive fields like `price`, `ownerId`, or `paid` are not bound from the client.
6. When the user clicks `review`, data is validated and `reviewBooking` displays the state currently held in the execution.
7. Clicking `confirm` terminates at an end-state with `commit="true"`. Clicking `cancel` goes to a non-committing end-state.

At `editBooking`, setting `guestName` on the entity updates state **in the persistence context's memory**. It does not confirm a transaction by itself. Database write behavior depends on flushes/transactions and the listener; test to ensure no premature flushes occur.

This is an example of *how to structure a flow*, not a standalone runnable app. You still need the `Booking` entity, `bookingService` bean, persistence provider, validation, corresponding JSP/Thymeleaf/JSF views, and appropriate security.

## 5. When is an entity managed and why does it matter?

In JPA, an object can be in one of the common states:

| State | Meaning | Impact in the flow |
| --- | --- | --- |
| **New/transient** | Not attached to a context | Not automatically inserted into the DB |
| **Managed** | `EntityManager` tracks the entity | Property changes can be flushed to the DB on transaction commit |
| **Detached** | Entity no longer belongs to the active context | Modifying properties will not sync unless merged/reloaded |
| **Removed** | Entity marked for deletion in the context | Can be deleted on flush/commit within a transaction |

If `bookingService.findEditableBooking` uses a different `EntityManager`, returns a DTO, or explicitly detaches the entity, `flowScope.booking` is not automatically managed by the flow context. `<persistence-context/>` only provides infrastructure; how the service obtains the object determines whether edits are tracked.

The Spring Web Flow documentation explains that Spring-managed data access objects can participate in the context bound to the current thread by the listener. Therefore, configure them with the same `EntityManagerFactory` and a compatible transaction mechanism, and **verify with read and write tests** rather than relying on bean names.

You can check in an appropriate service method using `EntityManager.contains(entity)` (while inside the right request and bound context). Returning `true` confirms the entity is managed; `false` warns you to inspect loading, detaching, or merging.

## 6. Why not open a write transaction at every step?

FMPC aims to hold **unconfirmed edits** across screens without forcing the database to hold locks or long transactions between requests.

```mermaid
sequenceDiagram
    participant U as User
    participant W as Web Flow
    participant L as JpaFlowExecutionListener
    participant D as Database

    U->>W: Start booking
    W->>L: Flow starts
    L-->>W: Create flow-scoped EntityManager
    W->>D: Load Booking (via appropriate data access)
    D-->>W: Current Booking
    U->>W: Edit guestName and click Review
    W->>L: Flow pauses
    Note over L,D: Do not keep write transaction open across wait time
    U->>W: Click Confirm
    W->>L: End at commit end-state
    L->>D: Flush/commit inside transaction
    D-->>L: Success or DB/optimistic lock error
    L-->>U: Result
```

If a service has a **read-write** `@Transactional` and flushes while the flow is still at `reviewBooking`, the database may receive changes prematurely. When the user selects Cancel, Web Flow's non-committing branch cannot undo a transaction already committed outside the flow.

Safe practices for this model:

- Perform intermediate data-retrieval operations without write transactions or in **read-only** transactions compatible with FMPC.
- Persist confirmed data only at the commit end-state, or according to an explicitly designed separate business contract.
- Avoid calling `saveAndFlush()`, `flush()`, or separate write services while stepping through input/review screens, unless that data is designed to exist independently of flow completion.
- If there are non-JPA side effects such as sending emails, calling payment gateways, or publishing to message queues, `commit="true"` **does not automatically roll back** those actions.

If a business process needs multiple independent commits or involves complex external effects, consider implementing it via service-layer transactions, an outbox, or compensating steps, rather than treating the flow persistence context as a global transaction.

## 7. Using the `persistenceContext` variable within the right scope

When FMPC is active, Web Flow provides a persistence context scoped to the execution. The Spring Web Flow documentation uses the special variable name `persistenceContext` to access the context in flow expressions. Some API descriptions also mention an `entityManager` variable; verify the available variable name against your Web Flow release and listener implementation.

Illustrative expression accessing the context (use only after confirming the version's API):

```xml
<evaluate expression="persistenceContext.contains(flowScope.booking)"
          result="flowScope.bookingIsManaged" />
```

In JPA, `contains(...)` returns a `boolean` indicating whether the entity is in the current persistence context. However, to keep flows easy to test and reduce coupling to infrastructure details, most business logic should go through a **Spring-managed service/DAO** with a clear contract.

Never expose `EntityManager` directly to the UI or manually serialize it to send to the browser. Likewise, never let the client choose or alter the persistence context via a request parameter.

### Comparing `@PersistenceContext` and `<persistence-context/>`

The two share a similar name but belong to different layers:

| Symbol | Where used | Purpose |
| --- | --- | --- |
| `@PersistenceContext` | On a field or method injection point of a JPA bean | Requests injection of an EntityManager/proxy per JPA/Spring rules |
| `<persistence-context/>` | In flow definition XML | Marks the flow for listener-managed context allocation across execution lifecycle |
| `commit="true"` | Web Flow end-state | Indicates a flow exit intending to commit the context |

In older JPA applications, the annotation is usually `javax.persistence.PersistenceContext`; in Jakarta Persistence systems, it is `jakarta.persistence.PersistenceContext`. Use the exact package matching your Spring/JPA version. The XML element name `<persistence-context/>` does not become `<jakarta-persistence-context/>`.

## 8. Do subflows share the persistence context?

Suppose the booking flow invokes an `addGuest` subflow to add another guest to the booking. If the parent flow manages a persistence context, Web Flow supports **passing the active context into the subflow** provided the subflow also declares `<persistence-context/>`.

```xml
<!-- Inside addGuest-flow.xml -->
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <persistence-context />

    <!-- Inputs and states of addGuest go here. -->
</flow>
```

The snippet above only shows the subflow header. When the parent's context is shared, **the final commit decision belongs to the parent flow**; a subflow end-state's commit flag must not force an early commit of the parent's edits. This allows the user to add guests in the subflow and return to confirm the entire booking in the parent flow.

Clearly inspect subflow inputs/outputs, which entities are managed, and whether any service runs its own write transaction. Do not create a new EntityManager for the subflow and assume it shares the parent's managed entities.

## 9. Sessions, repositories, and abandonment risks

A flow-scoped persistence context is maintained for the lifetime of the flow execution. If the application stores executions in the HTTP session, closing the browser or letting the session expire before commit can leave in-memory changes unrecoverable.

| Scenario | What to expect |
| --- | --- |
| Clicking Cancel normally | Exits without committing; intermediate changes are not written by the listener |
| Session timeout | Execution/context may be lost; need UX to restart or recover a draft |
| Refresh or Back | May resume an old snapshot/URL depending on repository and history config |
| Two independent tabs | Verify each execution has isolated state and avoids overlapping updates |
| Multi-node deployment | Need session affinity/replication compatible with execution storage and persistence context |
| Restart/deploy new version | Live execution data or serialized sessions may become incompatible; do not promise auto-recovery |

**FMPC does not replace durable long-term draft saving.** If users need to save and return days later, design a dedicated draft table or durable storage mechanism with explicit transactions, access control, and versioning.

Rely on Web Flow's state/session persistence only after verifying storage, recovery, and serialization of real objects with your JPA provider, repository, and deployment environment.

## 10. Update conflicts and optimistic locking

A persistence context spanning multiple steps can hold an entity while another user updates the same record. By the time the flow finishes, the version in the database may differ from the version the user originally loaded.

In JPA, a common way to detect conflicts is **optimistic locking** via a `@Version` field:

```java
// Import @Version from javax.persistence or jakarta.persistence
// matching your application's JPA line.
@Version
private Long version;
```

This snippet is an excerpt inside a JPA entity, not a standalone class. Real mappings and provider tests are required.

Scenario:

1. User A loads Booking version `5` and starts editing in the flow.
2. User B updates the same Booking and commits version `6`.
3. A clicks Confirm. On flush/commit, the provider detects the version mismatch and reports an optimistic locking failure.
4. The application must report the conflict and offer a way to reload or compare changes; never silently overwrite newer data without an explicit decision.

Do not assume an exception from commit automatically produces an `error` outcome transitioning to another flow state. Define how the listener/exception handler responds and design safe UX when an error occurs **at completion time**.

## 11. Security and data verification before commit

Using a persistence context across more than one request does not lessen authentication and authorization requirements. A request can tamper with `bookingId`, inject extra fields, or attempt to use another user's execution key.

In the booking example, the application should:

1. Authenticate the user and **verify edit permission on the Booking** when starting the flow; re-verify critical permissions on confirmation, because permissions can change while the user fills out the form.
2. Declare `<binder>` to allow only editable properties; never bind `ownerId`, `paid`, `totalPrice`, or `version` from the client.
3. Validate input at the entry state and **verify business invariants** prior to final commit, such as capacity, booking status, price, and access rights.
4. Protect state-changing requests with CSRF tokens / matching Spring Security mechanisms. An execution key identifies a flow execution; it is not an authorization proof token.
5. Ensure business work is idempotent or deduplicated on the backend, especially when flow completion creates orders, invokes payments, or sends emails.

In particular, if a flow binds directly to a managed entity as the form model, declaring a binder allowlist is critical. In larger projects, using a **separate form DTO** and applying allowed fields to the entity in a service further reduces mass-assignment risks and clarifies business boundaries.

## 12. Common configuration errors

| Symptom | Where to check | Resolution |
| --- | --- | --- |
| `<persistence-context/>` rejected by XML | Web Flow namespace/XSD/version | Verify the flow schema of the exact release |
| Data not committed after Confirm | End-state lacks `commit="true"` or entity is not managed | Inspect transition target, listener, transaction manager, and active context |
| Cancelled flow still modifies DB | Write transaction/flush occurred before reaching end-state | Audit `@Transactional` services, `flush()`, `saveAndFlush()`, or other side effects |
| `BeanCreationException` starting executor | Missing listener, factory, or transaction manager | Trace `Caused by`, bean names, and required dependencies |
| `LazyInitializationException` | Entity/context no longer bound or accessed outside flow request | Inspect load point, thread-bound context, scope, and view rendering |
| `OptimisticLockException` on confirm | Same record was modified concurrently | Implement conflict handling and check `@Version` |
| Resuming old flow fails after timeout | Session or execution repository lost the context | Provide restart UX or recovery from saved drafts |
| Back/Refresh causes duplicate writes | Write operation invoked before commit end-state | Move commit to confirmation step and add idempotency protection |
| Subflow has a different context from parent | Missing `<persistence-context/>` in subflow or incompatible config | Verify context propagation and subflow lifecycle |

To diagnose, enable environment-appropriate loggers when needed, for example in a Spring Boot app:

```properties
logging.level.org.springframework.webflow=DEBUG
logging.level.org.springframework.webflow.persistence=DEBUG
logging.level.org.springframework.orm.jpa=DEBUG
```

Actual logger names and messages vary by version. Follow the `Caused by` chain and trace flow ID/state/event, commit timing, JPA/transaction manager exceptions, and necessary SQL logs. Avoid logging URLs containing execution keys, PII, or full entities into shared logs.

## 13. Testing the journey to verify configuration

Simply seeing the `JpaFlowExecutionListener` bean created does not prove the mechanism works properly. At a minimum, include these scenarios:

| Scenario | Steps | What must be proven |
| --- | --- | --- |
| Valid confirm | Open booking → edit guestName → Review → Confirm | DB reflects changes only after finishing at the commit end-state |
| Cancel | Open booking → edit → Cancel | DB keeps pre-flow value if no intermediate write transaction ran |
| Go back | Edit → Review → Back → edit again → Confirm | Final data is accurate, no premature intermediate commits |
| Invalid binding | Submit missing/invalid input or fields outside allowlist | Sensitive entity fields unchanged; validation blocks confirmation |
| Transaction failure | Deliberately simulate DB/transaction error at commit | No false success reported; error handled and logged properly |
| Concurrent update | Two executions edit the same `@Version` Booking | Conflict detected and handled per policy |
| Session timeout | Start flow and wait for session expiration | Does not silently write data; provides restart path |
| Subflow | Parent transitions to addGuest and back | Context shared properly; final commit decided by parent |
| Multi-node | Open/edit/confirm with requests hitting different nodes | Execution/context recovery matches design or fails over cleanly |

A useful integration test checks the database value **before** clicking Confirm, then checks **after** completion. For Cancel, re-read using a fresh `EntityManager`/transaction to avoid mistaking a value cached in the tested context for committed data.

Also verify transitions lead to the intended `end-state`: `commit="true"` has no effect if the user actually follows a different exit branch.

## 14. When to choose service-layer persistence over flow-managed persistence?

Both approaches are valid when properly designed:

| Criterion | Flow-managed persistence | Service-layer persistence |
| --- | --- | --- |
| Entity lifecycle | Context can follow the entire flow execution | Entities typically loaded/detached or mapped to DTOs per transaction |
| Write timing | Listener commits when reaching a commit end-state | `@Transactional` service writes at the chosen business step |
| Coupling to Web Flow | Higher; requires matching listener and repository | Lower; easy to share with REST/API/batch |
| Multi-step forms | Convenient when modifying managed entities across states | Collect DTOs then apply changes at the end |
| Long sessions / multi-node | Must test context lifecycle, recovery, and serialization | Can persist drafts and reload entities in short transactions |
| Pitfalls to avoid | Intermediate flushes, heavy entities, holding context too long | Misused detached entities/merge, stale data, and version control gaps |

Choose based on business needs and current architecture. A payment or checkout workflow spanning hours may fit **durably persisted drafts** plus a short service transaction on Confirm better. An app editing an entity across a few steps in a short session can leverage FMPC if the provider and repository are verified.

Do not mix the two models haphazardly—for instance, holding a managed entity in the flow while calling separate write transactions on every screen—as commit boundaries will no longer be consistent.

## 15. Hands-on exercise: identify why Cancel still updates the DB

A flow has the following configuration:

```xml
<persistence-context />

<view-state id="editBooking" model="booking">
    <transition on="next" to="reviewBooking">
        <evaluate expression="bookingService.saveAndFlush(booking)" />
    </transition>
    <transition on="cancel" to="bookingCancelled"
                bind="false" />
</view-state>

<view-state id="reviewBooking">
    <transition on="confirm" to="bookingConfirmed" />
    <transition on="cancel" to="bookingCancelled" />
</view-state>

<end-state id="bookingConfirmed" commit="true" />
<end-state id="bookingCancelled" />
```

Assume `bookingService.saveAndFlush(booking)` runs in an independent write transaction. A user edits the guest name, clicks Next, and then clicks Cancel. Upon inspecting the database, the guest name has changed.

**Questions:**

1. Does `<persistence-context/>` guarantee there are no intermediate transactions?
2. Why can `bookingCancelled` not undo the written change?
3. How should the design be fixed so data commits only upon reaching `bookingConfirmed`?
4. What test proves the fix addressed the root cause?
5. When two people edit the same Booking concurrently, what mechanism must be added?

**Solution hints:**

- `<persistence-context/>` sets up listener-managed flow context, but **does not prevent** other services from opening write transactions.
- `saveAndFlush` already synchronized and committed changes in an independent transaction. Cancelling the flow afterward is not a rollback command for an already-completed transaction.
- If choosing FMPC, remove the intermediate write action, modify only the managed entity inside the context, perform full validation/authorization, and let the `bookingConfirmed` end-state with `commit="true"` perform the final write. Ensure services/DAOs participate in the right context and do not flush early.
- Inspect the database from a fresh transaction at all three points: before the flow, after Next but before Confirm, and after Confirm/Cancel. Cancel must keep the original data; Confirm writes the expected value.
- Use optimistic locking (`@Version`) and design conflict-handling responses.

**Key takeaway:** In Spring Web Flow, declaring a persistence context for a flow requires combining **`<persistence-context/>` in the flow definition**, **the FlowExecutor's JPA/Hibernate listener**, and **an end-state with `commit="true"`**. A flow-scoped persistence context helps track entities across steps; transaction boundaries, access control, validation, sessions, and concurrency errors still require dedicated design and testing.

## Official references

- [Spring Web Flow 2.5.x — Flow Managed Persistence](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/flow-managed-persistence.html)
- [Spring Web Flow 3.0.0 — Flow Managed Persistence](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/index.html)
- [JpaFlowExecutionListener API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/persistence/JpaFlowExecutionListener.html)

When applying to a project, consult the documentation for your **exact version line**. In particular, Spring Web Flow 2.x and 3.x pair with different Spring/JPA generations; provider setup, `javax.persistence` vs. `jakarta.persistence` packages, and session recovery behavior must be verified against your chosen dependencies.
