# Mapping Java Types to Open Types in MXBean (Java 17+, JMX)

## 1. The problem MXBean solves

Java provides convenient data types such as `List<String>`, `Map<String,Integer>`, `enum`, `record`, and JavaBeans containing management data. However, a generic monitoring tool or an out-of-process JMX client **cannot assume it has the application's custom model classes**. MXBean allows the Java interface to express data naturally, while automatically **mapping it to standard Open Data types** before exposing it through JMX.

This lesson, **“Mapping Java Types to Open Types”**, part of the **MXBean** topic, explains the current Java SE 26 mapping mechanism and how to use it safely. After this lesson, you will:
- Distinguish Java types, `OpenType` (type descriptor), and actual Open Data values.
- Understand the four types: `SimpleType`, `ArrayType`, `CompositeType`, and `TabularType`.
- Master mappings for primitives/boxed types, arrays, enums, collections, maps, records, JavaBeans, and references to other MXBeans.
- Understand the **reconstructible** requirement when an operation accepts parameters or when a client uses `JMX.newMXBeanProxy`.
- Know how to read `MBeanInfo` descriptors `openType` and `originalType`.
- Design snapshot DTOs, manage schema changes, and avoid unsupported types.
- Compile and run a **63-test Java 17+ suite** against a real `MBeanServer`, without opening a remote JMX listener.

**Current knowledge only:** Java SE 26 continues to define MXBean in the `java.management` module. Record classes, `@javax.management.ConstructorParameters`, and the conversion rules below all remain applicable. The example program has been actually tested on OpenJDK 24 with `javac --release 17`, achieving **63/63 PASS**.

## 2. How do MXBean and Standard MBean differ?

JMX uses `MBeanServer` to register objects exposing management attributes and operations. A Standard MBean typically has an interface named `SomethingMBean`. An MXBean typically has an interface named `SomethingMXBean` or uses the `@MXBean` annotation.

Example:

```java
public interface InventoryMXBean {
    long getRequests();
    Snapshot getSnapshot();
    Map<String, Integer> getLimits();
}
```

This is a **snippet**; types and imports must be declared, and `Snapshot` must be convertible. When registered as an MXBean, the interface can return the business-friendly `Snapshot` object; a raw JMX client reads a `CompositeData`, without needing to know the `Snapshot` class.

| Aspect | Standard MBean | MXBean |
| --- | --- | --- |
| Interface | `SomethingMBean` | `SomethingMXBean` or `@MXBean` |
| Return/parameter types | Types on the Java interface, potentially application-specific | Types must map to Open Types |
| Generic client | May require server-specific classes | Uses `CompositeData`/`TabularData` and scalars/arrays |
| Typed proxy | `JMX.newMBeanProxy` | `JMX.newMXBeanProxy` |
| Type metadata | `MBeanInfo` | `MBeanInfo` and `openType`/`originalType` descriptors |
| Goal | Pure Java management | Management with interoperable wire/schema representation |

MXBean does **not** imply a remote server, TLS, or authentication. It is a data model and MBean introspection mechanism.

## 3. Three concepts: J, opentype(J), opendata(J)

The official MXBean documentation describes each Java type `J` through:
1. `opentype(J)`: an object extending `OpenType` describing the schema.
2. `opendata(J)`: the Java class **actually used** at the Open Data boundary.
3. The conversion rule `J -> opendata(J)`.
4. The conversion rule `opendata(J) -> J` if the type is **reconstructible**.

Example `List<String>`:

```text
Java method return: List<String>
          |
          v
OpenType: ArrayType(1, SimpleType.STRING)
          |
          v
Raw Open Data value: String[]
          |
          v
MBeanServer.getAttribute("Hosts"): String[]
          |
          v
JMX.newMXBeanProxy(...).getHosts(): List<String>
```

Do not confuse an `OpenType` descriptor with the value itself. `SimpleType.STRING` **describes** the string representation; the value is a `String`. `CompositeType` **describes** the items; the value is a `CompositeData`. `TabularType` **describes** the table; the value is a `TabularData`.

### 3.1. The four current OpenType classes

| OpenType class | Meaning | Example |
| --- | --- | --- |
| `SimpleType<T>` | Valid scalar | `SimpleType.INTEGER`, `SimpleType.STRING` |
| `ArrayType<T>` | One- or multi-dimensional array | `List<String>` → String array |
| `CompositeType` | Structure of named items | Record or bean |
| `TabularType` | Table of `CompositeData` rows with an index | Map |

The raw data interfaces `CompositeData` and `TabularData` may be implemented by `CompositeDataSupport`/`TabularDataSupport`. Code should program to the interfaces rather than assuming a single concrete class.

### 3.2. Scalar list cannot be extended arbitrarily

`OpenType.ALLOWED_CLASSNAMES_LIST` includes boxed primitives (`Boolean`, `Byte`, `Short`, `Integer`, `Long`, `Float`, `Double`, `Character`), `String`, `BigDecimal`, `BigInteger`, `Date`, `ObjectName`, `Void`, and `CompositeData`/`TabularData` for structured data. That does **not** mean `CompositeData` is a `SimpleType`. Composite and tabular values carry their own schemas.

`Serializable` does not turn an arbitrary `Object` into an Open Type. The fact that a Java class is serializable does not guarantee MXBean can convert it across the raw JMX interface.

## 4. Java → OpenType → raw value mapping table

| Java type appearing on MXBean | OpenType | Runtime raw value |
| --- | --- | --- |
| `boolean` | `SimpleType.BOOLEAN` | `Boolean` |
| `byte`, `short`, `int`, `long` | `SimpleType.BYTE/SHORT/INTEGER/LONG` | Boxed type |
| `float`, `double`, `char` | `SimpleType.FLOAT/DOUBLE/CHARACTER` | Boxed type |
| `Integer`, `Long`, `String` | Corresponding `SimpleType` | Same class |
| `BigDecimal`, `BigInteger` | `SimpleType.BIGDECIMAL/BIGINTEGER` | Same class |
| `java.util.Date` | `SimpleType.DATE` | `Date` |
| `ObjectName` | `SimpleType.OBJECTNAME` | `ObjectName` |
| `int[]` | `ArrayType.getPrimitiveArrayType(int[].class)` | `int[]` |
| `int[][]` | Multi-dimensional `ArrayType` | `int[][]` |
| `String[]` | 1D `ArrayType` of `SimpleType.STRING` | `String[]` |
| `List<String>` | Same as `String[]` | `String[]` |
| `Set<Integer>` | Same as `Integer[]` | `Integer[]` |
| `SortedSet<String>` | Same as `String[]` (with conditions) | `String[]` |
| `enum Mode` | `SimpleType.STRING` | String containing enum name |
| `Map<String,Integer>` | `TabularType` | `TabularData` |
| `SortedMap<String,String>` | `TabularType` (with conditions) | `TabularData` |
| `record Snapshot(...)` | `CompositeType` when components are convertible | `CompositeData` |
| JavaBean with convertible getters | `CompositeType` | `CompositeData` |
| `List<Snapshot>` | `ArrayType` of `CompositeType` | `CompositeData[]` |
| `Map<String,Snapshot>` | `TabularType` with `CompositeType` value | `TabularData` |
| A `ChildMXBean` interface | `SimpleType.OBJECTNAME` | `ObjectName` |

`void` on an operation return is a special case `SimpleType.VOID` in descriptors; do not use `void` as attribute data. Nulls can map between reference types and Open Data types, whereas Java primitives cannot hold null.

### 4.1. Primitives/boxed types and primitive arrays

`long getRequests()` has a raw value of `Long`. However, `int[] getCounters()` has a raw value of **`int[]`**, not `Integer[]`. With `int[][]`, runtime remains the corresponding 2D primitive array. `ArrayType` has dedicated handling for primitive arrays; do not assume all arrays box every element.

```java
int[] counters = {3, 5};
int[][] matrix = {{1, 2}, {3, 4}};
```

When exposed via an MXBean, raw `MBeanServer.getAttribute` returns the corresponding primitive arrays. The fixture verifies both.

### 4.2. Enum to String

```java
enum Mode { READY, BUSY }
```

On an MXBean with `Mode getMode()` or `void setMode(Mode)`:
- Raw getter returns `"READY"`/`"BUSY"` as a `String`.
- Raw setter `MBeanServer.setAttribute(... new Attribute("Mode", "BUSY"))` passes a string.
- Typed `JMX.newMXBeanProxy` reconstructs the enum constant on return.
- For operation `Mode echoMode(Mode)`, raw invoke uses the string parameter type/signature.

Do not arbitrarily rename enum values in an already-integrated management schema: older client models may fail to reconstruct an unfamiliar enum constant.

### 4.3. List, Set, SortedSet → ArrayType

`List<E>`, `Set<E>`, and `SortedSet<E>` map like `E[]` if `E` is convertible.

```java
List<String> hosts = List.of("node-a", "node-b");
Set<Integer> ports = Set.of(8080, 9090);
SortedSet<String> regions =
        new TreeSet<>(Set.of("apac", "eu"));
```

Raw values:
- Hosts is `String[]`.
- Ports is `Integer[]`.
- Regions is `String[]`.

Typed inverse:
- List → `ArrayList`.
- Set → `HashSet`.
- SortedSet → `TreeSet`.

**Set ordering is not part of the contract.** In tests, compare Set elements as a set rather than asserting array element positions. `SortedSet<E>` is only convertible if the element type implements `Comparable`. Converting a `SortedSet` with `comparator()!=null` can throw `IllegalArgumentException`, even if that comparator is completely valid in Java.

### 4.4. Map, SortedMap → TabularData

For `Map<K,V>`, the framework creates a `TabularType` where each `CompositeData` row has **two items `key` and `value`**, with index key `key`.

```java
Map<String, Integer> limits =
        Map.of("read", 10, "write", 20);
```

Raw data is a table with two rows. Access:

```java
TabularData table = (TabularData)
        mbeanServer.getAttribute(objectName, "Limits");
CompositeData row = table.get(new Object[]{"read"});
int readLimit = (Integer) row.get("value");
```

This is a **snippet** requiring initialized `mbeanServer`/`objectName` variables. For `Map<String,Snapshot>`, the row's `value` is itself a `CompositeData`. For `SortedMap`, the key type must implement `Comparable`, and a runtime map with a non-null comparator can cause conversion to fail.

The proxy reconstructs `Map` as `HashMap` and `SortedMap` as `TreeMap`. Do not expect Open Data to preserve insertion order of a concrete `Map` implementation. Avoid mutable, null, or unmappable map keys.

## 5. Record and JavaBean → CompositeType

### 5.1. Record — a very suitable immutable structure

```java
public record Snapshot(
        long requests,
        String state,
        List<String> zones) {}
```

A record converts to `CompositeType` if **every component** is convertible. Raw `CompositeData` has keys:
- `requests`: `Long`.
- `state`: `String`.
- `zones`: `String[]`.

Typed proxies use the **canonical constructor** to reconstruct the record, without needing `@ConstructorParameters`. A record with zero components is **not convertible** per the JDK 26 spec. Raw `List<Snapshot>` is `CompositeData[]`; raw `Map<String,Snapshot>` is `TabularData` with nested `CompositeData`.

### 5.2. JavaBean getters determine items

```java
public final class Sample {
    private final int count;
    private final String comment;

    public int getCount() { return count; }
    public String getComment() { return comment; }
}
```

This is only a **getter snippet** (does not compile standalone because final fields are unassigned). The mapped `CompositeData` uses items `count` and `comment`. JavaBean naming lowercases the first character of the item:
- Object getter `getCount()` → item `count`.
- Object getter `getName()` → item `name`.
- Object getter `isReady()` → item `ready`.

**Differs from MXBean attribute naming:** On the MXBean interface itself, `getRequests()` produces attribute `Requests` (uppercase R), whereas inside record/bean `CompositeData` it is `requests` (lowercase r). `Object.getClass()` is ignored during getter analysis. If two getters produce duplicate item names or one getter has a non-convertible type, the class may fail to map.

### 5.3. CompositeDataView

If a custom type implements `javax.management.openmbean.CompositeDataView`, JMX can call `toCompositeData(CompositeType)` to convert instead of invoking each getter; this is an advanced customization. Even when building `CompositeData` manually, it must still adhere to the `CompositeType` schema and application requirements. Never use this hook to smuggle secrets or disallowed objects across the Open Data boundary.

## 6. Reconstructible — reverse mapping governs the proxy

**Convertible** means a Java type can be converted to Open Data. **Reconstructible** means Open Data can be turned back into the original Java type.

Every MXBean method parameter must be reconstructible, because the server receives raw values and must pass Java arguments to the implementation. In `JMX.newMXBeanProxy`, the return type must be reconstructible so the typed client can build the Java object.

The Java SE 26 Javadoc defines reconstruction mechanisms in priority order:

1. `public static T from(CompositeData cd)` on type `T`.
2. For a `record`, the canonical constructor if components are present.
3. A public constructor annotated with `@javax.management.ConstructorParameters` or `@java.beans.ConstructorProperties`, whose names/types match the getters.
4. A public no-arg constructor and setters corresponding to **every getter**.
5. An interface containing only getters, backed by a `CompositeData` proxy.
6. If none of these apply → not reconstructible.

If a nested item is not reconstructible, the DTO containing it is also not reconstructible in the reverse direction. Never cast `(MyBean) compositeData`: raw `CompositeData` is not a `MyBean` instance.

### 6.1. Static factory `from(CompositeData)`

```java
public final class LegacySample {
    private final int count;
    private final String comment;

    private LegacySample(int count, String comment) {
        this.count = count;
        this.comment = comment;
    }
    public int getCount() { return count; }
    public String getComment() { return comment; }

    public static LegacySample from(CompositeData data) {
        return new LegacySample(
                (Integer) data.get("count"),
                (String) data.get("comment"));
    }
}
```

This is a **complete class snippet** given a `CompositeData` import. Raw JMX still returns `CompositeData`. The typed proxy invokes static `from` to construct an immutable `LegacySample`. If raw data is invalid, the application can throw a meaningful exception rather than silently bypassing invariants.

### 6.2. `ConstructorParameters` without depending on `java.desktop`

```java
public final class ConstructedValue {
    private final int code;
    private final String label;

    @javax.management.ConstructorParameters({"code", "label"})
    public ConstructedValue(int code, String label) {
        this.code = code;
        this.label = label;
    }

    public int getCode() { return code; }
    public String getLabel() { return label; }
}
```

`@javax.management.ConstructorParameters` is current and resides in the `java.management` module. `@java.beans.ConstructorProperties` is also supported by the spec, but resides in `java.desktop`. In `jlink` runtimes that exclude `java.desktop`, using `javax.management.ConstructorParameters` in modern management Java code offers a clear advantage.

The Javadoc states that if a constructor has both annotations, `javax.management.ConstructorParameters` takes precedence. The annotated constructor must have parameter names matching the getters/types; arbitrary field names cannot be used.

### 6.3. Mutable bean and getter-only interface

A public no-arg constructor with setters is a valid reconstruction path, though generally less suitable for immutable management snapshots. A getter-only interface can also be reconstructed as a proxy backed by `CompositeDataInvocationHandler`. Prefer the least mutable structure the application can use to avoid data races and invariant mismatches.

## 7. Referencing another MXBean without object serialization

An MXBean interface can reference another MXBean interface:

```java
public interface ChildMXBean {
    String getId();
}

public interface InventoryMXBean {
    ChildMXBean getChild();
}
```

Raw `InventoryMXBean.Child` returns **`ObjectName`**, with OpenType `SimpleType.OBJECTNAME`. Because the framework needs a name to locate the child, **both parent and child must be registered in the same `MBeanServer`**. A typed proxy for the parent can construct a `ChildMXBean` proxy to continue calling `getId()`.

For an unregistered object, reference mapping cannot guarantee a meaningful `ObjectName`. Never register the same MXBean object under multiple `ObjectName`s in the same `MBeanServer`: the Java SE 26 spec notes this creates ambiguity for references.

## 8. Metadata: `openType` and `originalType` descriptors

`MBeanServer.getMBeanInfo(name)` returns `MBeanInfo`. For an MXBean, `MBeanInfo` is **not always an `OpenMBeanInfo`** due to compatibility requirements.

Each `MBeanAttributeInfo`, `MBeanParameterInfo`, and `MBeanOperationInfo` carries descriptor fields:
- `JMX.OPEN_TYPE_FIELD` (`"openType"`) → the actual `OpenType<?>`.
- `JMX.ORIGINAL_TYPE_FIELD` (`"originalType"`) → string representation of the original Java type.

Specifically, `getRequests()` returning primitive `long`:
- `MBeanAttributeInfo.getType()` may be the string `"long"`.
- The `openType` descriptor is `SimpleType.LONG`.
- The raw value is a boxed `Long`.

The `MBeanInfo` descriptor has an `mxbean` field with the **string value `"true"`**, not `Boolean.TRUE`. This detail is verified in the fixture.

```java
MBeanInfo info = mbs.getMBeanInfo(objectName);
for (MBeanAttributeInfo attr : info.getAttributes()) {
    Object schema = attr.getDescriptor()
            .getFieldValue(JMX.OPEN_TYPE_FIELD);
    Object javaType = attr.getDescriptor()
            .getFieldValue(JMX.ORIGINAL_TYPE_FIELD);
    System.out.println(attr.getName()
            + " : " + javaType + " -> " + schema);
}
```

This snippet requires initialized `mbs`/`objectName`. In real programs, schema introspection is very useful for generic monitoring tools, but never print sensitive raw values of all attributes.

## 9. Building a real MXBean and testing 63 cases

The `MXBeanOpenTypesDemo.java` suite is a **standalone Java 17+ program** using only the standard JDK, requiring no external libraries.

It:
- Creates `MBeanServerFactory.newMBeanServer("example")` inside the JVM, without opening a remote JMX port.
- Registers `InventoryMXBean` and `ChildMXBean` under ObjectNames.
- Publishes scalars, `BigDecimal`, `Date`, `ObjectName`, enums, primitive arrays, collections, maps, records, and JavaBeans.
- Uses `MBeanServer.getAttribute` to verify **raw Open Data values** and `getMBeanInfo` descriptors.
- Uses `JMX.newMXBeanProxy` to verify reverse conversion from Open Data to Java types.
- Tests `MBeanServer.invoke` with integer and enum operations.
- Tests raw and typed `Mode` setter in both directions.
- Confirms `BadMXBean` returning `Object` is rejected with `NotCompliantMBeanException`.
- Unregisters both objects in `finally` without altering the global platform MBeanServer.

**QA:** 63 assertions passed on OpenJDK 24 using `javac --release 17`; no networking, RMI, credentials, or system data collection involved.

### 9.1. Complete runnable file — `MXBeanOpenTypesDemo.java`

Save the full source below into a file with the exact name:

```java
import java.math.BigDecimal;
import java.util.Arrays;
import java.util.Comparator;
import java.util.Date;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.SortedMap;
import java.util.SortedSet;
import java.util.TreeMap;
import java.util.TreeSet;
import javax.management.Attribute;
import javax.management.JMX;
import javax.management.MBeanAttributeInfo;
import javax.management.MBeanInfo;
import javax.management.MBeanOperationInfo;
import javax.management.MBeanServer;
import javax.management.MBeanServerFactory;
import javax.management.NotCompliantMBeanException;
import javax.management.ObjectName;
import javax.management.openmbean.ArrayType;
import javax.management.openmbean.CompositeData;
import javax.management.openmbean.CompositeType;
import javax.management.openmbean.OpenType;
import javax.management.openmbean.SimpleType;
import javax.management.openmbean.TabularData;
import javax.management.openmbean.TabularType;

public final class MXBeanOpenTypesDemo {
    private static int passed;

    static void check(String label, boolean ok) {
        if (!ok) throw new AssertionError("FAIL " + label);
        System.out.println("PASS " + label);
        passed++;
    }

    public enum Mode { READY, BUSY }

    public record Snapshot(long requests, String state, List<String> zones) {}

    public static final class LegacySample {
        private final int count;
        private final String comment;

        private LegacySample(int count, String comment) {
            this.count = count;
            this.comment = comment;
        }

        public int getCount() { return count; }
        public String getComment() { return comment; }

        public static LegacySample from(CompositeData data) {
            return new LegacySample(
                    (Integer) data.get("count"),
                    (String) data.get("comment"));
        }
    }

    public static final class ConstructedValue {
        private final int code;
        private final String label;

        @javax.management.ConstructorParameters({"code", "label"})
        public ConstructedValue(int code, String label) {
            this.code = code;
            this.label = label;
        }

        public int getCode() { return code; }
        public String getLabel() { return label; }
    }

    public interface ChildMXBean {
        String getId();
    }

    public static final class Child implements ChildMXBean {
        @Override public String getId() { return "child-1"; }
    }

    public interface InventoryMXBean {
        String getName();
        long getRequests();
        boolean isHealthy();
        BigDecimal getThreshold();
        Date getUpdatedAt();
        ObjectName getDependencyName();
        Mode getMode();
        int[] getCounters();
        int[][] getMatrix();
        List<String> getHosts();
        Set<Integer> getPorts();
        SortedSet<String> getRegions();
        Map<String, Integer> getLimits();
        SortedMap<String, String> getAliases();
        Snapshot getSnapshot();
        List<Snapshot> getSnapshots();
        Map<String, Snapshot> getSnapshotIndex();
        LegacySample getLegacySample();
        ConstructedValue getConstructedValue();
        ChildMXBean getChild();
        int add(int left, int right);
        Mode echoMode(Mode mode);
        void setMode(Mode mode);
    }

    public static final class Inventory implements InventoryMXBean {
        private final Child child;
        private final ObjectName dependencyName;
        private Mode mode = Mode.READY;

        Inventory(Child child, ObjectName dependencyName) {
            this.child = child;
            this.dependencyName = dependencyName;
        }

        @Override public String getName() { return "inventory"; }
        @Override public long getRequests() { return 42; }
        @Override public boolean isHealthy() { return true; }
        @Override public BigDecimal getThreshold() {
            return new BigDecimal("12.50");
        }
        @Override public Date getUpdatedAt() { return new Date(0); }
        @Override public ObjectName getDependencyName() {
            return dependencyName;
        }
        @Override public Mode getMode() { return mode; }
        @Override public void setMode(Mode mode) { this.mode = mode; }
        @Override public int[] getCounters() { return new int[]{3, 5}; }
        @Override public int[][] getMatrix() {
            return new int[][]{{1, 2}, {3, 4}};
        }
        @Override public List<String> getHosts() {
            return List.of("node-a", "node-b");
        }
        @Override public Set<Integer> getPorts() {
            return Set.of(8080, 9090);
        }
        @Override public SortedSet<String> getRegions() {
            return new TreeSet<>(Set.of("apac", "eu"));
        }
        @Override public Map<String, Integer> getLimits() {
            return Map.of("read", 10, "write", 20);
        }
        @Override public SortedMap<String, String> getAliases() {
            SortedMap<String, String> result = new TreeMap<>();
            result.put("a", "alpha");
            result.put("b", "beta");
            return result;
        }
        @Override public Snapshot getSnapshot() {
            return new Snapshot(42, "ready", List.of("apac", "eu"));
        }
        @Override public List<Snapshot> getSnapshots() {
            return List.of(new Snapshot(1, "ready", List.of("apac")),
                    new Snapshot(2, "busy", List.of("eu")));
        }
        @Override public Map<String, Snapshot> getSnapshotIndex() {
            return Map.of("main", getSnapshot());
        }
        @Override public LegacySample getLegacySample() {
            return new LegacySample(7, "compat");
        }
        @Override public ConstructedValue getConstructedValue() {
            return new ConstructedValue(9, "annotation");
        }
        @Override public ChildMXBean getChild() {
            return child;
        }
        @Override public int add(int left, int right) {
            return left + right;
        }
        @Override public Mode echoMode(Mode mode) { return mode; }
    }

    public interface BadMXBean {
        Object getArbitrary();
    }

    public static final class Bad implements BadMXBean {
        @Override public Object getArbitrary() { return new Object(); }
    }

    static MBeanAttributeInfo attribute(MBeanInfo info, String name) {
        for (MBeanAttributeInfo a : info.getAttributes()) {
            if (name.equals(a.getName())) return a;
        }
        throw new AssertionError("Missing JMX attribute " + name);
    }

    static OpenType<?> openType(MBeanInfo info, String attr) {
        Object value = attribute(info, attr).getDescriptor()
                .getFieldValue(JMX.OPEN_TYPE_FIELD);
        if (!(value instanceof OpenType<?> openType)) {
            throw new AssertionError("No OpenType for " + attr);
        }
        return openType;
    }

    public static void main(String[] args) throws Exception {
        MBeanServer mbs = MBeanServerFactory.newMBeanServer("example");
        ObjectName inventoryName = new ObjectName("example:type=Inventory");
        ObjectName childName = new ObjectName("example:type=Child");
        Child child = new Child();
        Inventory inventory = new Inventory(child, childName);
        try {
            mbs.registerMBean(child, childName);
            mbs.registerMBean(inventory, inventoryName);

            check("mxbean-interface-recognized",
                    JMX.isMXBeanInterface(InventoryMXBean.class));
            check("child-mxbean-interface-recognized",
                    JMX.isMXBeanInterface(ChildMXBean.class));
            check("local-mbean-registered",
                    mbs.isRegistered(inventoryName));
            MBeanInfo info = mbs.getMBeanInfo(inventoryName);
            check("mxbean-descriptor-flag",
                    "true".equals(String.valueOf(
                            info.getDescriptor().getFieldValue(
                                    JMX.MXBEAN_FIELD))));

            check("string-simple-open-type",
                    openType(info, "Name").equals(SimpleType.STRING));
            check("long-simple-open-type",
                    openType(info, "Requests").equals(SimpleType.LONG));
            check("boolean-simple-open-type",
                    openType(info, "Healthy").equals(SimpleType.BOOLEAN));
            check("bigdecimal-simple-open-type",
                    openType(info, "Threshold").equals(
                            SimpleType.BIGDECIMAL));
            check("date-simple-open-type",
                    openType(info, "UpdatedAt").equals(SimpleType.DATE));
            check("objectname-simple-open-type",
                    openType(info, "DependencyName").equals(
                            SimpleType.OBJECTNAME));
            check("enum-maps-to-simple-string",
                    openType(info, "Mode").equals(SimpleType.STRING));
            check("primitive-int-array-open-type",
                    openType(info, "Counters").equals(
                            ArrayType.getPrimitiveArrayType(int[].class)));
            check("multidimensional-primitive-array-open-type",
                    openType(info, "Matrix") instanceof ArrayType<?>
                    && ((ArrayType<?>) openType(info, "Matrix"))
                            .getDimension() == 2);
            check("list-maps-to-array-open-type",
                    openType(info, "Hosts").equals(
                            new ArrayType<>(1, SimpleType.STRING)));
            check("set-maps-to-array-open-type",
                    openType(info, "Ports").equals(
                            new ArrayType<>(1, SimpleType.INTEGER)));
            check("sortedset-maps-to-array-open-type",
                    openType(info, "Regions").equals(
                            new ArrayType<>(1, SimpleType.STRING)));
            check("map-maps-to-tabular-type",
                    openType(info, "Limits") instanceof TabularType);
            check("sortedmap-maps-to-tabular-type",
                    openType(info, "Aliases") instanceof TabularType);
            check("record-maps-to-composite-type",
                    openType(info, "Snapshot") instanceof CompositeType);
            check("list-of-records-maps-to-array",
                    openType(info, "Snapshots") instanceof ArrayType<?>);
            check("map-of-records-maps-to-tabular",
                    openType(info, "SnapshotIndex")
                            instanceof TabularType);
            check("constructor-annotated-bean-maps-to-composite",
                    openType(info, "ConstructedValue")
                            instanceof CompositeType);
            check("primitive-attribute-metadata-original-type",
                    attribute(info, "Requests").getType().equals("long"));
            check("bean-maps-to-composite-type",
                    openType(info, "LegacySample")
                            instanceof CompositeType);
            check("mxbean-reference-maps-to-objectname",
                    openType(info, "Child").equals(
                            SimpleType.OBJECTNAME));
            check("original-java-type-retained-in-descriptor",
                    String.valueOf(attribute(info, "Hosts")
                            .getDescriptor().getFieldValue(
                                    JMX.ORIGINAL_TYPE_FIELD))
                            .contains("java.util.List"));

            check("raw-long-is-boxed",
                    mbs.getAttribute(inventoryName, "Requests")
                            instanceof Long);
            check("raw-boolean-is-boxed",
                    mbs.getAttribute(inventoryName, "Healthy")
                            instanceof Boolean);
            check("raw-enum-is-string",
                    "READY".equals(
                            mbs.getAttribute(inventoryName, "Mode")));
            check("raw-list-is-string-array",
                    Arrays.equals((String[]) mbs.getAttribute(
                            inventoryName, "Hosts"),
                            new String[] {"node-a", "node-b"}));
            Object[] ports = (Object[]) mbs.getAttribute(
                    inventoryName, "Ports");
            check("raw-set-is-integer-array",
                    ports.length == 2
                            && Arrays.asList(ports)
                            .containsAll(List.of(8080, 9090)));
            check("raw-primitive-array-is-primitive-array",
                    Arrays.equals((int[]) mbs.getAttribute(
                            inventoryName, "Counters"),
                            new int[] {3, 5}));
            check("raw-nested-primitive-array",
                    Arrays.deepEquals((int[][]) mbs.getAttribute(
                            inventoryName, "Matrix"),
                            new int[][] {{1, 2}, {3, 4}}));
            TabularData rawMap = (TabularData) mbs.getAttribute(
                    inventoryName, "Limits");
            check("raw-map-is-tabular-data",
                    rawMap.size() == 2
                    && rawMap.getTabularType().getIndexNames()
                            .equals(List.of("key")));
            check("tabular-row-has-key-value",
                    ((Integer)((CompositeData) rawMap.get(
                            new Object[] {"read"})).get("value")) == 10);
            check("raw-sorted-map-is-tabular-data",
                    mbs.getAttribute(inventoryName, "Aliases")
                            instanceof TabularData);
            CompositeData rawRecord = (CompositeData)
                    mbs.getAttribute(inventoryName, "Snapshot");
            check("raw-record-is-compositedata",
                    rawRecord.get("requests").equals(42L)
                    && rawRecord.get("state").equals("ready"));
            check("record-list-field-maps-to-string-array",
                    Arrays.equals(
                            (String[]) rawRecord.get("zones"),
                            new String[] {"apac", "eu"}));
            check("raw-list-of-records-compositedata-array",
                    mbs.getAttribute(inventoryName, "Snapshots")
                            instanceof CompositeData[]);
            TabularData rawIndex = (TabularData) mbs.getAttribute(
                    inventoryName, "SnapshotIndex");
            check("raw-tabular-map-nested-composite",
                    ((CompositeData)((CompositeData) rawIndex.get(
                            new Object[] {"main"})).get("value"))
                            .get("state").equals("ready"));
            CompositeData rawBean = (CompositeData)
                    mbs.getAttribute(inventoryName, "LegacySample");
            check("raw-bean-compositedata-getters",
                    rawBean.get("count").equals(7)
                    && rawBean.get("comment").equals("compat"));
            CompositeData rawConstructed = (CompositeData)
                    mbs.getAttribute(inventoryName, "ConstructedValue");
            check("raw-constructor-annotated-bean-composite",
                    rawConstructed.get("code").equals(9)
                    && rawConstructed.get("label").equals("annotation"));
            check("raw-mxbean-reference-is-objectname",
                    childName.equals(mbs.getAttribute(
                            inventoryName, "Child")));

            InventoryMXBean proxy = JMX.newMXBeanProxy(
                    mbs, inventoryName, InventoryMXBean.class);
            check("proxy-long-return",
                    proxy.getRequests() == 42);
            check("proxy-enum-reconstructed",
                    proxy.getMode() == Mode.READY);
            check("proxy-list-reconstructed",
                    proxy.getHosts().equals(
                            List.of("node-a", "node-b")));
            check("proxy-set-reconstructed",
                    proxy.getPorts().equals(
                            Set.of(8080, 9090)));
            check("proxy-sortedset-reconstructed",
                    proxy.getRegions().equals(
                            new TreeSet<>(Set.of("apac", "eu"))));
            check("proxy-map-reconstructed",
                    proxy.getLimits().equals(
                            Map.of("read", 10, "write", 20)));
            check("proxy-sortedmap-reconstructed",
                    proxy.getAliases().firstKey().equals("a"));
            check("proxy-record-reconstructed",
                    proxy.getSnapshot().equals(
                            new Snapshot(42, "ready",
                                    List.of("apac", "eu"))));
            check("proxy-list-record-reconstructed",
                    proxy.getSnapshots().size() == 2
                    && proxy.getSnapshots().get(1).state().equals("busy"));
            check("proxy-map-record-reconstructed",
                    proxy.getSnapshotIndex().get("main")
                            .requests() == 42);
            check("proxy-bean-static-from",
                    proxy.getLegacySample().getCount() == 7);
            check("proxy-constructor-annotated-bean-reconstructed",
                    proxy.getConstructedValue().getCode() == 9
                    && proxy.getConstructedValue().getLabel()
                            .equals("annotation"));
            check("proxy-mxbean-reference",
                    proxy.getChild().getId().equals("child-1"));

            check("raw-add-operation",
                    mbs.invoke(inventoryName, "add",
                            new Object[]{2, 3},
                            new String[]{"int", "int"})
                            .equals(5));
            check("raw-enum-param-string",
                    mbs.invoke(inventoryName, "echoMode",
                            new Object[]{"BUSY"},
                            new String[]{"java.lang.String"})
                            .equals("BUSY"));
            check("proxy-enum-parameter",
                    proxy.echoMode(Mode.BUSY) == Mode.BUSY);
            proxy.setMode(Mode.BUSY);
            check("proxy-setter-enum",
                    proxy.getMode() == Mode.BUSY);
            mbs.setAttribute(inventoryName,
                    new Attribute("Mode", "READY"));
            check("raw-setter-enum-string",
                    proxy.getMode() == Mode.READY);

            boolean invalidRejected = false;
            try {
                mbs.registerMBean(new Bad(),
                        new ObjectName("example:type=Bad"));
            } catch (NotCompliantMBeanException expected) {
                invalidRejected = true;
            }
            check("unmapped-object-type-rejected",
                    invalidRejected);

            // Every check uses local MBeanServer only; no JMX remote listener.
            check("jmx-open-type-class-hierarchy",
                    OpenType.class.isAssignableFrom(
                            SimpleType.class)
                    && OpenType.class.isAssignableFrom(
                            CompositeType.class)
                    && OpenType.class.isAssignableFrom(
                            TabularType.class)
                    && OpenType.class.isAssignableFrom(
                            ArrayType.class));
            System.out.println("passed=" + passed);
        } finally {
            if (mbs.isRegistered(inventoryName))
                mbs.unregisterMBean(inventoryName);
            if (mbs.isRegistered(childName))
                mbs.unregisterMBean(childName);
        }
    }
}
```

### 9.2. Compiling and running

In the directory containing `MXBeanOpenTypesDemo.java`:

```bash
javac --release 17 -encoding UTF-8 MXBeanOpenTypesDemo.java
java MXBeanOpenTypesDemo
```

The JMX classes reside in the `java.management` module. If creating a separate **named module**, add:

```java
module example.management {
    requires java.management;
}
```

This `module-info.java` snippet is only for a JPMS project with valid packages and source layout; the default fixture runs on the classpath, so do not place `module-info.java` next to the current source.

### 9.3. Verified stdout on OpenJDK 24

```text
PASS mxbean-interface-recognized
PASS child-mxbean-interface-recognized
PASS local-mbean-registered
PASS mxbean-descriptor-flag
PASS string-simple-open-type
PASS long-simple-open-type
PASS boolean-simple-open-type
PASS bigdecimal-simple-open-type
PASS date-simple-open-type
PASS objectname-simple-open-type
PASS enum-maps-to-simple-string
PASS primitive-int-array-open-type
PASS multidimensional-primitive-array-open-type
PASS list-maps-to-array-open-type
PASS set-maps-to-array-open-type
PASS sortedset-maps-to-array-open-type
PASS map-maps-to-tabular-type
PASS sortedmap-maps-to-tabular-type
PASS record-maps-to-composite-type
PASS list-of-records-maps-to-array
PASS map-of-records-maps-to-tabular
PASS constructor-annotated-bean-maps-to-composite
PASS primitive-attribute-metadata-original-type
PASS bean-maps-to-composite-type
PASS mxbean-reference-maps-to-objectname
PASS original-java-type-retained-in-descriptor
PASS raw-long-is-boxed
PASS raw-boolean-is-boxed
PASS raw-enum-is-string
PASS raw-list-is-string-array
PASS raw-set-is-integer-array
PASS raw-primitive-array-is-primitive-array
PASS raw-nested-primitive-array
PASS raw-map-is-tabular-data
PASS tabular-row-has-key-value
PASS raw-sorted-map-is-tabular-data
PASS raw-record-is-compositedata
PASS record-list-field-maps-to-string-array
PASS raw-list-of-records-compositedata-array
PASS raw-tabular-map-nested-composite
PASS raw-bean-compositedata-getters
PASS raw-constructor-annotated-bean-composite
PASS raw-mxbean-reference-is-objectname
PASS proxy-long-return
PASS proxy-enum-reconstructed
PASS proxy-list-reconstructed
PASS proxy-set-reconstructed
PASS proxy-sortedset-reconstructed
PASS proxy-map-reconstructed
PASS proxy-sortedmap-reconstructed
PASS proxy-record-reconstructed
PASS proxy-list-record-reconstructed
PASS proxy-map-record-reconstructed
PASS proxy-bean-static-from
PASS proxy-constructor-annotated-bean-reconstructed
PASS proxy-mxbean-reference
PASS raw-add-operation
PASS raw-enum-param-string
PASS proxy-enum-parameter
PASS proxy-setter-enum
PASS raw-setter-enum-string
PASS unmapped-object-type-rejected
PASS jmx-open-type-class-hierarchy
passed=63
```

**Result:** `javac --release 17` PASS, `java MXBeanOpenTypesDemo` PASS with **63/63 assertions**. A local MBeanServer was created and cleaned up. Map/Set rows do not depend on arbitrary iteration order.

### 9.4. Key assertion groups

| Group | Representative assertions | What is proven |
| --- | --- | --- |
| MXBean identification | `mxbean-interface-recognized` | Interface with `MXBean` suffix is recognized |
| Metadata | `mxbean-descriptor-flag`, `original-java-type-retained-in-descriptor` | Descriptor distinguishes schema and original type |
| Scalar | `long/boolean/bigdecimal-simple-open-type` | Correct `SimpleType` |
| Arrays | `primitive-int-array-open-type`, `multidimensional-primitive-array-open-type` | Primitive arrays preserve type |
| Collections | `list/set/sortedset-maps-to-array-open-type` | List/Set → arrays |
| Maps | `map-maps-to-tabular-type`, `tabular-row-has-key-value` | Map → `TabularData` |
| Record | `raw-record-is-compositedata` | Record → `CompositeData` |
| Nested data | `raw-tabular-map-nested-composite` | `Map<String,Snapshot>` → `TabularData` containing `CompositeData` |
| Inverse record | `proxy-record-reconstructed` | Canonical constructor |
| Inverse bean | `proxy-bean-static-from` | Static `from(CompositeData)` |
| Annotated constructor | `proxy-constructor-annotated-bean-reconstructed` | `ConstructorParameters` |
| Enum | `raw-enum-is-string`, `proxy-enum-parameter` | String ↔ enum |
| MXBean reference | `raw-mxbean-reference-is-objectname`, `proxy-mxbean-reference` | `ObjectName` ↔ child proxy |
| Unsupported | `unmapped-object-type-rejected` | Return `Object` is not convertible |

Do not interpret “63/63” as proving every Java class is convertible; the tests only cover the listed types. The Java SE 26 documentation specifies constraints for all remaining types.

## 10. Common pitfalls in MXBean mapping

**1. Thinking raw generic JMX returns Java `List`/`Map`/`Record`.**  
No: List → array, Map → `TabularData`, record → `CompositeData`.

**2. Confusing schema with value.**  
`CompositeType`/`TabularType` are schemas; `CompositeData`/`TabularData` are values.

**3. Boxing all primitive arrays.**  
Raw `int[]` does not turn into `Integer[]`.

**4. Assuming enums are transmitted as Java enum instances.**  
The raw value is the constant name as a `String`; the proxy reconstructs the enum.

**5. Relying on Set order.**  
`Set` guarantees no iteration order; do not assert array elements by index position.

**6. Using `SortedSet`/`SortedMap` with a custom `Comparator`.**  
MXBean mapping requires natural `Comparable` ordering and can fail if a non-null comparator is present.

**7. Putting `Object`, `Stream<T>`, or raw generic collections in the interface without verifying mapping.**  
Use only spec-supported types or DTOs with convertible getters/record components.

**8. Thinking `Serializable` solves every error.**  
MXBean does not use Java serialization as an automatic substitute for Open Types.

**9. Using recursive object graphs in `CompositeType`.**  
A self-referential type like `Node getNext()` is not convertible; flatten into IDs or a non-recursive list.

**10. Colliding getter names on a JavaBean.**  
`getOwner()` and `isOwner()` both map to the `owner` item and can be invalid.

**11. Confusing attribute `Requests` with `CompositeData` item `requests`.**  
Naming rules differ at the two layers.

**12. Thinking records are not supported by MXBean.**  
Record mapping is current, and the canonical constructor handles reconstruction.

**13. Using an empty record.**  
Per Java SE 26, a record with zero components is not convertible.

**14. Testing only the Java → `CompositeData` direction.**  
If clients use typed proxies or an operation accepts a DTO, you must also test inverse mapping.

**15. Using a getter-only bean without `from`/constructor/setters where reconstruction is required.**  
Leads to `InvalidObjectException` or wrapped exceptions.

**16. Treating `@java.beans.ConstructorProperties` as the only option.**  
`@javax.management.ConstructorParameters` and record canonical constructors exist; consider the `java.desktop` runtime dependency.

**17. Reading `MBeanAttributeInfo.getType()` assuming it is always the `OpenType`.**  
Read the `JMX.OPEN_TYPE_FIELD` descriptor.

**18. Comparing the `mxbean` descriptor field to `Boolean.TRUE`.**  
The Javadoc specifies it is the String `"true"`.

**19. Using an arbitrary unregistered `ChildMXBean` object.**  
MXBean references require an `ObjectName` registered in the same `MBeanServer`.

**20. Assuming MXBean secures remote JMX automatically.**  
MXBean only addresses data structure; remote JMX requires dedicated authentication, authorization, TLS, and network policies.

**21. Returning a `Map` or `CompositeData` with an unbounded number of rows/items.**  
Can cause memory pressure, monitoring stalls, and serialization overhead.

**22. Exposing secrets via management getters.**  
Scalars/Strings/`CompositeData` can still leak passwords, tokens, and sensitive data.

**23. Renaming fields/enums without considering existing clients.**  
Open Data schemas and typed models are contracts requiring versioning.

**24. Using getters with side effects or long network I/O.**  
Monitoring polling can trigger business actions or slow down the application.

**25. Ignoring JPMS exports/visibility.**  
In named modules, the converter needs reflective access to public types/accessors/constructors.

## 11. Designing MXBeans for production

### 11.1. Define dedicated snapshot DTOs

Instead of directly exposing a domain object holding database connections, threads, security credentials, or complex structures, expose a small record:

```java
public record CapacitySnapshot(
        long used,
        long capacity,
        long observedAtEpochMillis) {}
```

This is a snippet usable as a return type. The implementation must capture values **consistently**, rather than calling separate getters on mutating state without synchronization.

### 11.2. Keep schemas and units stable

A name like `getLatency()` does not state its unit. Prefer `getLatencyMillis()` or clear metric documentation. Changing `state` to `status` in a record alters the raw `CompositeData` item name, breaking dashboards calling `data.get("state")`.

With enums, renaming constants can also break older clients during reconstruction. Whenever changing an MXBean contract, record a changelog and test backward compatibility.

### 11.3. Managing data volume and concurrency

- Limit row/column counts and nesting depth in `TabularData` and `CompositeData`.
- Never return a live mutable collection being modified by another thread.
- Use immutable snapshots, `List.copyOf`, or `Map.copyOf` where appropriate.
- Never place private keys, access tokens, passwords, or personal data in getters.
- Never let a management operation execute dangerous actions without authorization/auditing.
- Define timeouts/size limits when generic monitoring invokes CPU- or I/O-heavy getters.

### 11.4. Remote JMX is a separate security boundary

The lab uses a local `MBeanServer` with no open ports. If a service genuinely enables remote JMX/RMI:
- Configure authentication/TLS per deployment policy.
- Restrict network bindings and firewalls.
- Scope read/write/invoke permissions.
- Audit operations and minimize metadata exposure.
- Never expose remote JMX publicly just because MXBeans are used.
- Never trust an `ObjectName` supplied by a client as an authorized target resource.

## 12. Difference between mapping errors and runtime errors

### 12.1. OpenDataException

Typically an error converting **Java → OpenType/Open Data**, such as an unconvertible Java type, invalid getters, or a `SortedSet` with a non-null `Comparator` at runtime. When registering an invalid interface, JMX may wrap this in `NotCompliantMBeanException`.

### 12.2. InvalidObjectException

Typically relates to **Open Data → Java** when a type is not reconstructible, a required item is missing, or an enum string matches no constant. Exceptions may be wrapped in `RuntimeMBeanException` or `UndeclaredThrowableException` depending on the call path.

Never catch everything and return dummy values. Inspect the root cause and identify which conversion direction is failing.

### 12.3. MBeanInfo and OpenMBeanInfo

MXBeans use Open Types, yet `MBeanInfo` is designed to maintain compatibility with MBean tooling; do not force-cast the instance to `OpenMBeanInfo`. To inspect the Open Data schema, read the `openType`/`originalType` descriptor fields.

## 13. Checklist when writing and testing MXBeans

- [ ] Public interface, name ending in `MXBean` or explicitly annotated with `@MXBean`.
- [ ] `requires java.management` declared if the project is a named module.
- [ ] Every attribute/operation return type and parameter has a valid mapping.
- [ ] Parameters are reconstructible; typed proxy return types are reconstructible.
- [ ] Uses records or small getter DTOs; avoids arbitrary objects and recursive graphs.
- [ ] Raw `getAttribute` tested with `String[]`, `CompositeData`, `TabularData`.
- [ ] Typed `JMX.newMXBeanProxy` tested to verify inverse conversion.
- [ ] For custom beans, appropriate `from(CompositeData)`/record/`@ConstructorParameters` used.
- [ ] Does not rely on Set/Map iteration order; verifies `SortedSet`/`SortedMap` comparator rules.
- [ ] Keeps attribute names and composite item names accurate.
- [ ] Reads `JMX.OPEN_TYPE_FIELD` and `JMX.ORIGINAL_TYPE_FIELD`.
- [ ] Does not treat `MBeanInfo.mxbean` as a Java boolean.
- [ ] Registers child MXBeans in the same server if `ObjectName` mapping is needed.
- [ ] Bounds data size, timeouts, and side effects in getters.
- [ ] Preserves schema, unit, and enum constant compatibility.
- [ ] Secures remote JMX separately; exposes no secrets.
- [ ] Tested under the actual production JDK/provider/module configuration.
- [ ] Uses no deprecated/removed APIs for new mappings.

## 14. Self-check questions

**1. What is an `OpenType`?**  
An object describing the schema of Open Data, not the value itself.

**2. How many primary `OpenType` subclasses exist?**  
Four: `SimpleType`, `ArrayType`, `CompositeType`, and `TabularType`.

**3. What does `List<String>` become in raw form?**  
`String[]` with an `ArrayType` of `SimpleType.STRING`.

**4. What does `Map<String,Integer>` become in raw form?**  
`TabularData` with `key`/`value` rows indexed by `key`.

**5. Does raw `int[]` turn into `Integer[]`?**  
No, it stays primitive `int[]`.

**6. What does `enum Mode` become in raw form?**  
The enum constant name as a `String`.

**7. What does `record Snapshot` become in raw form?**  
`CompositeData` under a `CompositeType` whose items match the record component names.

**8. Does a record need `@ConstructorParameters` to be reconstructed?**  
No, the canonical constructor can be used.

**9. What item name does JavaBean `getCount` become?**  
`count` (lowercase) inside `CompositeData`.

**10. What attribute name does MXBean `getRequests` become?**  
`Requests` (uppercase R).

**11. When must a type be reconstructible?**  
For MXBean operation parameters, and for return values of a typed MXBean proxy.

**12. What signature must the static factory have?**  
`public static T from(CompositeData cd)`.

**13. What constructor annotation resides in `java.management`?**  
`@javax.management.ConstructorParameters`.

**14. What does a `ChildMXBean` reference become in raw form?**  
The `ObjectName` of the child registered in the same `MBeanServer`.

**15. Is checking `MBeanInfo.getType` enough to know the `OpenType`?**  
No, inspect the `openType` descriptor.

**16. Does the `mxbean` descriptor field hold `Boolean.TRUE`?**  
No, it holds the string `"true"` per the spec.

**17. Why is `Object getArbitrary` not convertible?**  
`Object` has no public getter/record schema structure to map to an arbitrary Open Type.

**18. Does 63/63 PASS prove every Java type is convertible?**  
No. Only the types and inverse conversions covered in the demo on OpenJDK 24.

**19. Does using MXBean automatically enable remote JMX?**  
No. Local registration and remote connectors are two separate steps.

**20. Does MXBean replace JMX authentication/authorization?**  
No. It only governs data type representation and conversion.

## 15. Current authoritative references

- [Oracle Java SE 26 — `javax.management.MXBean`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MXBean.html): mapping specification, records, collections, maps, reconstructibility, MXBean references, `MBeanInfo`, and exceptions.
- [Oracle Java SE 26 — `OpenType`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/OpenType.html): four subclasses, allowed class names.
- [Oracle Java SE 26 — `SimpleType`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/SimpleType.html): scalar Open Types.
- [Oracle Java SE 26 — `ArrayType`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/ArrayType.html): primitive/object arrays, dimensions.
- [Oracle Java SE 26 — `CompositeType`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/CompositeType.html): fields schema.
- [Oracle Java SE 26 — `CompositeData`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/CompositeData.html): raw structured values.
- [Oracle Java SE 26 — `TabularType`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/TabularType.html): table schema, index names.
- [Oracle Java SE 26 — `TabularData`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/TabularData.html): table values.
- [Oracle Java SE 26 — `JMX`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/JMX.html): typed MXBean proxy and descriptor constants.
- [Oracle Java SE 26 — `MBeanServer`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MBeanServer.html): registration, `getAttribute`, `invoke`.
- [Oracle Java SE 26 — `ConstructorParameters`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/ConstructorParameters.html): immutable DTO reconstruction.
- [Oracle Java SE 26 — `CompositeDataView`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/CompositeDataView.html): custom composite conversion.
- [Oracle JMX Guide](https://docs.oracle.com/en/java/javase/25/jmx/java-management-extensions-guide.pdf): overview of MXBean use cases.

**Remember:** MXBean allows only Java types that have defined Open Type mappings. List → array, Map → `TabularData`, enum → String, record/JavaBean → `CompositeData`, MXBean reference → `ObjectName`. Raw JMX clients consume standard types; typed proxies reconstruct Java DTOs **when reconstructible**. Design monitoring data to be small, non-recursive, and schema-stable, secure the JMX endpoint, and test both raw and typed call paths.