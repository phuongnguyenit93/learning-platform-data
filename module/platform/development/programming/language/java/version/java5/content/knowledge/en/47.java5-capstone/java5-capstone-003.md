# Modeling Domain States with Enum and EnumMap

## 1. Problem Statement: Rule-Driven Order States

An order typically passes through states such as created, confirmed, processing, handed over to the carrier, and delivered. Some orders may be cancelled before processing. The current state determines which actions are allowed next.

If states are stored as arbitrary strings, code easily suffers from typos, inconsistent comparisons, and scattered transition conditions. If arbitrary integers are used, the meaning of each value is hard to read and risks confusion when reordering.

Java 5 introduced enum, EnumSet, and EnumMap. These are well-suited tools for modeling a finite set of states:

- **enum** defines the valid states of the domain.
- **EnumSet** represents the set of reachable next states.
- **EnumMap** maps a state to related data, such as allowed transitions or order counts.

This lab builds a small order workflow. The goal is to keep transition rules centralized, validate every transition, update statistics consistently, and provide safe snapshots to readers.

## 2. Defining Lifecycle and State Transition Rules

Before writing the enum, clearly define the business lifecycle. Example in this lesson:

| Current State | Valid Next States | Meaning |
| --- | --- | --- |
| CREATED | CONFIRMED, CANCELLED | Order just created; can be confirmed or cancelled |
| CONFIRMED | PROCESSING, CANCELLED | Confirmed; start processing or cancel before processing |
| PROCESSING | SHIPPED | Being prepared; move to shipping |
| SHIPPED | DELIVERED | Carrier has received goods; awaiting delivery |
| DELIVERED | None | Terminal state |
| CANCELLED | None | Terminal state |

The business rules are shown in the diagram:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> CONFIRMED
    CREATED --> CANCELLED
    CONFIRMED --> PROCESSING
    CONFIRMED --> CANCELLED
    PROCESSING --> SHIPPED
    SHIPPED --> DELIVERED
    DELIVERED --> [*]
    CANCELLED --> [*]
```

This is an illustrative workflow. Real systems may have additional states for pending payment, refund, failed delivery, or returns. Each new state requires a definition, entry/exit conditions, and business-approved transition rules.

Do not allow transitioning from DELIVERED back to PROCESSING or from CANCELLED to CONFIRMED just because a technical API can assign any enum value. The state machine must protect domain invariants.

## 3. Declaring an Enum for Domain States

An enum represents a fixed set of values at compile time. Each enum constant is a unique instance of the enum type within the class loader that defined that type and can hold fields, constructors, and methods like a regular Java type.

```java
public enum OrderState {
    CREATED("created", false),
    CONFIRMED("confirmed", false),
    PROCESSING("processing", false),
    SHIPPED("shipped", false),
    DELIVERED("delivered", true),
    CANCELLED("cancelled", true);

    private final String code;
    private final boolean terminal;

    OrderState(String code, boolean terminal) {
        this.code = code;
        this.terminal = terminal;
    }

    public String getCode() {
        return code;
    }

    public boolean isTerminal() {
        return terminal;
    }

    public static OrderState fromCode(String code) {
        if (code == null) {
            throw new IllegalArgumentException(
                    "Order state code must not be null");
        }

        for (OrderState state : values()) {
            if (state.code.equals(code)) {
                return state;
            }
        }

        throw new IllegalArgumentException(
                "Unknown order state code: " + code);
    }
}
```

The enum here provides three pieces of information:

- Constant names like CREATED or SHIPPED used in code.
- Stable business codes like created or shipped for exchanging with storage systems.
- A terminal flag indicating whether the state has ended its lifecycle.

An enum constructor cannot be called directly from outside. Constants are created when the enum is initialized and reused everywhere referencing the same enum type in the defining class loader.

### 3.1. Why Not Use ordinal as a Storage Code?

Every enum has an ordinal() method returning its 0-based declaration position. This value is useful for certain internal operations, but it is not a stable business code.

If you store ordinal in a database, inserting a new constant in the middle of the list can cause old records to be interpreted as different states. Declaration order should not become a data contract.

Store explicit codes such as created, confirmed, or shipped. This code can remain stable even if the Java constant name is renamed during refactoring.

### 3.2. Enums Fit Closed Value Sets

Enums fit when values are defined by the domain and change in a controlled manner across software versions. They do not fit data that users can add arbitrarily at runtime, such as administrator-created label names.

If a system receives a new state code from an external service that the current application version does not recognize, a compatibility policy is needed: reject, quarantine the record, keep the raw code for later handling, or upgrade the application. Do not silently coerce an unknown code into another state.

## 4. EnumSet: The Set of Reachable States

EnumSet is a specialized Set for enums. It only holds constants of the same enum type and suits small, finite sets such as state transition edges.

Common factories:

| Factory | Purpose |
| --- | --- |
| noneOf(OrderState.class) | Create an empty set |
| allOf(OrderState.class) | Create a set containing all constants |
| of(CREATED, CONFIRMED) | Create a set from specific constants |
| complementOf(set) | Create a complement set |
| copyOf(set) | Create a copy from an enum set |

Example:

```java
EnumSet<OrderState> cancellableFrom =
        EnumSet.of(
                OrderState.CREATED,
                OrderState.CONFIRMED);

if (cancellableFrom.contains(OrderState.PROCESSING)) {
    System.out.println("Cancellation is allowed");
}
```

EnumSet does not accept null elements. It is optimized for enums and has a more compact representation than a general HashSet in typical cases. There is no need to manually build an integer bitmask to simulate enum states.

Do not return an internal EnumSet directly to callers if callers could mutate it. If exposing a state set is needed, return a copy or an unmodifiable view.

## 5. EnumMap: Mapping States to Data

EnumMap is a specialized Map whose keys belong to an enum type. In a workflow, it can serve two purposes:

1. Mapping the current state to the set of allowed next states.
2. Mapping each state to the count of orders currently in that state.

Initialize with a class token:

```java
EnumMap<OrderState, Integer> counts =
        new EnumMap<OrderState, Integer>(OrderState.class);

for (OrderState state : OrderState.values()) {
    counts.put(state, Integer.valueOf(0));
}
```

Passing OrderState.class lets EnumMap know the key type even when the map is empty. The constructor taking another Map cannot infer the enum type if the source map is empty and not an EnumMap.

EnumMap does not allow null keys. It allows null values per the Map contract, though for counters or transition tables you should initialize completely and avoid using null to represent a special state.

Entries are iterated in the natural order of the enum, i.e., constant declaration order. This property is useful when displaying statistics in a stable order.

## 6. Centralizing the State Transition Table

Do not scatter if/else state transition conditions across every controller or service. The transition table should be initialized once and read-only during operation.

```java
private static final EnumMap<OrderState, EnumSet<OrderState>>
        ALLOWED_TRANSITIONS = createTransitionTable();

private static EnumMap<OrderState, EnumSet<OrderState>>
        createTransitionTable() {
    EnumMap<OrderState, EnumSet<OrderState>> table =
            new EnumMap<OrderState, EnumSet<OrderState>>(
                    OrderState.class);

    for (OrderState state : OrderState.values()) {
        table.put(
                state,
                EnumSet.noneOf(OrderState.class));
    }

    allow(table,
            OrderState.CREATED,
            OrderState.CONFIRMED,
            OrderState.CANCELLED);

    allow(table,
            OrderState.CONFIRMED,
            OrderState.PROCESSING,
            OrderState.CANCELLED);

    allow(table,
            OrderState.PROCESSING,
            OrderState.SHIPPED);

    allow(table,
            OrderState.SHIPPED,
            OrderState.DELIVERED);

    return table;
}

private static void allow(
        EnumMap<OrderState, EnumSet<OrderState>> table,
        OrderState from,
        OrderState... targets) {
    EnumSet<OrderState> allowed = table.get(from);

    for (int i = 0; i < targets.length; i++) {
        allowed.add(targets[i]);
    }
}
```

Every state has a target set, including terminal states. DELIVERED and CANCELLED have empty sets, so there are no valid transitions from them.

Varargs are used to declare one or more targets in a single call. This is Java 5 syntax. The table is kept private; do not return internal EnumSet instances externally because callers could modify workflow rules.

### 6.1. Checking State Transitions

The validation rule is concise:

```java
private static boolean canTransition(
        OrderState current,
        OrderState target) {
    if (current == null || target == null) {
        return false;
    }

    EnumSet<OrderState> allowed =
            ALLOWED_TRANSITIONS.get(current);
    return allowed.contains(target);
}
```

This method only checks transition edges. Other business conditions such as paid status, sufficient inventory, or a shipping address must be verified by the domain/service before performing the transition.

Do not confuse a graph-valid state transition with a business command meeting all execution conditions. For example, CONFIRMED can move to PROCESSING in the state machine, yet the service must still check stock and fulfillment conditions.

## 7. Designing the Order Aggregate

An Order holds an identifier, current state, and change version. State is only modified through the workflow service to protect transition rules and counters.

Model example:

```java
private static final class Order {
    private final String id;
    private OrderState state;
    private long version;

    private Order(String id) {
        this.id = id;
        this.state = OrderState.CREATED;
        this.version = 0L;
    }
}
```

Fields are not exposed directly. Order is an internal aggregate in the example; external code cannot assign state directly to bypass the workflow.

Version increments after each successful transition. In persistent applications, version can serve as an optimistic locking token. For example, updating the database conditionally by id and current version; if zero rows are updated, another transaction changed the order.

## 8. Immutable Snapshots for Reading State

Do not return mutable Order objects or the internal count map directly to callers. A snapshot only holds the data needed for display:

```java
public static final class OrderSnapshot {
    private final String id;
    private final OrderState state;
    private final long version;

    private OrderSnapshot(
            String id,
            OrderState state,
            long version) {
        this.id = id;
        this.state = state;
        this.version = version;
    }

    public String getId() {
        return id;
    }

    public OrderState getState() {
        return state;
    }

    public String getStateCode() {
        return state.getCode();
    }

    public long getVersion() {
        return version;
    }
}
```

The snapshot uses final fields and provides no setters. Callers can retain the snapshot without mutating the aggregate.

When returning statistics, the workflow service also creates a new EnumMap and wraps it with Collections.unmodifiableMap. The view cannot be modified and does not point to the internal map being updated by the service.

## 9. Building OrderWorkflow with EnumMap

The complete example below uses Java 5 syntax. The workflow service manages in-memory orders, the transition table, and order counts per state.

```java
import java.util.Collections;
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.HashMap;
import java.util.Map;

public final class OrderWorkflow {

    public enum OrderState {
        CREATED("created", false),
        CONFIRMED("confirmed", false),
        PROCESSING("processing", false),
        SHIPPED("shipped", false),
        DELIVERED("delivered", true),
        CANCELLED("cancelled", true);

        private final String code;
        private final boolean terminal;

        OrderState(String code, boolean terminal) {
            this.code = code;
            this.terminal = terminal;
        }

        public String getCode() {
            return code;
        }

        public boolean isTerminal() {
            return terminal;
        }

        public static OrderState fromCode(String code) {
            if (code == null) {
                throw new IllegalArgumentException(
                        "State code must not be null");
            }
            for (OrderState state : values()) {
                if (state.code.equals(code)) {
                    return state;
                }
            }
            throw new IllegalArgumentException(
                    "Unknown state code: " + code);
        }
    }

    public static final class OrderSnapshot {
        private final String id;
        private final OrderState state;
        private final long version;

        private OrderSnapshot(
                String id,
                OrderState state,
                long version) {
            this.id = id;
            this.state = state;
            this.version = version;
        }

        public String getId() {
            return id;
        }

        public OrderState getState() {
            return state;
        }

        public String getStateCode() {
            return state.getCode();
        }

        public long getVersion() {
            return version;
        }
    }

    private static final class Order {
        private final String id;
        private OrderState state;
        private long version;

        private Order(String id) {
            this.id = id;
            this.state = OrderState.CREATED;
            this.version = 0L;
        }
    }

    private static final EnumMap<OrderState, EnumSet<OrderState>>
            ALLOWED_TRANSITIONS = createTransitionTable();

    private final Map<String, Order> orders =
            new HashMap<String, Order>();

    private final EnumMap<OrderState, Long> counts =
            new EnumMap<OrderState, Long>(OrderState.class);

    public OrderWorkflow() {
        for (OrderState state : OrderState.values()) {
            counts.put(state, Long.valueOf(0L));
        }
    }

    private static EnumMap<OrderState, EnumSet<OrderState>>
            createTransitionTable() {
        EnumMap<OrderState, EnumSet<OrderState>> table =
                new EnumMap<OrderState, EnumSet<OrderState>>(
                        OrderState.class);

        for (OrderState state : OrderState.values()) {
            table.put(
                    state,
                    EnumSet.noneOf(OrderState.class));
        }

        allow(table, OrderState.CREATED,
                OrderState.CONFIRMED, OrderState.CANCELLED);
        allow(table, OrderState.CONFIRMED,
                OrderState.PROCESSING, OrderState.CANCELLED);
        allow(table, OrderState.PROCESSING,
                OrderState.SHIPPED);
        allow(table, OrderState.SHIPPED,
                OrderState.DELIVERED);

        return table;
    }

    private static void allow(
            EnumMap<OrderState, EnumSet<OrderState>> table,
            OrderState from,
            OrderState... targets) {
        EnumSet<OrderState> allowed = table.get(from);
        for (int i = 0; i < targets.length; i++) {
            allowed.add(targets[i]);
        }
    }

    public synchronized void createOrder(String rawId) {
        if (rawId == null || rawId.trim().length() == 0) {
            throw new IllegalArgumentException(
                    "Order id must not be empty");
        }

        String id = rawId.trim();
        if (orders.containsKey(id)) {
            throw new IllegalArgumentException(
                    "Order already exists: " + id);
        }

        Order order = new Order(id);
        orders.put(id, order);
        increment(OrderState.CREATED);
        verifyCounts();
    }

    public synchronized boolean transitionOrder(
            String id,
            OrderState target) {
        if (target == null) {
            throw new IllegalArgumentException(
                    "Target state must not be null");
        }

        Order order = orders.get(id);
        if (order == null) {
            throw new IllegalArgumentException(
                    "Order not found: " + id);
        }

        OrderState current = order.state;

        // Lệnh lặp lại cùng trạng thái là no-op để hỗ trợ retry an toàn.
        if (current == target) {
            return false;
        }

        EnumSet<OrderState> allowed =
                ALLOWED_TRANSITIONS.get(current);
        if (!allowed.contains(target)) {
            throw new IllegalStateException(
                    "Transition is not allowed: "
                    + current + " -> " + target);
        }

        decrement(current);
        increment(target);
        order.state = target;
        order.version++;

        verifyCounts();
        return true;
    }

    public synchronized OrderSnapshot getOrderSnapshot(String id) {
        Order order = orders.get(id);
        if (order == null) {
            throw new IllegalArgumentException(
                    "Order not found: " + id);
        }

        return new OrderSnapshot(
                order.id,
                order.state,
                order.version);
    }

    public synchronized Map<OrderState, Long> getCountsSnapshot() {
        EnumMap<OrderState, Long> copy =
                new EnumMap<OrderState, Long>(OrderState.class);
        copy.putAll(counts);
        return Collections.unmodifiableMap(copy);
    }

    private void increment(OrderState state) {
        Long current = counts.get(state);
        counts.put(
                state,
                Long.valueOf(current.longValue() + 1L));
    }

    private void decrement(OrderState state) {
        Long current = counts.get(state);
        if (current == null || current.longValue() <= 0L) {
            throw new IllegalStateException(
                    "Invalid state count for " + state);
        }
        counts.put(
                state,
                Long.valueOf(current.longValue() - 1L));
    }

    private void verifyCounts() {
        long total = 0L;
        for (OrderState state : OrderState.values()) {
            Long count = counts.get(state);
            if (count == null || count.longValue() < 0L) {
                throw new IllegalStateException(
                        "Invalid count for " + state);
            }
            total += count.longValue();
        }

        if (total != orders.size()) {
            throw new IllegalStateException(
                    "State counts do not match order registry");
        }
    }

    public static void main(String[] args) {
        OrderWorkflow workflow = new OrderWorkflow();

        workflow.createOrder("ORD-1001");
        workflow.createOrder("ORD-1002");

        workflow.transitionOrder(
                "ORD-1001", OrderState.CONFIRMED);
        workflow.transitionOrder(
                "ORD-1001", OrderState.PROCESSING);
        workflow.transitionOrder(
                "ORD-1001", OrderState.SHIPPED);

        workflow.transitionOrder(
                "ORD-1002", OrderState.CANCELLED);

        OrderSnapshot order =
                workflow.getOrderSnapshot("ORD-1001");
        System.out.println(
                order.getId() + " -> "
                + order.getStateCode()
                + ", version=" + order.getVersion());

        Map<OrderState, Long> counts =
                workflow.getCountsSnapshot();
        for (OrderState state : OrderState.values()) {
            System.out.println(
                    state + ": " + counts.get(state));
        }
    }
}
```

The example groups the enum, state machine, aggregate, snapshot, and statistics into one class for easy execution. In a real application, OrderState, Order, OrderWorkflow, and OrderSnapshot can be split into separate files according to the package structure.

## 10. Analyzing How EnumMap Works with the State Machine

The workflow has two EnumMaps with different roles:

| Map | Key | Value | Purpose |
| --- | --- | --- | --- |
| ALLOWED_TRANSITIONS | OrderState | EnumSet<OrderState> | Allowed destination states |
| counts | OrderState | Long | Number of orders currently in that state |

The transition table is read-only configuration after initialization. The counts map is data that changes per order.

On a successful state transition, the service performs within the same synchronized block:

1. Read the current state.
2. Check whether the target state is in the allowed EnumSet.
3. Decrement the count of the old state.
4. Increment the count of the new state.
5. Update the Order's state and version.
6. Verify the total order count invariant.

These steps reside in a synchronized method so other threads cannot observe a half-completed update. In the in-memory example, the same monitor protects the registry, order states, and counts.

## 11. Why Is EnumMap Better Suited Than HashMap Here?

HashMap can use an enum as a key, but EnumMap clearly expresses the intent that keys belong to a fixed enum type.

| Criterion | EnumMap | HashMap |
| --- | --- | --- |
| Key | A single enum type | Any key type per generics |
| Iteration order | Enum declaration order | No guaranteed order |
| Null key | Not allowed | One null key allowed |
| Representation | Specialized for enums | General hash structure |
| Empty map creation | Pass enum class token | No class token needed |

For transition tables and per-enum statistics, EnumMap makes code more self-documenting and readable. HashMap remains appropriate for the order registry keyed by ID because ID is a dynamic string, not an enum.

Do not use EnumMap for every Map in an application. Choose based on key type and data semantics.

## 12. EnumSet vs. List or General Set

EnumSet fits state sets because:

- All elements belong to the same enum.
- No duplicate elements exist.
- Calling contains directly expresses whether a transition is allowed.
- No need to compare strings or arbitrary integer codes.

Do not use List<OrderState> for the transition table if the domain needs a deduplicated set. A List can contain the same target multiple times and does not clearly express set membership semantics.

If a specific business ordering is needed, model that ordering as an explicit rule. Enum declaration order is merely declaration order, not automatically workflow order.

## 13. Synchronization and Multi-Thread Safety

EnumMap and EnumSet are not automatically synchronized. If multiple threads modify a map concurrently, the application must protect access itself.

In the example:

- Public methods reading/writing OrderWorkflow state are all synchronized.
- Order is a private class and cannot be modified directly from outside.
- The ALLOWED_TRANSITIONS table is private configuration, read-only after static initialization.
- Statistics snapshots are copied under the lock and returned as unmodifiable.

Do not return the internal EnumMap to callers. If a caller holds that reference, it could observe changing data or alter counts unintentionally.

Under high workloads, a single lock can reduce throughput. In that case, you can partition by aggregate or use database transactions to protect invariants. Do not remove synchronized from the example without replacing it with a clearly proven synchronization mechanism.

### 13.1. Boundaries of the In-Memory Example

Synchronized only coordinates threads within a single instance and single JVM. It does not protect two application instances running in separate processes or nodes.

In a distributed system:

- Read state from the authoritative data source.
- Check the transition and update within a single transaction.
- Use optimistic locking/versioning or appropriate locking mechanisms.
- Update state and history records in the same transaction.
- Publish domain events via a transactional outbox if events need to be sent to a broker.

Do not treat an in-memory EnumMap within one JVM as distributed state storage or a durable data source.

## 14. Idempotency and Handling Repeated Commands

The example returns false when target matches the current state. This is a simple way to handle duplicate commands: requesting CREATED to CREATED does not increment version or change counts.

However, matching target state alone is not enough to identify every duplicate request. In real APIs, a command may need an idempotency key, request ID, or event ID. If the same command is resent after a timeout, the service needs to know whether it is a retry of a prior operation or a new business request.

Do not automatically treat every repeated transition as a success in every domain. Some systems must return an error when clients send an invalid command; the no-op policy in this example is a design choice that must be documented.

## 15. Persisting Enum States to a Database or Message

When persisting, use the stable code defined in the enum:

```java
String stateCode = orderSnapshot.getStateCode();

OrderWorkflow.OrderState restored =
        OrderWorkflow.OrderState.fromCode(stateCode);
```

Avoid storing ordinal. Avoid relying on toString() unless overridden and designated as a data contract; by default toString() returns the constant name, which should not be used as a stable integration code.

If a database or message contains a code not recognized by the application version, fromCode rejects it. In production, a clear migration and version compatibility process is required:

- Deploy consumers that understand the new code before producers emit it.
- Keep mappings for legacy codes during transition phases.
- Do not map unrecognized codes to an arbitrary valid state.
- Record incompatible records for investigation and recovery.

## 16. Separating State, Command, and Event

Three concepts are often mixed up:

| Concept | Meaning | Example |
| --- | --- | --- |
| State | Current state of the aggregate | SHIPPED |
| Command | Request to perform an action | ShipOrder |
| Event | Fact that has occurred | OrderShipped |

The OrderState enum models state. It should not contain all commands or events merely because those names relate to the order lifecycle.

For example, ShipOrder is a request; OrderShipped is an event after the state transition succeeds; SHIPPED is the current state held by the aggregate.

Separating these three concepts makes retries, auditing, message delivery, and state history much clearer.

## 17. Extending Rules with Business Guards

The EnumMap/EnumSet table only describes state transition edges. Some transitions require additional conditions:

| Transition | Possible Guard Needed |
| --- | --- |
| CREATED -> CONFIRMED | Valid address, active cart |
| CONFIRMED -> PROCESSING | Payment confirmed, sufficient stock |
| PROCESSING -> SHIPPED | Packing complete, tracking number assigned |
| SHIPPED -> DELIVERED | Delivery confirmation from carrier |

Separate guard checks from the state set structure. One approach is for the service to verify data and permissions before asking the aggregate to transition. Do not put database queries, payment gateway calls, or network calls inside EnumMap or an enum constructor.

When a guard fails, the state must not change and counts must remain untouched. If an operation spans multiple external systems, an appropriate orchestration or saga workflow is needed; updating an in-memory enum cannot create a distributed transaction.

## 18. Testing the State Machine and EnumMap

Tests must verify valid transitions, rejected transitions, and statistical invariants:

| Case | Expected Outcome |
| --- | --- |
| Create new order | State is CREATED, counts.CREATED increases by 1 |
| CREATED -> CONFIRMED | Succeeds, both state counts update properly |
| CONFIRMED -> PROCESSING | Succeeds |
| PROCESSING -> SHIPPED | Succeeds |
| SHIPPED -> DELIVERED | Succeeds, terminal state |
| CREATED -> SHIPPED | Rejected |
| DELIVERED -> PROCESSING | Rejected |
| CANCELLED -> CONFIRMED | Rejected |
| Repeat current target | No-op per example policy |
| Duplicate ID | Rejected |
| Blank ID or null target | Rejected |
| Counts snapshot modified by caller | UnsupportedOperationException |

Invariants to check:

- Every Order always has exactly one state.
- No negative counts.
- Sum of counts equals total managed Orders.
- Invalid transitions do not change state, version, or counts.
- Terminal states have no outgoing transition targets.
- The transition table cannot be modified by external code.

For concurrency tests, multiple threads can send transitions for the same order. Results must correspond to a valid sequential ordering; counts must never be lost or duplicated. In database-backed systems, test transactions and optimistic locking at the persistence layer as well.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing state as arbitrary strings | Typos and invalid values | Use enum for closed state sets |
| Storing ordinal in database | Reordering enum corrupts old data | Use explicit stable codes |
| Scattering transition if/else across code | Inconsistent rules | Centralize the state transition table |
| Using HashMap even though keys are always enums | Less clear domain intent and unstable order | Use EnumMap |
| Using List for target sets | Can contain duplicates | Use EnumSet |
| Forgetting to initialize entries for terminal states | get() may return null | Initialize empty EnumSet for every enum constant |
| Exposing internal EnumSet externally | Callers can alter the state machine | Keep private or return a copy |
| Exposing internal counts EnumMap | Callers can alter metrics | Return an unmodifiable defensive copy |
| Assuming EnumMap is thread-safe | Race conditions on concurrent updates | Synchronize or use proper concurrency controls |
| Checking only transition without business guards | Can transition when preconditions are unmet | Check guards before updating |
| Treating synchronized as a distributed lock | Two JVMs can still update concurrently | Use persistence transactions/versioning |
| Treating notifications as durable events | Events can be lost when process stops | Use outbox/event broker for durable delivery |
| Adding enum constants without data migration | Older consumers may not understand new codes | Manage schemas and compatibility by version |

## 20. Practical Exercises

1. Add RETURN_REQUESTED and RETURNED states. Clearly define the transition from DELIVERED and terminal conditions.
2. Add a PAYMENT_PENDING state before CONFIRMED. Update the transition table and test the new edges.
3. Write a method returning the list of allowed next states as a defensive copy.
4. Add a latest transition timestamp field to OrderSnapshot.
5. Add a command ID to distinguish retries from new requests.
6. Write a test ensuring rejected transitions do not alter counts or version.
7. Save the state code into a mock database and restore via fromCode.
8. Describe how to use optimistic locking if two nodes update the same order simultaneously.
9. Add a payment guard before the CONFIRMED -> PROCESSING transition.
10. Design an OrderShipped event emitted after the state-transition transaction commits.

## 21. Principles for Modern Java

- Use enum for finite domain state sets with meaningful names.
- Use EnumSet to describe valid target states.
- Use EnumMap to map enums to rules or per-state metrics.
- Initialize empty EnumMaps with the enum class token and populate entries for every state.
- Never use ordinal as a storage or communication code.
- Keep the transition table private; do not let callers modify internal EnumSets.
- Protect state and count updates within the same synchronized region or transaction.
- Return immutable snapshots or defensive copies to readers.
- Distinguish state, command, event, and business guards.
- Use persistence transactions/versions across multiple processes or nodes.
- Manage enum codes and migrations for cross-version data compatibility.
- Only use Java 5 APIs that remain useful in modern JDKs; do not bring deprecated mechanisms into designs.

## References

- [Java SE 25 API – Enum](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Enum.html) — foundation of enums.
- [Java SE 25 API – EnumSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumSet.html) — specialized Set for enums.
- [Java SE 25 API – EnumMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html) — Map with enum keys to values.
- [Java SE 25 API – Collections.unmodifiableMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html) — creates unmodifiable map views.
- [Java Language Specification – Enum Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.9) — rules for declaring and using enums.
