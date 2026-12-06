# Persisting via the Service Layer and Working with Detached Objects in Spring Web Flow

## Lesson objectives

Spring Web Flow models a multi-step web journey using **state**s, **event**s, **transition**s, and **subflow**s. Users can enter data, review it, and only then confirm saving. Between those steps, each browser submission is typically **a separate HTTP request**. Therefore, a critical question when working with data and transactions is:

> When a flow holds data across multiple screens, is a JPA entity still managed by the `EntityManager` on the next request? When should data be written to the database, and how can it be written safely?

This lesson focuses on **persisting data through the service layer** and **handling entities separated from the persistence context** (*detached entities*). After this lesson, you will be able to:

- Distinguish the lifecycle of a **flow execution** from the lifecycle of a **JPA persistence context** and a **database transaction**.
- Understand why an entity kept in `flowScope` can become **detached** after a service call finishes.
- Design a solution preferring **form/command DTO → transactional service → reload entity → update and commit**.
- Know how to use `EntityManager.merge(...)` when handling a detached entity is truly necessary, as well as its limitations and risks.
- Prevent issues with **lazy loading**, **lost updates**, **mass assignment**, **double submits**, **session/snapshot serialization**, and **transactions spanning multiple screens**.
- Test the boundary between flow binding/validation and service-layer transactions.

## 1. Flows span multiple requests; transactions should be short

Suppose a user edits profile information in three steps:

1. **Enter information**: edit display name and email.
2. **Review**: check the data before confirming.
3. **Save**: write changes to the database and display the result.

In steps 1 and 2, Web Flow renders a `view-state` and **waits for the user**. The HTTP request returning the page has ended, while the flow execution can still be stored by the repository to resume upon an event in a subsequent request.

```mermaid
sequenceDiagram
    participant U as User
    participant W as Spring Web Flow
    participant S as ProfileService
    participant DB as Database
    U->>W: Open edit screen
    W->>S: loadDraft(profileId)
    activate S
    S->>DB: SELECT profile in read transaction
    DB-->>S: Managed entity
    S-->>W: ProfileDraft (DTO)
    deactivate S
    W-->>U: Render form and end HTTP request
    Note over U,W: User enters data; no transaction kept open
    U->>W: Event next + valid form
    W-->>U: Render review screen
    Note over U,W: Flow waits for confirm event; still no open transaction
    U->>W: Event confirm
    W->>S: saveDraft(ProfileDraft)
    activate S
    S->>DB: SELECT entity + check version/permissions
    S->>DB: UPDATE and COMMIT transaction
    S-->>W: Saved profile ID
    deactivate S
    W-->>U: Complete flow
```

Three lifecycles to distinguish:

| Object/lifecycle | Managed by | How long does it last? |
| --- | --- | --- |
| **Flow execution** | Spring Web Flow and `FlowExecutionRepository` | Across requests while the flow is active, until it ends/expires/is evicted |
| **`flowScope`/`conversationScope`** | Web Flow scopes | Follows the corresponding flow or conversation lifecycle |
| **Transaction and transaction-scoped `EntityManager`** | Spring transaction manager and JPA | Typically only within a single transactional service call |

**Key takeaway:** Storing an object in `flowScope` via Web Flow **does not** extend a JPA transaction or keep the object in a managed state across HTTP requests. The repository stores flow navigation state; it does not replace a business data repository.

## 2. JPA entity lifecycle: how does managed differ from detached?

In JPA, an entity typically passes through these states:

| State | Explanation | Typical write behavior |
| --- | --- | --- |
| **New/transient** | Newly created object, not associated with a persistence context | Use `persist` to start managing it and insert into the database |
| **Managed** | Entity belongs to the current persistence context; changes are tracked by JPA (*dirty checking*) | Modify properties inside a transaction; JPA synchronizes on flush/commit |
| **Detached** | Entity was previously managed but no longer belongs to an active persistence context | Modifying Java properties does not automatically update the database |
| **Removed** | Entity is marked for deletion in the persistence context | JPA executes DELETE during flush/commit |

Example:

```java
@Transactional(readOnly = true)
public CustomerProfile loadProfile(Long id) {
    return entityManager.find(CustomerProfile.class, id);
}
```

Inside the transactional method, the object returned by `find` is normally **managed**. Once the method finishes and the transaction-scoped persistence context closes, that same Java object is normally **no longer managed**. If code stores it in `flowScope` and passes it to a subsequent request, it is a **detached entity** in typical usage.

```text
Request A                              Request B
────────────────────────────         ────────────────────────────
Service @Transactional                Service @Transactional
   │                                     │
   ├─ JPA load entity: managed           ├─ Receive object from flowScope
   │                                     │    (may already be detached)
   └─ Transaction ends                   ├─ Reload/reconcile in
         ↓                               │    new persistence context
     Entity is no longer managed         └─ Commit
```

Special persistence context configurations or *Open EntityManager in View* may alter parts of these details. However, **you should never design a flow assuming an entity stays continuously managed while the user thinks, fills out a form, or navigates across screens**.

### Why not keep a transaction open for the whole flow?

A flow can last minutes or longer. Keeping a database transaction open across user wait times tends to cause the application to:

- Hold connections and locks too long, exhausting the connection pool or blocking other requests.
- Increase the risk of timeouts, deadlocks, and data contention.
- Run into issues when users close tabs or sessions expire without completing the flow.
- Struggle to ensure the viewed data has not been modified by someone else during the wait.

A better design is **one or a few short transactions on service calls that need reads/writes**, ending before returning a view to wait for the user.

## 3. Preferred principle: persist through the service layer

The data path should be explicit:

```mermaid
flowchart LR
    A["Form in view-state"] --> B["Binding + validation"]
    B --> C["DTO in flowScope"]
    C --> D["Event confirm"]
    D --> E["Service @Transactional"]
    E --> F["Load entity + check permissions/version"]
    F --> G["Apply editable fields"]
    G --> H["Flush/COMMIT"]
    H --> I["Result and end-state"]
```

**The Web Flow layer** is responsible for rendering, receiving events, transitioning states, managing temporary drafts, and displaying errors. **The service layer** is responsible for business rules, authorization, transaction management, and persisting data. **The repository/JPA layer** is responsible for querying and synchronizing entities with the database.

Avoid placing `entityManager.persist(...)`, `entityManager.merge(...)`, SQL statements, or direct multi-table updates inside individual `view-state`s/controllers. When persistence logic lives in the service, you can reuse and test it independently of Web Flow.

### Two common approaches

| Approach | Stored in flow | Final write mechanism | Assessment |
| --- | --- | --- | --- |
| **Form/command DTO** | Simple object containing ID, version, and input fields | Service reloads managed entity, validates, and applies changes | **Preferred** for multi-request flows |
| **Detached JPA entity** | JPA entity loaded in a previous request | Service uses `merge` or reloads and copies allowed fields | Usable, but requires strict control over data, lazy loading, and concurrent updates |

DTOs cleanly separate UI data from persistence entities. They also prevent the binder from accidentally modifying internal fields such as `ownerId`, `approved`, `price`, or `role`.

## 4. Practical example: editing a profile with a DTO in `flowScope`

Suppose the application stores `CustomerProfile` in the database. Users are allowed to edit **display name** and **email** via a form, but cannot edit the ID, owner, or permissions.

### 4.1. Entity using JPA and version locking

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class CustomerProfile {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false, length = 120)
    private String displayName;

    @Column(nullable = false, length = 254)
    private String email;

    private Long ownerId;

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public String getDisplayName() { return displayName; }
    public String getEmail() { return email; }
    public Long getOwnerId() { return ownerId; }
    public void setDisplayName(String value) { this.displayName = value; }
    public void setEmail(String value) { this.email = value; }
}
```

`@Version` is JPA's **optimistic locking** mechanism: when updating the entity, the provider uses the version value to detect cases where the data was modified by another transaction. The version value needs to be carried in the draft so you know which version the user edited against.

### 4.2. DTO containing only data needed for the form

```java
import java.io.Serializable;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public class ProfileDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    // Metadata set by the service; never allow the form to edit it.
    private Long profileId;
    private Long expectedVersion;

    @NotBlank
    @Size(max = 120)
    private String displayName;

    @NotBlank
    @Email
    @Size(max = 254)
    private String email;

    public ProfileDraft() {}

    public ProfileDraft(Long id, Long version,
                        String displayName, String email) {
        this.profileId = id;
        this.expectedVersion = version;
        this.displayName = displayName;
        this.email = email;
    }

    public Long getProfileId() { return profileId; }
    public Long getExpectedVersion() { return expectedVersion; }
    public String getDisplayName() { return displayName; }
    public String getEmail() { return email; }
    public void setDisplayName(String value) { this.displayName = value; }
    public void setEmail(String value) { this.email = value; }
}
```

Here, `profileId` and `expectedVersion` are assigned when the service creates the DTO; the form **may only bind** the two fields `displayName` and `email`. In a real application, authenticate the user and verify ownership against the ID on the server, since any value from the URL or client can be forged.

A `Serializable` DTO is a practical choice when flow executions use Java serialization-based snapshots or are stored/replicated across sessions. It contains no `EntityManager`, Hibernate proxies, open connections, or streams. Live resource objects like those are unsuitable to store in flow scope.

### 4.3. Data repository

Example using Spring Data JPA:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerProfileRepository
        extends JpaRepository<CustomerProfile, Long> {
}
```

This is a **business data** repository. It is completely distinct from `FlowExecutionRepository`, which only stores flow execution state across requests.

### 4.4. Service opening a transaction per operation

```java
import java.util.Objects;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProfileFlowService {
    private final CustomerProfileRepository repository;
    private final ProfileAccessPolicy accessPolicy;

    public ProfileFlowService(CustomerProfileRepository repository,
                              ProfileAccessPolicy accessPolicy) {
        this.repository = repository;
        this.accessPolicy = accessPolicy;
    }

    @Transactional(readOnly = true)
    public ProfileDraft loadDraft(String rawProfileId) {
        Long id = parseProfileId(rawProfileId);
        CustomerProfile profile = repository.findById(id)
                .orElseThrow(ProfileNotFoundException::new);

        accessPolicy.requireEditPermission(profile);

        return new ProfileDraft(
                profile.getId(),
                profile.getVersion(),
                profile.getDisplayName(),
                profile.getEmail()
        );
    }

    @Transactional
    public Long saveDraft(ProfileDraft draft) {
        CustomerProfile managed = repository
                .findById(draft.getProfileId())
                .orElseThrow(ProfileNotFoundException::new);

        // Re-check permission at write time.
        accessPolicy.requireEditPermission(managed);

        // Detect if data changed while the user was filling out the form.
        if (!Objects.equals(managed.getVersion(),
                            draft.getExpectedVersion())) {
            throw new StaleProfileException();
        }

        validateBusinessRules(draft);

        // Apply only editable fields.
        managed.setDisplayName(draft.getDisplayName());
        managed.setEmail(draft.getEmail());

        // Entity is managed: JPA dirty checking syncs on flush/commit.
        // No need to merge a detached entity from flowScope.
        return managed.getId();
    }

    private Long parseProfileId(String raw) {
        try {
            long id = Long.parseLong(raw);
            if (id <= 0) throw new IllegalArgumentException();
            return id;
        } catch (RuntimeException ex) {
            throw new IllegalArgumentException("Invalid profile ID", ex);
        }
    }

    private void validateBusinessRules(ProfileDraft draft) {
        // Server-side business rules, e.g. whether the email is allowed.
        // Use Bean Validation in addition if the application requires it.
    }
}
```

`ProfileAccessPolicy`, `ProfileNotFoundException`, and `StaleProfileException` are **illustrative application-defined components**. In a real system, the access policy must be tied to the authenticated user; never treat an ID in the URL as proof of ownership.

Points to examine closely:

1. `loadDraft` creates the DTO inside a **read-only transaction** and returns simple values; do not let a managed entity escape and expect to use it in a subsequent request.
2. `saveDraft` opens a **new write transaction**, fetches the managed entity from the repository, and then checks permissions and version.
3. The service enforces an **updatable field allowlist**. `ownerId` has no setter in this flow and is not bound from the form.
4. After setters update the managed entity, JPA tracks changes and flushes/commits with the transaction. Calling `repository.save(managed)` merely to trigger dirty checking is unnecessary in this example.
5. If the transaction fails at flush/commit due to an optimistic lock, constraint, or database error, handle it in the flow's error orchestration layer according to application policy; **do not report save success before the transaction commits successfully**.

The example separates code snippets to focus on service responsibilities. It assumes Spring Data JPA, a transaction manager, Bean Validation (if needed), security, and the corresponding exceptions/app collaborators are already configured.

### 4.5. Flow XML only orchestrating steps

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <evaluate expression="profileFlowService.loadDraft(requestParameters.profileId)"
                  result="flowScope.profileDraft" />
    </on-start>

    <view-state id="editProfile"
                view="profile/edit"
                model="profileDraft">
        <binder>
            <binding property="displayName" required="true" />
            <binding property="email" required="true" />
        </binder>
        <transition on="next" to="reviewProfile" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="reviewProfile" view="profile/review">
        <transition on="back" to="editProfile" />
        <transition on="confirm" to="saveProfile" />
    </view-state>

    <action-state id="saveProfile">
        <evaluate expression="profileFlowService.saveDraft(profileDraft)"
                  result="flowScope.savedProfileId" />
        <transition on="success" to="completed" />
    </action-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

To run this example, the application must have `profileFlowService`, view resolution configured for `profile/edit` and `profile/review`, and the flow declared/initialized. `requestParameters.profileId` is request input and should be validated by the service. `on-start` runs only when the flow launches and retrieves the initial draft; transitions drive the journey afterward.

When the user clicks **Next**, Web Flow binds the allowed fields and performs validation according to the configured mechanism. If valid, the flow advances to `reviewProfile`; otherwise, the form is re-rendered with errors. `back` returns to the form with the DTO still in `flowScope`. `confirm` invokes the write service in a short transaction.

`@NotBlank` and `@Email` on the DTO take effect at the validation step when Bean Validation / a matching validator is integrated; these annotations **do not replace** business checks in the service.

**Handling save failures:** The XML above illustrates the happy path. If `saveDraft` throws `StaleProfileException`, an authorization error, a database constraint, or an optimistic-lock exception, there must be a flow/MVC exception-handling policy to guide the user to a conflict-resolution or error screen. Do not implicitly treat such exceptions as a `success` transition.

## 5. What is a detached entity and how is it handled?

Not every project starts with DTOs. An application might load an entity and hold it in `flowScope`:

```xml
<on-start>
    <evaluate expression="profileService.findProfile(requestParameters.profileId)"
              result="flowScope.profile" />
</on-start>

<view-state id="editProfile" model="profile">
    <transition on="confirm" to="persist" />
</view-state>
```

Suppose `findProfile(...)` runs in a read transaction and returns the entity from the service. When the next request processes `confirm`, `flowScope.profile` is normally **detached** from the current persistence context.

The following operations are **insufficient** to ensure the database is updated:

```java
CustomerProfile detached = ...;  // retrieved from an earlier flow request
detached.setDisplayName("New name");
// No managed persistence context is tracking this change.
```

### Option A: reload the entity and apply permitted fields

Inside a new service transaction:

```java
@Transactional
public void updateFromDetached(CustomerProfile detached) {
    CustomerProfile managed = repository.findById(detached.getId())
            .orElseThrow(ProfileNotFoundException::new);

    accessPolicy.requireEditPermission(managed);
    requireSameVersion(managed.getVersion(), detached.getVersion());

    managed.setDisplayName(detached.getDisplayName());
    managed.setEmail(detached.getEmail());
}
```

`requireSameVersion(...)` is an illustrative helper to reject edits based on a stale version. This approach resembles the DTO strategy: we **do not push the entire entity state from the client/flow into the persistence context**, and instead explicitly select which fields to update. Combine this with data validity checks before assigning values.

### Option B: use `EntityManager.merge(...)`

JPA provides the `merge` operation to **copy the state** of a detached entity onto a managed instance:

```java
@Transactional
public Long mergeProfile(CustomerProfile detached) {
    CustomerProfile managed = entityManager.merge(detached);
    return managed.getId();
}
```

Key points:

- `merge(detached)` **returns the managed object** in the current persistence context.
- **The passed-in `detached` object remains detached**; do not modify the old object expecting JPA to track changes.
- `merge` may copy more properties than intended, depending on mappings and object state. If a form omits fields, old/null values can cause unintended overwrites.
- JPA checks `@Version` during merge/flush/commit according to optimistic locking rules, but only if the mapping and version strategy are properly designed.
- Do not use `persist` as a substitute for `merge` on an already-existing entity; `persist` is meant for new entities and can fail on a detached object.

Because of these hazards, **DTO + reload managed entity + assign permitted fields** is the easier-to-control default in multi-step Web Flow journeys.

### Decision table

| Scenario | Preferred approach | Why? |
| --- | --- | --- |
| Editing a few fields from a form | DTO → service reloads entity → allowlist update | Prevents mass assignment and overwriting unrelated fields |
| Form spanning multiple `view-state`s | `Serializable` DTO in `flowScope` | Avoids holding large entities/proxies across snapshots |
| Detached entity produced by a legacy service | Reload + explicitly copy fields | Easier to enforce permissions and version checks |
| `merge` needed for a clear technical reason | `entityManager.merge(detached)` inside a transaction, use returned instance | Follows JPA lifecycle and manages versions |
| Brand-new object never persisted before | `persist` or `save` per business logic | Avoids confusing new entities with detached entities |
| Writing orders or payments | Transactional service + constraints/idempotency | Protects side effects against retries and double submits |

## 6. Where does `@Transactional` go, and how does rollback work?

In the Spring model, `@Transactional` should wrap **a complete business operation**, such as `saveDraft`, `confirmOrder`, or `reserveInventory`, rather than wrapping an entire multi-screen flow.

```java
@Service
public class OrderService {
    @Transactional
    public Long confirmOrder(CheckoutDraft draft) {
        // Verify permissions/pricing/inventory against current data.
        // Create order and update necessary tables in a single transaction.
        // Return order ID after the call is handled by the transaction interceptor.
        return orderId;
    }
}
```

In this example, `CheckoutDraft` is an application-defined command DTO; `orderId` is produced by implemented business logic. The transaction ends when the service call through the Spring proxy finishes and the transaction manager commits or rolls back.

Important rules:

1. **Spring-managed bean:** the call must pass through Spring's transaction mechanism. With standard Spring AOP proxies, a method calling another `@Transactional` method on the same object (*self-invocation*) may not trigger interception as expected.
2. **Default rollback:** with declarative transactions, Spring normally rolls back on `RuntimeException` and `Error`; checked exceptions do not automatically trigger rollback unless configured (for example, `rollbackFor`).
3. **Commit-time failure:** optimistic lock, unique constraint, or database errors may surface at flush/commit; the "success" UI path is valid only after the write operation commits cleanly.
4. **No transactions across views:** if a user abandons the flow, earlier read/write transactions have already closed; when the user clicks Confirm, the service starts a fresh transaction.
5. **Do not swallow exceptions and keep committing:** if business logic catches an exception that requires rollback, you must explicitly decide whether to rethrow, mark rollback-only, or handle via an appropriate transaction mechanism.

### Why is `repository.save(entity)` not always required?

When an entity is already **managed** inside a transaction, JPA dirty checking tracks changes:

```java
@Transactional
public void changeEmail(Long id, String newEmail) {
    CustomerProfile managed = repository.findById(id)
            .orElseThrow(ProfileNotFoundException::new);
    managed.setEmail(newEmail);
    // JPA synchronizes changes at flush/commit.
}
```

With Spring Data JPA, `save` remains a useful API for creating new entities or handling entities according to the repository contract, but it is **not a mandatory command to flush every change on a managed entity**. Conversely, `save` neither makes a business transaction survive across multiple requests nor prevents duplicate writes.

## 7. Preventing overwrites when someone else edits while the flow is open

Suppose:

```text
T0: User A opens the form, draft.expectedVersion = 7.
T1: User B updates the profile, database version becomes 8.
T2: User A clicks Confirm with data from version 7.
```

If the application overwrites unconditionally, B's newer data can be lost (*lost update*). This is a natural scenario in multi-step flows because of the wait time for user input.

With a DTO containing `expectedVersion`, the service can check:

```java
if (!Objects.equals(managed.getVersion(),
                    draft.getExpectedVersion())) {
    throw new StaleProfileException();
}
```

And `@Version` on the entity helps JPA detect concurrent changes even when two transactions start almost simultaneously.

```mermaid
sequenceDiagram
    participant A as User A
    participant B as User B
    participant DB as Database
    A->>DB: Read version 7
    B->>DB: Read version 7
    B->>DB: Write succeeds → version 8
    A->>DB: Attempt write based on version 7
    DB-->>A: Conflict / optimistic locking failure
    Note over A: Prompt to reload, compare, or re-enter in a controlled manner
```

When a conflict occurs, do not automatically "retry" by overwriting the latest version if the operation could lose someone else's changes. Appropriate options include:

- Displaying a notice that the data was updated by another session.
- Loading the latest version so the user can compare and re-apply permitted changes.
- For domains that support change merging, implementing merges **at the business-field level**, with auditing and explicit tests.

**Note:** `@Version` protects JPA versioned update paths. It does not replace database constraints or authorization, and can be bypassed by direct writes outside JPA if not designed consistently.

## 8. Lazy loading and object graphs in flow scope

A JPA entity can reference `LAZY` associations, for example:

```java
@Entity
class Order {
    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines;
}
```

If a service returns the entity and the transaction/persistence context closes, a view on a subsequent request trying to access `order.getLines()` can encounter a lazy initialization error. A detached object lacks the context needed to automatically load uninitialized associations.

Do not solve this by **keeping a transaction open from form display until the user clicks Confirm**, or keeping an `EntityManager` in session/flow scope.

A better approach:

```java
@Transactional(readOnly = true)
public OrderReviewDto loadReview(Long orderId) {
    Order order = repository.findById(orderId)
            .orElseThrow(OrderNotFoundException::new);

    // Fetch exactly the data the screen needs within the transaction:
    return reviewMapper.toDto(order);
}
```

When collections are needed, the service can use projections, fetch joins, or `@EntityGraph` appropriately to load the required display data. Avoid loading the entire object graph just "in case" of lazy loading; doing so bloats snapshots and slows requests.

A flow with `subflow-state` also does not keep entities managed automatically. The subflow can receive **DTOs or IDs** from the parent flow, and service calls within the subflow should manage their own transaction boundaries accordingly.

## 9. Saving temporary drafts and persisting durable business data are two different tasks

`flowScope` is suited for **in-progress interaction state**. However, it is not durable storage:

| Need | Suitable storage | Notes |
| --- | --- | --- |
| Passing form data from entry to review | DTO in `flowScope` | Exists while the flow is alive |
| Sharing data between parent flow and subflow | DTO/ID via input-output, appropriate scope | Avoid large entities/proxies |
| Restoring a draft after HTTP session expires | Business database/cache with draft ID | Has its own expiration policy and authorization |
| Saving official record after Confirm | `@Transactional` service + database | Validation, authorization, concurrency |
| Saving flow state to resume requests | `FlowExecutionRepository` | Does not equal durable draft persistence |
| Storing large uploaded files | File/object storage outside the flow | Keep metadata/file ID in the flow |

For long checkouts, it is sometimes necessary to save a **durable draft** at each step. In that case, explicitly model a `DRAFT` status record in the database and invoke a service to update the draft in a short transaction. At the Confirm step, the service transitions the record to `CONFIRMED` according to business rules. Each step still has its own transaction; if a step fails, design retries/compensation or an appropriate recovery process.

You cannot use the rollback of a transaction committed in an earlier step to "undo" changes minutes later. When a process spans multiple systems, think in terms of a **business workflow with compensating steps**, rather than assuming a single database transaction spans every screen.

## 10. Binding, validation, and security when persisting

Because forms submit data from the client, you should not bind every field of a JPA entity directly and `merge` the whole object.

For example, a forged HTTP request might include:

```text
displayName=Lan
email=lan@example.com
ownerId=123
approved=true
```

If the binder allows modifying all fields and the service merges the entity without checks, server-owned data can be altered without authorization.

Solution in the example:

```xml
<binder>
    <binding property="displayName" required="true" />
    <binding property="email" required="true" />
</binder>
```

Combined with:

- The DTO providing setters only for screen-editable fields.
- Bean Validation for syntax and simple constraints.
- Server-side business checks inside the `saveDraft` transaction.
- Permission checks on the entity **reloaded from the database** upon save.
- Application-configured CSRF protection, session authentication, and authorization rules.

Do not check permissions only in `loadDraft`: while the user has the form open, account status or record ownership may change. The service must re-verify before committing.

## 11. Duplicate Confirm events and idempotency

A user may click a button twice, a browser may retry a request, or network issues may leave the client unaware that the first save succeeded. Although Spring Web Flow has locking and flow execution management mechanisms, **do not rely on the flow execution key as an exactly-once guarantee** for business operations such as creating orders or charging payments.

Example with order creation:

```text
Confirm request #1 → create Order 847 → commit
Response is lost
Confirm request #2 → user retries
```

If the service creates a new Order on every call without duplicate protection, the system can generate Order 848.

The solution belongs at the business layer:

1. Use a stable **business operation key** or `draftId` for the confirmation action.
2. Place an appropriate unique constraint in the database.
3. Inside the service transaction, check confirmation state and produce side effects only once per business key.
4. If the same already-completed key arrives again, return the existing result instead of creating another record.

When integrating payments or external systems, apply idempotency/compensation mechanisms suited to the provider and business design. A local JPA transaction does not automatically cover an external non-database service.

## 12. Error handling and flow recovery after service failure

Common failures during the save step:

| Error | Common cause | Handling approach |
| --- | --- | --- |
| **Validation failed** | Malformed email or missing required field | Re-render the form; preserve DTO and field errors |
| **Business rule rejected** | Email disallowed, profile status no longer valid | Explain the error, allow editing or cancelling |
| **Access denied** | User lacks write permission for the record | Reject; never trust form input as proof of permission |
| **Optimistic lock conflict** | Record changed since the form was opened | Load new version, compare, and resolve conflict |
| **Unique constraint** | Duplicate email or constraint violation | Report business error after transaction rollback |
| **Database unavailable** | Connection drop/timeout | Roll back, allow controlled retry without duplicate side effects |
| **Flow/session expired** | Execution no longer in repository | Start a new flow or restore a durable draft |
| **Lazy initialization** | View accesses uninitialized relation on detached entity | Switch to a service-prepared DTO/projection |

In particular, **a transaction commit failure does not mean the flow should proceed straight to a successful `end-state`**. The recovery path can be an error view-state allowing reload or an integration-layer exception handler. Never infinitely retry a transaction that failed due to an optimistic-lock conflict without user input.

When an error occurs after an external non-database side effect has succeeded (such as calling a shipping API), persist the business state and apply idempotent retry or compensation; a JPA rollback does not automatically reverse external side effects.

## 13. Testing the right data and transaction boundaries

Testing only that the state transitions from `editProfile` to `reviewProfile` is not enough to prove data persistence works properly. Include these test groups:

| Test layer | Scenario | Expectation |
| --- | --- | --- |
| **Flow-state** | `next` with valid form | Transitions to `reviewProfile`; `ProfileDraft` remains in `flowScope` |
| **Binding** | Client sends extra `ownerId`/`profileId` | Fields outside the binder list are not updated |
| **Validation** | Empty or malformed email | Not saved; form displays errors |
| **Service + JPA** | `saveDraft` with current version | Only the two allowed fields change; version increments on update |
| **Service + JPA** | `saveDraft` with stale version | Rejected; newer data is not overwritten |
| **Security** | User alters ID or loses permission between steps | Service rejects at save time |
| **Transaction** | Database constraint or write exception | Transaction rolls back per contract; does not return success |
| **Detached entity** | Load entity in transaction A, edit after detaching | Not automatically persisted without merge/reload in transaction B |
| **Session/snapshot** | Flow resumes across multiple requests | DTO retains data without depending on the old EntityManager |
| **Idempotency** | Duplicate Confirm submission | Does not create two records/payments for one operation key |

Sketch of a service test with Spring Boot/Spring Data JPA:

```java
@Test
void staleDraftMustNotOverwriteNewerProfile() {
    ProfileDraft oldDraft = service.loadDraft("42");

    // Simulate another transaction modifying the same entity.
    anotherService.changeDisplayName(42L, "Updated name");

    oldDraft.setDisplayName("Name from stale form");

    assertThrows(StaleProfileException.class,
            () -> service.saveDraft(oldDraft));
}
```

This is **test pseudocode**: `anotherService`, fixture ID `42`, and the exception types are supplied by your project. When implementing real tests, ensure the change in `anotherService` **has committed in a separate transaction** before running `saveDraft`; otherwise the test may fail to simulate a conflict. Do not annotate the entire test with a single transaction wrapping both branches and assume they behave like two independent sessions.

Additionally, testing at flush/commit lets you observe `@Version` conflicts detected by JPA across two concurrent transactions, because a manual version comparison only covers cases where the version changed **before** the service loaded the entity.

## 14. Misconceptions to avoid

**"Putting an entity in `flowScope` keeps it managed."** False under standard transaction-scoped persistence contexts: flow scope holds objects across requests, whereas the persistence context closes when the transaction ends.

**"Keeping the JPA transaction open across the whole flow guarantees no lost data."** This usually holds connections/locks for too long and hurts scalability; controlling conflicts with versions and short transactions is more suitable.

**"Simply calling `merge` makes every form safe."** `merge` copies detached entity state; it does not automatically replace field allowlists, authorization, validation, or business rules.

**"Once `merge` is called, the input object immediately becomes managed."** False: JPA returns the **managed instance**; the object passed in remains detached.

**"Having `@Version` means no permission checks or duplicate-submit handling are needed."** `@Version` supports optimistic locking; authorization and idempotency are separate concerns.

**"If the transaction rolls back, all external side effects roll back too."** A JPA transaction controls only resources enlisted in that transaction; external API calls require their own consistency policy.

**"`FlowExecutionRepository` is a Spring Data repository."** The two repository types serve different roles: one stores flow executions, while the other accesses business data.

## 15. Hands-on exercise

You are implementing a shipping address update flow:

```text
editAddress → reviewAddress → confirmChange → completed
```

In the database, the `ShippingAddress` entity has `id`, `version`, `recipient`, `phone`, `street`, `customerId`, and `verified`. Users may edit `recipient`, `phone`, and `street`, but may not edit `customerId` or `verified`.

Design:

1. An `AddressDraft` containing ID, version, and the three user-editable fields; ensure it is suitable for storage in flow scope.
2. A `loadDraft(id)` service method reading the entity in a read-only transaction, checking permissions, and returning the DTO.
3. A `confirmChange(draft)` service method running in a write transaction, reloading the managed entity, checking permissions/version, and assigning only the three valid fields.
4. A `view-state` binding strictly those three fields; `reviewAddress` read-only display; and an `action-state` calling the service on the `confirm` event.
5. Error handling when someone else edits the address between `editAddress` and `confirmChange`.
6. Tests verifying that the `verified` field cannot be modified by a forged request and that a stale draft version does not overwrite a newer record.

**Self-check guide:** The DTO is created in the service, `customerId` and `verified` exist only on the server-controlled entity, `@Version` resides on the entity, permissions are re-checked inside the write transaction, and no transaction stays open while the user views the form.

## 16. Summary

In Spring Web Flow, **a flow execution can span multiple requests**, whereas **a JPA transaction should be scoped tightly to each service operation**. Consequently, an entity retrieved in the first step may already be detached by the final step; modifying it directly will not automatically update the database. The most controllable design for most multi-step forms is:

```text
view-state form entry
    → DTO in flowScope
    → view-state review
    → event confirm
    → service @Transactional
    → load managed entity + check permissions/version
    → update only permitted fields
    → commit
    → end-state
```

When you must work with detached entities, remember that `merge` returns a new managed instance, restrict which fields may be copied, and protect concurrent data using optimistic locking. Data that must outlive a session or persist long-term must be stored separately in the business layer; `flowScope` and `FlowExecutionRepository` exist solely to manage web journey navigation.

### References

- [Spring Web Flow Reference Guide](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/) — flow execution, states, scopes, data binding, and application-layer integration.
- [Spring Framework Reference — Declarative Annotation-based Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html) — `@Transactional`, transaction proxies, and rollback.
- [Spring Data JPA Reference — Persisting Entities](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html) — distinguishing `persist` and `merge` in entity persistence.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — persistence context, entity lifecycle, `merge`, and optimistic locking.
