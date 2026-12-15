# MXBean: Custom MXBeans and Client-Class-Independent Management Data

## Learning Objectives

In a Java application, an administrative component may need to inspect **processed request counts, queue length, service state, and statistical results** and invoke certain **permitted operations** without running in the same codebase as the service. If the server simply exposes an application-specific Java object, a typical management client will need that exact class on its classpath, the matching package version, and compatible serialization/class-loading conditions. This creates friction when building dashboards, monitoring tools, or connecting across different JVMs.

**MXBean**, part of Java Management Extensions (**JMX**), solves a key part of this problem: the server-side interface can use Java types that have valid mapping rules; when accessed through **`MBeanServer`/`MBeanServerConnection`**, they are converted into standard Java **Open Types**, such as **`String`**, **`String[]`**, **`CompositeData`**, and **`TabularData`**. Therefore, **a dynamic client does not need the server's custom management data classes** to read the metadata and values of an MXBean.

This lesson focuses specifically on **“Custom MXBeans and client-class-independent management data”**, covering the mapping mechanism, how to build a custom MXBean, how to write a **generic JMX client using only JDK classes**, compatibility boundaries, security, and practical testing. After this lesson, you will be able to:

1. Distinguish between a **regular MBean (Standard MBean)** and an **MXBean**; understand why MXBeans reduce client classpath dependencies.
2. Create a **public MXBean interface** using the `MXBean` suffix convention or the **`@javax.management.MXBean`** annotation.
3. Register an implementation via **`MBeanServer.registerMBean`** with a concrete **`ObjectName`**.
4. Understand **getter → attribute**, **setter → writable attribute**, other methods → **operation**, and the attribute naming rule **`getSnapshot` → `Snapshot`**.
5. Return management data using **record/bean DTOs**, **List**, **Map**, **enum**, and supported types; observe conversion to **CompositeData, array, TabularData, and String**.
6. Use **`MBeanServerConnection.getMBeanInfo`** to discover the schema, operations, and OpenType metadata instead of needing to know the server implementation.
7. Write a **generic client** that imports only `javax.management` and `javax.management.openmbean` types, calling `getAttribute`/`invoke` without importing the service's DTOs or interface.
8. Distinguish between the **raw Open Data** read path and the **typed proxy `JMX.newMXBeanProxy`** path: the proxy requires known interface/DTO types, even though the data transferred through the server remains Open Data.
9. Understand the boundaries of **record mapping**, `@ConstructorProperties`/`@ConstructorParameters`, **reconstructible types** requirements, and which types/collections cannot be used arbitrarily.
10. Separate a **stable management data format** from internal object graphs containing references, locks, credentials, connections, or large datasets.
11. Run **two Java 17+ source files**, compiling the client completely independently before the server, proving that `CompositeData`/`TabularData`/`String[]`/enum and operations actually work.
12. Build tests for **MBeanInfo, OpenType metadata, schema evolution, security, concurrency, registration/unregistration, and properly authorized operation invocation**.

**Currency:** The `javax.management`, `javax.management.openmbean`, and `java.lang.management` APIs in the **`java.management` module** remain present in Java 17 and Java 26. Java records have been a standard feature since Java 16. The example has been actually tested on **OpenJDK 24.0.2**, compiled with `javac --release 17`, without using legacy mechanisms to communicate or deserialize server-specific classes.

---

## 1. Why do clients often depend on server management classes?

### 1.1. The problem with application-specific Java objects

Suppose a service creates `QueueSnapshot`:

~~~java
// ILLUSTRATIVE SNIPPET, showing only a service-side DTO.
public final class QueueSnapshot {
    private final long processed;
    private final int waiting;
    // Constructors, getters...
}
~~~

If a management protocol forces the client to deserialize `com.example.QueueSnapshot` directly, the client may need to:

- Have the corresponding class file on the classpath/module path.
- Know the package name, signatures, and constructors/serialization details.
- Satisfy version/compatibility conditions between server and client.
- Handle risks from arbitrary serializable data and nested dependencies.
- Update every dashboard/client whenever the server refactors the DTO.

For flexible observability tools or products supporting multiple server versions, that approach is inconvenient. **An MXBean does not expose custom Java objects in a way that forces the client to receive that exact class**; it uses rules to convert data into **Open Data**.

### 1.2. Two access paths to the same MXBean

~~~text
                         Service JVM
                   Custom QueueView MXBean
             getSnapshot() returns Snapshot record
                │                     │
                ▼                     ▼
        MXBean mapping            Typed Java API
        Snapshot →                 QueueView proxy
        CompositeData                 (if client has
                │                      interface/DTO)
                ▼
              MBeanServer
                │
                ▼
        MBeanServerConnection
                │
      ┌─────────┴───────────────────┐
      │                             │
      ▼                             ▼
Generic client                 Typed client
getAttribute()                 JMX.newMXBeanProxy()
→ CompositeData                → Snapshot record
→ TabularData                   → Map<String,Integer>
→ String[]                      → List<String>
→ String                        → enum
      │                             │
   JDK only                Needs shared interface/DTO
~~~

**“Client-class-independent”** here means **the management client does not need the server's application-specific model classes to read Open Data**. It does not mean the client does not need to know the **ObjectName, attribute names, data types/schema**, or authentication credentials. Semantics such as `processed` representing a request count must still be documented.

### 1.3. Key concepts to remember

| Concept | Role |
| --- | --- |
| **JMX** | Java infrastructure for observing/controlling resources |
| **MBean** | Managed Bean with attributes, operations, and notifications |
| **MXBean** | An MBean constrained and mapped to Open Types |
| **OpenType** | Standard type descriptor enabling clients to interact without custom model classes |
| **CompositeData** | Record-like data consisting of key/value items with a `CompositeType` schema |
| **TabularData** | Table/map-like dataset with a `TabularType` |
| **MBeanServer** | JMX registry and dispatcher for attributes/operations |
| **MBeanServerConnection** | Client interface used to read/write/invoke operations, either local or remote |
| **ObjectName** | Identifier of an MBean within a server |
| **MBeanInfo** | Runtime metadata: attributes, operations, constructors, notifications, and descriptors |
| **JMX.newMXBeanProxy** | Creates a typed proxy when the client has the corresponding MXBean interface |
| **ManagementFactory** | Accesses the JVM's platform MXBeans and platform MBeanServer |

---

## 2. Creating a custom MXBean in modern Java

### 2.1. Two ways to recognize an MXBean interface

**By public interface name ending with the `MXBean` suffix:**

~~~java
// ILLUSTRATIVE SNIPPET
public interface OrdersMXBean {
    int getQueueSize();
    long getProcessedCount();
}
~~~

**Or by annotating a public interface with `@MXBean`:**

~~~java
import javax.management.MXBean;

// ILLUSTRATIVE SNIPPET: the name QueueView has no MXBean suffix but is still an MXBean.
@MXBean
public interface QueueView {
    long getProcessed();
    void markProcessed(int delta);
}
~~~

Both are standard approaches still applicable in Java SE 26. `@MXBean(false)` can also mark an interface as **not** an MXBean even if its name matches the suffix.

In the runnable example, the interface is declared **public** and annotated with **`@MXBean`**, clearly illustrating suffix-independent recognition.

### 2.2. The implementation does not need to match the interface name

~~~java
// ILLUSTRATIVE SNIPPET:
@MXBean
public interface QueueView {
    long getProcessed();
}

public final class QueueService implements QueueView {
    public long getProcessed() {
        return 7L;
    }
}
~~~

An MXBean implementation must implement the interface and satisfy JMX-compliance requirements. You do not need to name the class `Queue` just because the interface is named `QueueView` or `QueueViewMXBean`.

`@MXBean` belongs on the **interface**. Annotating an arbitrary domain class does not turn every public method on that class into a managed operation. Only methods exposed through the management interface form the management API, reducing the surface area.

### 2.3. Getters, setters, and operations

~~~java
// ILLUSTRATIVE SNIPPET
@MXBean
public interface WorkerView {
    long getProcessed();        // attribute "Processed", read-only
    boolean isActive();         // attribute "Active", read-only
    int getLimit();             // attribute "Limit"
    void setLimit(int value);   // writable attribute "Limit"
    void reset();               // JMX operation "reset"
}
~~~

Distinguishing **attributes** and **operations**:

- `getProcessed()` → attribute named `Processed`, Java type `long`.
- `isActive()` → attribute named `Active`, Java type `boolean`.
- `getLimit` and `setLimit` combine into a writable attribute.
- `reset()` → operation, **not a getter attribute**.
- `markProcessed(int delta)` → operation with primitive `int` parameter; the JMX signature requires exact `"int"` when invoked raw.

Operations with side effects require strict authorization policies. Never expose operations that accidentally allow shutting down, dumping secrets, clearing queues, or escalating privileges just for testing convenience.

### 2.4. Registering with a proper `ObjectName`

~~~java
// ILLUSTRATIVE SNIPPET: server and service already created.
ObjectName name = new ObjectName(
        "demo.management:type=Queue,name=primary");

server.registerMBean(service, name);
~~~

An `ObjectName` consists of a **domain** and **key properties**. Establish a stable naming convention and never let arbitrary client input enter an ObjectName unchecked.

- Calling `registerMBean` with an ObjectName already in use may throw **InstanceAlreadyExistsException**.
- A class that does not comply with JMX interface/conventions may throw **NotCompliantMBeanException**.
- Calling `unregisterMBean` when the bean does not exist may throw **InstanceNotFoundException**.
- MBeanServer is a registry, not a database for storing metrics history.
- If an MBean should exist only while a component is active, register/unregister it according to the component lifecycle so no stale endpoints remain.

### 2.5. `ManagementFactory` and an isolated MBeanServer

When an application wants a shared management registry alongside JVM platform beans:

~~~java
// ILLUSTRATIVE SNIPPET:
javax.management.MBeanServer server =
        java.lang.management.ManagementFactory.getPlatformMBeanServer();
~~~

`getPlatformMBeanServer` provides the JVM's shared platform MBeanServer, which contains the JVM platform MXBeans. Custom MXBeans can also be registered there with appropriate ObjectNames.

In the **demo**, the program uses **`MBeanServerFactory.newMBeanServer("example")`** to create an independent MBeanServer without touching the global/platform registry and **without enabling a remote connector**. This provides an isolated test that is easy to clean up and requires no network ports.

---

## 3. Data mapping mechanism via Open Types

**Core concept:** Internally, the implementation can use richer Java types. When called through `MBeanServerConnection`, the MXBean framework converts values into a set of **Open Data types** that clients using only the standard Java management API can understand.

### 3.1. Common mapping table

| Type in MXBean interface | Open type/data when accessed via MBeanServer |
| --- | --- |
| `boolean`, `int`, `long`, ... | Corresponding boxed `Boolean`, `Integer`, `Long` |
| `String` | `String` |
| `ObjectName` | `ObjectName` |
| `int[]`, `long[]` | Corresponding primitive arrays |
| `String[]` | `String[]` |
| `List<String>` | `String[]` |
| `Set<String>` | Array of supported elements |
| `enum State {ACTIVE,...}` | `String` |
| `Map<String,Integer>` | `TabularData` |
| A record with valid components | `CompositeData` |
| JavaBean DTO with valid public getters | `CompositeData` if rules are satisfied |
| An MXBean interface referencing another MXBean | `ObjectName` |

The complete rules are in the **Java SE 26 `javax.management.MXBean` specification**; **not every Java type can be converted automatically**. For arrays/collections/maps, each type parameter/item must also be convertible; maps and sets have additional constraints.

### 3.2. Record → CompositeData

Example server record:

~~~java
public record Snapshot(long processed, int waiting, String state) {}
~~~

When the MXBean interface returns `Snapshot`, a dynamic client calls:

~~~java
// ILLUSTRATIVE SNIPPET: name and connection are already defined.
CompositeData snapshot = (CompositeData)
        connection.getAttribute(name, "Snapshot");

long processed = (Long) snapshot.get("processed");
int waiting = (Integer) snapshot.get("waiting");
String state = (String) snapshot.get("state");
~~~

`CompositeData` contains the **item names** `processed`, `waiting`, `state`; the client does not need to know the Java class `Snapshot`.

**Current Java record mapping:** components are mapped to a CompositeType when all components are convertible; the record is reconstructed via its **canonical constructor**, without requiring `@ConstructorProperties` for use in a typed proxy. A record with no components is not mapped to a CompositeType by MXBean mapping under the current rules.

### 3.3. Why do names differ between an MXBean attribute and a DTO property?

There are two naming layers:

~~~text
MXBean method getSnapshot()    → JMX attribute "Snapshot"
Record component processed()   → CompositeData item "processed"
Record component waiting()     → CompositeData item "waiting"
Record component state()       → CompositeData item "state"
~~~

In the MXBean interface, `getSnapshot()` creates the attribute `Snapshot` with an **uppercase S**. In CompositeData, the record property `processed` has a **lowercase p**. Calling `getAttribute(name,"snapshot")` with the wrong case may cause an `AttributeNotFoundException`.

For a JavaBean DTO, the getter `getProcessed()` also becomes the composite item `processed`; the DTO's property name does not share the same capitalization rule as the interface's JMX attribute name.

### 3.4. Map → TabularData

~~~java
// Server side:
Map<String, Integer> getCounters();
~~~

On the dynamic client side:

~~~java
// ILLUSTRATIVE SNIPPET:
TabularData table = (TabularData)
        connection.getAttribute(name, "Counters");

CompositeData row = table.get(new Object[] {"success"});
Integer value = (Integer) row.get("value");
~~~

`Map<K,V>` is mapped to a `TabularType` with **two columns** `key` and `value`, with **index** `key`. All keys and values must be convertible to Open Types.

`TabularData.get(new Object[]{"success"})` returns the row with key `"success"` or null; do not call `row.get("value")` before checking for null if the input is uncertain.

**A Map generally does not guarantee a business-meaningful iteration order.** If a chart requires sorting or a stable display order, sort on the client rather than assuming TabularData preserves `Map.of` order.

### 3.5. List and Set → arrays

~~~java
// Server side:
List<String> getLabels();
~~~

Via raw MBeanServerConnection:

~~~java
String[] labels = (String[]) connection.getAttribute(name, "Labels");
~~~

MXBean mapping converts `List<String>` into a `String[]` array when crossing into Open Data. Do not cast the raw attribute to `List<String>` when reading via `getAttribute` (unlike with a typed MXBean proxy).

For Set/SortedSet, mapping also produces the corresponding array, subject to reconstructible/comparable/comparator constraints per the spec. Do not use arbitrary collections like `Queue<OpaqueObject>` and expect MXBean to serialize them automatically.

### 3.6. Enum → String

~~~java
public enum State { ACTIVE, PAUSED }

// MXBean interface:
State getState();
~~~

A raw client receives:

~~~java
String state = (String) connection.getAttribute(name, "State");
~~~

An `enum` is mapped to the **constant name String**, not the client-side `State` enum class. When building a typed proxy with the same interface, the framework can convert the String back into the corresponding enum.

**Versioning:** if a constant is renamed or removed, older typed proxies may fail to reconstruct it. Generic clients also need logic to handle new states, such as displaying `UNKNOWN` rather than crashing when receiving an unrecognized value.

### 3.7. Where is OpenType metadata located?

Each MXBean can be inspected via:

~~~java
MBeanInfo info = connection.getMBeanInfo(name);
MBeanAttributeInfo attr = ...; // Find the attribute named "Snapshot".
Object type = attr.getDescriptor().getFieldValue(JMX.OPEN_TYPE_FIELD);
boolean composite = type instanceof CompositeType;
~~~

The descriptor field **`JMX.OPEN_TYPE_FIELD`** corresponds to **`openType`**, describing the OpenType used for the attribute. Fields such as **`originalType`** and **`mxbean`** may also appear in metadata. Rely on MBeanInfo/descriptors and check for null/type rather than guessing the schema from the name alone.

**Metadata does not equal access permission.** An MBean advertising an operation or attribute still requires separate JMX connector security/authorization if remote connections are enabled.

---

## 4. Java 17+ Example: Server has custom DTOs, client only needs Open Data

The example below is split into **two separate source files**, compiled separately to prove the client **does not need to import application classes**. The source files use only the standard JDK and a **local, isolated, non-networked** MBeanServer.

### 4.1. Verification idea

**Server:**
- Declares `@MXBean public interface QueueView` even though its name does not end with `MXBean`.
- Returns a **record `Snapshot`** from `getSnapshot()`.
- Returns `Map<String,Integer>` from `getCounters()`.
- Returns `List<String>` from `getLabels()`.
- Returns enum `State` from `getState()`.
- Provides operation `markProcessed(int delta)` with validation.
- Registers the service under `ObjectName("demo.management:type=Queue,name=primary")`.
- Uses `JMX.newMXBeanProxy` in the same module to demonstrate that typed mapping can reconstruct the record.
- Unregisters the bean in `finally`.

**Generic client:**
- Does not import `QueueView`, `Snapshot`, `QueueService`, `State`, or any service model class.
- Needs only `MBeanServerConnection` and `ObjectName` from the caller.
- Uses `getMBeanInfo` + the `openType` descriptor to inspect the schema.
- Uses `getAttribute` to receive `CompositeData`, `TabularData`, `String[]`, and String/Long.
- Uses `invoke` with the method name and standard signature.
- Is **compiled before** the server source is compiled.

**Intentional scope limits:** This is a local JMX API demonstration; it **does not create an RMI connector, open a port/remote JMX, or allow remote access**. `markProcessed` is a demo operation modifying an in-memory counter and does not touch a real database/queue.

### 4.2. File 1 — `client/GenericMxClient.java`

~~~java
import java.util.Arrays;
import javax.management.Attribute;
import javax.management.MBeanAttributeInfo;
import javax.management.MBeanInfo;
import javax.management.MBeanServerConnection;
import javax.management.ObjectName;
import javax.management.JMX;
import javax.management.openmbean.CompositeData;
import javax.management.openmbean.CompositeType;
import javax.management.openmbean.TabularData;

public final class GenericMxClient {
    // This file compiles with JDK classes only.
    // It does not import or know the server's MXBean interface or DTO.
    private GenericMxClient() {}

    public static void readWithoutApplicationClasses(
            MBeanServerConnection connection, ObjectName name)
            throws Exception {
        MBeanInfo info = connection.getMBeanInfo(name);
        MBeanAttributeInfo snapshotAttribute = Arrays.stream(info.getAttributes())
                .filter(a -> a.getName().equals("Snapshot"))
                .findFirst().orElseThrow();
        Object openType = snapshotAttribute.getDescriptor()
                .getFieldValue(JMX.OPEN_TYPE_FIELD);
        System.out.println("snapshotSchemaIsComposite="
                + (openType instanceof CompositeType));

        CompositeData snapshot = (CompositeData) connection.getAttribute(
                name, "Snapshot");
        System.out.println("snapshot=processed=" + snapshot.get("processed")
                + ",waiting=" + snapshot.get("waiting")
                + ",state=" + snapshot.get("state"));

        TabularData counters = (TabularData) connection.getAttribute(
                name, "Counters");
        System.out.println("counterRows=" + counters.size());
        CompositeData success = counters.get(new Object[] {"success"});
        System.out.println("counterSuccess=" + success.get("value"));

        String[] labels = (String[]) connection.getAttribute(name, "Labels");
        System.out.println("labels=" + Arrays.toString(labels));

        String state = (String) connection.getAttribute(name, "State");
        System.out.println("stateOpenTypeString=" + state);

        boolean operationPresent = Arrays.stream(info.getOperations())
                .anyMatch(a -> a.getName().equals("markProcessed"));
        System.out.println("operationAvailable=" + operationPresent);

        connection.invoke(name, "markProcessed", new Object[] {3},
                new String[] {"int"});
        long after = (Long) connection.getAttribute(name, "Processed");
        System.out.println("processedAfterInvocation=" + after);

        CompositeData afterSnapshot = (CompositeData) connection.getAttribute(
                name, "Snapshot");
        System.out.println("snapshotAfter=" + afterSnapshot.get("processed"));
    }
}
~~~

**Explanation:** The client file **has no compile-time dependency on the server model**. `CompositeData` and `TabularData` come from `javax.management.openmbean`; `MBeanServerConnection`/`MBeanInfo` come from the Java JMX API. The client still knows the **contract names** `Snapshot`, `Counters`, `Labels`, `State`, `Processed` and the operation `markProcessed`: “class-free” does not mean “schema-free”.

`import javax.management.Attribute` in the file is unused; it does not affect the output. In a real project, unused imports should be removed with a formatter/linter per project conventions.

### 4.3. File 2 — `server/MxBeanIndependentDemo.java`

~~~java
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;
import javax.management.JMX;
import javax.management.MBeanServer;
import javax.management.MBeanServerFactory;
import javax.management.MXBean;
import javax.management.ObjectName;

public final class MxBeanIndependentDemo {
    public enum State { ACTIVE, PAUSED }

    public record Snapshot(long processed, int waiting, String state) {}

    // Annotation enables MXBean semantics even without the name suffix.
    @MXBean
    public interface QueueView {
        Snapshot getSnapshot();
        List<String> getLabels();
        Map<String, Integer> getCounters();
        State getState();
        long getProcessed();
        void markProcessed(int delta);
    }

    public static final class QueueService implements QueueView {
        private final AtomicLong processed = new AtomicLong(7);

        @Override
        public Snapshot getSnapshot() {
            return new Snapshot(processed.get(), 2, State.ACTIVE.name());
        }

        @Override
        public List<String> getLabels() {
            return List.of("region=local", "service=queue");
        }

        @Override
        public Map<String, Integer> getCounters() {
            return Map.of("success", (int) processed.get(), "failure", 1);
        }

        @Override
        public State getState() {
            return State.ACTIVE;
        }

        @Override
        public long getProcessed() {
            return processed.get();
        }

        @Override
        public void markProcessed(int delta) {
            if (delta <= 0 || delta > 1000) {
                throw new IllegalArgumentException("delta out of range");
            }
            processed.addAndGet(delta);
        }
    }

    public static void main(String[] args) throws Exception {
        MBeanServer server = MBeanServerFactory.newMBeanServer("example");
        ObjectName name = new ObjectName(
                "demo.management:type=Queue,name=primary");
        QueueService service = new QueueService();
        server.registerMBean(service, name);
        try {
            System.out.println("registered=" + server.isRegistered(name));
            System.out.println("mxbeanInterface=" +
                    JMX.isMXBeanInterface(QueueView.class));
            GenericMxClient.readWithoutApplicationClasses(server, name);
            QueueView typed = JMX.newMXBeanProxy(server, name, QueueView.class);
            System.out.println("typedProxyProcessed="
                    + typed.getSnapshot().processed());
        } finally {
            server.unregisterMBean(name);
        }
        System.out.println("removed=" + !server.isRegistered(name));
    }
}
~~~

**Note:** `QueueService` holds an `AtomicLong` because the same MXBean may be accessed concurrently by multiple management callers. `getSnapshot()` creates a value record at the moment of the call and does not return a reference to an internal mutable queue. The fields `waiting=2` and `State.ACTIVE` are dummy data. The cast `(int)processed.get()` in the demo is safe only because the counter is small; production code must avoid **narrowing overflow** or use `Map<String,Long>`.

### 4.4. Compiling the client first, without server classes

Create the exact directory structure:

~~~text
mxbean-example/
├── client/
│   └── GenericMxClient.java
└── server/
    └── MxBeanIndependentDemo.java
~~~

**Linux/macOS (bash, `:` is the classpath separator):**

~~~bash
mkdir -p client server

# Compile GenericMxClient completely independently, with JDK APIs only.
javac -encoding UTF-8 --release 17 \
      -d client client/GenericMxClient.java

# Only afterwards compile the server, which calls the demo client.
javac -encoding UTF-8 --release 17 \
      -cp client -d server server/MxBeanIndependentDemo.java

java -cp "server:client" MxBeanIndependentDemo
~~~

**Windows PowerShell (`;` is the classpath separator):**

~~~powershell
New-Item -ItemType Directory -Force client,server | Out-Null
javac -encoding UTF-8 --release 17 -d client client/GenericMxClient.java
javac -encoding UTF-8 --release 17 -cp client -d server server/MxBeanIndependentDemo.java
java -cp "server;client" MxBeanIndependentDemo
~~~

In real code, **the generic client should run in a separate process** and obtain `MBeanServerConnection` through a secured JMX connector. The demo puts both files into the same process **solely to demonstrate Open Data mapping without network configuration**. Compiling the client successfully before the server proves the source-code dependency direction: the client does not need domain classes.

### 4.5. Verified exact stdout (13 lines)

~~~text
registered=true
mxbeanInterface=true
snapshotSchemaIsComposite=true
snapshot=processed=7,waiting=2,state=ACTIVE
counterRows=2
counterSuccess=7
labels=[region=local, service=queue]
stateOpenTypeString=ACTIVE
operationAvailable=true
processedAfterInvocation=10
snapshotAfter=10
typedProxyProcessed=10
removed=true
~~~

**Actually tested:** `javac 24.0.2`, each file compiled with `--release 17`, the client compiled successfully **without server classes**, then the program ran and matched the **13 stdout lines** exactly. No remote JMX port opened, no database or external dependencies required.

### 4.6. Explaining the output

- **`registered=true`**: the service was registered under the requested ObjectName.
- **`mxbeanInterface=true`**: the `@MXBean` annotation turns `QueueView` into a management interface even without the suffix.
- **`snapshotSchemaIsComposite=true`**: the `openType` descriptor for the Snapshot attribute is a CompositeType.
- **`snapshot=processed=7,waiting=2,state=ACTIVE`**: the generic client receives `CompositeData` and reads properties without the `Snapshot` class.
- **`counterRows=2`, `counterSuccess=7`**: the server's Map is converted to TabularData with key/value rows.
- **`labels=[region=local, service=queue]`**: the server's List is converted to `String[]` when read with raw `getAttribute`.
- **`stateOpenTypeString=ACTIVE`**: the server's enum is converted to String.
- **`operationAvailable=true`**: `MBeanInfo.getOperations()` advertises `markProcessed`.
- **`processedAfterInvocation=10`**: the JDK-only client invokes the operation with integer argument `3`, changing the counter from 7 to 10.
- **`snapshotAfter=10`**: the subsequent snapshot reflects the new value.
- **`typedProxyProcessed=10`**: when the client has the interface/DTO, `JMX.newMXBeanProxy` can reconstruct the record and provide typed access.
- **`removed=true`**: unregistration succeeded; no MBean is left in the isolated registry.

**Do not interpret `generic client can invoke` as “safe for every caller”.** The demo does not enable a remote connector. Production systems must enforce authorization and restrict operations with side effects.

---

## 5. How is a generic client independent?

### 5.1. Not importing the service model

A dynamic client needs to know:

- Where to obtain `MBeanServerConnection`: local or via an authenticated connector.
- The `ObjectName` of the MXBean or an allowed query pattern.
- Which attributes/operations to discover and read.
- OpenType contracts, item names, and units/semantics.

It **does not need**:

- The `MxBeanIndependentDemo$Snapshot` class to cast to.
- To import `QueueService` or instantiate the server implementation.
- To import `QueueView` if using only `getAttribute`/`invoke`.
- To deserialize an arbitrary Java object graph from the server.

**Note:** Classpath independence only solves data types over the JMX boundary. If the client writes `snapshot.get("processed")`, it still depends on the **semantic schema** having the name `processed`. Renaming fields or changing units can break the client even without changing Java classes.

### 5.2. Safe ObjectName discovery

~~~java
// ILLUSTRATIVE SNIPPET, connection is an existing MBeanServerConnection.
javax.management.ObjectName query =
        new javax.management.ObjectName(
                "demo.management:type=Queue,*");

java.util.Set<javax.management.ObjectName> names =
        connection.queryNames(query, null);
~~~

A management tool can list MBeans matching a pattern. However, the result is not fixed; it depends on registered ObjectNames and connector permissions. Avoid calling `queryNames(null,null)` on large servers unnecessarily, as it can return many MBeans and cause overhead.

### 5.3. Inspecting schema before casting

~~~java
// ILLUSTRATIVE SNIPPET:
MBeanInfo info = connection.getMBeanInfo(name);
for (MBeanAttributeInfo attr : info.getAttributes()) {
    System.out.println(attr.getName() + ":" + attr.getType());
}
~~~

With MXBeans, `getType()` can reflect the Open Data class name; descriptors provide `openType` and `originalType` to inspect the schema. Never blindly cast every attribute to CompositeData: a String remains a String, a List may be an array, and a Map may be TabularData.

A real generic client should **dispatch on the runtime type**:

~~~text
Simple value → String / Long / Integer / Boolean...
Array        → Object array or corresponding primitive array
Composite    → CompositeData.getCompositeType().keySet()
Tabular      → TabularData.getTabularType(), key/index columns
ObjectName   → reference to another MXBean, requires controlled lookup
~~~

When receiving an unexpected field type, the client should report **SCHEMA_MISMATCH** or display safely, rather than silently casting to the wrong type.

### 5.4. `JMX.newMXBeanProxy` is not a class-free client

~~~java
// ILLUSTRATIVE SNIPPET:
QueueView proxy =
        JMX.newMXBeanProxy(connection, name, QueueView.class);
Snapshot snapshot = proxy.getSnapshot();
~~~

This proxy form requires the `QueueView` interface and associated Java types, potentially including `Snapshot`, on the **typed client's** classpath. The MXBean framework converts Open Data back into Java model types according to the mapping rules.

**Comparison:**

| Invocation style | Client needs server-specific classes? | Value received |
| --- | --- | --- |
| Raw `getAttribute(...,"Snapshot")` | **No** | `CompositeData` |
| Raw `getAttribute(...,"Counters")` | **No** | `TabularData` |
| Raw `getAttribute(...,"Labels")` | **No** | `String[]` |
| Raw `getAttribute(...,"State")` | **No** | `String` |
| Raw `invoke(...,"markProcessed",...)` | **No**, but needs signature/schema | Open Data return value |
| `JMX.newMXBeanProxy(...,QueueView.class)` | **Yes, interface and appropriate DTO** | Typed `Snapshot`, Map, List, enum |

Do not use `JMX.newMBeanProxy` instead of `newMXBeanProxy` when typed conversion between Open Data and Java model classes is needed; the two factory methods serve different interface semantics.

### 5.5. Does every Java object become Open Data?

**No.** The MXBean specification enforces strict rules:

- A Java type must have a valid mapping to an OpenType.
- A method **accepting parameters** requires types that can be **reconstructed** from Open Data.
- When a typed proxy converts a **return value** back to a Java type, the return type must also be reconstructible.
- A record must have convertible components and a suitable canonical constructor.
- A JavaBean DTO must have public getters of convertible types and valid instantiation rules if reconstruction is needed.
- `List<E>`, `Set<E>`, and `Map<K,V>` require convertible nested types; some collection contracts require Comparable/comparator compliance.
- Never expose raw `Object`, runtime-specific streams, connections/sockets, arbitrary object graphs, or domain entities with cycles just because the code compiles.
- Generic types that are difficult or non-reconstructible can cause `NotCompliantMBeanException` at registration or conversion errors at invocation time.

**Design the Open Data contract first, then choose the appropriate Java model**, rather than working backwards by exposing entire domain aggregates.

---

## 6. Records and JavaBean DTOs: reconstructibility

### 6.1. Records are well suited for snapshots

~~~java
// ILLUSTRATIVE SNIPPET Java 17+:
public record HealthSnapshot(
        long timestampEpochMillis,
        int activeWorkers,
        String phase) {}
~~~

Advantages:

- Immutable with respect to component values (though avoid nested mutable references).
- Field/component names clearly express the schema.
- MXBean record mapping produces **CompositeData**, and typed proxies can use the **canonical constructor**.
- Records do not need `@ConstructorProperties` like JavaBean DTOs.
- Avoids leaking entities holding internal database/session/connection state to management clients.

**Not all records are convertible**: if any component is an unmappable type, the entire record may fail to map. DTO fields should be minimal and have clear units.

### 6.2. JavaBean DTOs are still supported

~~~java
// ILLUSTRATIVE SNIPPET getter-based DTO:
public final class QueueHealth {
    private final long processed;
    private final String phase;

    @java.beans.ConstructorProperties({"processed", "phase"})
    public QueueHealth(long processed, String phase) {
        this.processed = processed;
        this.phase = phase;
    }

    public long getProcessed() { return processed; }
    public String getPhase() { return phase; }
}
~~~

The framework can map `getProcessed()/getPhase()` to CompositeData items `processed` and `phase`. `@ConstructorProperties` or `@javax.management.ConstructorParameters` is one of the ways to reconstruct the Java object when a typed proxy needs it.

**Note:** Do not pass a DTO class that has only private fields, no public getters, or unsupported getters and expect MXBean to see the schema. Do not treat `Serializable` as a requirement for MXBean model types; Open Data mapping is a separate mechanism.

### 6.3. Why should getters provide a consistent snapshot?

Suppose a service has two counters `processed` and `waiting` that change concurrently. If a client reads two separate attributes, it might observe:

~~~text
T1: Processed=10
T2: service accepts a new job
T3: Waiting=12
~~~

The two numbers come from two different points in time. A single `getSnapshot()` can produce a **coherent point-in-time view** using an appropriate lock or snapshot mechanism.

**However, a record does not automatically create consistency across two separate mutable variables.** `new Snapshot(a.get(), b.get(),...)` can still read them at two different times. When strict invariants are required, use synchronization, an immutable state snapshot, or genuine atomic publication.

The demo has one `AtomicLong` counter and a fixed `waiting=2`, so it does not encounter cross-counter consistency issues.

---

## 7. Versioning: class-free clients still need a stable schema

### 7.1. Decoupling backward compatibility from Java class names

A generic client can read any CompositeData with valid item names, but if the server changes:

~~~text
Before:
  Snapshot.processed = Long (count)
  Snapshot.waiting = Integer (count)

After:
  Snapshot.completed = Long (count)
  Snapshot.waiting = String ("many")
~~~

Old code calling `snapshot.get("processed")` or casting `Integer waiting` will fail. Therefore, **MXBean does not solve schema evolution automatically**.

Establish clear policies:

- Keep attribute names and CompositeData item names stable.
- Do not silently change types or units; e.g., switching milliseconds → seconds breaks logic even if the type stays `long`.
- Avoid deleting or renaming enum constants used by older typed clients.
- When adding fields, configure generic clients to **ignore unknown fields** where appropriate.
- For typed proxy DTOs, test reconstructibility across versions.
- For incompatible changes, intentionally use a **versioned ObjectName/interface** or a migration plan.
- Maintain documentation for attribute tables, units, semantics, nullability, update frequency, and permissions.
- Run integration tests between older clients and newer servers.

### 7.2. Units and timestamps

Management counters should use explicit units:

~~~text
ProcessedCount        → events (long)
QueueDepth            → items (int)
LastUpdateEpochMillis → milliseconds since Unix epoch (long)
DurationNanos         → elapsed nanoseconds (long)
Phase                 → enum/state as String open data
~~~

Avoid returning `java.time.Instant` or arbitrary custom timezone objects without verifying mapping; primitives or records with explicit units are more compatible with generic clients and monitoring collectors.

**Do not treat the server's wall-clock date/time as infallible absolute time**; clocks across JVMs can skew. For measuring durations within the same JVM, `System.nanoTime()` is more suitable than wall-clock epoch time.

### 7.3. `CompositeData` carries a runtime schema

A client can inspect it dynamically:

~~~java
// ILLUSTRATIVE SNIPPET:
CompositeType type = snapshot.getCompositeType();
for (String key : type.keySet()) {
    Object value = snapshot.get(key);
    // Record/display according to policy; do not dump secrets.
}
~~~

This lets the client discover available item names without compiling the DTO. When building fixed dashboards, keep a versioned contract so charts and alerts do not silently change meaning across server versions.

---

## 8. Managing data does not mean managing access control

### 8.1. Expose the bare minimum necessary

MXBean attributes are frequently called by diagnostics/monitoring clients; this is a potentially sensitive management surface. Never expose:

- Raw API keys, passwords, tokens, cookies, or database connection strings.
- Full HTTP headers, session objects, or user identities without a privacy policy.
- Entire queue payloads, PII, or arbitrary transaction IDs.
- Paths, secrets, or SSL private-key material.
- File handles, open sockets, or arbitrary object references.
- An operation like `setAdminRole` or `downloadAllCustomers` simply because it exists as a Java method on the service.

`getSnapshot` should return **aggregated/sanitized counters and state**; never return unvetted domain entities.

### 8.2. Raw MBeanServerConnection can invoke operations

In the demo, the generic client has no knowledge of the service class, yet still executes:

~~~java
connection.invoke(name, "markProcessed",
        new Object[]{3},
        new String[]{"int"});
~~~

This proves that **not needing Java classes does not mean read-only access**. If the connector permits operation invocation, the client can mutate state.

**Production:** separate **read monitoring** privileges from **invoke management operations** privileges. A JMX remote connector must enforce authentication, authorization, and TLS/network restrictions appropriate to the environment. Never expose a public JMX remote port, and never disable auth/SSL for convenience.

### 8.3. The demo does not use remote JMX

The executable code uses:

~~~java
MBeanServer server = MBeanServerFactory.newMBeanServer("example");
~~~

MBeanServer is an internal registry and does not automatically open a TCP port. Enabling remote access via **JMXConnector** requires explicit connector and security configuration, including credential transport, access control, and firewalls. **Do not copy flags that disable authentication/SSL from legacy tutorials into production.**

A generic client uses `MBeanServerConnection` across both remote and local connections with the same read/write API, though transport and error conditions differ: timeouts, authentication, network failures, reconnects, and ObjectName lifecycle.

### 8.4. Role-based permissions by action

| Operation/attribute | Typical audience | Policy |
| --- | --- | --- |
| Read queue depth | Metrics collector, operator | Read-only, rate-limited |
| Read aggregate counts | Dashboard | No PII, low overhead |
| Read status | Health monitoring | Stable schema |
| Change limit | Authorized operator | Audit, bounds validation |
| Pause service | Administrator | Authz, change control |
| Clear queue/retry tasks | Strictly limited administrator | Idempotency/impact guard |
| Expose secrets | Should not exist | Do not expose via MXBean |

Just because an observability system needs raw `getAttribute` does not justify granting `invoke` across the entire MBeanServer.

### 8.5. Operations must validate inputs

`markProcessed(int delta)` in the demo enforces:

~~~java
if (delta <= 0 || delta > 1000) {
    throw new IllegalArgumentException("delta out of range");
}
processed.addAndGet(delta);
~~~

Input `3` is dummy data to show the counter changing 7→10. In production, management operations must validate bounds, identity, policy, and conflict/idempotency, and must never block indefinitely or leak resources.

---

## 9. Performance, concurrency, and observability

### 9.1. `getAttribute` can execute your code

When a monitoring collector calls `getAttribute(name,"Snapshot")`, JMX introspection can invoke the `getSnapshot()` method you wrote. It is **not a free field read**. If the getter performs heavy database queries, network calls, long locks, or iterates over millions of queue items, the collector can degrade service performance.

**Principles:**
- Keep getters lightweight and free of side effects.
- Return cached/aggregated snapshots if computation is expensive.
- Never return unbounded `List`/Map structures; enforce quotas.
- Do not hold hot locks for long durations.
- Limit call frequency/parallelism according to management configuration.
- Include timestamps/quality flags on metrics if cached data can be stale.

### 9.2. Thread safety

An MXBean can be invoked concurrently by multiple threads/callers. Use `AtomicLong` for simple counters as in the demo. For complex state, use immutable state snapshots, well-designed locks, or appropriate event counters.

**Never directly return mutable collections** holding internal state. Java MXBean mapping converts the data, but getters must still capture a valid snapshot in a concurrent environment.

### 9.3. Snapshot consistency

If you need to report `processed`, `failed`, `inFlight`, `queueDepth`, and a timestamp consistently, construct a record updated/read **within the same critical section or immutable publication boundary**. Multiple independent `getAttribute` calls will not guarantee values from the same point in time.

CompositeData grouping fields together **does not itself guarantee atomicity** if the getter reads from multiple unsynchronized mutable objects.

### 9.4. Oversized data structures

A `Map<String, List<Record>>` can convert to nested TabularData/CompositeData, but if it contains hundreds of thousands of entries, it will drive up allocations, CPU/JMX payload size, and timeouts. For management data:

- Use aggregates (counts/histograms) instead of raw payloads.
- Enforce explicit limits/maxRows.
- Use String codes rather than complex hard-to-convert objects.
- Use pagination via an appropriate API; MXBean may not be suitable for large data dumps.
- Avoid long-running operations on management threads.

### 9.5. `MBeanInfo` and versioned schema caching

Clients may cache metadata to reduce lookups, but must refresh it when an MBean is unregistered/re-registered or when the schema changes. An ObjectName can be reused by a newer version of a bean; **the same ObjectName does not imply an identical schema**.

---

## 10. Common mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Writing a Standard MBean returning arbitrary DTOs and expecting class-free clients | Standard MBean does not enforce MXBean open mapping | Use an MXBean interface |
| Putting `@MXBean` on a class instead of a public interface | Does not create the expected interface contract | Annotate the public interface |
| Making the interface non-public / wrong convention | JMX may not recognize it as an MXBean | Public interface or `@MXBean` |
| Using arbitrary `Object`/domain aggregates | No reliable conversion/reconstructibility | Use DTO/OpenType-compatible types |
| Returning a DTO with non-convertible getters | Mapping fails | Keep fields simple |
| Renaming items without versioning | Older generic clients fail | Stable schema / compat tests |
| Changing enum constants without migration | Older typed proxies/clients fail to recognize them | Versioned / state fallback |
| Forcing clients to import `Snapshot` to read data | Loses generic interoperability benefits | `MBeanServerConnection` + `CompositeData` |
| Casting `getAttribute("Snapshot")` to `Snapshot` | Runtime returns `CompositeData` | Cast to `CompositeData` |
| Casting a List getter to `List` | Raw MXBean mapping returns an array | Cast to `String[]`/appropriate array |
| Casting a Map getter to `Map` | Raw MXBean mapping returns `TabularData` | Cast to `TabularData` |
| Casting an enum getter to the enum type | Raw mapping returns `String` | Cast to `String` |
| Confusing `Snapshot` with `snapshot` | Attribute names are case-sensitive | Inspect `MBeanInfo` |
| Wrong method signature in `invoke` | `ReflectionException`/operation lookup failure | Use `"int"` for `int` |
| Assuming `MBeanInfo` metadata grants access | Connector policy can still deny | Explicit authn/authz |
| Registering duplicate ObjectName | `InstanceAlreadyExistsException` | Proper naming/lifecycle |
| Not unregistering MXBean | Stale registry/leak | Cleanup |
| Getter returning a mutable internal list | Races/exposed state | Immutable/defensive snapshots |
| Using multiple getters for an atomic snapshot | Data from different points in time | Synchronized composite snapshot |
| Getter running heavy database queries | Impacts service latency | Cached metrics/limits |
| Exposing remote JMX without auth/TLS | Severe security risk | Secure JMX |
| Allowing generic clients to invoke dangerous operations | Missing authorization | Least privilege |
| Logging secrets via JMX attrs | Internal data leakage | Redaction/minimal exposure |
| Not testing client-server version mismatch | Breaks schema | Compatibility matrix |
| Interpreting “class-free” as “schema-free” | Clients still need item names/units | Document OpenData contract |

### 10.1. `NotCompliantMBeanException` at registration

Common causes:

- No valid public management interface.
- Interface is not recognized as an MXBean or Standard MBean.
- A type in the interface is not convertible.
- Method parameters are not reconstructible.
- Clashing getter/setter names or invalid generic/type mapping.
- Implementation does not implement the interface properly.

Resolution: verify `@MXBean`/suffix, public visibility, signatures, type mapping, and `MBeanServer.registerMBean` in unit tests before deploying. Never catch and ignore it while assuming the MXBean is running.

### 10.2. `AttributeNotFoundException`

Can be caused by:

~~~java
// Wrong: lowercase "snapshot".
connection.getAttribute(name, "snapshot");

// Correct for getSnapshot().
connection.getAttribute(name, "Snapshot");
~~~

Avoid hardcoding camelCase guesses; inspect `getMBeanInfo` and the versioned contract.

### 10.3. `ClassCastException` in a generic client

If a client casts `getAttribute("Counters")` to `Map` when Open Data is `TabularData`, it will fail. Same for casting `Snapshot` to the server record or `Labels` to `List`. Follow the MXBean mapping table and metadata.

### 10.4. `ReflectionException` or `MBeanException` on `invoke`

Raw `invoke` takes a method name, arguments, and signature; mistyping `"int"` as `"java.lang.Integer"` can fail operation lookup. If the implementation throws an exception, JMX wraps it according to the API. Clients must distinguish invalid requests, permission denials, and internal errors; never dump secrets/stack traces into public logs.

---

## 11. Testing without server domain classes on the client

### 11.1. Unit testing server mapping

- Register the MBean under a test ObjectName.
- Use `getMBeanInfo` to inspect attributes/operations.
- Verify the `openType` descriptor for `Snapshot` is `CompositeType`.
- `getAttribute("Snapshot")` returns `CompositeData` with correct `processed/waiting/state`.
- `getAttribute("Counters")` returns `TabularData` with proper key/value rows.
- `getAttribute("Labels")` returns `String[]`.
- `getAttribute("State")` returns `String`.
- Raw `invoke(..., "markProcessed", int)` updates state.
- A typed proxy with the same interface can reconstruct the record.
- Unregister after the test with no leaked ObjectName.

### 11.2. Unit testing the independent client

**Compile `GenericMxClient` before the server**, as shown in the example. A CI job can keep `GenericMxClient` as a separate artifact, built solely against the JDK/management API **without the server JAR**. This test guarantees the client has no compile-time DTO imports.

At runtime, use `MBeanServerConnection`/a fake fixture or a test JMX service. Assertions focus on **Open Data** rather than the service's Java record type.

### 11.3. Network-independent negative tests

| Test | Input | Expected |
| --- | --- | --- |
| Wrong attribute name | `"snapshot"` instead of `"Snapshot"` | `AttributeNotFoundException` |
| Unregistered bean | Non-existent ObjectName | `InstanceNotFoundException` |
| Wrong invoke signature | `"java.lang.Integer"` instead of `"int"` | Operation lookup failure |
| Wrong `getAttribute` cast | Cast `CompositeData` to `Snapshot` | `ClassCastException` |
| Server DTO with unsupported component | Registration/conversion failure | Rejected as a valid MXBean |
| Duplicate ObjectName | Register second bean with same name | `InstanceAlreadyExistsException` |
| Read after unregister | Query ObjectName again | `InstanceNotFoundException` |
| Invalid delta | `markProcessed(0)` | Implementation rejects; JMX exception wrapping |
| Missing OpenType descriptor | Client observes incompatible metadata | Schema validation failure |
| New CompositeData item | Server adds property | Generic client tolerates if appropriate |
| Removed/renamed item | Older client reads missing name | Schema mismatch |
| Changed enum state | Server introduces new constant | Generic client handles unknown value |
| Concurrent invokes | Multiple threads update counter | Accurate counter/thread safety |
| Getter throws | Service unavailable | Error response, collector does not crash |
| Oversized payload | Map/record with many items | Quota/time limits enforced |
| Remote connector refused | Unauthenticated | Rejected, no insecure fallback |

Some of these tests are **expansion plans**, not described as already executed in the 13-line demo.

### 11.4. Cross-JDK integration tests

Use Java 17 and the current production runtime to run mapping tests. If supporting Java 17 clients connecting to Java 26 servers or vice versa, test **cross-version communication over a securely configured JMX connector** in a test environment.

Test:

- Open Type name/type/CompositeData keys.
- Record reconstruction when using a typed proxy.
- Getter nullability.
- List/Map conversions and generic types.
- Enum state name changes.
- MBeanInfo descriptor fields.
- Remote errors, timeout/reconnect/authn/authz.
- Unregister/re-register ObjectName.
- Backwards-compatible schema additions.

### 11.5. Avoid brittle `MBeanInfo.toString()` assertions

Metadata descriptions, ordering, or descriptors can vary across implementations/JDKs. Tests should **assert contract-critical fields** (attribute name/type, OpenType descriptor, operation signatures) rather than comparing entire string dumps unnecessarily.

### 11.6. Performance and security testing

- Getters stay within maximum latency bounds without impacting the service.
- Map/list sizes obey quotas.
- High-frequency polling does not cause excessive GC pressure.
- Unauthorized principals cannot invoke write operations.
- Schema does not leak credentials/PII.
- JMX remote connector is reachable only from authorized networks/principals.
- Server startup/shutdown/unregister leaves no stale MBeans.

---

## 12. Upgrading the example for real applications

### 12.1. Using the platform MBeanServer

If you want JConsole/JMC/management clients to see a custom MXBean in the same JVM:

~~~java
// ILLUSTRATIVE SNIPPET:
MBeanServer server = ManagementFactory.getPlatformMBeanServer();
ObjectName name = new ObjectName(
        "com.example.service:type=QueueMetrics,name=primary");
server.registerMBean(queueMetricsService, name);
~~~

This snippet is not an independent runnable file because `queueMetricsService` requires an application-provided implementation. Remember: **MBeanServer holds the beans you register**; granting remote access remains a separate security step.

### 12.2. Versioning DTOs and MXBean interfaces

If you have typed clients, create a **management API module** containing versioned interfaces/DTO records and run compatibility tests. For generic clients, publish the Open Data contract detailing `ObjectName`, attribute names, CompositeData item names, types, units, and permissions.

Do not force generic clients to pull in the entire business JAR just to decode statistics.

### 12.3. JPMS considerations

In modular applications, both server and client require the **`java.management`** module:

~~~java
// ILLUSTRATIVE SNIPPET for module-info.java when using JMX APIs:
module com.example.management {
    requires java.management;
}
~~~

`ManagementFactory` is also in `java.management`, so no extra module is needed for it. For Java records/DTOs accessed via reflection/JMX, check **visibility/exports** for public management interfaces/DTOs on the module path under JPMS; do not assume every private package can be exposed to JMX automatically.

The demo runs on the **classpath unnamed module**, so no `module-info.java` is required; compiling under Java 17 still proves client independence.

### 12.4. Notifications and event streams

JMX supports **notifications** when an implementation uses `NotificationBroadcaster`/`NotificationEmitter`; this can be useful for state changes. However, notifications are not equivalent to a durable event queue and do not guarantee every client receives all events across network failures without dedicated mechanisms.

For continuous metrics streams, a standard monitoring exporter/pull endpoint is sometimes more appropriate than having every client heavily poll MXBeans. Choose the tool that fits operational requirements.

### 12.5. When NOT to use MXBeans

- Transferring bulk domain records or raw user data.
- Serving REST/public APIs to external clients without JMX tooling.
- Pushing large async jobs or streaming messages.
- Holding secrets or unauthenticated remote management operations.
- Requiring complex schema/version negotiation better served by a dedicated protocol.
- Proliferating excessive attributes/maps or uncontrolled dynamic ObjectNames.

MXBeans are particularly well suited for **JVM/component state, counters, configuration readouts, and a few controlled administrative operations**.

---

## 13. Practice exercises

1. Run the two files in the exact compile order (client before server); explain why `GenericMxClient` does not import any service class.
2. Rename `QueueView` to `QueueViewMXBean` and remove `@MXBean`; verify interface detection.
3. Rename the `waiting` field in `Snapshot` to `pending` and observe what happens in the old generic client.
4. Add `timestampEpochMillis` to `Snapshot`; update the mapping/documentation and tests.
5. Add a `getWorkerNames()` attribute returning `List<String>`; verify raw `getAttribute` returns `String[]`.
6. Add `Map<String,Long> stats` and read it through `TabularData`.
7. Add `DRAINING` to the `State` enum; verify the generic client reads a String and the typed client receives the new enum constant.
8. Write a generic inspector iterating over `MBeanInfo.getAttributes` and printing OpenType metadata without importing domain DTOs.
9. Write a generic `CompositeData` renderer that iterates over keys and sanitizes values.
10. Write a renderer for `TabularData` extracting key/value without assuming row iteration order.
11. Try `JMX.newMXBeanProxy` with the interface available on the client and compare with raw `getAttribute`.
12. Try `JMX.newMBeanProxy` on the same complex MXBean data; explain why it does not suit typed OpenData mapping.
13. Change `markProcessed(int)` to `markProcessed(long)` and observe that raw `invoke` requires the `"long"` signature.
14. Test invalid `delta=0` and inspect the exception contract/side effects.
15. Register two MBeans with the same ObjectName and catch `InstanceAlreadyExistsException`.
16. Unregister and call `getAttribute` again; verify `InstanceNotFoundException`.
17. Return a JavaBean DTO with `@ConstructorProperties` instead of a record and verify the typed proxy.
18. Create a DTO record containing an unsupported type and confirm registration/conversion failure.
19. Use a snapshot with two separate mutable counters, write a race test, and add atomic publication.
20. Add `staleSnapshotTimestamp` and define a sampling period.
21. Add rate limiting for reads/invocations at the management boundary.
22. Design separate `READ` vs `INVOKE` permissions for a JMX remote connector.
23. Build a DTO model containing zero credentials/PII; test redaction.
24. Use `ManagementFactory.getPlatformMBeanServer()` in an isolated test process, registering and unregistering a custom MXBean.
25. Run on Java 17 and 26, comparing the Open Types of record/list/map/enum.
26. Write an integration test with a JDK-only client running in a separate JVM over an **authenticated** connector.
27. Design schema contract versioning and test an older client when the server adds a new field.
28. Test `queryNames` with a scoped pattern and ensure unauthorized beans are not exposed.
29. Enforce quotas so Maps never return millions of entries.
30. Compare MXBean with a metrics exporter; identify when simple counters suffice versus when a dedicated API is needed.

---

## 14. Production checklist for custom MXBeans

- [ ] Public interface follows MXBean naming convention or uses `@MXBean`.
- [ ] Interface exposes **only** necessary management attributes/operations.
- [ ] Every parameter and return type follows MXBean OpenType mapping rules.
- [ ] DTO record/bean fields have clear names, units, nullability, and types.
- [ ] Dynamic raw clients can read data via `CompositeData`/`TabularData`/arrays.
- [ ] Generic clients are not forced to import server domain classes.
- [ ] `JMX.newMXBeanProxy` typed clients are not confused with class-free generic clients.
- [ ] `MBeanInfo` and OpenType descriptors are read to validate the schema.
- [ ] Silent changes to field names/types/units are avoided; a schema evolution plan exists.
- [ ] No arbitrary domain objects, sockets, locks, threads, or secrets are exposed.
- [ ] Getters are lightweight, size-bounded, and do not perform uncontrolled blocking/network calls.
- [ ] Snapshot data is consistent per documented concurrency guarantees.
- [ ] `AtomicLong`/immutable snapshots or proper synchronization are used where needed.
- [ ] Operations enforce bounds validation, authorization, and auditing.
- [ ] ObjectNames are stable and never duplicated in the same MBeanServer.
- [ ] Registered at startup, unregistered at component shutdown.
- [ ] Generic clients handle `AttributeNotFound`/`InstanceNotFound`/schema mismatch.
- [ ] Raw `invoke` uses exact Java/JMX method signatures.
- [ ] TLS/auth is never disabled on remote management connectors.
- [ ] Network access, credentials, and READ vs INVOKE permissions are segregated.
- [ ] MBean attributes containing sensitive data are never dumped to public logs.
- [ ] Tests cover record→CompositeData, Map→TabularData, List→array, enum→String.
- [ ] Test confirms client compiles without depending on service-specific DTOs/JARs.
- [ ] Test covers typed proxy record reconstruction (if typed clients are used).
- [ ] Tests cover concurrent polling and operation invocation.
- [ ] Compatibility tests exist across supported JDK/client/server versions.
- [ ] An MBean is not used to replace REST/databases/event streams when the use case does not fit.

## Conclusion

**Custom MXBeans** allow a service to define a convenient management API using Java interfaces/DTOs while exchanging **standard Open Data** across `MBeanServerConnection`. A generic client **does not need the server's `Snapshot`, `QueueService`, or `QueueView` classes** to read data, because records map to `CompositeData`, Maps to `TabularData`, Lists to arrays, and enums to Strings. `JMX.newMXBeanProxy` still plays a role when a client wants a **typed API**, in which case the client needs the corresponding management interface and model types.

Sound design means a **small management contract, stable Open Types, explicit schemas/units, and safe data snapshots**, paired with authentication/authorization for operations, thread safety, quotas, and a clean register/unregister lifecycle. **“Class-free” does not mean “schema-free” or “safe by default when remote JMX is enabled”.**

The Java 17+ example proved this through **two independent compilations and 13 verified lines of stdout**, using dummy data, a local MBeanServer, no remote connector, and leaving no MBean in the registry afterward.

**Current official documentation:**

- [MXBean specification — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MXBean.html)
- [MXBean specification — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/javax/management/MXBean.html)
- [JMX.newMXBeanProxy — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/JMX.html)
- [MBeanServer — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MBeanServer.html)
- [MBeanServerConnection — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MBeanServerConnection.html)
- [MBeanInfo — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MBeanInfo.html)
- [ObjectName — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/ObjectName.html)
- [CompositeData — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/CompositeData.html)
- [TabularData — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/TabularData.html)
- [OpenType — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/OpenType.html)
- [ManagementFactory — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ManagementFactory.html)
- [Java Management Extensions Guide — Java SE 26](https://docs.oracle.com/en/java/javase/26/jmx/java-management-extensions-guide.pdf)