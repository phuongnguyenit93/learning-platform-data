# `final` Fields, Immutability, and Safe Object Publication

The `final` keyword allows Java to represent values that cannot be reassigned after initialization. For fields, `final` also carries special significance in the Java Memory Model (JMM): if an object is properly constructed, other threads can observe the values set for `final` fields even in certain situations where the reference is shared without conventional synchronization mechanisms.

However, `final` does not automatically turn an entire object graph immutable and does not replace all safe publication rules. A `final` reference can point to a `List` that is still mutated; non-final fields still need to be properly published and synchronized; and if `this` escapes from the constructor prematurely, the special guarantee of `final` fields can be broken.

This lesson belongs to the **JMM and Synchronization** chapter of the RUNTIME_JVM_RUNTIME module. The module explores how the JVM executes bytecode, manages memory and threads; in this lesson, the focus is on the relationship between constructors, final-field semantics, immutability, happens-before, and how objects are published to other threads.

After this lesson, you will be able to:

- Explain how `final` fields are assigned and what the JMM guarantees when reading them.
- Distinguish final-field semantics from safe publication via happens-before.
- Recognize shallow immutability, mutable objects held by `final` references, and the need for defensive copies.
- Detect cases of `this` escape inside constructors.
- Choose `volatile`, `synchronized`, class initialization, thread lifecycle, or concurrent utilities to publish objects.
- Explain why safe publication does not automatically protect mutations occurring after publication.
- Analyze double-checked locking and common visibility bugs.
- Design and test immutable objects or shared state under the JMM.

## 1. `final` Fields Have Two Roles

At the language level, `final` restricts reassignment of a variable or field. At the JMM level, `final` instance fields also have special visibility rules tied to the object construction process.

```java
final class Endpoint {
    private final String host;
    private final int port;

    Endpoint(String host, int port) {
        this.host = host;
        this.port = port;
    }

    String host() {
        return host;
    }

    int port() {
        return port;
    }
}
```

After the constructor assigns `host` and `port`, external code cannot reassign these two fields through normal Java source code. If the object is properly constructed, the JMM also guarantees that threads reading the `final` fields will see the values set in the constructor according to final-field semantics.

Two aspects must be kept distinct:

- **Language rules:** a `final` field must be assigned according to definite-assignment rules and cannot be reassigned after valid initialization completes.
- **Memory rules:** the JMM defines a *freeze action* for `final` fields when the constructor setting them finishes; reading a `final` field afterward carries a special visibility guarantee if the object was properly constructed.

## 2. Final-Field Semantics in the JMM

The JMM defines a special guarantee for `final` fields to support objects that are constructed and then shared. When the constructor setting the `final` field finishes, the JVM applies freeze semantics to that field. If `this` does not escape during construction, a thread reading a properly constructed object sees the `final` field value assigned by the constructor, even if the reference was published via a non-volatile write.

Example:

```java
final class Snapshot {
    final int version;
    int checksum;

    Snapshot() {
        version = 7;
        checksum = 700;
    }
}

class Holder {
    static Snapshot shared; // Not volatile, not synchronized
}
```

Suppose thread A executes:

```java
Holder.shared = new Snapshot();
```

and thread B reads:

```java
Snapshot current = Holder.shared;
if (current != null) {
    System.out.println(current.version);
    System.out.println(current.checksum);
}
```

If thread B observes the `current` reference, final-field semantics guarantee it sees `version == 7`, provided the object was properly constructed. However, there is no analogous guarantee for `checksum`, because it is a non-final field and writing/reading `Holder.shared` has a data race.

In addition, thread B is not guaranteed to see the new reference immediately. Final-field semantics do not turn the write to `Holder.shared` into a volatile write and do not guarantee when the reference becomes visible to thread B.

### 2.1. Visualizing Freeze and Final-Field Reads

```mermaid
sequenceDiagram
    participant A as Thread A: constructor
    participant H as Shared reference
    participant B as Thread B: reader
    A->>A: Assign final version = 7
    A->>A: Assign non-final checksum = 700
    A->>A: Constructor finishes, final-field freeze
    A->>H: Write reference (unsynchronized)
    B->>H: Read reference if observable
    B->>B: Read final version: sees initialized value
    B->>B: Read non-final checksum: no equivalent guarantee
```

The diagram illustrates the difference between final-field semantics and ordinary publication. It is not the sole CPU execution schedule; the JMM defines valid outcomes through memory ordering rules.

### 2.2. Requirement: The Object Must Be Properly Constructed

The `final`-field guarantee relies on the constructor not letting the `this` reference escape outside before the object finishes construction. If another thread obtains the object while the constructor is still running, that thread can observe an incomplete state and the final-field guarantee no longer applies as expected.

A properly constructed object typically requires:

1. Initializing required fields inside the constructor.
2. Not publishing `this` outside before the constructor completes.
3. Not allowing callbacks or other threads to access the object while state is still being set up.
4. Not modifying `final` fields through mechanisms outside normal Java rules after construction.

Avoid using final-field semantics as an excuse to publish objects carelessly. Safe publication via happens-before remains the clearer and more general choice.

## 3. A `final` Reference Does Not Mean an Immutable Object

`final` on a reference only prevents reassigning the reference to a different object. It does not make the referenced object immutable.

```java
final class Team {
    private final List<String> members;

    Team(List<String> members) {
        this.members = members;
    }

    List<String> members() {
        return members;
    }
}
```

The `members` field cannot be reassigned after the constructor, yet the caller can still modify the original list:

```java
List<String> input = new ArrayList<>();
input.add("An");

Team team = new Team(input);
input.add("Binh");

System.out.println(team.members()); // May show both An and Binh
```

The caller can also call `team.members().clear()` because the accessor returns a mutable reference. `final` does not protect the contents of the collection.

### 3.1. Shallow Immutability and Deep Immutability

- **Shallow immutability:** reference fields cannot be replaced, yet the referenced objects can still change.
- **Deep immutability:** the state that the object exposes or depends on cannot be changed through any permitted access path.

Deep immutability is harder to achieve because you must consider the entire object graph, nested collections, arrays, mutable date/time objects, callbacks, and returned references.

### 3.2. Defensive Copies When Accepting Data

If a constructor retains a collection from a caller, create an appropriate copy:

```java
final class Team {
    private final List<String> members;

    Team(List<String> members) {
        this.members = List.copyOf(members);
    }

    List<String> members() {
        return members;
    }
}
```

`List.copyOf()` creates a list that cannot be modified through standard collection APIs and decouples the list structure from the input collection. It does not deep-copy individual elements. If elements are mutable objects, the caller can still change the internal state of those elements.

For arrays:

```java
final class Digest {
    private final byte[] bytes;

    Digest(byte[] bytes) {
        this.bytes = bytes.clone();
    }

    byte[] bytes() {
        return bytes.clone();
    }
}
```

Copying on input prevents the caller from modifying the internal array through the input reference; copying on return prevents the caller from directly modifying the internal array. For arrays containing mutable objects, `clone()` only shallow-copies element references.

### 3.3. Do Not Return Mutable Internal State

A class with `private final` fields can still be modified from outside if an accessor returns a mutable reference:

```java
final class Settings {
    private final Map<String, String> values;

    Settings(Map<String, String> values) {
        this.values = new HashMap<>(values);
    }

    Map<String, String> values() {
        return values; // Exposes mutable state
    }
}
```

You can return an unmodifiable view or a copy:

```java
Map<String, String> values() {
    return Map.copyOf(values);
}
```

`Map.copyOf()` is also a shallow copy. If the map contains mutable values, consider copying each value or designing immutable value types.

## 4. Practical Conditions for Designing Immutable Objects

An immutable value object typically follows these principles:

1. Declare the class `final` or protect inheritance design appropriately so subclasses cannot alter semantics.
2. Declare state fields as `private final`.
3. Assign all required fields in the constructor and validate invariants before the constructor exits.
4. Provide no setters or methods that mutate state.
5. Defensively copy mutable data on input and output.
6. Do not let `this` escape in the constructor.
7. Do not store callbacks or external objects that can alter internal state without control.
8. Use immutable types for nested values whenever possible.

Example:

```java
public final class ServerConfig {
    private final String host;
    private final int port;
    private final List<String> protocols;

    public ServerConfig(String host, int port, List<String> protocols) {
        this.host = Objects.requireNonNull(host, "host");
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("Invalid port");
        }
        this.port = port;
        this.protocols = List.copyOf(protocols);
    }

    public String host() {
        return host;
    }

    public int port() {
        return port;
    }

    public List<String> protocols() {
        return protocols;
    }
}
```

This class has state assigned once, exposes no mutation API, and copies the input list structure. Because elements in `protocols` are `String`, which are also immutable, this object graph is easier to keep immutable.

### 4.1. Records Are Also Only Shallowly Immutable

Record components are represented by `private final` fields, yet records do not automatically deep-copy mutable values:

```java
record UserProfile(String name, List<String> roles) {}
```

A caller can still mutate the passed-in list if the record keeps that exact reference. A compact constructor can be used to copy:

```java
record UserProfile(String name, List<String> roles) {
    UserProfile {
        roles = List.copyOf(roles);
    }
}
```

Records suit data carriers with clear semantics; how deeply immutable they are still depends on each component's type and how constructors/accessors handle them.

## 5. `this` Escape: How Construction Safety Is Broken

A `this` escape happens when a constructor exposes the object's reference externally before finishing state setup. Another thread or callback can access the object while some fields still hold default values or invalid states.

### 5.1. Assigning `this` to a Static Field

```java
final class RegistryEntry {
    static RegistryEntry latest;

    final int id;
    int state;

    RegistryEntry(int id) {
        latest = this; // Premature escape
        this.id = id;
        this.state = 1;
    }
}
```

Another thread can read `RegistryEntry.latest` before the constructor finishes. It can observe an incomplete object. The final-field guarantee for `id` is compromised because `this` escaped before the `final` field was assigned and the constructor completed.

### 5.2. Registering a Listener in the Constructor

```java
final class Subscriber {
    final String name;
    int processed;

    Subscriber(EventBus bus, String name) {
        bus.register(this); // Callback may run immediately
        this.name = name;
        this.processed = 0;
    }

    void onEvent(Event event) {
        System.out.println(name + " " + processed);
    }
}
```

If `EventBus` invokes the callback during or immediately after `register`, `onEvent()` can execute before `name` is assigned. Even though `name` is `final`, letting `this` escape before constructor completion means the object is not properly constructed.

### 5.3. Starting a Thread from the Constructor

```java
final class Worker {
    final int id;
    int state;

    Worker() {
        id = 10;
        new Thread(() -> System.out.println(id + " " + state)).start();
        state = 1;
    }
}
```

The new thread can run before the constructor finishes and read `state` at its default value `0`; it can also read `1` if the constructor performed the assignment before the thread read it. `id` is assigned before `Thread.start()`, so the happens-before edge of `start()` publishes that assignment to the new thread. Even so, starting a thread before the constructor completes still leaks `this`; if additional fields or invariants are set after `start()`, the thread can observe an incomplete state.

### 5.4. Calling an Overridable Method from the Constructor

```java
class Base {
    Base() {
        initialize();
    }

    void initialize() {}
}

class Child extends Base {
    final String label = "ready";

    @Override
    void initialize() {
        System.out.println(label);
    }
}
```

`Base`'s constructor dispatches to `Child.initialize()` before `Child`'s field initializers run. At that point, `label` still holds the default value `null`. This is an object construction ordering issue; if the method also exposes `this` externally, it can create a `this` escape as well.

### 5.5. How to Prevent `this` Escape

- Only set up state and validate invariants inside the constructor.
- Finish creating the object before registering listeners/callbacks.
- Do not start threads/tasks referencing `this` inside the constructor.
- Do not write `this` into static registries or shared collections inside the constructor.
- Avoid calling overridable methods from the constructor.
- Use a factory method when you need to construct an object and then perform publish/subscribe steps afterward.

Example:

```java
final class Subscriber {
    private final String name;

    private Subscriber(String name) {
        this.name = Objects.requireNonNull(name);
    }

    static Subscriber create(EventBus bus, String name) {
        Subscriber subscriber = new Subscriber(name);
        bus.register(subscriber); // Constructor has completed
        return subscriber;
    }
}
```

This factory prevents callbacks from seeing the object before the constructor completes. If `EventBus` shares the subscriber with other threads, `register()` itself must still provide an appropriate memory consistency guarantee.

## 6. Safe Publication and Happens-Before

Safe publication is a way of passing an object reference from the creating thread to consuming threads such that prior initialization operations are properly published under the JMM.

A happens-before relationship ensures that the effects of an earlier operation can be observed under memory rules at a later operation. It is created by specific synchronization mechanisms, not merely by time passing or one thread having "already run earlier".

Common mechanisms:

| Mechanism | Related relationship |
|---|---|
| `volatile` | A volatile write to a field happens-before subsequent volatile reads of the same field in synchronization order. |
| `synchronized` | Unlocking a monitor happens-before subsequent locks on the same monitor. |
| Class initialization | Completion of class initialization happens-before subsequent active uses under the JLS. |
| `Thread.start()` | Operations before calling `start()` happen-before operations in the started thread. |
| `Thread.join()` | Operations in a thread happen-before another thread completes a successful `join()` on that thread. |
| Concurrent utilities | APIs such as queues, concurrent maps, executors, and futures have documented memory consistency effects. |

Safe publication guarantees that state written prior to the publication point is visible on the receiving side under the synchronization relationship. It does not automatically make subsequent mutations safe if multiple threads concurrently read/write mutable state.

## 7. Publishing via a `volatile` Reference

A `volatile` reference is a direct way to publish an object snapshot:

```java
final class Config {
    final String host;
    final int port;

    Config(String host, int port) {
        this.host = Objects.requireNonNull(host);
        this.port = port;
    }
}

final class ConfigStore {
    private static volatile Config current;

    static void publish(Config next) {
        current = next;
    }

    static Config read() {
        return current;
    }
}
```

The writing thread completes the constructor and then writes `current` (`volatile`). A reading thread reading `current` (`volatile`) observes the initialization operations preceding the volatile write. If the object is immutable, threads can share the snapshot without locking on every read.

### 7.1. A `volatile` Reference Does Not Protect Internal Mutations

```java
final class MutableState {
    int count;
}

private static volatile MutableState state;
```

`volatile` protects reading/writing the `state` reference. It does not turn `state.count` into `volatile`. If one thread modifies `count` while another thread reads `count`, a separate synchronization mechanism is needed, or the object should be replaced with a new immutable snapshot.

A good pattern is to construct a complete new object and publish it via a `volatile` reference:

```java
Config next = loadConfig();
ConfigStore.publish(next);
```

Readers obtain the snapshot once and only read the immutable state of that snapshot.

## 8. Publishing via `synchronized`

If writer and reader share the same monitor, unlock/lock creates happens-before:

```java
final class SynchronizedStore {
    private Config current;

    synchronized void publish(Config next) {
        current = next;
    }

    synchronized Config read() {
        return current;
    }
}
```

When the writer exits `publish()`, the monitor is unlocked. A reader subsequently entering `read()` locks the same monitor; operations before the unlock are published to the reader.

The critical requirement is that both sides lock **the exact same monitor**. If the writer locks `this` while the reader locks a different object, there is no corresponding unlock/lock relationship.

`synchronized` is appropriate when protecting an invariant spanning multiple fields or operations. It also helps coordinate post-publication mutations if all read/write paths adhere to the same lock.

## 9. Publishing via Class Initialization

The JVM synchronizes class initialization. The holder idiom uses this property to create a lazy singleton and publish it safely:

```java
public final class ServiceRegistry {
    private ServiceRegistry() {}

    private static class Holder {
        static final ServiceRegistry INSTANCE = new ServiceRegistry();
    }

    public static ServiceRegistry instance() {
        return Holder.INSTANCE;
    }
}
```

`Holder` is initialized only when `instance()` first accesses `Holder.INSTANCE`. The JVM guarantees that other threads do not proceed with active use of that class before initialization finishes. Therefore, you do not need to write manual locking for this initialization.

Static initializers can fail; if one fails, the class enters an initialization error state and subsequent uses can receive `NoClassDefFoundError`. Keep initializers simple, avoiding I/O or error-prone configuration in static initialization.

## 10. Publishing via Thread Lifecycle and Concurrent Utilities

### 10.1. `Thread.start()`

Actions before calling `start()` happen-before actions in the new thread:

```java
Config config = new Config("api.example", 8443);

Thread worker = new Thread(() -> {
    System.out.println(config.host + ":" + config.port);
});

worker.start();
```

The object is constructed before the thread starts and the reference is passed via closure. The new thread observes initialization actions prior to `start()`.

Do not rely on this guarantee if the thread is started before the object finishes construction or if the object continues to be mutated concurrently without synchronization.

### 10.2. `BlockingQueue`

Actions before placing an object into a `BlockingQueue` happen-before actions after another thread removes or accesses that object according to the queue's memory consistency contract:

```java
BlockingQueue<Config> queue = new LinkedBlockingQueue<>();

// Writer
Config config = new Config("api.example", 8443);
queue.put(config);

// Reader
Config received = queue.take();
System.out.println(received.host);
```

The queue both transfers data and provides thread coordination. Even so, if `Config` is mutable and continues to be modified after `put`, those mutations must be synchronized separately.

### 10.3. `ConcurrentHashMap`

Concurrent collections define memory consistency effects. With `ConcurrentHashMap`, an update to a key happens-before subsequent related non-null retrievals observing the updated value according to the class's contract.

```java
ConcurrentMap<String, Config> configs = new ConcurrentHashMap<>();

// Writer
configs.put("primary", new Config("api.example", 8443));

// Reader
Config config = configs.get("primary");
```

The map protects publishing the mapping and reference per the concurrent map contract. It does not automatically protect mutations inside `Config` after it has been put.

### 10.4. Executors and Futures

The Executor framework also provides memory consistency guarantees: actions before submitting a task happen-before the task starts; actions within the task happen-before the result is retrieved via `Future.get()`.

```java
Config config = new Config("api.example", 8443);

Future<String> result = executor.submit(() -> config.host);
String host = result.get();
```

When using concurrent APIs, rely on the documented memory consistency effects of the specific API. Do not generalize that every collection or callback is automatically thread-safe.

## 11. Final-Field Semantics Do Not Replace Safe Publication

A properly constructed object can retain its final-field guarantee even when the reference is published without synchronization. However, safe publication through happens-before has a clearer and broader scope: it publishes non-final initialization operations occurring before the synchronization point as well.

| Scenario | Final fields | Non-final fields written in constructor | Is the new reference guaranteed visible? |
|---|---|---|---|
| Valid constructor, published via plain shared field with data race | Has final-field guarantee if reader sees the object | No equivalent visibility guarantee | No |
| Valid constructor, published via `volatile` reference | Published | Published via volatile happens-before | Reader volatile read after write observes publication in synchronization order |
| Valid constructor, published via same `synchronized` monitor | Published | Published via unlock/lock | Yes, if both sides use the same monitor in proper order |
| `this` escapes before constructor finishes | Final-field guarantee may not apply as expected | Not guaranteed | May observe an incomplete object |

Do not use `final` fields to legitimize a data race on a shared reference. If an object is shared between threads, choose a publication mechanism with a clear happens-before relationship.

## 12. Double-Checked Locking and `volatile`

Double-checked locking (DCL) is a lazy initialization pattern. If the shared singleton reference is not `volatile`, locking only inside the initialization branch is not enough to guarantee that a fast-path reader outside the lock sees a fully constructed object.

### 12.1. Incorrect DCL Missing `volatile`

```java
final class LazyService {
    private static LazyService instance;

    static LazyService getInstance() {
        if (instance == null) {
            synchronized (LazyService.class) {
                if (instance == null) {
                    instance = new LazyService();
                }
            }
        }
        return instance;
    }
}
```

Readers pass through the outer check without locking. If the reference is observed without initialization operations being published via happens-before to the reader, the code can violate visibility expectations. `final` fields in `LazyService`, if present and properly constructed, carry their own final-field guarantee, yet non-final fields can still be observed incorrectly; the reference also lacks a general publication guarantee.

### 12.2. Correct DCL with `volatile`

```java
final class LazyService {
    private static volatile LazyService instance;

    static LazyService getInstance() {
        LazyService result = instance;
        if (result == null) {
            synchronized (LazyService.class) {
                result = instance;
                if (result == null) {
                    result = new LazyService();
                    instance = result;
                }
            }
        }
        return result;
    }
}
```

The volatile write when assigning `instance` publishes prior initialization actions. The volatile read on the outer branch ensures reading threads receive the publication under the JMM. Reading into the local `result` also avoids reading the `volatile` field multiple times on the same execution path.

In new code, the holder idiom is usually simpler and less error-prone than DCL. Use DCL only when there is a specific reason and you clearly understand memory ordering.

## 13. `final` References to Object Graphs: Limited Guarantees

The JMM includes additional rules for `final` reference fields. When a thread reads a properly initialized `final` reference, values inside the referenced object or array that were set before the freeze can be seen through the corresponding dereference chain.

Example:

```java
final class Catalog {
    final Item item;

    Catalog() {
        item = new Item("SKU-1");
    }
}

final class Item {
    final String code;

    Item(String code) {
        this.code = code;
    }
}
```

If `Catalog` is properly constructed and `item` is assigned before freeze, final-field semantics support observing the initialized state of the referenced object at that point.

This does not mean the entire object graph becomes immutable or that subsequent mutations are published. If one thread modifies `item.description` after `Catalog` is published while another thread reads it, that mutation still requires synchronization. A `final` reference protects the initialization relationship under JMM rules; it does not lock child objects.

## 14. Common Design Mistakes

| Code pattern | Problem | Fix |
|---|---|---|
| Assigning `this` to a static field in constructor | Other threads may see the object before completion. | Finish construction, then publish via `volatile`/`synchronized`/concurrent utility. |
| Registering a listener with `this` in constructor | Callback may execute before fields are assigned. | Register after constructor via factory or lifecycle method. |
| `final` field pointing to `ArrayList` returned directly | Caller can mutate internal state. | Copy on input and return an appropriate unmodifiable copy/view. |
| Plain shared reference between writer and reader | Data race, no general publication guarantee. | Use `volatile`, the same monitor, or a concurrent utility. |
| `volatile` reference to an object that remains mutable | `volatile` only publishes the reference; later mutations are unprotected. | Use immutable snapshots or synchronize mutable state separately. |
| Non-volatile DCL | Fast path lacks an appropriate publication guarantee. | Use a `volatile` reference or the holder idiom. |
| Calling an overridable method in constructor | Subclass method may run before subclass initialization. | Avoid calling overridable methods; use a factory/lifecycle step. |
| Assuming records are automatically deeply immutable | Components can point to mutable collections/arrays. | Defensively copy in compact constructor and accessors. |

## 15. Process for Designing Immutable Objects and Safe Publication

When building an object shared across multiple threads, follow this order:

1. **Identify invariants.** Which fields must have valid values before the object is used?
2. **Choose a state model.** Can an immutable object be used? Which fields should be `final`? Are child objects mutable?
3. **Build a safe constructor.** Check null/ranges, defensively copy inputs, and assign all `final` fields.
4. **Prevent `this` escape.** Do not register callbacks, start threads, or write references to shared state inside the constructor.
5. **Choose a publication mechanism.** Use `volatile`, the same monitor, class initialization, thread start, or a concurrent utility with a memory consistency contract.
6. **Handle post-publication mutations.** If the object is mutable, determine the lock/`volatile`/atomic/message-passing protecting each operation.
7. **Keep the API from leaking state.** Do not return internal mutable arrays/collections if callers are not allowed to modify them.
8. **Test JMM assumptions.** Use stress tests or `jcstress` for key interleavings; do not rely on a single passing run.

## 16. Testing and Observation Tools

Memory visibility bugs may reproduce rarely on a specific machine. A test not seeing stale values does not prove the code has happens-before.

### 16.1. jcstress

OpenJDK `jcstress` is a harness dedicated to testing concurrency and JMM behavior. It runs many times across different execution schedules to classify observed outcomes. It is suitable for checking patterns such as:

- Publishing a plain reference and reading `final`/non-final fields.
- Publishing a `volatile` reference and reading object state.
- Races between writers and readers on mutable fields.
- Final-field semantics when an object is properly constructed vs. when a constructor leaks `this`.

When writing a `jcstress` test, determine beforehand which outcomes are permitted by the JMM and which are forbidden; do not check only "commonly seen" output.

### 16.2. JFR and Thread Dumps

JFR can help observe thread scheduling, monitor contention, parking, allocations, and runtime events. Thread dumps show thread stacks/states at capture time. These two tools help locate lock contention or code paths sharing state, yet do not by themselves prove a write happens-before a read.

### 16.3. Stress Tests Do Not Replace JMM Reasoning

The following techniques do not create happens-before:

- `Thread.sleep()`.
- `Thread.yield()`.
- Logging or calling `System.out.println()` as a way to "wait" for another thread.
- Calling `System.gc()`.
- Running tests many times without a synchronization mechanism.

An empirical test can uncover bugs, yet cannot prove every interleaving is safe. Read the code and identify synchronization relationships under the JMM.

## 17. Practice Exercise: `final` Fields and Safe Publication

The goal is to compare final-field semantics with publication via `volatile` and observe the risk of `this` escape.

### 17.1. Create an Object with Both `final` and Non-Final Fields

```java
final class Data {
    final int finalValue;
    int normalValue;

    Data() {
        finalValue = 42;
        normalValue = 99;
    }
}

final class UnsafeStore {
    static Data shared;

    static void write() {
        shared = new Data();
    }

    static void read() {
        Data value = shared;
        if (value != null) {
            System.out.println(value.finalValue);
            System.out.println(value.normalValue);
        }
    }
}
```

Analysis under the JMM:

- `shared` is a plain static field; writer and reader access it concurrently without synchronization, so there is a data race.
- The reader may fail to see the new reference.
- If the reader sees the properly constructed object, final-field semantics guarantee `finalValue == 42`.
- There is no equivalent visibility guarantee for `normalValue`.

Do not require the test to reproduce `normalValue == 0`; that outcome is unguaranteed, yet may not appear in a particular run or on a specific architecture.

### 17.2. Publish via `volatile`

Change the field:

```java
static volatile Data shared;
```

Keep the writer/reader intact. Volatile write/read creates happens-before; if the reader observes the published reference via a volatile read after the corresponding write, it will see both `finalValue == 42` and `normalValue == 99` as of the pre-publication state.

### 17.3. Experiment with `this` Escape

```java
final class EscapingData {
    static EscapingData shared;
    final int id;

    EscapingData() {
        shared = this;
        id = 42;
    }
}
```

Analyze why `this` is published before the `final` field `id` is assigned. Fix by assigning fields first, letting the constructor complete, and only then writing the object to the shared field via `volatile`/`synchronized`.

### 17.4. Experiment with Immutable Snapshots

Create `Config` with all `final` fields, use `List.copyOf()` for input collections, provide no setters, and publish the snapshot via a `volatile` reference. Then replace the entire snapshot whenever configuration changes instead of mutating the published object.

### 17.5. Results Table to Record

| Case | Reference visibility | Final field | Non-final field | Conclusion |
|---|---|---|---|---|
| Plain shared reference, valid constructor | Not guaranteed | Has final-field guarantee if reader sees object | No publication guarantee | Do not use as a general sharing pattern. |
| `volatile` reference, valid constructor | Synchronized via `volatile` | Published | Published if written before volatile write | Safe publication for pre-write state. |
| Same `synchronized` monitor | Unlock/lock relationship | Published | Published | Safe publication if all sides use the same monitor. |
| `this` escapes before `final` field assignment | Can be exposed early | Guarantee broken / does not apply as expected | May see incomplete state | Fix construction and publication order. |

## 18. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| `final` fields automatically make the whole object thread-safe. | They have final-field semantics; mutations and other fields still require proper synchronization rules. |
| A `final` reference makes the referenced object immutable. | The reference cannot be reassigned; the internal object can still be mutable. |
| Final-field semantics is synonymous with safe publication. | `final` fields have special visibility guarantees; safe publication via happens-before publishes state more generally. |
| Seeing the reference guarantees all constructor fields are right. | `final` fields have their own guarantee; non-final fields require valid publication. |
| `this` escape does not affect `final` fields because the constructor still finishes. | Escaping before freeze can break the final-field guarantee. |
| A `volatile` reference makes all child fields `volatile`. | `volatile` applies to the reference itself; internal mutations after publication still need synchronization. |
| `List.copyOf()` deep-copies all elements. | It creates an unmodifiable collection and decouples structure; mutable elements are not deep-copied. |
| Records are automatically deeply immutable. | Record components are `final`, yet components can reference mutable objects. |
| `Thread.sleep()` after a write helps readers see data. | `sleep` does not create happens-before. |
| DCL only needs `synchronized` in the initialization branch. | The fast path needs a publication guarantee; use a `volatile` reference or the holder idiom. |
| Tests running many times with no error prove code is right. | You must prove happens-before or use specialized concurrency tools; stress tests only help find bugs. |

## 19. Code Review Checklist

When reviewing a class shared across multiple threads, check:

- Which fields are invariants and declared `final` where appropriate?
- Does the constructor assign all fields and validate inputs?
- Are there mutable input references needing defensive copies?
- Do accessors return mutable internal state?
- Is there any `this` escape through listeners, callbacks, threads, static fields, or overridable methods?
- Is the object published via `volatile`, the same monitor, class initialization, thread start, or which concurrent utility?
- Do readers and writers actually use the exact same mechanism creating happens-before?
- Is the object mutated after publication? If so, how are mutations protected?
- If using double-checked locking, is the shared reference `volatile`?
- If using records or `final` collection fields, is the object graph actually immutable?
- Are conclusions grounded in the JMM rather than just test timing?

## 20. Self-Check

**Scenario 1:** An object with `final int id = 10` is properly constructed and then published via a plain static field. A reader sees the reference. What value of `id` is guaranteed?

**Hint:** `10`, under final-field semantics, provided `this` did not escape before the constructor completed and the reader actually observes the object.

**Scenario 2:** The same object has a non-final `int status = 1`. Is the reader guaranteed to see `1` via the plain shared reference?

**Hint:** No. A plain reference has a data race; final-field semantics do not automatically extend into a publication guarantee for non-final fields.

**Scenario 3:** A class has `private final List<String> values`. Can we conclude the class is immutable?

**Hint:** Not yet. The list may be mutable, the constructor may retain the caller's reference, and accessors may leak internal state. Defensive copies and a mutation-free API are required.

**Scenario 4:** A constructor registers `this` with an event bus before assigning a `final` field. What happens?

**Hint:** `this` escapes before constructor completion; callbacks can see an incomplete object and the final-field guarantee is compromised.

**Scenario 5:** A `volatile` reference points to a mutable object. The writer modifies a plain field after publication; the reader reads that field. Is the `volatile` reference enough?

**Hint:** No. `volatile` publishes state prior to the write; subsequent mutations need a `volatile` field, lock, atomic, or another synchronization mechanism.

**Scenario 6:** Why does the holder idiom safely publish a singleton?

**Hint:** The JVM synchronizes class initialization; active uses after initialization completes observe the initialized state.

**Scenario 7:** Why does DCL need `volatile` on the singleton reference?

**Hint:** `volatile` creates publication happens-before for the fast read path; without it, a reader can observe the reference without visibility guarantees for all constructor writes.

**Scenario 8:** Does `List.copyOf()` protect mutable objects inside the list?

**Hint:** No. It does not deep-copy elements; use immutable elements or copy each element when needed.

## Conclusion

`final` fields help build objects with reliable initialization state: when the constructor setting them completes and `this` does not escape during construction, the JMM provides final-field semantics for threads reading the object. Yet `final` does not automatically transmit the reference to other threads, make child objects immutable, or protect post-publication mutations. Build complete constructors, defensively copy mutable data, avoid `this` escape, and publish objects through an explicit happens-before mechanism such as `volatile`, the same monitor, class initialization, thread start, or concurrent utilities. With immutable objects, threads can share snapshots more simply; with mutable objects, every subsequent mutation still requires its own synchronization strategy.
