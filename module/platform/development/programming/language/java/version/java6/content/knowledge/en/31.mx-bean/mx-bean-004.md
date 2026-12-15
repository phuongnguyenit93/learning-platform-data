# MXBean: CompositeData, TabularData, and Result Structures

## Objectives

When reading Java management data over JMX, you may notice an MXBean Java method returning `MemoryUsage`, a `record`, `Map<String, Integer>`, or `List<String>`, yet calling **`MBeanServer.getAttribute(...)`** returns **`CompositeData`**, **`TabularData`**, or an **array**. This is **not a casting bug**: MXBean intentionally converts Java types into **JMX Open Data Types** so clients without the application's custom model classes can still read the data.

This lesson answers directly: **how are `CompositeData` and `TabularData` structured, and how do you read, inspect, construct, and convert MXBean result structures back?**

After this lesson, you will be able to:

1. Distinguish **Java type**, **OpenType** (schema), and **open-data value** (actual data) in MXBeans.
2. Read a `CompositeData` using `get(String)`/`getAll(String[])`, discover fields via `getCompositeType().keySet()`, and understand `CompositeType.getType(...)`.
3. Read a `TabularData` using `getTabularType()`, `getIndexNames()`, `getRowType()`, `size()`, `get(Object[])`, and `values()`.
4. Understand the **`Map<K,V> → TabularData`** mapping: a table of `{key, value}` rows, each row being a `CompositeData`, with default map index `key`.
5. Read **nested** values: `Map<String, Snapshot>` becomes a table whose `value` field on each row is itself a `CompositeData`.
6. Understand mappings for `record`, JavaBean getters, enums, `List`, `Set`, arrays, and the difference between OpenData interfaces and support implementations.
7. Compare **raw `MBeanServer`** with **typed `JMX.newMXBeanProxy`**: the same MXBean viewed through two different layers.
8. Use `CompositeDataSupport`, `CompositeType`, `TabularDataSupport`, and `TabularType` to build a schema-valid Open Data result.
9. Catch errors for **missing fields**, **wrong index types**, and **duplicate indices**, and protect schema compatibility during upgrades.
10. Read a real built-in JVM MXBean: `java.lang:type=Memory`, attribute `HeapMemoryUsage`, converting `CompositeData` back to `MemoryUsage.from(...)`.
11. Run a Java 17+ example **compiled with `javac --release 17` and actually executed on OpenJDK 24**, with **50/50 assertions PASS** and exact stdout.
12. Understand safety boundaries: local/remote JMX, sensitive management data, payload size, snapshot consistency, and version compatibility.

**Special Note:** Only current, applicable knowledge is covered. `MXBean`, `CompositeData`, `TabularData`, and Open MBean types reside in the **`java.management`** module and remain documented in Oracle Java SE/JDK 26. The example uses **Java 17+ records**, `JMX.newMXBeanProxy`, and modern practices; it does not use internal `sun.*` APIs, does not recommend unauthenticated remote JMX, and does not rely on legacy examples requiring Java serialization of model classes to read results.

## 1. Why does MXBean convert Java objects into Open Data?

A Standard MBean can require the client to know an application-defined Java class to decode results. MXBean establishes a **management contract less coupled to model classes**: across the JMX layer, values are mapped to standard open types provided by the Java library.

```text
Java Application                      MBeanServer / JMX                 Client
-----------------                    -----------------                 ----------------
record Snapshot(...)                  CompositeData                     Generic JMX viewer
Map<String,Integer>                   TabularData                       Open Data script
List<String>                          String[]                          Remote JMX connector
State.READY                           "READY"
        |                                  ^
        +----- MXBean type mapping -------+
                                           \
                                            +---- JMX.newMXBeanProxy(...) ---->
                                                  Snapshot / Map / List / State
                                                  (reconstructed)
```

This is a conceptual diagram of **mappings**; it does not mean every JMX tool automatically supports arbitrary application-specific Java classes. A client using **raw Open Data** does not need the `Snapshot` class; a client using a **typed MXBean proxy** must have the interface and declared Java types if it expects the reconstructed types back.

`CompositeData` and `TabularData` are **Open MBean interfaces**. They represent management data, **not** JSON/BSON/SQL by default. Do not assume JMX automatically serializes any arbitrary object or turns a map directly into a `java.util.Map` at the raw layer.

### 1.1. Three layers of an MXBean value

| Layer | Example | Purpose |
| --- | --- | --- |
| Java declaration | `Snapshot getSnapshot()` | API that application/proxy code uses |
| OpenType schema | `CompositeType` with items `service`, `requests`, `healthy` | Describes field names and valid types for client discovery |
| Open-data value | `CompositeData` with `service="rental"`, `requests=14L`, `healthy=true` | Actual value returned by `getAttribute` |
| Typed proxy result | `new Snapshot("rental",14L,true)` | Result after MXBean proxy reconstructs the Java type |

Do not confuse **`CompositeType`** (schema) with **`CompositeData`** (value). Similarly, **`TabularType`** describes the table shape, whereas **`TabularData`** holds the rows.

### 1.2. Result structures can be nested

```text
CompositeData("Snapshot")
  CompositeType
    healthy   -> SimpleType.BOOLEAN
    requests  -> SimpleType.LONG
    service   -> SimpleType.STRING
  Values
    healthy   -> true
    requests  -> 14L
    service   -> "rental"

TabularData("Map<String,Integer>")
  TabularType
    rowType: CompositeType(key:String, value:Integer)
    indexNames: ["key"]
  Rows:
    {key="ok",     value=12}
    {key="errors", value=2}
```

The item names in `CompositeType.keySet()` form a set of names. Do not rely on ordering when iterating fields; if ordered display is required, the application must select and sort the order explicitly.

## 2. Important Open MBean classes

| Category | Class/interface | Question it answers |
| --- | --- | --- |
| Base schema | `OpenType<?>` | What open type does the value have? |
| Scalar schema | `SimpleType.STRING`, `INTEGER`, `LONG`, `BOOLEAN` | Which simple type is a scalar value? |
| Array schema | `ArrayType<?>` | How many dimensions, and what element OpenType? |
| Composite schema | `CompositeType` | What item names and types exist? |
| Composite value | `CompositeData` | What value does this item currently hold? |
| Composite implementation | `CompositeDataSupport` | Construct a `CompositeData` from schema + values |
| Table schema | `TabularType` | What is the `rowType`, and which `indexNames` serve as keys? |
| Table value | `TabularData` | Rows and lookup by index |
| Table implementation | `TabularDataSupport` | Table supporting `put/get/size`, validating row/index |
| JMX proxy | `JMX.newMXBeanProxy` | Convert Open Data ↔ interface Java types |
| Server metadata | `MBeanInfo`, `MBeanAttributeInfo` | Attribute/operation names and types advertised via JMX |
| Built-in MXBeans | `MemoryMXBean`, `ThreadMXBean`, ... | Real JVM data inspectable via JMX |

All of these JMX classes live in the **`java.management` module**. On Java 17+, no extra libraries or internal `com.sun.*` access are needed to work with Open MBean data. Java platform MXBeans may use implementation-specific extensions internally, but this lesson relies solely on current public APIs.

## 3. MXBean mapping rules: which OpenType does each Java type become?

The Oracle Javadoc for `javax.management.MXBean` provides the complete type mapping table. Essential rules:

| Java type in MXBean | OpenType / open data | Points to remember |
| --- | --- | --- |
| `int` / `Integer` | `SimpleType.INTEGER` / `Integer` | Java primitives are boxed at the JMX object layer |
| `long` / `Long` | `SimpleType.LONG` / `Long` | Check for `Long`, do not cast to `Integer` |
| `boolean` / `Boolean` | `SimpleType.BOOLEAN` / `Boolean` | Boolean is an open value |
| `String` | `SimpleType.STRING` / `String` | No composite wrapper needed |
| `ObjectName` | `SimpleType.OBJECTNAME` / `ObjectName` | Standard JMX name |
| `enum State` | `SimpleType.STRING` / `String` | `State.READY` becomes `"READY"` |
| `String[]` | `ArrayType` / `String[]` | Array mapping |
| `List<String>` | `ArrayType` / `String[]` | Collections map to arrays, not raw `List` |
| `Set<E>`, `SortedSet<E>` | `ArrayType` / array | Subject to ordering constraints and reconstruction semantics |
| `record Snapshot(...)` | `CompositeType` / `CompositeData` | Item names match record components |
| Java class with valid getters | `CompositeType` / `CompositeData` | All relevant getters must be convertible |
| `Map<String,Integer>` | `TabularType` / `TabularData` | Each entry is `CompositeData` `{key,value}` |
| `Map<String,Snapshot>` | `TabularType` / `TabularData` nesting `CompositeData` | The `value` field is composite |
| `Snapshot[]` | `ArrayType` / `CompositeData[]` | Each element maps to a composite |
| Another MXBean interface | `SimpleType.OBJECTNAME` / `ObjectName` | Maps reference to registered MXBean |

There is **no** default mapping for arbitrary `Object`, cyclic object graphs, streams, sockets, threads, or generic collections with indeterminate OpenTypes. Collections require mappable generic element/key/value types. If unconvertible, MXBean registration or mapping calls may fail.

### 3.1. Maps become tables by a very specific rule

For `Map<K,V>`, the MXBean spec defines a row type with **exactly two items**, `key` and `value`. Each item has OpenType `opentype(K)` and `opentype(V)` respectively. **`indexNames` is `["key"]`** — serving as the table's unique key.

```text
Map<String,Integer>
  "ok"     -> 12
  "errors" ->  2
           |
           v
TabularType(rowType = CompositeType(key:String,value:Integer),
            indexNames = ["key"])
           |
           v
TabularData rows:
  CompositeData{key="ok",value=12}
  CompositeData{key="errors",value=2}
```

This is the **MXBean Map** mapping. When you create a custom `TabularType` via constructor, `indexNames` **does not have to be** `key`; you may define one or more item names as the index matching your schema.

### 3.2. Records map without JavaBean getters

A Java record:

```java
public record Snapshot(String service, long requests, boolean healthy) {}
```

has record components `service`, `requests`, `healthy`, so the OpenType contains those three items with `SimpleType.STRING`, `SimpleType.LONG`, `SimpleType.BOOLEAN`. Java 17+ provides records, and the Oracle Java SE 26 MXBean spec allows mapping records without `@ConstructorParameters` on the canonical constructor. When a proxy converts `CompositeData` back to `Snapshot`, the canonical constructor is invoked if all required fields are present.

Do not write JavaBean `getService()` code just because older examples predated records. Still, not every record is convertible: its components must have valid OpenTypes, and an empty record is not convertible per the MXBean spec.

### 3.3. JavaBeans-style classes remain supported

A regular class with a public getter `getOwner()` gets item name `owner` in `CompositeType`, lowercased per MXBean mapping rules. If the client needs to convert `CompositeData` back into an object, the class must be **reconstructible**: using static `from(CompositeData)`, a public constructor with `@javax.management.ConstructorParameters`, or a public no-arg constructor with matching setters for the getters. Additional reconstruction paths are defined in the Javadoc.

**Never** assume a class with getters can always be converted back via a typed proxy: converting *Java object → CompositeData* and reconstructing *CompositeData → Java object* are two distinct directions. In this Java 17+ lesson, records are used for clear round-trip demonstration.

### 3.4. Collection mapping does not preserve arbitrary concrete implementations

`List<E>` maps to a corresponding OpenData array; the typed proxy reconstructs it as `ArrayList<E>` per the spec. `Map<K,V>` typically becomes `HashMap<K,V>` on reconstruction; `SortedMap` has `Comparable`/comparator constraints. Do not assert that a `LinkedHashMap` preserves insertion order after JMX mapping, or that `List.of(...)` stays immutable.

The runnable test verifies **contents** and **correct types**, without tying test assertions to the iteration order of `Map` or `TabularData`.

## 4. Reading `CompositeData` and inspecting `CompositeType`

### 4.1. Basic API

`CompositeData` provides `getCompositeType()`, `get(String)`, `getAll(String[])`, `containsKey(String)`, `containsValue(Object)`, and `values()`. A safe reading approach:

```java
CompositeData data =
        (CompositeData) mbeanServer.getAttribute(name, "Snapshot");

CompositeType type = data.getCompositeType();
for (String item : type.keySet()) {
    OpenType<?> itemType = type.getType(item);
    Object value = data.get(item);
    System.out.println(item + ": " + itemType.getTypeName() + " = " + value);
}
```

This is an **integration snippet**, requiring `MBeanServer mbeanServer`, `ObjectName name`, imports, and an MXBean with a `Snapshot` attribute. It reads the schema **from the actual result**, rather than assuming every version has the exact same three fields.

### 4.2. Use item names, not blind positional arrays

`getAll(new String[] {"requests","service"})` returns values **in the same order as the supplied names**. If real code needs to construct a DTO, use explicit item names:

```java
if (data.containsKey("requests")
        && data.getCompositeType().getType("requests").equals(SimpleType.LONG)) {
    long requests = (Long) data.get("requests");
}
```

This is a snippet. `(Long)` corresponds to `SimpleType.LONG`, not primitive Java reflection. If a field does not exist, `get("missing")` throws **`InvalidKeyException`**, whereas `containsKey("missing")` returns `false`. `get(null)` and `get("")` are not valid lookups.

### 4.3. Distinguish the Type and Data objects

- `CompositeType.keySet()`: list of item names **per the schema**.
- `CompositeType.getType("requests")`: the `OpenType` of the item.
- `CompositeType.isValue(data)`: checks whether `data` is a valid instance of the type.
- `CompositeData.get("requests")`: retrieves the actual value.
- `CompositeData.containsKey("requests")`: whether the item is defined in `data`.
- `CompositeData.getAll(String[])`: reads multiple items in your chosen order.

Some implementations may return items containing nested `CompositeData` or `TabularData`. Never call `toString()` and parse it with regex to extract fields; access the schema and typed values directly.

### 4.4. Built-in JVM example: `HeapMemoryUsage`

`MemoryMXBean.getHeapMemoryUsage()` returns a Java `MemoryUsage`. Over raw JMX `MBeanServer.getAttribute(new ObjectName("java.lang:type=Memory"), "HeapMemoryUsage")`, the result is `CompositeData`. Standard `MemoryUsage` fields are `init`, `used`, `committed`, and `max`.

```java
MBeanServer platform = ManagementFactory.getPlatformMBeanServer();
ObjectName memoryName =
        new ObjectName(ManagementFactory.MEMORY_MXBEAN_NAME);
CompositeData heap = (CompositeData)
        platform.getAttribute(memoryName, "HeapMemoryUsage");

long usedBytes = (Long) heap.get("used");
MemoryUsage usage = MemoryUsage.from(heap);
System.out.println(usage.getUsed() == usedBytes);
```

This is a snippet requiring imports. Byte counts are **dynamic**, so fixed byte values cannot be asserted across all JVMs; only assert `used ≥ 0` and `committed ≥ used` in the complete example.

### 4.5. Snapshot consistency does not come from `OpenType`

A `CompositeData` can represent **a single getter call** on the application, grouping multiple metrics in one response. However, MXBean mapping **does not automatically add transactions or atomic snapshots**. If the getter reads multiple unsynchronized counters, the values may still be inconsistent. You must design the snapshot object/getter with appropriate synchronization or sampling mechanisms.

## 5. Reading `TabularData`: rows, index, and lookup

### 5.1. Distinguishing `TabularType` and `TabularData`

`TabularType` contains a **row type** (`CompositeType`) and **index names** (list of row items used as keys). `TabularData` holds multiple rows, each a `CompositeData`.

```java
TabularData table =
        (TabularData) mbeanServer.getAttribute(name, "Counters");

TabularType schema = table.getTabularType();
CompositeType rowType = schema.getRowType();
System.out.println(schema.getIndexNames());
System.out.println(rowType.keySet());
System.out.println(table.size());
```

This is a snippet with context. For `Map<String,Integer>`, `schema.getIndexNames()` is a list containing `"key"`, while `rowType.keySet()` contains `"key"` and `"value"`.

### 5.2. Index lookup takes `Object[]` — not a `String` directly

`TabularData.get(Object[] key)` requires an **array of key values**, one element per index name, matching the OpenType. For a Map table:

```java
CompositeData row = table.get(new Object[]{"ok"});
if (row != null) {
    String key = (String) row.get("key");
    Integer value = (Integer) row.get("value");
}
```

This is a snippet. If index `"ok"` is absent, `get(new Object[]{"missing"})` returns `null`. If the key has the **wrong type**, e.g., `new Object[]{123}` when a `String` is expected, `get` can throw `InvalidKeyException` per contract; do not assume all invalid inputs behave like not-found.

### 5.3. `indexNames` is not row ordering

- `table.getTabularType().getIndexNames()` specifies **which fields identify a row**.
- `table.keySet()` is the **set of index values**, represented per Javadoc as a set containing lists; do not cast each key to `Object[]`.
- `table.values()` is the collection of `CompositeData` rows; iteration order **is not an API contract for business logic**.
- `table.calculateIndex(row)` returns the `Object[]` index computed from a row.
- `table.containsKey(Object[])` checks if a row with that index exists.
- `table.size()` returns the row count.

Never use `table.toString()` as a protocol. For critical tabular results, inspect the schema and use direct index lookup; if stable output is needed, collect rows into an explicitly sorted data structure.

### 5.4. Nested `TabularData`: Map whose value is a record

`Map<String,Snapshot>` becomes `TabularData`; each row has `key:String` and `value:CompositeData`. Reading one element:

```java
TabularData byService =
        (TabularData) mbeanServer.getAttribute(name, "ByService");
CompositeData jobsRow = byService.get(new Object[]{"jobs"});
CompositeData jobs = (CompositeData) jobsRow.get("value");

String service = (String) jobs.get("service");
long requests = (Long) jobs.get("requests");
boolean healthy = (Boolean) jobs.get("healthy");
```

This is a snippet. Do not cast `jobsRow.get("value")` directly to Java `Snapshot` when reading via raw JMX; use a typed proxy or explicit conversion to obtain the Java record.

### 5.5. Duplicate index and schema mismatch errors

`TabularDataSupport.put(row)` validates row type and index uniqueness. If an index already exists and a new/identical row is added, it throws **`KeyAlreadyExistsException`**. If a row does not conform to `TabularType`, it may throw **`InvalidOpenTypeException`**. Never assume “TabularData works like HashMap so putting the same key overwrites”: in `TabularDataSupport.put`, duplicate indices are **rejected**.

### 5.6. Tables do not support pagination by default

`TabularData` is an open data structure in a single JMX response. A JMX getter returning the entire table can be large and consume significant heap/network/time remotely. For large datasets, design bounded/filtered methods or a dedicated metrics API; do not treat `TabularData` as a paginated SQL cursor.

## 6. Difference between raw `MBeanServer` and typed MXBean proxy

### 6.1. Raw JMX client

`MBeanServer` or `MBeanServerConnection` sees **Open Data**:

```java
Object rawSnapshot = server.getAttribute(name, "Snapshot");
Object rawCounters = server.getAttribute(name, "Counters");

CompositeData snapshot = (CompositeData) rawSnapshot;
TabularData counters = (TabularData) rawCounters;
```

These snippets require valid `server` and `name`. This is how generic JMX clients, monitoring consoles, scripts, and remote viewers without `Snapshot.class` operate.

### 6.2. Typed proxy restores Java types

```java
DashboardMXBean proxy =
        JMX.newMXBeanProxy(server, name, DashboardMXBean.class);

Snapshot snapshot = proxy.getSnapshot();
Map<String, Integer> counters = proxy.getCounters();
```

This is a snippet using `DashboardMXBean` from the complete example. **The proxy does not return raw `CompositeData` here** because it applies MXBean mapping automatically and requires the typed interface/model classes. For records, the proxy invokes the canonical constructor; for Map/List/enum, it performs inverse mapping per the spec.

### 6.3. Raw `invoke` accepts OpenData argument types

When an interface declares operation `Snapshot echo(Snapshot input)`, calling `proxy.echo(new Snapshot(...))` converts inputs/outputs to Open Data automatically. With the raw server API:

```java
CompositeData answer = (CompositeData) server.invoke(
    name, "echo",
    new Object[]{snapshot},
    new String[]{CompositeData.class.getName()});
```

This snippet requires `server`, `name`, and `CompositeData snapshot`; the signature **must match the Open Data type** of the operation—do not assume `Snapshot.class.getName()` matches a raw MXBean operation. The runnable example exercises both raw `invoke` and the typed proxy.

### 6.4. Using `MBeanInfo` to determine raw result types

`server.getMBeanInfo(name)` returns attribute/operation metadata. For `Snapshot`/`Counters`, raw attribute types are `javax.management.openmbean.CompositeData` and `javax.management.openmbean.TabularData` respectively. Open MBean descriptors can carry `openType` and `originalType`; production clients should inspect provided metadata rather than guessing from getter names.

```java
MBeanInfo info = server.getMBeanInfo(name);
for (var attribute : info.getAttributes()) {
    System.out.println(attribute.getName() + ": " + attribute.getType());
}
```

This is a snippet. For generic clients, field names and type contracts matter more than guessing the original server-side class.

## 7. Constructing `CompositeDataSupport` and `TabularDataSupport` manually

You are not forced to rely on automatic MXBean mapping to build Open Data. The support classes allow constructing schema-validated structures directly.

### 7.1. Defining `CompositeType`

```java
CompositeType rowType = new CompositeType(
    "MetricRow", "MetricRow",
    new String[]{"name", "count"},
    new String[]{"Metric name", "Metric count"},
    new OpenType<?>[]{SimpleType.STRING, SimpleType.INTEGER}
);
```

`typeName` identifies the schema, `description` describes it, `itemNames` names the fields, `itemDescriptions` explains them, and `itemTypes` must correspond to each item. A `CompositeType` holds no concrete data.

### 7.2. Creating `CompositeDataSupport`

```java
CompositeDataSupport row = new CompositeDataSupport(
    rowType,
    new String[]{"name", "count"},
    new Object[]{"alpha", 4}
);
```

This creates a value with `name="alpha"` and `count=Integer(4)`. The constructor validates that item names and values match the `CompositeType`; missing required items or wrong types fail. A `CompositeDataSupport` is not a Java `record Snapshot`: it is an Open Data representation readable by external tools without model classes.

### 7.3. Defining `TabularType` and building a table

```java
TabularType tableType = new TabularType(
    "MetricTable", "MetricTable", rowType,
    new String[]{"name"}
);
TabularDataSupport table = new TabularDataSupport(tableType);
table.put(row);
CompositeData selected = table.get(new Object[]{"alpha"});
```

This example uses `name` as the index instead of `key` because we **defined** the `TabularType` ourselves. With MXBean `Map<K,V>`, the default index remains `key`. After `put`, `table.get(new Object[]{"alpha"})` returns the row. Calling `table.put(row)` a second time with the same index throws `KeyAlreadyExistsException`.

### 7.4. When to construct manually?

- Writing a custom Open MBean / `DynamicMBean` exposing explicit schema metadata.
- Producing an Open Data response from a monitoring subsystem lacking corresponding model classes.
- Testing type validation, duplicate indices, or consumption by generic JMX clients.
- Translating data manually to match a known schema from a JMX connector.

If you are simply exposing Java application objects that fit MXBean mapping, let MXBean convert them automatically and test via raw `MBeanServer`. Avoid manually building `CompositeData` if it just adds boilerplate without benefit.

## 8. Complete, verified Java 17+ program

### 8.1. Test scenario

The lesson provides **a single file `MxBeanOpenDataDemo.java`** runnable on JDK 17+ without Maven/Spring, external libraries, a remote JMX server, or Internet access.

- Creates `MBeanServerFactory.newMBeanServer()` — a **local** MBeanServer with no open network ports.
- Defines `DashboardMXBean` with `Snapshot` as a Java `record`, `Map<String,Integer>`, `Map<String,Snapshot>`, `List<String>`, `Snapshot[]`, and `enum State`.
- Registers it under `ObjectName("demo.mxbean:type=Dashboard")` and reads raw JMX Open Data.
- Verifies `CompositeType` item names/types and values, plus false/missing item conditions.
- Verifies `TabularType` row schema, index by `key`, lookup by `Object[]{"ok"}`, and nested `CompositeData` values.
- Uses `JMX.newMXBeanProxy` to restore the Java record, Map, List, array, and enum; invokes operation `echo` via proxy and raw invoke.
- Inspects `MBeanInfo` raw attribute types.
- Manually builds `CompositeDataSupport`/`TabularDataSupport`, testing duplicate index and wrong key type.
- Reads the real JVM `MemoryMXBean` `HeapMemoryUsage` via the platform MBeanServer and `MemoryUsage.from(...)`.
- Unregisters the MBean after the test so no stray registration remains.

**Do not hardcode current heap usage** because JVM memory fluctuates. Only assert `MemoryUsage` invariants. Values `rental=14` and `ok=12/errors=2` are fixture-generated, so their stdout lines are deterministic.

### 8.2. Complete `MxBeanOpenDataDemo.java`

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import javax.management.JMX;
import javax.management.MBeanInfo;
import javax.management.MBeanServer;
import javax.management.MBeanServerFactory;
import javax.management.ObjectName;
import javax.management.openmbean.CompositeData;
import javax.management.openmbean.CompositeDataSupport;
import javax.management.openmbean.CompositeType;
import javax.management.openmbean.InvalidKeyException;
import javax.management.openmbean.KeyAlreadyExistsException;
import javax.management.openmbean.OpenType;
import javax.management.openmbean.SimpleType;
import javax.management.openmbean.TabularData;
import javax.management.openmbean.TabularDataSupport;
import javax.management.openmbean.TabularType;

public final class MxBeanOpenDataDemo {
    public enum State { READY, PAUSED }

    public record Snapshot(String service, long requests, boolean healthy) {}

    public interface DashboardMXBean {
        Snapshot getSnapshot();
        Map<String, Integer> getCounters();
        Map<String, Snapshot> getByService();
        List<String> getOwners();
        Snapshot[] getHistory();
        State getState();
        Snapshot echo(Snapshot input);
    }

    public static final class Dashboard implements DashboardMXBean {
        @Override
        public Snapshot getSnapshot() {
            return new Snapshot("rental", 14L, true);
        }

        @Override
        public Map<String, Integer> getCounters() {
            Map<String, Integer> counters = new LinkedHashMap<>();
            counters.put("ok", 12);
            counters.put("errors", 2);
            return counters;
        }

        @Override
        public Map<String, Snapshot> getByService() {
            Map<String, Snapshot> metrics = new LinkedHashMap<>();
            metrics.put("api", new Snapshot("api", 9L, true));
            metrics.put("jobs", new Snapshot("jobs", 5L, false));
            return metrics;
        }

        @Override
        public List<String> getOwners() {
            return List.of("An", "Binh");
        }

        @Override
        public Snapshot[] getHistory() {
            return new Snapshot[] {
                new Snapshot("api", 9L, true),
                new Snapshot("jobs", 5L, false)
            };
        }

        @Override
        public State getState() {
            return State.READY;
        }

        @Override
        public Snapshot echo(Snapshot input) {
            return input;
        }
    }

    private static void check(String name, boolean condition) {
        if (!condition) throw new AssertionError(name);
        System.out.println(name + "=true");
    }

    public static void main(String[] args) throws Exception {
        MBeanServer server = MBeanServerFactory.newMBeanServer();
        ObjectName name = new ObjectName("demo.mxbean:type=Dashboard");
        check("interfaceRecognized", JMX.isMXBeanInterface(DashboardMXBean.class));
        server.registerMBean(new Dashboard(), name);
        try {
            check("registered", server.isRegistered(name));

            Object rawSnapshot = server.getAttribute(name, "Snapshot");
            check("rawSnapshotIsComposite", rawSnapshot instanceof CompositeData);
            CompositeData snapshot = (CompositeData) rawSnapshot;
            CompositeType snapshotType = snapshot.getCompositeType();
            check("recordItems", snapshotType.keySet().containsAll(
                    List.of("service", "requests", "healthy"))
                    && snapshotType.keySet().size() == 3);
            check("recordOpenTypes",
                    SimpleType.STRING.equals(snapshotType.getType("service"))
                    && SimpleType.LONG.equals(snapshotType.getType("requests"))
                    && SimpleType.BOOLEAN.equals(snapshotType.getType("healthy")));
            check("recordValues",
                    "rental".equals(snapshot.get("service"))
                    && Long.valueOf(14L).equals(snapshot.get("requests"))
                    && Boolean.TRUE.equals(snapshot.get("healthy")));
            check("compositeTypeAcceptsValue", snapshotType.isValue(snapshot));
            check("compositeKeyPresent", snapshot.containsKey("service"));
            check("compositeMissingKeyFalse", !snapshot.containsKey("missing"));
            check("compositeGetAllOrder",
                    Arrays.equals(snapshot.getAll(new String[]{"requests", "service"}),
                            new Object[]{14L, "rental"}));
            boolean invalidItem = false;
            try {
                snapshot.get("missing");
            } catch (InvalidKeyException expected) {
                invalidItem = true;
            }
            check("compositeInvalidKeyRejected", invalidItem);

            Object rawMap = server.getAttribute(name, "Counters");
            check("rawMapIsTabular", rawMap instanceof TabularData);
            TabularData counters = (TabularData) rawMap;
            TabularType tableType = counters.getTabularType();
            check("mapIndexByKey", tableType.getIndexNames().equals(List.of("key")));
            check("mapRowNames", tableType.getRowType().keySet()
                    .equals(java.util.Set.of("key", "value")));
            check("mapRowTypes",
                    SimpleType.STRING.equals(tableType.getRowType().getType("key"))
                    && SimpleType.INTEGER.equals(tableType.getRowType().getType("value")));
            check("mapRowCount", counters.size() == 2);
            check("mapContainsIndex", counters.containsKey(new Object[]{"ok"}));
            check("mapIndexLookup",
                    "ok".equals(counters.get(new Object[]{"ok"}).get("key"))
                    && Integer.valueOf(12).equals(
                            counters.get(new Object[]{"ok"}).get("value")));
            check("mapMissingKey", counters.get(new Object[]{"unknown"}) == null);
            check("mapNoOrderAssumed", counters.keySet().size() == 2);
            check("tabularTypeAcceptsValue", tableType.isValue(counters));

            TabularData byService = (TabularData) server.getAttribute(name, "ByService");
            check("nestedMapIsTabular", byService.size() == 2
                    && byService.getTabularType().getIndexNames().equals(List.of("key")));
            CompositeData nestedRow = byService.get(new Object[]{"jobs"});
            check("nestedValueIsComposite", nestedRow.get("value") instanceof CompositeData);
            CompositeData nested = (CompositeData) nestedRow.get("value");
            check("nestedRecordFields", "jobs".equals(nested.get("service"))
                    && Long.valueOf(5L).equals(nested.get("requests"))
                    && Boolean.FALSE.equals(nested.get("healthy")));

            Object ownersRaw = server.getAttribute(name, "Owners");
            check("listMappedToArray", ownersRaw instanceof String[]
                    && Arrays.equals((String[]) ownersRaw,
                            new String[]{"An", "Binh"}));
            Object historyRaw = server.getAttribute(name, "History");
            check("recordArrayMapped", historyRaw instanceof CompositeData[]
                    && ((CompositeData[]) historyRaw).length == 2);
            check("enumMappedToString",
                    "READY".equals(server.getAttribute(name, "State")));

            DashboardMXBean proxy = JMX.newMXBeanProxy(
                    server, name, DashboardMXBean.class);
            check("proxyRecordRestored",
                    proxy.getSnapshot().equals(new Snapshot("rental", 14L, true)));
            check("proxyMapRestored", proxy.getCounters().equals(
                    Map.of("ok", 12, "errors", 2)));
            check("proxyNestedMapRestored",
                    proxy.getByService().get("jobs").equals(
                            new Snapshot("jobs", 5L, false)));
            check("proxyListRestored", proxy.getOwners().equals(
                    List.of("An", "Binh")));
            check("proxyArrayRestored", Arrays.equals(
                    proxy.getHistory(),
                    new Snapshot[]{
                        new Snapshot("api", 9L, true),
                        new Snapshot("jobs", 5L, false)
                    }));
            check("proxyEnumRestored", proxy.getState() == State.READY);

            Snapshot input = new Snapshot("worker", 3L, false);
            check("proxyOperationRoundTrip", proxy.echo(input).equals(input));
            Object rawEcho = server.invoke(name, "echo",
                    new Object[]{snapshot}, new String[]{CompositeData.class.getName()});
            check("rawOperationReturnsComposite", rawEcho instanceof CompositeData);
            check("rawOperationValue",
                    "rental".equals(((CompositeData) rawEcho).get("service")));

            MBeanInfo info = server.getMBeanInfo(name);
            check("metadataListsCompositeAttribute",
                    Arrays.stream(info.getAttributes()).anyMatch(a ->
                            a.getName().equals("Snapshot")
                            && a.getType().equals(CompositeData.class.getName())));
            check("metadataListsTabularAttribute",
                    Arrays.stream(info.getAttributes()).anyMatch(a ->
                            a.getName().equals("Counters")
                            && a.getType().equals(TabularData.class.getName())));

            CompositeType manualRowType = new CompositeType(
                    "MetricRow", "MetricRow",
                    new String[]{"name", "count"},
                    new String[]{"Metric name", "Metric count"},
                    new OpenType<?>[]{SimpleType.STRING, SimpleType.INTEGER});
            CompositeDataSupport manualRow = new CompositeDataSupport(
                    manualRowType, new String[]{"name", "count"},
                    new Object[]{"alpha", 4});
            check("manualCompositeBuilt",
                    "alpha".equals(manualRow.get("name"))
                    && Integer.valueOf(4).equals(manualRow.get("count")));
            check("manualSchemaAcceptsRow", manualRowType.isValue(manualRow));
            TabularType manualTableType = new TabularType(
                    "MetricTable", "MetricTable", manualRowType,
                    new String[]{"name"});
            TabularDataSupport manualTable = new TabularDataSupport(manualTableType);
            manualTable.put(manualRow);
            check("manualTabularBuilt",
                    manualTable.size() == 1
                    && manualTableType.isValue(manualTable));
            check("manualIndexCalculation",
                    Arrays.equals(manualTable.calculateIndex(manualRow),
                            new Object[]{"alpha"}));
            check("manualIndexLookup",
                    manualRow.equals(manualTable.get(new Object[]{"alpha"})));
            boolean duplicateRejected = false;
            try {
                manualTable.put(manualRow);
            } catch (KeyAlreadyExistsException expected) {
                duplicateRejected = true;
            }
            check("duplicateIndexRejected", duplicateRejected);
            boolean wrongIndexRejected = false;
            try {
                manualTable.get(new Object[]{123});
            } catch (InvalidKeyException expected) {
                wrongIndexRejected = true;
            }
            check("wrongIndexTypeRejected", wrongIndexRejected);

            MBeanServer platform = ManagementFactory.getPlatformMBeanServer();
            ObjectName memoryName = new ObjectName(
                    ManagementFactory.MEMORY_MXBEAN_NAME);
            Object memoryRaw = platform.getAttribute(
                    memoryName, "HeapMemoryUsage");
            check("platformMemoryIsComposite",
                    memoryRaw instanceof CompositeData);
            CompositeData memory = (CompositeData) memoryRaw;
            check("platformMemoryItems",
                    memory.getCompositeType().keySet()
                            .containsAll(List.of("init", "used", "committed", "max")));
            MemoryUsage memoryUsage = MemoryUsage.from(memory);
            check("platformMemoryFromWorks", memoryUsage != null
                    && memoryUsage.getUsed() >= 0
                    && memoryUsage.getCommitted() >= memoryUsage.getUsed());
            MemoryMXBean memoryProxy = JMX.newMXBeanProxy(
                    platform, memoryName, MemoryMXBean.class);
            check("platformTypedProxyWorks",
                    memoryProxy.getHeapMemoryUsage() instanceof MemoryUsage);

            System.out.println("snapshot=" + proxy.getSnapshot().service()
                    + "," + proxy.getSnapshot().requests());
            System.out.println("counters=" + proxy.getCounters().get("ok")
                    + "," + proxy.getCounters().get("errors"));
            System.out.println("manualRow=" + manualTable.get(new Object[]{"alpha"}).get("name")
                    + "," + manualTable.get(new Object[]{"alpha"}).get("count"));
        } finally {
            server.unregisterMBean(name);
            check("unregistered", !server.isRegistered(name));
        }
    }
}
```

### 8.3. Compiling and running

Place all the code into `MxBeanOpenDataDemo.java` (filename matching the public class) and use JDK 17+:

```bash
javac --release 17 MxBeanOpenDataDemo.java
java MxBeanOpenDataDemo
```

The file needs no dedicated JavaBean library, build tool, or framework. `java.management` is part of Java SE. If a project uses named modules, a minimal `module-info` looks like:

```java
module demo.mxbean {
    requires java.management;
}
```

This is a **snippet in a separate `module-info.java` file**, not placed alongside `MxBeanOpenDataDemo.java` above. When packaging a custom runtime with `jlink`, ensure the image includes the `java.management` module and valid dependencies.

### 8.4. Exact stdout from testing on OpenJDK 24

```text
interfaceRecognized=true
registered=true
rawSnapshotIsComposite=true
recordItems=true
recordOpenTypes=true
recordValues=true
compositeTypeAcceptsValue=true
compositeKeyPresent=true
compositeMissingKeyFalse=true
compositeGetAllOrder=true
compositeInvalidKeyRejected=true
rawMapIsTabular=true
mapIndexByKey=true
mapRowNames=true
mapRowTypes=true
mapRowCount=true
mapContainsIndex=true
mapIndexLookup=true
mapMissingKey=true
mapNoOrderAssumed=true
tabularTypeAcceptsValue=true
nestedMapIsTabular=true
nestedValueIsComposite=true
nestedRecordFields=true
listMappedToArray=true
recordArrayMapped=true
enumMappedToString=true
proxyRecordRestored=true
proxyMapRestored=true
proxyNestedMapRestored=true
proxyListRestored=true
proxyArrayRestored=true
proxyEnumRestored=true
proxyOperationRoundTrip=true
rawOperationReturnsComposite=true
rawOperationValue=true
metadataListsCompositeAttribute=true
metadataListsTabularAttribute=true
manualCompositeBuilt=true
manualSchemaAcceptsRow=true
manualTabularBuilt=true
manualIndexCalculation=true
manualIndexLookup=true
duplicateIndexRejected=true
wrongIndexTypeRejected=true
platformMemoryIsComposite=true
platformMemoryItems=true
platformMemoryFromWorks=true
platformTypedProxyWorks=true
snapshot=rental,14
counters=12,2
manualRow=alpha,4
unregistered=true
```

**50/50 guarded assertions PASS**, plus three fixed result summary lines. `check(name,condition)` throws `AssertionError` if any condition fails and prints `name=true` **only when true**. The test compiled with `javac --release 17` and ran on Windows OpenJDK 24. No fluctuating heap numbers printed, and no mocked outputs used.

### 8.5. Most important results

| Test | Meaning |
| --- | --- |
| `interfaceRecognized` | Public/naming-convention `DashboardMXBean` is recognized by JMX as an MXBean |
| `rawSnapshotIsComposite` | Record on interface is exposed as `CompositeData` |
| `recordItems` / `recordOpenTypes` / `recordValues` | Field schema and values are accurate; Long/Boolean/String |
| `compositeInvalidKeyRejected` | Accessing an undefined item is rejected |
| `rawMapIsTabular` / `mapIndexByKey` | Map is converted to a table indexed by `key` |
| `mapRowNames` / `mapRowTypes` | Each table row has `key:String`, `value:Integer` |
| `mapIndexLookup` / `mapMissingKey` | Uses proper `Object[]` index; returns null when index is absent |
| `nestedValueIsComposite` / `nestedRecordFields` | Nested value is `CompositeData` |
| `listMappedToArray` | Raw `List<String>` becomes `String[]` |
| `recordArrayMapped` | Raw `Snapshot[]` becomes `CompositeData[]` |
| `enumMappedToString` | Enum `State.READY` becomes String |
| `proxyRecordRestored` / `proxyMapRestored` | Typed MXBean proxy reconstructs record/Map |
| `proxyNestedMapRestored` / `proxyListRestored` / `proxyArrayRestored` | Typed proxy reconstructs nested structures/collections/arrays automatically |
| `proxyOperationRoundTrip` / `rawOperationReturnsComposite` | Bidirectional operation calls convert types properly |
| `metadataListsCompositeAttribute` / `metadataListsTabularAttribute` | JMX metadata accurately describes raw types |
| `manualCompositeBuilt` / `manualTabularBuilt` | OpenData can be constructed using support classes |
| `duplicateIndexRejected` | `TabularDataSupport` prevents duplicate indices |
| `wrongIndexTypeRejected` | `TabularData.get` rejects wrong index types |
| `platformMemoryIsComposite` / `platformMemoryFromWorks` | Built-in `MemoryMXBean` returns raw `CompositeData` and converts to `MemoryUsage` |
| `platformTypedProxyWorks` | Typed proxy to platform MXBean works |
| `unregistered` | `ObjectName` cleanup succeeded |

Do not assume `TabularData.values()` yields `ok` followed by `errors`. The example looks up each key by name for deterministic stdout.

### 8.6. Why not use an external JMX server?

`MBeanServerFactory.newMBeanServer()` creates a local MBeanServer and **does not open a remote JMX socket**. That is sufficient for testing mappings. Enabling remote JMX just to study OpenData is unnecessary and introduces network configuration, authentication, TLS, and operational permissions. Use a remote connector only if the real application requires it with an appropriate security policy.

## 9. Schema compatibility when the application evolves

`CompositeType`, `TabularType`, and MXBean mapping let clients discover data, but **do not guarantee automatic compatibility across every model change**.

### 9.1. Adding a field to a record/`CompositeType`

If a new version adds `Snapshot(String service,long requests,boolean healthy,String region)`, a raw generic client can inspect `CompositeType.keySet()` to discover `region`. However, older/newer typed proxies may require matching schemas and constructors; do not assume adding fields is always backward-compatible.

Java SE 26 defines record reconstruction from `CompositeData` via the canonical constructor using the required fields; if the data lacks a required component, reconstruction will not succeed automatically. Testing older/newer version pairs is mandatory when different JMX consumers exist.

### 9.2. Changing item names or types

- Changing `requests:long` to `requests:String` changes `SimpleType.LONG` to `STRING`.
- Renaming `service` to `name` breaks old clients looking up `service`.
- Changing `Map<String,Integer>` to `List<Integer>` changes the raw result from `TabularData` to an array.
- Changing the map key type alters the table's index OpenType, potentially making `get(new Object[]{"ok"})` invalid.

Treat these as **API contract changes** of the management surface, not mere internal refactors.

### 9.3. Do not assume Java serialization or type names provide automatic compatibility

MXBean Open Data standardizes data representations so clients do not need server model classes, yet it **does not** migrate schemas for client code automatically. Field names, type descriptions, `indexNames`, and nullability contracts must be tested.

If an interface declares non-convertible types, MXBean registration or conversion operations can throw **`NotCompliantMBeanException`** or corresponding mapping errors. These differ from `InvalidKeyException` when accessing a missing item.

### 9.4. Good compatibility principles

1. Keep item names and schemas stable for long-lived clients.
2. Add fields only after testing readability on existing raw and typed consumers.
3. Keep `TabularType` `indexNames` explicit; treat changing keys as an API change.
4. Use only Java values with valid OpenType mappings.
5. For custom classes, establish clear reconstruction paths (record canonical constructor or static `from`/constructor annotations).
6. Test remote JMX Open Data in staging if real deployments have remote clients.
7. Never expose cyclic graphs or sensitive internal objects via management endpoints.
8. Measure the size/cost of attributes holding large maps or tables.
9. Never infer schemas from server method source code in generic clients; read `MBeanInfo`/`OpenType`.

## 10. Safety and operating JMX/MXBeans

### 10.1. Local and remote JMX have different threat models

The example runs a local MBeanServer in the same JVM process. In production, a remote JMX connector can expose JVM/thread/memory details, configuration, or operations that alter application behavior. **Never** open a remote port just to inspect a `CompositeData`. When remote access is required, enforce authentication, authorization, TLS, network isolation, and the platform's audit policy.

### 10.2. Exposing controlled snapshots

`CompositeData` holds multiple fields, and `TabularData` can hold thousands of entries. Avoid returning raw personal data, tokens, credentials, API keys, sensitive stack traces, or unbounded maps. Cap item/row counts and compute metrics within CPU/memory budgets.

### 10.3. Conversion overhead

MXBean mapping converts collections, nested records, and arrays. That conversion is not free. Under frequent polling or remote JMX, avoid returning an unbounded `Map<String,Snapshot>`. Design bounded management views and avoid traversing huge object graphs inside getters.

### 10.4. Model thread safety

The MBean server may invoke getters/operations concurrently with application threads. A record result is immutable, yet **the source building the record** may pull numbers from concurrent structures. Use consistent snapshots when required rather than treating automatic conversion as a synchronized transaction.

### 10.5. When multi-dimensional monitoring is needed

MXBeans are useful for management status and JMX drill-down. For time-series metrics, high-cardinality tags, or high-volume ingestion, consider dedicated metrics/observability systems with pagination, aggregation, retention, and permissions. `TabularData` is not a metrics database.

## 11. Troubleshooting: misreading result structures

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `ClassCastException: CompositeData → Snapshot` | Reading **raw** JMX attribute | Read fields directly or use `JMX.newMXBeanProxy` |
| `ClassCastException: TabularData → Map` | Raw MXBean Map becomes a table | Read `TabularData` or use a typed proxy |
| `InvalidKeyException` on `CompositeData` | Wrong item name/case | Inspect `CompositeType.keySet` |
| `ClassCastException: Integer → Long` | Confusing `SimpleType.INTEGER`/`LONG` | Inspect `CompositeType.getType` |
| `TabularData.get("ok")` does not compile | Signature requires `Object[]` | Use `get(new Object[]{"ok"})` |
| `TabularData.get(...)` throws `InvalidKeyException` | Wrong element count or index type | Inspect `TabularType.getIndexNames` |
| `get(new Object[]{"unknown"}) == null` | No row with that correctly typed index | Handle absence |
| `KeyAlreadyExistsException` on `put` | Duplicate index; `put` does not overwrite | Validate unique keys or design proper update |
| `InvalidOpenTypeException` when adding row | `CompositeType` does not match `rowType` | Fix schema/field types |
| Nested `row.get("value")` is not a DTO | Value was mapped to `CompositeData` | Recursively decode schema/proxy |
| Raw `List<String>` is `String[]` | MXBean collection mapping | Cast to appropriate array, not `List` |
| Raw `State.READY` is `String` | Enum mapping | Use an enum-aware typed proxy if needed |
| Proxy record reconstruction fails | Missing/changed fields or incompatible type | Test canonical constructor and schema version |
| Cannot register MXBean | Non-compliant interface / unsupported mapping | Use public MXBean interface + convertible types |
| `getAttribute("snapshot")` fails | JMX attribute is typically `Snapshot`, not item `snapshot` | Use exact attribute name/case |
| Metadata lacks DTO class type | JMX describes OpenData types | Inspect `MBeanInfo` descriptors |
| Tabular rows appear in different order | Map/table iteration has no ordering guarantee | Look up by index or sort |
| `HeapMemoryUsage` keeps changing | It is a live runtime metric | Assert invariants, never hardcode byte counts |
| Remote JMX fails while local works | Separate connector/network/auth/TLS config | Check config & security policy; do not disable auth |

### 11.1. Case sensitivity of attributes vs. items

MXBean interface method `getSnapshot()` creates **attribute name `Snapshot`** at the JMX level. Inside the `CompositeData` mapped from a record/getters, item names like `service`, `requests`, `healthy` are **lowercase** per the mapping rules. Do not confuse the **attribute** name with the **item name**.

### 11.2. JMX `getAttribute` and `invoke` are not the same

- `server.getAttribute(name, "Snapshot")` reads an attribute.
- `server.invoke(name, "echo", params, signature)` invokes an operation.
- `getSnapshot` is not called via `invoke(name,"getSnapshot",...)` by default.
- Operation signatures on a raw MXBean require **Open Data parameter types**; a typed MXBean proxy converts types automatically.

### 11.3. Nulls and schemas

Open Data permits null values depending on the type/contract and mapping. Client code must check for null before casting/unboxing or accessing nested data. Never assume every row's nested `CompositeData` is non-null solely because the schema defines the field as a `CompositeType`.

## 12. Checklist for inspecting MXBean results

- Verify the exact `ObjectName`, attribute or operation name, and JMX connection.
- Confirm the MXBean interface is properly recognized (`public`, name ending in `MXBean` or annotated `@MXBean`).
- Know whether you are using **raw JMX** or a **typed proxy**, avoiding mismatched casts.
- If the result is `CompositeData`: call `getCompositeType` and check `keySet`/`getType`.
- If the result is `TabularData`: call `getTabularType`, `getRowType`, and `getIndexNames`.
- For Maps, remember rows contain `key` and `value`, indexed by `key`.
- Query tables with `new Object[]{indexValue}`, never casting keys from `keySet` to `Object[]`.
- Read nested values according to their OpenType: `CompositeData` inside `TabularData`, arrays, and scalars.
- Match `SimpleType.INTEGER` and `SimpleType.LONG` to their proper boxed types.
- When Java types are desired, use `JMX.newMXBeanProxy` and reconstructible declared types.
- When building OpenData manually, validate the schema and index uniqueness.
- Avoid relying on Map/table ordering or fluctuating metric snapshots.
- Test invalid item names, invalid index types, and duplicate indices.
- Test schema/version compatibility for existing clients.
- Never expose sensitive data or unbounded tables over remote JMX.
- When using remote connectors, enforce authn/authz/TLS and network isolation.
- Close/clean up registrations and connectors used in integration tests.

## 13. Practice exercises

**Exercise 1 — Self-discovering `CompositeType`:** Add a `region` component to the `Snapshot` record. Inspect `getCompositeType().keySet()` on both a raw client and a typed proxy. Draw conclusions on schema compatibility.

**Exercise 2 — Reading `CompositeData` with `getAll`:** Query `getAll(new String[]{"service","healthy","requests"})`; verify the returned value order. Compare with individual `get(String)` calls.

**Exercise 3 — Wrong field name:** Call `snapshot.get("Requests")` instead of `"requests"`. Why does it throw `InvalidKeyException`? Inspect the schema rather than guessing case.

**Exercise 4 — Map → `TabularData`:** Add `"queued"→4` to counters. After raw `getAttribute`, use `get(new Object[]{"queued"})` to read key/value.

**Exercise 5 — Wrong index type:** Try `table.get(new Object[]{123})` on a String-indexed table. Catch `InvalidKeyException` and contrast it with `get(new Object[]{"missing"}) == null`.

**Exercise 6 — Duplicate index:** Call `TabularDataSupport.put(row)` twice. Why does it not overwrite like `HashMap.put`? Catch `KeyAlreadyExistsException` appropriately.

**Exercise 7 — Nested Map:** With `Map<String,Snapshot>`, read raw row `"api"`, cast `row.get("value")` to `CompositeData`, and read `requests`.

**Exercise 8 — Collections:** Observe `List<String> getOwners()` becoming raw `String[]` and turning back into a `List` via typed proxy. Explain why tests should not assert a concrete `List` implementation.

**Exercise 9 — Records:** Convert the Java record into a class with `getService`/`getRequests`/`isHealthy`. Design a valid reconstruction path when the proxy returns the object.

**Exercise 10 — Enum:** Raw JMX returns `"READY"`; typed proxy returns `State.READY`. Try adding a new enum constant and think through backward compatibility.

**Exercise 11 — `MBeanInfo`:** Print metadata for `Snapshot`/`Counters`/`ByService`; verify raw types, descriptors, and schemas.

**Exercise 12 — Built-in memory:** Read `java.lang:type=Memory`, `HeapMemoryUsage`, and use `MemoryUsage.from(CompositeData)`. Compare with typed `MemoryMXBean`. Do not hardcode byte counts.

**Exercise 13 — Snapshot consistency:** Replace `getSnapshot` with a snapshot of three concurrently updated counters; test under heavy concurrency. Verify where the model guarantees consistency.

**Exercise 14 — Security:** Design a JMX access matrix: who may view metrics, who may invoke operations, whether sensitive data exists, and whether a remote connector is enabled. Never open unauthenticated remote JMX.

## 14. Review questions

**1. Must an MXBean return Java DTO classes over a raw `MBeanServer`?** No; it maps them to Open Data types.

**2. Is `CompositeType` data or schema?** The schema of a `CompositeData`.

**3. What type does `CompositeData.get("requests")` return?** `Object`, which for `SimpleType.LONG` is a `Long`.

**4. What does `CompositeType.keySet()` tell you?** The item names declared in the schema.

**5. What does `CompositeData.get("missing")` do?** Throws `InvalidKeyException`.

**6. What does `containsKey("missing")` return?** `false`.

**7. What does `TabularType` describe?** The `rowType` and `indexNames` of the table.

**8. What type are the rows in `TabularData`?** `CompositeData` rows.

**9. What OpenData does `Map<String,Integer>` become?** `TabularData`.

**10. What item names does a Map row have?** `key`, `value`.

**11. What is the default index when MXBean maps a Map to `TabularData`?** `["key"]`.

**12. What does `get(new Object[]{"ok"})` return?** The `CompositeData` row, or `null` if that index is absent.

**13. Does `TabularData.get(...)` accept a `String` directly?** No, it takes `Object[]`.

**14. Does `TabularDataSupport.put` overwrite an existing index?** No; it throws `KeyAlreadyExistsException`.

**15. Does a nested Map value that is a record become a raw record?** No, the value inside the table becomes `CompositeData`.

**16. What does `List<String>` look like in raw JMX?** `String[]`.

**17. Does a raw enum become a `String`?** Yes.

**18. Does a Java record need `@ConstructorParameters` for typed proxy reconstruction?** No, the record canonical constructor is used per the current MXBean spec.

**19. When should you use `JMX.newMXBeanProxy`?** When the client has the typed MXBean interface/model classes and wants Open Data converted back to Java types.

**20. Must `MBeanServer.invoke` raw operation signatures use the original class?** No, they use the MXBean's OpenData parameter types.

**21. What is `MemoryUsage.from(CompositeData)` used for?** Reconstructing `MemoryUsage` from OpenData.

**22. Is `HeapMemoryUsage` a time-varying measurement?** Yes, metric values change; do not hardcode byte counts.

**23. Does `TabularData` guarantee iteration order?** Do not rely on it; look up by index or sort explicitly.

**24. Does MXBean OpenData automatically guarantee an atomic snapshot?** No, the application must design consistency.

**25. Should unauthenticated remote JMX be enabled just to test OpenData?** No; use a local `MBeanServer` for the fixture.

**26. Which module do these APIs belong to?** `java.management`.

**27. Is Java 17+ record mapping compatible with current JDK 26?** Yes, it is specified in the MXBean Javadoc.

**28. Does 50/50 tests PASS prove production safety?** No; it only proves the conversions/schemas/test cases checked in that runtime.

## 15. Current authoritative documentation

- [Oracle Java SE 26 — MXBean annotation and MXBean specification](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MXBean.html): mapping rules, record types, Map→TabularData, collections, reconstruction.
- [Oracle Java SE 26 — JMX](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/JMX.html): `newMXBeanProxy`, typed proxy conversion.
- [Oracle Java SE 26 — CompositeData](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/CompositeData.html): `get`, `getAll`, `getCompositeType`, `containsKey`.
- [Oracle Java SE 26 — CompositeType](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/CompositeType.html): item names, per-item OpenType, and `isValue`.
- [Oracle Java SE 26 — CompositeDataSupport](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/CompositeDataSupport.html): constructing schema-compliant `CompositeData`.
- [Oracle Java SE 26 — TabularData](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/TabularData.html): index lookup, size, row collection, and put constraints.
- [Oracle Java SE 26 — TabularType](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/TabularType.html): `rowType` and `indexNames`.
- [Oracle Java SE 26 — TabularDataSupport](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/TabularDataSupport.html): implementation and unique indices.
- [Oracle Java SE 26 — OpenType](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/OpenType.html): base Open Data type.
- [Oracle Java SE 26 — MemoryUsage](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MemoryUsage.html): `MemoryUsage.from(CompositeData)`, init/used/committed/max.
- [Oracle Java SE 26 — ManagementFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ManagementFactory.html): platform MBeanServer, Memory MXBean ObjectName.
- [Oracle Java SE 26 — java.management module](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/module-summary.html): JMX management/openmbean APIs.
- [Oracle Java SE 26 — java.lang.management package](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/package-summary.html): direct and indirect access to platform MXBeans.

**Remember:** An MXBean can declare Java `record`/`Map`/`List`, yet raw `MBeanServer` returns **`CompositeData`/`TabularData`/arrays**. `CompositeType` and `TabularType` are schemas; `CompositeData` and `TabularData` are values. For `Map<K,V>`, rows contain `key`/`value` indexed by `key`. Look up tables with `get(new Object[]{...})` and nested structures via `CompositeData`; never cast directly to Java DTOs/Maps when using raw JMX. To work with typed Java, use `JMX.newMXBeanProxy`. The Java 17+ example confirmed **50/50 assertions PASS** with a local MXBean, nested data, explicit support types, and the real JVM `MemoryMXBean` on OpenJDK 24.