# MXBean: Designing Metrics, Management Operations, and Appropriate Access Controls

## 1. Learning Objectives

A long-running Java application needs observability into request counts, failures, in-flight work, current configuration, and controlled maintenance operations. **JMX (Java Management Extensions)** and **MXBeans** provide the capability to expose state and management operations to monitoring tools.

However, MXBeans do not automatically build a complete metrics system, distinguish counters from gauges, guarantee consistent snapshots, or grant read-only access simply because an interface has `Metrics` in its name. Sound design requires combining **metric semantics**, **validated operations**, and **secured management connector boundaries**.

After this lesson, you will be able to:

1. Design counters, gauges, derived quantities, units, scopes, reset semantics, and sampling cadence.
2. Create custom MXBean interfaces using **`javax.management.MXBean`** with minimal getters and operations.
3. Separate read-only metrics interfaces from administrative interfaces that mutate state.
4. Use **`javax.management.DescriptorKey`** to attach **`units`** and **`metricType`** metadata to `MBeanAttributeInfo`.
5. Understand the roles of `MBeanServer`, `ObjectName`, `MBeanInfo`, `MBeanServerConnection`, and Open Data.
6. Build an immutable `Snapshot` record updated via `AtomicReference` to provide a consistent point-in-time view.
7. Validate operation parameters, avoid unintended side effects, and design idempotency, auditing, and rollback.
8. Distinguish separating MXBeans by `ObjectName` from **actually enforcing authentication and authorization**.
9. Understand `readonly`/`readwrite` access in the ready-to-use JMX agent and the risks of overly broad `readwrite` roles.
10. Recognize remote JMX risks involving the RMI registry, TLS, cleartext password files, network boundaries, and credential lifecycles.
11. Run a complete Java 17+ example featuring **two MXBeans**, counters/gauges, descriptor metadata, and valid/invalid operations.
12. Test security, concurrency, schema evolution, counter resets, cardinality, and resource budgets.

**Currency scope:** **`javax.management`**, **`javax.management.openmbean`**, and the **`java.management`** module remain present in Java 17 and Java SE 26. The example uses records and Java 17 APIs, compiled with **`javac --release 17`** and run on **OpenJDK 24.0.2**. This lesson uses no deprecated Java security mechanisms.

---

## 2. Three core design questions

### 2.1. What decision does each metric inform?

Never mechanically export every field of a service. First identify what operators need to answer:

- Is the service receiving and completing requests?
- How many requests failed during the recent window?
- How much work is currently in flight, and is the queue growing abnormally?
- Are errors caused by backend dependencies or invalid client input?
- After a deploy or restart, are counter resets detectable?
- Which fields do metric collectors read, and at what cadence?

These questions dictate metric names, types, scopes, units, and update policies. If you cannot explain precisely what a metric means, do not expose it just because a getter already exists.

### 2.2. Which operations are genuinely needed remotely?

Not every Java method belongs as a management operation. An operation can change configuration, clear queues, flush caches, or pause a service. Each operation must specify:

- Purpose, impact, and blast radius.
- Authorized caller roles.
- Parameter types and min/max bounds.
- Return value and error contract.
- Whether repeated calls are safe.
- Whether auditing, approval, or rollback is needed.
- Whether it could run long enough to require an async job instead.
- Behavior when multiple operators call concurrently or the network drops.

### 2.3. Who is allowed to read and who is allowed to modify?

A caller holding a reference to a **fully privileged `MBeanServerConnection`** can invoke any exposed operation, regardless of whether an interface is named `Admin` or `Metrics`. Using two distinct `ObjectName`s organizes the API, not an ACL. Permissions must be enforced at the JMX connector/server access boundary alongside authentication and network security.

~~~text
                Java Application
                      │
               Application state
                      │
             ┌────────┴────────┐
             ▼                 ▼
      Metrics MXBean       Admin MXBean
      (getters only)       (operations)
             └────────┬────────┘
                      ▼
                  MBeanServer
                      │
             Connector/Policy Layer
             TLS + Authentication
             Authorization + Audit
                      │
          ┌───────────┴───────────┐
          ▼                       ▼
      Observer               Operator
      Reads metrics          Invokes only
      no mutation            authorized ops
~~~

This diagram illustrates the **policy you must design and test**, not permissions provided automatically by MXBeans themselves.

---

## 3. Metric contract: counters, gauges, and statistics

### 3.1. Counter: cumulative values

A counter is a cumulative quantity that never decreases within a process/metric epoch, except upon an explicitly defined reset.

~~~text
RequestsTotal        = 10234
FailuresTotal        =   128
JobsProcessedTotal   =  5520
BytesSentTotal       = 89102
~~~

**`RequestsTotal`** must clearly state whether it counts *started*, *accepted*, or *completed* requests. **`FailuresTotal`** must define whether retried requests count multiple times, and whether server faults and client errors are tracked separately.

~~~java
// ILLUSTRATIVE SNIPPET of management interface.
long getRequestsTotal();
long getFailuresTotal();
~~~

When a metric drops abruptly after a restart, the monitoring system must detect the counter reset instead of computing a negative rate. If the application permits manual resets, prefer exposing a dedicated windowed metric rather than breaking the `Total` contract.

### 3.2. Gauge: current point-in-time state

A gauge can go up or down:

~~~text
InFlightRequests = 3
QueueDepth       = 42
ActiveWorkers    = 8
CacheEntries     = 120
~~~

Example:

~~~java
// ILLUSTRATIVE SNIPPET.
int getInFlight();
int getQueueDepth();
~~~

When a request begins, `InFlightRequests` increments. When the request finishes, the gauge decrements. Never use the latest gauge reading to infer how many total requests were processed since startup.

### 3.3. Rates and error ratios differ from lifetime totals

Suppose monitoring collects two samples 30 seconds apart:

~~~text
T0: RequestsTotal=1000, FailuresTotal=40
T1: RequestsTotal=1120, FailuresTotal=46

requestsPerSecond = (1120 - 1000) / 30 = 4
errorRatio         = (46 - 40) / (1120 - 1000) = 0.05
~~~

This is an illustrative arithmetic example, not live telemetry. **A 5% `ErrorRatio` over the last 30 seconds** is distinct from dividing lifetime `FailuresTotal` by lifetime `RequestsTotal`.

When the denominator is 0, choose an explicit representation like **N/A** or a clearly defined missing-value contract. Never report a 0% error rate as though meaningful traffic had been observed.

### 3.4. Percentile latency and histograms

The P95 latency of a window is the 95th percentile of samples within that window. It cannot be derived from a single average. When exposing p95 via MXBean:

- Specify the window duration explicitly.
- State the unit: milliseconds or microseconds.
- Define missing/low-volume behavior.
- Use a tested bounded histogram or sketch.
- Never keep an unbounded list of every request to sort on each getter call.
- Define policies for process restarts and sample rollovers.

For complex latency measurement, an OpenTelemetry/Micrometer/Prometheus exporter may fit better. MXBeans remain useful for exposing bounded summary aggregates.

### 3.5. Unit, scope, cadence, and freshness

| Metric | Java type | Unit | Scope | Behavior |
| --- | --- | --- | --- | --- |
| `RequestsTotal` | `long` | requests | process instance | counter |
| `FailuresTotal` | `long` | requests | process instance | counter |
| `InFlight` | `int` | requests | process instance | gauge |
| `QueueDepth` | `int` | items | queue instance | gauge |
| `BytesProcessedTotal` | `long` | bytes | instance | counter |
| `SampleAgeMillis` | `long` | milliseconds | last snapshot | gauge |
| `WindowSeconds` | `int` | seconds | configuration | setting |
| `P95LatencyMillis` | `double` | milliseconds | sample window | derived |

**`WindowSeconds` is configuration**, not traffic telemetry. Do not label every numeric attribute as a counter.

Metadata should document name, unit, scope, update time, reset behavior, and null/`NaN` semantics. A metric cached 10 minutes ago must not be presented as freshly measured at read time.

### 3.6. Size and cardinality

Too many attributes and `ObjectName`s drive up CPU/GC overhead, memory footprint, and collector load. **Never create a separate MBean or metric per user, request, transaction, session, or arbitrary IP.**

~~~text
Appropriate:
demo.metrics:type=Requests,name=primary

Inappropriate:
demo.metrics:type=Request,userId=<a-unique-id-per-person>
~~~

Enforce bounds on bean counts, Map/List element counts, String lengths, `CompositeData` depth, label counts, and polling frequency. Keep PII out of `ObjectName`s.

---

## 4. MXBean API and separation of responsibilities

### 4.1. Read-only observability interface with getters only

~~~java
// ILLUSTRATIVE SNIPPET.
@MXBean
public interface RequestMetrics {
    long getRequestsTotal();
    long getFailuresTotal();
    int getInFlight();
    Snapshot getSnapshot();
}
~~~

**`getRequestsTotal`** becomes JMX attribute **`RequestsTotal`**. **`getSnapshot`** becomes attribute **`Snapshot`**. Because the interface declares only getters, it exposes no custom management operations or writable attributes.

Yet a getter still executes application code. If a getter queries a database, blocks on locks, or builds a Map of millions of entries, monitoring can degrade service quality. Keep getters lightweight, side-effect-free, and size-bounded.

### 4.2. Administrative operations interface

~~~java
// ILLUSTRATIVE SNIPPET.
@MXBean
public interface WindowControl {
    int getWindowSeconds();
    void changeWindowSeconds(int seconds);
}
~~~

This has two elements:

- **`WindowSeconds`**: read-only attribute for current configuration.
- **`changeWindowSeconds(int)`**: side-effecting operation, executable only when the caller is authorized at the connector boundary and the argument is valid.

A setter like **`setWindowSeconds`** would make **`WindowSeconds`** a writable attribute. That is valid API design, provided writes are protected identically to administrative operations.

### 4.3. Do not expose arbitrary service behavior over JMX

Never expose ambiguous operations such as:

~~~java
// ANTI-PATTERN: dangerous API, do not implement.
void executeCommand(String command);
void writeAnyProperty(String key, Object value);
void deleteAllData();
~~~

These methods expand the attack surface, resist auditing, defy bounds validation, and risk creating a remote code execution or data-destruction surface.

Expose only concrete, purposeful operations like **`changeWindowSeconds`**, **`requestGracefulDrain`**, or **`reloadValidatedConfig`**, backed by validation, authorization, auditing, and rollback plans.

### 4.4. Separating two `ObjectName`s does not create an ACL

~~~text
demo.metrics:type=Requests,name=primary
demo.admin:type=Window,name=primary
~~~

Separation helps clients locate the right bean, simplifies interface testing, and prevents a monitoring bean from accidentally carrying mutating operations. However, **a caller with a full-access `MBeanServerConnection` can still invoke the admin bean**.

A read-only policy must be enforced and tested at **connector/server authorization**, not merely by class naming or hiding buttons in a UI.

### 4.5. Open Data and generic clients

MXBeans follow mapping rules so data can be read through standard JMX Open Types:

| Server-side type | Raw JMX value |
| --- | --- |
| `long` / `int` | `Long` / `Integer` |
| `String` | `String` |
| `enum` | `String` |
| `List` of `String` | `String[]` |
| `Map` with valid types | `TabularData` |
| Eligible `record` | `CompositeData` |

A client calling **`MBeanServerConnection.getAttribute(name,"Snapshot")`** receives **`CompositeData`**, without needing the service's record class.

**Model-class independence** differs from **schema independence**: clients still rely on item names, units, and semantics. Renaming fields or changing types can break dashboards.

---

## 5. Descriptor metadata: `units` and `metricType`

JMX defines **`DescriptorKey`** to attach fields from annotations onto MBean descriptors. Two helpful metric fields are **`units`** and **`metricType`**, with `metricType` commonly set to **`counter`** or **`gauge`**.

### 5.1. Defining the annotation

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import javax.management.DescriptorKey;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface Metric {
    @DescriptorKey("units") String units();
    @DescriptorKey("metricType") String kind();
}
~~~

This annotation attaches to getters on the management interface:

~~~java
@Metric(units="requests",kind="counter")
long getRequestsTotal();

@Metric(units="requests",kind="gauge")
int getInFlight();
~~~

**JMX metadata does not enforce metric semantics.** If the application decrements `RequestsTotal`, nothing in `DescriptorKey` stops it automatically. Implementation correctness and tests remain essential.

### 5.2. Reading metadata

~~~java
// ILLUSTRATIVE SNIPPET: monitoring/name are already defined.
MBeanInfo info = monitoring.getMBeanInfo(metricsName);
MBeanAttributeInfo counter = Arrays.stream(info.getAttributes())
        .filter(a -> a.getName().equals("RequestsTotal"))
        .findFirst().orElseThrow();

Object units = counter.getDescriptor().getFieldValue("units");
Object kind = counter.getDescriptor().getFieldValue("metricType");
~~~

Verified in the runnable example:

~~~text
counterUnits=requests
counterKind=counter
~~~

Despite standard Descriptor field conventions, not every dashboard/collector automatically interprets custom metadata. Maintain contract docs, integration tests, and consistent conventions.

### 5.3. Do not confuse `OpenType` metadata with caller permissions

**`MBeanInfo`** reveals which attributes/operations exist and their types. **`MBeanAttributeInfo.isWritable`** describes writability capability; **`MBeanOperationInfo.getImpact`** describes operational impact. Neither is **an ACL**, nor proves a given principal has permission to write or invoke.

---

## 6. Immutable snapshots and consistency

### 6.1. Problem with multiple independent counters

If `requestsTotal` and `failuresTotal` update close together without a shared boundary, a collector can observe two values from different moments in time:

~~~text
T0: RequestsTotal=10
T1: A failed request is recorded
T2: FailuresTotal=3
~~~

Reading two separate attributes does not form a transaction. Even two separate `AtomicLong`s cannot guarantee a consistent multi-field snapshot.

### 6.2. Using `record` + `AtomicReference`

~~~java
public record Snapshot(
        long requestsTotal,
        long failuresTotal,
        int inFlight,
        int windowSeconds) {}

private final AtomicReference<Snapshot> current =
        new AtomicReference<>(new Snapshot(10, 2, 3, 60));
~~~

The getter simply returns the current reference:

~~~java
public Snapshot getSnapshot() {
    return current.get();
}
~~~

Each update allocates a new record and publishes it via `AtomicReference`, so **a single `Snapshot` read** observes all four fields from the same immutable state.

### 6.3. Atomic updates without side effects in CAS lambdas

~~~java
// ILLUSTRATIVE SNIPPET:
current.updateAndGet(s -> new Snapshot(
        s.requestsTotal() + 1,
        s.failuresTotal(),
        s.inFlight(),
        s.windowSeconds()));
~~~

**`AtomicReference.updateAndGet` can invoke the update function multiple times under CAS contention.** Therefore, the lambda must be a pure computation—never send events or network requests, write critical logs, or execute transactions inside it. Perform side effects at business boundaries with appropriate idempotency.

### 6.4. Basic invariants

~~~text
requestsTotal >= 0
failuresTotal >= 0
failuresTotal <= requestsTotal
inFlight >= 0
10 <= windowSeconds <= 3600
~~~

These are example application invariants, **not JMX constraints**.

The demo starts at `requestsTotal=10`, `failuresTotal=2`, `inFlight=3`. After `startRequest`, `InFlight` becomes `4`. After `completeRequest(true)`, `RequestsTotal` becomes `11`, `FailuresTotal` becomes `3`, and `InFlight` returns to `3`.

### 6.5. Logical limits of snapshots

An immutable record does not automatically synchronize data coming from separate databases or threads. If one field comes from a DB and another from an uncoordinated service, constructing a record afterwards still mixes samples from two different times.

When strict consistency is required, use atomic publication, transactions, locks, or a true snapshot mechanism. If metrics are approximate, document their eventual consistency explicitly.

### 6.6. Do not rely on multiple `getAttribute` calls for atomic reads

A generic client can read:

~~~java
CompositeData data = (CompositeData)
        monitoring.getAttribute(metricsName, "Snapshot");

long total = (Long) data.get("requestsTotal");
long failures = (Long) data.get("failuresTotal");
~~~

This is a single getter read on `Snapshot`. Two separate `getAttribute` calls can drift due to concurrent state updates; **even bulk `getAttributes` is not a general transaction**.

---

## 7. Designing safe management operations

### 7.1. Configuration-changing operations with bounded input

Illustrative operation:

~~~java
public void changeWindow(int seconds) {
    if (seconds < 10 || seconds > 3600) {
        throw new IllegalArgumentException(
                "windowSeconds must be 10..3600");
    }
    current.updateAndGet(s -> new Snapshot(
            s.requestsTotal(), s.failuresTotal(),
            s.inFlight(), seconds));
}
~~~

Remember: **holding admin privileges does not mean skipping input validation**. A negative or huge value can break sampling, exhaust memory, extend timeouts, or violate SLAs.

### 7.2. Validation layers

| Check | Purpose |
| --- | --- |
| Type and encoding | Reject malformed or mistyped inputs |
| Min/max | Prevent unrealistic values |
| Business precondition | Block config changes in disallowed states |
| Caller authorization | Allow invocation only by authorized principals |
| Rate/concurrency limit | Prevent operation flooding |
| Time budget | Never block indefinitely |
| Idempotency | Make client retries safe |
| Audit | Enable investigation after config changes |
| Rollback | Recover after failed operations |

**Validation inside an operation does not replace connector authorization.** Connector authorization does not replace bounds validation inside the implementation.

### 7.3. Operation results, retries, and exceptions

A raw caller can invoke:

~~~java
monitoring.invoke(
        adminName,
        "changeWindowSeconds",
        new Object[]{120},
        new String[]{"int"});
~~~

JMX operation signatures use Java method signatures, so primitive **`int`** has signature **`"int"`**, not **`"java.lang.Integer"`**.

If the implementation throws `IllegalArgumentException`, the local `MBeanServer` wraps it in **`RuntimeMBeanException`**. Remote connectors add transport/auth/authorization errors. After a network timeout on a side-effecting operation, clients must not assume the server never executed it; require idempotency and read back state after timeouts.

### 7.4. Prefer set-to-value over relative increments

**`changeWindowSeconds(120)`** specifies the target state. Calling it twice leaves the value at `120` in the demo. An operation like **`increaseLimitBy(100)`** is not idempotent if retried twice.

Even set-to-value operations can trigger secondary side effects (reloads, reallocations, notifications), so define repeat-call semantics carefully. For costly operations, consider request IDs, duplicate suppression, or an async job model.

### 7.5. Long-running operations

Never delete millions of items or rebuild a database inside a synchronous, unbounded JMX invocation.

An alternative design:

~~~text
invoke(startRebuild) -> jobId
getJobStatus(jobId)  -> bounded status
invoke(cancelJob)    -> cancellation request
~~~

Ensure `jobId` leaks no sensitive data, enforces proper authorization, and prevents stale jobs from accumulating indefinitely. When offloading work to another thread, preserve authorization and audit context.

---

## 8. Complete Java 17+ example: Metrics MXBean and Admin MXBean

**File:** `MxBeanMetricsAndAdminDemo.java`

The example defines two public interfaces annotated with **`@MXBean`**:

- **`RequestMetrics`**: `RequestsTotal`/`FailuresTotal` as counters, `InFlight` as a gauge, `Snapshot` as a record.
- **`WindowControl`**: configuration getter and operation **`changeWindowSeconds`**.

A shared `State` uses **`AtomicReference<Snapshot>`**. `metricType` and `units` metadata are attached via a custom annotation. A local `MBeanServer` is created via **`MBeanServerFactory.newMBeanServer("example")`** to test without remote ports, databases, or JMX connectors.

### 8.1. Complete source

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicReference;
import javax.management.DescriptorKey;
import javax.management.JMX;
import javax.management.MBeanAttributeInfo;
import javax.management.MBeanInfo;
import javax.management.MBeanServer;
import javax.management.MBeanServerConnection;
import javax.management.MBeanServerFactory;
import javax.management.MXBean;
import javax.management.ObjectName;
import javax.management.RuntimeMBeanException;
import javax.management.openmbean.CompositeData;

public final class MxBeanMetricsAndAdminDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface Metric {
        @DescriptorKey("units") String units();
        @DescriptorKey("metricType") String kind();
    }

    // Immutable point-in-time management snapshot, no secrets/PII.
    public record Snapshot(long requestsTotal, long failuresTotal,
                           int inFlight, int windowSeconds) {}

    public static final class State {
        private final AtomicReference<Snapshot> current =
                new AtomicReference<>(new Snapshot(10, 2, 3, 60));
        public Snapshot snapshot() { return current.get(); }

        public void startRequest() {
            current.updateAndGet(s -> new Snapshot(
                    s.requestsTotal(), s.failuresTotal(),
                    s.inFlight() + 1, s.windowSeconds()));
        }

        public void completeRequest(boolean failed) {
            current.updateAndGet(s -> {
                if (s.inFlight() <= 0) {
                    throw new IllegalStateException("no request in flight");
                }
                return new Snapshot(
                        s.requestsTotal() + 1,
                        s.failuresTotal() + (failed ? 1 : 0),
                        s.inFlight() - 1, s.windowSeconds());
            });
        }

        public void changeWindow(int seconds) {
            if (seconds < 10 || seconds > 3600) {
                throw new IllegalArgumentException("windowSeconds must be 10..3600");
            }
            current.updateAndGet(s -> new Snapshot(s.requestsTotal(),
                    s.failuresTotal(), s.inFlight(), seconds));
        }
    }

    @MXBean
    public interface RequestMetrics {
        @Metric(units="requests",kind="counter")
        long getRequestsTotal();

        @Metric(units="requests",kind="counter")
        long getFailuresTotal();

        @Metric(units="requests",kind="gauge")
        int getInFlight();

        Snapshot getSnapshot();
    }

    public static final class Metrics implements RequestMetrics {
        private final State state;
        public Metrics(State state) { this.state = state; }
        public long getRequestsTotal() { return state.snapshot().requestsTotal(); }
        public long getFailuresTotal() { return state.snapshot().failuresTotal(); }
        public int getInFlight() { return state.snapshot().inFlight(); }
        public Snapshot getSnapshot() { return state.snapshot(); }
    }

    @MXBean
    public interface WindowControl {
        int getWindowSeconds();
        void changeWindowSeconds(int seconds);
    }

    public static final class Admin implements WindowControl {
        private final State state;
        public Admin(State state) { this.state = state; }
        public int getWindowSeconds() { return state.snapshot().windowSeconds(); }
        public void changeWindowSeconds(int seconds) { state.changeWindow(seconds); }
    }

    public static void main(String[] args) throws Exception {
        MBeanServer server = MBeanServerFactory.newMBeanServer("example");
        ObjectName metricsName = new ObjectName("demo.metrics:type=Requests,name=primary");
        ObjectName adminName = new ObjectName("demo.admin:type=Window,name=primary");
        State state = new State();

        server.registerMBean(new Metrics(state), metricsName);
        server.registerMBean(new Admin(state), adminName);
        try {
            MBeanServerConnection monitoring = server;
            System.out.println("metricsRegistered=" + server.isRegistered(metricsName));
            System.out.println("adminRegistered=" + server.isRegistered(adminName));
            MBeanInfo metricsInfo = monitoring.getMBeanInfo(metricsName);
            System.out.println("metricsOperations=" + metricsInfo.getOperations().length);
            MBeanAttributeInfo requestCounter = Arrays.stream(
                    metricsInfo.getAttributes())
                    .filter(a -> a.getName().equals("RequestsTotal"))
                    .findFirst().orElseThrow();
            System.out.println("counterUnits="
                    + requestCounter.getDescriptor().getFieldValue("units"));
            System.out.println("counterKind="
                    + requestCounter.getDescriptor().getFieldValue("metricType"));

            CompositeData before=(CompositeData)monitoring.getAttribute(
                    metricsName,"Snapshot");
            System.out.println("before=requests:"+before.get("requestsTotal")
                    +",failed:"+before.get("failuresTotal")
                    +",active:"+before.get("inFlight")
                    +",window:"+before.get("windowSeconds"));
            state.startRequest();
            CompositeData active=(CompositeData)monitoring.getAttribute(
                    metricsName,"Snapshot");
            System.out.println("duringActive="+active.get("inFlight"));
            state.completeRequest(true);
            CompositeData after=(CompositeData)monitoring.getAttribute(
                    metricsName,"Snapshot");
            System.out.println("after=requests:"+after.get("requestsTotal")
                    +",failed:"+after.get("failuresTotal")
                    +",active:"+after.get("inFlight"));

            long failures=(Long)monitoring.getAttribute(
                    metricsName,"FailuresTotal");
            System.out.println("failuresRead="+failures);
            MBeanInfo adminInfo=monitoring.getMBeanInfo(adminName);
            System.out.println("adminOperations="+adminInfo.getOperations().length);

            try {
                monitoring.invoke(adminName,"changeWindowSeconds",
                        new Object[]{0},new String[]{"int"});
                System.out.println("invalidRejected=false");
            } catch(RuntimeMBeanException e) {
                System.out.println("invalidRejected="
                    +(e.getCause() instanceof IllegalArgumentException));
            }
            System.out.println("windowAfterInvalid="+
                    monitoring.getAttribute(adminName,"WindowSeconds"));

            monitoring.invoke(adminName,"changeWindowSeconds",
                    new Object[]{120},new String[]{"int"});
            System.out.println("windowAfterValid="+
                    monitoring.getAttribute(adminName,"WindowSeconds"));
            CompositeData finalSnapshot=(CompositeData)monitoring.getAttribute(
                    metricsName,"Snapshot");
            System.out.println("snapshotWindow="+finalSnapshot.get("windowSeconds"));
            System.out.println("remoteConnectorOpened=false");
        } finally {
            server.unregisterMBean(adminName);
            server.unregisterMBean(metricsName);
        }
        System.out.println("unregistered="+
                (!server.isRegistered(metricsName) && !server.isRegistered(adminName)));
    }
}
~~~

### 8.2. How to compile and run

Use JDK 17 or newer. Save as **`MxBeanMetricsAndAdminDemo.java`** in an empty directory and run:

~~~bash
javac -encoding UTF-8 --release 17 MxBeanMetricsAndAdminDemo.java
java MxBeanMetricsAndAdminDemo
~~~

The JMX API belongs to **module `java.management`**, included in the JDK; running on the classpath needs no Maven/Gradle libraries. Under JPMS, an application module declares:

~~~java
// ILLUSTRATIVE SNIPPET module-info.java for a modular project.
module com.example.management {
    requires java.management;
}
~~~

**This example opens no JMX remote connector**, so no TLS/password/port configuration is needed; consequently it **does not test JMX principal permissions**. A local `MBeanServer` accurately tests MXBean mapping/validation behavior without expanding the attack surface.

### 8.3. Verified stdout results

~~~text
metricsRegistered=true
adminRegistered=true
metricsOperations=0
counterUnits=requests
counterKind=counter
before=requests:10,failed:2,active:3,window:60
duringActive=4
after=requests:11,failed:3,active:3
failuresRead=3
adminOperations=1
invalidRejected=true
windowAfterInvalid=60
windowAfterValid=120
snapshotWindow=120
remoteConnectorOpened=false
unregistered=true
~~~

**Compiled with `javac 24.0.2 --release 17`, executed on OpenJDK 24.0.2, and matched all 16 lines of output exactly.** Requires no HTTP server, database, remote JMX, or external dependencies. Temporary test files were cleaned up.

### 8.4. Detailed analysis of results

**Registration and metadata:**
- `metricsRegistered`/`adminRegistered` true: both `ObjectName`s exist.
- `metricsOperations=0`: the `Metrics` MXBean exposes getters only.
- `counterUnits=requests`: `DescriptorKey` `units` is reflected by JMX.
- `counterKind=counter`: `DescriptorKey` `metricType` is reflected by JMX.

**Counters and gauges:**
- Initially: 10 total requests, 2 failed, 3 in flight.
- On `startRequest`: `inFlight=4`, counters unchanged.
- On `completeRequest(true)`: `total=11`, `failed=3`, `inFlight=3`.
- Raw JMX `getAttribute` for `FailuresTotal` returns `Long` `3`.

**Operations and validation:**
- `adminOperations=1`: exposes `changeWindowSeconds`.
- `changeWindowSeconds(0)` is rejected, cause is `IllegalArgumentException`, window stays `60`.
- `changeWindowSeconds(120)` succeeds; both the admin bean getter and the metrics snapshot see `120`.

**Lifecycle:**
- `remoteConnectorOpened=false`: no remote port opened.
- `unregistered=true`: both beans are unregistered at program end.

### 8.5. Distinguishing what the example proves from what it does not prove

| What was verified | What was NOT verified |
| --- | --- |
| Both MXBeans register properly | Remote TLS/auth configuration |
| Counter/gauge/units metadata present | Collectors interpreting metadata properly |
| Immutable `Snapshot` has four fields | Consistency of arbitrary external data sources |
| Valid/invalid admin parameters | An observer role being denied `invoke` |
| `MBeanInfo` lists exact operation counts | Per-`ObjectName` ACLs |
| Local `MBeanServer` cleanup | RMI registry security |
| Java 17-compatible compilation | Production load/concurrency testing |

A local test is the first step to verify APIs and data structures. **Never use local test results to claim a remote JMX system is secure.**

### 8.6. Details to improve for production

- The demo registers the metrics bean before the admin bean, then enters `try/finally`. If registering the admin bean fails, the metrics bean would remain registered; production code needs startup rollback for **partial registration failures**.
- Long counters can overflow over extremely long runtimes at high rates; define epoch policies/monitoring.
- An instance resets counters on restart; expose process start time for collectors.
- Getters here read in-memory values; real systems may need bounded caches and sample timestamps.
- The config operation updates `AtomicReference` without auditing a principal, since there is no remote auth context.
- There is no real separate admin role in source; it must be enforced at the connector/server boundary.
- There is no rate limiting; budget for environments with multiple collectors.

---

## 9. Restricting JMX access: three layers of defense

### 9.1. Network and transport

Remote JMX over RMI exposes the JVM's management surface over the network. When enabling a remote connector, restrict:

- Authorized private/management networks only.
- Ingress/egress firewalls.
- TLS encryption and server identity verification.
- Client authentication/certificates where appropriate.
- Both the RMI registry and connector endpoint—not just a single port.
- Credential rotation, revocation, and expiration.
- Connection counts and timeouts.
- Never expose a JMX endpoint to the public Internet.

**Never disable authentication or TLS in production** just because JConsole is inconvenient to configure.

### 9.2. Authentication and Authorization

The ready-to-use JMX management agent supports basic policy using authentication and a role access file. Per the Oracle Java SE 26 Monitoring and Management Guide, typical levels are:

| Role/access | Basic behavior |
| --- | --- |
| `readonly` | Read MBean attributes, listen to notifications; cannot mutate |
| `readwrite` | Read/write attributes and invoke operations, within applicable policy scope |

This is a coarse-grained permission model. **`readwrite` can be broader than needed for an operator who should only invoke `WindowSeconds` changes**, so evaluate fine-grained authorization when least privilege is required.

A custom connector can use **`MBeanServerForwarder`** or an equivalent delegation layer to check `ObjectName`, operation, and principal; the implementation must guard every path—not just `invoke`, but also `setAttribute` and `register`/`unregister`.

### 9.3. Password files and current warnings

Oracle Java SE 26 explicitly notes that **file-based password authentication in the ready-to-use JMX agent stores passwords in cleartext and is considered suitable only for development**. In production, use secure login configurations, certificate-based client authentication, or a properly secured identity infrastructure.

In addition, the documentation warns of risks when clients fetch remote connector stubs from an **unsecured RMI registry**, even if part of the connection uses TLS. Never assume `ssl=true` alone protects every endpoint. Secure the registry, connector, credentials, and network boundary completely.

### 9.4. Desired fine-grained policy

~~~text
Observer:
  ALLOW getAttribute(metricsName, RequestsTotal)
  ALLOW getAttribute(metricsName, Snapshot)
  DENY invoke(adminName, changeWindowSeconds)
  DENY setAttribute
  DENY registerMBean, unregisterMBean

Window operator:
  ALLOW read metrics
  ALLOW invoke(adminName, changeWindowSeconds)
  DENY unrelated/destructive operations

Platform administrator:
  broader access with approved authentication, audit, TLS
~~~

This diagram shows **the policy you must configure and test**, not behavior that happens automatically just because domain names contain `metrics` or `admin`. If connector `readwrite` privileges are too coarse, the safer choice may be **not exposing dangerous operations over JMX at all**.

### 9.5. Three non-interchangeable checks

1. **Transport security**: outsiders cannot eavesdrop or spoof connections.
2. **Authorization**: which exact reads/calls the caller is permitted to perform.
3. **Business validation**: even for authorized callers, operations reject out-of-range or dangerous inputs.

A connector with TLS that grants `readwrite` to every operation remains risky; strict operation validation without auth remains risky; a `readonly` role does not eliminate redaction needs if attributes contain secrets.

### 9.6. Operation impact metadata is not an ACL

**`MBeanOperationInfo.getImpact()`** can return `ACTION`, `INFO`, `ACTION_INFO`, or `UNKNOWN`. That is descriptive metadata, **not access enforcement**. Likewise, `getOperations()` listing an operation does not mean a client is authorized to invoke it.

---

## 10. Designing and bounding management operations

### 10.1. Parameter bounds

For `changeWindowSeconds`, the demo accepts 10–3600. Production should test at least:

| Input | Expected |
| --- | --- |
| `-1` | Reject |
| `0` | Reject |
| `9` | Reject |
| `10` | Accept |
| `60` | Accept |
| `120` | Accept |
| `3600` | Accept |
| `3601` | Reject |
| Wrong Java signature | JMX lookup / `ReflectionException` |
| Unauthenticated/unauthorized | Deny before reaching implementation |
| Repeated `120` | Target state remains `120` |

The main program actually tested `0` and `120`. All other inputs form an **additional QA checklist**, not tests claimed as already run.

### 10.2. Idempotency and timeouts

An operation setting a config to a target value is generally safer than relative increments/decrements. If remote JMX times out, clients cannot assume the operation did not execute; read state back and define retry semantics to avoid duplicate mutations.

For operations with complex side effects, consider a `requestId`/idempotency key, job status polling, or an approval workflow instead of a synchronous call.

### 10.3. Auditing admin calls

An audit event can record:

~~~text
event=jmx_operation
principal=window-operator
objectName=demo.admin:type=Window,name=primary
operation=changeWindowSeconds
requestedWindowSeconds=120
result=success
durationMs=...
correlationId=...
~~~

This is a format example, **not program output**. Never log raw passwords, session tokens, PII, or arbitrary payloads. Denied attempts must also be audited along with conditions and verified caller identity.

### 10.4. Read-only monitoring does not mean public data

Even metric getters can leak:

- Accidental tokens or credentials.
- Sensitive hostnames, internal topologies, or socket addresses.
- User IDs in `ObjectName`s or Map keys.
- Business secrets via error messages.
- Transaction details leaked inside `Snapshot`.

Export only approved aggregates, control log retention, and enforce query allowlists/size limits.

### 10.5. Rate limiting monitoring and admin calls

Every `getAttribute` call executes application code. Even read-only, rapid polling from callers can create CPU/GC pressure. Bound collector frequency, getter latency, map sizes, and concurrent connections.

For admin operations, add operation-specific concurrency controls, such as permitting only one active reconfiguration at a time with cancellation/rollback and timeouts.

---

## 11. Testing metrics and schemas

### 11.1. Metric semantics unit tests

| Case | Expected |
| --- | --- |
| Initial state | `requests=10`, `failed=2`, `active=3` |
| `startRequest` | `active=4`, counters unchanged |
| `completeRequest(true)` | `requests=11`, `failed=3`, `active=3` |
| `completeRequest(false)` | `requests` increments, `failures` unchanged |
| No active request to complete | Fails without driving `active` negative |
| Concurrent updates | No lost increments |
| Atomic snapshot read | Single-record invariants hold |
| Process reset | Collector detects epoch change |
| Counter overflow | Defined policy, no surprise negative values |
| `getSnapshot` under load | Latency/size stay within budget |

Avoid writing tests dependent on non-deterministic thread scheduling. For concurrency tests, use `CountDownLatch` and assert total increments rather than log ordering.

### 11.2. Metadata tests

- Verify `RequestMetrics` is recognized by MXBean introspection.
- Verify **`RequestsTotal`** is a read-only attribute.
- Verify **`metricsOperations=0`** per the fixture.
- Verify descriptor fields **`units=requests`** and **`metricType=counter`**.
- Verify **`InFlight`** has `kind=gauge`.
- Verify `Snapshot` returns **`CompositeData`** with four items.
- Verify no attribute carries secrets.
- Verify attribute names/types/units maintain compatibility across versions.

### 11.3. Operation tests

- Invalid input: throws exception and state stays unchanged.
- Valid input: updates state.
- Repeating the same target: final state stays unchanged.
- Wrong method name or signature: clear semantic error.
- Invoking after unregister: **`InstanceNotFoundException`**.
- Duplicate `ObjectName` registration: **`InstanceAlreadyExistsException`**.
- Failure registering second bean: rolls back first bean.
- Two operators racing: no lost or corrupted state per contract.
- Long-running operation timeout: leaves no orphan state.
- Audit includes principal, operation name, and outcome.

### 11.4. Mandatory security tests when a remote connector is enabled

In an **isolated test environment**:

1. Observer principal can read authorized metric attributes.
2. Observer **cannot invoke** admin operations.
3. Observer cannot write writable attributes if any exist.
4. Operator can invoke allowlisted operations.
5. Operator cannot invoke unrelated destructive operations.
6. Unauthenticated users cannot connect to the remote connector.
7. TLS handshake with invalid certificate/hostname is rejected.
8. Firewalls block management endpoints from unauthorized external networks.
9. RMI registry is hardened against spoofing/stub retrieval attacks per config.
10. Denied access generates appropriate audit records without leaking passwords.
11. Invalid operation input from an authorized admin is still rejected by business validation.
12. When a connection drops mid-operation, the client does not retry blindly.

**The Java 17+ example does not execute these security tests.** It verifies APIs and logic, not remote JMX security.

### 11.5. Schema compatibility tests

Even without domain classes, a generic client depends on item names and types. Renaming `Snapshot.requestsTotal` to `Snapshot.completed` breaks older clients. Therefore:

- Avoid silently renaming types or attribute names.
- Never switch units from ms to seconds while keeping the same name.
- Add fields only in backward-compatible ways.
- Version `ObjectName`s/interfaces for breaking changes.
- Test Java 17 clients against the production runtime.
- Test enum/String conversions and nullability.
- Compare critical `MBeanInfo` fields rather than full `toString()` dumps that vary in minor metadata.

---

## 12. Concurrency and MXBean lifecycle

### 12.1. Getters can be invoked concurrently

A JMX connector may serve multiple collectors/callers simultaneously. Getters must be safe under concurrent reads. The demo uses **`AtomicReference<Snapshot>`**. For complex data, use immutable publication or proper synchronization.

Never return a mutable `Map` still being mutated by internal services while JMX serializes it; construct a bounded immutable snapshot instead.

### 12.2. Registration/unregistration lifecycle

Services should register MBeans once the component starts cleanly and unregister on shutdown. **`ObjectName`** must follow a stable convention avoiding collisions with other MBeans.

~~~java
// ILLUSTRATIVE SNIPPET:
ObjectName name = new ObjectName(
        "demo.metrics:type=Requests,name=primary");
server.registerMBean(new Metrics(state), name);
try {
    // Workload lifecycle.
} finally {
    server.unregisterMBean(name);
}
~~~

When registering multiple beans, handle **partial startup failures**. Never leave the first bean registered if a subsequent bean fails to register and component startup rolls back.

### 12.3. Clients should not assume eternal registry state

An MBean can be unregistered/re-registered between **`queryNames`**, **`getMBeanInfo`**, and **`getAttribute`**. Callers must handle `InstanceNotFoundException` or schema mismatches, using bounded retry/backoff where suitable. Cached metadata may need refreshing after redeploys.

### 12.4. Each JVM is a separate metric scope

Two JVMs sharing the same `ObjectName` do not share metrics; each instance maintains its own counters. Cluster dashboards must tag instance identity/epoch, recognize restarts, and aggregate appropriately.

~~~text
JVM A: RequestsTotal=100
JVM B: RequestsTotal=70

If definitions and windows align, sum can = 170.
However, a replicated queue's gauge must not be blindly summed.
~~~

OS/container networking and JMX connector exposure must also be scoped per instance. You do not need to open remote JMX on every pod just to collect metrics; a local exporter/collector matching the platform's security model is often preferable.

### 12.5. Availability of the main application outweighs the dashboard

A failing monitoring getter must never crash request processing in the main service. A failing MXBean admin operation must never leave half-applied configuration. If management endpoints fail, core application logic needs proper failure isolation. Apply timeouts, circuit breakers, or contextual caches if a getter must query remote data.

---

## 13. Anti-patterns and remedies

| Mistake | Risk | Proper approach |
| --- | --- | --- |
| Exporting all service getters | Leaks secrets/PII | Minimal public management contract |
| Frequently decrementing counters | Broken rates | Use gauges or explicit reset contracts |
| Using gauges as totals | Wrong diagnostics | Pick the right metric type |
| Computing 5-minute error ratio from lifetime totals | Misleading | Windowed deltas |
| Omitting units | Dashboards confuse ms vs. s | Descriptors and docs |
| Assuming `DescriptorKey` enforces metric behavior | No runtime enforcement | Tests and business semantics |
| Reading separate Atomics as one transaction | Skewed snapshots | Immutable snapshot |
| Side effects inside CAS lambdas | Duplicate side effects | Pure update functions |
| Creating an MBean per user/request | Cardinality/PII explosion | Aggregation/quotas |
| Getter running slow DB queries | Collector stalls service | Cached/bounded getters |
| Unvalidated operation parameters | Dangerous configurations | Bounds validation |
| Admin operations without audit logs | No traceability | Audit + principal |
| Retrying non-idempotent operations | Double side effects | Set-target / status check |
| Separating metrics/admin assuming read-only access | Authorization bypass | Connector access controls |
| Using operation impact metadata as an ACL | Unauthorized invoke | Real authorization |
| Opening remote JMX publicly | Large attack surface | Private network + TLS/auth |
| Unsecured RMI registry | Stub/credential risk | Hardened registry/connector |
| Cleartext JMX password files in production | Password exposure | Secure login / certificates |
| Overly broad `readwrite` roles | Violates least privilege | Fine-grained authorization |
| Exposing tokens/PII in JMX attributes | Sensitive data leakage | Aggregates/redaction |
| Never testing denied invocations | False confidence | Negative role tests |
| Not unregistering MBeans | Leaks / stale registry | Lifecycle cleanup |
| Partial registration failure | Leaked MBean | Registration rollback |
| Casting raw `getAttribute` to wrong OpenType | `ClassCastException` | `CompositeData`/`OpenType` |
| Changing metric names/types/units without versioning | Broken dashboards | Compatibility tests |
| Not testing restarts | Negative deltas | Process epoch metrics |
| MBean getter returning oversized Maps | OOM / GC pressure | Bounded snapshots |

---

## 14. Practice exercises

1. Run the program and explain why `metricsOperations=0` and `adminOperations=1`.
2. Inspect the descriptor of `InFlight` and assert `metricType=gauge`.
3. Add `long BytesProcessedTotal` with unit `bytes` and type `counter`.
4. Add a `QueueDepth` gauge and make it rise and fall during simulation.
5. Add `processStartEpochMillis` to signal counter resets.
6. Add a sample timestamp and measure `Snapshot` staleness.
7. Implement `errorRatio` for the same sample window, handling denominator `0`.
8. Design a bounded latency histogram and expose `P95LatencyMillis`.
9. Test `completeRequest(false)` and verify `FailuresTotal` does not increment.
10. Test `completeRequest` when `inFlight=0` and verify rejection.
11. Dispatch 1,000 concurrent updates and assert counters lose zero increments.
12. Test `window=9`, `10`, `3600`, and `3601`, verifying state invariants.
13. Replace `changeWindowSeconds` with a setter and observe writable attribute behavior.
14. Inspect `MBeanInfo` and confirm `Metrics` exposes zero operations.
15. Read `CompositeData` `Snapshot` from a generic client lacking the server record class.
16. Rename a record component and write a schema compatibility test.
17. Add a CPU-heavy metrics getter in a sandbox and measure polling overhead.
18. Implement a mock collector with rate limiting and backoff.
19. Simulate a partial registration failure and implement rollback.
20. Unregister an MBean, then call `getAttribute` to handle `InstanceNotFoundException`.
21. Create a non-idempotent operation and add an idempotency key.
22. Test invoking with an incorrect method signature over JMX `invoke`.
23. Design a policy allowing `observer` to read metrics only and `operator` to invoke only `changeWindowSeconds`.
24. Stand up a secured remote connector in a test environment and confirm `observer` is denied on `invoke`.
25. Test TLS/hostname verification and RMI registry policies.
26. Emit audit logs for valid, invalid, and denied operations without credentials.
27. Write a threat model for remote JMX inside a container/private network.
28. Build a collector that detects counter resets after restarts.
29. Test aggregating instances A and B without blindly summing gauges of replicated resources.
30. Compare MXBeans against OpenTelemetry/Prometheus exporters under high-metric-volume workloads.

---

## 15. Production checklist

- [ ] Public MXBean interface follows naming convention or `@MXBean` annotation.
- [ ] Management API exposes only genuinely needed values and operations.
- [ ] Counters, gauges, and derived statistics are properly classified.
- [ ] Every metric documents name, type, unit, scope, update cadence, and reset semantics.
- [ ] Descriptor metadata is never mistaken for runtime validation.
- [ ] Counters never decrement unintentionally; gauges never go negative when prohibited by contract.
- [ ] Immutable snapshots are used when cross-field consistency is required.
- [ ] CAS update lambdas contain zero side effects.
- [ ] High cardinality and unbounded maps/lists are avoided.
- [ ] Getters are lightweight, bounded, and side-effect-free.
- [ ] Latency/CPU/GC budgets are defined for polling.
- [ ] Metrics and admin operations are separated by responsibility.
- [ ] Separate `ObjectName`s are never assumed to provide authorization.
- [ ] Admin operations enforce min/max bounds, preconditions, and timeouts.
- [ ] Operations define idempotency, retry, audit, and rollback plans.
- [ ] Invoke/write privileges are granted only to authorized principals.
- [ ] Fine-grained connector/server authorization is used when least privilege is required.
- [ ] `MBeanOperationInfo` impact metadata is never used as an ACL.
- [ ] Remote JMX is restricted to authorized management networks.
- [ ] TLS/authentication and RMI registry security are configured and verified.
- [ ] TLS/auth is never disabled in production.
- [ ] Cleartext password files are never used as production secret stores.
- [ ] Metric attributes never expose secrets, PII, or raw tokens.
- [ ] Tests verify `observer` role cannot invoke operations.
- [ ] Tests verify `operator` cannot invoke unrelated destructive operations.
- [ ] Tests cover valid/invalid parameters and unchanged state upon rejection.
- [ ] Tests cover concurrency, stale snapshots, restarts, and overflow.
- [ ] Schema versioning and compatibility tests are in place.
- [ ] Register/unregister lifecycle and partial failure cleanup are implemented.
- [ ] Local Java API tests are kept distinct from remote security integration tests.
- [ ] Uses APIs supported on Java 17+.

## Conclusion

Proper MXBean design begins with three questions: **what do the metrics mean, what impact do the operations have, and who is authorized to access them?** Metrics require explicit units, scopes, counter/gauge classifications, and reset/sampling policies. When multiple fields must align, publish an immutable snapshot across a synchronized boundary. Operations must validate inputs, bound side effects, and carry audit/idempotency plans.

**Separating `Metrics` MXBeans and `Admin` MXBeans only divides the software contract—it does not provide security.** Authorization must be enforced at the JMX connector/server access layer. Remote JMX demands private networks, TLS, authentication, least privilege, RMI registry protection, and negative authorization tests.

The Java 17+ example verified counters/gauges, `DescriptorKey` metadata, immutable `CompositeData` snapshots, operation validation, and unregistration lifecycles with **16 exact lines of output**. Pair these functional tests with dedicated security integration tests before enabling real management access.

**Current authoritative documentation and standards:**

- [MXBean — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MXBean.html)
- [MXBean — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/javax/management/MXBean.html)
- [DescriptorKey — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/DescriptorKey.html)
- [Descriptor — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/Descriptor.html)
- [MBeanAttributeInfo — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MBeanAttributeInfo.html)
- [MBeanOperationInfo — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MBeanOperationInfo.html)
- [MBeanInfo — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MBeanInfo.html)
- [MBeanServer — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MBeanServer.html)
- [MBeanServerConnection — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MBeanServerConnection.html)
- [MBeanServerForwarder — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/remote/MBeanServerForwarder.html)
- [CompositeData — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/CompositeData.html)
- [Java SE 26 Monitoring and Management Guide](https://docs.oracle.com/en/java/javase/26/management/java-se-monitoring-and-management-guide.pdf)