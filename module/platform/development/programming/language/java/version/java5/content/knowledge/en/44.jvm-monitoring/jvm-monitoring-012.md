# MBeanServer, ObjectName, and Registering Standard MBeans

Java Management Extensions (JMX) provides a mechanism for applications to expose state and management operations through MBeans. In Java 5, `MBeanServer` is the registry and dispatch point for operations on MBeans; `ObjectName` uniquely identifies an MBean within a server; a Standard MBean is a common MBean type whose contract is defined by a Java interface following a naming convention.

These three concepts commonly go together:

- **Standard MBean interface** describes the attributes and operations allowed to be managed.
- **ObjectName** names the MBean instance inside an MBeanServer.
- **MBeanServer** registers, looks up, reads/writes attributes, invokes operations, and provides metadata.

These core JMX APIs have existed since Java 5 and are still used in modern Java systems. This lesson focuses on Standard MBeans and standard operations; it does not depend on internal implementations of any specific JVM.

## 1. Basic JMX Model

An MBean is a Java object exposed through a management interface. Tools such as JConsole or a JMX client can read attributes, invoke operations, and receive notifications if supported by the MBean.

```text
Application object
      |
      | implements Standard MBean interface
      v
  Standard MBean
      |
      | registerMBean(mbean, objectName)
      v
   MBeanServer
      |
      +---- getAttribute / setAttribute
      |
      +---- invoke operation
      |
      +---- getMBeanInfo
      |
      +---- notifications
      |
      v
JMX client / monitoring tool
```

MBeanServer manages the registration lifecycle and provides a uniform interface for accessing MBeans. It does not automatically turn every object in an application into an MBean; an object must follow a valid MBean model and be registered.

A JVM can have a platform MBeanServer holding platform MXBeans and application-registered MBeans. Sharing this server lets management tools observe both the JVM and application components in one place.

## 2. What Is MBeanServer?

`javax.management.MBeanServer` is the central interface of JMX. Commonly used operations:

| Method | Purpose |
| --- | --- |
| `registerMBean(object, name)` | Registers an object under an ObjectName |
| `unregisterMBean(name)` | Unregisters an MBean |
| `isRegistered(name)` | Checks whether a name is registered |
| `getObjectInstance(name)` | Retrieves metadata for the registered instance |
| `getAttribute(name, attribute)` | Reads a single attribute |
| `setAttribute(name, attribute)` | Writes a single attribute |
| `getAttributes(name, names)` | Reads multiple attributes |
| `setAttributes(name, attributes)` | Writes multiple attributes |
| `invoke(name, operation, params, signature)` | Invokes an operation |
| `getMBeanInfo(name)` | Reads MBean metadata |
| `queryNames(pattern, query)` | Finds ObjectNames matching pattern/query |
| `getMBeanCount()` | Counts registered MBeans |

In applications running inside the same JVM, obtain the platform server with:

```java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;

MBeanServer server =
        ManagementFactory.getPlatformMBeanServer();
```

`ManagementFactory.getPlatformMBeanServer()` has existed since Java 5. The method returns the platform MBeanServer, creating or retrieving the JVM's shared server. Do not create a new MBeanServer for each MBean if the goal is for JVM monitoring tools to see application MBeans.

If an independent server is needed, JMX provides `MBeanServerFactory`; however, you must deliberately manage its lifecycle, connectors, and how management tools locate that server.

## 3. ObjectName Identifies an MBean

`ObjectName` identifies an MBean within the scope of an MBeanServer. General syntax:

```text
domain:key1=value1,key2=value2,...
```

Example:

```java
ObjectName name = new ObjectName(
        "com.example.monitoring:type=QueueMonitor,name=orders");
```

Where:

- `com.example.monitoring` is the domain, typically the application's package or namespace.
- `type=QueueMonitor` describes the MBean type.
- `name=orders` distinguishes a specific instance.

A complete ObjectName within the same MBeanServer must identify a unique MBean. Do not register two different MBeans under the same ObjectName.

Use a dedicated domain for your application or module to avoid name collisions with platform MBeans or other libraries. Use stable, meaningful key properties such as `type`, `name`, `component`, or `tenant` per your management model.

## 4. Constructing ObjectNames Safely

When a key property value comes from dynamic data, do not concatenate strings arbitrarily. Characters such as commas, colons, equals signs, quotes, or wildcards have special meaning in ObjectName. Use `ObjectName.quote()` to quote values:

```java
String queueName = "orders,priority=high";
ObjectName name = new ObjectName(
        "com.example.monitoring:type=QueueMonitor,name="
        + ObjectName.quote(queueName));
```

When reading back a quoted value, use `ObjectName.unquote()` for the quoted key property. Do not manually strip quotes or escape via ad-hoc string replacements.

ObjectName supports patterns for finding MBeans:

```java
ObjectName pattern = new ObjectName(
        "com.example.monitoring:type=QueueMonitor,*");
Set<ObjectName> names = server.queryNames(pattern, null);

for (ObjectName candidate : names) {
    System.out.println(candidate.getCanonicalName());
}
```

Wildcard patterns are suitable for queries, not as instance names for registration. Check `isPattern()` when receiving an ObjectName from configuration or external APIs. Do not pass a pattern instead of a concrete name to `registerMBean()`.

`getCanonicalName()` returns the canonical representation with key properties in standard order, useful for logging and comparisons. Do not rely on the string ordering of key properties assembled by callers.

## 5. Standard MBean and Naming Conventions

A Standard MBean uses an interface whose name ends with `MBean`. If the implementation class is named `QueueMonitor`, the corresponding interface is `QueueMonitorMBean`:

```text
QueueMonitorMBean.java
        |
        | implemented by
        v
QueueMonitor.java
        |
        | registered under
        v
com.example.monitoring:type=QueueMonitor,name=orders
```

Conventions:

- The interface must be named `<ImplementationClassName>MBean`.
- The interface and implementation class need appropriate visibility for JMX introspection; usually both are public top-level types. The implementation class must implement that exact interface.
- Public methods of the interface form the management contract.
- Getters/setters following JavaBeans conventions become attributes.
- Remaining methods are exposed as operations.

For example, `getQueueDepth()` creates a read-only `QueueDepth` attribute; `getCapacity()` and `setCapacity(int)` create a readable/writable `Capacity` attribute; `resetStatistics()` is an operation.

An MBean interface should be small, stable, and expose only information/actions needed for operations. Do not put every business method of an object into the management interface.

## 6. Declaring a Standard MBean Interface

Create `QueueMonitorMBean.java`:

```java
package com.example.monitoring;

public interface QueueMonitorMBean {

    int getQueueDepth();

    int getCapacity();

    void setCapacity(int capacity);

    long getAcceptedCount();

    void resetStatistics();
}
```

Mapping rules:

| Method in interface | Attribute/operation |
| --- | --- |
| `int getQueueDepth()` | Attribute `QueueDepth`, read-only |
| `int getCapacity()` | Attribute `Capacity`, read-write if a setter exists |
| `void setCapacity(int)` | Setter for attribute `Capacity` |
| `long getAcceptedCount()` | Attribute `AcceptedCount`, read-only |
| `void resetStatistics()` | Operation `resetStatistics` |

Boolean getters can use `isRunning()` to create the `Running` attribute. Attribute names are derived from the portion after get/is/set following JavaBeans rules.

Data types should be simple and compatible with JMX open data. With Standard MBeans, avoid returning internal application objects or classes lacking suitable representation for remote clients.

## 7. Implementing a Standard MBean

Create `QueueMonitor.java`:

```java
package com.example.monitoring;

public class QueueMonitor implements QueueMonitorMBean {

    private int queueDepth;
    private int capacity = 100;
    private long acceptedCount;

    public synchronized int getQueueDepth() {
        return queueDepth;
    }

    public synchronized int getCapacity() {
        return capacity;
    }

    public synchronized void setCapacity(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException(
                    "capacity must be greater than zero");
        }
        if (capacity < queueDepth) {
            throw new IllegalArgumentException(
                    "capacity cannot be smaller than queue depth");
        }
        this.capacity = capacity;
    }

    public synchronized long getAcceptedCount() {
        return acceptedCount;
    }

    public synchronized void resetStatistics() {
        acceptedCount = 0L;
    }

    // Application methods not declared in QueueMonitorMBean
    // are not exposed as Standard MBean attributes or operations.
    public synchronized boolean recordAccepted() {
        if (queueDepth >= capacity) {
            return false;
        }
        queueDepth++;
        acceptedCount++;
        return true;
    }

    public synchronized void recordCompleted() {
        if (queueDepth > 0) {
            queueDepth--;
        }
    }
}
```

Only methods declared in `QueueMonitorMBean` are exposed under the Standard MBean contract. Other application methods such as `recordAccepted()` and `recordCompleted()` do not automatically become management operations.

Methods invoked via MBeanServer can run concurrently with business threads. The example uses `synchronized` to keep related fields consistent; in real applications, synchronize according to the actual data model and avoid holding locks for long periods inside management methods.

Setters must validate input values. A JMX client with attribute write access can alter application state; do not treat administrative operations as always-trusted input.

## 8. Registering a Standard MBean

After creating the implementation, register the object with the platform MBeanServer:

```java
package com.example.monitoring;

import java.lang.management.ManagementFactory;

import javax.management.MBeanServer;
import javax.management.ObjectName;

public final class MonitoringBootstrap {

    private MonitoringBootstrap() {
    }

    public static ObjectName registerQueueMonitor()
            throws Exception {
        MBeanServer server =
                ManagementFactory.getPlatformMBeanServer();

        ObjectName name = new ObjectName(
                "com.example.monitoring:type=QueueMonitor,name=orders");

        QueueMonitor monitor = new QueueMonitor();
        server.registerMBean(monitor, name);
        return name;
    }
}
```

`registerMBean()` returns an `ObjectInstance` and may throw exceptions such as:

- `InstanceAlreadyExistsException`: the ObjectName is already registered.
- `NotCompliantMBeanException`: the object does not comply with MBean conventions.
- `MBeanRegistrationException`: the MBean's registration callback failed.
- `MalformedObjectNameException`: the ObjectName string is invalid.

In the example, the method declares `throws Exception` to focus on the main flow. Production code should catch specific exceptions and handle them according to the application lifecycle. Do not swallow registration failures and assume the MBean is ready.

If an application can start multiple components registering the same name, clarify which component owns the ObjectName. Do not arbitrarily unregister an MBean belonging to another component just to register a new instance.

## 9. Checking and Unregistering an MBean

Check before accessing:

```java
if (server.isRegistered(name)) {
    ObjectInstance instance = server.getObjectInstance(name);
    System.out.println(instance.getClassName());
}
```

When the component stops, unregister the exact MBean owned by that component:

```java
if (server.isRegistered(name)) {
    server.unregisterMBean(name);
}
```

`isRegistered()` is useful for checking state, but the check-then-register pair is not an atomic operation. If multiple threads or components can register the same ObjectName, you must still handle `InstanceAlreadyExistsException`.

Unregistering only removes the MBean from MBeanServer; it does not automatically close executors, sockets, or application resources referenced by the MBean. Manage component resource lifecycles explicitly.

## 10. Reading and Writing Attributes via MBeanServer

JMX clients or code in the same JVM can interact via attribute names:

```java
Integer depth = (Integer) server.getAttribute(
        name, "QueueDepth");

server.setAttribute(
        name,
        new Attribute("Capacity", Integer.valueOf(200)));

Long accepted = (Long) server.getAttribute(
        name, "AcceptedCount");
```

Primitive types are boxed when passing through APIs returning `Object`: `int` becomes `Integer`, `long` becomes `Long`. Attribute names are case-sensitive per metadata; `QueueDepth` is not `queueDepth`.

Reading/writing multiple attributes:

```java
String[] requested = new String[] {
        "QueueDepth", "Capacity", "AcceptedCount"
};

AttributeList values = server.getAttributes(name, requested);
```

`getAttributes()` may return a list containing only attributes that were read successfully; do not assume the element count always matches the requested names. Similarly, `setAttributes()` may skip invalid or unwritable attributes. If per-field results are needed, inspect the returned AttributeList and handle specific errors.

## 11. Invoking Operations via MBeanServer

Methods that are not getters/setters are exposed as operations. Invoke an operation with `invoke()`:

```java
server.invoke(
        name,
        "resetStatistics",
        new Object[0],
        new String[0]);
```

The last two arrays hold parameters and parameter type names respectively. For operations with parameters, the signature must match class names per the MBean contract:

```java
Object result = server.invoke(
        name,
        "changeMode",
        new Object[] { "safe" },
        new String[] { "java.lang.String" });
```

In the example above, `changeMode(String)` must be declared as an operation in the MBean interface. Avoid naming ordinary operations `setX(...)` or `getX()` because those names are interpreted by the JMX introspector under attribute conventions.

`invoke()` can throw `ReflectionException` when the operation/signature is not found, `MBeanException` when the operation throws an exception, or `InstanceNotFoundException` if the MBean is no longer registered. Do not turn management errors into fake successes.

## 12. Metadata via MBeanInfo

MBeanServer provides metadata so management tools can discover an MBean without knowing its implementation class:

```java
MBeanInfo info = server.getMBeanInfo(name);

MBeanAttributeInfo[] attributes =
        info.getAttributes();
for (int i = 0; i < attributes.length; i++) {
    System.out.println(
            attributes[i].getName() +
            " readable=" + attributes[i].isReadable() +
            " writable=" + attributes[i].isWritable());
}

MBeanOperationInfo[] operations =
        info.getOperations();
for (int i = 0; i < operations.length; i++) {
    System.out.println(operations[i].getName());
}
```

`MBeanInfo` describes class name, description, attributes, constructors, operations, and notifications. Standard MBean metadata is inferred from the interface by convention; JMX tools use metadata to display read-only/read-write attributes and operation lists.

Metadata is a public contract. Changing attribute names, data types, or operations can break management scripts, dashboards, and JMX clients. Manage changes to MBean interfaces like API changes.

## 13. Querying and Managing Multiple MBeans

An application can register multiple instances of the same type under different ObjectNames:

```java
Set<ObjectName> names = server.queryNames(
        new ObjectName(
                "com.example.monitoring:type=QueueMonitor,*"),
        null);

for (ObjectName candidate : names) {
    Integer depth = (Integer) server.getAttribute(
            candidate, "QueueDepth");
    System.out.println(
            candidate.getCanonicalName() + " depth=" + depth);
}
```

`queryNames()` returns the matching set of ObjectNames. You can use `queryMBeans()` if you also need `ObjectInstance`s. Query patterns can filter by domain and key properties; `QueryExp` allows additional conditions, though complex CPU-heavy queries should be avoided on large MBeanServers.

Do not make ObjectNames depend on secrets or personal data. MBean names are commonly displayed in monitoring tools and logs.

## 14. Lifecycle Callbacks with MBeanRegistration

If an MBean needs to know when it is registered or unregistered, the implementation can implement `MBeanRegistration`:

```java
public class QueueMonitor
        implements QueueMonitorMBean, MBeanRegistration {

    public ObjectName preRegister(
            MBeanServer server,
            ObjectName name) throws Exception {
        // Kiểm tra dependency hoặc lưu tham chiếu cần thiết.
        return name;
    }

    public void postRegister(Boolean registrationDone) {
        // registrationDone == TRUE nếu đăng ký thành công.
    }

    public void preDeregister() throws Exception {
        // Chuẩn bị dừng công việc nền nếu component sở hữu.
    }

    public void postDeregister() {
        // Hoàn tất cleanup sau khi đã bỏ đăng ký.
    }
}
```

The example only illustrates the callbacks; when adding them to the earlier `QueueMonitor` class, retain the implemented attribute/operation methods. `preRegister()` can return a different ObjectName for the server to use, though implicit renaming should be avoided without a clear reason.

Do not perform slow I/O or wait indefinitely inside lifecycle callbacks. If a callback throws an exception, the registration/unregistration operation may fail and MBeanServer will report the corresponding error.

## 15. Notifications from Standard MBeans

An MBean can emit notifications to report events instead of forcing clients to poll continuously. Implementations typically extend `NotificationBroadcasterSupport` and declare notification metadata:

```java
public class QueueMonitor
        extends NotificationBroadcasterSupport
        implements QueueMonitorMBean {

    private long sequenceNumber;

    public synchronized void publishQueueWarning(String message) {
        Notification notification = new Notification(
                "com.example.queue.warning",
                this,
                ++sequenceNumber,
                System.currentTimeMillis(),
                message);
        sendNotification(notification);
    }

    public MBeanNotificationInfo[] getNotificationInfo() {
        String[] types = new String[] {
                "com.example.queue.warning"
        };
        return new MBeanNotificationInfo[] {
            new MBeanNotificationInfo(
                    types,
                    Notification.class.getName(),
                    "Queue monitoring notifications")
        };
    }
}
```

This is an implementation variant illustrating notifications; if applied to the earlier `QueueMonitor`, keep the attributes/operations in the same class. Listeners can be registered:

```java
server.addNotificationListener(
        name,
        new NotificationListener() {
            public void handleNotification(
                    Notification notification,
                    Object handback) {
                System.out.println(
                        notification.getType() + ": " +
                        notification.getMessage());
            }
        },
        null,
        null);
```

Notifications help reduce polling, yet clients still need to handle reconnects, missed events, and initial snapshots. Do not put passwords, tokens, or sensitive content into notification messages.

## 16. Standard MBeans and Other MBean Types

JMX has multiple MBean models:

| Type | How the management interface is described | When to use |
| --- | --- | --- |
| Standard MBean | Interface named by convention `ClassNameMBean` | Simple, stable management APIs |
| MXBean | MXBean contract and open types | Standardized data type exchange, suited for platform management |
| Dynamic MBean | Manually provides `MBeanInfo` and handles attributes/operations via `DynamicMBean` | Metadata changes dynamically or naming convention is undesirable |
| Model MBean | More flexible metadata model via descriptors | General management systems, usually with framework support |

Standard MBean is an easy-to-understand choice when the contract rarely changes. If a class does not follow the naming convention yet you still want the Standard MBean model, JMX provides the `StandardMBean` wrapper to specify the implementation and interface explicitly.

Example using the wrapper:

```java
QueueMonitor monitor = new QueueMonitor();
StandardMBean wrapper = new StandardMBean(
        monitor, QueueMonitorMBean.class);
server.registerMBean(wrapper, name);
```

`StandardMBean` checks that the implementation is compatible with the specified interface and provides an MBean wrapper for the server. This approach is useful when the implementation class name does not match the `ClassNameMBean` convention; for classes already following the convention, the instance can be registered directly as in the earlier example.

Do not choose Dynamic MBean or Model MBean solely because they are more capable; avoid adding unnecessary complexity. For JVM metrics, prefer existing platform MXBeans rather than creating duplicate beans yourself.

## 17. Securing MBeans and Remote JMX

An in-process MBeanServer does not automatically enable remote access. To manage from another process, the application must configure a JMX connector server. The JMX Remote API has existed since Java 5, but remote management creates a security boundary that must be controlled:

- Enable authentication for JMX clients.
- Encrypt transport with TLS per JDK/provider configuration.
- Restrict bind addresses, firewalls, and network policies.
- Grant metric-reading permissions separately from permissions to invoke operations or write attributes.
- Do not expose MBeans with dangerous operations to monitor-only accounts.
- Do not place credentials on the command line, in URLs, or in logs.
- Check access permissions from both local and remote clients.

A Standard MBean interface is an administrative surface. A method like `resetStatistics()` or a setter changing capacity can affect a live system. Expose only needed operations, validate inputs, and control who is permitted to invoke them.

Do not use ObjectName as an authorization mechanism. ObjectName identifies objects; authorization must be enforced by the connector/security layer and application logic.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Interface not following `ClassNameMBean` convention | Registration fails with NotCompliantMBeanException | Name the interface to match the implementation class |
| Non-public MBean interface | Provider cannot introspect validly | Expose appropriate interface and keep contract stable |
| Two instances using the same ObjectName | InstanceAlreadyExistsException | Design unique domain/type/name |
| Concatenating dynamic values into ObjectName | Parse error or unintended names | Use ObjectName.quote() for key properties |
| Using an ObjectName pattern for registration | Pattern does not identify a specific instance | Use patterns only for queryNames/queryMBeans |
| Confusing getters/setters with operations | Client does not see expected attributes | Follow JavaBeans naming conventions |
| Putting all business methods in the interface | Overly broad management surface | Expose only necessary attributes/operations |
| Ignoring exceptions from registerMBean | Application assumes MBean is ready | Handle registration errors explicitly and fail startup if required |
| Checking isRegistered then assuming registration will succeed | Race when multiple components register | Handle InstanceAlreadyExistsException |
| Invoking long-running operations in JMX thread | Slows down clients and affects operations | Bound duration, offload long work to a stateful job |
| Not synchronizing MBean with business threads | Inconsistent snapshots | Design thread safety for attributes and operations |
| Unregistering without cleaning up resources | Threads/sockets continue running | Manage resource lifecycle separately |
| Opening unauthenticated remote JMX | Data leak or unauthorized operation calls | TLS, authentication, least privilege, and network restrictions |
| Putting secrets into attributes/notifications | Credentials leaked via admin tools | Do not expose secrets; redact logs and notifications |

## 19. Practice Exercises

### Exercise 1 — Roles of the Three Components

What responsibilities do MBeanServer, ObjectName, and the Standard MBean interface have?

**Answer:** The interface describes the management contract; ObjectName identifies the instance; MBeanServer registers and dispatches operations onto the instance.

### Exercise 2 — Naming Convention

What Standard MBean interface name does a class named `OrderMonitor` require?

**Answer:** `OrderMonitorMBean`.

### Exercise 3 — Attribute or Operation

How are `getQueueDepth()` and `resetStatistics()` mapped?

**Answer:** getQueueDepth creates a read-only QueueDepth attribute; resetStatistics is an operation.

### Exercise 4 — ObjectName

In `com.example:type=QueueMonitor,name=orders`, which part is the domain?

**Answer:** `com.example`; the key/value pairs after the colon are key properties.

### Exercise 5 — Duplicate Registration

registerMBean throws InstanceAlreadyExistsException. What does that indicate?

**Answer:** That ObjectName already has an MBean registered in that MBeanServer; handle ownership and naming rather than unregistering an instance you do not own.

### Exercise 6 — Writing Attributes

Which API sets Capacity to 200?

**Answer:** Call `setAttribute(name, new Attribute("Capacity", Integer.valueOf(200)))` after checking permissions and values.

### Exercise 7 — Querying

To find all QueueMonitors in domain com.example, which API do you use?

**Answer:** Create an ObjectName pattern and call `queryNames(pattern, null)`.

### Exercise 8 — Remote JMX

Should an MBeanServer be exposed to a public network relying solely on an obscure ObjectName?

**Answer:** No. ObjectName is not a security mechanism; authentication, TLS, least privilege, and network restrictions are required.

## Key Takeaways

- `MBeanServer` is the registry and dispatch point for management operations; `ObjectName` identifies an MBean within a server.
- ObjectName has the form `domain:key=value,...`; use a dedicated domain and quote dynamic values with `ObjectName.quote()`.
- Standard MBeans use an interface named `<ImplementationClassName>MBean`; getters/setters become attributes, other methods become operations.
- `ManagementFactory.getPlatformMBeanServer()` retrieves the JVM's shared platform MBeanServer and has existed since Java 5.
- Register using `registerMBean()`; handle duplicate, compliance, and lifecycle exceptions explicitly.
- Use `getAttribute()`, `setAttribute()`, `invoke()`, and `getMBeanInfo()` to read, write, invoke, and discover metadata.
- ObjectName patterns are for queries; do not use patterns as registration names.
- MBean methods can be invoked concurrently with business code; design thread safety and avoid long-blocking operations.
- MBeanRegistration and NotificationBroadcasterSupport support lifecycle callbacks and event notifications.
- Remote JMX requires authentication, TLS, least privilege, and network restrictions; ObjectName does not replace authorization.
