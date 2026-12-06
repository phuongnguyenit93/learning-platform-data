# Separating Form State from Persisted Data in Spring Web Flow

In applications with multi-screen data entry, users often edit data across several steps, go back to adjust values, inspect a preview, and only then click **Save** or **Confirm**. Operations before the final step represent **in-progress editing state**, not necessarily business data that has been accepted and persisted in the database.

With **Spring Web Flow** (`SPRING_WEB_FLOW`), a `flow execution` can hold form state across multiple `view-state`s, receive `event`s, perform `transition`s, and invoke `subflow`s when needed. However, the fact that Web Flow preserves data between requests does not mean the data has been committed to the database. This is the core point of the **Data and Transactions** chapter: you must **separate the journey's form model from the persisted data entity**, while placing actual updates inside a clear transaction boundary.

After this lesson, you will be able to:

- Distinguish between browser request data, flow form models, business objects, and committed records.
- Design a `view-state` to bind to a DTO/form model instead of binding directly to a managed JPA entity.
- Load initial data on launch, keep temporary changes in `flowScope`, and write to the database only on a confirmed save action.
- Place `@Transactional` on the service, verify permissions, validation, and data version, and handle rollbacks.
- Distinguish persisted/restored flow data from database transactions, especially when users navigate back, open multiple tabs, or encounter update conflicts.

## 1. Three forms of state to keep separate

Consider an edit flow for an order with three screens: editing the recipient, reviewing the information, and confirming save. At the moment the user changes the recipient name from "An" to "Bình", three different states may exist in the system:

| State type | Primary location | Example | Is it committed data? |
| --- | --- | --- | --- |
| Request data | HTTP parameters or POST body from the browser | `recipient=Bình` | **No**; input still must be bound and validated |
| Flow form data | `OrderEditForm` in `flowScope` or an appropriate scope | `form.recipient = "Bình"` | **No**; this is the copy the user is currently editing |
| Persisted business data | Database via repository/service | `orders.recipient = "An"` | **Yes**; this is the previously recorded state |

If the user clicks **Cancel**, the data in the form can be discarded while the database still retains "An". If the user clicks **Save**, the service receives the validated data, updates the record within a transaction, and commits. Only after the commit succeeds does the persisted value become "Bình".

```mermaid
flowchart TD
    A["Database: persisted order"] -->|Load copy for editing| B["OrderEditForm in flowScope"]
    B --> C["View-state: enter recipient"]
    C -->|POST + event next| D["Bind / validate form"]
    D --> E["View-state: review"]
    E -->|back| C
    E -->|cancel| F["End without writing to database"]
    E -->|save| G["Service @Transactional"]
    G --> H["Check permissions + business rules"]
    H --> I["Check version / conflicts"]
    I --> J["Update managed JPA entity"]
    J --> K["Flush / commit"]
    K --> L["End successfully"]
```

**Principle:** `flowScope` holds the **user's conversational state**; the database holds the **committed business truth**. These two sources can differ throughout the editing journey, and that is the intended behavior.

## 2. Why not bind forms directly to a JPA entity?

A seemingly quick approach is to load `Order` from a repository, place the entire entity into flow scope, and use `model="order"` so Spring Web Flow binds fields from the request. This causes several risks:

1. **Premature writes:** if the entity remains managed in a persistence context, modifying properties may cause dirty checking to write to the database at an unexpected flush/commit.
2. **Mass assignment:** if binding does not restrict properties, a request can attempt to assign sensitive fields such as `status`, `totalPrice`, `ownerId`, or `approved`, even if the UI does not display them.
3. **Detached entities:** the read transaction usually ends before the next request; an entity kept in the flow may no longer be managed, and lazy associations may not be accessible.
4. **Difficulty restoring executions:** depending on the repository, Web Flow must store/snapshot/serialize state. ORM proxies, large object graphs, and circular relationships can increase overhead or cause errors.
5. **Stale data and overwrites:** someone else might modify the record while the user is on the form. Saving the entire stale entity carries a high risk of overwriting newer changes.
6. **Cancel loses clear meaning:** if every edit already affects a managed entity, clicking "Cancel" on the UI may not truly cancel the update.

The fundamental solution is to create an **independent form object/DTO** containing only the fields the user is allowed to edit. When the flow starts, the service converts persisted data into the form model. Upon confirmation, the service reloads the latest entity inside a transaction, checks conditions, and **copies only the allowed fields** from the form to the entity.

`OrderEditForm` and `Order` may share some property names, but they carry two different responsibilities:

- `OrderEditForm`: stores temporary input values, displays validation errors, and allows going back and editing.
- `Order` (JPA entity): describes a record with relationships, constraints, and persistence lifecycle managed by the data layer.

This separation also applies when not using JPA: a form model should not double as a direct update DTO for an API or domain record unless validated at the business boundary.

## 3. Designing an order editing flow

Suppose the screen `/orders/edit?orderId=42` allows editing an order's **recipient** and **note**. The user can move from the `edit` screen to `review`, go back, or cancel. Only the `save` event invokes the service to write to the database.

### 3.1. Form model dedicated to the editing process

```java
package com.example.orders;

import java.io.Serializable;

public class OrderEditForm implements Serializable {
    private static final long serialVersionUID = 1L;

    private String recipient;
    private String note;

    // Version read when opening the form; not bound from the request.
    private Long loadedVersion;

    public String getRecipient() { return recipient; }
    public void setRecipient(String recipient) { this.recipient = recipient; }

    public String getNote() { return note; }
    public void setNote(String note) { this.note = note; }

    public Long getLoadedVersion() { return loadedVersion; }
    public void setLoadedVersion(Long loadedVersion) {
        this.loadedVersion = loadedVersion;
    }
}
```

`loadedVersion` is internal metadata used to detect data conflicts. It is not a user-editable field. It can be replaced by an immutable snapshot object held by the server, but regardless of the design, you must restrict request binding and verify input in the service.

### 3.2. Flow definition

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <input name="orderId" type="java.lang.Long" required="true" />

    <on-start>
        <evaluate expression="orderService.loadEditForm(orderId)"
                  result="flowScope.orderForm" />
    </on-start>

    <view-state id="edit" view="orders/edit" model="orderForm">
        <binder>
            <binding property="recipient" />
            <binding property="note" />
        </binder>

        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="review" view="orders/review">
        <transition on="back" to="edit" />
        <transition on="save" to="persistEdit" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <action-state id="persistEdit">
        <evaluate expression="orderService.saveChanges(orderId, orderForm)" />
        <transition on="success" to="saved" />
    </action-state>

    <end-state id="saved" view="orders/saved" />
    <end-state id="cancelled" view="orders/cancelled" />
</flow>
```

This is a structural example for an application with an `orderService` bean. It needs to be integrated with actual Web Flow/Spring MVC configuration, views, and validation/exception handling mechanisms. The `loadEditForm` and `saveChanges` methods are **application-implemented** methods, not Spring Web Flow APIs.

In the example:

| Component | Function |
| --- | --- |
| `<input name="orderId" ... />` | Identifies the record to edit when starting the flow |
| `<on-start>` | Creates a copy of the data as `OrderEditForm` and keeps it in `flowScope` |
| `model="orderForm"` | Uses the form object to bind data at the `edit` view-state |
| `<binder>` | Restricts the properties allowed to be received from the request |
| Event `next` | Moves to the review step without committing changes |
| Event `back` | Returns to editing data within the same flow execution |
| Event `cancel` | Ends without calling the order update service |
| `action-state persistEdit` | Calls the service to save data, then transitions to the completion state if successful |

With `<transition on="cancel" bind="false" />`, the user can cancel without binding/validating the newly entered form data. Normal events on a `view-state` can trigger binding and validation as configured. If validation fails, the flow can keep the user on the screen to fix errors; that data must not be considered saved.

### 3.3. Form submitting events to the right execution

JSP example with Spring form tags:

```jsp
<form:form modelAttribute="orderForm"
           method="post" action="${flowExecutionUrl}">
    <label for="recipient">Recipient</label>
    <form:input path="recipient" id="recipient" />
    <form:errors path="recipient" />

    <label for="note">Note</label>
    <form:textarea path="note" id="note" />
    <form:errors path="note" />

    <button type="submit" name="_eventId_next" value="1">
        Review
    </button>
    <button type="submit" name="_eventId_cancel" value="1">
        Cancel
    </button>
</form:form>
```

This example assumes the page has declared Spring's `form` tag library and configured error display. `${flowExecutionUrl}` is the URL to continue the current Web Flow execution; the `_eventId_next` and `_eventId_cancel` buttons supply events to the state machine. If the application uses Spring Security, the POST form must include a CSRF token according to the enabled mechanism. Do **not** put `loadedVersion`, `ownerId`, or approval status into bindable inputs just because those properties exist on the form/entity.

In practice, the `review` screen must display values safely with proper escaping, and the `save` event must also be submitted via the continuation URL of the correct execution.

## 4. The service decides when data is actually persisted

The transaction boundary should reside in the business service rather than spanning multiple wizard requests. Web Flow orchestrates states/events; the service decides what may be updated and how.

```java
@Service
public class OrderService {
    private final OrderRepository orders;

    public OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public OrderEditForm loadEditForm(Long orderId) {
        Order order = findEditableOrderForCurrentUser(orderId);

        OrderEditForm form = new OrderEditForm();
        form.setRecipient(order.getRecipient());
        form.setNote(order.getNote());
        form.setLoadedVersion(order.getVersion());
        return form;
    }

    @Transactional
    public void saveChanges(Long orderId, OrderEditForm form) {
        Order order = findEditableOrderForCurrentUser(orderId);
        validateEditedFields(form);

        if (!java.util.Objects.equals(
                order.getVersion(), form.getLoadedVersion())) {
            throw new StaleOrderEditException(orderId);
        }

        // Copy only the properties permitted by business rules.
        order.setRecipient(form.getRecipient().trim());
        order.setNote(form.getNote());

        // For a managed JPA entity, transaction-scoped dirty checking
        // synchronizes changes at flush/commit time.
    }

    private Order findEditableOrderForCurrentUser(Long id) {
        // Example: query the record and check owner/edit permission.
        // Throw an exception when unauthorized or record does not exist.
        throw new UnsupportedOperationException("Implement in application");
    }

    private void validateEditedFields(OrderEditForm form) {
        // Example: require recipient, limit note length,
        // check whether order status still allows editing.
        throw new UnsupportedOperationException("Implement in application");
    }
}
```

This is a **service sketch** illustrating the boundaries and checks. The two private methods with placeholder bodies must be implemented before running; `OrderRepository`, `Order`, and `StaleOrderEditException` are also application types. An entity can use JPA `@Version` to control optimistic locking:

```java
@Entity
public class Order {
    @Id
    private Long id;

    @Version
    private Long version;

    private String recipient;
    private String note;

    // Getters, setters, and related domain rules.
}
```

Meaning of the two service operations:

**`loadEditForm`:** opens a read-only transaction, retrieves viewable information, converts it into a DTO, and ends the transaction. Afterwards, the form belongs to Web Flow, independent of the `EntityManager` just used to read it.

**`saveChanges`:** starts a write transaction, reloads the entity from the database in the current context, checks permissions, business state, and version, and then updates the permitted fields. When the transaction commits successfully, the new data is recorded. In JPA, a transaction commit typically triggers a flush; errors caused by constraints or optimistic locking may also surface at flush/commit time.

For applications that need to catch write errors **before the method returns**, you can explicitly `flush` within the transaction when appropriate. Do not assume that calling a setter or `save(...)` means the database has already committed successfully. In Spring, `@Transactional` takes effect when the call goes through the proxy/transaction interceptor properly; calling an `@Transactional` method internally via `this.method()` may not activate the advice as intended.

## 5. Do not keep a database transaction open across the whole wizard

A web journey can last several minutes, or even longer if the user pauses to enter data. Keeping a transaction or database connection open across user wait times typically causes problems:

- Database locks and resources are held for too long.
- Transactions may time out.
- The persistence context accumulates stale data.
- When a request fails or the user closes the tab, managing rollback becomes complicated.

Distinguish the lifecycles:

| Lifecycle | Unit | Typical duration |
| --- | --- | --- |
| HTTP request | A single GET/POST | Short, ends with the response |
| Flow execution | A single run of the state machine | Multiple requests, potentially across multiple steps |
| Flow scope | Data belonging to a flow session | Exists while the flow session is active |
| JPA persistence context | Entities managed at a given time | Depends on ORM/transaction configuration |
| Database transaction | Read/write unit with commit/rollback | Usually short, wrapping a single service operation |

Spring Web Flow's `flow execution` save/restore features do not turn the entire wizard into **a single database transaction**. Even if an application uses a flow-managed persistence context mechanism, you still must understand exactly how the context is opened/closed and when the write transaction commits. Do not equate "the entity is still in the flow" with "the entity is always in a transaction" or "the data has been persisted".

## 6. Validation has two distinct layers

Form validation helps users fix errors directly at the view-state, but on its own it is not enough to protect the database.

### 6.1. Binding and validation at the view-state

At the `edit` view-state, `model="orderForm"` together with `<binder>` specifies the target object receiving data and the list of bindable properties. You can combine Bean Validation or your project's Web Flow validation mechanism to display errors such as:

- Recipient must not be blank.
- Note exceeds maximum character count.
- String has an invalid format.

Example constraints on the form:

```java
public class OrderEditForm implements java.io.Serializable {
    @jakarta.validation.constraints.NotBlank
    @jakarta.validation.constraints.Size(max = 100)
    private String recipient;

    @jakarta.validation.constraints.Size(max = 500)
    private String note;

    private Long loadedVersion;

    // Corresponding getters and setters.
}
```

This is an **illustrative variant** of `OrderEditForm` (do not place two classes with the same name in the same project). The annotations in the example use the Jakarta Validation namespace; for older Spring/Bean Validation versions, a project may use `javax.validation`. A compatible validator must be configured so validation actually runs during the `view-state` lifecycle; merely adding annotations does not guarantee every update path is checked.

### 6.2. Re-validating in the service when saving

The service must verify conditions that the user cannot decide for themselves:

- Whether the current user has permission to edit **this exact** order.
- Whether the order is still in a state that permits editing.
- Whether the submitted data satisfies business rules at write time.
- Whether the record version still matches what was loaded when the form opened.
- Whether non-updatable fields (price, owner, payment status...) remain intact.

**Reason:** a user can tamper with a request, invoke the service via another path, or data may have changed while the form was open. UI checks do not replace checks at the transaction boundary. Moreover, related records may change between loading the form and clicking Save.

## 7. Detecting conflicts with optimistic locking

Suppose Alice and Bob both open order version `v5`:

1. Alice opens the form: `loadedVersion = 5`.
2. Bob edits the order and saves: the database moves to `v6`.
3. Alice clicks Save with data taken from `v5`.

If the update does not check for conflicts, Bob's newer change could be overwritten. There are two complementary layers of protection:

**Checking the read version:** on save, the service compares `form.loadedVersion` with `order.version` freshly loaded from the database. If they differ, stop and report a concurrent modification.

**JPA `@Version`:** if another transaction modifies the entity after the service has loaded it, JPA's optimistic locking mechanism still detects the conflict during update/flush/commit. Therefore, a manual check at the start of the transaction **does not replace** `@Version`.

```mermaid
sequenceDiagram
    actor Alice
    actor Bob
    participant Flow as OrderEditForm
    participant DB as Database
    Alice->>DB: Read Order version=5
    DB-->>Flow: Create form loadedVersion=5
    Bob->>DB: Update Order v5 → v6
    Alice->>Flow: Edit form and click Save
    Flow->>DB: Service reads current version
    DB-->>Flow: version=6
    Flow-->>Alice: Report conflict, ask to review
```

When a conflict occurs, do **not** silently copy the entire old form over the new record. You can display the latest data, the changes the user currently holds, and options to reload/re-apply in a controlled way. Especially for pricing, inventory, payments, or access permissions, the system must use current information and re-run business checks.

Optimistic locking exceptions or commit failures generally do not automatically turn into an `on="conflict"` event in Web Flow. The application needs clear conventions for where exceptions are caught/mapped, returning a navigation outcome or using an appropriate exception-handling mechanism. Avoid catching all technical errors and returning "Saved successfully" to let the user exit the flow.

## 8. Cancel, back, and multiple tabs: cases that force state separation

### 8.1. User clicks Cancel

If all edits live solely in `OrderEditForm`, the `cancel` event simply ends the flow or returns the user to a list. No write transaction has occurred, so there is no need to try to "roll back" a sequence of form inputs spanning multiple requests.

Proactively saving a **draft to the database** at each step is a different design: a draft is also persisted data, and must have a clear business status, versioning, TTL/cleanup, authorization, and cancellation behavior. You must not call a committed draft "unsaved data" merely because the final button has not been clicked.

### 8.2. User clicks Back

The `back` event transitions back to `edit`; `flowScope.orderForm` still holds the values just entered. If re-entering the view-state triggers `<on-entry>`, avoid placing an action there that **reloads the form from the database and overwrites all properties**, because that will erase the user's recent edits. Original data should usually be loaded once in `<on-start>`, while supporting lookup lists for display can be reloaded as needed.

### 8.3. User opens two tabs

Launching the same flow twice can create two independent executions, each with its own form and version. When both edit the same order, optimistic locking helps detect concurrent updates. If a URL containing the **same execution key** is copied across two tabs, both tabs may operate on the **same execution** with differing history/snapshots; this requires verifying repository mechanisms, browser history, and appropriate resume behavior.

Do not store a shared form under `session.setAttribute("orderForm", ...)` across all tabs just because it is the same user: data between two edit sessions can overwrite each other. `flowScope`, which is tied to an individual flow session, fits a separate wizard much better.

### 8.4. Session or execution expiration

A form in flow scope may no longer be recoverable if the execution has expired or the key is invalid. The application should provide a path to restart or recover a draft **if a dedicated draft-saving mechanism exists**. Do not assume that because the browser still displays data, the server still holds the form, and do not automatically finalize an order using an invalid execution key.

## 9. Placing responsibilities in the right layer

The following separation makes the application easier to test and reduces coupling:

| Layer | Primary responsibility | What it should not do |
| --- | --- | --- |
| View (JSP/Thymeleaf...) | Display model and errors, fire events via execution URL | Decide update permissions, build SQL, leak sensitive data |
| Flow definition | Manage states, transitions, scopes, and when actions are called | Keep complex business logic inside long expressions |
| Form/DTO | Hold editable fields and presentation constraints | Directly represent a long-lived JPA-managed entity |
| Application/domain service | Check permissions, business validation, handle transactions, optimistic locking | Trust that a request is always valid just because it passed a view-state |
| Repository/ORM | Load, update, and manage entities/database inside a transaction | Rely on flow scope to keep a persistence context alive across multiple requests |

A simple flow diagram for the `save` action:

```text
Event save
  → action-state persistEdit
    → service @Transactional
      → load current entity
      → validate permissions/status/version
      → apply allowed fields
      → flush/commit
        → success: transition to saved
        → failure: handle error, preserve form data if possible
```

For business operations with irreversible side effects such as charging payments or sending emails, the database transaction and external calls may not share the same commit boundary. You need idempotency, an outbox, or an appropriate guarantee mechanism at the business layer. This is why the `save` event should call a service with a clear contract rather than scattering side effects across `<on-entry>`, `<on-render>`, or views.

## 10. Testing the separation between form and database

Good tests must observe both **flow state** and **database state**, rather than only checking displayed messages.

| Test case | Action | Expectation |
| --- | --- | --- |
| Launch | Open `edit` with valid `orderId=42` | Form receives initial data; no write transaction occurs |
| Edit then review | Edit `recipient`, fire event `next` | `review` displays edited data; database retains old value |
| Go back | From `review` fire `back` | `edit` still holds the edited values without being overwritten |
| Cancel | Fire event `cancel` | Execution ends as designed; database unchanged |
| Valid save | Fire event `save` | Service updates only permitted fields, commits; post-save state displays accurately |
| Invalid input | Submit empty/overly long `recipient` | Binding/validation/service rejects, does not write to database |
| Mass assignment attempt | Inject `ownerId` or `status` in POST | Binder/service does not update fields outside the allowlist |
| Insufficient permission | Change `orderId` to another user's order | Service rejects, neither exposes nor modifies data |
| Version conflict | Another user saves after the form opens | Conflict is reported; newer data is not overwritten |
| Commit failure | Constraint violation or database error | Does not report success; transaction rolls back as configured |
| Two parallel executions | Open two separate tabs editing two orders | Forms are independent, no data mixing |
| Stale execution | Submit with an expired key | Resume error handled, no out-of-context update performed |

How to test:

1. **Service unit tests:** mock repositories or use entities/test fixtures to verify only allowed fields change; verify version and permission checks.
2. **Database integration tests:** verify transaction commit/rollback and `@Version` behavior using controlled concurrent transactions.
3. **Flow tests:** launch, fire `next`, `back`, `cancel`, `save`; verify current state and contents of `flowScope.orderForm`.
4. **Spring MVC/Web Flow integration tests:** verify execution URL, CSRF, binding, validation, and error messages under real configuration.

Note: if a test method itself is wrapped in a transaction and automatically rolls back, pay attention to flush/commit timing so you do not inadvertently miss errors that only appear during an actual commit.

## 11. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting a JPA entity in `flowScope` and binding all properties | Mass assignment, detached entities, unpredictable state | Use a separate DTO/form model and a binder restricting fields |
| Calling `repository.save` on every screen transition | Writes to database before confirmation | Place persistence in the `save` action or explicitly model a draft |
| Reloading the form in `<on-entry>` every time the user returns | Loses data the user just edited | Load original data only on launch, preserve form across steps |
| Checking only `@NotBlank` in the view | Bypasses authorization and business state checks | Re-verify all conditions in the service before commit |
| Skipping version checks | May overwrite concurrent changes | Use `loadedVersion` and `@Version` appropriately |
| Keeping a transaction open while waiting for the user | Long locks, timeouts, difficult rollbacks | Short transactions scoped to service operations |
| Treating execution persistence as business data persistence | Users mistakenly think data is committed | Distinguish flow repository from database |
| Treating opening a new tab as continuing the old execution | Easy to lose or mix data | Give each flow its own execution key, check concurrency |

## 12. Hands-on exercise

Build a `profileUpdate` flow consisting of three states: `editContact`, `review`, `saved`. Users can edit their display name and phone number, go back, cancel, or save:

1. Create `ProfileEditForm` containing `displayName`, `phone`, `loadedVersion`; do not use `UserEntity` as the `view-state` model.
2. In `<on-start>`, receive `userId`, verify the current user has permission, and create the form model in `flowScope`.
3. Restrict the binder to accept only `displayName` and `phone`; configure validation to display errors on the view.
4. Use `next` and `back` events to move between the two screens without writing to the database.
5. Use the `cancel` event to end the flow; verify the database retains old data.
6. On `save`, call an `@Transactional` service, reload the entity, verify permissions/version, update permitted fields, and commit.
7. Simulate two tabs editing the same profile: one tab saves first, and the other tab must receive a conflict notification.
8. Write a test proving that a POST attempting to add `role=ADMIN` cannot alter the account's role.

**Self-check questions:**

- Why does `flowScope.orderForm.recipient = "Bình"` not mean the database has persisted "Bình"?
- If the user clicks Cancel, when is a transaction rollback needed and when is simply discarding the form enough?
- What effect does `@Version` have if another person saves while the form is open?
- Why does a form validator not replace permission checks in the service?
- If the form has `loadedVersion`, why is it still necessary to restrict the binder and check the version in the write transaction?
- Does a Web Flow execution spanning multiple requests mean a database transaction also stays open that long?

## Key takeaways

In Spring Web Flow, **form state is a journey's working draft**, whereas **persisted data is the result of a committed business operation**. Let the form model/DTO live in the appropriate scope across states, bind fields intentionally, and call the persistence service only on the confirmation event. The service must reload the current entity, verify permissions, business validation, and version conflicts inside a short transaction. This design makes the Cancel button truly meaningful, keeps Back navigation from losing data, reduces overwrites across multiple tabs, and handles transaction errors at the right boundary.
