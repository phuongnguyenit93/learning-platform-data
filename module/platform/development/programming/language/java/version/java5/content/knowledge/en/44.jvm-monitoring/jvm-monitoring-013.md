# Attributes, Operations, and Notifications in Application MBeans

## 1. What Are Application MBeans Used For?

JMX allows an application to expose state and management operations through managed objects called **MBeans**. Monitoring tools or operational components can read service state, track counters, request draining an instance, or receive notifications when state changes.

An MBean typically provides three groups of members:

- **Attribute**: manageable data that can be read, or read/written if a setter exists.
- **Operation**: an explicitly invoked action, such as requesting to stop accepting requests or resetting counters.
- **Notification**: an event emitted by an MBean to report a change or condition requiring attention.

JMX and the MBean model are Java's standard management technology, still used with modern JDKs. In Java 5, JMX was integrated with the Platform MXBean and MBean Server model; applications can use the same mechanism to expose their own business/service state.

This lesson focuses on application MBeans. They complement the JVM's built-in Platform MXBeans, such as `MemoryMXBean` and `ThreadMXBean`. Application MBeans reflect domain/service state that the JVM cannot infer on its own.

After this lesson, you will be able to:

- Design a Standard MBean with a public interface following the naming convention.
- Distinguish attributes, operations, and notifications.
- Register an MBean in the Platform MBean Server using an `ObjectName`.
- Emit and receive notifications with `NotificationBroadcasterSupport`.
- Filter events, remove listeners, and manage the MBean lifecycle.
- Design safe management APIs with controlled permissions and cost.

## 2. The MBean Model: Attribute, Operation, Notification

An MBean can be viewed as a management contract:

```text
Ứng dụng
  |
  v
ServiceControl MBean
  |
  +-- Attributes
  |     +-- State                 (read-only)
  |     +-- AcceptingRequests     (read/write)
  |     +-- ProcessedCount        (read-only)
  |
  +-- Operations
  |     +-- drain()
  |
  +-- Notifications
        +-- service.state.changed
                |
                v
       JMX NotificationListener
                |
                v
       Monitoring / Operations tool
```

The three components serve different purposes:

| Component | Question answered | Example |
| --- | --- | --- |
| Attribute | What is the current state? | `State`, `ProcessedCount` |
| Operation | What action can an operator request? | `drain()` |
| Notification | What event just occurred? | Service transitioned to `DRAINING` |

Attributes suit polling and dashboards. Operations suit deliberate actions. Notifications suit events that need to be pushed to listeners without continuous polling.

Notifications are not a durable message queue. Disconnected listeners can miss events; current state must still be readable via an attribute or another status API.

## 3. Standard MBean and Naming Conventions

A Standard MBean is a simple way to expose a static management contract. The interface must follow a naming convention:

- The interface is named `ServiceControlMBean`.
- The implementation class is named `ServiceControl`.
- The class `ServiceControl` implements the interface `ServiceControlMBean`.

Interface example:

```java
public interface ServiceControlMBean {
    String getState();

    boolean isAcceptingRequests();

    void setAcceptingRequests(boolean accepting);

    long getProcessedCount();

    void drain();

    void resume();
}
```

JMX introspection uses getters/setters to recognize attributes:

| Method | MBean member |
| --- | --- |
| `getState()` | Attribute `State`, read-only |
| `isAcceptingRequests()` | Attribute `AcceptingRequests`, read-only if no setter exists |
| `setAcceptingRequests(boolean)` | Makes `AcceptingRequests` read/write |
| `getProcessedCount()` | Attribute `ProcessedCount`, read-only |
| `drain()` | Operation `drain` |
| `resume()` | Operation `resume` |

The attribute name is formed from the property name after `get`, `is`, or `set`. An attribute is not a directly accessed Java field; JMX invokes the corresponding method to read or write.

Use simple, stable data types for the management contract. Choose clear names, keep return types consistent, and avoid arbitrarily renaming attributes/operations because JMX clients may depend on this contract.

## 4. Readable and Writable Attributes

An attribute can be:

- **Read-only**: has only a getter.
- **Read/write**: has both a getter and a setter.
- **Write-only**: has only a setter; usually should be avoided because management tools cannot read back the current value.

Example:

```java
public interface WorkerPoolMBean {
    int getActiveWorkers();

    int getQueueSize();

    boolean isPaused();

    void setPaused(boolean paused);
}
```

`ActiveWorkers` and `QueueSize` are read-only metrics. `Paused` is a property modifiable via a setter.

A setter must validate the value, check current state, and ensure thread safety. Do not treat an MBean setter as a place to bypass business validation. If a change involves multiple steps or can be disruptive, a specifically named operation usually expresses intent more clearly than a generic setter.

### 4.1. Getters Should Be Fast and Side-Effect Free

A JMX tool may read an attribute repeatedly or concurrently from multiple clients. Getters should:

- Return a snapshot or a thread-safely protected state value.
- Have short execution time and predictable cost.
- Not make network calls, database queries, or wait on long locks.
- Not mutate application state.
- Not return an internal mutable object that callers could modify.

If a value requires expensive computation, update a snapshot in a separate component and let the getter read that snapshot.

## 5. Operations and Designing Management Actions

An operation is a method exposed so clients can request an action. Example:

```java
public interface ServiceControlMBean {
    String getState();

    void drain();

    void resume();
}
```

`drain()` and `resume()` express management actions more clearly than a `Mode` attribute with multiple values and hidden side effects.

A good operation should:

- Have a name that accurately describes the action.
- Validate preconditions before changing state.
- Have safe repeat behavior when appropriate (idempotent).
- Return an understandable result or error.
- Not block a JMX request waiting on unbounded long-running work.
- Have separate access permissions if the operation affects operations.

For long operations such as drain or reload, the operation can initiate the request and return; progress state is reflected through attributes and notifications. Avoid making remote clients hold a synchronous call for a long time.

## 6. Implementing a Thread-Safe Stateful MBean

The following example exposes service state, a processed request counter, request acceptance control, and the `drain()` operation. State changes emit notifications:

```java
import java.util.concurrent.atomic.AtomicLong;
import javax.management.Notification;
import javax.management.NotificationBroadcasterSupport;
import javax.management.MBeanNotificationInfo;

public interface ServiceControlMBean {
    String getState();

    boolean isAcceptingRequests();

    void setAcceptingRequests(boolean accepting);

    long getProcessedCount();

    void drain();

    void resume();
}

public final class ServiceControl
        extends NotificationBroadcasterSupport
        implements ServiceControlMBean {

    private static final String STATE_CHANGED =
            "com.example.service.state.changed";
    private static final String NOTIFICATION_SOURCE =
            "com.example.app:type=ServiceControl,name=orders";

    private final Object stateLock = new Object();
    private final AtomicLong sequence = new AtomicLong();
    private final AtomicLong processedCount = new AtomicLong();

    private String state = "RUNNING";
    private boolean acceptingRequests = true;

    public String getState() {
        synchronized (stateLock) {
            return state;
        }
    }

    public boolean isAcceptingRequests() {
        synchronized (stateLock) {
            return acceptingRequests;
        }
    }

    public long getProcessedCount() {
        return processedCount.get();
    }

    // Được ứng dụng gọi nội bộ sau khi xử lý request.
    // Method này không nằm trong interface MBean nên không được công bố.
    public void recordProcessedRequest() {
        processedCount.incrementAndGet();
    }

    public void setAcceptingRequests(boolean accepting) {
        Notification notification = null;

        synchronized (stateLock) {
            if (acceptingRequests != accepting) {
                acceptingRequests = accepting;
                state = accepting ? "RUNNING" : "DRAINING";

                notification = new Notification(
                        STATE_CHANGED,
                        NOTIFICATION_SOURCE,
                        sequence.incrementAndGet(),
                        System.currentTimeMillis(),
                        "Service state changed to " + state);
                notification.setUserData(state);
            }
        }

        // Gửi notification ngoài synchronized block để listener
        // không giữ stateLock trong lúc xử lý sự kiện.
        if (notification != null) {
            sendNotification(notification);
        }
    }

    public void drain() {
        setAcceptingRequests(false);
    }

    public void resume() {
        setAcceptingRequests(true);
    }

    @Override
    public MBeanNotificationInfo[] getNotificationInfo() {
        String[] types = new String[] { STATE_CHANGED };
        String className = Notification.class.getName();
        String description = "Service state transition";

        return new MBeanNotificationInfo[] {
            new MBeanNotificationInfo(
                    types, className, description)
        };
    }
}
```

In the example, the MBean interface determines what clients are allowed to call. `recordProcessedRequest()` is strictly an internal method because it is not in the interface. `AtomicLong` protects the counter when multiple requests update concurrently; getters synchronize on `stateLock` to read state consistently with the setter; that same lock protects updating the `state` and `acceptingRequests` pair.

The notification is constructed inside the synchronized block but dispatched outside it. Listeners may perform other work or call back into the MBean; you should not hold the service's internal lock while emitting events.

In real source code, place public interfaces and classes in separate Java files following code organization rules. The example presents them together to illustrate the contract-implementation relationship.

## 7. Registering the MBean in the Platform MBean Server

The JVM provides the Platform MBean Server via `ManagementFactory`. An application can register its own MBean in this server:

```java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;
import javax.management.ObjectName;
import javax.management.JMException;

MBeanServer mBeanServer =
        ManagementFactory.getPlatformMBeanServer();

ObjectName objectName;
ServiceControl serviceControl;
try {
    objectName = new ObjectName(
            "com.example.app:type=ServiceControl,name=orders");
    serviceControl = new ServiceControl();
    mBeanServer.registerMBean(serviceControl, objectName);
} catch (JMException e) {
    throw new IllegalStateException(
            "Cannot register ServiceControl MBean", e);
}
```

`ObjectName` identifies the MBean in the MBean Server. The structure typically consists of a domain and key properties:

- Domain: `com.example.app`.
- Type: `ServiceControl`.
- Name: `orders`.

The name must be unique within the same MBean Server. On duplicate registration, JMX throws `InstanceAlreadyExistsException`; do not silently replace an MBean managed by another component.

Register the MBean during the service's startup lifecycle and unregister when the component shuts down if the application manages that lifecycle itself. Avoid re-registering on every request.

## 8. Accessing Attributes and Invoking Operations via MBeanServer

Besides remote access by JMX tools, an application can interact via `MBeanServer` within the same process. The example assumes the MBean Server has been retrieved and the MBean registered as in the previous section:

```java
import javax.management.Attribute;
import javax.management.JMException;
import javax.management.ObjectName;

try {
    ObjectName name = new ObjectName(
            "com.example.app:type=ServiceControl,name=orders");
    String state = (String) mBeanServer.getAttribute(name, "State");
    Boolean accepting = (Boolean) mBeanServer.getAttribute(
            name, "AcceptingRequests");

    mBeanServer.setAttribute(
            name,
            new Attribute("AcceptingRequests", Boolean.FALSE));

    mBeanServer.invoke(
            name,
            "drain",
            new Object[0],
            new String[0]);
} catch (JMException e) {
    throw new IllegalStateException("JMX operation failed", e);
}
```

This example illustrates how JMX sees attributes and operations. In real applications, if internal code already holds a reference to the service, call the service API directly; MBean Server is primarily an administrative boundary and tool-integration layer.

Attribute and operation names are part of the public contract. When renaming them, consider compatibility with deployed dashboards, scripts, and JMX clients.

## 9. Notification and NotificationBroadcasterSupport

An MBean can emit notifications by:

1. Extending `NotificationBroadcasterSupport`, or implementing `NotificationBroadcaster`/`NotificationEmitter` directly.
2. Creating a `Notification` object.
3. Calling `sendNotification()`.
4. Advertising notification types via `getNotificationInfo()`.

A Notification typically contains:

| Field | Meaning |
| --- | --- |
| `type` | Event type code |
| `source` | Object emitting the event |
| `sequenceNumber` | Increasing sequence number within the emitter |
| `timeStamp` | Emission timestamp |
| `message` | Short description |
| `userData` | Additional data |

Type should use a stable namespace, such as `com.example.service.state.changed`. Sequence numbers help listeners recognize relative order from the same source, but do not turn notifications into a durable log.

`getNotificationInfo()` describes the notification types the MBean can emit. This metadata helps JMX tools know what events the MBean exposes; it does not replace permission checks or event content validation.

## 10. Registering a NotificationListener

An in-process client can register a listener directly:

```java
import javax.management.Notification;
import javax.management.NotificationListener;
import javax.management.NotificationFilter;
import javax.management.JMException;

NotificationListener listener = new NotificationListener() {
    public void handleNotification(
            Notification notification, Object handback) {
        System.out.println(
                notification.getType()
                + ": " + notification.getMessage());
    }
};

NotificationFilter filter = new NotificationFilter() {
    public boolean isNotificationEnabled(
            Notification notification) {
        return "com.example.service.state.changed"
                .equals(notification.getType());
    }
};

try {
    mBeanServer.addNotificationListener(
            objectName,
            listener,
            filter,
            null);
} catch (JMException e) {
    throw new IllegalStateException("Cannot register listener", e);
}
```

The listener receives only events satisfying the filter. `objectName` is the MBean name registered in the previous section. `handback` is a context object passed by the registrant and returned in the callback; with remote JMX, pay attention to serialization limits and object lifecycles.

When events are no longer needed, remove the listener:

```java
try {
    mBeanServer.removeNotificationListener(objectName, listener);
} catch (JMException e) {
    throw new IllegalStateException("Cannot remove listener", e);
}
```

Do not retain a listener longer than the lifecycle of the component that owns it. A forgotten listener can hold references to large objects, creating a memory leak or continuing to handle events after the component has stopped.

## 11. NotificationFilter and userData

Filters should check types and simple conditions. Do not run database queries or time-consuming work inside `isNotificationEnabled()`.

`userData` should be small, have a stable schema, and be transmissible over connectors. If remote clients receive notifications, data objects must be compatible with the connector's transport/serialization mechanism and JMX policies. Simple types like `String`, numeric wrappers, or `CompositeData` are usually easier to manage than arbitrary domain objects.

Do not place passwords, access tokens, session secrets, or sensitive business payloads into `message` or `userData`. Notifications may be forwarded to multiple listeners and logging systems.

## 12. MXBeans and Management Data Types

Standard MBeans suit contracts with simple Java types. If you need to expose composite data types that JMX clients in other environments can understand, MXBeans map Java types to JMX Open Types.

Common conventions:

- Standard MBean: interface suffixed with `MBean`, e.g., `ServiceControlMBean`.
- MXBean: interface suffixed with `MXBean`, e.g., `ServiceMetricsMXBean`, or annotated with the MXBean annotation per the API.

MXBeans are helpful when exposing data like maps, lists, enums, or custom types mappable to Open Types. Even then, design a stable schema; changing data structures can still affect clients.

Do not directly return internal objects such as connection pools, executors, threads, database sessions, or mutable domain entities. Create a management DTO or Open Type with controlled fields.

## 13. MBean Lifecycle: Registration and Unregistration

An MBean needs a clear lifecycle:

```text
Application startup
      |
      v
Create MBean implementation
      |
      v
Register with ObjectName
      |
      v
Monitoring clients attach
      |
      v
Read attributes / invoke operations
      |
      v
Application shutdown
      |
      v
Remove listeners and unregister MBean
```

When the application manages unregistration itself:

```java
if (mBeanServer.isRegistered(objectName)) {
    mBeanServer.unregisterMBean(objectName);
}
```

Unregister only MBeans that the component truly owns. Do not delete JVM MBeans or MBeans of other components. If the application uses a framework/container managing lifecycles, integrate registration and unregistration into the framework's lifecycle callbacks.

## 14. MBeanInfo and Metadata

For Standard MBeans, JMX can introspect the interface to generate metadata about attributes and operations. `MBeanInfo` describes:

- Attribute names and types.
- Whether an attribute is readable/writable.
- Operations, parameters, and return types.
- Published notifications.
- Description of the MBean.

If a schema must change dynamically at runtime, `DynamicMBean` lets you provide metadata and handle get/set/invoke manually. This mechanism is more flexible, though it also requires maintaining consistency between metadata and implementation yourself. For most services, Standard MBeans or MXBeans are easier to test and maintain.

Do not implement `DynamicMBean` merely to change attribute values. Getters/setters and operations in an interface are sufficient for static contracts.

## 15. Securing MBeans and Management Operations

Attributes and operations can expose information or alter production state. Therefore, MBean design is part of the administrative surface:

- Expose only information needed for operations.
- Do not put secrets, tokens, private keys, or personal data into attributes.
- Separate permission to read metrics from permission to invoke state-changing operations.
- Enable remote JMX only when there is a clear operational need.
- Protect remote connectors with authentication, TLS, and network access restrictions.
- Grant least privilege to each operator/client group.
- Audit sensitive operations, including actor, timestamp, action, and outcome.
- Validate all operation parameters just like a normal administrative API.

`getPlatformMBeanServer()` returns only the in-process MBean Server; that call itself does not open a remote port. Remote JMX requires configuring a separate connector. Do not expose unauthenticated management ports to public networks.

Do not rely on SecurityManager as a new protection mechanism; modern security design must be based on authentication, connector/infrastructure authorization, network isolation, and application-layer permission checks.

## 16. Performance and Reliability

MBeans are called by external tools, either via polling or events. Treat methods exposed via JMX as APIs whose callers are not wholly controlled by the application:

- Getters must not block for long and must not perform arbitrary I/O.
- Operations should have timeouts or return quickly after accepting long-running requests.
- Do not hold application locks while invoking listeners or performing network I/O.
- Do not emit notifications for every ordinary request if frequency is too high.
- Coalesce events or emit only when state actually changes.
- Use consistent sequence numbers and timestamps.
- Handle listener disconnects and remove listeners according to lifecycle.
- Do not assume notifications are persisted when no subscriber is present.

If guaranteed delivery of business events is needed, use an appropriate event log or message broker. JMX notifications are a management/observation channel, not a replacement for the system's durable event delivery mechanism.

## 17. Testing MBeans

A test suite should cover:

**Contract and introspection**

- MBean interface follows naming conventions.
- Attribute getters/setters are recognized with the right names and types.
- Operations appear in MBeanInfo.
- Read-only attributes cannot be written.
- MBean registers under the right ObjectName and duplicate registration is detected.

**Behavior**

- Getters return accurate snapshots and have no side effects.
- Setters reject invalid values.
- Operations transition state accurately and are idempotent where appropriate.
- Notifications emit only on state transitions.
- Sequence numbers increase and notification types are correct.
- Filters accept the expected event types.
- Listeners are removed when the component stops.

**Security and operations**

- Read-only clients cannot invoke administrative operations.
- Remote JMX requires authentication and a protected channel.
- Notifications do not contain secrets.
- Getters and operations do not unexpectedly block request paths.
- MBeans are unregistered according to lifecycle.

## 18. Common Mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| MBean fails to register | Interface does not follow naming convention or is non-public | Use `ServiceControlMBean` for class `ServiceControl` |
| Attribute does not appear | Getter/setter violates JavaBeans rules | Check `getX`, `isX`, `setX` |
| Internal method unintentionally exposed | Method placed in the MBean interface | Include only necessary management methods in the interface |
| Getter slows down application | Getter queries network/database or waits on lock | Return pre-updated snapshot |
| Operation performs uncontrolled actions | Missing state and permission validation | Validate input, state transitions, and authorization |
| Listener receives too many events | Emitting notifications on every small action | Emit only on state changes or coalesce events |
| Listener retained after shutdown | Listener not removed | Manage listeners by lifecycle |
| Sending large objects in userData | Unstable payload or difficult to serialize | Use small data with clear schema |
| Thinking notifications are a message queue | Notifications are not durably stored when listeners are absent | Use attributes to read state; use event store/broker for durable delivery |
| Duplicate ObjectName registration | Two components share a name | Design clear namespace and ownership lifecycle |
| Thinking getPlatformMBeanServer opens remote JMX | Confusing local MBean Server with connector | Configure a separate remote connector and secure it |
| Exposing secrets in attributes | Treating MBeans as harmless internal dashboards | Classify data and expose only required fields |

## 19. Self-Check Exercises

1. Distinguish attributes, operations, and notifications of an MBean.
2. Why does a Standard MBean require an interface following naming conventions?
3. Which attributes do `getState()` and `setAcceptingRequests()` map to?
4. When should an operation be used instead of a setter?
5. Why should an MBean getter be fast, thread-safe, and side-effect free?
6. Write a `ServiceControlMBean` interface with two attributes and one operation.
7. Register an MBean in the Platform MBean Server with an ObjectName having a domain and key properties.
8. Create a notification with type, sequence number, timestamp, and userData.
9. What is the role of `getNotificationInfo()`?
10. Register a NotificationListener with a filter and remove the listener when no longer needed.
11. Distinguish Standard MBeans from MXBeans.
12. Why do notifications not replace a message broker?
13. List measures to protect remote JMX.
14. Design a test for an idempotent drain operation.

## 20. Principles for Modern Java

- Use Standard MBeans for simple, static management contracts; use MXBeans when mapping data types to Open Types is needed.
- Expose only attributes, operations, and notifications that serve real operational needs.
- Use getters/setters per convention and operations with action-expressing names.
- Keep getters fast and side-effect free; protect state with appropriate synchronization.
- Use `NotificationBroadcasterSupport` for notifications and publish metadata via `getNotificationInfo()`.
- Emit events when state changes; do not treat JMX notifications as durable event logs.
- Use ObjectNames with clear namespaces, register at startup, and unregister per lifecycle.
- Protect remote JMX with authentication, TLS, authorization, and network isolation.
- Do not expose secrets or mutable internal objects.
- Test MBean contracts, access permissions, listener lifecycles, and performance impact.

## References

- [Java SE 25 API – javax.management](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/package-summary.html) — MBeans, attributes, operations, notifications, and MBean Server.
- [Java SE 25 API – ManagementFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ManagementFactory.html) — Platform MBean Server.
- [Java SE 25 API – NotificationBroadcasterSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/NotificationBroadcasterSupport.html) — emitting notifications from MBeans.
- [Java SE 25 API – NotificationListener](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/NotificationListener.html) — receiving notifications.
- [Java SE 25 API – MBeanInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/MBeanInfo.html) — MBean metadata.
- [Java SE 25 JMX Technology Documentation](https://docs.oracle.com/en/java/javase/25/jmx/) — JMX management model, connectors, and security.
