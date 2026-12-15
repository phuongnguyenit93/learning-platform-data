# JMX.newMXBeanProxy and Invoking MXBeans via Proxy in Java

## 1. Why is an MXBean proxy needed?

In JMX (Java Management Extensions), an **MXBean** is a management interface that lets monitoring and control tools observe and operate on application/JVM components using **Open Types**. A monitoring tool can read performance data from an MBean server without loading all the internal Java classes of the monitored object.

On the application side, you have two ways to interact with a registered MBean:

- **Low-level API:** `MBeanServerConnection.getAttribute(...)`, `setAttribute(...)`, and `invoke(...)` with string attribute/operation names and an `ObjectName`.
- **Typed proxy:** created via `JMX.newMXBeanProxy(...)`, then invoked like an ordinary Java interface: `proxy.getSize()`, `proxy.setMode("active")`, `proxy.reset()`.

`JMX.newMXBeanProxy` belongs to package `javax.management`, module `java.management`, and **remains the current API in Java 17+**. It does not start a JMX server, make network calls when given a local `MBeanServer`, or grant access permissions automatically. Its core responsibility is creating a **Java dynamic proxy** that converts Java types ↔ JMX Open Types and forwards calls over `MBeanServerConnection`.

Lesson objectives:

1. Understand the signatures of both `JMX.newMXBeanProxy` overloads and the four core inputs.
2. Create an MXBean, register it in an `MBeanServer`, build a proxy, read/write attributes, and invoke operations.
3. Observe mappings `List<String> ↔ String[]`, `Map<String,Integer> ↔ TabularData`, and `MemoryUsage ↔ CompositeData`.
4. Understand `MBeanServerInvocationHandler`, `Proxy`, and `equals/hashCode/toString` semantics.
5. Subscribe and unsubscribe to notifications via `notificationEmitter=true`.
6. Distinguish proxy creation from target MBean existence or access permissions.
7. Know when to choose `newMXBeanProxy`, `newMBeanProxy`, and `ManagementFactory.newPlatformMXBeanProxy`.
8. Manage errors, remote connections, authorization, and resource lifecycles.

> **Remember:** A typed proxy is a **client-side adapter** for the JMX API; it **does not turn** an arbitrary MBean into an MXBean, create a server, or guarantee that connections or operations will succeed.

## 2. Three distinct entities: interface, MBean instance, and proxy

Suppose you want to monitor cache state:

~~~java
public interface CacheMXBean {
    int getSize();
    void clear();
}
~~~

This interface defines the management contract. A `Cache` object implementing it holds the real state. The object is registered in an `MBeanServer` under an `ObjectName`, e.g. `demo.cache:type=Cache`. Finally, a client creates a **proxy** from connection + `ObjectName` + interface class:

~~~java
CacheMXBean proxy = JMX.newMXBeanProxy(
        connection,
        new ObjectName("demo.cache:type=Cache"),
        CacheMXBean.class);

int current = proxy.getSize();
proxy.clear();
~~~

This is a snippet: `connection` must be an `MBeanServerConnection` pointing to the server holding the Cache MBean; `CacheMXBean` and its implementation must be validly declared. Without them, the isolated lines are not a complete runnable program. The full program in section 11 provides all definitions and the local environment.

### 2.1. Call flow through the proxy

~~~text
Java client code                         MBeanServer
----------------                         -----------
CacheMXBean proxy
       |
       | proxy.getSize()
       v
java.lang.reflect.Proxy
       |
       v
MBeanServerInvocationHandler
       |
       | getAttribute(ObjectName, "Size")
       +------------------------------------> registered Cache MXBean
       |                                         |
       | <---------------------------------------+
       |         OpenData / primitive value
       v
OpenType -> Java type conversion
       |
       v
int size returned to caller
~~~

When an operation takes complex parameter types, the proxy also **converts Java arguments to OpenData** before sending, then converts the OpenData return value back to the type declared on the MXBean interface.

### 2.2. Do not confuse `ObjectName` with Java class name

| Component | Function | Example |
| --- | --- | --- |
| `CacheMXBean.class` | Management interface contract | Public Java interface |
| `new Cache()` | Implementation object holding state | In-memory cache |
| `MBeanServer` | MBean registry/dispatcher | Local server created by app |
| `ObjectName` | Instance name in the registry | `demo.cache:type=Cache` |
| `MBeanServerConnection` | Local or remote call path to the registry | `MBeanServer` is also a connection |
| `CacheMXBean proxy` | Client adapter forwarding calls | JDK dynamic proxy object |

Multiple MBean instances can share the same Java interface with different `ObjectName`s; a single proxy points to **one connection and one specific `ObjectName`**. Swapping or unregistering the server-side instance affects subsequent calls; the proxy neither owns nor locks the target object's lifecycle.

## 3. Current `JMX.newMXBeanProxy` API

Two overloads:

~~~java
public static <T> T newMXBeanProxy(
        MBeanServerConnection connection,
        ObjectName objectName,
        Class<T> interfaceClass);

public static <T> T newMXBeanProxy(
        MBeanServerConnection connection,
        ObjectName objectName,
        Class<T> interfaceClass,
        boolean notificationEmitter);
~~~

These are illustrative signatures verified against Java SE 26. The three-argument overload is equivalent to calling the four-argument overload with `notificationEmitter=false`.

| Parameter | Meaning | What to validate |
| --- | --- | --- |
| `connection` | `MBeanServerConnection` to forward operations | Local/remote target, open state, auth/permissions |
| `objectName` | Target instance in the server | Valid domain/properties and authorized access |
| `interfaceClass` | Java interface serving as the proxy contract | Mappable under MXBean rules, matches server contract |
| `notificationEmitter` | When true, proxy also implements `NotificationEmitter` | Server-side MBean actually emits notifications |

The return type `T` gives the caller a typed reference: `CacheMXBean proxy`. Internally, it is an instance created by `java.lang.reflect.Proxy` with an `MBeanServerInvocationHandler`.

**There are no hostname/port parameters** in `newMXBeanProxy`. For remote JMX, establishing and identifying the server happens beforehand via `JMXConnectorFactory` and `MBeanServerConnection`.

### 3.1. Interface check and compliance errors

`JMX.newMXBeanProxy` can throw `IllegalArgumentException` if `interfaceClass` is not a valid management interface or lacks valid MXBean type mappings. **That does not mean the method rejects every interface lacking the `MXBean` suffix.** Testing on Java 17/JDK24 shows that a public interface `PlainView` declaring only `String getMode()`, even though `JMX.isMXBeanInterface(PlainView.class) == false`, can still create a typed proxy and read the `Mode` attribute from a compatible MXBean.

Distinguish:

- `JMX.isMXBeanInterface(type)`: **auto-export recognition rules** based on `public`, `MXBean` suffix, or `@MXBean`.
- `JMX.newMXBeanProxy(..., type)`: **client proxy creation capability** with mappable management method signatures.
- `MBeanServer.isRegistered(name)` and `mxbean` descriptor: **the registered entity** on the server.
- Actual call `proxy.getX()`: **a JMX I/O/dispatch and data conversion**, which can fail due to target absence, type mismatch, permissions, network, or server-side logic.

Preferably, public APIs should use the **exact MXBean interface contract** published by the server rather than relying on a look-alike interface that happens to have matching methods.

## 4. Prerequisites before creating a proxy

A reliable workflow for applications:

1. Identify the management interface published by the server (e.g., `MetricsMXBean`).
2. Determine the exact registered `ObjectName`.
3. Obtain an `MBeanServerConnection`: local server or authenticated/authorized remote connector.
4. To fail fast, check `isRegistered(name)` and `getMBeanInfo(name)`, especially the `mxbean` descriptor.
5. Call `JMX.newMXBeanProxy(connection, name, MetricsMXBean.class)`.
6. Invoke getters, setters, and operations per contract.
7. Catch and handle errors on **every call**, not only at proxy creation.
8. When using notifications, register the listener, remove it in `finally`, and close any caller-owned connector.

### 4.1. Checking whether the target is registered

~~~java
if (!connection.isRegistered(objectName)) {
    throw new IllegalStateException("Required MXBean not registered");
}
~~~

This is a snippet where `connection` and `objectName` are already created. `isRegistered` is a call that can involve remote I/O; between this check and the next call, the MXBean could still be unregistered or the connection dropped. It is a **useful preflight check**, not an atomic transaction preventing races.

### 4.2. Checking instance metadata, not just the Java suffix

~~~java
MBeanInfo info = connection.getMBeanInfo(objectName);
Object rawFlag = info.getDescriptor()
        .getFieldValue(JMX.MXBEAN_FIELD);

boolean isMxBean = Boolean.parseBoolean(
        String.valueOf(rawFlag));
~~~

The JMX `mxbean` descriptor field verifies whether the instance was registered with MXBean semantics. Do not treat `type=MXBean` in the `ObjectName` as proof: that is just text in the instance name.

If an MXBean is implemented by a third-party provider, inspect metadata and OpenType definitions per contract and handle missing fields or errors gracefully.

### 4.3. Creating a proxy does not require the target MBean to exist

This is an important verified behavior:

~~~java
ObjectName missing =
        new ObjectName("demo.metrics:type=Missing");

MetricsMXBean proxy = JMX.newMXBeanProxy(
        connection, missing, MetricsMXBean.class);
~~~

The proxy **constructs successfully** even when `connection.isRegistered(missing)==false`. However, `proxy.getMode()` fails when the invocation is actually forwarded to the server. Never write a health check like:

~~~java
boolean healthy = proxy != null;
~~~

That only proves the proxy object was created; it **does not prove** the server exists, the connection is active, the user is authorized, or returned data is valid.

## 5. How do getters and setters pass through `MBeanServerConnection`?

An MXBean interface typically uses JavaBeans-like conventions:

~~~java
public interface MetricsMXBean {
    String getMode();
    void setMode(String value);
    boolean isEnabled();
    void reset();
}
~~~

Standard signatures:

- `getMode()` → reads attribute `"Mode"`.
- `setMode(value)` → updates attribute `"Mode"`.
- `isEnabled()` → reads boolean attribute `"Enabled"`.
- `reset()` → invokes JMX operation `"reset"`.

When using a typed proxy:

~~~java
String original = proxy.getMode();
proxy.setMode("active");
String updated = proxy.getMode();
proxy.reset();
~~~

This is a snippet; `proxy` is an initialized `MetricsMXBean`. Underneath, the handler typically executes:

~~~java
connection.getAttribute(name, "Mode");

connection.setAttribute(
        name,
        new Attribute("Mode", "active"));

connection.invoke(name, "reset", new Object[0], new String[0]);
~~~

This is an **equivalent conceptual illustration of the mechanism**, not necessarily the exact internal call sequence of every JDK/provider; `name` is the `ObjectName`. The proxy hides raw attribute strings, `Attribute` wrappers, and operation signatures.

### 5.1. Type-safety benefits and limitations

Benefits:

- The Java compiler checks method names and argument/return types against the interface.
- Avoids writing `getAttribute("...")` and OpenData casts at every call site.
- Can share the same interface between MXBean producer and client when classpath alignment is appropriate.

Limitations:

- **Compile-time** type safety does not guarantee the server-side MBean still exposes that attribute/operation.
- Any method can fail due to remote I/O, security, mapping, or business logic errors.
- Between a getter and a subsequent setter call, state can change concurrently; a proxy does not create a transaction.
- A proxy does not auto-retry, follow `ObjectName` changes across restarts, or lock consistency.

### 5.2. Never turn getters into heavy work

MXBean getters may be polled continuously by monitoring agents. Return a small metric snapshot rather than running database scans, network calls, or unbounded blocking operations. A typed proxy improves readability, not the runtime time/memory cost of server-side methods.

## 6. Invoking operations and handling parameters

Suppose the interface declares:

~~~java
public interface MetricsMXBean {
    int add(int left, int right);
    List<String> reverse(List<String> values);
    void reset();
}
~~~

Typed proxy:

~~~java
int sum = proxy.add(2, 5);

List<String> mirrored = proxy.reverse(
        List.of("a", "b", "c"));

proxy.reset();
~~~

Expected demo output:

~~~text
sum = 7
mirrored = [c, b, a]
~~~

These are results of the illustrative implementation, **not standard built-in Java JMX methods**. At the JMX server level, `add` and `reverse` are operations; the proxy converts arguments to Open Types, calls `MBeanServerConnection.invoke(...)`, and converts the result back.

### 6.1. Generic types and reconstruction

`List<String>` is not sent verbatim as a `java.util.List` across standard MXBean mapping. MXBean mapping turns it into `String[]`, usable by generic JMX tools. When the proxy receives `String[]`, the handler reconstructs the list type per the contract.

This differs from Standard MBeans, which can expose Java-specific types directly. Thus `JMX.newMXBeanProxy` is **not simply another name** for `JMX.newMBeanProxy`.

### 6.2. Never invoke arbitrary operations from user input

If a client accepts user-supplied operation names and forwards them to `connection.invoke(...)`, apply allowlisting and authorization. A typed interface reduces accidental misuse, yet **does not replace security policy**: if `reset()` affects production, access to the management connection itself must be restricted.

## 7. OpenType mapping: List, Map, CompositeData

MXBeans are designed to convert a defined set of Java types into JMX Open Data. That is the most important aspect when calling via proxy.

| Java type in MXBean interface | Common raw JMX OpenType | Value through typed proxy |
| --- | --- | --- |
| `int` / `long` / `boolean` | Corresponding primitive/wrapper | Declared type |
| `String` | `String` | `String` |
| `List<String>` | `String[]` via `ArrayType` | `List<String>` |
| `Map<String,Integer>` | `TabularData` | `Map<String,Integer>` |
| `MemoryUsage` | `CompositeData` | `MemoryUsage` |
| Eligible Java enum | `String` of enum name | Enum value |
| `ObjectName` | `ObjectName` | `ObjectName` |
| Eligible MXBean reference | `ObjectName` | Appropriate MXBean proxy/reference |
| Arbitrary `Object` | **No general mapping** | Not valid automatically |

**Do not assume every Java class can be converted.** Types may require `@ConstructorProperties`, `from(CompositeData)`, or other reconstruction rules depending on the type and API. Nested collections/maps carry their own mapping requirements.

### 7.1. `List<String>`

Server exposes getter:

~~~java
public List<String> getTags() {
    return List.of("alpha", "beta");
}
~~~

When registered as an MXBean:

~~~java
Object raw = server.getAttribute(name, "Tags");
boolean openArray = raw instanceof String[];

List<String> typed = proxy.getTags();
~~~

In the demo, `openArray==true` and `typed.equals(List.of("alpha","beta"))==true`. Do not confuse the raw OpenData response with the proxy's return type.

### 7.2. `Map<String,Integer>`

Server:

~~~java
public Map<String, Integer> getCounts() {
    return Map.of("accepted", 3, "rejected", 1);
}
~~~

Raw JMX:

~~~java
Object raw = server.getAttribute(name, "Counts");
boolean table = raw instanceof TabularData;
~~~

Proxy:

~~~java
Map<String, Integer> counts = proxy.getCounts();
int accepted = counts.get("accepted");
~~~

The test confirms raw data is `TabularData`, while the proxy returns `Map<String,Integer>`. **Do not rely on Map iteration order** after OpenData reconstruction unless a specific contract requires and tests it.

### 7.3. `MemoryUsage` and `CompositeData`

`java.lang.management.MemoryUsage` is an MXBean-friendly type widely used by the JDK. In the demo:

~~~java
MemoryUsage usage = new MemoryUsage(1L, 2L, 3L, 4L);
~~~

Fields `init`, `used`, `committed`, and `max` in the example are 1, 2, 3, and 4 respectively. When reading raw attribute `UsageSnapshot` from `MBeanServer`, the value is `CompositeData`; the typed proxy reconstructs `MemoryUsage`.

~~~java
Object rawUsage = server.getAttribute(
        name, "UsageSnapshot");

MemoryUsage typedUsage = proxy.getUsageSnapshot();
~~~

The program confirms `rawUsage instanceof CompositeData` and verifies all four values in `typedUsage`. Client code does not have to manually unpack `CompositeData.get("used")` and construct `MemoryUsage` in normal usage.

### 7.4. Why shouldn't arbitrary `Object` be used as a return type?

~~~java
public interface InvalidMXBean {
    Object getUnsupported();
}
~~~

`Object` has no general OpenType mapping ensuring the remote client can understand or reconstruct it. In testing, `JMX.newMXBeanProxy(..., InvalidMXBean.class)` is rejected with `IllegalArgumentException`. Design management contracts with JMX-supported types/DTOs rather than returning arbitrary internal domain objects.

## 8. Dynamic proxy, `InvocationHandler`, and `Object` methods

`JMX.newMXBeanProxy` returns an object of `java.lang.reflect.Proxy` backed by an invocation handler of type `javax.management.MBeanServerInvocationHandler`.

~~~java
MetricsMXBean proxy = JMX.newMXBeanProxy(
        server, name, MetricsMXBean.class);

boolean dynamic = Proxy.isProxyClass(proxy.getClass());

MBeanServerInvocationHandler handler =
        (MBeanServerInvocationHandler)
        Proxy.getInvocationHandler(proxy);
~~~

`dynamic` is `true` in the test. The handler exposes:

~~~java
boolean mx = handler.isMXBean();

MBeanServerConnection connection =
        handler.getMBeanServerConnection();

ObjectName objectName =
        handler.getObjectName();
~~~

All three help confirm the proxy forwards using **MXBean conversion** over the expected server and `ObjectName`. They do **not** replace authorization or health checks: the handler holds only client-side metadata.

### 8.1. `equals`, `hashCode`, and `toString` are not ordinary remote business calls

Per the `MBeanServerInvocationHandler` Javadoc:

- `toString()` typically returns a string describing the proxy.
- `hashCode()` is typically derived from the identity of connection/`ObjectName`/interface.
- `equals(Object)` compares proxy class and invocation handler matching connection, `ObjectName`, and interface class.

If the management interface **explicitly declares** one of these methods, behavior can differ and the call may be forwarded. Thus never confuse:

~~~java
proxy.equals(otherProxy)
~~~

with comparing server-side cache state. In the demo, two proxies created with the same `MBeanServerConnection`, `ObjectName`, and `MetricsMXBean.class` are verified to have `equals==true` and matching `hashCode`.

Never use `proxy.toString()` as a source of business data or security identity; it is a client proxy representation, not a remote server certificate.

### 8.2. Same `ObjectName` across different connections may not be equal

Two proxies pointing to `demo.metrics:type=Service` on two different servers or connectors may not be equal. An `ObjectName` is unique **within one MBean server**, not globally across all JVMs. When caching proxies, tie cache keys and lifecycles to the specific connection and target JVM.

## 9. The `notificationEmitter=true` parameter and `NotificationEmitter`

Four-argument overload:

~~~java
MetricsMXBean proxy = JMX.newMXBeanProxy(
        connection,
        objectName,
        MetricsMXBean.class,
        true);
~~~

When the flag is `true`, the proxy also implements `javax.management.NotificationEmitter`; calls to `addNotificationListener`/`removeNotificationListener` are forwarded over `MBeanServerConnection`.

~~~java
NotificationEmitter emitter =
        (NotificationEmitter) proxy;

NotificationListener listener =
        (notification, handback) -> {
            if ("demo.metrics.reset".equals(notification.getType())) {
                System.out.println("Metrics reset event");
            }
        };

emitter.addNotificationListener(listener, null, null);
try {
    proxy.reset();
} finally {
    emitter.removeNotificationListener(listener);
}
~~~

This is a snippet; it works only if the target actually is a server-exposed `NotificationBroadcaster`/`NotificationEmitter` and subscription is permitted. Calling the four-argument overload with `false` does not add `NotificationEmitter` to the proxy.

### 9.1. Flag `true` does not make the target emit notifications on its own

`notificationEmitter=true` only configures client-side proxy forwarding. The actual MBean must support emitting notifications. In the program:

- Implementation `Metrics` extends `NotificationBroadcasterSupport`.
- `reset()` calls `sendNotification(new Notification(...))`.
- The listener counts **exactly one** notification after one reset.
- The listener is removed in `finally`.
- A subsequent reset no longer triggers the removed listener.

Do not pass `notificationEmitter=true` for every MBean hoping for events. If the server does not support it, listener operations fail with JMX errors.

### 9.2. Listener lifecycle and memory leaks

A listener registered with a remote/local `MBeanServer` can retain references to client objects or keep the connection consuming resources. Always:

1. Register listeners in a controlled manner.
2. Specify `NotificationFilter` and handback where needed.
3. Remove the listener when the subscription ends.
4. When using a remote connector, close the connector when finished.
5. Handle reconnection/re-subscription per policy; never assume subscriptions survive disconnects.

Notification events can arrive asynchronously; never build core business logic requiring exactly-once delivery on JMX notifications alone.

## 10. Failures: a constructed proxy can still fail on invocation

Typical failure points:

| Stage | Risk | Handling |
| --- | --- | --- |
| Creating `ObjectName` | Invalid syntax | Catch `MalformedObjectNameException`, validate config |
| Creating proxy | Non-compliant interface, invalid OpenType mapping | `IllegalArgumentException`, fix contract |
| Checking `isRegistered` | Server lacks MBean, remote I/O failure | Fail fast, bounded retry per policy |
| Getter | Attribute missing or unreadable | Check `MBeanInfo`/server version |
| Setter | Attribute read-only or value rejected | Inspect metadata, validate allowed values |
| Operation | Method/signature mismatch | Align interface and server contract |
| OpenType conversion | Wrong raw type or reconstruction failure | Verify mapping and provider/versions |
| Remote connector | Network loss, timeout, authorization error | Set time limits, controlled reconnect |
| Notification subscribe | Target does not emit / missing permissions | Subscribe only when supported |
| After unregister | `ObjectName` vanished | Refresh discovery / re-register per lifecycle |
| Proxy `equals`/`toString` | Mistaken for server call | Never use as a health check |

`MBeanServerConnection` methods declare checked exceptions such as `IOException`, `InstanceNotFoundException`, `AttributeNotFoundException`, `MBeanException`, `ReflectionException`, and `JMRuntimeException` depending on the operation. Through a typed proxy, checked exceptions **not declared on the interface** can surface via the dynamic proxy as `UndeclaredThrowableException`, alongside other runtime exceptions. Inspect the **cause chain** and classify errors rather than catching `Exception` and silently turning it into "0 metrics".

### 10.1. Unregistered target: failure occurs at invocation time

The demo verifies:

~~~java
ObjectName missing =
        new ObjectName("demo.metrics:type=Missing");

MetricsMXBean lazy = JMX.newMXBeanProxy(
        server, missing, MetricsMXBean.class);

// lazy is created, yet the target does not exist.
lazy.getMode(); // Fails at dispatch time.
~~~

Never assume the proxy constructor verified the remote target or authentication. For readiness/health checks, use `isRegistered` and a side-effect-free getter if defined by the contract; remote JMX still requires timeouts/circuit breakers.

### 10.2. When OpenTypes do not match

If the server changes `getCounts()` from `Map<String,Integer>` to another type, the old client interface still compiles, yet invocations fail at runtime or reconstruction. Manage compatibility by:

- Keeping contracts stable whenever possible.
- Explicitly versioning management interfaces/`ObjectName`s when semantics change.
- Not serializing Java implementation classes over JMX while expecting classpath-free clients to work.
- Checking `MBeanInfo` and `OpenType` in integration tests.
- Rolling out updates and reconnects in a controlled way.

### 10.3. Never blindly retry state-mutating operations

A call to `reset()` or `clear()` might **have executed on the server** even if the client loses the connection before receiving the response. Blind retries can cause duplicate side effects. For sensitive operations, design idempotency, confirmation, or status queries at the application protocol level; never assume the transport knows whether the request ran.

## 11. Complete Example #1: typed proxy, OpenData, notification

### 11.1. Purpose and scope

The program `MxBeanProxyDemo.java` is standalone Java 17+, requiring no Maven, credentials, open ports, or separate JVMs. It:

- Creates a temporary `MBeanServer` **in the current JVM** using `MBeanServerFactory.createMBeanServer`.
- Registers `Metrics` implementing `MetricsMXBean` under a specific `ObjectName`.
- Inspects metadata and verifies the `mxbean=true` descriptor.
- Creates `JMX.newMXBeanProxy(...)` and verifies the JDK Proxy/handler.
- Invokes getters, setters, and operations.
- Verifies raw OpenData (`String[]`, `TabularData`, `CompositeData`) and typed results.
- Verifies `equals/hashCode/toString` for two proxies sharing connection/name/interface.
- Tests a **plain interface without suffix** whose method signature matches an existing attribute.
- Tests an interface returning unmappable `Object`, confirming proxy creation is rejected.
- Creates a `notificationEmitter=true` proxy, adds a listener, calls `reset`, removes the listener, and verifies.
- Proves a proxy can be created for an unregistered `ObjectName`, failing on invocation.
- `finally` unregisters and releases the temporary `MBeanServer`.
- Starts no JMX remote connector and opens no TCP sockets.

All checks ran on JDK24 with `javac --release 17`. Metrics are in-memory dummy values, not real host metrics.

### 11.2. Source `MxBeanProxyDemo.java`

~~~java
import java.lang.management.MemoryUsage;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import javax.management.JMX;
import javax.management.MBeanNotificationInfo;
import javax.management.MBeanServer;
import javax.management.MBeanServerFactory;
import javax.management.MBeanServerInvocationHandler;
import javax.management.Notification;
import javax.management.NotificationBroadcasterSupport;
import javax.management.NotificationEmitter;
import javax.management.NotificationListener;
import javax.management.ObjectName;
import javax.management.openmbean.CompositeData;
import javax.management.openmbean.TabularData;

public final class MxBeanProxyDemo {
    public interface MetricsMXBean {
        String getMode();
        void setMode(String value);
        List<String> getTags();
        Map<String, Integer> getCounts();
        MemoryUsage getUsageSnapshot();
        List<String> reverse(List<String> values);
        int add(int left, int right);
        void reset();
    }

    public interface PlainView {
        String getMode();
    }

    public interface InvalidMXBean {
        Object getUnsupported();
    }

    public static final class Metrics
            extends NotificationBroadcasterSupport
            implements MetricsMXBean {
        private String mode = "idle";
        private int count = 3;
        private long sequence;

        @Override
        public synchronized String getMode() {
            return mode;
        }

        @Override
        public synchronized void setMode(String value) {
            if (!List.of("idle", "active").contains(value)) {
                throw new IllegalArgumentException("Invalid mode");
            }
            mode = value;
        }

        @Override
        public List<String> getTags() {
            return List.of("alpha", "beta");
        }

        @Override
        public synchronized Map<String, Integer> getCounts() {
            Map<String, Integer> counts = new LinkedHashMap<>();
            counts.put("accepted", count);
            counts.put("rejected", 1);
            return counts;
        }

        @Override
        public MemoryUsage getUsageSnapshot() {
            return new MemoryUsage(1L, 2L, 3L, 4L);
        }

        @Override
        public List<String> reverse(List<String> values) {
            List<String> copy = new ArrayList<>(values);
            Collections.reverse(copy);
            return copy;
        }

        @Override
        public int add(int left, int right) {
            return Math.addExact(left, right);
        }

        @Override
        public synchronized void reset() {
            count = 0;
            sendNotification(new Notification(
                    "demo.metrics.reset", this, ++sequence, "reset"));
        }

        @Override
        public MBeanNotificationInfo[] getNotificationInfo() {
            return new MBeanNotificationInfo[] {
                new MBeanNotificationInfo(
                    new String[] {"demo.metrics.reset"},
                    Notification.class.getName(), "Metrics reset")
            };
        }
    }

    static void require(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        MBeanServer server =
                MBeanServerFactory.createMBeanServer("demo");
        ObjectName name =
                new ObjectName("demo.metrics:type=Service,name=Main");

        try {
            require(JMX.isMXBeanInterface(MetricsMXBean.class),
                    "not MXBean interface");
            server.registerMBean(new Metrics(), name);
            Object metadata = server.getMBeanInfo(name)
                    .getDescriptor()
                    .getFieldValue(JMX.MXBEAN_FIELD);
            require(Boolean.parseBoolean(String.valueOf(metadata)),
                    "not registered MXBean");
            System.out.println("Registered MXBean descriptor: true");

            MetricsMXBean proxy = JMX.newMXBeanProxy(
                    server, name, MetricsMXBean.class);
            require(Proxy.isProxyClass(proxy.getClass()),
                    "not Proxy");
            MBeanServerInvocationHandler handler =
                    (MBeanServerInvocationHandler)
                    Proxy.getInvocationHandler(proxy);
            require(handler.isMXBean()
                    && handler.getObjectName().equals(name)
                    && handler.getMBeanServerConnection() == server,
                    "wrong invocation handler");
            System.out.println("Typed dynamic proxy handler: true");

            require("idle".equals(proxy.getMode()), "get");
            proxy.setMode("active");
            require("active".equals(proxy.getMode())
                    && "active".equals(
                            server.getAttribute(name, "Mode")),
                    "set/get");
            System.out.println("Getter and setter forwarded: true");

            require(proxy.add(2, 5) == 7, "operation");
            require(proxy.reverse(List.of("a", "b", "c"))
                    .equals(List.of("c", "b", "a")),
                    "list arguments");
            System.out.println(
                    "Operations and List round-trip: true");

            require(server.getAttribute(name, "Tags") instanceof String[],
                    "List raw open");
            require(proxy.getTags().equals(
                    List.of("alpha", "beta")),
                    "List reconstruct");
            System.out.println(
                    "List raw String[] mapped to List: true");

            require(server.getAttribute(name, "Counts")
                    instanceof TabularData, "Map raw open");
            Map<String, Integer> counts = proxy.getCounts();
            require(counts.get("accepted") == 3
                    && counts.get("rejected") == 1,
                    "Map reconstruct");
            System.out.println(
                    "Map raw TabularData mapped to Map: true");

            require(server.getAttribute(name, "UsageSnapshot")
                    instanceof CompositeData,
                    "usage raw composite");
            MemoryUsage usage = proxy.getUsageSnapshot();
            require(usage.getInit() == 1
                    && usage.getUsed() == 2
                    && usage.getCommitted() == 3
                    && usage.getMax() == 4,
                    "usage reconstruct");
            System.out.println(
                    "MemoryUsage raw CompositeData mapped: true");

            MetricsMXBean equalProxy = JMX.newMXBeanProxy(
                    server, name, MetricsMXBean.class);
            require(proxy.equals(equalProxy)
                    && proxy.hashCode() == equalProxy.hashCode()
                    && !proxy.toString().isBlank(),
                    "identity methods");
            System.out.println(
                    "Proxy equals/hashCode/toString handled: true");

            require(!JMX.isMXBeanInterface(PlainView.class),
                    "Plain should fail auto-detection");
            PlainView plain = JMX.newMXBeanProxy(
                    server, name, PlainView.class);
            require("active".equals(plain.getMode()),
                    "plain compatible view failed");
            System.out.println(
                    "Compatible no-suffix proxy view works: true");

            boolean invalidRejected = false;
            try {
                JMX.newMXBeanProxy(
                        server, name, InvalidMXBean.class);
            } catch (IllegalArgumentException expected) {
                invalidRejected = true;
            }
            require(invalidRejected, "Invalid OpenType accepted");
            System.out.println(
                    "Unmappable MXBean interface rejected: true");

            MetricsMXBean notifying = JMX.newMXBeanProxy(
                    server, name, MetricsMXBean.class, true);
            require(notifying instanceof NotificationEmitter,
                    "not emitter");

            NotificationEmitter emitter =
                    (NotificationEmitter) notifying;
            AtomicInteger received = new AtomicInteger();
            NotificationListener listener = (n, handback) -> {
                if ("demo.metrics.reset".equals(n.getType())) {
                    received.incrementAndGet();
                }
            };
            emitter.addNotificationListener(
                    listener, null, null);
            try {
                notifying.reset();
                require(received.get() == 1,
                        "notification missing");
                require(proxy.getCounts().get("accepted") == 0,
                        "reset not applied");
            } finally {
                emitter.removeNotificationListener(listener);
            }
            notifying.reset();
            require(received.get() == 1,
                    "listener not removed");
            System.out.println(
                    "Notifications received and removed: true");
            System.out.println(
                    "Reset operation changed backing state: true");

            ObjectName missing =
                    new ObjectName("demo.metrics:type=Missing");
            MetricsMXBean lazy = JMX.newMXBeanProxy(
                    server, missing, MetricsMXBean.class);
            require(lazy != null && !server.isRegistered(missing),
                    "proxy construction validated existence");
            System.out.println(
                    "Proxy creation does not require registered target: true");

            boolean failed = false;
            try {
                lazy.getMode();
            } catch (RuntimeException expected) {
                failed = true;
            }
            require(failed,
                    "missing target call unexpectedly succeeded");
            System.out.println(
                    "Missing target fails at method invocation: true");
        } finally {
            if (server.isRegistered(name)) {
                server.unregisterMBean(name);
            }
            MBeanServerFactory.releaseMBeanServer(server);
        }
        System.out.println("Local MBeanServer cleaned: true");
        System.out.println(
                "No remote JMX connector created: true");
    }
}
~~~

### 11.3. Compiling and running

Save as `MxBeanProxyDemo.java`:

~~~sh
javac --release 17 MxBeanProxyDemo.java
java MxBeanProxyDemo
~~~

No dependencies outside the JDK. Since `java.management` is part of the standard module system, no special flags are needed on standard Java 17 setups.

**Exact output verified on JDK24 — 16 lines:**

~~~text
Registered MXBean descriptor: true
Typed dynamic proxy handler: true
Getter and setter forwarded: true
Operations and List round-trip: true
List raw String[] mapped to List: true
Map raw TabularData mapped to Map: true
MemoryUsage raw CompositeData mapped: true
Proxy equals/hashCode/toString handled: true
Compatible no-suffix proxy view works: true
Unmappable MXBean interface rejected: true
Notifications received and removed: true
Reset operation changed backing state: true
Proxy creation does not require registered target: true
Missing target fails at method invocation: true
Local MBeanServer cleaned: true
No remote JMX connector created: true
~~~

### 11.4. Key takeaways from the results

**Proxy is a JDK dynamic proxy:** `Proxy.isProxyClass` and `MBeanServerInvocationHandler.isMXBean` both confirm this. That explains why method calls dispatch through `MBeanServerConnection` rather than calling the backing instance directly on the client side.

**Getters/setters/operations:** `proxy.setMode("active")` updates the real state, which reads back as `active` via `MBeanServer`; `add(2,5)` returns `7`, and `reverse([a,b,c])` returns `[c,b,a]`.

**OpenData mapping:** Raw `MBeanServer` returns `String[]`, `TabularData`, and `CompositeData` for those getters; the proxy reconstructs `List`, `Map`, and `MemoryUsage`.

**Plain interface nuance:** `PlainView` does not qualify for auto-recognition, yet a proxy using it to call `getMode()` still works against the registered MBean; this does not grant permission to export a new MBean and is not advice to alter public contracts.

**Notifications:** The listener receives the reset event once; once removed, the next reset does not increment the counter. In the local test, `NotificationBroadcasterSupport` invokes listeners synchronously; remote transports may differ in timing and delivery.

**Proxy created before target:** The `lazy` object exists, yet `lazy.getMode()` fails; a non-null proxy object does not prove the target is healthy.

**Cleanup:** A private `MBeanServer` is created in the test process, unregistered, and released. No `JMXConnectorServer`, port, or remote connection is opened.

### 11.5. Scope limits of the demo

- Does not benchmark latency or throughput of MXBean proxies.
- Does not call a remote JMX server, nor require credentials or a JMX service URL.
- Does not test JMX notifications over a network, reconnects, or cross-version serialization.
- Does not establish a distributed authorization policy for operations.
- Does not test schema evolution or certificate/TLS handshakes.
- Does not expose real JVM state beyond illustrative data; `MemoryUsage` is built with hardcoded numbers.
- The program uses only a port-less local `MBeanServer`; this **does not mean** every production application with a platform `MBeanServer` is automatically safe when remote management is enabled.

## 12. Example #2: proxy for built-in JVM platform MXBeans

The JDK also supplies JVM management MXBeans such as `RuntimeMXBean`, `MemoryMXBean`, and `ThreadMXBean`. You can use `ManagementFactory` to obtain the platform `MBeanServer` and create typed proxies without writing an implementation yourself.

### 12.1. Objectives

File `PlatformMxBeanProxyDemo.java`:

- Obtain `MBeanServerConnection` from `ManagementFactory.getPlatformMBeanServer()`.
- Create a `RuntimeMXBean` proxy with `ManagementFactory.RUNTIME_MXBEAN_NAME`.
- Read VM name, `startTime`, and `uptime`; avoid printing sensitive data.
- Verify raw `InputArguments` returns `String[]`, while the proxy returns `List<String>`.
- Create a `MemoryMXBean` proxy with `ManagementFactory.MEMORY_MXBEAN_NAME`.
- Verify raw heap memory is `CompositeData`, while the typed proxy returns `MemoryUsage`.
- Verify the `ObjectName` from the platform MXBean matches the name published by `ManagementFactory`.
- Do not open a JMX network connector; read only the local JVM's platform registry.

Never print `RuntimeMXBean.getInputArguments()` directly to public logs: JVM startup arguments can contain file paths, system properties, or sensitive configuration. The example checks only its type.

### 12.2. Source `PlatformMxBeanProxyDemo.java`

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;
import java.lang.management.RuntimeMXBean;
import java.util.List;
import javax.management.JMX;
import javax.management.MBeanServerConnection;
import javax.management.ObjectName;
import javax.management.openmbean.CompositeData;

public final class PlatformMxBeanProxyDemo {
    static void require(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        MBeanServerConnection server =
                ManagementFactory.getPlatformMBeanServer();

        ObjectName runtimeName =
                new ObjectName(ManagementFactory.RUNTIME_MXBEAN_NAME);

        RuntimeMXBean runtime = JMX.newMXBeanProxy(
                server, runtimeName, RuntimeMXBean.class);

        require(server.isRegistered(runtimeName),
                "RuntimeMXBean missing");
        require(!runtime.getVmName().isBlank(),
                "Runtime VM name");
        require(runtime.getStartTime() > 0
                && runtime.getUptime() >= 0,
                "Runtime clocks invalid");
        System.out.println(
                "Platform RuntimeMXBean proxy reads VM data: true");

        Object rawArgs = server.getAttribute(
                runtimeName, "InputArguments");
        require(rawArgs instanceof String[],
                "InputArguments raw OpenType");
        List<String> typedArgs = runtime.getInputArguments();
        require(typedArgs != null,
                "typed List missing");
        System.out.println(
                "RuntimeMXBean String[] to List conversion: true");

        MemoryMXBean memory = JMX.newMXBeanProxy(
                server,
                new ObjectName(
                        ManagementFactory.MEMORY_MXBEAN_NAME),
                MemoryMXBean.class);

        MemoryUsage heap = memory.getHeapMemoryUsage();
        require(heap.getUsed() >= 0,
                "used heap negative");

        Object rawHeap = server.getAttribute(
                new ObjectName(
                        ManagementFactory.MEMORY_MXBEAN_NAME),
                "HeapMemoryUsage");
        require(rawHeap instanceof CompositeData,
                "raw heap OpenType");
        System.out.println(
                "MemoryMXBean CompositeData to MemoryUsage: true");

        require(runtimeName.equals(
                ManagementFactory.getRuntimeMXBean()
                        .getObjectName()),
                "Platform ObjectName mismatch");
        System.out.println(
                "Platform RuntimeMXBean ObjectName matches: true");

        System.out.println(
                "No connector or network access required: true");
    }
}
~~~

### 12.3. Compilation and output

~~~sh
javac --release 17 PlatformMxBeanProxyDemo.java
java PlatformMxBeanProxyDemo
~~~

**Exact stdout verified on JDK24 — 5 lines:**

~~~text
Platform RuntimeMXBean proxy reads VM data: true
RuntimeMXBean String[] to List conversion: true
MemoryMXBean CompositeData to MemoryUsage: true
Platform RuntimeMXBean ObjectName matches: true
No connector or network access required: true
~~~

Because running VM data varies by OS and JVM, the example does not print start time, uptime, heap bytes, or startup arguments as fixed literals. It asserts only stable API properties.

### 12.4. Other specialized platform MXBean APIs

For standard JDK MXBeans, `ManagementFactory` offers dedicated factory methods:

~~~java
RuntimeMXBean runtime =
        ManagementFactory.getRuntimeMXBean();

MemoryMXBean memory =
        ManagementFactory.getMemoryMXBean();
~~~

This obtains platform MXBeans **directly within the same JVM**. When you need a typed proxy over an `MBeanServerConnection` (especially remotely), you can use `ManagementFactory.newPlatformMXBeanProxy(...)` or `getPlatformMXBean(connection, interface)` overloads depending on type and support. `JMX.newMXBeanProxy` is the general solution for MXBean interfaces, not just platform MXBeans.

### 12.5. Local platform `MBeanServer` is not a remote test

`ManagementFactory.getPlatformMBeanServer()` returns the registry in the current JVM. It opens no RMI/TCP connector and configures no TLS. To inspect remote MXBeans of **another JVM**, you need an `MBeanServerConnection` from an authenticated/secured JMX connector; `ObjectName` remains the MBean name on the target server, not a connection URL.

## 13. From local to remote JMX: configuration principles

On the remote client side, you can use an operations-approved connector:

~~~java
JMXServiceURL approvedUrl = /* trusted configuration */;
Map<String, ?> environment = /* secure credentials and TLS options */;

try (JMXConnector connector =
        JMXConnectorFactory.connect(approvedUrl, environment)) {
    MBeanServerConnection connection =
            connector.getMBeanServerConnection();

    ObjectName name =
            new ObjectName("demo.metrics:type=Service,name=Main");

    MetricsMXBean proxy = JMX.newMXBeanProxy(
            connection, name, MetricsMXBean.class);

    String mode = proxy.getMode();
}
~~~

This is an **architectural snippet**, not a standalone runnable file: `approvedUrl`, `environment`, and `MetricsMXBean` must be supplied and controlled by the system. It requires imports `javax.management.remote.JMXServiceURL`, `JMXConnector`, `JMXConnectorFactory`, `javax.management.*`, and `java.util.Map`. This snippet is **not instructions for opening an unsecured JMX port**.

### 13.1. Mandatory rules for remote connectors

- **URL from trusted config**: never accept arbitrary JMX URLs from external requests.
- **Authentication** for administration; manage credentials via a secret manager.
- **TLS** and endpoint identity verification; never disable certificate or hostname validation.
- **Authorization** scoped by `ObjectName`/attribute/operation; never grant destructive operations to read-only viewers.
- Network ACLs/firewalls; never expose a remote JMX port publicly.
- Timeouts, rate limits, and network error handling per connector/provider.
- `try-with-resources` or `finally` to close `JMXConnector`; a typed proxy **does not close** the connector automatically.
- When using notifications, remove listeners and clean up even on failure.
- Never log passwords, raw remote exceptions containing secrets, or entire sensitive MXBean attributes.

### 13.2. Proxy lifecycle is bound to the connection

A proxy is built from `connection`. If the connector closes:

- The Java proxy object may still sit in memory.
- Subsequent method calls fail because the underlying connection is no longer active.
- Do not expect the proxy to reconnect automatically.
- Upon reconnecting, obtain a new connection and typically create a **new proxy** with the same `ObjectName`/interface.

Never cache proxies across different deployments or JVMs simply because the `ObjectName` matches. Tie cache keys to target identity and connection lifecycle.

### 13.3. Do not treat JMX as a public REST API

JMX is built for management and monitoring. A remote connector exposes JVM state readouts and control operations, sometimes with highly sensitive data. To expose metrics to users or third parties, build a dedicated service/exporter with allowlisting and validation rather than granting broad remote JMX access.

## 14. Security: a typed proxy adds no authorization

Attributes that can hold sensitive data include:

- JVM input arguments / system properties.
- Hostnames, file paths, thread names, and stack traces.
- Heap/memory usage and pool names; certain runtime details.
- Internal cache states, feature flags, and connection pools.
- Operations like `reset`, `clear`, or changing logging levels.

Even when invoked through a typed interface, a getter reads real data and an operation can impact production.

**Recommended policy:**

1. Grant **least privilege** to connector/service accounts.
2. Allow only necessary `ObjectName`s/attributes/operations.
3. Separate read-only monitoring accounts from operational accounts permitted to mutate state.
4. Never let arbitrary HTTP requests choose an `ObjectName` and invoke over a privileged JMX connection.
5. Add audit logging for operations with side effects, masking sensitive values.
6. Never forward raw JMX exceptions containing internal details directly to API clients.
7. Enforce server-side input validation in the MXBean implementation, even when clients use typed proxies.
8. For remote access, enforce TLS, identity checks, credentials, and network restrictions.
9. Respect user data privacy when exporting thread names, args, or JVM configuration.
10. Never let an MXBean getter perform heavy computation that creates a DoS vector on the monitoring path.

### 14.1. A clean Java interface can still expose excessive privilege

~~~java
public interface MaintenanceMXBean {
    boolean isHealthy();
    void deleteAllCachedEntries();
}
~~~

This snippet **illustrates the risk**. If the same remote principal is allowed to call both methods, calling `proxy.isHealthy()` from a dashboard **does not stop** that principal from calling `proxy.deleteAllCachedEntries()`. The security boundary must reside in server/connector authorization and management contract design.

### 14.2. Notification content also needs control

A JMX `Notification` carries `message`, `userData`, `source`, `timeStamp`, and `sequenceNumber`. If the server puts secrets into `userData`, authorized subscribers can read them. Keep notification payloads minimal and never use `userData` as a channel for secrets.

## 15. Comparing three easily confused JMX proxy types

| API | When to use | Automatic OpenType conversion? |
| --- | --- | --- |
| `JMX.newMXBeanProxy(conn,name,MXInterface.class)` | Custom MXBean or platform MXBean with matching interface | **Yes**, per MXBean mapping |
| `JMX.newMBeanProxy(conn,name,StandardInterface.class)` | Standard MBean | **No MXBean mapping applied** |
| `ManagementFactory.newPlatformMXBeanProxy(conn,name,PlatformInterface.class)` | Standard JDK platform MXBeans over a connection | **Yes**, per platform MXBean contract |

Never assume `newMBeanProxy` and `newMXBeanProxy` are interchangeable just because a getter returns `String`. The difference shows immediately with `List`, `Map`, custom composite types, or MXBean references.

### 15.1. When NOT to use a proxy?

Use `MBeanServerConnection.getMBeanInfo`/`getAttribute`/`invoke` directly when:

- Building a generic JMX tool with no compile-time interface class.
- Dynamically discovering MBeans via descriptors/`OpenType`.
- Server and client interface versions differ and runtime schema inspection is required.
- Exporting OpenData to JSON/metrics via controlled mapping.
- Querying, aggregating, or inspecting all attributes before invoking.

Proxies fit when the **contract is known and stable**, not as a replacement for all JMX discovery tooling.

## 16. Test matrix for MXBean proxies

| Scenario | Expectation |
| --- | --- |
| Valid interface + registered MXBean | Creates proxy, reads getter |
| Interface missing suffix with compatible mappable methods | Proxy can construct/call in test, does not replace auto-recognition |
| Interface with unmappable `Object` return | `IllegalArgumentException` at proxy creation |
| Valid `ObjectName`, but server unregistered it | Method call fails |
| Proxy created for non-existent `ObjectName` | Construction succeeds, invocation fails |
| Read-only getter | Readable via proxy |
| Writable setter | Updates server state |
| Forbidden/invalid setter value | Propagates error, never fakes success |
| Operation with primitive args | `add(2,5)==7` |
| Operation with `List` args/result | `List<String> ↔ String[]` |
| Getter returning `List<String>` | Raw `String[]`, typed `List` |
| Getter returning `Map<String,Integer>` | Raw `TabularData`, typed `Map` |
| Getter returning `MemoryUsage` | Raw `CompositeData`, typed `MemoryUsage` |
| Proxy handler inspection | `MBeanServerInvocationHandler.isMXBean()==true` |
| Two proxies with same connection/name/interface | Matching `equals/hashCode` |
| `toString()` on proxy | Never used as server health |
| `notificationEmitter=false` | Does not require emitter support |
| `notificationEmitter=true` with broadcaster | Add/remove listener works |
| `notificationEmitter=true` with unsupported target | Subscribe fails per JMX |
| Listener removal | Receives no events after removal |
| Remote JMX connection closed | Proxy calls fail, no auto-reconnect |
| Malformed `ObjectName` | Config error caught |
| Missing attribute/operation | Handle runtime/checked cause chain |
| MXBean type schema change | Compatibility/integration test fails clearly |
| Remote authorization denied | Never falls back to privileged or trust-all |
| Network timeout | Bounded retry/backoff/circuit breaker |
| JMX platform proxy | Runtime/Memory MXBeans work locally |
| Java17 compatibility | `javac --release 17` builds both programs |
| Cleanup | Unregister/release local server, close remote connector |
| Sensitive args | JVM args never printed to logs |
| No remote connector in unit demo | No open ports or network test |

### 16.1. Testing concurrency

If multiple threads call `proxy.setMode` and `getMode` simultaneously:

- The proxy itself provides no transaction or global ordering.
- The MXBean implementation must ensure thread safety for shared state.
- Remote calls have latency and may interleave.
- Do not assert that a getter from **another thread** immediately after a setter will always observe the desired state unless the implementation synchronizes properly.

In the demo, `Metrics.getMode/setMode` are `synchronized` to protect state; `getCounts/reset` are also synchronized. That is a choice of the demo implementation, **not an automatic feature added by `JMX.newMXBeanProxy`**.

### 16.2. Testing remote behavior

In an authorized environment, configure a JMX connector with TLS/auth and test:

- Valid vs. invalid credentials.
- Allowed `ObjectName` vs. disallowed `ObjectName`.
- Read-only vs. privileged operations.
- Disconnect while a getter is running.
- Reconnect and fresh proxy creation.
- Notification subscription removal.
- Unregister/re-register of the same `ObjectName`.
- MXBean interface version mismatch.
- Timeout/slow provider and the resulting client exception types.

Never test by opening a public JMX port or placing real credentials in source code or CI logs.

## 17. Troubleshooting by symptom

### 17.1. `JMX.newMXBeanProxy` constructs, yet `getMode()` fails

Check the connection, `ObjectName`, target registration state, `MBeanInfo` attributes, MXBean descriptor, access permissions, and server-side exceptions. A proxy can exist even when the target does not.

### 17.2. `ClassCastException` or mapping error

Compare Java interface return/argument types against actual `MBeanInfo` OpenTypes. If the server returns raw `CompositeData` while the client expects `String`, the interface contract has drifted. Never cast `CompositeData` directly to a Java domain object without conversion.

### 17.3. `List<String>` surfaces as `String[]`

If calling `getAttribute` directly, that is **correct** raw OpenType mapping. Use `JMX.newMXBeanProxy` if you want to declare and receive `List<String>`.

### 17.4. `Map<K,V>` reads as `TabularData`

Also OpenType mapping. If building a generic tool, read `TabularData` per its schema; for a typed client contract, use an MXBean proxy.

### 17.5. Not receiving notifications

Verify that the MBean actually supports `NotificationEmitter`, check type/filter, ensure the listener is added before the event fires, `notificationEmitter=true`, connector lifetime, and server-side `sendNotification`.

### 17.6. Receiving notifications multiple times

A listener may have been registered repeatedly, or reconnects created new subscriptions without removing old ones. Manage subscription state, idempotent re-registration, and cleanup in `finally`.

### 17.7. Proxy `equals` returns false

Check for identical `MBeanServerConnection` instance, identical `ObjectName`, and identical `interfaceClass`/proxy class. A new connection to the same remote JVM can break equality; never treat `equals` as comparing underlying MBean state.

### 17.8. `RuntimeMXBean` proxy lacks an expected property

Check JDK version, `ObjectName`, platform MXBean interface, server version, and metadata. Never assume every property of a platform management interface is accessible over every connector or security context.

### 17.9. Remote client hangs or JVM fails to exit

If you created a `JMXConnector` or listeners, close/unsubscribe them. The demo uses a temporary local server released in `finally` with no sockets. Remote connectors spawn their own threads and resources.

### 17.10. `UndeclaredThrowableException`

The dynamic proxy can wrap a checked exception from a JMX/remote call because the interface getter does not declare it. Inspect `getUndeclaredThrowable()` or `getCause()`, classify by root cause, and log the failing `ObjectName`/method safely.

## 18. Self-check questions

**1. What kind of object does `JMX.newMXBeanProxy` return?**

It returns a typed Java dynamic proxy, typically created by `java.lang.reflect.Proxy` with an `MBeanServerInvocationHandler`.

**2. Does the proxy directly hold the MXBean implementation?**

No. It holds the connection, `ObjectName`, and interface; calls are forwarded to `MBeanServer`.

**3. Must you create a JMX remote connector to use a proxy?**

No. A local `MBeanServer` is also an `MBeanServerConnection`; both demos run without networking.

**4. Does successful proxy creation prove the `ObjectName` is registered?**

No. You can create a proxy for a non-existent `ObjectName`; the call fails later on invocation.

**5. Why must an exact `ObjectName` be used?**

It identifies the specific instance within an MBean server. The same interface can be exported by multiple objects.

**6. Which JMX API does `proxy.getMode()` map to conceptually?**

Typically reading attribute `"Mode"` via `MBeanServerConnection.getAttribute`.

**7. Does `proxy.setMode(...)` guarantee permission to modify state?**

No. Server/connector authorization and implementation validation decide whether it is permitted.

**8. How does `List<String>` appear in raw JMX?**

`String[]` per MXBean OpenType mapping; the proxy reconstructs `List<String>` for typed clients.

**9. What raw type does `Map<String,Integer>` use?**

`TabularData`; a typed MXBean proxy converts it back to `Map` when mapping is valid.

**10. What is `MemoryUsage` in raw form?**

`CompositeData`; the proxy converts it back to `MemoryUsage`.

**11. Is using `JMX.newMBeanProxy` instead of `newMXBeanProxy` always equivalent?**

No. A Standard MBean proxy does not apply MXBean OpenType conversions in the same way.

**12. When does `notificationEmitter=true` take effect?**

When the target supports JMX notifications and you want the proxy to implement `NotificationEmitter` to add/remove listeners.

**13. Does flag `true` create a notification source?**

No. The server MBean itself must support and emit notifications.

**14. When a listener is no longer needed, what must you do?**

Remove it via `removeNotificationListener`, typically in `finally`, and close the remote connector when done.

**15. Should you cache a created proxy across reconnects?**

No. The proxy is bound to the old connection; create a new proxy with the new connection and re-verify the target.

**16. Does `equals` on two proxies check business data equality?**

No. It compares client-side proxy identity based on connection/`ObjectName`/interface per the JDK handler.

**17. Why can an interface without the `MXBean` suffix still be used to create a proxy?**

`isMXBeanInterface` governs auto-export recognition, whereas the proxy constructor checks the interface and mappings differently. Do not rely on this instead of standard contracts.

**18. What happens if an interface declares `Object getUnsupported()`?**

There is no general mapping for an arbitrary Java `Object`; the demo confirms proxy creation is rejected.

**19. Does a `RuntimeMXBean` proxy require opening a JMX network connector?**

No if using the current JVM's platform `MBeanServer`; a remote JVM requires an appropriate connection.

**20. Should `RuntimeMXBean.getInputArguments()` be logged directly?**

No. Input arguments can contain sensitive configuration or paths. Collect only approved fields.

**21. Can an MXBean proxy be exposed directly as a REST endpoint without extra security checks?**

No. Management operations can mutate state and leak data; authentication/authorization, allowlisting, and privacy controls are mandatory.

**22. If a JMX call drops the network right after `reset`, should it retry immediately?**

Not automatically. The operation may already have executed server-side, so check state/idempotency to avoid duplicate side effects.

**23. Why inspect the `MBeanInfo` descriptor?**

To confirm the instance was actually registered with MXBean semantics; the interface name alone does not verify this.

**24. What does the complete self-test verify?**

Typed method forwarding, OpenType round-trips, notification listener lifecycle, dynamic proxy identity, invalid mapping rejection, missing target behavior, platform MXBeans, and cleanup — **not** remote TLS/auth, since no external connection is opened.

## 19. Practical checklist

- [ ] Management interface is public, OpenType-mappable, and versioned.
- [ ] MBean implementation is registered with the right `ObjectName` and MXBean descriptor.
- [ ] Caller uses the proper `MBeanServerConnection` with least-privilege permissions.
- [ ] Proxy is created with `JMX.newMXBeanProxy(..., Interface.class)`.
- [ ] Remote method calls are wrapped in timeout/error policies.
- [ ] Getters, setters, operations, and OpenType conversions have integration tests.
- [ ] `proxy != null` is never used as a health check.
- [ ] `equals/toString` are never used as server data.
- [ ] Untrusted `ObjectName`/operation names are never passed to high-privilege invocations.
- [ ] `NotificationEmitter` flag is enabled only when the target supports it.
- [ ] Listeners are removed and connectors closed per lifecycle.
- [ ] JVM input arguments, credentials, and raw sensitive exception data are never logged.
- [ ] Operations with side effects are never retried blindly without checking outcomes.
- [ ] Compatibility is tested after JDK/provider or MXBean interface upgrades.
- [ ] Remote JMX is protected with TLS, identity verification, ACLs, auth, and authorization.

**Remember:** `JMX.newMXBeanProxy(connection, objectName, MXBeanInterface.class)` builds a typed **client proxy** forwarding getters/setters/operations to `MBeanServer` and converting data between Java types and JMX Open Types. `List<String>` ↔ `String[]`, `Map` ↔ `TabularData`, and `MemoryUsage` ↔ `CompositeData` are key examples. The `notificationEmitter=true` overload adds listener subscription forwarding without making the target emit events by itself. **Creating a proxy does not verify the target exists or that the caller is authorized**; remote JMX still demands authentication, authorization, TLS, timeouts, and resource cleanup.

### Current official documentation

- [Oracle Java SE 26 — JMX](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/JMX.html): `newMXBeanProxy` overloads, type mapping, `notificationEmitter`, `newMBeanProxy`.
- [Oracle Java SE 26 — MBeanServerInvocationHandler](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MBeanServerInvocationHandler.html): dynamic proxy, forwarding, `equals/hashCode/toString`, MXBean conversions.
- [Oracle Java SE 26 — MXBean annotation and mapping specification](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MXBean.html): MXBean types, OpenData mapping, interface conventions.
- [Oracle Java SE 26 — MBeanServerConnection](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MBeanServerConnection.html): `getAttribute`, `setAttribute`, `invoke`, `isRegistered`, notifications, and exceptions.
- [Oracle Java SE 26 — NotificationEmitter](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/NotificationEmitter.html): notification listener API.
- [Oracle Java SE 26 — NotificationBroadcasterSupport](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/NotificationBroadcasterSupport.html): emitter helper and notification lifecycle.
- [Oracle Java SE 26 — ManagementFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ManagementFactory.html): platform MXBeans and typed proxy access.
- [Oracle Java SE 26 — MemoryUsage](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryUsage.html): composite mapping for JVM memory metrics.
- [Oracle Java SE 26 — OpenType](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/OpenType.html): Java/OpenData representation.
- [Oracle Java SE 26 — JMXConnector](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/remote/JMXConnector.html): remote connection lifecycle/close.
- [Oracle Java SE 17 — JMX](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/javax/management/JMX.html): Java 17 compatibility reference.