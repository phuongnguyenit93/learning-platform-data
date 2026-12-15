# MXBean: Notifications and Observing State Changes in Java 17+

## 1. Why are notifications needed when MXBeans already exist?

MXBeans let management tools query **attributes** and invoke **operations** on Java objects through JMX (Java Management Extensions). For example, an application has an MXBean representing service state:

- `State`: `STOPPED` or `RUNNING`.
- `Version`: number of times the state actually changed.
- `start()` and `stop()`: operations that change the state.

A dashboard can repeatedly call `getState()`; this is **polling**. However, polling every few seconds wastes resources and misses brief state transitions occurring between reads. **JMX Notification** allows an emitter to proactively notify registered listeners when events occur.

~~~text
                     JMX MBeanServer
  +--------------------------------------------------+
  | ObjectName = example.monitor:type=Service        |
  |                                                  |
  | MXBean:                                          |
  |  getState()  getVersion()  start()  stop()         |
  |  Service extends NotificationBroadcasterSupport  |
  |           |                                      |
  |           | State changed: STOPPED -> RUNNING    |
  |           v                                      |
  |    AttributeChangeNotification                  |
  |           |                                      |
  |           +--> NotificationFilter                |
  |                       |                          |
  |                       +--> NotificationListener  |
  |                                |                 |
  |                                v                 |
  |                    dashboard / metrics / audit   |
  +--------------------------------------------------+
~~~

**Important:** naming an interface `ServiceMXBean` and having a setter modify a field **does not automatically make JMX emit notifications**. For custom MXBeans, **the implementation itself** must construct a `Notification` and call `sendNotification(...)`, or delegate to an emitter that provides that behavior.

### When to use notifications?

- Observing start/stop transitions of a service, feature, or worker.
- Alerting when configuration, capacity, thresholds, or availability change.
- Tracking rare events that are hard to catch by polling alone.
- Combining a JMX dashboard with internal monitoring for near-real-time state updates.
- Pairing with `MemoryMXBean` to emit notifications when the JVM crosses supported/configured memory usage thresholds.

**Never use notifications as the sole source of truth for critical state.** JMX Notification is an event observation and delivery mechanism, **not a durable message queue** with persistence, acknowledgements, replay, or exactly-once delivery. To learn the authoritative current state, read the current attribute from the MXBean.

## 2. APIs still applicable in modern Java

The core APIs reside in module **`java.management`**, packages **`javax.management`** and `java.lang.management`. They remain supported in Java 17 and Java SE 25.

| API | Role |
| --- | --- |
| `@MXBean` or interface ending in `MXBean` | Defines management contract with Open Type mapping |
| `MBeanServer` | Registers MXBeans by `ObjectName`; reads attributes/invokes operations/adds listeners |
| `ManagementFactory.getPlatformMBeanServer()` | Obtains the JVM's local platform `MBeanServer` |
| `Notification` | Event payload: type, source, sequence, timestamp, message, `userData` |
| `AttributeChangeNotification` | Specialized notification emitted when an attribute changes value |
| `NotificationListener` | Callback `handleNotification(Notification,Object handback)` |
| `NotificationFilter` | Predicate determining which events are delivered to a listener |
| `NotificationBroadcaster` | Supports adding listeners and advertising metadata |
| `NotificationEmitter` | Adds listener removal by exact `(listener, filter, handback)` triple |
| `NotificationBroadcasterSupport` | Helper base implementation managing listeners and `sendNotification` |
| `MBeanNotificationInfo` | Metadata advertising which notification types the MBean can emit |
| `JMX.newMXBeanProxy(...)` | Builds a typed proxy calling attributes/operations over `MBeanServerConnection` |
| `MBeanServerDelegate` | Special JMX MBean emitting notifications when MBeans are registered/unregistered |
| `MemoryMXBean` | Platform MXBean that can emit memory threshold notifications |
| `MemoryNotificationInfo` | Converts `CompositeData` inside memory notifications into typed info |

**Do not confuse JMX `NotificationListener`** with `java.beans.PropertyChangeListener`, `java.util.concurrent.Flow.Subscriber`, GUI event listeners, or distributed messaging over Kafka. Each mechanism has distinct contracts regarding scheduling, buffering, ordering, and reliability.

### How does an MXBean differ from a Standard MBean?

An interface whose name ends with `MXBean` is recognized by JMX as an MXBean by convention, for example:

~~~java
public interface ServiceMXBean {
    String getState();
    long getVersion();
    void start();
    void stop();
}
~~~

This is only an **interface**, not a standalone runnable class. Getters map to attributes `State` and `Version`; `start`/`stop` are operations. MXBeans use **Open Types** to represent management data interoperably across connections, while notifications continue to use the JMX `NotificationEmitter` mechanism.

You can use `@MXBean` when opting out of the naming convention, but stay consistent so the JMX introspector recognizes the interface properly. Never assume every class named `SomethingMXBean` is a broadcaster: **you must implement the notification mechanism**.

## 3. Contract of a JMX `Notification`

A typical notification carries these fields:

| Field | API | Explanation |
| --- | --- | --- |
| Type | `getType()` | Classification string, e.g., `jmx.attribute.change` |
| Source | `getSource()` | Emitter identity, typically a stable `ObjectName` |
| Sequence number | `getSequenceNumber()` | Sequence number assigned by the emitter |
| Timestamp | `getTimeStamp()` | Creation time of the notification, usually epoch milliseconds |
| Message | `getMessage()` | Short human-readable text containing no secrets |
| User data | `getUserData()` | Custom payload; must account for serialization/compatibility |

`Notification.getType()` is **not** a Java class name. An `AttributeChangeNotification` typically has type **`AttributeChangeNotification.ATTRIBUTE_CHANGE`**, whose value is `jmx.attribute.change`. Listeners should rely on the type contract and check the subclass before reading old/new values.

`AttributeChangeNotification` adds:

- `getAttributeName()`: name of the changed attribute, e.g., `State`.
- `getAttributeType()`: attribute type name, e.g., `java.lang.String`.
- `getOldValue()` and `getNewValue()`: values at the time the event was created.

**Timestamp and sequence are metadata, not a global clock or total order.** The sequence number is managed by each emitter; JMX does not auto-generate it per MXBean, nor guarantee uniqueness across instances or restarts. If software needs to detect missed events, emit a **per-source monotonic version** and provide a way to re-read current state.

### Example creating an `AttributeChangeNotification`

~~~java
AttributeChangeNotification event = new AttributeChangeNotification(
        objectName,
        42L,
        System.currentTimeMillis(),
        "State changed",
        "State",
        "java.lang.String",
        "STOPPED",
        "RUNNING");
event.setUserData(Long.valueOf(42L));
sendNotification(event);
~~~

This is a **snippet inside a class extending `NotificationBroadcasterSupport`**, with a valid `objectName` and already-updated state. The number 42 is illustrative. In the standalone program below, sequence numbers increment with `Version`.

**Emit events only after state has actually committed.** Emitting before updating lets observers see an event that never persisted if the update fails. If an operation is rejected or the new value equals the old value, whether to emit an “attempted change” event is a separate contract—**do not emit a fake `AttributeChangeNotification` when no real change occurred**.

## 4. `NotificationBroadcasterSupport` and `getNotificationInfo`

Common way to emit notifications:

~~~java
public final class Service extends NotificationBroadcasterSupport
        implements ServiceMXBean {
    // Read/write state and call sendNotification when state changes.
}
~~~

This is an **illustrative skeleton**, missing interface, constructor, and method definitions so it does not run standalone. `NotificationBroadcasterSupport` already implements `NotificationEmitter`, manages listener registrations, and provides `sendNotification`.

Declare supported notification types upfront:

~~~java
super(new MBeanNotificationInfo(
        new String[]{AttributeChangeNotification.ATTRIBUTE_CHANGE},
        AttributeChangeNotification.class.getName(),
        "Notifies when State changes"));
~~~

This call belongs **in the subclass constructor**. It supplies metadata so `getNotificationInfo()` and `MBeanServer.getMBeanInfo(ObjectName).getNotifications()` advertise expected notification types. If an MBean emits multiple event types, provide metadata for each appropriate type/class group.

**Metadata does not emit events by itself.** Conversely, if an implementation emits notifications without advertising them in metadata, JMX discovery tools will not know the MXBean supports notifications. Keep `MBeanNotificationInfo[]` aligned with the real event contract.

A JMX client can inspect:

~~~java
MBeanNotificationInfo[] info =
        server.getMBeanInfo(objectName).getNotifications();
~~~

This snippet belongs where `server` and `objectName` exist, not in a standalone file. It reveals **advertised event types**, not whether listeners are registered or whether notifications have ever been sent.

## 5. Adding listeners, filters, and handback

Observers do not need a direct reference to the Java object. They can subscribe through the JMX server:

~~~java
NotificationFilter filter =
        n -> AttributeChangeNotification.ATTRIBUTE_CHANGE
                     .equals(n.getType());

NotificationListener listener = (notification, handback) -> {
    if (notification instanceof AttributeChangeNotification change) {
        // Handle change.getAttributeName(),
        // change.getOldValue(), change.getNewValue().
    }
};

Object handback = "my-observer";
server.addNotificationListener(objectName, listener, filter, handback);
~~~

This is a snippet inside a method with valid `server`/`objectName`, not a complete program. `NotificationListener` is a functional interface. `NotificationFilter` keeps events of the right type; the complete demo also checks `attributeName="State"`.

**Handback** is subscriber-supplied context data that JMX passes back into the callback upon delivery. It helps listeners identify a subscription or correlation context; it is **not proof of sender authenticity and must never hold secrets**. Over remote connections, keep handback payloads small, serializable, and version-compatible.

When closing the observer:

~~~java
server.removeNotificationListener(
        objectName, listener, filter, handback);
~~~

**Pass the exact `filter` and `handback` object references used at registration** when removing by the four-argument overload. The overload taking only `listener` removes all registrations of that listener on the broadcaster, which may be broader than intended. Removing a listener does not cancel an already-running callback; asynchronous dispatch requires explicit shutdown and in-flight handling policies.

### `NotificationFilterSupport`: a small caveat

`NotificationFilterSupport.enableType(typePrefix)` is a convenience utility for type strings, yet its Javadoc documents **prefix matching**, not strict equality. If an application wants only exact `jmx.attribute.change` events and not `jmx.attribute.change.extra`, write a `NotificationFilter` using `equals(...)` as shown in the example.

Never put authorization logic inside a filter: clients supply the filter, whereas authorization must be enforced at the event source or remote connector per security policy.

## 6. Complete Java 17+ program: an MXBean emitting and receiving State changes

The standalone file **`MxBeanNotificationDemo.java`** uses **only the standard JDK**, with no Maven, no network ports, and no JMX remote connector. It registers an MXBean in the **local platform `MBeanServer`**, attaches a listener and filter, drives state changes through **`JMX.newMXBeanProxy`**, checks metadata, removes the listener, and cleans up the MXBean.

Design:

1. Interface `ServiceMXBean` defines `State`, `Version`, `start`, and `stop`.
2. Class `Service` extends `NotificationBroadcasterSupport` and implements `ServiceMXBean`.
3. Initial state `STOPPED`, `Version=0`.
4. `start()` transitions to `RUNNING`: emits event 1 (old/new).
5. Calling `start()` a second time when already `RUNNING`: emits **no** event.
6. `stop()` transitions back to `STOPPED`: emits event 2.
7. Remove listener, call `start()` again: state still changes and `Version=3`, yet the observer receives no event 3.
8. Unregister the MXBean from `MBeanServer` in `finally` to avoid leaving stale names/listeners after the test.
9. Event source is `ObjectName("example.monitor:type=Service")`, matching the JMX registration.

**Full source:**

~~~java
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import javax.management.AttributeChangeNotification;
import javax.management.JMX;
import javax.management.MBeanNotificationInfo;
import javax.management.MBeanServer;
import javax.management.Notification;
import javax.management.NotificationBroadcasterSupport;
import javax.management.NotificationFilter;
import javax.management.NotificationListener;
import javax.management.ObjectName;

public final class MxBeanNotificationDemo {
    public interface ServiceMXBean {
        String getState();
        long getVersion();
        void start();
        void stop();
    }

    public static final class Service extends NotificationBroadcasterSupport
            implements ServiceMXBean {
        private final ObjectName objectName;
        private String state = "STOPPED";
        private long version;

        Service(ObjectName objectName) {
            super(new MBeanNotificationInfo(
                    new String[]{AttributeChangeNotification.ATTRIBUTE_CHANGE},
                    AttributeChangeNotification.class.getName(),
                    "Notifies when State changes"));
            this.objectName = objectName;
        }

        @Override public synchronized String getState() {
            return state;
        }

        @Override public synchronized long getVersion() {
            return version;
        }

        @Override public void start() {
            changeState("RUNNING");
        }

        @Override public void stop() {
            changeState("STOPPED");
        }

        private void changeState(String next) {
            AttributeChangeNotification notification;
            synchronized (this) {
                if (state.equals(next)) return;
                String previous = state;
                state = next;
                long sequence = ++version;
                notification = new AttributeChangeNotification(
                        objectName, sequence, System.currentTimeMillis(),
                        "State changed", "State", "java.lang.String",
                        previous, next);
                notification.setUserData(Long.valueOf(sequence));
            }
            // Outside lock: listener code must not block state mutation lock.
            sendNotification(notification);
        }
    }

    public static void main(String[] args) throws Exception {
        MBeanServer server = ManagementFactory.getPlatformMBeanServer();
        ObjectName name = new ObjectName("example.monitor:type=Service");
        Service service = new Service(name);
        List<String> events = new ArrayList<>();
        NotificationFilter filter = notification ->
                AttributeChangeNotification.ATTRIBUTE_CHANGE.equals(
                        notification.getType())
                && notification instanceof AttributeChangeNotification change
                && "State".equals(change.getAttributeName());
        NotificationListener listener = (notification, handback) -> {
            AttributeChangeNotification change =
                    (AttributeChangeNotification) notification;
            events.add(change.getSequenceNumber() + ":"
                    + change.getOldValue() + "->" + change.getNewValue()
                    + ";source=" + change.getSource()
                    + ";handback=" + handback
                    + ";data=" + change.getUserData());
        };
        String handback = "consumer-A";
        boolean listenerAdded = false;
        boolean beanAdded = false;
        try {
            server.registerMBean(service, name);
            beanAdded = true;
            server.addNotificationListener(name, listener, filter, handback);
            listenerAdded = true;
            ServiceMXBean proxy =
                    JMX.newMXBeanProxy(server, name, ServiceMXBean.class);

            MBeanNotificationInfo[] info =
                    server.getMBeanInfo(name).getNotifications();
            boolean advertised = Arrays.stream(info)
                    .flatMap(i -> Arrays.stream(i.getNotifTypes()))
                    .anyMatch(AttributeChangeNotification.ATTRIBUTE_CHANGE::equals);
            System.out.println("is MXBean interface: "
                    + JMX.isMXBeanInterface(ServiceMXBean.class));
            System.out.println("registered: " + server.isRegistered(name));
            System.out.println("advertises AttributeChangeNotification: "
                    + advertised);
            System.out.println("initial State: " + proxy.getState());
            proxy.start();
            proxy.start(); // Repeated state: no change event.
            proxy.stop();
            System.out.println("events from two real transitions: "
                    + events.size());
            System.out.println("event one: " + events.get(0));
            System.out.println("event two: " + events.get(1));
            System.out.println("current State: " + proxy.getState());
            System.out.println("current Version: " + proxy.getVersion());
            server.removeNotificationListener(name, listener, filter, handback);
            listenerAdded = false;
            proxy.start();
            System.out.println("events after listener removal: "
                    + events.size());
            System.out.println("State after third transition: "
                    + proxy.getState());
            System.out.println("Version after third transition: "
                    + proxy.getVersion());
        } finally {
            if (listenerAdded) {
                server.removeNotificationListener(
                        name, listener, filter, handback);
            }
            if (beanAdded) server.unregisterMBean(name);
        }
        System.out.println("unregistered: " + !server.isRegistered(name));
    }
}
~~~

Run on Java 17 or newer:

~~~bash
javac --release 17 MxBeanNotificationDemo.java
java MxBeanNotificationDemo
~~~

**Exact stdout** compiled and executed on OpenJDK 24.0.2 with `--release 17`:

~~~text
is MXBean interface: true
registered: true
advertises AttributeChangeNotification: true
initial State: STOPPED
events from two real transitions: 2
event one: 1:STOPPED->RUNNING;source=example.monitor:type=Service;handback=consumer-A;data=1
event two: 2:RUNNING->STOPPED;source=example.monitor:type=Service;handback=consumer-A;data=2
current State: STOPPED
current Version: 2
events after listener removal: 2
State after third transition: RUNNING
Version after third transition: 3
unregistered: true
~~~

### What does each output line tell us?

- `is MXBean interface: true`: the `ServiceMXBean` naming convention is confirmed by `JMX.isMXBeanInterface`.
- `registered: true`: the object is registered in `MBeanServer` under the exact `ObjectName`.
- `advertises AttributeChangeNotification: true`: `MBeanNotificationInfo` appears in management metadata.
- `initial State: STOPPED`: the proxy reads the current attribute via JMX.
- `events from two real transitions: 2`: only `STOPPED→RUNNING` and `RUNNING→STOPPED` emit events; calling `start()` when already `RUNNING` emits no spurious event.
- The two `event one/two` lines show sequence, old/new values, source `ObjectName`, handback, and `userData` version.
- `current State: STOPPED`, `current Version: 2`: authoritative state after two transitions.
- `events after listener removal: 2`: the listener receives no events once removed; that does **not** mean the emitter stopped mutating.
- `State after third transition: RUNNING` and `Version after third transition: 3`: another event was emitted that the removed listener no longer observes.
- `unregistered: true`: cleaned up the demo `ObjectName` from the local `MBeanServer`.

**Proof scope:** the demo is synchronous, running on a single thread and local JMX server. When real applications use asynchronous executors, multiple threads, or remote JMX, callbacks can run on different threads, requiring thread-safe structures, reordering/delivery-gap handling, and shutdown coordination.

### Why construct the notification inside `synchronized` yet send it outside?

In `changeState`, updating `state`, `version`, and building the event are synchronized so old/new/version remain consistent. `sendNotification(notification)` is called only after releasing the lock. With **default synchronous dispatch**, invoking listeners under the lock allows slow listeners, re-entrant MXBean calls, or other lock acquisitions to cause delays or deadlocks.

However, this choice has a trade-off: **when multiple threads call `start`/`stop` concurrently**, version 2's event could be sent before version 1 because the two threads exit the lock at different times. Thus incrementing `Version` in transition order **does not automatically guarantee delivery order** across threads. If strict ordering is required, use a **single-thread sequencer/outbox** or serial executor enqueuing inside the critical section, with explicit backpressure and failure handling.

## 7. Distinguishing State, Version, and Notification sequence

Three kinds of data must not be confused:

| Kind | Purpose | Usage |
| --- | --- | --- |
| Current state | Current ground truth held by the MXBean | `getState()` or authoritative snapshot |
| State version | Count of committed state transitions | `getVersion()`, detects state changes |
| Notification sequence | Event sequence number from an emitter | Deduplication / gap detection per emitter |

In the demo, `Version` also serves as the sequence number. That is a design choice, not a JMX requirement. An emitter can send multiple notification types for a single update or emit only for a subset, in which case sequence and attribute version diverge.

### Why is polling still necessary?

Events can arrive late, listeners can attach after transitions occurred, JMX connections can drop, and events are **not retained indefinitely for late subscribers**. Safe dashboard startup:

~~~text
1. Connect to a trusted MBeanServer / management endpoint.
2. Register NotificationListener with an explicit filter.
3. Read current State and Version.
4. During steady state, apply events for near-real-time updates.
5. On reconnect, sequence/version gap, or uncertain state:
      re-read authoritative State/Version and resynchronize.
6. When stopping the dashboard: removeNotificationListener and close connector.
~~~

**Subscribing first and then reading state** narrows the window of missed events during initialization, yet an event can still arrive **while the snapshot is being read**. If `State`/`Version` getters do not provide an atomic snapshot, read version before and after, retry on mismatch, or add a **management operation returning a consistent snapshot** using Open Types. Event consumers must tolerate duplicates, reordering, and races rather than assuming global total order between state reads and events.

### Handling gaps

Suppose you have seen version 8 and next receive notification version 11. Versions 9 and 10 may have been dropped or delayed—you cannot infer intermediate states from version 11 alone. Never synthesize “all intermediate states occurred cleanly”. Re-read `getState/getVersion`, record a gap metric, and if exact auditing is required, use a **dedicated durable event log** managed by the business layer.

Sequence numbers can reset upon process restart or MBean re-registration. Identify an emitter by `ObjectName` **plus a lifecycle instance ID** when comparing across restarts, rather than sequence alone. For sources without a version contract, events are merely hints to re-check state, not a complete state log.

## 8. `NotificationListener` and safe operational requirements

`NotificationBroadcasterSupport` uses **synchronous dispatch by default**: `sendNotification` normally calls listeners' `handleNotification` on the event-emitting thread. The API also provides constructors accepting an `Executor` to dispatch notifications differently. An asynchronous dispatch mechanism does not automatically create an unbounded reliable queue, retries, or ordering guarantees.

**Avoid inside a listener:**
- Slow network calls or blocking database queries without timeouts.
- Heavy I/O or compressing megabytes inside the callback.
- Acquiring locks held by the emitter in a deadlock-prone lock order.
- Putting raw credentials, session IDs, tokens, or PII into `userData` or logs.
- Throwing unchecked exceptions expecting the broadcaster to retry.
- Assuming callbacks run exactly once per state in a distributed system.

**Best practices:**
- Filter narrowly by type and attribute.
- Read only needed metadata and copy simple values.
- Offload heavy processing to a **bounded queue or controlled executor**.
- Define a clear full-queue policy: drop with a metric, coalesce to latest state, or apply backpressure if supported.
- Catch exceptions inside the callback and write redacted logs.
- Remove listeners and close JMX connectors when done.
- Resynchronize via polling/snapshots whenever missed events are detected.

The `NotificationBroadcasterSupport` Javadoc notes that exceptions from a filter/listener do not stop other listeners from being called, yet **you should never rely on this as an error-recovery mechanism**. Observers performing critical side effects need idempotency, retries, durable queues, and auditing in a dedicated component.

### Collector thread safety

In the demo, `ArrayList` suffices because all state changes occur on one thread and the default broadcaster invokes listeners synchronously. If switched to `NotificationBroadcasterSupport(Executor, info...)`, or when remote JMX delivers on another thread, `ArrayList` becomes unsafe. Use `ConcurrentLinkedQueue`, `CopyOnWriteArrayList`, synchronized collections, or a dedicated event pipeline matching the load profile.

**Never retain listener references indefinitely:** a long-lived MXBean can pin the listener and everything its callback captures, leaking memory after a module or classloader is unloaded. This is critical in application servers, plugin architectures, and the long-lived platform `MBeanServer`.

## 9. `MBeanServer`, `ObjectName`, registration, and event sources

### `ObjectName` is a JMX identifier, not a Java class name

Example `ObjectName`:

~~~text
example.monitor:type=Service
~~~

Each `ObjectName` must be unique at registration time within an `MBeanServer`. Pick meaningful domains/properties conforming to `ObjectName` rules and free of secrets. Across tenants/processes, use tags with bounded cardinality, never allowing users to spawn unbounded `ObjectName`s.

Registration:

~~~java
MBeanServer server = ManagementFactory.getPlatformMBeanServer();
ObjectName name = new ObjectName("example.monitor:type=Service");
server.registerMBean(service, name);
~~~

This is a snippet inside a method; `service` is a valid MBean instance and the caller handles cleanup/errors. `registerMBean` registers management capabilities; it **does not enable remote JMX** in this example. `ManagementFactory.getPlatformMBeanServer()` is the local server of the current JVM.

### Notifications when an MBean is registered or unregistered

JMX also has the built-in **`MBeanServerDelegate`**, identified by:

~~~text
JMImplementation:type=MBeanServerDelegate
~~~

To listen for **registration/unregistration**, attach a listener to `MBeanServerDelegate` and handle `MBeanServerNotification.REGISTRATION_NOTIFICATION` or `UNREGISTRATION_NOTIFICATION`. That is a **different event category** from `Service`'s `AttributeChangeNotification`. Registering an MXBean does not mean its `State` attribute changed.

Snippet illustrating the mechanism:

~~~java
ObjectName delegate = new ObjectName(
        "JMImplementation:type=MBeanServerDelegate");
NotificationFilter registrations = n ->
        MBeanServerNotification.REGISTRATION_NOTIFICATION.equals(n.getType())
        || MBeanServerNotification.UNREGISTRATION_NOTIFICATION.equals(n.getType());
NotificationListener observer = (notification, handback) -> {
    if (notification instanceof MBeanServerNotification event) {
        ObjectName changedBean = event.getMBeanName();
        // Check domain/type and perform minimal work.
    }
};
server.addNotificationListener(delegate, observer, registrations, null);
// In finally: server.removeNotificationListener(
//        delegate, observer, registrations, null);
~~~

This is a method snippet requiring imports `ObjectName`, `MBeanServerNotification`, `NotificationFilter`, and `NotificationListener`; it is not a standalone Java file. Remove the listener in `finally` to avoid dangling references.

## 10. Platform MXBean: `MemoryMXBean` also emits notifications

Beyond custom MXBeans, `ManagementFactory.getMemoryMXBean()` returns a `MemoryMXBean` that can be used as a **`NotificationEmitter`**. Java SE 25 documentation specifies two memory threshold notification types:

- `MemoryNotificationInfo.MEMORY_THRESHOLD_EXCEEDED`: usage threshold exceeded on a `MemoryPoolMXBean` supporting this feature.
- `MemoryNotificationInfo.MEMORY_COLLECTION_THRESHOLD_EXCEEDED`: collection usage threshold exceeded after garbage collection, if the pool supports it.

**Not every heap allocation emits a notification.** Only threshold-crossing events fire when supported and configured on compatible pools; pools, providers, and GC collectors vary. Check `MemoryPoolMXBean.isUsageThresholdSupported()` and `isCollectionUsageThresholdSupported()` before configuring thresholds. Never rely on memory notifications as the sole defense against `OutOfMemoryError`, and never force GC hoping to trigger events.

**`MemoryMXBean` payload is structured:** `notification.getUserData()` is a `CompositeData` convertible to `MemoryNotificationInfo` via `MemoryNotificationInfo.from(...)`, reporting pool name, memory usage, and crossing count. Never cast `userData` directly to `MemoryNotificationInfo`.

### Java 17+ Program #2: observing `MemoryMXBean` without modifying thresholds

The standalone file **`PlatformMemoryNotificationDemo.java`** attaches a typed listener and decodes `CompositeData`, yet **does not** modify thresholds, try to fill the heap, or assume an event will arrive within milliseconds. This keeps test behavior deterministic across JVMs with varying memory pool layouts.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryNotificationInfo;
import java.lang.management.MemoryPoolMXBean;
import java.util.concurrent.atomic.AtomicLong;
import javax.management.NotificationEmitter;
import javax.management.NotificationFilter;
import javax.management.NotificationListener;
import javax.management.openmbean.CompositeData;

public final class PlatformMemoryNotificationDemo {
    public static void main(String[] args) throws Exception {
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        NotificationEmitter emitter = (NotificationEmitter) memory;
        AtomicLong handled = new AtomicLong();
        NotificationFilter filter = notification ->
                MemoryNotificationInfo.MEMORY_THRESHOLD_EXCEEDED.equals(
                        notification.getType())
                || MemoryNotificationInfo.MEMORY_COLLECTION_THRESHOLD_EXCEEDED
                        .equals(notification.getType());
        NotificationListener listener = (notification, handback) -> {
            if (notification.getUserData() instanceof CompositeData data) {
                MemoryNotificationInfo details = MemoryNotificationInfo.from(data);
                if (details != null && details.getPoolName() != null) {
                    handled.incrementAndGet();
                }
            }
        };
        emitter.addNotificationListener(listener, filter, null);
        try {
            System.out.println("memory MXBean: " + memory.getObjectName());
            System.out.println("is emitter: "
                    + (memory instanceof NotificationEmitter));
            System.out.println("pool list available: "
                    + (ManagementFactory.getMemoryPoolMXBeans() != null));
            // No threshold is changed here; no event is guaranteed.
        } finally {
            emitter.removeNotificationListener(listener, filter, null);
        }
        System.out.println("listener removed: true");
    }
}
~~~

Run:

~~~bash
javac --release 17 PlatformMemoryNotificationDemo.java
java PlatformMemoryNotificationDemo
~~~

**Exact stdout** verified on OpenJDK 24.0.2:

~~~text
memory MXBean: java.lang:type=Memory
is emitter: true
pool list available: true
listener removed: true
~~~

Across different runtimes, memory pool counts and threshold support vary. The code checks only that the pool list is **available**, without assuming specific pool or GC names. `AtomicLong handled` illustrates a thread-safe callback counter; it does not print “event count=0” because threshold events could fire asynchronously outside test control.

### When monitoring thresholds in production

A real system should:
1. Iterate over `ManagementFactory.getMemoryPoolMXBeans()`.
2. Filter pools where `isUsageThresholdSupported()` or `isCollectionUsageThresholdSupported()` is true.
3. Choose thresholds matching heap size/usage and capacity policies; set them with proper permissions and bounds checks.
4. Register a `NotificationEmitter` listener filtering for `MemoryNotificationInfo` types.
5. Decode via `MemoryNotificationInfo.from((CompositeData)notification.getUserData())`.
6. Emit throttled metrics/alerts alongside polling, allocation metrics, and JVM monitoring.
7. Never call `System.gc()` as an “event generator” in production.

Memory notifications signal threshold crossings per the JVM provider, **not a durable event stream for every allocation**. Oracle's `MemoryMXBean` docs also note this mechanism is meant for load distribution and not for recovering from severe low-memory conditions.

## 11. Open Types, `userData`, and remote compatibility

MXBean attribute/operation types use JMX **Open Type mapping**; for instance, `String` and `long` are cleanly exposed through MXBean proxies. However, **`Notification.userData`** is an arbitrary `Object` field on `Notification`, and is not automatically converted to Open Types the way MXBean getters are.

When notifications cross a JMX remote connector, design payloads to be:
- Small, flat, and versioned;
- Built from easy-to-serialize/recognize types like `String`, `Long`, or `CompositeData`;
- Free of application-specific classes if remote clients lack those classes;
- Free of secrets, raw configs with passwords, or PII;
- Documented regarding nullability, units, and stable fields.

Program #1 uses `Long` in `userData` for the version. That is simple and portable, yet **the `userData` contract is application-defined**. `AttributeChangeNotification.getOldValue()/getNewValue()` are also `Object`s and carry the same considerations over remote connectors. Never push megabyte-sized mutable object graphs or byte arrays into events.

### Metadata is also a public API

If clients rely on `getNotificationInfo` to auto-subscribe, changing type strings or attribute names is a breaking contract change. Use stable event types, version documentation, backward compatibility, and client tolerance for unknown events. Coordinate migrations whenever `userData` schemas change.

**Never encode schema versions using secret data** or unstable internal class names as `getType` without compatibility justification.

## 12. Observing changes via local and remote JMX

### Local JMX

`ManagementFactory.getPlatformMBeanServer()` returns the in-JVM server. Registering MXBeans and calling JMX APIs directly as in Program #1 enables fast local tests with no TCP ports or RMI configuration. Developers can inspect MBeans using JConsole/JMC if JVM attach is configured and permitted, though UIs should not be part of deterministic automated tests.

### Remote JMX

Over an `MBeanServerConnection` or JMX connector, external tools can read attributes, invoke operations, and subscribe to notifications when authorized. **This is a sensitive attack surface**: an MXBean exposing `stop()` could be abused to shut down the service.

For remote access:
- Require strong authentication, proper authorization, and transport encryption/TLS;
- Restrict firewall/bind addresses; never expose remote RMI/JMX publicly;
- Separate **read-only monitoring** roles from **mutating management operation** roles;
- Ensure secrets and notification payloads are redacted;
- Handle reconnects, reconnect gaps, timeouts, and connector lifecycles;
- Never copy instructions disabling JMX **authentication** for “quick testing” onto production machines.

Calling `JMX.newMXBeanProxy(connection,name,ServiceMXBean.class,true)` uses the overload enabling `NotificationEmitter` on the proxy when the target supports it, unlike the default proxy. The main program intentionally uses `MBeanServer.addNotificationListener` directly so subscription ownership and cleanup remain explicit.

## 13. State-change observation vs. metrics monitoring

Use notifications as **signals**:

~~~text
State STARTING -> RUNNING
Version 18
Notification: type=jmx.attribute.change, attribute=State,
old=STARTING, new=RUNNING, source=...
~~~

Use polling/snapshots for **current state**, and metrics for **measurements over time**:

| Need | Mechanism |
| --- | --- |
| Read current state | MXBean getter |
| Learn that a change just occurred | JMX Notification |
| Count how many transitions happened in 5 minutes | Metric counter/histogram |
| Track time spent in unhealthy state | Timers/gauges and tracing |
| Record every change for legal audit | Durable audit log/event store |
| Recover accurate state after reconnect | Read current state + version/snapshot |
| Replay all missed events | Durable broker/log, not raw JMX Notification |

Never treat notifications as persistent state storage. Transitions critical for recovery must be committed to a database, outbox, or event journal alongside business work. Notifications fire afterwards for low-latency observability; even if delivery fails, the authoritative source remains accurate.

## 14. Security and concurrency: non-negotiable boundaries

### Events can reorder

Suppose a service has two concurrent threads:
1. Thread A commits `STOPPED→RUNNING` version 5 and exits the lock.
2. Thread B commits `RUNNING→STOPPED` version 6.
3. Thread B calls `sendNotification(version=6)` before A.
4. Thread A calls `sendNotification(version=5)` afterwards.

If a dashboard applies events strictly by **arrival order**, it can show `RUNNING` when the true state is `STOPPED`. That is why you attach versions, handle stale/out-of-order events, and reconcile via snapshots.

To enforce per-emitter ordering, use a **serial event dispatcher** enqueuing in commit order, with bounded queues and overload handling. Simply configuring a serial `Executor` is insufficient if **submission** into that executor can still race across threads.

### Event timing and business logic

- **Never emit before commit:** observers may see a state that never existed.
- **Never emit while holding broad locks:** slow or re-entrant listeners cause lock contention.
- **Never let listener failures abort state mutations:** the authoritative source must stay independent.
- **Never emit entire sensitive configs:** include only field names or redacted values.
- **Never treat events as permission checks:** consumers can drop events; the server must still enforce current authorization.

For database-backed updates, MXBeans should read state from the service/repository; emit notifications **after transaction commit** or from a transactional outbox rather than writing state to two unsynchronized places.

### Sequence, timestamp, and runtime lifecycle

- Sequence numbers should increase per emitter when required by contract, typically via `AtomicLong` or inside a synchronized block.
- Event timestamps from `System.currentTimeMillis()` depend on wall clocks and can jump; never use them for precise durations or cross-machine total ordering.
- An `ObjectName` can be re-registered after a restart. Never assume version 1 of a new instance continues from version 99 of an old instance.
- Newly attached listeners do not receive historical notifications emitted before registration.
- Upon unregistration/deregistration, clean up listeners and reconnect; to detect an MBean reappearing, combine `MBeanServerDelegate` notifications with `queryNames`.

## 15. Common mistakes, symptoms, and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Only implementing `ServiceMXBean` without a broadcaster | No notifications emitted | Implement `NotificationEmitter`/`NotificationBroadcasterSupport` |
| Setter updates field without calling `sendNotification` | Listeners receive nothing | Emit after successful state change |
| Emitting even when `newValue == oldValue` | Event spam / skewed metrics | Define “real change” strictly |
| Omitting `MBeanNotificationInfo` | JMX clients cannot discover event types | Advertise proper metadata |
| Using arbitrary Java class names as `type` | Clients fail to recognize events | Use stable contract type strings |
| Ignoring `getAttributeName` | Listener processes wrong attributes | Filter by both type and attribute |
| Assuming `NotificationFilterSupport` is exact-match | Matches extended prefix types too | Use an `equals` predicate when needed |
| Casting plain `Notification` directly to `AttributeChangeNotification` | `ClassCastException` | Check type and `instanceof` |
| Not removing listeners | Memory leaks / duplicate callbacks | Remove in `finally` |
| Removing listener with mismatched filter/handback | `ListenerNotFoundException` or leaked registration | Retain registered object references |
| Using `ArrayList` with async dispatch | Data races / corruption | Thread-safe queue/collection |
| Callback makes slow network requests | Blocks state-mutating threads | Async bounded queue + timeouts |
| Emitting before commit | Observer sees uncommitted state | Commit first, emit after |
| Emitting outside lock and trusting arrival order | UI shows inverted state order | Use versions, snapshots, or serial dispatch |
| Relying solely on notifications for current state | Desyncs when events drop | Poll/resync by version |
| Treating sequence as globally unique | Collides across restarts/emitters | Combine with source/lifecycle identity |
| Sorting solely by `System.currentTimeMillis` | Clock drift / ties | Per-source sequence, version, monotonic clock |
| Putting hard-to-serialize internal objects in `userData` | Remote clients fail to decode | Simple types / `CompositeData` / schema |
| Putting secrets/PII in `userData` | Leaks via monitoring | Redact + least privilege |
| Expecting `MemoryMXBean` to fire on every heap growth | Logic bug, missed expectations | Fires only on supported threshold crossings |
| Calling `System.gc()` to force notifications | Poor performance, non-deterministic | Configure thresholds and proper monitoring |
| Remote JMX without auth/TLS | Exposes metrics/ops and JVM control | Authenticated, encrypted management network |
| Mistaking `MBeanServerDelegate` event for a `State` change | Corrupts dashboard state | Separate registration/unregistration from `AttributeChange` |
| Forgetting `unregisterMBean` in demos | Name collisions on re-runs | `finally` + `unregisterMBean` |
| Treating notifications like Kafka / exactly-once | Lost audit records | Separate durable broker/event store |

## 16. Testing checklist for an MXBean with notifications

| Case | Expectation |
| --- | --- |
| Interface ends with `MXBean` or uses `@MXBean` | JMX recognizes it as an MXBean |
| Register with unique `ObjectName` | `server.isRegistered == true` |
| `MBeanInfo.getNotifications` | Advertises `jmx.attribute.change` |
| Initial `getState` | Deterministic initial state and version 0 |
| Register listener/filter/handback | No exception thrown |
| Operation transitions `STOPPED→RUNNING` | One `AttributeChangeNotification` |
| Repeated operation while `RUNNING` | No new change notification emitted |
| Operation transitions `RUNNING→STOPPED` | Second notification emitted |
| Event type | Equals `AttributeChangeNotification.ATTRIBUTE_CHANGE` |
| Event attribute name/type | `State` / `java.lang.String` |
| Old/new values | Match exact before/after values |
| Event source | Matches emitter `ObjectName` |
| Event sequence | Increments per design |
| `userData` version | Decodes/casts cleanly as `Long` |
| Listener handback | Matches subscriber-provided object |
| Non-matching filter | Event is not delivered |
| Exact listener/filter/handback removal | Receives no further notifications |
| Removing non-existent listener | Handles `ListenerNotFoundException` intentionally |
| Bean still mutates state without listeners | State/version continue updating |
| Unregister MBean | `MBeanServer.isRegistered == false` |
| Multiple emitters of same type | Distinguished by `ObjectName` |
| Concurrent state updates | Consistent old/new/version; handles reordering |
| Slow listener | Does not stall critical state operations |
| Async executor shutdown | No leaked threads or silent event loss |
| Remote JMX disconnected | Reconnects and resyncs snapshot |
| Source restarted | Does not mix sequences with new instance |
| `MemoryMXBean` threshold support | Checks support flags before setting |
| Memory notification `userData` | `CompositeData` → `MemoryNotificationInfo` |
| MXBean notification containing PII | Never leaked to logs/remote connectors |
| Remote permissions | Monitors lack permission to invoke mutating operations |

**Testing only callback counts is insufficient:** verify **type, attribute, source, old/new values, sequence, and handback**. For remote JMX, add tests for ACLs, TLS, disconnects/reconnects, and throughput at hundreds of events/second.

## 17. Self-check quiz

1. **What is a JMX Notification?** An event emitted by an MBean/MXBean to registered listeners.
2. **Does an MXBean emit notifications automatically when a getter changes?** No.
3. **Which base class simplifies emitting notifications?** `NotificationBroadcasterSupport`.
4. **Which interface does an emitter implement?** `NotificationEmitter`, extending `NotificationBroadcaster`.
5. **Why implement `getNotificationInfo`?** To advertise event metadata to clients.
6. **How to register a listener from outside the MBean instance?** `MBeanServer.addNotificationListener`.
7. **How to remove a specific registration?** `removeNotificationListener(name,listener,filter,handback)`.
8. **What is a filter for?** Receiving only relevant notification types/attributes.
9. **What is handback?** Subscriber-supplied context passed back to the callback.
10. **How does `Notification.getType` differ from `getSource`?** Type classifies the event; source identifies the emitter.
11. **What does `AttributeChangeNotification` add beyond `Notification`?** `AttributeName`/`Type` and `Old`/`NewValue`.
12. **What is the standard attribute-change type string?** `jmx.attribute.change`.
13. **Who assigns the sequence number?** The emitter/application contract; JMX does not guarantee it automatically.
14. **Do timestamps establish distributed total order?** No.
15. **Should events be emitted before or after committing state?** After committing.
16. **What should you do when events arrive late or are missed?** Poll/resync current state + version.
17. **Is replay guaranteed for newly registered listeners?** No.
18. **How does `NotificationBroadcasterSupport` dispatch by default?** Synchronously.
19. **Can a slow listener affect the emitter?** Yes, under synchronous dispatch.
20. **When switching to an async executor, is `ArrayList` safe?** Thread-safe coordination is required.
21. **Can events reorder when two threads send outside a lock?** Yes.
22. **Does registering an MBean emit an `AttributeChangeNotification`?** Not automatically; the delegate emits separate registration events.
23. **What is the `ObjectName` of `MBeanServerDelegate`?** `JMImplementation:type=MBeanServerDelegate`.
24. **When does `MemoryMXBean` emit notifications?** When supported memory thresholds are configured and crossed.
25. **What type is `userData` on memory notifications?** `CompositeData`, decoded via `MemoryNotificationInfo.from`.
26. **Should you force the JVM heap full to trigger events?** No.
27. **Where does an MXBean interface use Open Types?** Attributes/operations across JMX.
28. **Does custom notification `userData` automatically Open-Type map every object?** No.
29. **Can sequence numbers reset across restarts?** Yes.
30. **Do notifications replace a durable audit log?** No.
31. **What does remote JMX require?** Authentication, authorization, TLS, and network isolation.
32. **Where is current state proven from?** Authoritative getters/snapshots, not assumed event history.
33. **Why use `finally` when adding listeners?** To avoid leaks and unwanted callbacks after shutdown.
34. **Can two listeners reuse the same callback?** Yes, multiple registrations are allowed; track removal properly.
35. **Should full `userData` always be logged?** Not if it may contain sensitive data.
36. **Why can notifications beat polling in certain cases?** Lower observation latency and fewer continuous requests.
37. **Why does polling remain important?** Initialization, reconnects, recovery, and verifying final state.
38. **Does an MXBean proxy receive events automatically?** Proxies default to attribute/operation calls; subscriptions require emitter/server setup and configuration.
39. **Which schema fields should a consumer know?** Type, source, attribute, old/new, version, and `userData`.
40. **What is `MBeanServerNotification` used for?** Detecting MBean registrations/unregistrations, not value changes.

## 18. Current official documentation

- [Java SE 25 — javax.management.Notification](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/Notification.html): type/source/sequence/timestamp/message/`userData`.
- [Java SE 25 — AttributeChangeNotification](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/AttributeChangeNotification.html): old/new values and `ATTRIBUTE_CHANGE`.
- [Java SE 25 — NotificationBroadcasterSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/NotificationBroadcasterSupport.html): `sendNotification`, metadata, default synchronous dispatch, `Executor`.
- [Java SE 25 — NotificationListener](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/NotificationListener.html): callback and handback.
- [Java SE 25 — NotificationEmitter](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/NotificationEmitter.html): register/remove overloads.
- [Java SE 25 — NotificationFilter](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/NotificationFilter.html): filter contract.
- [Java SE 25 — NotificationFilterSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/NotificationFilterSupport.html): prefix-based type filter.
- [Java SE 25 — MBeanNotificationInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/MBeanNotificationInfo.html): notification metadata.
- [Java SE 25 — MBeanServer](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/MBeanServer.html): register/unregister/listener/metadata/query operations.
- [Java SE 25 — JMX](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/JMX.html): MXBean proxy and `isMXBeanInterface`.
- [Java SE 25 — MBeanServerNotification](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/MBeanServerNotification.html): registration/unregistration notifications.
- [Java SE 25 — MemoryMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryMXBean.html): platform MXBean with threshold notifications.
- [Java SE 25 — MemoryNotificationInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryNotificationInfo.html): `CompositeData` payload and threshold types.
- [Java SE 25 — MemoryPoolMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryPoolMXBean.html): checking threshold monitoring support.
- [Oracle Java SE 25 — JMX Guide](https://docs.oracle.com/en/java/javase/25/jmx/java-management-extensions-guide.pdf): implementing notifications, broadcasters, listeners, and JMX monitoring.
- [Oracle Java SE 25 — Management and Monitoring](https://docs.oracle.com/en/java/javase/25/management/): modern JVM management and monitoring guide.

**Conclusion:** MXBeans expose current state and operations; `NotificationBroadcasterSupport` + `AttributeChangeNotification` emit signals when state actually changes. Listeners subscribe through `MBeanServer` with filters and handbacks; `MBeanNotificationInfo` metadata helps JMX tools discover event types. Sequence/version contracts must be designed explicitly, emitted after commit, and kept free of blocking callbacks. **Notifications do not replace current-state snapshots and do not guarantee replay or exactly-once delivery**, so always poll/resync on startup or reconnect. For platform MXBeans like `MemoryMXBean`, listen only to supported threshold notifications and decode `CompositeData` via the proper API—all of which remains fully applicable in Java 17+ today.