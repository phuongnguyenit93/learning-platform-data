# Passing objects vs. passing identifiers across flow boundaries

When a flow invokes a subflow, the parent flow must supply data so the subflow can do its job. Two common approaches exist: passing an existing object from flow scope directly, or passing only an identifier and letting the subflow load the required data itself. Which option you choose affects data ownership, mutability, consistency, security, and testing.

In the **SPRING_WEB_FLOW** module, we use states, events, transitions, and subflows to model multi-step web journeys, combining form binding, validation, scopes, and Spring MVC. This lesson focuses on the data contract at the flow boundary: when to pass an object, when to pass an ID, how to declare inputs/outputs, and how to avoid unintended shared state.

## 1. A flow boundary is a data contract boundary

Suppose a reservation workflow has a parent flow coordinating steps: choosing a service, entering details, verifying, and confirming. The entry step is extracted into a subflow `bookingEditor`. The parent flow may already hold a `booking` object in flow scope and need to pass that data into the subflow.

A subflow should not implicitly depend on all of the parent flow's internal state. Instead, the parent flow and subflow communicate through an explicit contract:

- **Input** defines what data the subflow needs to start.
- **Output** defines what data the subflow returns upon completion.
- **Ending event** indicates which outcome the subflow reached, such as `bookingSaved` or `bookingCancelled`.

This contract lets parent and child flows evolve internally with minimal mutual impact. It also clarifies what data is shared, who is responsible for loading it, and who is allowed to mutate it.

## 2. Two options: passing an object vs. passing an ID

| Criterion | Passing an object | Passing an ID |
|---|---|---|
| Data crossing the boundary | Existing object or DTO | Resource identifier key |
| Where data is loaded | Parent flow prepares and hands it off | Subflow calls a service/repository to load |
| Data freshness | Depends on when the object was created or loaded | Can load the latest state when the subflow starts |
| Shared mutations | May share the same object reference within an execution | Subflow usually operates on separately loaded data |
| Data volume | Can be large if the object has many associations | Small, typically just an ID |
| Coupling | Subflow depends on the object's type and structure | Subflow depends on the ID contract and loading service |
| Best fit | Small DTO, pre-built data needed immediately | Durable entity, data needing fresh load or permission checks |

No single option fits every flow. Choose based on the subflow's purpose and data lifecycle.

### Passing an object

Passing an object fits when the parent flow has already prepared a small DTO, that data is exactly what the subflow needs to work on, and both live in the same application. For example, the parent creates a `BookingDraft` from user inputs and passes the draft to a subflow for display and editing.

The benefit is avoiding an extra query just to reload data you already have. The subflow can bind forms directly to the object and return the updated data.

However, the object may be a shared reference. If both parent and subflow hold the same reference, mutations inside the subflow can become visible to the parent. Never rely on this implicit sharing as an output contract. Specify clearly which data the subflow may modify and what result it returns when finished.

### Passing an ID

Passing an ID fits when the data belongs to a durable record that could be changed by other users or processes, or when access permissions must be checked when the subflow starts. The subflow receives the ID, calls a service to load the record, and works with current state.

This reduces data crossing the boundary, avoids carrying stale objects, and creates a central point to verify whether the user is authorized to act on the resource. In exchange, the subflow depends on the loading service and must handle cases where the record does not exist, was deleted, or is no longer accessible.

## 3. Declaring inputs when passing an object into a subflow

Suppose the parent flow already has a `BookingDraft` in `flowScope.bookingDraft`. Pass it into the subflow:

~~~xml
<subflow-state id="editBooking" subflow="bookingEditor">
    <input name="bookingDraft" value="flowScope.bookingDraft" />

    <transition on="bookingSaved" to="reviewBooking">
        <set name="flowScope.bookingDraft"
             value="currentEvent.attributes.bookingDraft" />
    </transition>

    <transition on="bookingCancelled" to="bookingOverview" />
</subflow-state>
~~~

In the subflow's definition, declare an input with the same name:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="editDetails">

    <input name="bookingDraft" />

    <view-state id="editDetails" view="editBooking">
        <transition on="save" to="saveDraft" />
        <transition on="cancel" to="bookingCancelled" />
    </view-state>

    <action-state id="saveDraft">
        <evaluate expression="bookingDraftAction.validateAndPrepare(flowScope.bookingDraft)" />
        <transition on="success" to="bookingSaved" />
        <transition on="invalid" to="editDetails" />
    </action-state>

    <end-state id="bookingSaved">
        <output name="bookingDraft" value="flowScope.bookingDraft" />
    </end-state>

    <end-state id="bookingCancelled" />
</flow>
~~~

This example illustrates passing an object into a flow and returning an object via output. In a real application, action expressions must reference actual beans and variables declared in flow scope. Check input/output contracts and syntax for your project's Spring Web Flow version.

Read the data flow as follows:

1. The parent flow reads the object from `flowScope.bookingDraft`.
2. The `input` mapping delivers that value into the subflow's `bookingDraft` input.
3. The subflow uses the data during the editing journey.
4. On successful save, end-state `bookingSaved` exports output `bookingDraft`.
5. The parent flow receives the output on the ending event and updates its scope via explicit mapping.

If the subflow is cancelled, the parent receives event `bookingCancelled` and can ignore edited outputs. That is why you should distinguish a successful save outcome from a cancellation outcome.

## 4. Declaring inputs when passing only an ID

If the parent only needs to pass a booking identifier, the subflow input is `bookingId`:

~~~xml
<subflow-state id="editBooking" subflow="bookingEditor">
    <input name="bookingId" value="flowScope.bookingId" />

    <transition on="bookingSaved" to="showBooking">
        <set name="flowScope.savedBookingId"
             value="currentEvent.attributes.bookingId" />
    </transition>

    <transition on="bookingNotFound" to="bookingOverview" />
    <transition on="bookingCancelled" to="bookingOverview" />
</subflow-state>
~~~

The subflow declares the input and loads the data via a service:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="loadBooking">

    <input name="bookingId" />

    <action-state id="loadBooking">
        <evaluate expression="bookingLoader.load(flowScope.bookingId)" />

        <transition on="loaded" to="editDetails" />
        <transition on="notFound" to="bookingNotFound" />
        <transition on="forbidden" to="bookingNotFound" />
    </action-state>

    <view-state id="editDetails" view="editBooking">
        <transition on="save" to="saveBooking" />
        <transition on="cancel" to="bookingCancelled" />
    </view-state>

    <action-state id="saveBooking">
        <evaluate expression="bookingUpdater.update(flowScope.booking)" />
        <transition on="saved" to="bookingSaved" />
        <transition on="conflict" to="editConflict" />
        <transition on="invalid" to="editDetails" />
    </action-state>

    <view-state id="editConflict" view="editConflict">
        <transition on="reload" to="loadBooking" />
        <transition on="cancel" to="bookingCancelled" />
    </view-state>

    <end-state id="bookingSaved">
        <output name="bookingId" value="flowScope.booking.id" />
    </end-state>

    <end-state id="bookingNotFound" />
    <end-state id="bookingCancelled" />
</flow>
~~~

In this example, `bookingLoader.load` and `bookingUpdater.update` are actions returning Events with IDs such as `loaded`, `notFound`, `forbidden`, `saved`, `conflict`, or `invalid`. The loading action must place the loaded object into `flowScope.booking` upon success. When the record is missing or the user lacks permission, the example routes both to the same `bookingNotFound` end-state to avoid leaking resource existence. These states and beans are illustrative; applications must implement them according to real services and security policies.

If the service throws exceptions rather than returning events for not-found or forbidden cases, the flow needs matching exception handling. The essential point is clearly separating missing records, unauthorized actions, and technical failures.

## 5. Returning outputs explicitly

Outputs are the data a subflow publishes when finishing. The parent flow can use those outputs to continue the journey without knowing how the subflow processed data internally.

For example, the subflow returns only the ID of the saved record:

~~~xml
<end-state id="saved">
    <output name="bookingId" value="flowScope.booking.id" />
</end-state>
~~~

The parent flow maps the output value from the ending event into its own scope:

~~~xml
<subflow-state id="editBooking" subflow="bookingEditor">
    <input name="bookingId" value="flowScope.bookingId" />

    <transition on="saved" to="showBooking">
        <set name="flowScope.bookingId"
             value="currentEvent.attributes.bookingId" />
    </transition>
</subflow-state>
~~~

In this example, the ending event and the output are two distinct things:

- Event `saved` describes the business outcome of the subflow.
- Output `bookingId` carries the data the parent needs to proceed.

If the parent needs to display the latest details, it can use that ID to call a service and reload the record. This keeps the output contract small and avoids passing an entire entity graph across the flow boundary.

When returning an object output, clarify whether the parent flow is allowed to retain and mutate it further. If an output is a read-only result DTO, document that constraint in the contract so one flow does not accidentally mutate data another flow uses.

## 6. Is a passed object an independent copy?

When passing an object within the same flow execution, mapping usually transfers the object value via expression without automatically creating a deep copy. Therefore, if two scopes hold references to the same mutable object, mutations to that object can be observed in both places.

Example:

~~~java
BookingDraft draft = new BookingDraft();
draft.setCustomerName("An");

// Subflow receives this exact draft object.
BookingDraft receivedBySubflow = draft;

receivedBySubflow.setCustomerName("Binh");

// draft also observes the change because both share the reference.
~~~

This illustrates Java reference semantics. In Spring Web Flow, execution persistence and restoration details also depend on the repository and how the application stores state. Never assume an object preserves the exact same identity after snapshot persistence, restoration, or running in a distributed environment.

If you need to isolate mutations, create an explicit copy before passing it:

~~~java
BookingDraft editableCopy = bookingDraft.copy();
~~~

Or use a constructor/copy mapper to build a separate DTO:

~~~java
BookingEditForm form = new BookingEditForm(
    booking.getCustomerName(),
    booking.getStartDate(),
    booking.getEndDate()
);
~~~

The subflow edits the DTO. When the user saves, the service validates and applies allowed fields onto the entity inside a transaction. If the user cancels, discard the DTO without needing to roll back the original entity.

Avoid using arbitrary serialization/deserialization to clone entities with complex associations. That can accidentally copy unneeded data, produce bloated object graphs, or break proxy and persistence semantics. Use a DTO or copy constructor with explicitly selected fields.

## 7. Choosing object, DTO, or ID by scenario

There are three practical choices, not just two:

1. **Domain object/entity:** use when the subflow must work with a domain object inside the same application with clear ownership and update rules. Be careful with persistence-managed entities, lazy relationships, and stale state.
2. **DTO/command object:** use when the subflow needs data to display or edit without needing the whole entity. DTOs limit exposed fields and prevent mutating shared entities directly.
3. **ID:** use when the subflow should load data itself, needs the freshest state, must check permissions, or only needs a reference to a durable resource.

| Scenario | Option to consider | Reason |
|---|---|---|
| Subflow edits a few fields of a newly created draft | DTO or object copy | Isolates changes before confirmation |
| Subflow needs current data of a saved order | ID | Loads freshest state and enforces permissions |
| Parent and subflow operate on a small object within one journey | Object if ownership is clear | Avoids redundant reloads |
| Subflow is reused across multiple workflows | ID or stable DTO | Reduces coupling to parent internal structures |
| Large data with many lazy relationships | ID | Avoids carrying an entire object graph across flows |
| Integrating with remote services or async processing | ID or message DTO | Cannot rely on in-memory object references |

If the data is a JPA/Hibernate entity, passing it across states or subflows can trigger detached entity issues, lazy loading outside transactions, and overwriting newer data with stale state. Typically it is better to pass an ID, load the entity in a service transaction, and copy needed fields to a DTO for form binding.

## 8. Checking consistency and update conflicts

Passing an ID lets the subflow load fresh data at startup, yet another user may still update the record while the current user is editing. Thus an ID alone does not solve concurrency.

A common approach is optimistic locking using a version field:

~~~java
@Entity
public class Booking {

    @Id
    private Long id;

    @Version
    private long version;

    private String customerName;

    // Getters and setters
}
~~~

When loading the record, the service captures the current version in the DTO:

~~~java
public BookingEditForm loadForEditing(Long bookingId) {
    Booking booking = repository.findById(bookingId)
        .orElseThrow(BookingNotFoundException::new);

    authorizationService.checkCanEdit(booking);

    return new BookingEditForm(
        booking.getId(),
        booking.getVersion(),
        booking.getCustomerName()
    );
}
~~~

When saving, the service verifies the version and applies changes:

~~~java
public void update(BookingEditForm form) {
    Booking booking = repository.findById(form.getId())
        .orElseThrow(BookingNotFoundException::new);

    authorizationService.checkCanEdit(booking);

    if (booking.getVersion() != form.getVersion()) {
        throw new BookingConflictException();
    }

    booking.setCustomerName(form.getCustomerName());
}
~~~

This is an illustrative example; in a real application, ensure the version check and update happen inside the same transaction to prevent race conditions. When using JPA `@Version`, you can rely on the persistence provider's optimistic locking and handle `OptimisticLockException` or its translated equivalent.

On conflict, the subflow should transition to a state explaining that the data changed and prompting the user to reload or compare before overwriting. Never silently overwrite newer updates with stale data.

## 9. Security when passing IDs or objects

An ID is not proof that a user is allowed to access a resource. A user might tamper with parameters, submit another record's ID, or reuse an old execution key. Therefore, the service loading the data must enforce authorization against the current principal.

Similarly, an object passed from a parent flow is not automatically trustworthy. It may have come from user forms, grown stale, or been altered earlier in the flow. Before executing sensitive operations, the service must still validate business rules and permissions.

Key principles:

- Pass only the fields the subflow genuinely needs across the flow boundary.
- Never put passwords, access tokens, or credentials inside flow objects.
- When receiving an ID, load the record through a service that verifies ownership/action permissions.
- Never trust sensitive fields inside a DTO such as `ownerId`, `role`, or `price` if users can submit them from forms.
- Use an allowlist of editable fields; never bind an entire entity directly.
- Re-verify business state at write time, even if it was already checked when the subflow started.

Flow input is an application data-passing mechanism, not a security boundary. Security boundaries remain authentication, authorization, and business validation in the service layer.

## 10. Persistence of objects in a flow execution

Spring Web Flow can save execution snapshots to restore flows across requests. If the application uses a repository or deployment environment requiring serialization, objects in flow scope must be compatible with that storage mechanism.

In particular, avoid placing into scope:

- Open connections, streams, or system resources.
- Oversized entity graphs or proxies tied to a persistence context.
- Objects holding references to services, requests, or the servlet container.
- Non-serializable objects under repositories that require serialization.
- Sensitive data unnecessary for subsequent steps.

If data must survive across multiple requests, prefer small DTOs with stable structure containing only essential values. For external resources, store an ID or reloadable handle; open and close resources within a short action rather than holding them in flow scope.

Even with session-backed execution repositories, objects must still have clean lifecycles and hold no open resources. In clustered environments or persistent repositories, verify serialization requirements, class compatibility, and recovery across application deployments.

## 11. Testing input/output contracts

Tests across flow boundaries should verify inputs, outputs, and data ownership.

| Scenario | What to verify |
|---|---|
| Pass valid object | Subflow receives the exact required data |
| Subflow edits a DTO copy | Parent sees changes only when outputs are returned and mapped |
| Subflow cancelled | Parent does not apply uncommitted changes |
| Pass nonexistent ID | Subflow transitions to the appropriate not-found branch |
| User lacks permission for ID | Service denies access without leaking unauthorized data |
| Data changes during editing | Version conflict is detected and handled |
| Missing output | Parent handles it or required-output contract is enforced |
| Execution restored | Scoped objects restore cleanly under the configured repository |

At the unit level, test services for loading data, checking permissions, and updating versions. At the flow level, launch the parent flow, pass input into the subflow, trigger ending events, and assert the outputs the parent receives. When using DTO copies, verify cancellation leaves original data untouched.

An important test mutates the object inside the subflow and ends with a cancel event: the parent flow must retain its previous data. Then run again with a successful save event and verify only allowed fields are applied.

## 12. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Passing an entire entity graph into a subflow | Heavy scope, persistence coupling, and lazy-loading failures | Pass an ID or minimal DTO |
| Assuming input objects are cloned automatically | Subflow edits can mutate parent objects | Make an explicit copy when isolation is needed |
| Passing an ID without permission checks | Users can access other users' resources | Enforce authorization in services on load and update |
| Returning an entire entity via output | Parent couples to subflow's internal structure | Return an ID or small result DTO |
| Subflow mutates object without an output contract | Outcome relies on implicit reference sharing | Declare explicit outputs and mappings |
| Overwriting newer state with a stale entity | Lost updates from concurrent users | Use version / optimistic locking |
| Putting services or connections in flow scope | Hard to serialize and restore executions | Store data only; obtain Spring beans and manage resources per action |
| Binding all entity fields directly | Users can modify sensitive fields | Use DTOs and an editable field allowlist |

## 13. Practice exercise: extracting a booking-edit subflow

Build a parent flow managing bookings and a `bookingEditor` subflow to edit details.

1. In the parent flow, have `bookingId` and invoke subflow `bookingEditor`.
2. First, implement the pass-by-ID version: the subflow receives `bookingId`, loads data via a service, and enforces permissions.
3. Create a `BookingEditForm` DTO containing only user-editable fields and a version field.
4. On save, the service verifies the version and updates the entity in a transaction.
5. The subflow returns output `bookingId` and event `saved` upon success.
6. When the user cancels, the subflow ends with event `cancelled` without updating the entity.
7. Write tests proving data remains unchanged on cancellation.
8. Also build a pass-by-DTO version from the parent flow to compare database load counts and mutation management.
9. Open two edit flows for the same record, save from the first, then try saving from the second to observe optimistic locking.
10. Try passing an ID not owned by the current user and verify the service denies access.

After completing the exercise, answer for yourself:

- When does passing an object simplify a subflow?
- Why does object mapping not equate to a deep copy?
- At what point does passing an ID help verify data and access permissions?
- How does a DTO differ from an entity when used for form binding?
- Why is a version needed when users can edit the same record concurrently?
- Should a subflow return the entire object or only the data the parent needs?

## 14. Key takeaways

The boundary between a parent flow and a subflow requires an explicit input/output contract. Passing an object works well when data is small, already prepared, and mutation ownership is clear. Passing an ID works well when the subflow must load current state, check permissions, or needs only a reference to a durable resource. DTOs are a great fit when a subflow needs data to display and edit without touching entities directly.

Never rely on implicit object sharing or assume inputs are copied automatically. Map outputs explicitly, enforce permissions in services, handle update conflicts, and keep only essential data in flow scope. These practices make flows in **SPRING_WEB_FLOW** reusable, independently testable, and safe across data boundaries.
