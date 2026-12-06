# Flow-Managed Persistence and Persistence Context Lifetime

## 1. Why does a multi-step flow need a dedicated persistence strategy?

In **Spring Web Flow**, a user can edit order details through a journey of multiple `view-state`s: entering an address, reviewing, confirming, or cancelling. Each button click sends a separate HTTP request; between two requests, the flow pauses to wait for the user. Web Flow's states, events, and transitions preserve navigation progress, but the application must also decide **at what point JPA data is managed and written to the database**.

Suppose a user edits the shipping address in step 1 and then clicks **Cancel** in step 3. If the service layer already wrote the update in step 1, the Cancel button cannot automatically reverse that write. For workflows requiring that **changes are saved only when the user confirms the final step**, Spring Web Flow provides the **flow-managed persistence** pattern (FMPC, *Flow Managed Persistence Context*).

This pattern opens a JPA `EntityManager`/persistence context when the flow starts, keeps the context across subsequent requests in the same execution, and **commits and closes it at the end of the flow** depending on the outcome. It fits certain multi-step editing journeys; not every application needs to use it. The alternative is letting services manage transactions and exchanging intermediate data via DTOs separate from entities.

This lesson in the **Data and Transactions** chapter focuses on the actual lifetime of the persistence context, how to configure the listener, transaction boundaries, cancel/subflow handling, as well as session, concurrency, and testing risks. These principles must be applied alongside Spring Web Flow form binding, validation, Spring MVC, and error handling.

## 2. Distinguishing persistence context, transaction, flow execution, and HTTP session

A **persistence context** in JPA is the set of entities currently managed by an `EntityManager`. It maintains entity identity (identity map), tracks changes, and can synchronize changes to the database on flush. A persistence context is not synonymous with an SQL transaction.

| Concept | Function | Lifetime in flow-managed persistence |
| --- | --- | --- |
| **Flow definition** | Blueprint of states, events, transitions, subflows | Reused across many users by the registry |
| **Flow execution** | A single user run through a flow | From launch until an end-state or until the execution is lost/cancelled |
| **JPA persistence context** | Set of managed entities tracked via `EntityManager` | From when the flow initializes the context until it finishes/closes; bound to each request's thread |
| **Database transaction** | Atomic commit/rollback boundary in the database | Usually occurs only within transactional calls; the final write transaction runs at the commit end-state |
| **HTTP request/thread** | A single MVC/Web Flow processing pass | A few milliseconds/seconds, ending before the user moves to the next step |
| **HTTP session** | Where Web Flow may store conversations/executions between requests | Can outlive a single request, but has its own timeout and storage policy |
| **`EntityManagerFactory`** | Factory creating `EntityManager` instances; can be a shared bean | Typically lives for the lifetime of the Spring application context |

A dangerous misconception is assuming "the persistence context lives across three pages, so the database transaction also stays open across three pages." **False.** Flow-managed persistence retains a *context per conversation*, whereas database transactions and connections must terminate at execution boundaries; never keep an SQL transaction open for minutes waiting on the user.

```mermaid
sequenceDiagram
    participant C as Client
    participant W as Spring Web Flow
    participant L as JpaFlowExecutionListener
    participant J as Persistence context
    participant DB as Database
    C->>W: GET /editOrder (launch)
    W->>L: Flow starts
    L->>J: Create EntityManager / bind to flowScope
    W->>DB: Read entity via JPA
    W-->>C: Render edit step, pause
    L->>J: Unbind from thread
    Note over C,J: User thinks: no SQL transaction kept open
    C->>W: POST review event
    L->>J: Rebind to current thread
    W->>J: Bind / edit managed entity
    W-->>C: Render review step, pause
    L->>J: Unbind from thread
    C->>W: POST confirm event
    L->>J: Bind context to process request
    W->>L: Reach end-state commit=true
    L->>DB: Write transaction + flush + commit
    L->>J: Unbind and close
    W-->>C: Complete
```

The diagram shows the **typical intent and lifecycle**; exact read details, flush timing, and specific transactions still depend on your provider, transaction manager, repositories, and services. If code explicitly opens a read-write transaction or calls `flush()` early, changes **can be written before the final step**.

## 3. Three required components of flow-managed persistence

For Web Flow to actually manage a context per flow, all three must be wired together:

1. Mark the flow definition with the `<persistence-context/>` element.
2. Register `JpaFlowExecutionListener` (when using JPA) on `FlowExecutor` with the corresponding `EntityManagerFactory` and `PlatformTransactionManager`.
3. Set `commit="true"` on the **successful confirmation end-state**. Cancel/back end-states do not carry the commit flag.

If one link is missing, behavior ceases to match expectations:

| Missing or misconfigured | Consequence |
| --- | --- |
| Missing `<persistence-context/>` | The flow does not declare the need for a flow-managed context |
| `JpaFlowExecutionListener` not attached to executor | No listener executes the create/bind/commit/close lifecycle |
| Listener uses wrong `EntityManagerFactory` or transaction manager | DAOs may access a different context, fail to commit, or fail to persist as expected |
| Success end-state missing `commit="true"` | Does not trigger the commit branch per the FMPC contract |
| Service writes/flushes in a read-write transaction at an intermediate step | Changes may reach the database before user confirmation |
| Flow ends in cancel after another service already wrote earlier | Cancel cannot undo previously committed transactions |

### 3.1. Minimal XML configuration in the flow

**`/WEB-INF/flows/orders/edit-order-flow.xml`**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <!-- Enable flow-managed persistence for this flow. -->
    <persistence-context/>

    <!-- orderId is passed when launching the flow. -->
    <input name="orderId" required="true"/>

    <on-start>
        <evaluate expression="draftOrderService.findForEdit(orderId)"
                  result="flowScope.order"/>
    </on-start>

    <view-state id="edit" view="orders/edit" model="order">
        <transition on="review" to="review"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="review" view="orders/review" model="order">
        <transition on="back" to="edit" validate="false"/>
        <transition on="confirm" to="confirmed"/>
    </view-state>

    <!-- Only the confirmation branch requests a commit. -->
    <end-state id="confirmed" commit="true"/>
    <end-state id="cancelled"/>
</flow>
```

`model="order"` specifies the object bound across view-states. The example assumes the entity has matching fields in the form and a validator is configured if needed; in a real application, use a field-binding allowlist, validation, and order edit authorization checks. `orderId` is a flow input, not proof that the user has permission to edit that order.

**Meaning of the two branches:**

- `confirm → confirmed`: the listener can flush managed entities within a transaction, commit, and close the context when the flow completes successfully.
- `cancel → cancelled`: the listener closes the context upon exit without performing a final commit. Edits not already persisted by another transaction are discarded along with the context.

If no view is defined for the end-state, rendering the completion page or redirecting must be configured further per the application's `FlowHandler`/MVC contract. This chapter focuses on transactions and persistence context lifecycle.

### 3.2. Configuring the listener in Java

This example uses Spring Web Flow 3.x / Jakarta Persistence and assumes the application **already has** JPA `EntityManagerFactory` and `PlatformTransactionManager` beans managing the same persistence unit. The registry and mapping/adapter must be loaded into the Spring MVC application context:

```java
package com.example.config;

import jakarta.persistence.EntityManagerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.webflow.mvc.servlet.FlowHandlerAdapter;
import org.springframework.webflow.mvc.servlet.FlowHandlerMapping;
import org.springframework.webflow.persistence.JpaFlowExecutionListener;

@Configuration
public class PersistenceWebFlowConfig extends AbstractFlowConfiguration {

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder()
                .addFlowLocation(
                    "/WEB-INF/flows/orders/edit-order-flow.xml",
                    "editOrder")
                .build();
    }

    // Both parameters must belong to the same JPA configuration of the app.
    @Bean
    public JpaFlowExecutionListener jpaFlowExecutionListener(
            EntityManagerFactory entityManagerFactory,
            PlatformTransactionManager transactionManager) {
        return new JpaFlowExecutionListener(
                entityManagerFactory, transactionManager);
    }

    @Bean
    public FlowExecutor flowExecutor(
            FlowDefinitionRegistry flowRegistry,
            JpaFlowExecutionListener jpaFlowExecutionListener) {
        return getFlowExecutorBuilder(flowRegistry)
                .addFlowExecutionListener(jpaFlowExecutionListener)
                .build();
    }

    @Bean
    public FlowHandlerMapping flowHandlerMapping(
            FlowDefinitionRegistry flowRegistry) {
        FlowHandlerMapping mapping = new FlowHandlerMapping();
        mapping.setFlowRegistry(flowRegistry);
        return mapping;
    }

    @Bean
    public FlowHandlerAdapter flowHandlerAdapter(
            FlowExecutor flowExecutor) {
        FlowHandlerAdapter adapter = new FlowHandlerAdapter();
        adapter.setFlowExecutor(flowExecutor);
        return adapter;
    }
}
```

The `addFlowExecutionListener(...)` method belongs to `FlowExecutorBuilder`. It attaches the listener to the lifecycle **of executions created by the executor**, while the `<persistence-context/>` element specifies which **particular flow** requires the pattern. Do not just declare the listener as a standalone bean and expect the executor to pick it up automatically.

The snippet above does not declare `MvcViewFactoryCreator` and `FlowBuilderServices` for JSP; when integrating a real UI, add the appropriate view beans or use existing view infrastructure. Also ensure `@EnableTransactionManagement`/Spring JPA transaction support is properly configured if services use `@Transactional`. In Spring Web Flow 2.x applications, `EntityManagerFactory` typically lives under `javax.persistence`; check the constructor signature against your version before using it.

### 3.3. Equivalent XML configuration

For projects using Spring XML:

```xml
<bean id="jpaFlowExecutionListener"
      class="org.springframework.webflow.persistence.JpaFlowExecutionListener">
    <constructor-arg ref="entityManagerFactory"/>
    <constructor-arg ref="transactionManager"/>
</bean>

<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-listeners>
        <webflow:listener ref="jpaFlowExecutionListener"/>
    </webflow:flow-execution-listeners>
</webflow:flow-executor>
```

This is an **excerpt** of Spring beans XML with the `webflow` namespace and an appropriate `flowRegistry` declared. The JPA listener consumes two beans provided by the application's persistence/transaction infrastructure.

## 4. Which phases does the persistence context actually live through?

Follow a run of the `editOrder` flow:

| Milestone | Persistence context state | Transaction state |
| --- | --- | --- |
| **Launch** flow with `<persistence-context/>` | Listener creates `EntityManager` and attaches it to flow scope | No need to open a long-lived write transaction |
| **DB access in edit step** | Uses current context to load managed entity | Can read outside a transaction or in a read-only transaction depending on provider |
| **View-state pause** | Context remains attached to execution/conversation | Listener unbinds from thread; does not wait with an open SQL transaction |
| **Review step postback** | Listener binds context to the thread handling the new request | Services can use that context; avoid write transactions before confirmation |
| **Click Back/change form** | Entity still belongs to execution's context | Managed values can be updated in memory |
| **End-state `confirmed`** | Context remains active for flush | Listener executes write transaction, checks version, and commits; then closes context |
| **End-state `cancelled`** | Context is closed; uncommitted changes are discarded | Does not execute final commit from `commit="true"` |
| **Session/execution lost before confirm** | Unsaved data may be lost; cleanup timing depends on infrastructure | Cannot assume transaction/context still exists to resume |

The most important point is that **the context is re-bound per request, not permanently pinned to one thread**. One request may be handled by thread A, the next by thread B; the listener is responsible for binding/unbinding cleanly within Web Flow's context. Never hold an `EntityManager` reference in a `static` field or custom singleton.

A persistence context spanning multiple requests can also retain many managed entities and stale data in its first-level cache. The longer a flow lasts or the more entities it loads, the higher the memory cost and the risk of data diverging from the database. For flows that may span hours or days, evaluate a durable storage model instead of relying on standard sessions.

## 5. How do services and DAOs access entities?

In a standard JPA setup, Spring manages `EntityManager` via `EntityManagerFactory` and `JpaTransactionManager`. Once the flow-managed listener binds the context to the current thread, Spring-managed DAOs using the same persistence unit can work with this context. Exact compatibility with `@Transactional(readOnly = true)` and flush modes depends on the provider and transaction manager.

Example of a service that only **loads the entity to edit** without writing changes mid-flow:

```java
package com.example.orders;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service("draftOrderService")
public class DraftOrderService {

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional(readOnly = true)
    public DraftOrder findForEdit(Long orderId) {
        DraftOrder order = entityManager.find(DraftOrder.class, orderId);
        if (order == null) {
            throw new IllegalArgumentException("Order not found");
        }
        // Application must verify edit permissions for the current user.
        return order;
    }
}
```

The entity can use `@Version` to detect concurrent updates:

```java
package com.example.orders;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import jakarta.validation.constraints.NotBlank;

@Entity
@Table(name = "orders")
public class DraftOrder {
    @Id
    private Long id;

    @Version
    private long version;

    @NotBlank
    private String shippingAddress;

    protected DraftOrder() {}

    public Long getId() { return id; }
    public long getVersion() { return version; }
    public String getShippingAddress() { return shippingAddress; }
    public void setShippingAddress(String value) {
        shippingAddress = value;
    }
}
```

Once `DraftOrder` is loaded into the flow's persistence context, view-state binding or actions can modify `shippingAddress` on the managed entity. If the context is preserved until the confirmation end-state without early flushes/commits, JPA detects the changes to synchronize in the final transaction.

**Do not take this as advice to bind every field directly onto an entity.** For applications with sensitive data, restrict bindable fields, disallow client edits to `id`, `version`, or authorization properties, and verify authorization in the service. A DTO + controlled mapping is usually easier to protect for large forms.

### What happens if an `@Transactional` service writes at an intermediate step?

`JpaFlowExecutionListener` does not automatically block every service call from opening a read-write transaction. If the flow invokes:

```java
@Transactional
public void saveImmediately(DraftOrder order) {
    entityManager.merge(order);
    // May flush/commit before the user reaches the end-state.
}
```

then the "write only on Confirm" strategy can be broken. Regardless of whether the user clicks Cancel afterward, a previously committed transaction **is not automatically rolled back by Web Flow**. Therefore:

- Use only read operations or appropriate read-only transactions while stepping through `view-state`s.
- Reserve read-write transactions for the listener's final commit, or let the service layer own persistence if you chose the alternative design.
- Avoid calling `flush()`, `saveAndFlush()`, or triggering independent updates before the flow finishes, unless the business logic explicitly intends an intermediate write.
- Test actual SQL/transactions; "not calling `save()`" does not prove the DB was not written to, because managed entities can be flushed by JPA.

### Reload or reuse the managed entity?

If a repeated step calls `find()` on the same entity ID and the context still manages that entity, JPA may return the object from the first-level cache. This preserves uncommitted edits across states, but also means DB changes made by someone else **may not be reflected** in the current context. When fresh data is needed, explicitly define a `refresh`, locking, and conflict-handling strategy; never refresh blindly, as doing so can wipe in-progress edits.

## 6. Commit only at allowed end-states

Success confirmation milestone in XML:

```xml
<end-state id="confirmed" commit="true"/>
```

The listener receives the flow-ending event and, when the end-state has the commit flag, performs flush/commit in an appropriate transaction and closes the persistence context. When the flow ends at `cancelled`, there is no final commit command and the context closes. **This only guarantees discarding changes not yet saved by another transaction**; it cannot recall sent emails, external API calls, or an already-processed payment.

A useful design rule is to place **irreversible** actions after the confirmation point and make them idempotent. When you need to write to the database while also emitting events to external systems, consider an outbox or post-commit event pattern to prevent situations where the DB rolls back but the notification still goes out.

### What if the commit fails?

On the final flush, JPA may throw `OptimisticLockException`, `ConstraintViolationException`, connection errors, or transaction exceptions. For example:

- User A opens the order edit screen with `version = 5`.
- User B updates the order and commits, bumping the DB version to 6.
- User A still sees the managed entity with version 5 and clicks Confirm.
- On commit, the version check can detect a conflict; A's save must not be treated as successful.

`@Version` is a common **optimistic locking** mechanism for detecting concurrent updates. The application must catch/route errors at the appropriate layer, show clear information, and allow reloading data or safely restarting the flow. Do not blindly auto-retry a critical transaction without re-evaluating input, permissions, and the latest data state.

Note that exceptions can arise after the transition enters the end-state when the listener executes the final commit. Recovery mechanisms here must be designed and tested against the actual Web Flow/JPA callbacks; catching errors only in a `confirm` action may miss exceptions thrown when closing the flow.

## 7. Subflows sharing the parent flow's persistence context

An order-editing flow may invoke a `verifyAddress` subflow. Under Web Flow's FMPC mechanism, the parent flow's persistence context **is passed to the subflow** when the subflow also declares `<persistence-context/>`.

```xml
<!-- Inside edit-order-flow.xml -->
<subflow-state id="verifyAddress" subflow="verifyAddress">
    <transition on="verified" to="review"/>
    <transition on="cancelled" to="edit"/>
</subflow-state>
```

In `verify-address-flow.xml`:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <persistence-context/>
    <view-state id="check" view="orders/check-address">
        <transition on="finish" to="verified"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>
    <end-state id="verified" commit="true"/>
    <end-state id="cancelled"/>
</flow>
```

When a subflow **reuses the context created by its parent**, `commit="true"` on the subflow's end-state **does not commit the parent's context**. The final commit decision belongs to the parent flow when it finishes. This prevents an address-verification step from committing early before the user confirms the entire order.

A subflow run standalone, without a parent flow holding a persistence context, can have its own lifecycle/commit behavior according to listener configuration. Therefore, when testing subflows, cover both cases: invoked from a parent and run standalone if the application permits it.

## 8. When should you choose flow-managed persistence?

| Criterion | Flow-managed persistence | Service-managed transactions with DTOs |
| --- | --- | --- |
| Model in flow | Managed entity tied to the execution's persistence context | DTO/command or data decoupled from JPA context |
| JPA context lifetime | Across multiple HTTP requests in a flow | Typically only during individual service/transaction calls |
| DB persistence | Can be deferred to end-state commit | Service decides when to validate and persist |
| Cancel | Discards unflushed/uncommitted edits and closes context | Discards DTO or temporary data; save service is never called |
| Loading fresh data | Watch out for first-level cache and stale entities | Each transaction can load fresh state as needed |
| Session, clustering, and resources | Must manage long-lived contexts, memory, and execution storage | DTOs are usually easier to serialize/replicate and scale |
| Multi-step forms on complex entities | Can be convenient when dirty checking is desired | Requires DTO → entity mapping at the confirmation step |
| Transaction clarity | Must understand listener and end-state commits | Usually places transactions cleanly on service methods |

**Consider FMPC when** the journey is not overly long, changes belong to a single unit of work, you want to keep entities managed throughout, and you control the provider/transaction manager/snapshot policy.

**Consider DTO/service transactions when** flows are long-running or require multi-day drafts, run on a cluster/replicated session, integrate multiple systems, or need simple transaction boundaries independently testable in services. Some systems use both depending on the flow; there is no need to enable FMPC for every journey.

## 9. HTTP session, snapshots, and long-lived state concerns

Web Flow can store flow executions via conversation/repository mechanisms backed by the HTTP session. With FMPC, the context is retained across flow pauses, raising several operational concerns:

1. **Session timeout:** if the session expires before the user confirms, edits in progress may be lost. A fresh login does not automatically resurrect the old context.
2. **Execution and snapshot limits:** Web Flow's storage policy can evict old snapshots; a saved URL from an earlier step may no longer be recoverable.
3. **Memory:** the persistence context holds managed entities and their relationships. Do not load a huge object graph just to edit a few fields.
4. **Serialization/clustering:** `EntityManager` and provider-managed sessions are not guaranteed to be safe for serialization/replication across nodes. Do not assume every HTTP session store can persist FMPC automatically.
5. **Multiple tabs:** two executions may edit the same entity in separate contexts, creating stale data and version conflicts on commit.
6. **Failure points:** if the container restarts, sessions are cleared, or the flow execution is cancelled, you need a strategy to recreate the journey/draft rather than relying on an in-memory context.

The Reference Guide notes that saving and resuming flows over long periods requires durable state storage. **Moving a flow holding an `EntityManager` into a durable store does not automatically solve serialization.** The application must verify the repository/persistence provider and design a proper durable draft.

For critical data, the clearest solution is usually to **persist the draft as a separate entity via a service transaction**, then reload it into a new flow when the user resumes—rather than holding an SQL transaction open waiting for the user.

## 10. Recommended test scenarios

A flow test using only mock events/states is not enough to prove the JPA context is bound/unbound and committed properly. Combine flow tests with real integration tests using `EntityManagerFactory`, `JpaTransactionManager`, and a test database.

| Scenario | Action | What to verify |
| --- | --- | --- |
| Context initialization | Launch `editOrder` with `<persistence-context/>` | Listener creates and attaches context; service can read entity |
| Navigating multiple states | Edit address, go to review, return to edit | Same execution preserves edited values in context |
| Cancel | Modify entity then transition to `cancelled` | DB unchanged if no early write transaction ran |
| Confirm | Modify entity then transition to `confirmed` | DB updates only after final commit; context is closed |
| Two requests on different threads | Launch and resume on different worker threads | Context binds/unbinds accurately, no thread-local leaks |
| Read-only service | Call `findForEdit()` in an intermediate step | Does not unexpectedly commit pending changes |
| Premature write | Service calls a writing `@Transactional` method mid-flow | Test detects DB changed before confirm |
| Subflow | Parent invokes `verifyAddress`, subflow hits commit=true end-state | DB does not commit before parent's confirmation end-state |
| Data concurrency | Two executions load the same `@Version` and both edit | Second commit reports an optimistic-locking conflict |
| Session timeout | Wait for execution expiration before confirm | Safe recovery behavior, never falsely reports save success |
| DB drop/commit error | Close connection or simulate transaction error | Shows error message and does not falsely mark success |

**Integration test suggestion:**

```java
// Pseudocode: set up real flow execution and JPA test infrastructure.
long orderId = createCommittedOrder("Old address");

FlowTestSession flow = launchFlow("editOrder", orderId);
flow.update("shippingAddress", "New address");
flow.signal("review");

assertDatabaseAddress(orderId, "Old address"); // Not yet committed

flow.signal("cancel"); // Exits via non-committing end-state
assertDatabaseAddress(orderId, "Old address");

FlowTestSession second = launchFlow("editOrder", orderId);
second.update("shippingAddress", "New address");
second.signal("review");
second.signal("confirm");
assertDatabaseAddress(orderId, "New address");
```

`FlowTestSession` and the helpers in this snippet are **pseudocode**, not built-in Spring Web Flow classes. When implementing, use actual test support or drive the flow over MVC/HTTP while preserving the session, combined with querying the DB in an independent transaction after each milestone. Avoid using the same `EntityManager` to check DB results, because the first-level cache can make the test read in-memory values instead of committed data.

## 11. Common errors and how to trace them

| Symptom | Common cause | What to check |
| --- | --- | --- |
| `persistenceContext` not found | Missing `<persistence-context/>` or listener not attached to executor | Check XML and `addFlowExecutionListener(...)` |
| `NoSuchBeanDefinitionException` for transaction manager | Missing or multiple `PlatformTransactionManager` beans | Check JPA config, qualifiers, and matching persistence unit |
| `EntityManager` closed before next step | Using a service-closed entity manager instead of the flow's context | Check DAOs and listener bind/unbind |
| Form edited, yet Cancel still writes to DB | Service transaction flushed/committed early | Audit `@Transactional`, flushes, SQL logs, and out-of-flow updates |
| Confirm does not save to DB | End-state missing `commit="true"` or entity became detached | Check transition target, listener, managed state |
| Optimistic lock error on Confirm | Data changed in another execution while waiting | Check `@Version` and conflict-handling design |
| Cannot resume old flow | Session timeout, evicted snapshot, or expired execution key | Check lifecycle/repository and client URL |
| JPA slows down / memory grows over time | Context holds many managed entities or abandoned flows | Measure context size, limit duration/objects |
| Failover/replication fails | EntityManager/session unsafe for serialization | Review cluster design and durable draft storage |
| Service does not see newly updated entity | Context cached stale entity or another transaction updated DB | Check first-level cache and optimistic locking |
| Subflow commits too early | Subflow uses its own context or service writes outside FMPC | Verify `<persistence-context/>` in both parent and child, listener, and transactions |

When debugging, trace the chain **flow XML → listener/executor → EntityManagerFactory/transaction manager → DAO/transaction annotations → persistence context → end-state → database**. This separates FMPC misconfiguration from detached entities, premature transactions, or execution-resume failures.

## 12. Hands-on exercise

Build an `editProfile` flow consisting of `contact → address → review`, with `cancelled` and `saved` branches:

1. Create a `CustomerProfile` JPA entity with `@Id`, `@Version`, email, and address.
2. Mark the flow with `<persistence-context/>` and register `JpaFlowExecutionListener` on the corresponding executor.
3. On launch, load the profile via a read-only service and store the managed object in `flowScope.profile`.
4. Allow form edits across two view-states, binding/validating strictly the permitted fields.
5. Declare `<end-state id="saved" commit="true"/>` and `<end-state id="cancelled"/>`.
6. Write tests confirming the DB does not change between steps or after Cancel, yet updates after Save.
7. Start two executions editing the same profile to observe `@Version` detecting the conflict; add a user notification and a path to reload data.

**Success criteria:** the persistence context lives strictly for the **flow execution**, binds/unbinds per HTTP request, and has no multi-step open write transaction; only the success end-state performs the final commit; a subflow cannot independently commit the parent's context; and session/optimistic-locking errors are handled safely.

## 13. Key takeaways

- **Flow-managed persistence** is a Spring Web Flow option for journeys holding managed entities across multiple steps.
- `<persistence-context/>` marks the flow; `JpaFlowExecutionListener` creates, binds, unbinds, and closes the `EntityManager`; `commit="true"` on the end-state enables the final commit.
- **A long-lived persistence context does not mean a long-lived database transaction.** While the flow pauses, the context is unbound from the request thread.
- For intermediate steps, avoid read-write transactions and early flushes if Cancel truly must not write to the DB.
- A subflow with `<persistence-context/>` shares the parent's context; when shared, **the parent decides the final commit**.
- `@Version` detects conflicts between executions; session timeouts, stale data, snapshots, and long-term state storage still require explicit design.
- When flows are complex or long-running, **DTO + service-layer transactions** are often easier to control.

### Official references

- [Spring Web Flow 3.0.2 – Flow Managed Persistence](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#flow-managed-persistence): lifecycle, `<persistence-context/>`, commit end-state, and subflows.
- [Spring Web Flow 3.0.1 – JpaFlowExecutionListener API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/persistence/JpaFlowExecutionListener.html): creating context, request-scoped bind/unbind, flush/commit, and close.
- [Spring Web Flow 3.0.1 – FlowExecutorBuilder API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/config/FlowExecutorBuilder.html): `addFlowExecutionListener(...)` and `build()`.
- [Spring Web Flow 3.0.1 – PersistenceContextModel API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/engine/model/PersistenceContextModel.html): relationship among context, flow, and commit end-state.
- [Spring Framework – Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): `@Transactional`, transaction managers, and transaction boundaries.
