# Registering with MBeanServer and Naming ObjectName

## 1. Problem: how does JMX see an application's MXBean?

An **MXBean** is a form of *Managed Bean* in **Java Management Extensions (JMX)**. It allows an application to expose **management attributes**, **management operations**, and, when designed, **notifications** through a well-defined interface. JMX tools and monitoring components communicate with MBeans through **`MBeanServer`** and identify each MBean by an **`ObjectName`**.

`javax.management.MXBean`, `JMX.newMXBeanProxy`, `StandardMBean` in MXBean mode, and related capabilities have existed since **Java 6**; these APIs **continue to be maintained in Java SE 26**. The hands-on section uses Java 17+ while explaining **only JMX mechanisms still applicable today**, without using Java 6 as an excuse to recommend outdated management or remote networking practices.

Key point: **instantiating a Java object that implements an MXBean interface does not make it appear in JMX**. You must call:

~~~java
MBeanServer mbs = ManagementFactory.getPlatformMBeanServer();
ObjectName name = new ObjectName(
        "com.example.app:type=Worker,name=payments");
mbs.registerMBean(new Worker(), name);
~~~

This is an **excerpt**; it compiles only once a compliant `Worker` class is defined and the corresponding classes are imported. After successful registration, the object can be queried via `MBeanServer` or supported JMX tools. Without a valid/authorized connector, registration **does not automatically open an HTTP endpoint or public network port**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **MXBean interface, implementation object, MBeanServer, and ObjectName**.
2. Choose `ManagementFactory.getPlatformMBeanServer()` for a running process, and `MBeanServerFactory.newMBeanServer(...)` when an isolated server is needed in tests.
3. Understand `SomethingMXBean` or `@MXBean` interfaces, and why public interfaces and compliant signatures matter.
4. Design an `ObjectName` with **domain** and **key properties** following a clear namespace/identity convention.
5. Use `ObjectName.quote(String)` for **dynamic values**, preventing characters like `,`, `=`, `:`, `*`, and `?` from breaking the name or creating unintended patterns.
6. Distinguish an **exact `ObjectName` used for registration** from an **`ObjectName` pattern used for queries**.
7. Call `registerMBean`, obtain `ObjectInstance`, and verify `isRegistered`/`getAttribute`/`invoke`/`getMBeanInfo`.
8. Access MXBeans via `JMX.newMXBeanProxy` and understand `open type` conversion, such as `Map<String,String>` to `TabularData`.
9. Handle `InstanceAlreadyExistsException`, `NotCompliantMBeanException`, and clean up with `unregisterMBean` respecting ownership.
10. Understand security: **`ObjectName` is not an authorization boundary**; operations exposed over an enabled JMX connector can be sensitive.
11. Test two compiled, runnable Java 17+ programs with verifiable stdout.

~~~text
      Java Application
            |
            +--> public MXBean interface  (management contract)
            |       getState(), getCount(), reset()...
            |
            +--> implementation object  (actual state)
            |       Worker implements WorkerMetrics
            |
            +--> MBeanServer
                    |
                    +-- exact ObjectName:
                    |     com.example.app:type=Worker,name=payments
                    |
                    +-- registerMBean(object, objectName)
                    |
                    +-- isRegistered / getAttribute / invoke
                    |
                    +-- JMX.newMXBeanProxy(...)
                    |
                    +-- queryNames(pattern, null)
                    |
                    +-- unregisterMBean(objectName)
                                  |
                         Optional authorized JMX tools
~~~

## 2. Four components that must not be confused

| Component | Role | Example |
| --- | --- | --- |
| **MXBean interface** | Defines the managed state and behavior | `WorkerMetrics` annotated `@MXBean` |
| **Implementation** | Java object providing real values and thread-safe logic | `new Worker()` |
| **MBeanServer** | Registry + management gateway in the JVM | `ManagementFactory.getPlatformMBeanServer()` |
| **ObjectName** | Identifier of an MBean inside an `MBeanServer` | `com.example.app:type=Worker,name=payments` |
| **MXBean proxy** | Client-side Java interface view | `JMX.newMXBeanProxy(server, name, WorkerMetrics.class)` |
| **Open types** | Data conversion format compatible with JMX clients | `CompositeData`, `TabularData` |
| **MBeanServerConnection** | Common interface for local or remote access | `MBeanServer` extends `MBeanServerConnection` |

An `MBeanServer` can hold multiple MXBeans sharing the same interface with different `ObjectName`s. Conversely, a concrete `ObjectName` identifies **one registered MBean at a time within the same server**. Never assume the same `ObjectName` across two JVMs or two different `MBeanServer`s refers to the same object; its namespace is **per `MBeanServer`**.

### 2.1. Registration differs from network publication

`registerMBean(...)` places an MBean into an in-JVM registry. It **does not automatically** configure a public JMX remote connector, TLS, or authentication. If a connector/adaptor is attached to the `MBeanServer`, published attributes/operations become accessible to clients authorized by that connector. Therefore, access control **must be designed when creating the management interface**, not postponed until a remote port is opened.

### 2.2. How does an MXBean differ from a Standard MBean?

A **Standard MBean** typically follows `SomethingMBean` naming and exposes Java types per MBean rules. An **MXBean** focuses on converting supported Java types into **JMX open types**, enabling clients on different JVMs or versions to read data without needing custom model classes.

For example, `Map<String,String>` is converted by MXBean into a form of **`TabularData`** when read via `MBeanServer.getAttribute`; when accessed via a typed `JMX.newMXBeanProxy`, the Java client receives `Map<String,String>` back per the contract. The second test program verifies this exact behavior.

### 2.3. Modern Java API module

The JMX APIs reside in **module `java.management`**:

~~~java
module com.example.monitoring {
    requires java.management;
}
~~~

This is an **illustrative `module-info.java` declaration**, not a runnable program. When using the classpath on JDK 17+, the `java.management` module is resolved by default; both standalone programs in this lesson compile with `javac --release 17` and require no third-party libraries.

## 3. Recognizing an MXBean interface: convention and `@MXBean`

JMX recognizes an interface as an MXBean when:

- It is a **public interface** whose name ends with `MXBean`, such as `QueueMetricsMXBean`, and does not carry `@MXBean(false)`; **or**
- The interface is annotated with **`@MXBean` / `@MXBean(true)`**, allowing names outside the convention, such as `WorkerMetrics`.

~~~java
import javax.management.MXBean;

@MXBean
public interface WorkerMetrics {
    String getState();
    long getProcessedCount();
    void recordProcessed(long count);
}
~~~

This is an **excerpt** of a management interface, not a standalone file with `main`. `@MXBean` goes on the **interface**—do not simply annotate an implementation class and expect every public method to become a management operation.

### 3.1. Naming convention

~~~java
public interface QueueStatsMXBean {
    long getWaitingJobs();
    void clearCompletedJobs();
}
~~~

A public interface with the `MXBean` suffix is recognized by JMX without an annotation, provided its signatures follow the rules. However, if you want an ordinary interface name or a class implementing multiple interfaces, use `@MXBean` and/or `StandardMBean(..., true)` to keep the selection explicit.

### 3.2. Attribute and operation mapping

According to JMX rules:

| Java interface method | JMX exposure |
| --- | --- |
| `long getProcessedCount()` | Readable attribute `ProcessedCount` |
| `String getState()` | Readable attribute `State` |
| `boolean isHealthy()` | Boolean attribute `Healthy` |
| `void setLimit(int value)` | Writable attribute `Limit` if paired with a matching getter or per accessor rules |
| `void reset()` | Operation `reset` |
| `void recordProcessed(long n)` | Operation `recordProcessed` with argument `long` |

Example:

~~~java
Object state = server.getAttribute(name, "State");
Object count = server.getAttribute(name, "ProcessedCount");
server.invoke(name, "recordProcessed", new Object[] {2L},
        new String[] {"long"});
~~~

**Excerpt:** the attribute name derived from a getter **excludes the `get` prefix**. `invoke` requires the exact Java type signature: `"long"` for the primitive, not `"java.lang.Long"`. Using `JMX.newMXBeanProxy` is easier to maintain than writing raw string names for every attribute and operation when the client has the management interface.

### 3.3. Method return/parameter types must be MXBean-compliant

Java types are converted by MXBean into JMX open types per the official rules: primitives/boxed types, `String`, certain collections/maps, enums, and bean-like composite classes that satisfy mapping/reconstruction rules. Do not return arbitrary/cyclic object graphs, JDBC `Connection`s, `Thread`s, or unconvertible private business domain types expecting automatic serialization.

**Never expose secrets** such as access tokens, passwords, keystore contents, raw heap dumps, or PII via attributes, even though a getter returning `String` is valid. JMX is a management surface that may be accessed remotely when enabled.

### 3.4. Checking interface recognition via API

~~~java
boolean isMXBean = JMX.isMXBeanInterface(WorkerMetrics.class);
~~~

Excerpt. `true` confirms the interface qualifies as an MXBean interface by naming/annotation; it **does not** guarantee the implementation class is valid, all types are mappable, or an object has been registered. Use `registerMBean`/`getMBeanInfo` and integration tests to validate the full contract.

## 4. Choosing an `MBeanServer`: shared platform or isolated server?

### 4.1. Platform `MBeanServer` for a running service

~~~java
MBeanServer server = ManagementFactory.getPlatformMBeanServer();
~~~

This is the standard choice for an application adding metrics/management into the same server hosting JVM/platform MXBeans. On the first call, `ManagementFactory.getPlatformMBeanServer()` creates the server and registers platform management MBeans; subsequent calls within the **same JVM** return a reference to that shared **platform `MBeanServer`**.

Advantages:
- JMX tools with access to the platform `MBeanServer` can view both JVM metrics and application MXBeans in one place.
- A single management connection can query both application and JVM measurements.
- No need to create separate servers per component.

Cautions:
- **Shared namespace within one JVM**: libraries/components could collide on `ObjectName`s.
- Never overwrite MBeans in `java.lang` or another framework's domain.
- Module/redeploy/restart cycles in the same process must clean up to avoid collisions.
- Registration does not open a remote connector automatically, yet when a connector is present, newly registered MBeans fall within its management surface.

### 4.2. `MBeanServerFactory.newMBeanServer` for isolated tests

~~~java
MBeanServer isolated = MBeanServerFactory.newMBeanServer("training");
~~~

This snippet uses a **private server**, not registered in the factory's global list of created servers like `createMBeanServer`. Here `"training"` is the **`MBeanServer`'s default domain**, and **does not restrict** which domains MBeans inside it may use. The second test program uses an isolated server so query counts are deterministic and independent of the process's platform MBeans.

### 4.3. `createMBeanServer` vs. `newMBeanServer`

| Factory | Meaning |
| --- | --- |
| `MBeanServerFactory.createMBeanServer(domain)` | Creates a server and retains a reference in the factory-managed list |
| `MBeanServerFactory.newMBeanServer(domain)` | Creates a server without **retaining a reference** in the factory's created-servers list |
| `ManagementFactory.getPlatformMBeanServer()` | Platform singleton managing JVM MXBeans, shared across the process |

Do not equate a private server with the platform server. MBeans registered in an isolated server **do not appear** when querying the platform server.

### 4.4. Default domain is not a security domain

If an `ObjectName` has an empty domain in certain cases, `MBeanServer` may apply the default domain. However, real applications should always specify an **explicit domain** to avoid unpredictable registry names. A domain like `com.example.inventory` is a **namespace**, not a firewall, credential scope, or multi-tenant isolation boundary.

## 5. `ObjectName`: syntax and MBean identity

An `ObjectName` has the form:

~~~text
domain:key1=value1,key2=value2,...
~~~

Examples:

~~~text
com.example.monitoring:type=Worker,name=payments,instance=primary
com.example.monitoring:type=Queue,name=invoices,region=apac
com.example.monitoring:type=DatabasePool,name=orders,instance=west-1
~~~

- **Domain**: namespace, typically reverse-DNS-style to reduce collisions.
- **Key properties**: `key=value` pairs specifying designed dimensions such as `type`, `name`, `instance`, `region`, or `tenant`.
- Domains and keys/values have syntax constraints; never concatenate arbitrary input anywhere unchecked.
- Order of key properties does not affect **identity**: the canonical representation sorts them.

### 5.1. Reverse-DNS namespace is a helpful convention

Oracle recommends starting the domain with the organization's reverse DNS, e.g., `com.example.monitoring`, to prevent collisions. This lesson uses `com.example.lesson` and `com.example.training` solely as illustrative domains. In real deployments, choose your organization/project domain and fixed key conventions; never place application MBeans under `java.lang`.

### 5.2. Exact `ObjectName` vs. pattern `ObjectName`

An `ObjectName` can represent:
- An **exact name** used with `registerMBean(object, name)`.
- A **pattern** used with `queryNames(pattern, null)` or MBean queries.

Wildcard characters:
- `*`: matches a string (possibly empty);
- `?`: matches a single character;
- `,*` in the key-property list: pattern allows **additional properties**.

Examples:

~~~text
com.example.monitoring:type=Worker,name=payments
com.example.monitoring:type=Worker,*
com.example.monitoring:type=Worker,name=*,*
com.example.monitoring:*
*:* 
~~~

The first line is an exact name. The next three lines are patterns from narrow to broad per syntax; `*:*` matches all domains and properties. **Never use a query pattern as a registration identity.**

### 5.3. `isPattern()` should be asserted before registration

~~~java
ObjectName exact = new ObjectName(
        "com.example.monitoring:type=Worker,name=payments");
if (exact.isPattern()) {
    throw new IllegalArgumentException("Registration requires exact ObjectName");
}
~~~

**Excerpt**. It guards against certain dynamic name construction bugs, though you still need validation for domain/key values and ownership. `MBeanServer` also checks validity and compliance at registration time.

### 5.4. `queryNames` for sets of MBeans

~~~java
Set<ObjectName> found = server.queryNames(
        new ObjectName("com.example.monitoring:type=Worker,*"),
        null);
~~~

**Excerpt**, requiring `import java.util.Set`. Pattern `type=Worker,*` matches names with `type=Worker` that may also carry additional key properties like `name` or `instance`. **If you omit `,*`**, a pattern containing only `type=Worker` matches only the exact property list, so do not assume it matches every `Worker` that carries extra properties.

### 5.5. Canonical order and `equals`

~~~java
ObjectName a = new ObjectName(
        "com.example.app:type=Worker,name=payments");
ObjectName b = new ObjectName(
        "com.example.app:name=payments,type=Worker");
boolean same = a.equals(b); // true.
String canonical = a.getCanonicalName();
~~~

Excerpt. `ObjectName.equals` is based on **canonical form**; property order does not distinguish identity. Never compare raw `ObjectName.toString()` strings to check whether two names are equal. `getCanonicalName()` sorts properties lexically for stability and can be used for logging or registry keys.

## 6. `ObjectName.quote`: turning data into safe names

This is the easiest area to introduce bugs when an **instance ID, queue name, or tenant ID** contains special characters. For example, logical names:

~~~text
billing,primary
daily,*?
blue=green
north:prod
worker\name
~~~

If concatenated directly into:

~~~java
// WRONG: commas and wildcards can alter the ObjectName's meaning.
ObjectName wrong = new ObjectName(
        "com.example.app:type=Worker,name=" + userSuppliedName);
~~~

Counter-example. A `userSuppliedName` containing a comma can trick the parser into seeing a new key property, or `*`/`?` can turn it into a **pattern**. For key-property **values**, use:

~~~java
String logicalName = "billing,primary";
ObjectName name = new ObjectName(
        "com.example.app:type=Worker,name="
        + ObjectName.quote(logicalName));
~~~

`ObjectName.quote` wraps the value in double quotes and escapes special characters (`"`, backslash, `*`, `?`, newline) so they become **literal data**. Then verify `name.isPattern()==false`. **Use `quote` only for values**, never for the domain or property keys; those parts must come from fixed/validated code.

### 6.1. Reading back a quoted value

~~~java
String stored = name.getKeyProperty("name");
String logical = ObjectName.unquote(stored);
boolean same = "billing,primary".equals(logical);
~~~

**Excerpt.** When a key property holds a quoted representation, `getKeyProperty(...)` returns the string still containing quotes/escapes, and `ObjectName.unquote` recovers the original value when you know it was produced by `quote`. Never call `unquote` blindly on an unquoted property value, as it can throw `IllegalArgumentException`.

### 6.2. Wildcards inside a quoted value

A logical name `daily,*?` must be treated as **literal** when registered, not “every task named daily...”. The second test program constructs:

~~~java
String original = "daily,*?";
ObjectName name = new ObjectName(
        "com.example.training:type=Task,name="
        + ObjectName.quote(original));
if (name.isPattern()) {
    throw new IllegalStateException("Unexpected query pattern");
}
~~~

`ObjectName.quote` escapes `*` and `?` inside the quotes, so `isPattern()==false`. Note that **simply wrapping a value in double quotes is not enough** if you concatenate manually, because unescaped `*`/`?` inside quotes are still interpreted as wildcards by the grammar. Always use the **`ObjectName.quote` API** rather than hand-rolling escaping.

### 6.3. Avoid stuffing sensitive data into `ObjectName`

`ObjectName`s are easily enumerated via `queryNames` and management tools. Therefore:
- Never use passwords, session IDs, bearer tokens, or customer emails in `ObjectName`s.
- For sensitive tenant IDs, use a stable surrogate ID that reveals no PII.
- Never create millions of `ObjectName`s per request; each registered MBean is a management object with lifecycle and metadata.
- Restrict allowing client input to directly generate keys/values even when quoted: quoted data can still trigger memory or cardinality explosions.

### 6.4. Domains and key names should be fixed

An input-accepting helper can do:

~~~java
static ObjectName workerName(String logicalId)
        throws MalformedObjectNameException {
    if (logicalId == null || logicalId.isBlank()
            || logicalId.length() > 128) {
        throw new IllegalArgumentException("Invalid logicalId");
    }
    return new ObjectName(
            "com.example.myservice:type=Worker,name="
            + ObjectName.quote(logicalId));
}
~~~

This is an **excerpt**, requiring `import javax.management.*`. It illustrates length/blankness bounds; production code may also need allowlisting/normalization of business IDs, stable namespace versioning, and stripping PII. Never let input alter the `domain`, `type`, or property keys unless governed by an explicit registry policy.

## 7. Proper registration and unregistration flow

Typical steps:

1. Define a compliant **public MXBean interface**.
2. Create an implementation whose state is safe under concurrent calls from multiple threads.
3. Select the right `MBeanServer` (platform or isolated as appropriate).
4. Construct an **exact `ObjectName`** following a verified domain/key convention.
5. Optionally call `isRegistered` to emit a friendly error, **without treating it as a concurrency lock**.
6. Call `registerMBean(instance, name)` and receive `ObjectInstance`.
7. Access via `getAttribute`, `invoke`, `getMBeanInfo`, or `JMX.newMXBeanProxy`.
8. When the component stops, **unregister only the MBean owned by that component**.
9. Close the implementation's own resources (executors, files, connections) in its own lifecycle.

~~~text
Create implementation
         |
         v
Build exact ObjectName
         |
         v
MBeanServer.registerMBean
         |
         +---- InstanceAlreadyExistsException --> do not overwrite another owner
         |
         +---- NotCompliantMBeanException -----> fix MXBean contract
         |
         v
ObjectInstance (registered)
         |
         +--> getAttribute / invoke
         +--> JMX.newMXBeanProxy
         +--> queryNames exact/pattern
         |
         v
Application/component shutdown
         |
         v
unregisterMBean / release resources
~~~

### 7.1. `registerMBean()` takes a pre-existing object

~~~java
ObjectInstance result = server.registerMBean(
        new Worker(), name);
ObjectName actual = result.getObjectName();
~~~

**Excerpt.** `registerMBean` does not instantiate a class by name; the instance is already constructed by the application. If you want the server to instantiate from a class name, `createMBean` is a separate API with extra classloading/constructor requirements; for dependency-injected applications, `registerMBean` is typically simpler and clearer.

### 7.2. Guarding against duplicate identity

If two components register the same name:

~~~java
server.registerMBean(first, sameName);
server.registerMBean(second, sameName);
~~~

The second call must fail with **`InstanceAlreadyExistsException`** if the name is already taken. Never blindly call `unregisterMBean(sameName)` to “clear” it unless you know for certain your component owns that MBean: you could delete another module's management bean.

### 7.3. `isRegistered()` is a preflight check, not an atomic reservation

~~~java
if (!server.isRegistered(name)) {
    server.registerMBean(instance, name);
}
~~~

This snippet illustrates a **race condition**: between `isRegistered` returning false and `registerMBean`, another worker may register that name. Thus `registerMBean`/`InstanceAlreadyExistsException` is the final arbiter. For idempotent startup, design an owner registry, lifecycle coordination, and explicit identity checks rather than “catching every exception and pretending success”.

### 7.4. Registration callbacks and unexpected exceptions

An MBean can implement `MBeanRegistration` for lifecycle hooks:
- `preRegister`, `postRegister`;
- `preDeregister`, `postDeregister`.

Per the `MBeanServer.registerMBean` Javadoc, if `postRegister` throws a runtime exception, **registration may still have succeeded even though the method threw an exception**. This makes blind retry strategies dangerous: after an unexpected error, inspect the actual state and ownership before retrying or cleaning up. The examples in this lesson **do not implement registration hooks**, so that case does not occur in the fixtures.

### 7.5. `unregisterMBean()` does not shut down the entire service

`server.unregisterMBean(name)` removes the mapping in `MBeanServer`. It does **not** stop thread pools, schedulers, DB clients, or close files owned by the implementation unless the MBean/component explicitly wires that lifecycle. Separate ownership:
- **Registry ownership**: whoever registered it unregisters it.
- **Resource ownership**: whoever created a resource closes it.
- **Connector ownership**: whoever started `JMXConnectorServer` stops it at the right time.

## 8. Java 17+ runnable: MXBean register, proxy, query, and cleanup

The program `MxBeanRegistrationDemo.java` uses `ManagementFactory.getPlatformMBeanServer()` in-process without opening a network connector:
- Public `WorkerMetrics` interface with `@MXBean`.
- `Worker` uses `AtomicLong` to count processed items safely under concurrent calls.
- `ObjectName.quote("billing,primary")` keeps a name containing a comma literal.
- Calls `registerMBean`, verifying `ObjectInstance.getObjectName()` and `isRegistered`.
- Getter `getState()` is exposed by JMX as attribute `State`.
- Uses typed `JMX.newMXBeanProxy` to call `recordProcessed(3)`.
- Uses `MBeanServer.invoke` to call `recordProcessed(2)` with primitive signature `"long"`.
- `getAttribute("ProcessedCount")` returns `Long` 5.
- `queryNames("com.example.lesson:type=Worker,*")` finds the name.
- Re-registering the same name throws `InstanceAlreadyExistsException`.
- `finally` unregisters **only if this program actually succeeded in registering it** and verifies cleanup.

### 8.1. File `MxBeanRegistrationDemo.java`

~~~java
import java.lang.management.ManagementFactory;
import java.util.Set;
import java.util.concurrent.atomic.AtomicLong;
import javax.management.*;

public final class MxBeanRegistrationDemo {
    @MXBean
    public interface WorkerMetrics {
        String getState();
        long getProcessedCount();
        void recordProcessed(long count);
    }

    public static final class Worker implements WorkerMetrics {
        private final AtomicLong processed = new AtomicLong();

        @Override public String getState() {
            return "running";
        }

        @Override public long getProcessedCount() {
            return processed.get();
        }

        @Override public void recordProcessed(long count) {
            if (count < 0) throw new IllegalArgumentException("count must be >= 0");
            processed.addAndGet(count);
        }
    }

    static void check(boolean okay, String description) {
        if (!okay) throw new AssertionError(description);
    }

    public static void main(String[] args) throws Exception {
        MBeanServer server = ManagementFactory.getPlatformMBeanServer();
        String instanceId = "billing,primary";
        ObjectName name = new ObjectName(
                "com.example.lesson:type=Worker,name=" + ObjectName.quote(instanceId));
        check(!name.isPattern(), "registration name must be exact");
        check(instanceId.equals(ObjectName.unquote(name.getKeyProperty("name"))),
                "ObjectName quoting round trip");
        check(JMX.isMXBeanInterface(WorkerMetrics.class), "MXBean interface detection");

        if (server.isRegistered(name)) {
            throw new IllegalStateException("ObjectName already owned: " + name);
        }
        boolean owned = false;
        try {
            ObjectInstance registration = server.registerMBean(new Worker(), name);
            owned = true;
            check(name.equals(registration.getObjectName()), "returned name");
            check(server.isRegistered(name), "registered");
            check("running".equals(server.getAttribute(name, "State")), "State attribute");

            WorkerMetrics proxy = JMX.newMXBeanProxy(server, name, WorkerMetrics.class);
            proxy.recordProcessed(3);
            server.invoke(name, "recordProcessed",
                    new Object[] { 2L }, new String[] { "long" });

            long value = (Long) server.getAttribute(name, "ProcessedCount");
            check(value == 5L && proxy.getProcessedCount() == 5L, "metrics access");
            Set<ObjectName> matches = server.queryNames(
                    new ObjectName("com.example.lesson:type=Worker,*"), null);
            check(matches.contains(name), "query result");

            boolean duplicateRejected = false;
            try {
                server.registerMBean(new Worker(), name);
            } catch (InstanceAlreadyExistsException expected) {
                duplicateRejected = true;
            }
            check(duplicateRejected, "duplicate should fail");

            System.out.println("mxbean-interface=true");
            System.out.println("object-name-exact=true");
            System.out.println("object-name-quoted-roundtrip=true");
            System.out.println("registered=true");
            System.out.println("state=running");
            System.out.println("processed-count=" + value);
            System.out.println("query-matched=true");
            System.out.println("duplicate-rejected=" + duplicateRejected);
        } finally {
            if (owned && server.isRegistered(name)) {
                server.unregisterMBean(name);
            }
        }
        check(!server.isRegistered(name), "cleanup");
        System.out.println("registered-after-cleanup=false");
        System.out.println("tests=PASS");
    }
}
~~~

### 8.2. Compiling and running

Save as `MxBeanRegistrationDemo.java`, using JDK 17+:

~~~bash
javac -encoding UTF-8 --release 17 MxBeanRegistrationDemo.java
java MxBeanRegistrationDemo
~~~

**Exact stdout verified on OpenJDK 24**, Java 17 target:

~~~text
mxbean-interface=true
object-name-exact=true
object-name-quoted-roundtrip=true
registered=true
state=running
processed-count=5
query-matched=true
duplicate-rejected=true
registered-after-cleanup=false
tests=PASS
~~~

### 8.3. Reading the output accurately

- `mxbean-interface=true`: `JMX.isMXBeanInterface(WorkerMetrics.class)` recognizes the annotation.
- `object-name-exact=true`: `ObjectName.isPattern()` is false; the name is usable as an identity.
- `object-name-quoted-roundtrip=true`: the comma in `billing,primary` is data, not a new property delimiter.
- `registered=true`: `MBeanServer` registered the MBean under that name.
- `state=running`: `getState()` maps to attribute `State`.
- `processed-count=5`: proxy operation + `invoke` both updated the same underlying object (3+2).
- `query-matched=true`: the `ObjectName` pattern located the MBean.
- `duplicate-rejected=true`: the server blocked duplicate registration; it did **not** overwrite the existing object.
- `registered-after-cleanup=false`: `finally` removed the registration.
- `tests=PASS`: all assertions passed; no remote connector was enabled in the demo.

### 8.4. Why use `AtomicLong`?

An MXBean can be invoked concurrently by multiple management threads and the application itself. `AtomicLong.addAndGet` ensures atomic counter increments without lost updates like `long count; count += delta`. For high-throughput metrics, consider `LongAdder`, though when strict atomic read/write/operation semantics are needed, use the appropriate concurrency primitive. Getters should be fast and never hold locks for long.

### 8.5. Avoiding name collisions with a running application

The demo uses `com.example.lesson:type=Worker,name="billing,primary"`. Before running in a **shared JVM** that already has components in the same namespace, verify ownership. The example prechecks `isRegistered`, yet still handles `InstanceAlreadyExistsException` to guard against concurrent registrations.

## 9. `StandardMBean` wrapper and `@MXBean` annotation

JMX recognizes implementation classes through several paths:

- Implementing a **public interface ending in `MXBean`**;
- Implementing a **public interface annotated `@MXBean`**;
- Wrapping the implementation in `new StandardMBean(impl, interface, true)` to explicitly select **MXBean mode**, even when the implementation name does not follow naming conventions;
- Advanced implementations can implement `DynamicMBean`, which is a different layer not needed for basic examples.

### 9.1. Why use `StandardMBean(..., true)`?

Example:

~~~java
StandardMBean wrapped =
        new StandardMBean(new TaskStats("daily"), TaskView.class, true);
server.registerMBean(wrapped, objectName);
~~~

**Excerpt**: `TaskStats` implements `TaskView`. The boolean `true` specifies that the interface is registered with **MXBean semantics**, rather than Standard MBean conventions. Passing `false` changes the MBean type and exposed data types. The second test verifies the MXBean descriptor and open-data mapping.

### 9.2. Annotation vs. `MXBean`-suffixed interface names

The interface in the second test is named **`TaskView`**, not ending in `MXBean`, yet annotated with `@MXBean`. Thus direct registration of `new TaskStats("direct")` is still accepted by JMX. This proves:
- The `MXBean` suffix is a **convention**, not the sole requirement.
- `@MXBean` on an interface is an explicit, readable declaration.
- The `StandardMBean(..., true)` wrapper is a way to explicitly select the management interface when needed.

### 9.3. What does `MBeanInfo`/Descriptor verify?

`MBeanServer.getMBeanInfo(name)` supplies metadata including attributes, operations, class name, and descriptor. In the tested JMX implementation, the `mxbean` descriptor field holds the **String `"true"`**, not `Boolean.TRUE`. Do not blindly cast to boolean:

~~~java
Object flag = server.getMBeanInfo(name)
        .getDescriptor().getFieldValue("mxbean");
boolean mxbean = "true".equalsIgnoreCase(String.valueOf(flag));
~~~

**Excerpt**. The field name is `mxbean`; for standard descriptors, check the **value per contract**, not solely `instanceof Boolean`. A JMX client should rely on actual metadata rather than guessing from class names.

## 10. Open type conversion of MXBeans

### 10.1. Why do open types matter?

An MXBean may return a Java value such as `Map<String,String>`, yet a remote client may not have the server's implementation/model classes. JMX MXBean mapping converts supported Java types into `javax.management.openmbean` open data.

| Java MXBean interface type | Common open data representation |
| --- | --- |
| `String` | `String` |
| `long` / `Long` | `Long` |
| `long[]` | `long[]` or corresponding mapped array type |
| `Map<String,String>` | `TabularData` |
| Compliant bean-like composite values | `CompositeData` |
| Valid enum | `String` per enum naming |
| Valid collections/arrays | Open array/mapped data accordingly |

Never assume every Java class is automatically remote-friendly; the MXBean specification enforces strict mapping and reconstructibility rules.

### 10.2. `getAttribute()` receives open type, proxy receives interface type

Suppose the interface declares:

~~~java
@MXBean
public interface TaskView {
    Map<String, String> getLabels();
}
~~~

**Excerpt**, requiring imports. Once registered:
- `server.getAttribute(name, "Labels")` returns **`TabularData`**;
- `JMX.newMXBeanProxy(server, name, TaskView.class).getLabels()` converts open data back to **`Map<String,String>`** per the interface contract.

That is the purpose of a typed proxy: sparing callers from manually reading rows and columns of `TabularData`. The second test verifies both paths.

### 10.3. Do not turn MXBeans into bulk-data endpoints

JMX fits **management data**: counters, bounded configuration, health snapshots, queue sizes, and component states. Never return tens of megabytes or millions of rows from `getAttribute`:
- JMX reads can cause CPU/heap churn;
- remote clients can impose heavy load if polling frequently;
- slow getters stall diagnostic tooling;
- large payloads may expose secrets/PII.

Design lightweight, bounded, thread-safe attributes; use dedicated metrics APIs or storage pipelines for high-throughput or high-cardinality telemetry.

## 11. Java 17+ runnable: `ObjectName` quoting, wrapper, OpenType, and registration errors

The second program `MxBeanNamesAndOpenTypesDemo.java` opens an **isolated `MBeanServer`** using `MBeanServerFactory.newMBeanServer("training")` so it does not touch the JVM's platform registry.

Tests covered:
1. Logical name `daily,*?` is turned into a literal value by `ObjectName.quote`; `isPattern()==false`.
2. Two `ObjectName`s with reversed key-property order still satisfy `equals()==true`.
3. `ObjectName.unquote(getKeyProperty(...))` restores the original value.
4. `queryNames(new ObjectName("com.example.training:type=Task,*"), null)` is a valid pattern.
5. Registers `TaskStats` using **`StandardMBean(..., true)`** under the wrapped name.
6. Directly registers another `TaskStats` via the `@MXBean`-annotated `TaskView` interface.
7. `server.getAttribute(wrapped,"Labels")` is **`TabularData`**; the typed proxy converts it back to `Map`.
8. Reads `MBeanInfo.Descriptor` and confirms the `mxbean` field.
9. Query matches **two MBeans**.
10. Registering `new Object()` is rejected with **`NotCompliantMBeanException`**.
11. `finally` unregisters both and verifies a clean registry.

### 11.1. File `MxBeanNamesAndOpenTypesDemo.java`

~~~java
import java.util.Map;
import java.util.Set;
import javax.management.*;
import javax.management.openmbean.TabularData;

public final class MxBeanNamesAndOpenTypesDemo {
    @MXBean
    public interface TaskView {
        String getName();
        Map<String, String> getLabels();
        long[] getBuckets();
        void reset();
    }

    public static final class TaskStats implements TaskView {
        private final String name;
        public TaskStats(String name) { this.name = name; }
        @Override public String getName() { return name; }
        @Override public Map<String, String> getLabels() {
            return Map.of("region", "apac", "tier", "test");
        }
        @Override public long[] getBuckets() { return new long[] { 2L, 4L }; }
        @Override public void reset() { }
    }

    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        MBeanServer server = MBeanServerFactory.newMBeanServer("training");
        String logical = "daily,*?";
        String quoted = ObjectName.quote(logical);
        ObjectName wrapped = new ObjectName(
                "com.example.training:type=Task,name=" + quoted);
        ObjectName reversed = new ObjectName(
                "com.example.training:name=" + quoted + ",type=Task");
        ObjectName direct = new ObjectName(
                "com.example.training:type=Task,name=" + ObjectName.quote("direct"));
        ObjectName query = new ObjectName("com.example.training:type=Task,*");

        check(!wrapped.isPattern(), "literal characters must not create pattern");
        check(wrapped.equals(reversed), "canonical properties are unordered");
        check(ObjectName.unquote(wrapped.getKeyProperty("name")).equals(logical),
                "quoted name roundtrip");
        check(query.isPattern(), "query must be pattern");

        StandardMBean model = new StandardMBean(
                new TaskStats(logical), TaskView.class, true);
        boolean registeredWrapped = false;
        boolean registeredDirect = false;
        try {
            server.registerMBean(model, wrapped);
            registeredWrapped = true;
            server.registerMBean(new TaskStats("direct"), direct);
            registeredDirect = true;

            check("daily,*?".equals(server.getAttribute(wrapped, "Name")), "name");
            Object labels = server.getAttribute(wrapped, "Labels");
            check(labels instanceof TabularData, "Map must be mapped to TabularData");
            TaskView proxy = JMX.newMXBeanProxy(server, wrapped, TaskView.class);
            check("apac".equals(proxy.getLabels().get("region")), "mapped back");
            check(proxy.getBuckets().length == 2 && proxy.getBuckets()[1] == 4L,
                    "long array");
            Object descriptor = server.getMBeanInfo(wrapped)
                    .getDescriptor().getFieldValue("mxbean");
            check("true".equalsIgnoreCase(String.valueOf(descriptor)),
                    "MXBean descriptor");
            Set<ObjectName> names = server.queryNames(query, null);
            check(names.contains(wrapped) && names.contains(direct),
                    "query matches two registered MBeans");

            boolean notCompliantRejected = false;
            try {
                server.registerMBean(new Object(),
                        new ObjectName("com.example.training:type=Bad,name=plain"));
            } catch (NotCompliantMBeanException expected) {
                notCompliantRejected = true;
            }
            check(notCompliantRejected, "non-MBean should fail");

            System.out.println("quoted-name-not-pattern=true");
            System.out.println("canonical-property-order-ignored=true");
            System.out.println("query-pattern=true");
            System.out.println("wrapped-registered=true");
            System.out.println("annotation-direct-registered=true");
            System.out.println("labels-open-type=" + (labels instanceof TabularData));
            System.out.println("proxy-map-converted=true");
            System.out.println("mxbean-descriptor=true");
            System.out.println("query-count=" + names.size());
            System.out.println("non-compliant-rejected=" + notCompliantRejected);
        } finally {
            if (registeredWrapped && server.isRegistered(wrapped))
                server.unregisterMBean(wrapped);
            if (registeredDirect && server.isRegistered(direct))
                server.unregisterMBean(direct);
        }
        check(!server.isRegistered(wrapped) && !server.isRegistered(direct),
                "cleanup");
        System.out.println("registered-after-cleanup=false");
        System.out.println("tests=PASS");
    }
}
~~~

### 11.2. Compiling and running

~~~bash
javac -encoding UTF-8 --release 17 MxBeanNamesAndOpenTypesDemo.java
java MxBeanNamesAndOpenTypesDemo
~~~

**Exact stdout**, verified on OpenJDK 24, Java 17 target:

~~~text
quoted-name-not-pattern=true
canonical-property-order-ignored=true
query-pattern=true
wrapped-registered=true
annotation-direct-registered=true
labels-open-type=true
proxy-map-converted=true
mxbean-descriptor=true
query-count=2
non-compliant-rejected=true
registered-after-cleanup=false
tests=PASS
~~~

### 11.3. Analyzing the results

`quoted-name-not-pattern=true` proves `*` and `?` in the actual name were escaped as literals. `canonical-property-order-ignored=true` shows two `ObjectName`s with identical key-values in different orders share the same identity. `query-pattern=true` shows only the query name uses wildcards.

The two registrations demonstrate using either an **explicit wrapper** or a **direct annotated interface**. `labels-open-type=true` shows `TabularData` at the `MBeanServer` boundary; `proxy-map-converted=true` shows the typed proxy restoring the Map. `mxbean-descriptor=true` reflects server-provided metadata. `non-compliant-rejected=true` confirms not any arbitrary Java `Object` can be registered. Cleanup removes only the two MBeans created by the demo.

### 11.4. Why is `query-count=2` a reliable result?

The example uses an **isolated `MBeanServerFactory.newMBeanServer`**, so `com.example.training:type=Task,*` matches only the two MBeans registered by this test in that server. When using a shared platform server across multiple components, **never assert a domain-wide query count** against a fixed number unless the test controls the entire registry.

## 12. A naming convention suitable for real applications

Examples with meaningful keys:

~~~text
com.mycompany.orders:type=Queue,name=payment-events,instance=primary
com.mycompany.orders:type=WorkerPool,name=dispatch,region=apac,instance=west-1
com.mycompany.orders:type=Cache,name=product-catalog,instance=local
~~~

### 12.1. Domain to avoid collisions

Pick a domain based on organization + service. Avoid overly short names like `default` or `app` if multiple libraries/agents run in the same process. Never use `java.lang`, which is reserved for JVM/platform MXBeans.

### 12.2. `type`, `name`, `instance` keys

- `type`: resource category (`Queue`/`WorkerPool`/`Cache`/`ConnectionPool`).
- `name`: logical resource name, stable across JMX scrapes.
- `instance`: disambiguates multiple instances (e.g., deployment identity); never embed a per-request timestamp.
- `region` or `shard`: add only when useful for management, without causing unnecessary cardinality growth.

### 12.3. Same instance ID with different `type`?

Yes: `domain:type=Queue,name=main` and `domain:type=WorkerPool,name=main` are distinct because of the `type` key property. However, a single physical resource should not be registered under excessive redundant names without reason, as it causes metric/ownership confusion and duplicate management actions.

### 12.4. Stable names across redeploys

Within the same JVM, if a module/component reloads, unregister the old MBean before the new component re-registers the stable name. Across multiple pods/JVMs, each process has its own `MBeanServer`, so **having the same logical `ObjectName` across different JVMs is normal**; the management connector endpoint/process identity distinguishes them. Never stuff hostnames/ports into `ObjectName` as an authorization mechanism.

### 12.5. Centralizing `ObjectName` creation in a factory

Instead of scattering string concatenation:

~~~java
public final class MonitoringNames {
    private MonitoringNames() {}

    public static ObjectName worker(String logicalName)
            throws MalformedObjectNameException {
        if (logicalName == null || logicalName.isBlank()) {
            throw new IllegalArgumentException("Logical worker name required");
        }
        if (logicalName.length() > 128) {
            throw new IllegalArgumentException("Logical worker name too long");
        }
        return new ObjectName(
            "com.mycompany.orders:type=Worker,name="
            + ObjectName.quote(logicalName));
    }
}
~~~

This is a **snippet**, not a standalone file; it requires `javax.management.*`. The `ObjectName` factory fixes domain/type, quotes the value, and enforces length bounds. Never create an MBean per user or per request; use aggregates.

## 13. Common exceptions during registration/access

| Exception | When it occurs | Handling |
| --- | --- | --- |
| `MalformedObjectNameException` | Invalid `ObjectName` syntax, illegal characters | Use a factory and `ObjectName.quote` for dynamic values |
| `InstanceAlreadyExistsException` | Another MBean is already registered with the same `ObjectName` | Verify ownership, fix namespace/lifecycle; do not overwrite |
| `NotCompliantMBeanException` | Object/interface violates JMX/MXBean rules | Check public interface, naming/annotation, open type conversion |
| `MBeanRegistrationException` | Registration/deregistration lifecycle hook threw a checked exception | Inspect root cause, verify registry state |
| `InstanceNotFoundException` | Query/invoke/unregister for a name that no longer exists | Refresh registry state, handle component shutdown |
| `AttributeNotFoundException` | Wrong `getAttribute` name or not exposed | Inspect `getMBeanInfo`, getter mapping |
| `ReflectionException` | Operation/constructor reflection mismatch | Check method name/signature and classloading |
| `MBeanException` | Implementation operation threw a checked exception | Inspect cause; do not ignore business errors |
| `RuntimeMBeanException` | Runtime exception from managed code/lifecycle hook | Side effects may have occurred; do not blindly retry |
| `SecurityException` / connector auth errors | Access/security policy denies the operation | Check permissions; never disable authentication |

Exceptions in this table may be wrapped/represented differently through proxies or remote transports. A typed proxy does not make network partitions or connection refusals disappear.

### 13.1. Inspecting JMX names to triage errors

~~~java
if (!server.isRegistered(name)) {
    // Component may not be registered yet or was already unregistered.
}
MBeanInfo info = server.getMBeanInfo(name);
for (MBeanAttributeInfo attr : info.getAttributes()) {
    System.out.println(attr.getName());
}
~~~

**Excerpt**, not a runnable `main`. `getMBeanInfo` provides exposed names, types, and metadata. Never log sensitive attribute **values** by default; print only metadata in test environments where needed.

### 13.2. `MBeanRegistration` callbacks require special care

Note an edge case from the Javadoc: if `postRegister` throws a `RuntimeException`, `registerMBean` can throw an exception **even though the MBean was already added**. Therefore, never follow a rule like “an exception guarantees registration did not happen”. Decide on rollback only when you know the actual registry state and ownership; never unregister another module's MBean without proof of ownership.

### 13.3. Never catch `Exception` and continue blindly

If a management MBean is required for observability/SLA, registration failure should surface and be handled at startup. If optional, the application may degrade per policy, but must log the root cause clearly rather than hiding namespace conflicts and reporting false health.

## 14. Access control and remote JMX security

### 14.1. `ObjectName` does not authenticate or authorize

A namespace like `com.mycompany.private:*` **provides zero access control**. `MBeanServer` + connector exposure determine who can read attributes or invoke operations. Enabling remote JMX without designing authentication/TLS/authorization and network isolation invites abuse of exposed operations.

### 14.2. Exercise caution with management operations

Never expose dangerous methods through an unprotected MXBean, such as:

- reading raw secrets or access tokens;
- modifying truststores/credentials without auth;
- wiping databases, data tables, or queues;
- executing shell commands or arbitrary scripts;
- modifying permissions/roles;
- starting/stopping production subsystems without auditing.

A no-op `reset()` in a fixture is harmless. In production, even `resetCounters()` can disrupt monitoring/SLOs, so separate read-only access from write/manage operations, with dedicated permissions and audit trails.

### 14.3. Local `MBeanServer` is not a remote endpoint

The examples do **not** create a `JMXConnectorServer`, RMI registry, password file, or remote port. Thus stdout tests prove only local JMX APIs. For remote observability, consult the JDK/framework JMX administration guide and configure it strictly on trusted networks with authentication/TLS and role-based access matching your threat model. Never “simplify” by opening an unauthenticated public JMX/RMI port.

### 14.4. Tools use JMX, yet not everything must be exposed

A service can export metrics to Prometheus/OpenTelemetry without permitting remote JMX operation invocations. Consider:
- JMX fits built-in JVM/framework **management MBeans**;
- Metrics exporters perform bounded reads and produce time series;
- Dedicated health/readiness endpoints serve load balancers;
- High-cardinality or sensitive data needs distinct exposure policies.

Never replace endpoint authorization and transport security with a nice-looking `ObjectName`.

## 15. Lifecycle, concurrency, and performance

### 15.1. An MXBean implementation holds live state, not a temporary DTO

While worker threads concurrently update metrics, MXBean getters can execute on a management thread. Use `AtomicLong`, `LongAdder`, immutable snapshots, or properly scoped synchronized blocks. Avoid:
- non-atomic `counter++`;
- returning references to internal mutable collections;
- getters taking seconds waiting on network/database calls;
- deadlocks where a getter holds a lock needed by a management operation;
- spamming notifications on every request.

### 15.2. `queryNames` across many MBeans

`queryNames(ObjectName pattern, QueryExp query)` is a discovery tool. Do not query `*:*` every few milliseconds in production across large MBean populations; use scoped patterns, sensible caching, or a metrics pipeline. With many MBeans, the returned `Set<ObjectName>` **has no ordering guarantee**, so sort by `getCanonicalName()` when deterministic output is required.

### 15.3. When to register and unregister?

- Startup: once dependencies/metrics implementations are ready → register the MBean.
- Runtime: update data/invoke operations on the existing instance; never re-register per request.
- Shutdown: stop accepting work, unregister component-owned MBeans, and close resources.
- Application redeploy: avoid classloader leaks; unregister listeners and MBeans created by the old module.
- On registration failure, never fight over another module's `ObjectName`.

### 15.4. Notification support is optional

MBeans can support `NotificationBroadcaster`/`NotificationEmitter` to emit change events, though not every MXBean needs notifications. `NotificationBroadcasterSupport` remains a valid API, but avoid emitting an event per metric increment at high throughput. When used, manage sequence numbers, listener lifecycles, error handling, and the differences between local and remote delivery.

### 15.5. Ownership-safe register/unregister

The demo uses a boolean `owned` so it unregisters only if registration succeeded. Production systems can manage a registration handle (`ObjectName` + server + owner identity) with lifecycle/`AutoCloseable` support. Still, account for the `MBeanRegistration.postRegister` exception edge case noted above; mark a handle as owned only after confirming the actual registry state.

## 16. QA checklist for deploying a new MXBean

| Check | Expectation |
| --- | --- |
| Public interface ending `MXBean` or `@MXBean` | JMX recognizes it properly |
| `JMX.isMXBeanInterface(...)` | `true` for the management interface |
| Return/argument types | Valid MXBean open type mapping |
| Internals/PII/secrets in methods | Not exposed |
| `ObjectName` domain | Organizationally unique reverse DNS |
| Key names | `type,name,instance` per convention |
| Dynamic value containing comma | Quoted and round-trips safely |
| Dynamic value containing `*`/`?` | Does not turn exact name into a pattern |
| Exact registration name | `isPattern()==false` |
| Query pattern | `isPattern()==true` and scoped matching |
| Two `ObjectName`s with different key order | Canonical equality holds |
| First registration | `isRegistered==true` |
| Duplicate registration | `InstanceAlreadyExistsException` |
| Random `new Object()` | `NotCompliantMBeanException` |
| Getter attribute | Accurate JMX attribute name/type |
| Operation invoke | Exact signature/parameter types |
| `JMX.newMXBeanProxy` | Typed access works |
| Map attribute | Server returns `TabularData` |
| Proxy map conversion | Client receives Map per contract |
| `getMBeanInfo` descriptor | Accurate `mxbean` field |
| Two instances | Distinct `ObjectName`s |
| Isolated `MBeanServer` | Does not pollute platform registry |
| Server notifications | If used, proper lifecycle and listener cleanup |
| Concurrent getter/update | No races or lost updates |
| Management getter latency | Does not block excessively |
| Registration failure | Never swallows errors or overwrites on retry |
| Component shutdown | Owner unregisters cleanly |
| After cleanup | `isRegistered==false` |
| JVM redeploy/classloader | No retained stale strong references |
| Remote JMX security | TLS/auth/authorization/network isolation if enabled |
| Java 17/21/26 | API and open-type behavior regression tests |

### 16.1. Do not assert total platform MBean counts

The platform server includes JVM MXBeans and library components. Never assert `server.queryNames(null,null).size()==N` for a hardcoded `N`. Assert only that **your owned `ObjectName`** is present/absent, or use an isolated `MBeanServer` to control the entire registry as in the second program.

### 16.2. Never use management tests to accidentally trigger production commands

Tests should use read-only getters or tightly controlled, low-impact operations. Never invoke dangerous JMX operations just to check connectivity; to test a connection, fetch `MBeanInfo` or read a non-sensitive attribute.

## 17. Self-assessment questions

**1.** Does an MXBean object automatically appear in JMX just by implementing the interface?

**Answer:** No. It must be registered with an `MBeanServer` under an `ObjectName` (or via a container/framework that performs actual registration).

**2.** When should `ManagementFactory.getPlatformMBeanServer()` be used?

**Answer:** When registering/querying JVM and application MXBeans within the process's shared platform server.

**3.** Is `MBeanServerFactory.newMBeanServer` the platform server?

**Answer:** No; it creates a private `MBeanServer`, suitable for isolated tests or specialized management scopes.

**4.** What parts make up an `ObjectName`?

**Answer:** A domain and a list of key properties, e.g., `com.example.app:type=Worker,name=payments`.

**5.** Where should `ObjectName.quote` be used?

**Answer:** On dynamic key-property values, preventing special characters/wildcards from breaking syntax or creating patterns.

**6.** Can an `ObjectName` pattern be passed to `registerMBean`?

**Answer:** No—invalid for registration identity. Use exact `ObjectName`s to register, patterns to query.

**7.** Does `ObjectName.equals` depend on key-property order?

**Answer:** No, canonical ordering of key properties determines equality.

**8.** What is the benefit of `JMX.newMXBeanProxy`?

**Answer:** Strongly typed access to attributes/operations via a Java interface, with MXBean open type conversion.

**9.** What attribute name does getter `getProcessedCount` expose?

**Answer:** `ProcessedCount`.

**10.** Is `invoke("recordProcessed",...,{"long"})` different from `{"java.lang.Long"}`?

**Answer:** Yes, the exact signature must match the method parameter type—here, primitive `long`.

**11.** Why does `getAttribute("Labels")` return `TabularData`, while the proxy returns `Map`?

**Answer:** MXBean mapping converts to open types at the `MBeanServer` boundary, and the typed proxy reconstructs the interface's Java types where supported.

**12.** Does prechecking `isRegistered==false` guarantee registration will succeed?

**Answer:** No, there is a race with other threads/components registering; you must handle `InstanceAlreadyExistsException`.

**13.** Should you unregister an existing name to claim it for yourself?

**Answer:** Not without proof of ownership; you could remove another component's MBean.

**14.** What does `new StandardMBean(impl, interface, true)` do?

**Answer:** Wraps the implementation using the interface with MXBean semantics.

**15.** Does `@MXBean` go on the class or interface?

**Answer:** On the management interface; the implementation implements that interface.

**16.** Does unregistering automatically stop the implementation's thread pools or resources?

**Answer:** No. Resource lifecycles must be managed separately.

**17.** Does registering an MBean open a JMX remote port?

**Answer:** No; connector configuration is separate and requires authentication/TLS/authorization when exposed.

**18.** If `postRegister` throws a `RuntimeException`, did registration definitely fail completely?

**Answer:** No. The Javadoc notes cases where the MBean was still registered despite the exception; verify state before retrying or rolling back.

### Practice exercises

1. Run `MxBeanRegistrationDemo` on JDK 17/21/26; compare the output.
2. Change `recordProcessed(3)` to `7` and update the asserted total to `9`; explain getter/proxy behavior.
3. Test `ObjectName.quote("a,b=c")` and verify the `unquote` roundtrip.
4. Test `ObjectName.quote("daily,*?")` and prove the exact name is not a pattern.
5. Swap key-property order and compare `equals`/`getCanonicalName`.
6. Add `instance=secondary` to the `ObjectName`; query with `type=Worker,*`.
7. Register two `Worker` instances with different names in the same `MBeanServer`; prove the query returns both names.
8. Attempt parallel duplicate registration; only one succeeds while the other is rejected.
9. Run `MxBeanNamesAndOpenTypesDemo` and verify the `Map` maps to `TabularData`.
10. Rename `TaskView` to `TaskStatsMXBean` (keeping it public) and test convention-based recognition without the annotation.
11. Remove `@MXBean` from an interface not ending in `MXBean`; observe `NotCompliantMBeanException` on direct registration.
12. Use `StandardMBean(..., true)` to wrap an implementation with an explicit management interface.
13. Add `boolean isHealthy()` and verify JMX attribute `Healthy`.
14. Declare an unsupported return type on an MXBean interface and observe the compliance error.
15. Inspect `MBeanInfo`/descriptors without reading sensitive data.
16. Register on an isolated server and query the platform server; explain why their registries are separate.
17. Build a lifecycle component owning registration + cleanup, verifying no MBean remains after close.
18. Write a concurrent getter/update test verifying `AtomicLong` loses no updates.
19. Design an `ObjectName` factory enforcing length validation and fixed key names.
20. Conduct a security review of a management interface: remove destructive operations and lock down the remote JMX connector.
21. Test redeploying in the same JVM with the same `ObjectName`, confirming cleanup avoids collisions.
22. Create a bounded aggregate MXBean for queue lengths rather than registering a new MBean per request.

## 18. Current official documentation

- [Oracle Java SE 26 — MXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MXBean.html): naming/annotation detection, open types, compliant MXBean interfaces.
- [Oracle Java SE 26 — MBeanServer](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MBeanServer.html): register/unregister/`isRegistered` and lifecycle/exception contracts.
- [Oracle Java SE 26 — MBeanServerConnection](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MBeanServerConnection.html): attributes, operations, queries, local/remote connection interface.
- [Oracle Java SE 26 — ObjectName](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/ObjectName.html): domain/key properties, quote/unquote, patterns, canonical names.
- [Oracle Java SE 26 — StandardMBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/StandardMBean.html): explicit MXBean wrapping via `isMXBean=true`.
- [Oracle Java SE 26 — JMX](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/JMX.html): MXBean interface detection and `newMXBeanProxy`.
- [Oracle Java SE 26 — MBeanServerFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MBeanServerFactory.html): `create`/`new` server semantics.
- [Oracle Java SE 26 — ObjectInstance](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/ObjectInstance.html): registered object metadata.
- [Oracle Java SE 26 — MBeanInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MBeanInfo.html): attribute/operation metadata and descriptors.
- [Oracle Java SE 26 — MBeanRegistration](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MBeanRegistration.html): `preRegister`/`postRegister` and deregistration hooks.
- [Oracle Java SE 26 — InstanceAlreadyExistsException](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/InstanceAlreadyExistsException.html): duplicate identity.
- [Oracle Java SE 26 — NotCompliantMBeanException](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/NotCompliantMBeanException.html): compliance failures.
- [Oracle Java SE 26 — TabularData](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/TabularData.html): open-data Map representation.
- [Oracle Java SE 26 — ManagementFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ManagementFactory.html): platform `MBeanServer`.
- [Oracle Java SE 26 — java.lang.management](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/package-summary.html): platform MXBeans and JMX interoperability.
- [Oracle Java SE 26 — NotificationBroadcasterSupport](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/NotificationBroadcasterSupport.html): notifications when needed.
- [Oracle Java SE 26 — JMXConnectorServer](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/remote/JMXConnectorServer.html): remote connector lifecycle/security implications.
- [Oracle Java SE 17 — MXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/javax/management/MXBean.html): Java 17 target API availability.
- [Oracle Java SE 17 — ObjectName](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/javax/management/ObjectName.html): `ObjectName` grammar and quoting in JDK17.

**Remember:** Registering an MXBean requires **a public MXBean interface + a compliant implementation + an `MBeanServer` + an exact `ObjectName`**. Use the platform server for JVM/application management, an isolated server for tests, **`ObjectName.quote`** for dynamic **values**, distinguish query **patterns** from registration **identities**, check duplicates/ownership, and unregister when the component stops. For MXBeans, Java types convert through **JMX open types**, and `JMX.newMXBeanProxy` provides typed access. Critically: **`ObjectName` grants no security permissions**, and remote JMX connectors must be independently configured and secured before exposing management operations.