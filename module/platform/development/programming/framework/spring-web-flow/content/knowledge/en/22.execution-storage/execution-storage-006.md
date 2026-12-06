# `Serializable` and Object Graphs Stored with Executions

In **Spring Web Flow**, a journey such as booking a room, registering an account, or processing an order can pause on one screen and resume across multiple HTTP requests. To resume at the right step, Web Flow must persist the state of that run: which state the flow is in, what data has been entered, which child flows are active, and what metadata is needed to process the next event.

`FlowExecution` represents the runtime state of a flow run. When the repository saves an execution or creates a snapshot, runtime data must be preserved so a subsequent request can restore and continue it. With the default mechanism based on Java serialization, objects stored in scopes that survive across requests must be serializable. This requirement applies to the **entire reachable object graph**, not just the outermost class.

This lesson in the **Execution Storage** chapter focuses on what `Serializable` means, which objects may appear in an execution graph, how each scope participates in storage, causes of `NotSerializableException`, designing small and stable DTOs, impacts of class changes during deployment, and serialize/restore testing through a real repository.

## 1. Why Does a Flow Execution Need to Be Stored?

Suppose a user is going through a room booking workflow:

1. Open the booking flow.
2. Enter arrival date, guest count, and contact details.
3. Advance to the review screen.
4. Go back to edit the guest count.
5. Confirm and complete.

Each time the user submits a request, Web Flow resumes an existing execution. If the server cannot preserve data from earlier steps, the flow will not know where the user is or what they entered.

A paused execution may contain:

- Flow definition and active flow session/state.
- Flow variables declared via the `var` element.
- Values in `flowScope`, `viewScope`, and `flashScope`.
- Data in `conversationScope` stored per conversation/session.
- The stack of flow sessions when a parent flow has called a subflow.
- Other attributes or runtime metadata placed into the snapshot by the implementation/repository.

When the execution is restored, Web Flow must reconstruct runtime state and reconnect it to registered flow definitions. Therefore, **a flow definition in the registry and an execution's data are two separate things**: XML describes the workflow; the execution holds one user's specific progress.

```mermaid
flowchart TD
    A["HTTP request: user sends event"] --> B["FlowExecutor resumes execution"]
    B --> C["FlowExecutionRepository"]
    C --> D["Read snapshot by FlowExecutionKey"]
    D --> E["Restore FlowExecution"]
    E --> F["Resume state and process event"]
    F --> G["Flow pauses at new state"]
    G --> H["Save new execution/snapshot"]
    H --> I["Return URL or response to browser"]
```

This is the high-level lifecycle. The specific repository decides whether executions are stored in the session, memory, or another backend; the snapshot factory decides how snapshots are created.

## 2. What Does `FlowExecutionRepository` Save and Restore?

`FlowExecutionRepository` is the subsystem responsible for saving, restoring, and removing flow executions launched by the application. An execution is indexed by a `FlowExecutionKey`.

| Operation | Meaning |
| --- | --- |
| `putFlowExecution(execution)` | Saves or updates the state of an active, paused execution |
| `getFlowExecution(key)` | Restores the execution matching the key to continue |
| `removeFlowExecution(execution)` | Removes the execution when the flow ends |
| `getLock(key)` | Acquires a lock to operate safely on the specified execution |

The repository contract requires callers to acquire a lock before reading/writing an execution by key and release the lock afterward. When using the standard `FlowExecutor`, the engine orchestrates this cycle; if implementing a custom repository, you must uphold the locking contract so two concurrent requests cannot corrupt the same execution.

### `FlowExecutionImpl` and Java Serialization

The default implementation `FlowExecutionImpl` implements `Externalizable` and `Serializable`. The API docs note it can be stored in an HTTP session or another persistent store such as a file or database. After deserialization, `FlowExecutionImplFactory` is used to restore the execution to a resumable state.

That **does not mean every object placed into the flow by the application is automatically serializable**. The execution root may be serializable, yet an object inside `flowScope` holding an `InputStream` or a field referencing a servlet request will still cause the entire snapshot to fail.

### Snapshots and History

Some repositories create snapshots to support navigating back to earlier states. `SerializedFlowExecutionSnapshot` is a snapshot implementation based on Java serialization. Other snapshot implementations may retain executions differently; thus you should distinguish:

- `FlowExecution` is the runtime state to save/restore.
- `FlowExecutionRepository` manages storage and keys.
- `FlowExecutionSnapshotFactory` creates snapshots according to the configured strategy.
- `SerializedFlowExecutionSnapshot` is one concrete snapshot form using Java serialization.

Do not assume every repository type or configuration serializes identically simply because `FlowExecutionImpl` supports `Serializable`.

## 3. `Serializable` Applies to the Object Graph, Not Just the Root Class

Suppose the flow stores an object:

```java
public class BookingDraft implements Serializable {
    private Long bookingId;
    private List<GuestDraft> guests;
}
```

`BookingDraft` implements `Serializable`, but that alone is not enough. When the serializer traverses `guests`, it continues serializing the list and each element. If a `GuestDraft` or an object deeper in the graph is not serializable, serialization can fail.

```mermaid
flowchart TD
    A["FlowExecution"] --> B["flowScope.bookingDraft"]
    B --> C["BookingDraft implements Serializable"]
    C --> D["List<GuestDraft> guests"]
    D --> E["GuestDraft implements Serializable"]
    E --> F["LocalDate arrivalDate"]
    E --> G["NonSerializableAttachment"]
    G --> H["NotSerializableException"]
```

For an object graph to serialize cleanly, every object actually reached by the serializer must satisfy Java serialization rules. A `transient` field is skipped by default serialization; `static` fields do not belong to serialized instance state. With custom serialization such as `writeObject`, `readObject`, `writeExternal`, and `readExternal`, the application controls what is written and restored, but must guarantee consistency itself.

| Graph Component | What to Check |
| --- | --- |
| Root object | Class implements `Serializable` or `Externalizable` |
| Instance fields | Whether field types and referenced objects are serializable |
| Collections | The collection itself, keys, and values/elements |
| Nested objects | Every branch reachable from non-`transient` fields |
| Superclass | Non-serializable superclass state is not automatically saved like a serializable class |
| `transient` fields | Skipped; must be restored if the application still needs them after deserialization |
| `static` fields | Do not belong to serialized object instances |

**Checking that a class implements `Serializable` is only step one.** Verify the actual graph by serializing a realistic instance populated with representative data.

## 4. Which Scopes Require `Serializable`?

In Spring Web Flow's default implementation, objects stored in `flowScope`, `viewScope`, and `flashScope` must be serializable because flow state is persisted across requests. `conversationScope` is stored in the HTTP session in standard configurations and generally should also be serializable to support session replication.

| Scope | Lifecycle | Serialization Requirement in Default Setup |
| --- | --- | --- |
| `flowScope` | From flow start until flow end | Stored objects must be `Serializable` |
| `viewScope` | From entering until exiting a `view-state` | Stored objects must be `Serializable` |
| `flashScope` | Until after the next view render | Stored objects must be `Serializable` |
| `conversationScope` | From top-level flow start until completion | Usually should be `Serializable` since it resides in HTTP session |
| `requestScope` | Within the current flow request cycle | Short-lived; not used to retain state across requests |

Example flow variable declaration:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="bookingDraft"
         class="com.example.booking.BookingDraft" />

    <view-state id="editBooking"
                view="booking/edit"
                model="bookingDraft">
        <transition on="review" to="reviewBooking" />
    </view-state>
</flow>
```

A variable created via `var` lives for the flow session; its class must implement `Serializable` so instance state can be stored across requests. Likewise, objects placed in `viewScope` or `flashScope` must meet the default implementation's serialization requirements.

### Conversation Scope and Session Replication

`conversationScope` is shared between the top-level flow and its subflows. In common setups, conversation data resides in the HTTP session. If the application runs on multiple nodes and the container replicates sessions, objects in conversation scope must also be compatible with the session replication serializer.

Avoid putting `HttpServletRequest`, `HttpServletResponse`, `HttpSession`, or single-request resources directly into conversation scope. Their lifecycle is tied to a servlet request/session and they are not data DTOs safe to restore on another node.

## 5. Designing Serializable DTOs for Flows

A DTO stored in a flow should represent **only the data needed to continue the workflow**, not the application's entire runtime machinery.

Example:

```java
package com.example.booking;

import java.io.Serializable;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

public final class BookingDraft implements Serializable {

    private static final long serialVersionUID = 1L;

    private Long bookingId;
    private LocalDate arrivalDate;
    private Integer guestCount;
    private List<GuestDraft> guests = new ArrayList<>();

    public Long getBookingId() {
        return bookingId;
    }

    public void setBookingId(Long bookingId) {
        this.bookingId = bookingId;
    }

    public LocalDate getArrivalDate() {
        return arrivalDate;
    }

    public void setArrivalDate(LocalDate arrivalDate) {
        this.arrivalDate = arrivalDate;
    }

    public Integer getGuestCount() {
        return guestCount;
    }

    public void setGuestCount(Integer guestCount) {
        this.guestCount = guestCount;
    }

    public List<GuestDraft> getGuests() {
        return guests;
    }
}
```

```java
package com.example.booking;

import java.io.Serializable;

public final class GuestDraft implements Serializable {

    private static final long serialVersionUID = 1L;

    private String displayName;
    private Integer age;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public Integer getAge() {
        return age;
    }

    public void setAge(Integer age) {
        this.age = age;
    }
}
```

`LocalDate`, `Long`, `Integer`, `String`, `ArrayList`, and `GuestDraft` in this example all work cleanly with Java serialization. When adding new fields to a DTO, re-check the graph and compatibility with existing snapshots.

### Store IDs and Necessary Data, Not Runtime Services

`BookingDraft` only needs `bookingId`, arrival date, guest count, and the guest list. When the flow resumes, an action invokes a service to load fresh data or verify permissions:

```java
public Event reloadBooking(RequestContext context) {
    BookingDraft draft =
        (BookingDraft) context.getFlowScope().get("bookingDraft");

    Booking booking = bookingService.findById(draft.getBookingId());
    // Verify the current user is authorized to continue this booking.
    // Sync required data into the draft or view model.
    return success();
}
```

Never place `BookingService`, `EntityManager`, repositories, connection pools, or HTTP clients inside a DTO just to call them again on resume. Services belong in Spring; the execution stores necessary data and identifiers, then invokes services via action/bean expressions when needed.

## 6. Objects That Commonly Cause `NotSerializableException`

Failures typically appear when the object graph contains runtime resources or framework objects never intended to be persisted with a flow:

| Common Object | Why It Is Risky | Proper Design |
| --- | --- | --- |
| `InputStream`, `OutputStream`, `Reader`, `Writer` | Represents an open resource, not restorable data | Store bytes/file ID or a durable storage location |
| `HttpServletRequest`, `HttpServletResponse` | Bound to a specific request | Extract only needed data and copy into a DTO |
| `EntityManager`, JDBC `Connection` | Manages runtime resource/persistence context | Store IDs/appropriate entity data; obtain context via listener/service |
| `Thread`, executor, lock | Bound to active concurrent execution | Store task state/ID and dispatch worker separately |
| Socket, active HTTP client request | Holds connection state and external resources | Store endpoint/task ID; re-invoke service on resume |
| Lambda/inner class capturing outer references | May drag along a non-serializable enclosing object | Use explicit DTOs/classes; do not store runtime callbacks |
| Lazy proxies or complex entity graphs | Depends on provider, session, and proxy implementation | Convert to DTOs or store identifying keys |
| `ClassLoader`, `ApplicationContext` | Bound to runtime/container | Let Spring manage them; never place in scope |

Some types like JPA entities or proxies may happen to be serializable in one provider/configuration, yet **do not assume that holds across every provider, association, and version**. Test with realistic graphs and prefer DTOs over relying on ORM internal serialization.

## 7. `transient`: Omitting Fields from Snapshots While Restoring Properly

Java skips `transient` fields during default serialization. This is useful for caches or runtime references that can be reconstructed:

```java
public class BookingDraft implements Serializable {

    private static final long serialVersionUID = 1L;

    private Long bookingId;

    private transient String calculatedLabel;

    // getters/setters
}
```

After deserialization, `calculatedLabel` defaults to `null`. If flow logic needs this value, it must be recomputed or reloaded before use.

**Never mark a field `transient` just to silence `NotSerializableException`** when that field holds business data required to resume. Doing so silently drops data upon restoration.

Fields can be restored in `readObject`:

```java
private void readObject(ObjectInputStream in)
        throws IOException, ClassNotFoundException {
    in.defaultReadObject();
    this.calculatedLabel = calculateLabel(bookingId);
}
```

However, custom deserialization should avoid calling services or implicitly relying on the Spring context. It is usually safer to persist the required IDs/values and use an explicit action to reload derived state after the flow resumes.

### Flow Variables with `transient @Autowired`

Spring Web Flow documentation notes that `transient` `@Autowired` references held by a flow variable can be re-wired when the flow resumes. This is specialized support for flow-variable restoration; it does not mean every `transient` field in any arbitrary object will automatically be re-injected by Spring. If relying on this, adhere strictly to flow-variable rules and test deserialization. For most applications, keeping Spring beans outside DTOs and calling them via actions remains clearer.

## 8. Collections and Nested Object Graphs

Collections are a frequent hiding spot for serialization bugs because the outer class looks valid:

```java
public class SearchState implements Serializable {
    private static final long serialVersionUID = 1L;

    private List<SearchResult> results;
}
```

If `SearchResult` holds a `javax.servlet.http.Cookie` or a custom non-serializable object, serializing `SearchState` will still fail.

Verify:

- Elements of `List`, `Set`, and arrays.
- Both keys and values of `Map`.
- Nested objects inside element fields.
- Cycles (object A references B, B references A): Java serialization handles cyclic references, but every object in the graph must still satisfy serializability.
- Custom wrappers, decorators, or proxies holding hidden fields.

You do not need reflection graph walkers in production code just to validate. A serialization round-trip test on representative fixtures surfaces real issues far more reliably.

## 9. What Is Not Serialized as Instance State

Several Java serialization rules are commonly misunderstood:

| Element | Saved by Default? | Notes |
| --- | --- | --- |
| Non-`transient` instance fields | Yes, if their object graph is serializable | Restored upon deserialization |
| `transient` fields | No | Must be recomputed if needed |
| `static` fields | No | Belong to the class, not the instance |
| `static final` constants | Not saved as instance fields | Class must be present during deserialization |
| Fields in a serializable superclass | Saved per serialization rules | Depends on superclass and custom serialization |
| Fields of a non-serializable superclass | Not serialized as serializable state | Non-serializable superclass's no-arg constructor runs on deserialization |

If a class uses `Externalizable` or custom `writeObject`/`readObject`, the application is responsible for writing and reading those fields. A bug in custom serialization can silently fail to restore data even when `writeObject` throws no exception.

## 10. `serialVersionUID` and Class Changes During Deployment

Java serialization uses `serialVersionUID` to check class version compatibility. If omitted, Java computes a default value from class structure. Even a seemingly minor edit to a method, field, or class signature can alter that computed hash.

Declare it explicitly:

```java
public final class BookingDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    private Long bookingId;
    private Integer guestCount;
}
```

Keeping `serialVersionUID` stable avoids certain binary incompatibility errors during minor edits, yet **it does not guarantee old data matches the new semantics**. For example:

- Changing the meaning of `guestCount` from people count to room count.
- Renaming a field without migration logic.
- Changing a field's type while keeping the UID unchanged.
- Adding a new field whose default value violates business rules.
- Removing a field still needed by a paused flow waiting to resume.

If flow executions can outlive deployments, establish a versioning/migration strategy for your object graphs. For short journeys, draining or ending old executions before deploying breaking changes is simpler operationally. For long journeys, design DTOs with a `schemaVersion`, support version conversion, and test snapshots generated by the prior application build.

### Example DTO with Schema Version

```java
public final class BookingDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    private int schemaVersion = 2;
    private Long bookingId;
    private Integer guestCount;

    public void normalizeAfterRestore() {
        if (schemaVersion == 1) {
            // Example: convert legacy data into the current representation.
            schemaVersion = 2;
        }
    }
}
```

This is purely illustrative. In practice, if fields or types changed, design `readObject`, `readResolve`, a custom deserializer, or a dedicated migration class. Never bump `schemaVersion` alone and assume legacy data migrated itself.

## 11. Multi-Node Deployments and Compatible Classpaths

When flow executions live in replicated sessions or a shared repository, one node may write a snapshot and another node may restore it. For this to succeed:

1. Every class in the object graph must exist on the restoring node.
2. Package and class names must match the serialized stream.
3. `serialVersionUID` and field layouts must be compatible or migrated.
4. Nodes must run compatible flow definitions, action beans, and dependencies for in-flight executions.
5. Never store references to classloaders, Spring contexts, or resources local to the creating node.

For instance, node A saves `com.example.booking.BookingDraft`, while node B already deployed a class of the same name with a different `serialVersionUID`. When node B restores the snapshot, Java can throw `InvalidClassException`. If the class is absent on node B, you can hit `ClassNotFoundException`.

Even if deserialization succeeds, the flow definition might have renamed a state ID or changed action logic. Compatibility therefore spans more than Java serialization: you also need **compatibility between the paused execution and the current flow definition**.

## 12. Object Graph Size Impacts Performance

Flow scope must never become a general-purpose cache. A bloated object graph increases:

- Serialization/deserialization time.
- Session or snapshot payload size.
- Heap memory per node.
- Bytes copied across session replication or durable stores.
- Cost of creating history snapshots across multiple transitions.

Do not store tens of thousands of search results in `flowScope` just to render one screen. Store search criteria and pagination state, then re-query when needed. Do not store large uploaded files in flow scope; store files in appropriate storage and keep only the file ID or metadata in the flow.

### Tuning Execution and Snapshot Limits

Spring Web Flow allows limiting executions per user session and history snapshots per execution:

```xml
<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry">
    <webflow:flow-execution-repository
        max-executions="5"
        max-execution-snapshots="30" />
</webflow:flow-executor>
```

Meaning:

| Attribute | Effect |
| --- | --- |
| `max-executions` | Limits flow executions allowed per user session; oldest is evicted when exceeded |
| `max-execution-snapshots` | Limits history snapshots per execution |
| `max-execution-snapshots="0"` | Disables snapshot history |
| `max-execution-snapshots="-1"` | Unlimited history snapshots |

History snapshots support the browser Back button. When snapshots are disabled, a back request carrying an execution key to an unrecorded checkpoint will not work as when history is enabled. Choose limits based on memory, session replication cost, graph size, and navigation needs.

## 13. Security of Data in the Execution Store

Stored object graphs can contain personal data, order details, or sensitive info if designed carelessly.

Principles:

- Store only data genuinely needed to continue the flow.
- Never place passwords, access tokens, private keys, or secret payment details in scope.
- Never treat `FlowExecutionKey` as proof of resource authorization; services must still verify the current user.
- Secure HTTP session cookies, session stores, and durable repositories per application security policy.
- If using a database or file store, restrict read/write permissions and encrypt sensitive data as required.
- Never deserialize arbitrary Java data from untrusted sources; native Java deserialization poses severe security risks if input is attacker-controlled.
- Never log entire flow executions or object graphs containing personal data when troubleshooting.

`Serializable` only defines how to convert objects into a storable form; it does not encrypt, authorize, or make restored data safe on its own.

## 14. Quick Verification with `ObjectOutputStream`

A small unit test can catch non-serializable object graphs early:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;

import org.junit.jupiter.api.Test;

class BookingDraftSerializationTest {

    @Test
    void bookingDraftCanBeSerializedAndRestored() throws Exception {
        BookingDraft draft = new BookingDraft();
        draft.setBookingId(42L);
        draft.setGuestCount(3);

        byte[] bytes;
        try (ByteArrayOutputStream buffer = new ByteArrayOutputStream();
             ObjectOutputStream output = new ObjectOutputStream(buffer)) {
            output.writeObject(draft);
            output.flush();
            bytes = buffer.toByteArray();
        }

        BookingDraft restored;
        try (ObjectInputStream input = new ObjectInputStream(
                new ByteArrayInputStream(bytes))) {
            restored = (BookingDraft) input.readObject();
        }

        assertEquals(42L, restored.getBookingId());
        assertEquals(3, restored.getGuestCount());
    }
}
```

This is a **unit test for the DTO graph**. It proves the object can serialize and deserialize while preserving key values. Never assert only that the restored object is non-null.

This test does not yet prove the application's `FlowExecutionRepository` saves and restores properly. It isolates Java serialization for the DTO itself.

## 15. Testing Repository Round-Trip and Resuming Executions

An integration test should exercise the real repository and snapshot factory configured for `FlowExecutor`:

```text
Given:
  booking flow is registered in FlowDefinitionRegistry
  flow holds bookingDraft in flowScope
  bookingDraft contains a list of serializable GuestDraft items

When:
  start the flow
  send event next
  flow pauses at reviewBooking
  repository saves execution under FlowExecutionKey K

Then:
  repository.getFlowExecution(K) restores the execution
  active state is still reviewBooking
  bookingDraft.bookingId is preserved
  guests list and each element are preserved

When:
  resume execution K with event confirm

Then:
  flow advances to the expected next state
  action receives the restored data
```

### Required Test Matrix

| Scenario | What to Verify |
| --- | --- |
| Simple DTO implementing `Serializable` | Serializes/deserializes cleanly |
| DTO containing list/map | Collection and all elements/keys/values restore |
| Non-serializable nested object | Test catches `NotSerializableException` |
| `transient` field | Skipped and recomputed if needed |
| Flow pause then resume | Active state and scope data preserved |
| Parent flow inside subflow | Session stack and needed data restore properly |
| Populated `conversationScope` | Session/repository persists object graph per configuration |
| Class changes `serialVersionUID` | Compatibility test catches mismatch |
| Snapshot created on old build | Migration or drain policy works |
| Concurrent requests with same key | Repository lock prevents inconsistent updates |
| Execution ends | Repository removes execution per contract |
| Large graph | Measure snapshot size and serialize/restore time |

### Testing the Object Graph in a Real Flow

A flow test should walk through:

1. Start the flow from the registry.
2. Populate fixture objects into `flowScope`, `viewScope`, or `conversationScope` in the right spots.
3. Fire an event causing the flow to pause at a `view-state`.
4. Let the repository save a snapshot.
5. Restore using the execution key.
6. Assert active state, scope values, and collection elements.
7. Fire the next event and confirm the flow keeps running.

This catches issues that standalone `ObjectOutputStream` DTO tests miss, such as another object placed by the flow into `viewScope` or a custom execution attribute.

## 16. Diagnosing Serialization and Restoration Failures

| Error / Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `NotSerializableException` | An object in the graph is not serializable | Read the class name in the exception; trace back through fields/collections |
| DTO serializes alone, but flow snapshot fails | Another scope/attribute in the execution graph holds a bad object | Inspect `flowScope`, `viewScope`, `flashScope`, `conversationScope`, and custom attributes |
| Deserialization throws `InvalidClassException` | Incompatible `serialVersionUID` or class structure | Maintain compatibility, migrate, or drain old executions |
| Deserialization throws `ClassNotFoundException` | Restoring node lacks the class or has mismatched classloaders | Synchronize artifacts/classpath across nodes |
| Field becomes `null` after resume | `transient` field, custom `readObject`, or unmigrated field | Recompute intentionally or persist needed data |
| Flow resumes but fails on action call | Runtime dependency stored improperly or not re-wired | Let Spring manage services; use transient autowiring only when appropriate |
| Lazy loading fails | Entity/proxy detached from persistence context | Use DTOs and load fresh data in the current request |
| Snapshot too large | Large collections/entity graphs/files in scope | Store IDs and re-query; bound data size |
| Old flow breaks after deploy | State ID, action contract, or DTO changed | Version executions and flow definitions |
| Two requests overwrite state | Custom repository failed to honor locking | Acquire/release lock around execution operations |
| Session replication fails | Object in conversation/session is non-serializable | Inspect session attributes and DTO graphs |

### Diagnostic Sequence

```text
1. Identify which operation failed: saving snapshot or restoring.
2. Read the first class named in NotSerializableException.
3. Locate that object in scope/attributes and trace its parent owners.
4. Check transient/custom serialization and post-deserialization values.
5. Verify classpath, serialVersionUID, and flow definition version.
6. Reproduce with the real repository and matching node/runtime setup.
7. Measure graph size if snapshots save cleanly but are too slow/large.
```

## 17. Hands-On Exercise: Making the Booking Execution Savable and Restorable

Create a booking flow with `enterDetails`, `reviewBooking`, and `completed`. The flow stores `BookingDraft` in `flowScope`, and the form holds a list of `GuestDraft` items.

Requirements:

1. Make `BookingDraft` and `GuestDraft` implement `Serializable` with an explicit `serialVersionUID`.
2. Store only IDs, arrival date, guest count, and guest info needed to proceed; never store services, requests, responses, streams, or `EntityManager`.
3. Register the flow in `FlowDefinitionRegistry` and configure `FlowExecutor` with an appropriate repository.
4. Launch the flow, enter data, and transition to `reviewBooking`.
5. Verify the repository saves the execution and restores the exact state and data.
6. Fire the `confirm` event after restoration and verify the flow continues correctly.
7. Add a non-serializable field to `GuestDraft`, run the test to observe `NotSerializableException`, then replace it with a serializable ID/metadata field.
8. Add a `transient` field, inspect its value after restoration, and write recomputation logic if needed.
9. Simulate a class change between two versions; define a compatibility or old-execution drain policy.
10. Measure snapshot size as the guest list grows; offload large data to dedicated storage if needed.
11. Test session replication or a durable repository if the app must continue flows across node switches or server restarts.

Completion criteria: the execution saves and restores via a real repository, all data needed for subsequent steps remains intact, runtime resources are absent from the graph, and class changes are managed deliberately.

## 18. References

- [Spring Web Flow 2.5.x Reference Guide — Defining Flows, Variables and Scopes](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/defining-flows.html): `Serializable` requirements for flow variables, flow/view/flash scopes, and notes on conversation scope in HTTP sessions.
- [FlowExecutionRepository API — Spring Web Flow 2.5.x](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/repository/FlowExecutionRepository.html): contract for saving, restoring, removing executions, and managing keys/locks.
- [FlowExecutionImpl API — Spring Web Flow 2.5.1](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/engine/impl/FlowExecutionImpl.html): `FlowExecutionImpl` implements `Externalizable`/`Serializable` and requires a factory to restore to a usable state.
- [SerializedFlowExecutionSnapshot API — Spring Web Flow 2.5.x](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/repository/snapshot/SerializedFlowExecutionSnapshot.html): snapshot implementation built on Java serialization.
- [Spring Web Flow 2.5.1 Reference Guide — System Setup](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/system-setup.html): configuring the repository, execution limits, and history snapshots.

A flow execution is restorable when **all data stored in the object graph is compatible with the active storage mechanism**. Design scopes using small, serializable DTOs; keep services and runtime resources outside the graph; test collections and nested objects; manage `serialVersionUID` alongside schema changes; and validate with repository round-trip tests. Following these practices lets Spring Web Flow sustain multi-request journeys without losing data or leaking request-scoped runtime objects.
