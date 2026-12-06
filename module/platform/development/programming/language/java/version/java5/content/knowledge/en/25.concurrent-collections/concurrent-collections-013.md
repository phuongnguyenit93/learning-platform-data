# Safe Publication When Inserting Elements into Concurrent Collections

## 1. Why does inserting an element into a concurrent collection have memory significance?

In multithreaded applications, one thread often creates and initializes an object and then hands that object to another thread for processing. For example:

- A producer creates a message, fills in the order ID and payload, and puts it into a queue.
- A configuration thread creates a configuration snapshot and places it into a `ConcurrentMap`.
- A thread initializes a listener and adds the listener to a `CopyOnWriteArrayList`.
- A thread creates a work result and inserts it into a `ConcurrentLinkedQueue`.

The crucial question is: when the receiving thread obtains the reference from the concurrent collection, does it see the writes that the sending thread performed before inserting the element?

Concurrent collections in `java.util.concurrent` have **memory-consistency** contracts. For collections specifying this, actions in one thread prior to placing an element into the collection establish a *happens-before* relationship with subsequent actions when another thread accesses or removes that element per the API contract.

This relationship enables using concurrent collections as a safe object publication mechanism. However, it only publishes actions that occurred before the insertion operation. Modifications to the object after it has been added to the collection still require separate synchronization mechanisms.

This lesson belongs to the **Concurrent Collections** chapter of module `JAVA_VERSION_JAVA5`. The module systematizes foundations from Java 5 that still apply in modern Java, including collections, concurrency, and the Java Memory Model. The focus here is understanding data publication relationships when using `ConcurrentMap`, `BlockingQueue`, `CopyOnWriteArrayList`, and `ConcurrentLinkedQueue`.

## 2. Happens-before when inserting an element into a collection

*Happens-before* is an ordering relationship in the Java Memory Model. If action A happens-before action B, the memory effects of A are guaranteed to be observable in order before B.

Several concurrent collection APIs explicitly define this relationship:

| Collection/API | Publishing action | Receiving action |
| --- | --- | --- |
| `ConcurrentMap` | Actions prior to placing an object as a key or value | Actions subsequent to another thread accessing or removing that object via the map |
| `BlockingQueue` | Actions prior to placing an element into the queue | Actions subsequent to another thread accessing or removing the element |
| `CopyOnWriteArrayList` | Actions prior to adding an element | Actions subsequent to another thread accessing or removing the element |
| `ConcurrentLinkedQueue` | Actions prior to adding an element | Actions subsequent to another thread accessing or removing the element |

Example with a map:

```text
Thread A                                  Thread B
--------                                  --------
Tạo Config
Gán endpoint
Gán timeout
    |
    v
map.put("primary", config)
    |                                         |
    |         happens-before                 |
    +----------------------------------------+
                                              |
                                      config = map.get("primary")
                                      Đọc endpoint
                                      Đọc timeout
```

When thread B retrieves the value inserted by thread A into the map, writes completed prior to `put` are published to thread B according to `ConcurrentMap`'s memory-consistency contract.

This does not depend on whether the two threads run on the same or different CPUs. It is a guarantee of the Java memory model and concurrent collection implementations adhering to that contract.

### 2.1. Concurrent collections establish publication points

Example:

```java
ConcurrentMap<String, Config> configs =
        new ConcurrentHashMap<String, Config>();

Config config = new Config();
config.endpoint = "https://api.example";
config.timeoutMillis = 3000;

// Công bố sau khi trạng thái ban đầu đã được thiết lập.
configs.put("primary", config);
```

Reader thread:

```java
Config observed = configs.get("primary");

if (observed != null) {
    System.out.println(observed.endpoint);
    System.out.println(observed.timeoutMillis);
}
```

If `get` returns the value that was `put`, the reader thread can observe the field writes performed prior to `put`.

Do not interpret this to mean `get` must always return the newest element regardless of when it is called. If a reader thread accesses before the writer thread completes `put`, the map might not contain the value yet. The publication relationship applies when the receiving thread accesses the published element.

### 2.2. The relationship applies to state prepared before insertion

Suppose an object holds multiple fields and references child objects:

```java
Request request = new Request();
request.id = "REQ-100";
request.user = new User();
request.user.name = "Lan";
request.user.roles.add("REVIEWER");

queue.put(request);
```

Initialization actions prior to `put` are published to the thread removing `request` from the queue per `BlockingQueue`'s contract, including state previously established in the object graph referenced by request.

The condition is that the producer must not continue modifying those objects concurrently with the consumer after publication. If there are modifications after `put`, those new modifications are not automatically protected by the initial publication relationship.

## 3. Safe publication does not mean the object itself is thread-safe

This is the most important boundary to grasp firmly.

A concurrent collection protects operations on the collection structure and provides data publication relationships for elements. It **does not automatically turn contained objects into thread-safe objects**.

Example:

```java
final class MutableCounter {
    int value;
}

ConcurrentMap<String, MutableCounter> counters =
        new ConcurrentHashMap<String, MutableCounter>();

MutableCounter counter = new MutableCounter();
counter.value = 10;
counters.put("orders", counter);
```

After publication, two threads both retrieve the counter and increment the `value` field:

```java
MutableCounter observed = counters.get("orders");
observed.value++;
```

The `value++` operation consists of read, add, and write. If multiple threads execute it concurrently, operations can interleave and lose increments. The map being thread-safe does not make incrementing on the inner object atomic.

Distinguish between:

| Concept | Meaning |
| --- | --- |
| Thread-safe collection | Collection operations conform to the concurrency contract |
| Safe publication | Receiving threads can observe state established prior to publication |
| Thread-safe element | Concurrent operations on the element object itself are properly protected |
| Immutable object | Observable state does not change after creation |
| Atomic operation | An operation executed as an indivisible unit per the contract |

An object can be safely published yet still be unsafe if multiple threads subsequently modify it without synchronization.

## 4. Valid case: finish initialization before inserting into the map

Using `ConcurrentHashMap` to publish configuration:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

final class ServiceConfig {
    String endpoint;
    int timeoutMillis;
}

final class ConfigRegistry {
    private final ConcurrentMap<String, ServiceConfig> configs =
            new ConcurrentHashMap<String, ServiceConfig>();

    void publish() {
        ServiceConfig config = new ServiceConfig();
        config.endpoint = "https://orders.example";
        config.timeoutMillis = 2500;

        // Các phép ghi khởi tạo xảy ra trước khi công bố.
        configs.put("orders", config);
    }

    ServiceConfig find(String name) {
        return configs.get(name);
    }
}
```

Consumer thread:

```java
ServiceConfig config = registry.find("orders");

if (config != null) {
    connect(config.endpoint, config.timeoutMillis);
}
```

If `find` retrieves the value placed into the map by `publish`, the values assigned before `put` are published to the reader thread.

The example uses non-`final` fields to highlight the role of the collection's publication relationship. In real designs, if configuration does not change after creation, consider `final` fields and immutable objects to reduce the risk of concurrent modification.

### 4.1. Runnable example with two threads

The following example uses a latch solely so the reader begins waiting before the writer publishes. The latch is opened **before** the `put` operation, so it does not publish `Config`'s fields; the data publication relationship is demonstrated via the map operation.

Create file `ConcurrentPublicationDemo.java`:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.CountDownLatch;

public class ConcurrentPublicationDemo {

    static final class Config {
        String endpoint;
        int timeoutMillis;
    }

    public static void main(String[] args) throws InterruptedException {
        final ConcurrentMap<String, Config> configs =
                new ConcurrentHashMap<String, Config>();

        final CountDownLatch readerMayStart = new CountDownLatch(1);

        Thread reader = new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    readerMayStart.await();

                    Config observed = null;
                    while (observed == null) {
                        observed = configs.get("primary");

                        if (observed == null) {
                            Thread.sleep(1);
                        }
                    }

                    System.out.println(observed.endpoint);
                    System.out.println(observed.timeoutMillis);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        });

        reader.start();

        Config config = new Config();
        config.endpoint = "https://api.example";
        config.timeoutMillis = 3000;

        // Mở reader trước, rồi mới công bố Config qua map.
        readerMayStart.countDown();
        configs.put("primary", config);

        reader.join();
    }
}
```

Compile and run:

```bash
javac ConcurrentPublicationDemo.java
java ConcurrentPublicationDemo
```

Output:

```text
https://api.example
3000
```

The loop merely waits until the map has a value; `Thread.sleep(1)` avoids busy spinning and burning CPU. When `get` returns the value, the reader thread observes the writes prior to `put` per `ConcurrentHashMap`'s contract.

The example does not prove that the map automatically wakes the reader or guarantees the reader always receives the value before a deadline. If waiting for an event with timing constraints is needed, additionally use coordination mechanisms such as queues, latches, or appropriate timeouts.

## 5. Publishing elements via BlockingQueue

`BlockingQueue` is often used to transfer data from producers to consumers. The queue's memory-consistency contract specifies that actions prior to placing an element into the queue happen-before actions subsequent to another thread accessing or removing that element.

Producer:

```java
Message message = new Message();
message.id = "MSG-42";
message.payload = "Order accepted";

queue.put(message);
```

Consumer:

```java
Message received = queue.take();

System.out.println(received.id);
System.out.println(received.payload);
```

The consumer can see the writes made prior to `put` after `take` retrieves the element.

### 5.1. Bounded queues do not change publication principles

Example with `ArrayBlockingQueue`:

```java
BlockingQueue<Message> queue =
        new ArrayBlockingQueue<Message>(100);

Message message = createMessage();
queue.put(message);
```

If the queue is full, the producer waits until space is available. Once the element is actually placed into the queue, actions prior to the insertion are published per the queue contract.

Queue capacity affects backpressure and blocking behavior, not the happens-before principle once the element has been successfully inserted.

### 5.2. Do not modify the message after enqueueing without synchronization

A pattern that easily creates a race:

```java
Message message = new Message();
message.status = "NEW";

queue.put(message);

// Rủi ro: consumer có thể đang đọc message.
message.status = "PROCESSING";
```

The write `status = "PROCESSING"` occurs after the initial publication. The consumer may read before or concurrently with this write; the queue does not automatically synchronize subsequent modifications.

Safer options:

- Finalize the message before `put` and treat the message as immutable after enqueueing.
- Use a new object to represent the next state and hand it off through the queue.
- If multiple threads must share and modify the same object, protect mutable fields with locks, volatile, or atomics suited to the data type and invariants.

## 6. Publishing via CopyOnWriteArrayList

`CopyOnWriteArrayList<E>` fits lists with many reads and few writes, such as listener lists. Each write operation creates a new array copy; iterators hold a snapshot at the time the iterator was created.

This API also has memory-consistency effects: actions prior to adding an element to the list happen-before actions subsequent to another thread accessing or removing that element.

Listener registration example:

```java
final class AuditListener {
    String name;
    int priority;
}

CopyOnWriteArrayList<AuditListener> listeners =
        new CopyOnWriteArrayList<AuditListener>();

AuditListener listener = new AuditListener();
listener.name = "security-audit";
listener.priority = 10;

listeners.add(listener);
```

Event-dispatching thread:

```java
for (AuditListener listener : listeners) {
    dispatch(listener.name, listener.priority);
}
```

When the reader thread accesses a listener that has been added to the list, the state established prior to `add` is published per `CopyOnWriteArrayList`'s contract.

### 6.1. Snapshot iterators are not object snapshots

The iterator of `CopyOnWriteArrayList` sees a snapshot of **element references** at the time the iterator was created. That does not mean the mutable objects to which those references point are copied as well.

For example, the iterator holds a reference to the same `AuditListener`. If a thread modifies `listener.priority` after adding it to the list, the iterator can read the same object being modified. A snapshot of the array does not imply a snapshot of each element's state.

Therefore, the best-fitting model is a listener that is completely initialized, published once, and has immutable state. If a listener has mutable state, protect that state separately.

### 6.2. When is CopyOnWriteArrayList suitable?

- Listener lists that change rarely but are traversed frequently.
- Registration or unregistration is not on latency-sensitive paths.
- Wanting iterators to traverse a stable snapshot of the element list.
- Elements have immutable state or manage synchronization themselves.

Do not choose it for lists with very high addition/removal frequency or large size, because every write operation must copy the array.

## 7. Publishing via ConcurrentLinkedQueue

`ConcurrentLinkedQueue<E>` is a non-blocking concurrent queue, suitable when multiple threads need to add and retrieve elements without `BlockingQueue`-style waiting operations.

Memory-consistency effects are similar: actions prior to placing an object into the queue happen-before actions subsequent to another thread accessing or removing that object.

Example:

```java
ConcurrentLinkedQueue<Event> events =
        new ConcurrentLinkedQueue<Event>();

Event event = new Event();
event.type = "ORDER_CREATED";
event.orderId = "ORD-9";

events.offer(event);
```

Receiving thread:

```java
Event event = events.poll();

if (event != null) {
    handle(event.type, event.orderId);
}
```

If `poll` retrieves the added event, the writes prior to `offer` are published to the receiving thread.

Unlike `BlockingQueue`, `poll()` of `ConcurrentLinkedQueue` does not wait when the queue is empty; it returns `null`. If waiting for elements or bounding wait time is needed, choose `BlockingQueue`.

## 8. Safe publication and atomic map operations are two different issues

The happens-before relationship addresses visibility of published data. Atomicity addresses whether an operation can be interleaved. The two concepts are related but do not substitute for one another.

Example:

```java
if (!map.containsKey("primary")) {
    map.put("primary", config);
}
```

Even though `containsKey` and `put` are individually thread-safe operations, this two-operation sequence is not atomic. Two threads can both observe that the key does not exist yet and both execute `put`.

Use the atomic operation defined in `ConcurrentMap`:

```java
Config previous = map.putIfAbsent("primary", config);

if (previous == null) {
    // Thread này đã thêm value.
} else {
    // Một thread khác đã có value trước.
}
```

`putIfAbsent` performs the check and insertion as a single atomic operation per the `ConcurrentMap` contract. The methods `replace(key, oldValue, newValue)` and `remove(key, value)` are also useful when conditional updates are needed.

### 8.1. Atomic map operations do not make value objects themselves atomic

Example:

```java
Counter counter = map.get("orders");

if (counter != null) {
    counter.value++;
}
```

Retrieving the value from the map may be safe, but incrementing the `value` field is not part of the map's atomic operation. If multiple threads increment the same counter, use `AtomicInteger`, a lock, or replace it with an appropriate immutable update model.

### 8.2. Do not combine multiple operations yourself to replace atomic APIs

A dangerous pattern:

```java
if (map.get(key) == oldValue) {
    map.put(key, newValue);
}
```

Between `get` and `put`, another thread may update the key. Use:

```java
boolean replaced = map.replace(key, oldValue, newValue);
```

The conditional operation is executed atomically per `ConcurrentMap`'s contract, avoiding check-then-act races.

## 9. What is not guaranteed after publication

After placing an element into a concurrent collection, distinguish what is and is not guaranteed:

| Scenario | Guaranteed by the collection? |
| --- | --- |
| Receiving thread sees writes prior to the insertion operation | Yes, per the collection's memory-consistency contract |
| Receiving thread is guaranteed to see the value even if reading before the element is added | No |
| Writes occurring after insertion are automatically published | No |
| Multiple threads modifying mutable fields of the element without synchronization are still safe | No |
| Every multi-step sequence of operations on the collection is atomic | No |
| Iterators of every concurrent collection are full snapshots | No |
| A successful insertion automatically means business processing is complete | No |

In particular, *safe publication* is not a mechanism notifying that the element has finished being processed. It only concerns publishing state established prior to insertion and the ability to observe that state on the receiving thread.

If confirmation that the consumer has finished processing is needed, use a Future, acknowledgement, latch, or separate business protocol.

## 10. Iterators of concurrent collections and traversal consistency

Concurrent collections do not share the same iterator policy:

| Collection | Common iterator behavior |
| --- | --- |
| `ConcurrentHashMap` | Weakly consistent: may reflect some concurrent updates; does not throw `ConcurrentModificationException` merely due to concurrent updates |
| `ConcurrentLinkedQueue` | Weakly consistent: traverses safely under concurrent updates but is not a fixed snapshot |
| `CopyOnWriteArrayList` | Snapshot: iterator traverses the array as of the time the iterator was created |

*Weakly consistent* means the iterator may see some updates occurring after the iterator was created, without promising to reflect all concurrent updates as an atomic snapshot.

Therefore, do not use a single traversal of `ConcurrentHashMap` to produce a transactionally consistent snapshot of the entire map while threads are still updating. If business logic needs a consistent snapshot, lock at the data-ownership layer, create a copy under a synchronized protocol, or use an appropriate versioning model.

The snapshot iterator of `CopyOnWriteArrayList` keeps element structure stable, yet as noted, it does not copy internal mutable object state.

## 11. Designing immutable objects to simplify publication

One way to reduce bugs is creating immutable objects and publishing them via concurrent collections.

Example:

```java
final class EndpointConfig {
    final String endpoint;
    final int timeoutMillis;

    EndpointConfig(String endpoint, int timeoutMillis) {
        if (endpoint == null) {
            throw new NullPointerException("endpoint");
        }
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
    }
}

ConcurrentMap<String, EndpointConfig> configs =
        new ConcurrentHashMap<String, EndpointConfig>();

EndpointConfig config =
        new EndpointConfig("https://orders.example", 2500);

configs.put("orders", config);
```

Benefits:

- The constructor validates and fully sets up state.
- `final` fields cannot be reassigned after constructor completion.
- The concurrent map publishes the reference to the object after initialization.
- Readers do not need to coordinate with field modifications after retrieving the value if the object is truly immutable.

Note: a `final` field referencing a mutable collection does not make that collection immutable. If the object contains mutable child objects, ensure child objects are also not modified without synchronization or are separately protected.

### 11.1. Changing configuration via a new snapshot

Instead of modifying an object currently used by multiple threads, a new snapshot can be created and the value replaced in the map:

```java
EndpointConfig next =
        new EndpointConfig("https://new-orders.example", 1500);

configs.put("orders", next);
```

Reader threads that obtained the old snapshot can continue using that snapshot; reader threads that subsequently see the new value will use the new snapshot. Each snapshot is not modified after publication, making it easier to reason about than a mutable object updated in place.

If replacement is needed only when the current value is still a specific version, use `ConcurrentMap.replace(key, oldValue, newValue)` to perform an atomic conditional update.

## 12. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Initializing an object after placing it into a map/queue | Receiving thread may see incomplete state | Initialize completely before the insertion operation |
| Thinking a concurrent collection makes elements automatically thread-safe | Races on mutable fields after publication | Use immutable objects or separate synchronization |
| Modifying an object right after `put`/`add` without synchronization | Receiving thread may read concurrently with the modification | Publish a new snapshot or use appropriate lock/volatile/atomic |
| Using `containsKey` then `put` as one operation | Two threads can both pass the check step | Use `putIfAbsent` |
| Using `get` then `put` for conditional replacement | Lost updates due to races | Use `replace(key, oldValue, newValue)` |
| Thinking every concurrent iterator is a snapshot | Traversal may reflect mixed state | Understand weakly consistent vs. snapshot iterators for each type |
| Thinking queue publication means the consumer finished processing | Confusing visibility with acknowledgement | Use a separate Future/acknowledgement/latch |
| Thinking `CopyOnWriteArrayList` snapshots the entire object graph | Still has races on mutable elements | Design immutable listeners or synchronize state |
| Using `ConcurrentLinkedQueue` when waiting for elements is needed | `poll()` returns `null`, consumer must coordinate manually | Use `BlockingQueue` if blocking/timed wait is needed |
| Assuming `get()` before `put()` must see the element | Thread may read before publication | Coordinate readiness conditions with appropriate queue/latch/event |

## 13. Review checklist when publishing objects via concurrent collections

When reviewing producers/consumers or registries using concurrent collections, check:

1. Is the object fully initialized and validated before `put`, `offer`, or `add`?
2. Does a `this` reference escape the constructor before initialization completes?
3. Through which operation does the receiving thread retrieve the element, and what memory-consistency contract does that API have?
4. After publication, does the producer continue modifying the object or child objects?
5. Do multiple threads concurrently modify mutable fields? If so, where does synchronization live?
6. Are multiple map operations combined into a check-then-act? Could `putIfAbsent`, `replace`, or `remove(key, value)` be used?
7. Is the iterator being used weakly consistent or a snapshot?
8. Does business logic require an acknowledgement or separate processing state after the consumer retrieves the element?
9. Does the queue need element waiting, timeouts, or backpressure?
10. When data changes, can a new immutable snapshot be used instead of mutating the object in place?

A useful review question is: **"What is the last write to the object before publication, and by what happens-before relationship is the read on the receiving thread connected to it?"** If you cannot answer that, revisit the data-transfer protocol.

## 14. Self-check exercises

Given the snippet:

```java
final class Settings {
    String endpoint;
    int timeout;
}

ConcurrentMap<String, Settings> map =
        new ConcurrentHashMap<String, Settings>();

Settings settings = new Settings();
settings.endpoint = "https://service.example";
settings.timeout = 2000;
map.put("main", settings);
```

Answer the following:

1. If another thread calls `map.get("main")` and retrieves the object that was put, can it see the writes to `endpoint` and `timeout` prior to `put`?
2. If the producer changes `settings.timeout = 500` after `put`, does the initial publication relationship automatically protect the new write?
3. Why does `map.get("main")` returning an object not mean that object is thread-safe?
4. If multiple threads need to increment a counter field inside the value, what mechanism should be used?
5. Why does `if (!map.containsKey(key)) map.put(key, value)` have a race?
6. What problem does `putIfAbsent` solve?
7. What role do `BlockingQueue.put` and `take` play in producer/consumer data publication?
8. Is `ConcurrentHashMap`'s iterator an atomic snapshot of the entire map?
9. What structure does `CopyOnWriteArrayList`'s iterator snapshot, and what does it not snapshot?
10. If configuration needs to change without modifying an object currently used by other threads, what model can be used?
11. What does `ConcurrentLinkedQueue.poll()` do when the queue is empty?
12. Does safe publication mean the consumer has finished processing the message?

**Suggested answers:**

1. Yes. Writes prior to placing a value into `ConcurrentMap` happen-before actions subsequent to another thread accessing that value per the API contract.
2. No. Writes after `put` require a separate synchronization mechanism if other threads read concurrently.
3. The map protects map operations and publishes the reference; it does not protect subsequent field reads/writes inside the object.
4. Use `AtomicInteger`, a lock, or an appropriately protected update operation; do not rely on the map to make `++` atomic.
5. Two threads can both see the key is absent before either thread calls `put`.
6. It combines checking and inserting a value into a single atomic operation per the `ConcurrentMap` contract.
7. `put` publishes actions prior to enqueueing; `take` retrieves the element and the receiving thread can observe those actions.
8. No. `ConcurrentHashMap`'s iterator is weakly consistent, not a full-map snapshot.
9. It snapshots the array of references at iterator creation time, without copying mutable state of referenced objects.
10. Create a new immutable snapshot and replace the value in the map; use `replace` if conditional updates are needed.
11. Immediately returns `null` if there is no element; it does not wait.
12. No. Data visibility and processing completion acknowledgement are two different protocols.

## 15. References

- [Java SE API — ConcurrentMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentMap.html): atomic operations and memory-consistency effects when publishing keys/values.
- [Java SE API — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): concurrent access, per-key updates, and weakly consistent iterators.
- [Java SE API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): producer/consumer and memory consistency.
- [Java SE API — CopyOnWriteArrayList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html): snapshot iterators and memory-consistency effects.
- [Java SE API — ConcurrentLinkedQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentLinkedQueue.html): non-blocking concurrent queue and memory consistency.
- [Java Language Specification — Java Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): happens-before, synchronization, and visibility.

**Takeaway:** When an object is inserted into a concurrent collection, writes occurring before the insertion are published to another thread when that thread accesses or removes the element per the API contract. This enables safe object initialization and handoff. Post-publication modifications, multi-step operations, and mutable state inside objects still require separate synchronization. Distinguish safe publication, atomicity, and thread-safety; prefer immutable objects or new snapshots when sharing data across multiple threads.
