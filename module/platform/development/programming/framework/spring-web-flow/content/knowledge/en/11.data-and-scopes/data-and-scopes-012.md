# `Serializable`, `transient` References, and Recoverable Data

In the **Data and Scopes** chapter, this lesson explains how to prepare data so a Spring Web Flow execution can be snapshotted, continued on later requests, or recovered after a session interruption. For the **SPRING_WEB_FLOW** module, modeling multi-step journeys with states, events, transitions, and subflows is only reliable when data traveling with the flow has a clear lifecycle. Form binding, validation, and scopes organize data; serializability and recovery mechanisms decide which data remains usable when an execution is restored.

Problems typically appear when a flow holds a bulky business object or references to services, ORM proxies, streams, or single-request resources. The object may behave fine while the flow runs in memory, yet fail once the repository creates a snapshot or when sessions are passivated, replicated, or restored in another process.

## Why Does a Flow Need Recoverable Data?

A multi-step journey typically spans multiple HTTP requests. After rendering a view, the application must retain info such as cart ID, chosen address, shipping option, and pending business step. On the next request, Web Flow resumes the matching execution and uses stored data to process the new event.

Depending on configuration, the flow repository may save execution state as snapshots in the session or another storage backend. Some environments also serialize data during session passivation, cross-node session replication, or inter-process transfer. Thus exact requirements depend on your repository, snapshot implementation, session store, and deployment setup.

Do not assume every object in every scope is always serialized the same way. Identify the actual execution storage mechanism in use. Whenever the persistence path serializes the object graph, every object retained in that graph must satisfy that mechanism's rules.

~~~mermaid
flowchart TD
    A["Flow processing request"] --> B["FlowExecution and scoped data"]
    B --> C["Repository snapshots / saves execution"]
    C --> D{"Does storage serialize?"}
    D -->|"Yes"| E["Serialize object graph"]
    D -->|"No"| F["Save via matching repository mechanism"]
    E --> G["Save snapshot / session"]
    F --> G
    G --> H["Next request or session restored"]
    H --> I["Repository locates execution"]
    I --> J["Restore state and data"]
    J --> K["Flow processes next event"]
    K --> L["Rehydrate derived data when needed"]
~~~

Distinguish three distinct tasks:

- **Retaining data between requests:** `flowScope` or `conversationScope` holds data across the flow lifecycle per Web Flow rules.
- **Saving snapshots:** the repository records execution state according to configuration.
- **Recovering business data:** the application reloads or recomputes information from authoritative sources, such as a database or business service.

A snapshot neither replaces the business database nor automatically guarantees that an order, payment, or access permission is still valid when resuming.

## What Does `Serializable` Mean in Java?

In Java, a class participates in default serialization by implementing the marker interface **`Serializable`**. When serializing an object, Java writes the object's state together with any references not excluded from serialization. This traverses the object graph: fields referencing other objects must also be serializable unless handled separately.

Example of a compact DTO suitable for flow state:

~~~java
import java.io.Serializable;
import java.time.Instant;

public final class CheckoutSnapshot implements Serializable {
    private static final long serialVersionUID = 1L;

    private String orderId;
    private String customerId;
    private String shippingAddressId;
    private String paymentAttemptId;
    private Instant lastUpdatedAt;

    public CheckoutSnapshot(
            String orderId,
            String customerId,
            String shippingAddressId,
            String paymentAttemptId,
            Instant lastUpdatedAt) {
        this.orderId = orderId;
        this.customerId = customerId;
        this.shippingAddressId = shippingAddressId;
        this.paymentAttemptId = paymentAttemptId;
        this.lastUpdatedAt = lastUpdatedAt;
    }

    public String getOrderId() {
        return orderId;
    }

    public String getCustomerId() {
        return customerId;
    }

    public String getShippingAddressId() {
        return shippingAddressId;
    }

    public String getPaymentAttemptId() {
        return paymentAttemptId;
    }

    public Instant getLastUpdatedAt() {
        return lastUpdatedAt;
    }
}
~~~

This DTO stores only identifiers and compact fields needed to continue the journey. Fields like **`String`** and **`Instant`** are serializable. If you add a **`List`**, **`Map`**, or custom class field, check every element, key, and value inside the collection too; merely having a collection field type does not make the whole object graph safe.

**`serialVersionUID`** identifies the serialization version of the class structure. Declaring an explicit value helps control compatibility when a class changes. If an old snapshot is read by a new class version with an incompatible layout, restoration can fail with **`InvalidClassException`**. A constant UID alone does not make every change compatible; teams must still manage field changes and version rollout strategies.

### Inspecting the Entire Object Graph

Suppose a flow object holds a **`CheckoutSnapshot`** containing a list of line items. For the snapshot to serialize, elements inside that list must also be serializable. If one element holds an **`EntityManager`**, **`InputStream`**, or non-serializable proxy, the entire operation can fail.

| Data in graph | What to check |
|---|---|
| Primitive fields and wrappers | Valid values and no unintended payload |
| `String`, enums, standard date/time types | Verify exact types and Java version in use |
| Collections and Maps | Are the collection, keys, values, and every element serializable? |
| Custom DTOs | Implements `Serializable`, has explicit UID, and tracks structural changes |
| ORM entities or proxies | May carry lazy proxies, cyclic graphs, or persistence context references |
| Services, repositories, connection clients | Spring container components, not session data |
| Requests, responses, streams, sockets | Usually resource- or request-bound; unfit for flow state |

Never simply slap **`implements Serializable`** on the outer class and consider it done. Inspect every referenced field, even fields rarely touched on the current screen.

## `transient` References and Their Limits

The **`transient`** keyword tells default serialization to skip that instance field. When the object is deserialized, transient fields normally receive their type's default value: **`null`** for references, **`false`** for `boolean`, and **`0`** for numeric primitives.

Example:

~~~java
import java.io.Serializable;

public class LegacyCheckoutData implements Serializable {
    private static final long serialVersionUID = 1L;

    private String orderId;

    private transient OrderService orderService;

    public String getOrderId() {
        return orderId;
    }

    public OrderService getOrderService() {
        return orderService;
    }
}
~~~

After restoring the object from a snapshot, **`orderService`** is not automatically re-injected by Spring. Code calling **`getOrderService()`** can throw a **`NullPointerException`**. **`transient`** merely excludes the reference from serialized state; it is not dependency injection, does not look up beans, and does not recreate resources.

Therefore, never place services or repositories inside flow data objects and rely on **`transient`** to make the object graph pass serialization. Services belong in the Spring container and should be invoked from actions or application-context-managed components. Objects kept in scopes hold only data needed by services to execute.

A transient field can fit a recomputable cache, derived data, or a technical reference with a well-defined reconstruction path. If that field genuinely needs restoration, the app must re-initialize it after deserialization—for example via a custom serialization hook or a managed rehydration step. Custom **`readObject`** can restore internal class state, yet should never look up Spring beans from a static application context or open unmanaged external connections.

## Deciding Which Data to Save vs. Which Data to Reload

The goal is saving enough to continue business steps accurately while keeping the object graph small and stable. Data falls into these categories:

| Category | Examples | How to handle |
|---|---|---|
| User-entered data that must persist | Shipping address, service plan choice, unsubmitted form inputs | Store compact DTOs or simple values in the right scope so users do not re-type |
| Business record identifiers | **`orderId`**, **`customerId`**, **`paymentAttemptId`** | Store IDs; query fresh objects from services upon continuation |
| Derived or temporary data | Displayed totals, estimated fees, suggestion lists, caches | Recompute from authoritative sources when needed |
| Runtime resources and components | Services, repositories, `EntityManager`, sockets, streams | Never store in flow data; obtain from Spring beans or open per lifecycle |
| Authoritative business status | Confirmed order, approved payment | Read latest status from business systems; never treat stale snapshots as truth |

For instance, an order flow can store the order ID and selected address ID. When the user returns later, the app loads the current order, checks whether the address is still valid, and recalculates shipping fees. If prices or inventory changed, the flow must apply current business rules rather than blindly reusing old calculations.

### Choosing Scopes by Lifecycle

`Serializable` does not replace picking the right scope. Data kept in longer scopes survives further across the journey and may enter multiple snapshots depending on the repository.

| Scope | Usage reach | Suggested data |
|---|---|---|
| **`requestScope`** | One active request | Temporary results used only in the current request |
| **`viewScope`** | Within one view-state | Auxiliary data private to one screen |
| **`flowScope`** | One flow execution | DTOs and IDs needed across states |
| **`conversationScope`** | Root flow's conversation and related subflows | Data genuinely shared within the same conversation |

Do not dump everything into **`conversationScope`** just to keep it around longer. Broader scopes bloat snapshots, retain sensitive data longer, and make stale data harder to refresh. Pick scopes based on actual usage and plan when data must be cleared or replaced.

## Data Recovery Pattern Using a Spring Bean

A maintainable pattern stores a snapshot DTO in flow scope and invokes a Spring bean to reload business data whenever the flow resumes. Services are injected into the Spring-managed bean; they never sit inside the DTO and never need serialization.

Example recovery component:

~~~java
import org.springframework.stereotype.Component;

@Component
public class CheckoutRecoveryService {
    private final OrderService orderService;
    private final ShippingService shippingService;

    public CheckoutRecoveryService(
            OrderService orderService,
            ShippingService shippingService) {
        this.orderService = orderService;
        this.shippingService = shippingService;
    }

    public OrderSummary rebuildSummary(CheckoutSnapshot snapshot) {
        Order order = orderService.findCurrent(snapshot.getOrderId());

        ShippingAddress address =
                shippingService.findCurrent(snapshot.getShippingAddressId());

        return OrderSummary.from(order, address);
    }
}
~~~

**`CheckoutRecoveryService`** is a Spring-managed bean. When **`rebuildSummary`** runs, it queries fresh state and constructs new presentation data. **`OrderSummary`** must also fit storage rules if kept in scope for subsequent snapshots, or stay in a short-lived scope if used only to render one request.

The flow can call this bean in an action-state at the designed recovery point:

~~~xml
<action-state id="rebuildOrderSummary">
    <evaluate expression="checkoutRecoveryService.rebuildSummary(flowScope.checkout)"
              result="flowScope.orderSummary" />
    <transition to="reviewOrder" />
</action-state>
~~~

In this configuration, **`flowScope.checkout`** is the saved DTO and **`checkoutRecoveryService`** is a bean in the application context. Design navigation paths so the recovery action executes before any downstream view or action consumes derived data. Deserializing a snapshot does not automatically invoke this action. If a flow can resume directly at several states, define recovery/verification points for every entry path instead of assuming all resumes pass through one single action-state.

The recovery method must also handle deleted underlying records, revoked user access, cancelled orders, or changed payment status. In those cases, the flow should follow an intentional business branch: notify the user, return to editing, partially restart, or exit with an appropriate outcome.

## Handling Stale Data and Version Changes

A flow execution can outlive an application deployment. If a DTO class changes between snapshot creation and deserialization, the app needs a compatibility strategy.

Guidelines to consider:

- Maintain **`serialVersionUID`** intentionally on snapshot classes.
- Add new fields with defaults or explicit migration steps; never assume every edit stays compatible.
- Avoid changing field types or semantics while old snapshots may still exist.
- If old snapshots cannot be supported, plan execution expiration, user notification, and safe journey restarts.
- When running multiple app versions side by side, test cross-version snapshot compatibility before rolling updates.
- Include a version field in the DTO if business logic must migrate legacy data to a new layout.

For example, an old snapshot may hold only **`shippingAddressId`**, while the new release adds **`deliveryMethod`**. Upon restoration, the app can inspect the version and apply a safe default or prompt the user to re-confirm delivery selection. Never silently infer a new option if doing so alters charges or service commitments.

## Common Errors During Recovery

| Symptom | Possible cause | Resolution |
|---|---|---|
| **`NotSerializableException`** | An object in the graph is not serializable | Locate the class named in the exception; replace with DTO/ID or remove runtime reference from graph |
| **`InvalidClassException`** | UID or class structure incompatible with old snapshot | Check class version, UID, and compatibility/migration strategy |
| `transient` field is `null` after resume | Field skipped during serialization with no re-initialization step | Rehydrate via a Spring bean or remove reference from flow data |
| Lazy loading failure | Entity/proxy accessed after persistence context closed | Store IDs or DTOs; re-query via service inside an active transaction |
| Displayed data is stale | Snapshot holds old derived values | Recompute from current data sources and check business preconditions |
| Snapshot too large | Storing entity graphs, files, collections, or unneeded data | Shrink DTO, retain only continuation data, and narrow scope |
| Resume fails after deploy | Old snapshot incompatible with new release | Test compatibility, version DTOs, or expire executions cleanly |

When investigating, read the root exception and inspect the object graph at the moment the repository saves the snapshot. Never catch and swallow **`NotSerializableException`**; ignoring it can let the flow continue missing critical state.

## Testing Serializability and Recovery

A unit test can validate a DTO by serializing and deserializing it within the same class version:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;

import org.junit.jupiter.api.Test;

class CheckoutSnapshotTest {

    @Test
    void snapshotCanBeSerializedAndRestored() throws Exception {
        CheckoutSnapshot original = new CheckoutSnapshot(
                "order-42",
                "customer-7",
                "address-9",
                "payment-attempt-3",
                java.time.Instant.parse("2026-01-10T10:15:30Z"));

        byte[] bytes;
        try (ByteArrayOutputStream buffer = new ByteArrayOutputStream();
             ObjectOutputStream output = new ObjectOutputStream(buffer)) {
            output.writeObject(original);
            output.flush();
            bytes = buffer.toByteArray();
        }

        CheckoutSnapshot restored;
        try (ByteArrayInputStream buffer = new ByteArrayInputStream(bytes);
             ObjectInputStream input = new ObjectInputStream(buffer)) {
            restored = (CheckoutSnapshot) input.readObject();
        }

        assertEquals(original.getOrderId(), restored.getOrderId());
        assertEquals(original.getCustomerId(), restored.getCustomerId());
        assertEquals(
                original.getShippingAddressId(),
                restored.getShippingAddressId());
    }
}
~~~

This test proves only that the DTO and its current object graph survive Java serialization. It does not prove Web Flow's repository, session store, cluster replication, or business recovery workflow works properly.

At integration level, verify further:

1. Start the flow, enter data, and save required values in scope.
2. Issue a subsequent request so the repository executes its configured persistence flow.
3. Resume the flow using the execution key and confirm user-entered data remains intact.
4. Verify `transient` fields are not assumed to recover automatically.
5. Run the recovery action and confirm derived data reloads from services.
6. Modify or delete underlying business records before resuming; verify the flow handles the updated state per business rules.
7. If deployment uses session passivation, replication, or mixed app versions, test those scenarios in a matching environment.

For critical flows, also test corrupted snapshots, expired executions, and revoked permissions. The journey must recover cleanly without letting stale data trigger duplicate operations or violate current state.

## Checklist for Designing Recoverable Data

Before placing an object into flow scope or conversation scope, review:

- [ ] Identified the real repository and execution persistence mechanism.
- [ ] Audited the full object graph if persistence uses serialization.
- [ ] DTO holds only essential data—no services or runtime resources.
- [ ] All collections and nested elements comply with the storage mechanism.
- [ ] Any **`transient`** fields have a rehydration plan if needed after resume.
- [ ] Business IDs are used to query fresh state when required.
- [ ] Derived values are recomputed instead of trusting stale snapshots.
- [ ] Compatibility strategy exists when classes change or old snapshots remain.
- [ ] Unit serialize/deserialize tests and flow resume integration tests exist.
- [ ] Handling exists for expired executions, missing records, and recovery errors.

## Takeaways

- **`Serializable`** enables participation in Java serialization; the entire referenced object graph must also match the active storage mechanism.
- **`transient`** skips a field during default serialization. Reference fields become **`null`** after deserialization and are never automatically re-injected by Spring.
- Store compact DTOs alongside business IDs; obtain services from the Spring container and reload authoritative data through an explicit recovery step.
- Choose scopes by data lifecycle. Longer scopes do not guarantee data durability or consistency with current business state.
- Test serialization, execution resumption, data recovery, version compatibility, and error branches before relying on flow snapshots in production.
