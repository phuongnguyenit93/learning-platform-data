# `NotSerializableException` and Objects Retained in the Model

## 1. Symptom: Action Succeeds, Yet Flow Cannot Advance to the Next Step

A Spring Web Flow journey can bind a form, pass validation, and invoke a service cleanly, only to fail while saving execution state for the next request. The cause chain includes a line similar to:

```text
SnapshotCreationException: ...
Caused by: java.io.NotSerializableException: example.booking.PricingClient
```

This is a condensed illustration, not a fixed stack trace format across every version. The name `PricingClient` is a clue pointing to the object type serialization failed to write. That object may sit nested deep inside a model property rather than placed directly in scope under a matching key name.

This lesson belongs to the **Troubleshooting** chapter of the **SPRING_WEB_FLOW** module. The objective is to trace the reference path retaining an object inside multi-step journey state, fix the model design, and verify the flow can resume after state restoration.

Java examples target JDK 17. Internal snapshot references cite Spring Web Flow **3.0.1**; when running another version or custom repository, cross-check your application's actual state storage mechanism.

## 2. The Error Belongs to State Persistence, Not Necessarily the Action Just Executed

Spring Web Flow must maintain the current state and journey data across requests. With Java-serialization-based snapshots, the framework converts execution state into a persistable and restorable representation.

```mermaid
flowchart TD
    A[Receive form event] --> B[Binding and validation]
    B --> C[Run transition or action]
    C --> D[Pause at next view-state]
    D --> E[Create execution state snapshot]
    E --> F{All stored state writable?}
    F -->|Yes| G[Save snapshot and serve next step]
    F -->|No| H[NotSerializableException in cause chain]
```

This diagram shows a common execution flow; it does not assert an identical render/redirect/save order for every configuration. The essential takeaway is that serialization errors can surface after step-transition logic has already updated the model.

`SerializedFlowExecutionSnapshot` is the snapshot implementation backed by Java serialization. In the 3.0.1 source, `NotSerializableException` is wrapped into `SnapshotCreationException`. See [SerializedFlowExecutionSnapshot](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/execution/repository/snapshot/SerializedFlowExecutionSnapshot.java).

Diagnostic consequence: seeing the target state or a "service completed" log does not prove the new state was saved successfully. If an action committed business data in its own transaction, a snapshot failure does not automatically roll back that transaction. When handling incidents, verify persisted results before allowing users to resubmit creation actions.

## 3. Serialization Is an Object-Graph Requirement

Per the [Java Serialization Specification](https://docs.oracle.com/en/java/javase/17/docs/specs/serialization/serial-arch.html), writing traverses object references to preserve graph relationships. Under default serialization, non-`transient` instance fields participate in the serialized representation; `static` fields are not part of per-instance state. Custom serialization can alter what gets written.

Example failing reference path:

```text
flow execution
  └─ active flow session
      └─ flowScope["booking"]
          └─ BookingDraft
              └─ pricingClient
                  └─ PricingClient   ← does not support serialization
```

Having `BookingDraft implements Serializable` only marks the root class. It does not automatically make objects referenced by its fields serializable.

| Value in Model | What to Check |
| --- | --- |
| A DTO | Do the DTO and all state it holds satisfy serialization contracts? |
| `List<GuestDraft>` | Are the concrete collection type and every element writable? |
| `Map<String, Object>` | Are keys, values, and the concrete map implementation suitable? |
| Query result wrapper | Does the wrapper retain unwanted entities, proxies, or contexts? |
| Callback or inner class | Does it capture outer objects via implicit references? |

Per the [Serializable API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/Serializable.html), encountering a non-serializable object while traversing the graph triggers `NotSerializableException`. Checking `root instanceof Serializable` is therefore only a surface check.

Circular references do not automatically fail: Java serialization tracks object graph back-references. What you are hunting for is an unserializable object, custom serialization rejecting writes, or a graph too large or inappropriate for state persistence.

## 4. Which Scopes Are Involved?

With the default mechanism described in the [Spring Web Flow Reference Guide](https://docs.spring.io/spring-webflow/docs/current/reference/), data in flow scope and view scope must be serializable; flash scope carries corresponding requirements. Conversation scope lives across the conversation lifetime and typically requires serializability to support session persistence or replication.

| Scope | Typical Data | Diagnostic Note |
| --- | --- | --- |
| `flowScope` | Multi-step draft data | Inspect the model and every nested object it retains |
| `viewScope` | Data supporting the active `view-state` | Survives multiple requests on the same view; not a Java local variable |
| `flashScope` | Short-lived messages or handoff data | Short lifetime does not guarantee avoiding serialization paths |
| `conversationScope` | Data shared across parent flow and subflows | Also check HTTP session persistence and failover paths |
| `requestScope` | Data needed only during the current request | Does not survive to the next request; check if another model holds a reference |

An important detail in the 3.0.1 implementation: `conversationScope` is not written as an ordinary field inside `FlowExecutionImpl`'s snapshot; it is re-attached during restoration. Therefore, successfully writing an execution snapshot does not prove the entire HTTP session is serializable. See [FlowExecutionImpl](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/engine/impl/FlowExecutionImpl.java).

Similarly, view scope is stored as part of the flow session's scope data in this implementation. Inspecting only application-populated keys in flow scope can overlook non-serializable data sitting in view scope. See [FlowSessionImpl](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/engine/impl/FlowSessionImpl.java).

Never blindly move a field into HTTP session or conversation scope to make snapshot errors vanish. That often just postpones the failure until session passivation, persistence, or replication while keeping data alive longer than intended.

## 5. Minimal Example: A `Serializable` Model Still Fails

The class below holds both data and a runtime client:

```java
package example.booking;

import java.io.Serializable;

public class BadBookingDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    private Long hotelId = 101L;
    private final PricingClient pricingClient = new PricingClient();

    public Long getHotelId() {
        return hotelId;
    }

    public void setHotelId(Long hotelId) {
        this.hotelId = hotelId;
    }

    public PricingClient getPricingClient() {
        return pricingClient;
    }

    public static class PricingClient {
        // Represents a runtime client; does not implement Serializable.
    }
}
```

If this model is instantiated as a flow variable:

```xml
<var name="booking" class="example.booking.BadBookingDraft"/>
```

then `pricingClient` is traversed when the model is serialized under default rules. `final` does not exclude a field from serialization. `private` does not exclude it either; having or omitting a getter does not govern what default serialization writes.

A similar bug arises when a service return value is stored directly:

```xml
<!-- Illustrates an unsuitable way of retaining a runtime object. -->
<evaluate expression="pricingService.openPricingSession()"
          result="flowScope.pricingSession"/>
```

If the result is an active session holding open resources, it is unsuitable draft state to retain across steps. Store a result value or an identifier capable of re-fetching data rather than holding the live session.

## 6. Workflow to Pinpoint the Exact Offending Reference

### 6.1. Capture Failure Timing and Cause Chain

Record the flow ID, states before/after interaction, event, and active repository type. Read the entire cause chain to determine whether the error occurred during state write or state read.

The `NotSerializableException` message usually names the offending class. The API allows the runtime or the class itself to throw this exception, so never assume every case is solved merely by adding an interface. See [NotSerializableException API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/NotSerializableException.html).

Set an exception breakpoint for `java.io.NotSerializableException` in development, reproduce the action, and inspect the stack near object serialization. If your debugger supports it, walk the model's fields down to the instance matching the reported type.

### 6.2. Find Where the Object Enters Multi-Request State

Common places to inspect in application code:

- `<var>` creating a model with fields referencing services or runtime resources.
- `<evaluate result="flowScope...">` or `result="viewScope..."` storing a raw service result.
- Actions calling `getFlowScope().put(...)`, `getViewScope().put(...)`, or mutating model collections.
- Subflow input/output mappings, especially when passing an entire wrapper instead of required values.
- `on-render` logic adding display data into view scope.
- Validators or listeners placing exceptions, callbacks, or contexts inside the model for later use.

Do not search only for class names in YAML/XML. A `Map<String, Object>` or broad generic collection can hold a runtime type completely different from the field declaration.

### 6.3. Map the Path from Scope to Object

Write down the exact reference path rather than just noting "the model is broken":

```text
viewScope["searchResult"]
  → SearchResult.items
  → ArrayList[2]
  → RoomView.priceProvider
  → PricingClient
```

If temporarily removing `priceProvider` in a test fixture makes the error disappear, that narrows down the cause. Still, removing the field is not automatically the right domain fix: clarify what data the user must continue seeing and what actions must remain restorable.

If multiple scopes hold the same instance, deleting one key does not sever all paths to the object. Check remaining reference paths, including from a parent flow while a subflow is active.

### 6.4. Test Actual Writes Instead of Checking Interfaces

To isolate the fault, you can serialize each top-level scope entry in a dev test fixture and report the key name and type on failure. Do not run that check on every production request: it adds overhead and triggers custom `writeObject` hooks.

Do not write a custom reflection graph scanner and treat its output as absolute truth. `writeObject`, `writeReplace`, `Externalizable`, `transient` fields, and library types can make the serialized graph differ from plain field inspection. [Object Output Classes](https://docs.oracle.com/en/java/javase/17/docs/specs/serialization/output.html) describes customization points along the write path.

## 7. Refactoring the Model to Keep Only Journey Continuation State

### 7.1. Keep Services in the Application Context

The model should hold user-editable state and values needed across steps. Services and runtime clients should be invoked as application beans:

```xml
<var name="booking" class="example.booking.BookingDraft"/>

<view-state id="enterDates" model="booking">
    <transition on="next" to="review"/>
</view-state>

<view-state id="review" model="booking">
    <on-render>
        <evaluate expression="pricingService.quote(booking)"
                  result="requestScope.quote"/>
    </on-render>
    <transition on="back" to="enterDates"/>
    <transition on="confirm" to="completed">
        <evaluate expression="bookingAction.confirm(booking, messageContext)"/>
    </transition>
</view-state>

<end-state id="completed"/>
```

This is a flow XML snippet, not complete application wiring. `pricingService` and `bookingAction` are application-provided beans. `quote` only computes/reads render-time data; it must not create bookings or charge payments because rendering can repeat.

In this illustrative design, `requestScope.quote` serves only the current render pass. When `confirm` runs on a later request, the action must recompute/verify the price from server-side data or use a quote ID with an explicit validity policy. Never rely on a request-scope variable persisting to validate a transaction.

### 7.2. Model Holding Identifiers, Values, and Child DTOs

```java
package example.booking;

import java.io.Serializable;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

public class BookingDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    private Long hotelId;
    private LocalDate checkIn;
    private LocalDate checkOut;
    private List<GuestDraft> guests = new ArrayList<>();

    public Long getHotelId() { return hotelId; }
    public void setHotelId(Long hotelId) { this.hotelId = hotelId; }

    public LocalDate getCheckIn() { return checkIn; }
    public void setCheckIn(LocalDate checkIn) { this.checkIn = checkIn; }

    public LocalDate getCheckOut() { return checkOut; }
    public void setCheckOut(LocalDate checkOut) { this.checkOut = checkOut; }

    public List<GuestDraft> getGuests() { return guests; }
    public void setGuests(List<GuestDraft> guests) {
        this.guests = new ArrayList<>(guests);
    }

    public static class GuestDraft implements Serializable {
        private static final long serialVersionUID = 1L;
        private String displayName;

        public String getDisplayName() { return displayName; }
        public void setDisplayName(String displayName) {
            this.displayName = displayName;
        }
    }
}
```

Here the model holds no `pricingService`, request, stream, or ORM session. The collection setter copies into an `ArrayList`, avoiding retaining a collection view with an unknown lifecycle. Copying the container does not deep-copy elements: `GuestDraft` and any fields added to it still require inspection.

`GuestDraft` is a `static` nested class, so it holds no implicit reference to an enclosing `BookingDraft` instance. If using non-static inner classes or anonymous classes, carefully inspect captured references before storing them in a model.

### 7.3. Identifiers Do Not Replace Authorization and Fresh-Data Checks

Storing `hotelId` instead of an entity shrinks the graph and detaches from persistence contexts. When using the ID in a later step, the service must still verify the room/hotel exists, the user is authorized, and underlying data has not changed outside allowed policy.

If the user must see a locked-in price, store the price or a quote ID with the necessary validity/version metadata. If only a current reference price is needed, recompute on render. Never assume every piece of data can be blindly reloaded while preserving journey semantics.

## 8. When Should `transient` Be Used?

`transient` excludes a field from default serialization. After deserialization, an excluded reference field normally defaults to `null`; field initializers on a serializable class do not re-run as in a normal constructor call.

Example of a pure display cache that can be rebuilt:

```java
private transient List<String> normalizedGuestNames;

public List<String> getNormalizedGuestNames() {
    if (normalizedGuestNames == null) {
        normalizedGuestNames = new ArrayList<>();
        for (GuestDraft guest : guests) {
            String name = guest.getDisplayName();
            normalizedGuestNames.add(name == null ? "" : name.trim());
        }
    }
    return normalizedGuestNames;
}
```

This extends `BookingDraft` to show a recomputable cache. In a real application, you must also invalidate the cache whenever guest names or the list change; otherwise the cache goes stale even before serialization occurs.

Conversely, marking `hotelId`, the guest list, or user choices `transient` just to silence an exception silently discards business state. Marking a service field `transient` also requires a mechanism to re-inject the dependency before invoking it; plain Java deserialization does not run Spring autowiring.

Web Flow includes reference restoration for variables created/managed through an appropriate variable factory. For example, `BeanFactoryVariableValueFactory` uses the bean factory when creating and restoring references. Verify this against how your object is created and how the flow restores state; it does not automatically apply to arbitrary nested DTOs or objects created with `new`. See [BeanFactoryVariableValueFactory 3.0.1](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/engine/support/BeanFactoryVariableValueFactory.java).

For ordinary data models, calling services from actions is usually easier to reason about than embedding services inside models and relying on re-injection.

Also distinguish carefully:

- Java's `transient` keyword affects default Java serialization.
- `jakarta.persistence.Transient` governs JPA mapping and does not exclude a field from Java serialization.
- JSON-ignore annotations do not alter `ObjectOutputStream` behavior.
- `@Autowired` alone does not tell serialization to skip a field.

If a class implements custom `writeObject` or `Externalizable`, inspect the write code directly: custom code can still explicitly write an object marked `transient` at the field declaration.

## 9. Object Types Frequently Retained by Mistake

| Object | Why It Causes Trouble | What to Store or Replace It With |
| --- | --- | --- |
| Service / HTTP client / DAO | Holds connection pools, interceptors, configuration, or runtime dependencies | Application-context beans; model holds only needed inputs/results |
| `InputStream`, JDBC `Connection`, cursor | Open I/O resources are not restorable journey state | Read within request scope; store identifiers or detached data |
| MVC/Web Flow request, response, context | References the current call's environment | Extract needed values only; never store contexts in models |
| File upload or multipart wrapper | May depend on temporary files and request lifecycle | Persist upload to managed temp storage; keep upload ID and metadata |
| ORM entity or proxy | Large graphs, lazy associations, persistence-context attachment | DTO or ID; verify explicitly whenever entities must be used |
| `Stream`, `Iterator`, callback | Represents traversal/behavior and may capture other resources | Materialize finite results into a DTO or serializable collection |
| Collection view, custom collection | `List`/`Map` interfaces do not guarantee serializable runtime classes | Choose explicit containers and check elements/keys/values |
| `Optional<T>` field | In JDK 17, `Optional` does not implement `Serializable` | Nullable field or suitable data model; return `Optional` from methods instead |
| Exception stored in flash/model | Can retain unexpected causes or custom fields | Error code, safe message parameters, and correlation ID |

The contract of [Optional in JDK 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Optional.html) does not declare `Serializable`; wrapping a serializable DTO inside `Optional` does not make the wrapper serializable.

There is no rule that every entity or proxy inevitably throws `NotSerializableException`. Some types implement `Serializable` yet still cause issues with size, stale data, or lazy loading after restore. Check the real object graph and domain requirements instead of guessing from technology labels.

Similarly, a lambda cast to a serializable interface can still capture non-serializable objects. A cleaner fix is usually not storing behavior in drafts at all; store user selections or parameters so a service can execute the behavior on the next request.

## 10. Testing the Model with Actual Write and Read Operations

### 10.1. Small Helper in Test Code

The helper below uses an in-memory byte array to test our example models. It does not write snapshot files to disk and is not an API for accepting serialized input from users.

```java
package example.booking;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;

public final class SerializationProbe {
    private SerializationProbe() { }

    public static byte[] write(Object value) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (ObjectOutputStream out = new ObjectOutputStream(bytes)) {
            out.writeObject(value);
        }
        return bytes.toByteArray();
    }

    public static <T> T read(byte[] bytes, Class<T> expectedType)
            throws IOException, ClassNotFoundException {
        try (ObjectInputStream in = new ObjectInputStream(
                new ByteArrayInputStream(bytes))) {
            return expectedType.cast(in.readObject());
        }
    }
}
```

`write` intentionally accepts `Object`: we want to test real serialization and fail clearly rather than accepting only values pre-cast to `Serializable`.

### 10.2. Reproduction Test and Data-Preservation Test

The example below uses JUnit Jupiter; your practice project needs the corresponding test dependency. Both model classes match those defined earlier in this lesson.

```java
package example.booking;

import java.io.NotSerializableException;
import java.time.LocalDate;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class BookingDraftSerializationTest {
    @Test
    void rejectsRuntimeClientHeldByDraft() {
        NotSerializableException failure = assertThrows(
                NotSerializableException.class,
                () -> SerializationProbe.write(new BadBookingDraft()));

        assertEquals(BadBookingDraft.PricingClient.class.getName(),
                failure.getMessage());
    }

    @Test
    void preservesNestedGuestDataAfterRoundTrip() throws Exception {
        BookingDraft draft = new BookingDraft();
        draft.setHotelId(101L);
        draft.setCheckIn(LocalDate.of(2027, 4, 10));
        draft.setCheckOut(LocalDate.of(2027, 4, 12));

        BookingDraft.GuestDraft guest = new BookingDraft.GuestDraft();
        guest.setDisplayName("Nguyen An");
        draft.getGuests().add(guest);

        byte[] bytes = SerializationProbe.write(draft);
        BookingDraft restored = SerializationProbe.read(
                bytes, BookingDraft.class);

        assertNotSame(draft, restored);
        assertEquals(draft.getHotelId(), restored.getHotelId());
        assertEquals(draft.getCheckIn(), restored.getCheckIn());
        assertEquals(draft.getCheckOut(), restored.getCheckOut());
        assertEquals(1, restored.getGuests().size());
        assertEquals("Nguyen An", restored.getGuests().get(0).getDisplayName());
    }
}
```

The first test shows a `Serializable` root model still failing on a nested client. The second deliberately populates the collection to exercise nested elements. Serializing an empty model will not catch offending fields populated only after user selections.

Round-trip tests must assert that domain values survive—not merely `bytes.length > 0`. If someone marks a critical field `transient` and tests only for the absence of exceptions, the broken fix would slip through.

If you have `transient` caches or re-injected dependencies, add tests invoking behavior that uses them after restoration via the application's actual restore path. A plain Java test proves Java round-tripping, not that Web Flow autowiring ran.

## 11. Checking at the Snapshot and Repository Boundary

### 11.1. Passing State Transitions Does Not Automatically Test Serialization

A harness test calling `startFlow` and `resumeFlow` may run the state machine purely in memory. Without driving execution through snapshot creation, that test can pass while the real app fails to persist snapshots.

In a test class extending `AbstractXmlFlowExecutionTests` with stubs registered for beans called by the flow, you can add a snapshot test at a paused `view-state`:

```java
// Additional imports for the flow test class file:
import org.springframework.webflow.test.MockExternalContext;
import org.springframework.webflow.execution.repository.snapshot.SerializedFlowExecutionSnapshot;

public void testSnapshotCanBeWrittenAtReview() {
    startFlow(new MockExternalContext());

    MockExternalContext next = new MockExternalContext();
    next.setEventId("next");
    resumeFlow(next);
    assertCurrentStateEquals("review");

    new SerializedFlowExecutionSnapshot(getFlowExecution(), false);
}
```

This is a method added to an existing flow test fixture, not a standalone class. Add the two imports at the top of the Java file and place the method in your test class.

The constructor of [SerializedFlowExecutionSnapshot API 3.0.1](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/repository/snapshot/SerializedFlowExecutionSnapshot.html) builds a snapshot from the execution. Passing `false` only disables compression for this check; it does not disable serialization.

Before creating the snapshot, the fixture should populate the model with realistic `review`-step data, including guest lists or selections that triggered the bug. This check does not replace validation tests or verify HTTP session replication.

### 11.2. Verifying Restoration and Subsequent Requests

Once the write test passes, test at the real repository layer:

1. Start the flow and enter enough data to reach the previously failing step.
2. Save the execution through the repository matching the target configuration.
3. Look up the execution using the returned key through the repository/factory restore path.
4. Send the next event and verify resulting state/outcome, preserved user data, and critical service call counts.
5. If the environment persists or replicates HTTP sessions, test that path separately, including `conversationScope`.

Never deserialize `FlowExecutionImpl` directly and assume it can call `resume` like the original live object. Transient framework references must be re-attached through the proper restoration mechanism. That is the difference between a DTO round-trip test and resuming a flow execution.

### 11.3. Check the Parent Flow Too When Inside a Subflow

While a subflow is active, the parent flow's state remains retained in the execution. Having a clean DTO in the subflow does not eliminate a service retained in the parent model.

Place checks at three points: before calling the subflow, while the subflow pauses at a `view-state`, and after outputs map back to the parent flow. If output mapping copies a context-holding wrapper into the parent model, the failure may surface only at the third checkpoint.

## 12. Fixes That Only Mask Symptoms

| Workaround | Why It Is Insufficient | Required Proper Fix |
| --- | --- | --- |
| Adding `implements Serializable` only to root model | Nested objects can still fail serialization | Inspect full graph and test with realistic populated data |
| Adding `serialVersionUID` alone | Does not make non-serializable dependencies writable | Fix retained data and class contracts |
| Marking every field `transient` | User choices vanish after restoration | Exclude only recomputable data and test round-trips |
| Making a service field `static` | Creates global state and blurs model/service boundaries | Use application-managed action/service beans |
| Wrapping the value in a `Serializable` DTO or map | Wrapper still holds the offending object | Replace the inner value, not just the outer container |
| Moving from `flowScope` to `conversationScope` | May shift failure to session persistence/failover | Choose scopes by lifecycle while keeping persistence contracts |
| Putting everything in `requestScope` | Subsequent requests lose needed data | Distinguish draft state from render-only data |
| Raising max retained snapshots | Cannot fix non-serializable objects | Cut bad reference paths or redesign state |
| Disabling snapshot compression | Compression runs on already-serialized bytes | Fix serialization first |
| Catching errors and reporting success | Continuation state may never have been saved | Handle errors and recovery explicitly |

In `DefaultFlowExecutionRepository` 3.0.1, configuring zero snapshots alters how snapshot copies are created. That changes repository behavior, not a broken model retaining bad references. Evaluate history backtracking, session persistence, and restoration separately before changing repository settings. See [DefaultFlowExecutionRepository](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/execution/repository/impl/DefaultFlowExecutionRepository.java).

Observing fewer errors after swapping repository settings does not prove the model satisfies serialization contracts. Keep model/snapshot tests whenever deployment setups rely on that contract.

## 13. Distinguishing Write Errors, Read Errors, and Post-Restore Data Bugs

| Symptom | First Question | Investigation Direction |
| --- | --- | --- |
| `NotSerializableException` on write | Which object in the graph cannot be written? | Trace reference path from scope/model |
| `InvalidClassException` reading old snapshot | Are class and stored representation still compatible? | Check class versions, UID, and serialization rules |
| `ClassNotFoundException` on read | Does runtime have the right class/classloader? | Inspect deployment artifact and classloader path |
| Service field null after restore | Was the dependency skipped and never re-attached? | Inspect `transient`, model creation, and restore lifecycle |
| Entity loads, yet association access fails | Does it rely on a stale persistence context? | Detach into DTO or reload inside an active transaction |
| Flow resumes, yet dates or guests disappeared | Were business fields excluded from snapshot? | Check `transient`/custom serialization and data assertions |

`serialVersionUID` helps manage class-version compatibility, yet keeping the same UID does not automatically guarantee schema changes remain semantically compatible. The [InvalidClassException API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/InvalidClassException.html) lists reasons serialization rejects a class, including serial version mismatches.

After deploying a new version, if old snapshots are intentionally unsupported, define an explicit expiration or restart policy. Never tell users to click resubmit indefinitely, especially when earlier actions may have triggered domain side effects.

In logs, retain flow ID, state, event, offending class, identified scope key or reference path, and correlation ID. Never dump entire models or raw snapshot bytes for "quick debugging": booking payloads can contain PII, and huge dumps obscure the real clue.

## 14. Practice Plan and Completion Criteria

This is a practice plan for a Web Flow application with an existing test configuration; the code examples in this guide are not claimed to have been executed inside your own repository.

| Scenario | Expected Observation |
| --- | --- |
| Write `BadBookingDraft` with helper | Failure names `BadBookingDraft.PricingClient` |
| Replace with data-only `BookingDraft` | Model writes and reads cleanly |
| Populate guests before round-trip | Guest names, dates, and hotel ID survive intact |
| Add element holding runtime dependency to test fixture | Test fails even though root model/container is `Serializable` |
| Use recomputable `transient` cache | After restore, cache getter still returns valid data |
| Create snapshots at key `view-state`s | Populated later steps serialize cleanly, not just initial empty step |
| Save and restore execution via real repository | Next event executes with intact data |
| Inside subflow while parent model holds bad reference | Failure caught from parent graph, not only checking subflow |
| Test session persistence/recovery if required | `conversationScope` and session attributes also meet contracts |
| Reproduce failure after a mutating business action | Verify whether side effects committed and guard against duplicate submits |

A fix is backed by sufficient evidence once you identify the offending reference path, remove or replace the wrong object, preserve required domain data across round-trips, and successfully resume the journey through real state restoration. Silencing the error message or serializing an empty model alone does not meet that bar.
