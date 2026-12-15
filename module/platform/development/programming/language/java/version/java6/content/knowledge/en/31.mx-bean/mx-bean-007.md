# Descriptor, DescriptorKey, and Extended MXBean Metadata — Java 17+

## 1. Why is metadata needed in MXBeans?

An `MXBean` publishes attributes and operations through Java Management Extensions (**JMX**) as data types mappable to **Open Data**. A dashboard or administrative tool can query `MBeanInfo`, discover a `long` attribute named `Requests`, and display its current value. Yet it still needs additional semantic details:

- Are the units requests, bytes, milliseconds, or percentages?
- Is the attribute a cumulative **counter** or an up/down **gauge**?
- Are there `minValue`/`maxValue` bounds published for operators?
- What do an operation's parameters mean?
- Since which version has this model been provided?
- How was the original Java type converted into an Open Type?
- How can a UI read application-extended fields without breaking compatibility with a generic JMX client?

The current APIs in `java.management` handle **description**, without automatically **enforcing business rules**:

1. **`Descriptor`:** a set of **name → value** fields attached to a JMX info object.
2. **`@DescriptorKey`:** a meta-annotation specifying which element of a **custom annotation** contributes its value to which `Descriptor` field.
3. **`MBeanInfo` and `MBean*Info` classes:** metadata for the whole MBean, attribute, operation, parameter, constructor, or notification; these classes expose `getDescriptor()`.
4. **`ImmutableDescriptor` and `DescriptorSupport`:** two implementations holding immutable and mutable field sets respectively.
5. **MXBean Open Type descriptors:** JMX-generated fields (`mxbean`, `interfaceClassName`, `openType`, `originalType`) and application-defined fields (`units`, `metricType`, `com.example.note`, etc.).

**Objective:** understand where metadata lives; write Java annotations using `@DescriptorKey`; read metadata at every level; check field conflicts; distinguish description from validation enforcement; compile and run two examples on **Java 17+**, compatible with Java 21/25.

**Applicable Special Note:** covers only knowledge still valid on modern JDKs. `Descriptor`/`DescriptorKey` were added to JMX in Java 6 yet are not legacy APIs; no deprecated JDK internals are needed, and opening remote JMX without TLS/authentication is discouraged.

## 2. What is a `Descriptor`, and where is it attached?

`javax.management.Descriptor` is an interface containing fields with case-insensitive names. For an MXBean, the structure looks like:

```text
@MXBean interface CounterMXBean
          |
          | registerMBean(...)
          v
MBeanServer.getMBeanInfo(ObjectName)
          |
          +-- MBeanInfo.getDescriptor()
          |     mxbean = "true"
          |     interfaceClassName = "..."
          |     com.example.note = "In-process counter MXBean"
          |
          +-- MBeanAttributeInfo("Requests").getDescriptor()
          |     units = "requests"
          |     metricType = "counter"
          |     openType = SimpleType.LONG
          |
          +-- MBeanAttributeInfo("Threshold").getDescriptor()
          |     minValue = Integer(0)
          |     maxValue = Integer(100)
          |
          +-- MBeanOperationInfo("record").getDescriptor()
          |     com.example.note = "Add a positive batch"
          |
          +-- MBeanParameterInfo("amount").getDescriptor()
                com.example.note = "Positive batch size"
```

This diagram reflects the structure **verified by the program in section 7**. Do not confuse descriptors across different levels: `com.example.note` on **`MBeanInfo`** is distinct from the same field name on an **operation** or **parameter**. Fields from the MBean level are not automatically copied into every attribute.

### 2.1. Classes providing descriptors

| Object | Purpose | Accessing Descriptor |
| --- | --- | --- |
| `MBeanInfo` | Management model of the entire MBean. | `info.getDescriptor()` |
| `MBeanAttributeInfo` | Attribute, Java/Open Data type, readable/writable flags. | `attribute.getDescriptor()` |
| `MBeanOperationInfo` | Operation, return type, impact, and signature. | `operation.getDescriptor()` |
| `MBeanParameterInfo` | Metadata of one operation parameter. | `operation.getSignature()[i].getDescriptor()` |
| `MBeanConstructorInfo` | Constructor metadata for applicable MBean types. | `constructor.getDescriptor()` |
| `MBeanNotificationInfo` | Notification types emitted by the MBean. | `notification.getDescriptor()` |

Although `MBeanServerConnection.getMBeanInfo(name)` returns info for both Standard MBeans and MXBeans, **not every field exists on every element**. When writing a JMX collector, handle null fields and verify types properly rather than reading at the wrong level and blaming a JVM bug.

### 2.2. Important methods

```java
Descriptor descriptor = attribute.getDescriptor();

Object unit = descriptor.getFieldValue("units");
String[] fieldNames = descriptor.getFieldNames();
Object[] selected = descriptor.getFieldValues(
        "units", "metricType", "openType");
```

**This is a snippet**, requiring an `MBeanAttributeInfo attribute` read from `MBeanInfo` and `javax.management.*` imports. Current methods include:
- `getFieldValue(String)`, `getFieldNames()`, `getFields()`, and `getFieldValues(String...)`;
- `setField`, `setFields`, `removeField` for **mutable** descriptors;
- `isValid()`, `clone()`, `equals()`, and `hashCode()` per contract.

Field names are **case-insensitive**: `"units"` and `"UNITS"` refer to the same field. Never define two keys differing only in letter case. Each field value is an `Object`, **not a String by default**: `openType` is an `OpenType`; `minValue` from an `int` annotation element is an `Integer`; `mxbean` by descriptor convention is usually the String `"true"`.

### 2.3. Standard fields and custom fields

| Field | Common location | Meaning and notes |
| --- | --- | --- |
| `mxbean` | `MBeanInfo` | String `"true"`/`"false"`; do not cast to `Boolean`. |
| `interfaceClassName` | `MBeanInfo` | Java management interface name per `Class.getName()`. |
| `immutableInfo` | `MBeanInfo` | String `"true"` declaring `MBeanInfo` will not change during the MBean's lifetime. |
| `infoTimeout` | `MBeanInfo` | Hint for how long metadata is unlikely to change; does not force caching. |
| `openType` | Attribute/operation/parameter | `OpenType` instance (e.g., `SimpleType.LONG`). |
| `originalType` | Attribute/operation/parameter | Original Java type name on the MXBean before Open Data mapping. |
| `units` | Attribute/operation/parameter | Units, e.g., `"bytes"`, `"seconds"`, `"requests"`. |
| `metricType` | Attribute/operation | By convention `"counter"` or `"gauge"`. |
| `minValue` / `maxValue` | Attribute/parameter | Bounds that should match the mapped data type; **not automatically enforced**. |
| `defaultValue` / `legalValues` | Attribute/parameter | Default value / set of legal values documented for clients. |
| `since` / `deprecated` | Multiple levels | Version introduced or recommended for replacement in the **management model**, not claiming a Java API was removed. |
| `descriptionResourceKey` | Multiple levels | Key enabling clients to localize descriptions if supported. |
| `descriptionResourceBundleBaseName` | Multiple levels | ResourceBundle name accompanying the key; JMX does not auto-translate for every UI. |
| `severity` | Notification | Severity level per JMX convention. |
| `com.example.note` | Custom | Application-defined metadata; clients must explicitly understand the schema. |

`javax.management.JMX` defines constants for standard keys such as `JMX.MXBEAN_FIELD`, `JMX.OPEN_TYPE_FIELD`, and `JMX.ORIGINAL_TYPE_FIELD`. When defining custom field names, **include a dot and namespace** (`com.example.note`, `org.acme.owner`). The Javadoc commits that future JMX-defined standard field names will not contain dots, reducing collision risks.

### 2.4. `Descriptor` differs from JavaBeans `BeanDescriptor` and JSON Schema

`javax.management.Descriptor` is metadata for **JMX MBeans**, not `java.beans.BeanDescriptor`, OpenAPI schemas, or annotation processors. The JMX way to read it is `getMBeanInfo()` and `getDescriptor()`, without reflecting into internal JVM classes or parsing `MBeanInfo.toString()`.

MXBeans still expose **live values via `getAttribute`/`invoke`**, while `Descriptor` helps tools interpret their meaning. Never use `Descriptor` as a substitute for live metric values or to store large event histories.

## 3. `@DescriptorKey` is a meta-annotation

A common pitfall: **`@DescriptorKey` is not an annotation placed directly on an MXBean getter**. It is placed on **a method declaring an element of another annotation**. For example:

```java
@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface Units {
    @DescriptorKey("units")
    String value();
}
```

Then:

```java
@MXBean
public interface MetricsMXBean {
    @Units("requests")
    long getRequests();
}
```

These two blocks are **snippets** requiring imports. When the interface becomes an MXBean, JMX processes `@Units("requests")` on the getter, extracts the `value()` element marked by `@DescriptorKey("units")`, and adds `units=requests` to the descriptor of attribute `Requests`.

**Four conditions to remember:**
1. `@DescriptorKey` resides in `javax.management` and applies only to annotation element methods per its `@Target(METHOD)`.
2. The outer annotation such as `@Units` requires `@Retention(RetentionPolicy.RUNTIME)` so the introspector can read it at registration.
3. `@Target` on the outer annotation must match where it is placed (`TYPE`, `METHOD`, `PARAMETER`…).
4. Field values must remain consistent with other annotations at the same level and fields generated by the JMX implementation.

### 3.1. Where JMX reads custom annotations

Per the Java 17 `DescriptorKey` contract:
- **Directly on a Standard MBean or MXBean interface** → fields in `MBeanInfo`.
- **Method on the management interface** → attribute descriptor for getters/setters, operation descriptor for operations.
- **Parameter of an operation method** → `MBeanParameterInfo` descriptor (not merged into an attribute setter parameter).
- **Public constructor of the implementation class**, and **constructor parameters** → constructor/parameter descriptors where supported by the MBean model.
- **All other placements are ignored** under JMX introspection rules.

Putting annotations on **implementation class methods** instead of the **management interface** is not a reliable way to export descriptor fields. The sample intentionally annotates `CounterMXBean` and the methods/parameters on that interface.

### 3.2. Inheritance and overriding differ from normal Java method inheritance

- Interface-level annotations are read from **the published management interface itself**, not automatically gathered from all parent interfaces.
- For overridden methods, annotations are read from the **most-specific interface method**; parent annotations may not contribute if the child redeclares the method.
- When refactoring an interface hierarchy, add a `getMBeanInfo` integration test after changes. Never assume `@Inherited` causes JMX to inherit interface metadata automatically.

### 3.3. Getters and setters must be consistent

If both a getter and setter describe attribute `Threshold`:
- Getter has `@Bounds(min=0,max=100)`.
- Setter also has `@Bounds(min=0,max=100)`.
- `@Note("Alert threshold")` on both must be compatible.

If the getter declares `@Units("bytes")` and the setter declares `@Units("items")`, they conflict on the `units` field of **the same attribute**. JMX will not pick one arbitrarily: MXBean registration fails with `NotCompliantMBeanException`. This is implemented as a negative test in section 8.

### 3.4. Converting annotation element types to descriptor values

| Annotation element | Descriptor field value |
| --- | --- |
| `String` | Kept as `String`. |
| Primitive `int`, `long`, `boolean`… | Boxed `Integer`, `Long`, `Boolean`… |
| `String[]`, `int[]`… | Array of the same type per rules. |
| `Class<?>` literal | Class name from `Class.getName()`, as `String`. |
| Enum constant | Enum name from `Enum.name()`, as `String`. |
| Array of `Class`/enum | Array of Strings converted element by element. |
| Annotation or array of annotations | **Not** supported as elements converted into `Descriptor` fields. |

**A single custom annotation can declare multiple `@DescriptorKey` elements**, such as `@Bounds` having both `min()` and `max()`. You do not need a separate annotation per field when they represent a unified concept.

## 4. MXBean descriptors and Open Data mapping

MXBeans map Java types on the management interface to **Open Data** so JMX clients can interoperate without sharing implementation classes. This explains why:
- `MBeanAttributeInfo` on an MXBean includes `openType`;
- `originalType` may appear to distinguish the original Java type from its Open Type;
- the `OpenType` of a `long` is represented by `SimpleType.LONG`;
- complex types are represented by `CompositeType`/`TabularType` with values as `CompositeData`/`TabularData` per the mapping rules.

**Never assume every Java object is a valid Open Type.** MXBean type mapping constraints apply; if the interface uses an unmappable type, the MXBean can be rejected at registration or query time. Never use arbitrary Java serialization to bypass this contract.

### 4.1. Do not confuse metadata with enforcement

`@Metric("counter")` tells dashboards that the value represents a counter, yet does not increment it. `@Bounds(min=0,max=100)` helps UIs render ranges, yet is **not an ACL or automatic validation engine for every Attribute write**.

In real code, the setter must validate:

```java
@Override
public synchronized void setThreshold(int value) {
    if (value < 0 || value > 100) {
        throw new IllegalArgumentException("0..100 only");
    }
    threshold = value;
}
```

**Snippet** from `Counter` in section 7. Both the validator and the Descriptor have their roles: **metadata informs**, **the implementation enforces**. For state-mutating operations, enforce authorization outside pure validation logic as well.

### 4.2. Counter vs. gauge metrics

Per JMX Descriptor conventions:
- `metricType=counter`: measurement that generally increases over time, aside from resets or rollovers/restarts.
- `metricType=gauge`: measurement that rises and falls, such as queue depth, in-flight requests, or memory usage.

These are **hints for tooling**, and do not automatically push metrics to Prometheus/OpenTelemetry or guarantee backends understand custom fields. Collectors must still explicitly map metric semantics, units, resource identities, sampling intervals, and cardinality.

### 4.3. Type-safe metadata consumer

```java
Object units = attribute.getDescriptor().getFieldValue("units");
if (units instanceof String unitText) {
    // Use unitText after validating/escaping for UI display.
}
Object openType = attribute.getDescriptor().getFieldValue("openType");
if (openType instanceof javax.management.openmbean.OpenType<?> t) {
    // Decode data according to t; do not mis-cast from String.
}
```

**Snippet**: `attribute` has type `MBeanAttributeInfo`. When a field is null or has an unexpected type, do not crash the entire dashboard; apply a safe fallback. Never render arbitrary strings from remote JMX as raw HTML or JavaScript.

## 5. Designing practical metadata annotations

Annotations in the main example:

```java
@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD, ElementType.PARAMETER})
public @interface Note {
    @DescriptorKey("com.example.note")
    String value();
}

@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface Metric {
    @DescriptorKey("metricType")
    String value();
}

@Documented
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface Bounds {
    @DescriptorKey("minValue")
    int min();

    @DescriptorKey("maxValue")
    int max();
}
```

These are **annotation definitions**; the complete runnable code is in section 7. `@Documented` only controls Javadoc inclusion and does not replace `@Retention(RUNTIME)`. `@Target` restricts where the Java compiler permits the custom annotation; JMX then applies its own rules for management interfaces/operations.

`@Note` can be placed:
- On the **MXBean interface** to contribute to `MBeanInfo`.
- On a **getter/setter** to contribute to `MBeanAttributeInfo`.
- On an **operation** to contribute to `MBeanOperationInfo`.
- On an **operation parameter** to contribute to `MBeanParameterInfo`.

The two `@DescriptorKey` elements of `@Bounds` produce `Integer` 0 and 100. `@Units("requests")` and `@Metric("counter")` belong to attribute `Requests`, without leaking into the entire `MBeanInfo`.

**Custom field naming recommendation:** use `com.example.note` or a real namespace owned by your organization. JMX assigns no built-in meaning to custom fields; document the schema, version it, and provide fallbacks for older clients unaware of the key. Never place passwords, access tokens, secret keys, or private user data in annotations or descriptors.

## 6. Architecture of the verification program

The program runs on an **in-process** `MBeanServer`:
1. Registers `Counter` as `@MXBean CounterMXBean` under `ObjectName("example:type=Counter")`.
2. Retrieves `MBeanInfo` via `server.getMBeanInfo(name)`.
3. Looks up `Requests`, `Threshold`, and `record` by name rather than array index.
4. Reads and asserts descriptor fields at the MBean, attribute, operation, and parameter levels.
5. Reads `openType` and checks `SimpleType.LONG`.
6. Calls `MBeanServer.invoke` for `record(3)`, reading `Requests` to verify it increased from 7 to 10.
7. Attempts setting threshold to 101 to verify **setter validation**, then sets 20 to verify valid updates.
8. Creates `DescriptorSupport` and `ImmutableDescriptor` to verify case-insensitive field lookup and immutability.
9. Calls `unregisterMBean` in `finally`.

**What it does NOT do:** open a JMX/RMI remote listener, scan networks, read sensitive system info, or invoke management operations on other JVMs.

## 7. Runnable Java 17+ code: `DescriptorMxBeanDemo.java`

Create **`DescriptorMxBeanDemo.java`** with UTF-8 encoding:

```java
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.Arrays;

import javax.management.Attribute;
import javax.management.Descriptor;
import javax.management.DescriptorKey;
import javax.management.ImmutableDescriptor;
import javax.management.MBeanAttributeInfo;
import javax.management.MBeanInfo;
import javax.management.MBeanOperationInfo;
import javax.management.MBeanParameterInfo;
import javax.management.MBeanServer;
import javax.management.MBeanServerFactory;
import javax.management.MXBean;
import javax.management.ObjectName;
import javax.management.modelmbean.DescriptorSupport;
import javax.management.openmbean.SimpleType;

public final class DescriptorMxBeanDemo {

    @Documented
    @Retention(RetentionPolicy.RUNTIME)
    @Target({ElementType.TYPE, ElementType.METHOD, ElementType.PARAMETER})
    public @interface Note {
        @DescriptorKey("com.example.note")
        String value();
    }

    @Documented
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface Units {
        @DescriptorKey("units")
        String value();
    }

    @Documented
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface Metric {
        @DescriptorKey("metricType")
        String value();
    }

    @Documented
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface Bounds {
        @DescriptorKey("minValue")
        int min();

        @DescriptorKey("maxValue")
        int max();
    }

    @MXBean
    @Note("In-process counter MXBean")
    public interface CounterMXBean {
        @Note("Recorded request count")
        @Units("requests")
        @Metric("counter")
        long getRequests();

        @Note("Alert threshold")
        @Bounds(min = 0, max = 100)
        int getThreshold();

        @Note("Alert threshold")
        @Bounds(min = 0, max = 100)
        void setThreshold(int value);

        @Note("Add a positive batch")
        long record(@Note("Positive batch size") int amount);
    }

    public static final class Counter implements CounterMXBean {
        private long requests = 7;
        private int threshold = 10;

        @Override
        public synchronized long getRequests() {
            return requests;
        }

        @Override
        public synchronized int getThreshold() {
            return threshold;
        }

        @Override
        public synchronized void setThreshold(int value) {
            if (value < 0 || value > 100) {
                throw new IllegalArgumentException("0..100 only");
            }
            threshold = value;
        }

        @Override
        public synchronized long record(int amount) {
            if (amount <= 0) {
                throw new IllegalArgumentException("positive only");
            }
            requests += amount;
            return requests;
        }
    }

    private static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    public static void main(String[] args) throws Exception {
        MBeanServer server = MBeanServerFactory.newMBeanServer("example");
        ObjectName name = new ObjectName("example:type=Counter");
        server.registerMBean(new Counter(), name);

        try {
            MBeanInfo info = server.getMBeanInfo(name);
            MBeanAttributeInfo requests = Arrays.stream(info.getAttributes())
                    .filter(a -> a.getName().equals("Requests"))
                    .findFirst().orElseThrow();
            MBeanAttributeInfo threshold = Arrays.stream(info.getAttributes())
                    .filter(a -> a.getName().equals("Threshold"))
                    .findFirst().orElseThrow();
            MBeanOperationInfo operation = Arrays.stream(info.getOperations())
                    .filter(o -> o.getName().equals("record"))
                    .findFirst().orElseThrow();
            MBeanParameterInfo input = operation.getSignature()[0];

            Descriptor general = info.getDescriptor();
            Descriptor reqDesc = requests.getDescriptor();
            Descriptor thresholdDesc = threshold.getDescriptor();
            Descriptor opDesc = operation.getDescriptor();
            Descriptor paramDesc = input.getDescriptor();

            check("true".equals(general.getFieldValue("mxbean")),
                    "MXBean flag");
            check("In-process counter MXBean".equals(
                    general.getFieldValue("com.example.note")),
                    "interface note");
            check("requests".equals(reqDesc.getFieldValue("UNITS")),
                    "units");
            check("counter".equals(reqDesc.getFieldValue("metricType")),
                    "metric");
            check(SimpleType.LONG.equals(
                    reqDesc.getFieldValue("openType")),
                    "openType");
            check(Integer.valueOf(0).equals(
                    thresholdDesc.getFieldValue("minValue")),
                    "minimum");
            check(Integer.valueOf(100).equals(
                    thresholdDesc.getFieldValue("maxValue")),
                    "maximum");
            check("Add a positive batch".equals(
                    opDesc.getFieldValue("com.example.note")),
                    "operation note");
            check("Positive batch size".equals(
                    paramDesc.getFieldValue("com.example.note")),
                    "parameter note");

            System.out.println("registered=" + server.isRegistered(name));
            System.out.println("mxbeanFlag=" +
                    general.getFieldValue("mxbean"));
            System.out.println("interfaceNote=" +
                    general.getFieldValue("com.example.note"));
            System.out.println("attributeUnits=" +
                    reqDesc.getFieldValue("UNITS"));
            System.out.println("attributeMetricType=" +
                    reqDesc.getFieldValue("metricType"));
            System.out.println("openTypeLong=" +
                    SimpleType.LONG.equals(
                        reqDesc.getFieldValue("openType")));
            System.out.println("thresholdMin=" +
                    thresholdDesc.getFieldValue("minValue"));
            System.out.println("thresholdMax=" +
                    thresholdDesc.getFieldValue("maxValue"));
            System.out.println("operationNote=" +
                    opDesc.getFieldValue("com.example.note"));
            System.out.println("parameterNote=" +
                    paramDesc.getFieldValue("com.example.note"));

            Object total = server.invoke(name, "record",
                    new Object[] {3}, new String[] {input.getType()});
            check(Long.valueOf(10).equals(total), "operation result");
            System.out.println("recordResult=" + total);
            System.out.println("attributeRead=" +
                    server.getAttribute(name, "Requests"));

            boolean invalidRejected = false;
            try {
                server.setAttribute(name, new Attribute("Threshold", 101));
            } catch (Exception expected) {
                invalidRejected = true;
            }
            check(invalidRejected, "invalid setter must reject");
            server.setAttribute(name, new Attribute("Threshold", 20));
            System.out.println("invalidThresholdRejected=" +
                    invalidRejected);
            System.out.println("thresholdAfterSet=" +
                    server.getAttribute(name, "Threshold"));

            Descriptor mutable = new DescriptorSupport();
            mutable.setField("com.example.flag", "sample");
            Descriptor immutable = new ImmutableDescriptor(
                    new String[] {"com.example.flag"},
                    new Object[] {"locked"});

            boolean readonly = false;
            try {
                immutable.setField("com.example.flag", "changed");
            } catch (RuntimeException expected) {
                readonly = true;
            }
            check(readonly, "immutable descriptor cannot mutate");
            check("sample".equals(
                    mutable.getFieldValue("COM.EXAMPLE.FLAG")),
                    "case insensitive");
            System.out.println("fieldNamesIgnoreCase=" +
                    "sample".equals(
                        mutable.getFieldValue("COM.EXAMPLE.FLAG")));
            System.out.println("immutableDescriptorRejectedChange=" +
                    readonly);
        } finally {
            server.unregisterMBean(name);
        }
        System.out.println("unregistered=" + !server.isRegistered(name));
    }
}
```

### 7.1. Compiling and running

```bash
javac --release 17 -encoding UTF-8 DescriptorMxBeanDemo.java
java DescriptorMxBeanDemo
```

The code needs no Maven/Gradle. `javax.management` and `javax.management.openmbean` are built into the JDK (`java.management`). A JPMS project with `module-info.java` needs `requires java.management;`. `@MXBean` marks the management interface; `Counter` simply implements it without needing annotations on each implementation method.

In `MBeanServer.invoke`, the parameter signature is obtained from `MBeanParameterInfo.getType()` because MXBean may map Java types to Open Type representations. Do not guess raw operation signatures by hand in a generic collector.

### 7.2. Actually verified stdout

Both example files in this lesson compiled with `javac --release 17 -encoding UTF-8` and ran successfully on a modern JDK. For the main program, the **exact 17 lines of stdout**:

```text
registered=true
mxbeanFlag=true
interfaceNote=In-process counter MXBean
attributeUnits=requests
attributeMetricType=counter
openTypeLong=true
thresholdMin=0
thresholdMax=100
operationNote=Add a positive batch
parameterNote=Positive batch size
recordResult=10
attributeRead=10
invalidThresholdRejected=true
thresholdAfterSet=20
fieldNamesIgnoreCase=true
immutableDescriptorRejectedChange=true
unregistered=true
```

They prove:
- **MBean-level** descriptor contains `mxbean=true` and the note from the interface annotation.
- Attribute `Requests` has `units=requests`, `metricType=counter`, and `openType=SimpleType.LONG`.
- Attribute `Threshold` has `minValue`/`maxValue` with proper `Integer` types.
- Operation `record` and its individual parameter carry `com.example.note` at their respective levels.
- The same attributes/operations work via `MBeanServer`, and setter validation rejects `101`.
- `DescriptorSupport` field lookup is case-insensitive, while `ImmutableDescriptor` rejects mutation.
- The MXBean is unregistered after the test.

**Do not infer that remote JMX is secured** from this output: this is in-process local JMX with no open connector.

## 8. Runnable negative test: inconsistent getter/setter metadata

The next example verifies `@DescriptorKey`'s consistency rule. The getter and setter of the same `Size` attribute cannot declare two conflicting `units` values.

File **`DescriptorConflictDemo.java`**:

```java
import java.lang.annotation.*;
import javax.management.*;

public final class DescriptorConflictDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    public @interface Units {
        @DescriptorKey("units")
        String value();
    }

    @MXBean
    public interface BadMXBean {
        @Units("bytes")
        int getSize();

        @Units("items")
        void setSize(int value);
    }

    public static final class Bad implements BadMXBean {
        private int size;

        public int getSize() {
            return size;
        }
        public void setSize(int value) {
            size = value;
        }
    }

    public static void main(String[] args) throws Exception {
        MBeanServer server = MBeanServerFactory.newMBeanServer();
        boolean conflictRejected = false;

        try {
            server.registerMBean(new Bad(),
                    new ObjectName("example:type=Bad"));
        } catch (NotCompliantMBeanException expected) {
            conflictRejected = true;
        }
        if (!conflictRejected) {
            throw new AssertionError(
                    "Conflicting descriptor units must fail");
        }
        System.out.println(
                "conflictingGetterSetterUnitsRejected=" +
                conflictRejected);
    }
}
```

Commands:

```bash
javac --release 17 -encoding UTF-8 DescriptorConflictDemo.java
java DescriptorConflictDemo
```

**Compiled and executed** output, one exact line:

```text
conflictingGetterSetterUnitsRejected=true
```

This is an **intentionally broken** example demonstrating registration failure, not a pattern to imitate. When registration fails after editing annotations, inspect the error/cause before suspecting remote JMX config—the issue may come directly from introspection consistency.

## 9. `ImmutableDescriptor`, `DescriptorSupport`, and metadata lifecycle

### 9.1. `ImmutableDescriptor`

`javax.management.ImmutableDescriptor` provides an immutable descriptor:

```java
Descriptor immutable = new ImmutableDescriptor(
        new String[] {"com.example.note"},
        new Object[] {"fixed"});

Object text = immutable.getFieldValue("com.example.note");
// immutable.setField("com.example.note", "changed") will be rejected.
```

**Snippet:** requires importing `javax.management.Descriptor` and `ImmutableDescriptor`. `MBeanInfo.getDescriptor()` and `MBeanFeatureInfo.getDescriptor()` commonly return immutable descriptors or defensive copies. **Mutating the returned object does not mean metadata published in `MBeanServer` changed.**

### 9.2. `DescriptorSupport`

`javax.management.modelmbean.DescriptorSupport` is a mutable `Descriptor` implementation still supported in Java. It is often mentioned alongside Model MBeans, though used here purely for comparison:

```java
Descriptor mutable = new DescriptorSupport();
mutable.setField("com.example.flag", "sample");

Object value = mutable.getFieldValue("COM.EXAMPLE.FLAG");
// value.equals("sample") is true.
```

**Snippet:** you do not need to switch from MXBean to Model MBean just to use extended metadata. For annotation-driven MXBeans, `@DescriptorKey` is usually cleaner and more direct for static fields.

### 9.3. Metadata is not mutable state

- `MBeanInfo` describes the **management contract**.
- `getAttribute` reads an attribute's **runtime value**.
- `setAttribute` and `invoke` can mutate state if the caller is permitted.
- `getDescriptor()` only returns metadata and does not replace those operations.

When metadata is genuinely dynamic, `DynamicMBean.getMBeanInfo()` can advertise structure according to the MBean's lifecycle. JMX provides conventions like `immutableInfo`, `infoTimeout`, and the `jmx.mbean.info.changed` notification to guide client caching/refreshing, yet **no notification fires automatically when you edit a file or mutate a Descriptor copy**. Design explicit APIs rather than trying to push updates via side effects on returned info objects.

## 10. How does a JMX client read metadata?

Given an `MBeanServerConnection connection` and `ObjectName objectName` from an authenticated connector:

```java
MBeanInfo info = connection.getMBeanInfo(objectName);

for (MBeanAttributeInfo attribute : info.getAttributes()) {
    Descriptor d = attribute.getDescriptor();
    Object units = d.getFieldValue("units");
    Object openType = d.getFieldValue("openType");

    // Check null/type before rendering or mapping to metrics.
}
```

**Snippet:** does not open a remote connector here. `MBeanServerConnection` is the common API for retrieving metadata locally or remotely; `getMBeanInfo` is distinct from `getAttribute` and `invoke`.

A generic client should:
1. Read `MBeanInfo` and check fields at the appropriate level.
2. Never assume `getAttributes()`/`getOperations()` ordering is meaningful; locate by name and signature.
3. Check `instanceof String` for `units`/`metricType` and `instanceof OpenType<?>` for `openType`.
4. Handle null/missing values instead of casting blindly.
5. Never invoke operations with side effects merely because metadata advertised them.
6. Escape custom text fields before rendering in dashboards; validate URL schemes/hosts if a field acts as a runbook link.
7. When metadata is static, cache per `immutableInfo`/`infoTimeout` and application policy; when dynamic, refresh properly.
8. For custom fields, document schema/versioning and fallbacks for older clients.

### 10.1. When to use an MXBean proxy?

`JMX.newMXBeanProxy(connection, objectName, Interface.class)` fits when the client **possesses the Java management interface** and wants typed method calls. However, a generic exporter or dashboard discovering attributes dynamically can use `getMBeanInfo`/Open Type mapping without knowing application classes. A proxy does not automatically surface custom `Descriptor` fields as properties on a local object.

### 10.2. Describing units for observability

An exporter can read:
- `metricType` to distinguish counters vs. gauges.
- `units` to determine measurement units.
- `openType` to identify scalar/composite/tabular shapes.
- `com.example.note` to populate descriptive tooltips.

However, the exporter must **actually implement** those rules—do not expect JMX to push data to Prometheus/OpenTelemetry by itself. Avoid using runtime/user ID attribute names as unbounded metric labels; select sensible cardinality and sampling intervals.

## 11. Security: metadata is not access control

### 11.1. Local JMX does not mean remote

`MBeanServerFactory.newMBeanServer(...)` creates an in-process server. It does **not** open a remote RMI/JMX port. When production enables a JMX remote agent/connector, enforce:
- Network isolation/firewalls, never exposing to the public Internet arbitrarily.
- Authentication and authorization separating read access from mutating operations.
- TLS/mTLS where transport requires it, with proper certificate/secret management.
- Auditing of management operations.
- Restrictions on dangerous operations (restart, reload, purge) and invoke permissions.

**Never use** unauthenticated or non-TLS remote JMX configs just for quick testing in production. A custom field `com.example.note=admin only` is just a string—it **will not block** an unauthorized caller if the connector/JMX policy is misconfigured.

### 11.2. Never put secrets into `Descriptor`

Metadata can be read by tools/clients with introspection access. Never put passwords, tokens, connection strings with credentials, PII, internal-only network topology, or raw stack traces into `@Note`/`Descriptor`. If a client renders custom notes into HTML, escape them to prevent XSS. If custom metadata contains runbook URLs, restrict URI schemes and trusted domains.

### 11.3. Access control belongs in the implementation or JMX connector

`minValue` is not validation; `metricType` is not a permission; `getImpact()` on an operation is only descriptive. The implementation and management boundary must actively validate inputs, permissions, and resource scopes. Never trust JMX annotations alone on methods with side effects.

## 12. Common pitfalls and fixes

| Symptom | Cause | Proper fix |
| --- | --- | --- |
| Custom field is missing | Annotation lacks `RUNTIME` retention or was placed on implementation instead of MXBean interface. | Annotate the management interface/method/parameter; test `getMBeanInfo`. |
| Cannot put `@DescriptorKey` directly on getter | Its target is annotation `METHOD`, for annotation elements. | Create custom annotation `@Units`, annotate `value()`, then place `@Units` on the getter. |
| Parent interface annotation lost on override | JMX checks the most-specific interface method. | Annotate the override and test. |
| Getter and setter declare different `units` | Descriptor consistency conflict. | Keep values identical without conflict; test registration. |
| `getFieldValue("units")==null` | Reading descriptor at the wrong level, or field was not generated. | Locate `MBeanAttributeInfo` for the getter and read its descriptor. |
| `ClassCastException` reading `minValue` | Value from an `int` annotation is `Integer`; cast to wrong type. | Check runtime type and use the proper wrapper. |
| `mxbean` compared to `Boolean.TRUE` | Standard field is String `"true"`. | Compare String or use JMX convention. |
| Casting `openType` to `String` | `openType` is an `OpenType`. | Use `SimpleType`/`CompositeType`/`TabularType`. |
| Metadata says `maxValue=100`, yet setter accepts `101` | Metadata does not auto-enforce validation on all paths. | Enforce validation inside the setter/operation. |
| `ImmutableDescriptor.setField` throws | Object is immutable. | Build a new descriptor via proper lifecycle; do not mutate. |
| Mutating descriptor from `getMBeanInfo`, yet MBean is unchanged | Object is immutable or a copy. | Manage metadata via proper APIs/lifecycle. |
| `invoke` operation reports wrong signature | MXBean maps types to Open Data. | Inspect `MBeanOperationInfo.getSignature()`. |
| JMX UI does not understand `com.example.note` | Custom field is outside standard UI fields. | Teach the UI the custom schema or ignore safely. |
| Remote JMX insecure | Connector/agent lacks auth/TLS, unrelated to `Descriptor`. | Enforce authn/authz/TLS/ACLs and auditing. |
| Logs full of sensitive data | Metadata contains secrets/PII. | Sanitize and restrict fields. |

**Debugging workflow:** verify MXBean registered name → interface/type mapping → read `MBeanInfo` → select the exact attribute/operation/signature → read descriptor at the right level → check retention/target → test getter/setter conflicts → test actual setter/operation calls → verify remote JMX permissions if failures occur only out-of-process.

## 13. Test matrix: verifying metadata via JMX

| Test | Input | Result |
| --- | --- | --- |
| MXBean registration | `CounterMXBean` + `Counter` | `registerMBean` succeeds. |
| MBean-level descriptor | `@Note` on interface | `com.example.note` readable from `MBeanInfo`. |
| MXBean flag | `@MXBean` interface | `mxbean` has String value `"true"`. |
| Attribute units | `@Units("requests")` on getter | `Requests` descriptor has `units=requests`. |
| Metric type | `@Metric("counter")` | `metricType=counter`. |
| Open Type | `long getRequests()` | `openType=SimpleType.LONG`. |
| Bounds | `@Bounds(min=0,max=100)` | `Integer` `0` and `100`. |
| Operation note | `@Note` on `record` | Correct operation descriptor. |
| Parameter note | `@Note` on `amount` | Correct parameter descriptor. |
| Case insensitivity | Query `units` field using `UNITS` | Same value returned. |
| Actual operation | `record(3)` starting from `7` | Returns `10`, attribute `Requests` becomes `10`. |
| Invalid setter | Set `Threshold=101` | Rejected by implementation. |
| Valid setter | Set `Threshold=20` | Reads back as `20`. |
| Immutable descriptor | `setField` on `ImmutableDescriptor` | Rejected. |
| Getter/setter conflict | `@Units("bytes")` vs `@Units("items")` | `NotCompliantMBeanException`. |
| Missing custom fields | Undeclared field | `null` or safe fallback. |
| Remote authorization | Client lacks permissions | Cannot invoke state-mutating operations. |
| Metadata cache | `immutableInfo`/`infoTimeout` | Honors caching semantics when clients cache. |

**Never run negative tests against production MXBeans with dangerous operations.** Run inside an isolated `MBeanServer` as shown in the sample program.

## 14. Practice exercises

1. Create `@Owner` with `@DescriptorKey("com.example.owner")` on the interface; assert the field appears in `MBeanInfo`.
2. Add `getQueueDepth()` with `@Metric("gauge")` and `@Units("items")`; distinguish counters from gauges in tooling.
3. Define an annotation with `Class<?>` and enum elements; verify field values convert to class name and enum name.
4. Write a helper `readDescriptorValue(Descriptor d, String key, Class<T> expected)` handling null and types safely.
5. Test a child MXBean interface overriding a getter while keeping or dropping `@Units`; observe the most-specific interface rule.
6. Add `@Bounds` to an operation parameter; implement validation inside the operation and test invalid input.
7. Use `CompositeType`/`CompositeData` for a complex MXBean attribute; inspect `openType` and `originalType`.
8. Write a read-only metadata exporter that never invokes operations and escapes custom descriptions before rendering.
9. Add `since` or `com.example.modelVersion` and test older clients encountering new fields.
10. Create a `DynamicMBean` with changing metadata and test caching/notification policies instead of mutating a descriptor copy directly.
11. Configure a permission model on a separate connector/agent in an authorized environment without opening unprotected remote JMX.

## 15. FAQ

**1. Is `Descriptor` an annotation?** No, `Descriptor` is an interface holding name/value fields. `@DescriptorKey` is a meta-annotation turning custom annotation elements into descriptor fields.

**2. Why is `@Retention(RUNTIME)` required?** JMX introspects annotations at runtime when building metadata; annotations stripped after compilation cannot contribute fields.

**3. Is `DescriptorKey` deprecated in Java 17/25?** No, it is a supported API in `java.management`.

**4. Can `@DescriptorKey` be placed directly on a getter?** No. Place it on an annotation method like `Units.value()`, then apply `@Units` to the getter.

**5. How should custom fields be named?** Use a dotted namespace such as `com.example.note`, avoiding clashes with standard fields, with documented types and semantics.

**6. Should annotations be placed on the implementation class or the interface?** On the management interface, its methods, and its operation parameters per `DescriptorKey` rules.

**7. Can a getter and setter specify different values for the same field?** No, attribute metadata must be consistent; the negative test demonstrates registration is rejected.

**8. Does `units` automatically convert request counts into bytes?** No. It only describes the unit; code/exporters must apply semantics.

**9. Does `minValue` automatically block invalid setter calls?** Never assume so. The setter itself must validate; the demo explicitly rejects `101`.

**10. Does `metricType=counter` automatically export a Prometheus metric?** No. An exporter must map the field and read actual values.

**11. Why is `mxbean` the String `"true"`?** That is the standardized JMX field type; do not cast to `Boolean`.

**12. How does `openType` differ from `originalType`?** `openType` is the mapped Open Data type; `originalType` describes the original Java type on the MXBean interface.

**13. Does `getFieldValue("UNITS")` read the `units` field?** Yes, field names are case-insensitive.

**14. Can `ImmutableDescriptor` be updated via `setField`?** No; to publish updated metadata, build a new structure and publish through the proper lifecycle.

**15. Will custom fields appear automatically in every JMX UI?** Not by default. UIs/collectors must understand custom keys.

**16. Does `MBeanServerFactory.newMBeanServer` open a JMX TCP/RMI port?** No; remote connectors require separate configuration.

**17. Can annotations be treated as invoke access control?** No; authorization must be enforced at the connector/`MBeanServer`/application boundary.

**18. Do the Java 17/21/25 examples need external dependencies?** No, all code uses `java.management` and standard APIs built into JDK 17.

## 16. Implementation checklist

- [ ] Verify the management interface is truly an MXBean with valid Open Type mappings.
- [ ] Use `Descriptor`/`DescriptorKey` and `MBeanInfo` from `java.management`, avoiding internal JDK APIs.
- [ ] Mark custom annotations with `@Retention(RUNTIME)` and the proper `@Target` level.
- [ ] Place `@DescriptorKey` on the annotation element, not directly on MXBean methods.
- [ ] Attach metadata to interface/getter/setter/operation/operation parameters per the rules.
- [ ] Ensure getters/setters and all annotations have no conflicting field values.
- [ ] Give custom fields dotted namespaces and documented schemas.
- [ ] Read `MBeanInfo` at the right level using `MBeanServerConnection.getMBeanInfo`.
- [ ] Check fields for null/type, distinguishing `String` vs. `Integer` vs. `OpenType`.
- [ ] Never treat `minValue`/`metricType` as runtime enforcement or permissions.
- [ ] Validate setters/operations in the implementation and enforce proper authorizations.
- [ ] Never mutate `ImmutableDescriptor` or copies assuming published metadata changed.
- [ ] For dynamic metadata, define explicit `DynamicMBean`/notification/caching policies.
- [ ] Target Java 17+ compatible with JDK 21/25, using no removed APIs.
- [ ] Never put secrets/PII into JMX metadata; escape custom text in UIs.
- [ ] Secure remote JMX with authentication, authorization, TLS/network controls, and auditing.
- [ ] Write positive/negative registration tests and metadata readback tests.

## 17. Official references

- [Java 17 — Descriptor](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/javax/management/Descriptor.html): field names/values and standard/conventional fields.
- [Java 25 — Descriptor](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/Descriptor.html): supported API and namespace conventions for custom fields.
- [Java 17 — DescriptorKey](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/javax/management/DescriptorKey.html): meta-annotation, retention/target, contexts, consistency/inheritance, and value conversion.
- [Java 25 — DescriptorKey](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/javax/management/DescriptorKey.html): confirming up-to-date API.
- [Java 17 — MXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/javax/management/MXBean.html): JMX MXBean model.
- [Java 17 — MBeanInfo](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/javax/management/MBeanInfo.html): MBean descriptor.
- [Java 17 — MBeanAttributeInfo](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/javax/management/MBeanAttributeInfo.html): attribute descriptors.
- [Java 17 — MBeanOperationInfo](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/javax/management/MBeanOperationInfo.html): operation descriptors.
- [Java 17 — MBeanParameterInfo](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/javax/management/MBeanParameterInfo.html): parameter descriptors.
- [Java 17 — MBeanServerConnection](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/javax/management/MBeanServerConnection.html): metadata introspection over connection.
- [Java 17 — ImmutableDescriptor](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/javax/management/ImmutableDescriptor.html): immutable descriptor.
- [Java 17 — DescriptorSupport](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/javax/management/modelmbean/DescriptorSupport.html): mutable descriptor.
- [Java 17 — SimpleType](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/javax/management/openmbean/SimpleType.html): Open Type mapping.
- [Java 17 — JMX](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/javax/management/JMX.html): standard field constants.