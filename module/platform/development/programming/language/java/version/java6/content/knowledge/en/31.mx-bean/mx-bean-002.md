# MXBean Interface Recognition Rules in Java JMX

## 1. Why is “ending with MXBean” not the whole story?

In Java Management Extensions (JMX), an **MXBean** is a type of MBean specialized for exposing management/monitoring data in types that map to **Open Types**, allowing JMX tools to operate without knowing every application-specific Java class. The relevant API classes reside in the `java.management` module, package `javax.management`; these APIs remain **current in Java 17+**, even though the learning topic carries a Java 6 module name.

To expose a management interface as an MXBean, there are at least **three distinct questions**:

1. **Which interfaces are recognized as MXBean interfaces?** Rules cover `public`, the `MXBean` suffix or `@MXBean` annotation, and opt-out capability.
2. **When an object is registered in `MBeanServer`, is it selected as an MXBean?** Detection also considers `DynamicMBean`, Standard MBean naming conventions, the number of MXBean interfaces, and inheritance relationships.
3. **Is the selected interface valid for export as an MXBean?** Getters, setters, operations, and data types must conform to JMX/OpenType mapping rules.

Confusing these three steps leads to puzzling phenomena: `JMX.isMXBeanInterface(MyMXBean.class)` returns `true`, yet a `StandardMBean` wrapper has descriptor `mxbean=false`; or an interface has the `MXBean` suffix, yet MBean registration fails because it returns an unmappable type.

**Principle:** Naming and annotations are **recognition conditions**, not substitutes for proper registration, management interface validation, and data type conversion rules.

## 2. Distinguishing MXBean interface, MXBean instance, and ObjectName

| Component | Role | Example |
| --- | --- | --- |
| Java `interface` | Management contract with methods/attributes | `CacheMXBean` |
| Java implementation object | Object holding actual state and logic | `new Cache()` |
| `MBeanServer` | Registry managing registered MBeans | `MBeanServerFactory.createMBeanServer()` |
| `ObjectName` | Identity of a registered MBean instance in a server | `demo.mx:type=Cache` |
| `JMX.isMXBeanInterface(Class<?>)` | API checking whether an interface qualifies for **MXBean recognition** | `JMX.isMXBeanInterface(CacheMXBean.class)` |
| `StandardMBean` | Wrapper that can export an object as a Standard MBean or MXBean | Constructor `(object, interface, true)` |
| `JMX.newMXBeanProxy` | Typed proxy using MXBean mapping | `JMX.newMXBeanProxy(server, name, CacheMXBean.class)` |
| `JMX.newMBeanProxy` | Typed proxy for a Standard MBean | `JMX.newMBeanProxy(...)` |
| `MBeanInfo`/`Descriptor` | Actual metadata of a registered MBean | `getFieldValue(JMX.MXBEAN_FIELD)` |

An interface does not “start” a JMX server by itself. You must have an implementation object and register it in `MBeanServer` via `registerMBean` or an appropriate wrapper. `ObjectName` is the name of the registered **instance**, not a Java interface naming rule. For example, `demo.mx:type=Cache` does not need to end with `MXBean`.

### 2.1. Diagram of the entire process

~~~text
Public Java interface?
    |
    +-- Ends with "MXBean" AND not @MXBean(false)?
    |          OR
    +-- Explicit @MXBean / @MXBean(true)?
    |
    v
Recognized MXBean interface candidate
    |
    +-- Direct register object:
    |       DynamicMBean? -> Dynamic path first
    |       Standard MBean naming? -> Standard path first
    |       Otherwise inspect MXBean candidates
    |
    +-- Explicit StandardMBean(..., true):
    |       Force wrapper to use MXBean semantics
    |
    v
Check management interface compliance
    |
    +-- Getter/setter and operation naming
    +-- Java type to OpenType mapping
    +-- Reconstructible parameters
    |
    v
Registered MBean + MBeanInfo Descriptor
    |
    v
JMX proxy / management client
~~~

In production code, verify both classification **and** the descriptor after registration rather than inferring from the name suffix alone.

## 3. Rule #1 — the interface must be public

According to the Java SE 26 Javadoc for `javax.management.MXBean` and `JMX.isMXBeanInterface`, an MXBean interface candidate must be **public**.

Valid example:

~~~java
public interface CacheMXBean {
    int getSize();
}
~~~

Example not automatically recognized as an MXBean interface:

~~~java
interface HiddenMXBean {
    int getSize();
}
~~~

These are **two illustrative snippets**, not placed together in a `public` source file if the filename does not match. For a nested interface, declaring `public interface` inside a public enclosing class is also a way to create a public type.

Common pitfalls:

- The implementation class may be `public`, yet a package-private management interface is still not recognized under this rule.
- Changing only the implementation class from package-private to public **does not fix** a non-public interface.
- The `@MXBean` annotation is not an access/publicity modifier; the interface still requires proper visibility.
- Runtime/module visibility and class-loading also affect whether JMX clients can access the management model; do not export private types and expect generic tools to reconstruct them automatically.

The test program checks `HiddenMXBean` (a non-public nested interface) and receives `false`.

## 4. Rule #2 — exact `MXBean` name suffix

If a **public interface** has no `@MXBean` annotation, JMX recognizes it by convention when its name ends with the exact string **`MXBean`**. For example:

~~~java
public interface CacheMXBean {
    int getSize();
    void clear();
}
~~~

`CacheMXBean` is valid because it has the exact suffix. This is an interface convention and **does not require the implementation class to also be named `Cache`** across all registration modes; that depends on direct registration versus using a wrapper.

Names that **do not automatically trigger** the convention:

~~~java
public interface CacheControl {
    int getSize();
}

public interface CacheMxBean {
    int getSize();
}

public interface CacheMXBeanView {
    int getSize();
}
~~~

These snippets are **sample declarations**. `CacheMxBean` uses different casing; `CacheMXBeanView` contains `MXBean` but **not at the end of the name**. The convention checks the exact suffix, not substring containment or guesswork about the author's intent.

An ordinary interface name like `CacheControl` can still be recognized using `@MXBean` (Rule #3).

### 4.1. The name is not the sole criterion for compliance

Even when `CacheMXBean` is public and properly named, if a getter accepts or returns a type that is not mappable to an OpenType, constructing or registering it as an MXBean can fail. For example, a getter returning an arbitrary `Object` cannot be converted automatically into any OpenType.

Therefore, write unit tests for **naming/annotation** and separate integration tests for **registration/type mapping**, without conflating the two.

## 5. Rule #3 — `@MXBean` and `@MXBean(true)`

Current annotation usage:

~~~java
import javax.management.MXBean;

@MXBean
public interface ServiceView {
    String getMode();
}
~~~

Per the `@MXBean` Javadoc, the annotation without an explicit value defaults to **`value() == true`**. Thus:

~~~java
@MXBean(true)
public interface ServiceView {
    String getMode();
}
~~~

Also means it is recognized as an MXBean interface. Within a single source file, use **only one of the two declarations**—do not declare the same name twice.

When the annotation is true, the interface **does not need** the `MXBean` suffix. For example, `ServiceView` and `ActiveView` in the runnable program are both recognized by `JMX.isMXBeanInterface(...)` as MXBean candidates despite lacking the suffix.

### 5.1. Annotation belongs on the interface, not as a replacement for it

~~~java
@MXBean
public interface ServiceView {
    String getMode();
}

public final class Service implements ServiceView {
    @Override
    public String getMode() {
        return "safe";
    }
}
~~~

The proper pattern is defining the **contract interface**, then having the implementation class implement it. Although `@MXBean` has `@Target(TYPE)`, the recognition rules here examine **Java interfaces**; placing the annotation on a concrete class without an appropriate management interface **does not turn it into an MXBean interface**.

### 5.2. The annotation is runtime metadata

`@MXBean` has `RetentionPolicy.RUNTIME`, so JMX/providers can inspect it via reflection. It should not be misunderstood as a Spring-style annotation that automatically instantiates a bean; JMX registration remains a separate step.

## 6. Rule #4 — `@MXBean(false)` takes precedence over the name

This is a frequently overlooked case:

~~~java
@MXBean(false)
public interface LegacyMXBean {
    String getValue();
}
~~~

Even though `LegacyMXBean` is public and **ends with `MXBean`**, the **`false`** annotation prevents it from being **automatically recognized** as an MXBean interface. JMX does not simply check the suffix and return true.

Comparison:

| Interface | `JMX.isMXBeanInterface` |
| --- | --- |
| `public interface CacheMXBean`, no annotation | `true` |
| `@MXBean public interface ServiceView` | `true` |
| `@MXBean(true) public interface ActiveView` | `true` |
| `@MXBean(false) public interface LegacyMXBean` | `false` |
| `public interface OrdinaryView`, no suffix/annotation | `false` |
| `interface HiddenMXBean`, non-public | `false` |
| Concrete class `NotAnInterface` | `false` |

**When to use `@MXBean(false)`**: typically when you already have an interface whose name happens to end with `MXBean` and you do not want JMX to automatically export it as an MXBean. Do not use it to “safely disable monitoring” instead of access control; it only affects **automatic recognition** and does not stop a privileged caller from explicitly constructing a `StandardMBean(...,true)` wrapper.

### 6.1. An important exception: explicit wrapper flag

Two concepts must be kept distinct:

- `JMX.isMXBeanInterface(LegacyMXBean.class) == false` — due to the `false` annotation.
- `new StandardMBean(new Legacy(), LegacyMXBean.class, true)` — the programmer **explicitly requests** the wrapper to use MXBean semantics.

The explicit `isMXBean=true` constructor does not simply “ask whether the interface name matches”; it selects how the management interface is interpreted inside the wrapper. The second test proves you can force a wrapper to use MXBean semantics on an opted-out interface **provided its method types remain valid**.

**Avoid misuse:** Combining `@MXBean(false)` with forcing `true` makes code confusing; if you genuinely want to export an MXBean, make the contract/annotation clear. What matters is understanding that **annotation naming classification differs from explicit wrapper configuration**.

## 7. Rule #5 — the annotation is not inherited by subinterfaces

Java's `@MXBean` annotation does not carry an automatic rule that “every subinterface is also marked”. For example:

~~~java
@MXBean
public interface ServiceView {
    String getMode();
}

public interface ChildView extends ServiceView {
}
~~~

`JMX.isMXBeanInterface(ServiceView.class)` is `true`; however, `ChildView` **has no annotation of its own and no `MXBean` suffix**, so `JMX.isMXBeanInterface(ChildView.class)` is `false` in Java 17/JDK24 testing.

If you want the subinterface to **also** be automatically recognized, write:

~~~java
@MXBean
public interface ChildView extends ServiceView {
    int getLevel();
}
~~~

Or name the subinterface ending in `MXBean` if that fits your naming convention.

**Distinguish carefully from registering an object implementing multiple interfaces:** JMX has a rule that selects the *most specific* interface if one MXBean interface is a subinterface of all other MXBean candidate interfaces. That **does not** cause `@MXBean` to be inherited onto every subinterface.

## 8. `JMX.isMXBeanInterface(Class<?>)` API: checking the right thing

Java SE 26 provides:

~~~java
boolean recognized =
        JMX.isMXBeanInterface(CacheMXBean.class);
~~~

This is the current static API in `javax.management.JMX`. It is useful for testing naming conventions and annotations before writing registration code.

Notes:

- The argument is **`Class<?>`**; not an instance object or `ObjectName`.
- Do not pass `null`; the Javadoc specifies `JMX.isMXBeanInterface(null)` throws `NullPointerException`.
- For a concrete class, it returns `false` because a class is not an interface.
- For a package-private interface, it returns `false` even with the suffix.
- For a public interface annotated `@MXBean(false)`, it returns `false` even with the suffix.
- For a public interface annotated true, no suffix is needed.

### 8.1. Recognition does not mean “registration succeeded”

Suppose code writes:

~~~java
if (JMX.isMXBeanInterface(CacheMXBean.class)) {
    // Only confirms interface rules; no MXBean has been registered yet.
}
~~~

Neither `MBeanServer.registerMBean` nor getter/operation mapping has been checked yet. A management system needs at least:

1. Recognition of the intended interface.
2. Verification that the object implements the interface and its management methods are valid.
3. Registration in `MBeanServer` with MXBean semantics.
4. Verification of the descriptor/result and readability/writability from `MBeanServer` or a proxy.
5. Management of access permissions, lifecycle, and unregistration.

Some OpenType mapping errors only surface when creating the wrapper/proxy or registering; the recognition method does not guarantee everything will succeed.

## 9. How does **direct registration** choose the MBean type?

When calling:

~~~java
server.registerMBean(implementation, objectName);
~~~

Where `implementation` is an object **not wrapped in `StandardMBean`**, JMX follows the rules described in the `@MXBean` Javadoc:

1. If the class implements `DynamicMBean`: handled via the Dynamic MBean path. `StandardMBean` itself implements `DynamicMBean`, so wrappers follow this branch.
2. If the class matches the **Standard MBean naming convention**: it is treated as a Standard MBean first.
3. If neither of the above matches: examine the MXBean candidate interfaces that the class implements (including through inheritance).
4. If there is **exactly one** MXBean interface candidate, select it.
5. If there are **multiple**, one may still be chosen if it is a **subinterface of all** the other candidates.
6. If no suitable candidate exists, or no single unique candidate can be selected, registration is rejected (typically `NotCompliantMBeanException`).

**Precedence of Standard MBean over MXBean is an important detail.** An implementation class named `Dual` implementing `DualMBean` and `DualMXBean` can be recognized as a **Standard MBean** during direct registration, even though `DualMXBean` itself is a valid MXBean interface.

### 9.1. Precedence diagram

~~~text
registerMBean(object, objectName)
             |
             v
object implements DynamicMBean?
       | yes          | no
       v              v
  Dynamic path   Matches ClassNameMBean pattern?
                        | yes          | no
                        v              v
                  Standard MBean   Collect MXBean candidates
                                        |
                                  count / specificity
                                   /      |       \
                                  1     subtype    ambiguous
                                  |        |           |
                                  v        v           v
                                 MXBean  MXBean      Reject
~~~

Do not write your own reflection scanner checking `clazz.getSimpleName().endsWith("MXBean")` to replace JMX's algorithm. MBeanServer has precedence ordering and multi-interface handling that shortcuts miss.

### 9.2. Case where a subinterface takes precedence

~~~java
public interface BaseMXBean {
    int getCount();
}

public interface ExtendedMXBean extends BaseMXBean {
    String getName();
}

public final class Extended implements ExtendedMXBean {
    public int getCount() { return 7; }
    public String getName() { return "child"; }
}
~~~

When direct-registering `new Extended()`, the MXBean candidates include `BaseMXBean` and `ExtendedMXBean`; the subinterface `ExtendedMXBean` is more specific and is selected. The second example verifies successful registration, descriptor `mxbean=true`, and reading the `Name` attribute.

### 9.3. Case where multiple unrelated MXBeans are rejected

~~~java
public interface LeftMXBean {
    int getLeft();
}

public interface RightMXBean {
    int getRight();
}

public final class Ambiguous
        implements LeftMXBean, RightMXBean {
    public int getLeft() { return 1; }
    public int getRight() { return 2; }
}
~~~

Neither interface is a subinterface of the other, so **direct registration cannot select a unique management interface** and throws `NotCompliantMBeanException`. Ambiguity can be avoided by choosing a unified management interface or using an explicit wrapper `StandardMBean(impl, chosenInterface, true)` where appropriate; do not arbitrarily export all methods.

## 10. `StandardMBean` wrapper: two vs. three arguments differ

A practical confusion verified on JDK24:

~~~java
StandardMBean standard =
        new StandardMBean(new Cache(), CacheMXBean.class);
~~~

Even though `CacheMXBean` is recognized by `JMX.isMXBeanInterface(...)`, the **two-argument** constructor above creates a **Standard MBean** wrapper per the Javadoc. The `mxbean` descriptor is false in testing.

To explicitly create an **MXBean** wrapper:

~~~java
StandardMBean mxbean =
        new StandardMBean(new Cache(), CacheMXBean.class, true);
~~~

`true` is the `isMXBean` parameter. JMX then applies **MXBean mapping**; for instance, `List<String>` is exposed via OpenData as `String[]`.

| Creation/registration style | Behavior to remember |
| --- | --- |
| `server.registerMBean(new Cache(), name)` | Direct classification: checks Dynamic/Standard naming, then finds MXBean candidates |
| `new StandardMBean(new Cache(), CacheMXBean.class)` | **Standard MBean wrapper** (two arguments) |
| `new StandardMBean(new Cache(), CacheMXBean.class, false)` | **Standard MBean wrapper** |
| `new StandardMBean(new Cache(), CacheMXBean.class, true)` | **MXBean wrapper** |
| `new StandardMBean(new Legacy(), LegacyMXBean.class)` with `@MXBean(false)` | Standard MBean wrapper matching opt-out |
| `new StandardMBean(new Legacy(), LegacyMXBean.class, true)` | Forces explicit MXBean semantics if contract/type mapping is valid |

These snippets require the `Cache`/`Legacy` classes and corresponding interfaces from the program in section 14. Do not copy individual lines into a file without definitions and expect standalone compilation.

### 10.1. When to use the `StandardMBean` wrapper?

- The implementation class name does not follow the direct naming convention, yet the management interface is clear.
- You want to select **exactly one** interface when an object implements multiple interfaces.
- You want explicit Standard vs. MXBean semantics via `isMXBean`.
- You want custom MBeanInfo/descriptions by subclassing `StandardMBean` using the appropriate API.
- You want to avoid relying on auto-selection when the system has multiple management contracts.

Although the wrapper is a `DynamicMBean`, `StandardMBean` here is **not a deprecated legacy API**; it remains supported in Java SE 26.

### 10.2. The constructor does not do what the application must do

The wrapper only controls how the management interface is exported; it does not create a TCP listener, enable remote JMX, or provide authentication. All of that is a separate part of management/monitoring deployment.

## 11. MXBean compliance: Java types must convert to OpenType

The biggest difference between MXBean and Standard MBean is **Open Types**. MXBean is designed so generic tools can read data without loading application-specific classes. JMX defines type mappings, for example:

| Java type in interface | Corresponding OpenData | Notes |
| --- | --- | --- |
| `int`, `long`, `boolean` | `SimpleType.INTEGER/LONG/BOOLEAN` and boxed Java values | Primitive data |
| `String` | `SimpleType.STRING` | Direct type |
| `ObjectName` | `SimpleType.OBJECTNAME` | MBean reference |
| `String[]` | `ArrayType` | Array |
| `List<String>` | `String[]` under `ArrayType(SimpleType.STRING)` | Verified with `MBeanServer.getAttribute` |
| `Set<String>` | Open array representation | Manage semantics/reconstruction |
| `enum` | `String` | Enum name |
| `Map<K,V>` with valid K,V | `TabularData` | Keys and values must be mappable |
| Eligible Java record/bean | `CompositeData` | Subject to mapping/reconstruction rules |
| MXBean interface reference | `ObjectName` | Subject to MXBean reference rules |
| Arbitrary `Object` | **No valid automatic mapping** | Should not be exported as an arbitrary Object |

**Type mapping** also evaluates **reconstructibility**: when a client sends a parameter via a proxy, MXBean must be able to reconstruct the Java value from OpenData; client-side proxies need reconstruction for return types when reading. Do not assume every `List<MyCustomType>` or `Map<Object,Object>` will work.

### 11.1. `List<String>` example: OpenType proof

Interface:

~~~java
public interface CacheMXBean {
    List<String> getTags();
}
~~~

The implementation returns `List.of("alpha", "beta")`. With a **registered MXBean**, calling:

~~~java
Object raw = server.getAttribute(name, "Tags");
boolean isOpen = raw instanceof String[];
~~~

The test receives `isOpen == true`. With a typed MXBean proxy:

~~~java
CacheMXBean proxy =
        JMX.newMXBeanProxy(server, name, CacheMXBean.class);

List<String> tags = proxy.getTags();
~~~

The proxy maps the data back from `String[]` to `List<String>` per the contract. A two-argument **Standard MBean** wrapper does not apply MXBean OpenType conversion in the same way; this can cause issues for remote/generic tools encountering model-specific Java objects.

### 11.2. Valid name suffix, yet still invalid type mapping

~~~java
public interface InvalidTypeMXBean {
    Object getAnything();
}
~~~

The suffix and visibility are valid; however, an arbitrary `Object` has no general MXBean OpenType mapping. When attempting to build an explicit wrapper:

~~~java
new StandardMBean(
        new InvalidType(), InvalidTypeMXBean.class, true);
~~~

JDK24 threw `IllegalArgumentException` in testing because a compliant MXBean interface could not be constructed. That is why you should **write unit tests for registration/wrapper construction**, not just name checks.

### 11.3. Getter/setter/operation naming rules

JMX interprets interface methods according to these patterns:

- `T getN()`: readable attribute named `N`.
- `boolean isN()`: readable boolean attribute named `N`.
- `void setN(T value)`: writable attribute named `N`.
- Other methods: JMX operations, such as `void clear()`.

Example:

~~~java
public interface CacheMXBean {
    int getSize();
    boolean isEnabled();
    void setEnabled(boolean value);
    void clear();
}
~~~

This exposes attributes `Size` (read-only), `Enabled` (read/write), and operation `clear`.

Do not define two getters with the same attribute name and conflicting return types; getter/setter for the same attribute must have compatible types per JMX rules. Avoid overloaded methods that complicate operation signatures; validate the contract during implementation.

## 12. Do not confuse `JMX.isMXBeanInterface` with the `mxbean` descriptor

The two serve different purposes:

- `JMX.isMXBeanInterface(Some.class)` asks **is this interface class recognized under MXBean rules?**
- `server.getMBeanInfo(name).getDescriptor().getFieldValue(JMX.MXBEAN_FIELD)` asks **does the registered instance have metadata indicating it is an MXBean?**

To check an instance:

~~~java
Object raw = server.getMBeanInfo(name)
        .getDescriptor()
        .getFieldValue(JMX.MXBEAN_FIELD);

boolean actualMxBean =
        Boolean.parseBoolean(String.valueOf(raw));
~~~

`JMX.MXBEAN_FIELD` is the string constant for the descriptor field name `mxbean`. Do not hardcode an assumption that the return type is always `Boolean` or always `String` when reading descriptors across different providers; validate metadata according to the contract/application.

### 12.1. Why did the two-argument test produce a different result?

~~~text
JMX.isMXBeanInterface(CacheMXBean.class)
    --> true                 (interface recognition)

new StandardMBean(new Cache(), CacheMXBean.class)
    --> Standard wrapper     (explicit wrapper constructor selection)

new StandardMBean(new Cache(), CacheMXBean.class, true)
    --> MXBean wrapper       (explicit MXBean selection)

server.registerMBean(new Cache(), name)
    --> MXBean via direct auto-detection
        when no Dynamic/Standard pattern wins
~~~

All 4 results have been verified by a runnable program. This is not an API contradiction; the methods perform **different jobs**.

## 13. Accessing an MBean through the right proxy type

For a registered MXBean:

~~~java
CacheMXBean proxy =
        JMX.newMXBeanProxy(server, name, CacheMXBean.class);

int count = proxy.getSize();
List<String> values = proxy.getTags();
proxy.clear();
~~~

For a Standard MBean:

~~~java
LegacyMXBean proxy =
        JMX.newMBeanProxy(server, name, LegacyMXBean.class);

String value = proxy.getValue();
~~~

`LegacyMXBean` intentionally has `@MXBean(false)` while keeping the suffix. It is wrapped as a Standard MBean in the example to show that **when choosing a proxy, rely on registered semantics**, not just the interface name.

Some proxy/attribute pairs with simple types may happen to work even if you use the wrong helper; do not conclude that using the wrong proxy type always raises an exception. With complex OpenData mapping, the difference can cause type conversion errors and broken contracts. Register, inspect the descriptor, and use the matching proxy.

### 13.1. MBeanServer does not automatically open network connections

In the demo:

~~~java
MBeanServer server =
        MBeanServerFactory.createMBeanServer("demo");
~~~

This is an **in-process MBeanServer**; the domain name `demo` is not a URL/host. `JMX.newMXBeanProxy(server,...)` creates a typed proxy talking to the local `MBeanServerConnection`.

**No JMX remote connector is created** unless code explicitly sets up a connector/port. Remote JMX management is a separate configuration; never expose a management interface without TLS/authentication/authorization.

## 14. Complete Program #1 — MXBean recognition and registration

### 14.1. Test objectives

The file `MxBeanRecognitionDemo.java` runs standalone on Java 17+:

1. Tests all 8 `JMX.isMXBeanInterface` recognition rules.
2. Creates an in-JVM MBeanServer, **without opening remote JMX**.
3. Registers `CacheMXBean` via `StandardMBean(...,true)`, checking the descriptor.
4. Registers the two-argument wrapper for the same interface, proving it is a Standard MBean.
5. Direct-registers `new Cache()`, letting JMX auto-detect the MXBean.
6. Reads `List<String>` via `MBeanServer.getAttribute` and receives `String[]` OpenData.
7. Uses a typed MXBean proxy to read Size, Tags, and invoke clear.
8. Registers an annotated interface without suffix using an explicit MXBean wrapper.
9. Registers the `@MXBean(false)` interface as a Standard MBean and uses a Standard proxy.
10. Attempts an interface with an unconvertible `Object` return type.
11. Unregisters all demo MBeans and releases the MBeanServer in `finally`.

All data is mocked in memory. It avoids `ManagementFactory.getPlatformMBeanServer()` so it does not alter the JVM's shared registry, and creates no JMX remote connection.

### 14.2. Source code `MxBeanRecognitionDemo.java`

~~~java
import java.util.List;
import javax.management.JMX;
import javax.management.MBeanServer;
import javax.management.MBeanServerFactory;
import javax.management.MXBean;
import javax.management.ObjectName;
import javax.management.StandardMBean;

public final class MxBeanRecognitionDemo {
    public interface CacheMXBean {
        int getSize();
        List<String> getTags();
        void clear();
    }
    public static final class Cache implements CacheMXBean {
        private int size = 7;
        public int getSize() { return size; }
        public List<String> getTags() {
            return List.of("alpha", "beta");
        }
        public void clear() { size = 0; }
    }

    @MXBean
    public interface ServiceView {
        String getMode();
    }
    public static final class Service implements ServiceView {
        public String getMode() { return "safe"; }
    }

    @MXBean(true)
    public interface ActiveView {
        long getRequests();
    }

    @MXBean(false)
    public interface LegacyMXBean {
        String getValue();
    }
    public static final class Legacy implements LegacyMXBean {
        public String getValue() { return "std"; }
    }

    public interface OrdinaryView {
        int getNumber();
    }
    interface HiddenMXBean {
        int getX();
    }
    public static final class NotAnInterface { }
    public interface ChildView extends ServiceView { }

    public interface InvalidTypeMXBean {
        Object getAnything();
    }
    public static final class InvalidType
            implements InvalidTypeMXBean {
        public Object getAnything() {
            return new Object();
        }
    }

    private static void require(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    private static boolean descriptorMx(
            MBeanServer server, ObjectName name)
            throws Exception {
        Object raw = server.getMBeanInfo(name)
                .getDescriptor()
                .getFieldValue(JMX.MXBEAN_FIELD);
        return Boolean.parseBoolean(String.valueOf(raw));
    }

    public static void main(String[] args) throws Exception {
        require(JMX.isMXBeanInterface(CacheMXBean.class), "suffix");
        require(JMX.isMXBeanInterface(ServiceView.class), "marker");
        require(JMX.isMXBeanInterface(ActiveView.class), "true");
        require(!JMX.isMXBeanInterface(LegacyMXBean.class), "false");
        require(!JMX.isMXBeanInterface(OrdinaryView.class), "ordinary");
        require(!JMX.isMXBeanInterface(HiddenMXBean.class), "nonpublic");
        require(!JMX.isMXBeanInterface(NotAnInterface.class), "class");
        require(!JMX.isMXBeanInterface(ChildView.class), "child");

        System.out.println("Public suffix MXBean: true");
        System.out.println("Public @MXBean interface: true");
        System.out.println("Public @MXBean(true) interface: true");
        System.out.println("@MXBean(false) overrides suffix: true");
        System.out.println("Unannotated ordinary interface: false");
        System.out.println("Nonpublic suffix interface: false");
        System.out.println(
                "Concrete class is an MXBean interface: false");
        System.out.println(
                "Child interface without marker/suffix: false");

        MBeanServer mbs =
                MBeanServerFactory.createMBeanServer("demo");

        ObjectName cacheName =
                new ObjectName("demo.mx:type=Cache");
        ObjectName directName =
                new ObjectName("demo.mx:type=Direct");
        ObjectName twoArgName =
                new ObjectName("demo.mx:type=TwoArg");
        ObjectName serviceName =
                new ObjectName("demo.mx:type=Service");
        ObjectName legacyName =
                new ObjectName("demo.mx:type=Legacy");

        try {
            mbs.registerMBean(
                    new StandardMBean(
                            new Cache(), CacheMXBean.class, true),
                    cacheName);
            require(descriptorMx(mbs, cacheName), "wrapper MXBean");
            System.out.println(
                    "Explicit StandardMBean(...,true) is MXBean: true");

            mbs.registerMBean(
                    new StandardMBean(new Cache(), CacheMXBean.class),
                    twoArgName);
            require(!descriptorMx(mbs, twoArgName), "2-arg Standard");
            System.out.println(
                    "Two-argument StandardMBean is Standard: true");

            mbs.registerMBean(new Cache(), directName);
            require(descriptorMx(mbs, directName),
                    "automatic detection");
            System.out.println(
                    "Direct registration auto-detects MXBean: true");

            Object rawTags = mbs.getAttribute(cacheName, "Tags");
            require(rawTags instanceof String[], "List OpenType map");
            System.out.println(
                    "List<String> maps to String[] OpenType: true");

            CacheMXBean mxProxy =
                    JMX.newMXBeanProxy(
                            mbs, cacheName, CacheMXBean.class);
            require(mxProxy.getSize() == 7, "read");
            require(mxProxy.getTags().equals(
                    List.of("alpha", "beta")), "list reconstruction");
            mxProxy.clear();
            require(mxProxy.getSize() == 0, "operation");
            System.out.println(
                    "Typed MXBean proxy read/clear: true");

            mbs.registerMBean(
                    new StandardMBean(
                            new Service(), ServiceView.class, true),
                    serviceName);
            require(descriptorMx(mbs, serviceName), "annotation");
            require("safe".equals(
                    mbs.getAttribute(serviceName, "Mode")),
                    "attribute");
            System.out.println(
                    "Annotated no-suffix interface registers: true");

            mbs.registerMBean(
                    new StandardMBean(
                            new Legacy(), LegacyMXBean.class),
                    legacyName);
            require(!descriptorMx(mbs, legacyName),
                    "opt-out wrapper");
            LegacyMXBean stdProxy =
                    JMX.newMBeanProxy(
                            mbs, legacyName, LegacyMXBean.class);
            require("std".equals(stdProxy.getValue()),
                    "standard proxy");
            System.out.println(
                    "Opt-out interface uses Standard MBean proxy: true");

            boolean mappingRejected = false;
            try {
                new StandardMBean(
                        new InvalidType(),
                        InvalidTypeMXBean.class, true);
            } catch (IllegalArgumentException expected) {
                mappingRejected = true;
            }
            require(mappingRejected,
                    "invalid Object return type");
            System.out.println(
                    "Unsupported Object result mapping rejected: true");
        } finally {
            for (ObjectName name : new ObjectName[] {
                    cacheName, directName, twoArgName,
                    serviceName, legacyName }) {
                if (mbs.isRegistered(name)) {
                    mbs.unregisterMBean(name);
                }
            }
            MBeanServerFactory.releaseMBeanServer(mbs);
        }
        System.out.println(
                "Temporary MBeanServer released: true");
        System.out.println(
                "No JMX remote connector opened: true");
    }
}
~~~

### 14.3. Run commands

Save with the exact filename `MxBeanRecognitionDemo.java`:

~~~sh
javac --release 17 MxBeanRecognitionDemo.java
java MxBeanRecognitionDemo
~~~

No external libraries or remote JMX required. The test compiled with `javac --release 17` on JDK24 and ran successfully.

**Exact 18-line stdout:**

~~~text
Public suffix MXBean: true
Public @MXBean interface: true
Public @MXBean(true) interface: true
@MXBean(false) overrides suffix: true
Unannotated ordinary interface: false
Nonpublic suffix interface: false
Concrete class is an MXBean interface: false
Child interface without marker/suffix: false
Explicit StandardMBean(...,true) is MXBean: true
Two-argument StandardMBean is Standard: true
Direct registration auto-detects MXBean: true
List<String> maps to String[] OpenType: true
Typed MXBean proxy read/clear: true
Annotated no-suffix interface registers: true
Opt-out interface uses Standard MBean proxy: true
Unsupported Object result mapping rejected: true
Temporary MBeanServer released: true
No JMX remote connector opened: true
~~~

### 14.4. Interpreting results by group

**First 8 lines:** Interface rules: suffix/annotation true are recognized; annotation false, non-public interfaces, concrete classes, and child interfaces without their own annotation/suffix are not recognized.

**Explicit wrapper and two-arg wrapper:** With the same `CacheMXBean`, `StandardMBean(..., true)` creates an MXBean; `StandardMBean(object, interface)` creates a Standard MBean. This proves **a valid name does not automatically apply MXBean semantics to every wrapper constructor**.

**Direct registration:** When calling `registerMBean(new Cache(), name)`, the implementation class `Cache` has no Standard MBean interface `CacheMBean`, yet implements an MXBean interface `CacheMXBean`, so auto-detection chooses MXBean.

**List mapping:** `List<String>` on the Java interface is exposed by MBeanServer as `String[]`, a valid OpenType; the typed proxy converts it back into `List<String>`.

**@MXBean without suffix:** `ServiceView` is wrapped with `true` and successfully registered as an MXBean; getter `getMode()` returns `Mode`.

**Opt-out Standard MBean:** `LegacyMXBean` is excluded from auto-recognition by `@MXBean(false)`, yet remains a valid Java interface for `StandardMBean` wrapper to export as Standard; `newMBeanProxy` should be used to follow Standard semantics.

**Invalid Java type:** `Object getAnything()` cannot be automatically mapped to an arbitrary OpenType, so the constructor requesting MXBean semantics is rejected.

**Cleanup:** The demo uses a temporary MBeanServer, unregisters in `finally`, and releases the server without touching the platform MBeanServer or remote JMX configuration.

## 15. Complete Program #2 — precedence order and multiple candidates

The example `MxBeanSelectionDemo.java` covers rules that `JMX.isMXBeanInterface` alone cannot demonstrate: Standard naming precedence during direct registration; selecting the most specific subinterface; rejecting multiple unrelated MXBeans; and explicit wrapper `isMXBean=true`.

### 15.1. Source code `MxBeanSelectionDemo.java`

~~~java
import javax.management.JMX;
import javax.management.MBeanServer;
import javax.management.MBeanServerFactory;
import javax.management.MXBean;
import javax.management.NotCompliantMBeanException;
import javax.management.ObjectName;
import javax.management.StandardMBean;

public final class MxBeanSelectionDemo {
    public interface DualMBean {
        int getStandard();
    }
    public interface DualMXBean {
        int getMx();
    }
    public static final class Dual
            implements DualMBean, DualMXBean {
        public int getStandard() { return 3; }
        public int getMx() { return 9; }
    }

    public interface LeftMXBean {
        int getLeft();
    }
    public interface RightMXBean {
        int getRight();
    }
    public static final class Ambiguous
            implements LeftMXBean, RightMXBean {
        public int getLeft() { return 1; }
        public int getRight() { return 2; }
    }

    public interface BaseMXBean {
        int getCount();
    }
    public interface ExtendedMXBean extends BaseMXBean {
        String getName();
    }
    public static final class Extended
            implements ExtendedMXBean {
        public int getCount() { return 7; }
        public String getName() { return "child"; }
    }

    @MXBean(false)
    public interface OptOutMXBean {
        int getValue();
    }
    public static final class OptOut
            implements OptOutMXBean {
        public int getValue() { return 11; }
    }

    private static boolean isMX(
            MBeanServer mbs, ObjectName name)
            throws Exception {
        return Boolean.parseBoolean(String.valueOf(
                mbs.getMBeanInfo(name)
                        .getDescriptor()
                        .getFieldValue(JMX.MXBEAN_FIELD)));
    }

    private static void require(
            boolean value, String message) {
        if (!value) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args)
            throws Exception {
        MBeanServer mbs =
                MBeanServerFactory.createMBeanServer("priority");
        ObjectName dualName =
                new ObjectName("priority:type=Dual");
        ObjectName extendedName =
                new ObjectName("priority:type=Extended");
        ObjectName ambiguousName =
                new ObjectName("priority:type=Ambiguous");
        ObjectName forcedName =
                new ObjectName("priority:type=Forced");

        try {
            mbs.registerMBean(new Dual(), dualName);
            require(!isMX(mbs, dualName),
                    "Standard priority");
            require(Integer.valueOf(3).equals(
                    mbs.getAttribute(dualName, "Standard")),
                    "Standard attr");
            System.out.println(
                    "Standard MBean name takes precedence: true");

            mbs.registerMBean(
                    new Extended(), extendedName);
            require(isMX(mbs, extendedName),
                    "most specific MXBean");
            require("child".equals(
                    mbs.getAttribute(extendedName, "Name")),
                    "most-specific operation missing");
            System.out.println(
                    "Most specific subinterface selected: true");

            boolean ambiguousRejected = false;
            try {
                mbs.registerMBean(
                        new Ambiguous(), ambiguousName);
            } catch (NotCompliantMBeanException expected) {
                ambiguousRejected = true;
            }
            require(ambiguousRejected,
                    "Ambiguous interfaces accepted");
            System.out.println(
                    "Unrelated multiple MXBeans rejected: true");

            mbs.registerMBean(
                    new StandardMBean(
                            new OptOut(),
                            OptOutMXBean.class, true),
                    forcedName);
            require(isMX(mbs, forcedName),
                    "Forced MXBean wrapper");
            System.out.println(
                    "Explicit isMXBean=true overrides auto opt-out: true");
        } finally {
            for (ObjectName name : new ObjectName[] {
                    dualName, extendedName,
                    ambiguousName, forcedName }) {
                if (mbs.isRegistered(name)) {
                    mbs.unregisterMBean(name);
                }
            }
            MBeanServerFactory.releaseMBeanServer(mbs);
        }
        System.out.println(
                "All demo registrations cleaned: true");
    }
}
~~~

### 15.2. Compilation and output

~~~sh
javac --release 17 MxBeanSelectionDemo.java
java MxBeanSelectionDemo
~~~

**Exact stdout**, verified with Java17 source compatibility on JDK24:

~~~text
Standard MBean name takes precedence: true
Most specific subinterface selected: true
Unrelated multiple MXBeans rejected: true
Explicit isMXBean=true overrides auto opt-out: true
All demo registrations cleaned: true
~~~

These tests show that **implementation selection rules during registration** are a separate layer from `JMX.isMXBeanInterface`. A single interface may be an MXBean candidate, yet an object implementing multiple different candidates cannot be auto-registered unless one candidate is the most specific subinterface.

### 15.3. Why is testing the annotation/suffix alone insufficient?

If you only write:

~~~java
assert JMX.isMXBeanInterface(DualMXBean.class);
~~~

You might mistakenly think direct-registering `new Dual()` produces an MXBean. In reality, because `Dual` implements `DualMBean` matching the **Standard MBean** naming convention for the implementation class name, the Standard branch wins. You must check `MBeanInfo` of the registered object.

## 16. Choosing auto-detection or explicit wrapper in real projects?

### 16.1. Auto-detection when the contract is simple

~~~java
server.registerMBean(
        new Cache(),
        new ObjectName("example:type=Cache"));
~~~

This snippet uses class `Cache` implementing `CacheMXBean`. Ensure the class does not simultaneously match another Standard MBean naming pattern and does not have multiple ambiguous MXBean candidates.

### 16.2. Explicit wrapper when deterministic behavior is desired

~~~java
server.registerMBean(
        new StandardMBean(
                new Cache(), CacheMXBean.class, true),
        new ObjectName("example:type=Cache"));
~~~

`true` makes the MXBean choice explicit. During code review, readers can immediately see the semantics without tracing back interface names, parent interfaces, or Standard MBean naming precedence.

### 16.3. Proxy selection must match registration style

- MXBean → `JMX.newMXBeanProxy(...)` when a typed proxy and OpenType conversions are needed.
- Standard MBean → `JMX.newMBeanProxy(...)`.
- Generic tools → read `MBeanInfo` and `Descriptor`, accessing `MBeanServerConnection` via `getAttribute`/`invoke`.

For MXBeans referencing other MXBeans or nested composites, thoroughly test mapping and type reconstruction. Do not assume that because reading a `String` succeeds, every data type will work.

## 17. Common errors and diagnostics

| Symptom | Possible cause | How to check/fix |
| --- | --- | --- |
| `JMX.isMXBeanInterface(...) == false` | Interface is not public | Declare management interface `public` |
| `false` even though name contains MXBean | Suffix not at end or wrong case | Name strictly `...MXBean` |
| `false` even though name ends with MXBean | Has `@MXBean(false)` | Check annotations explicitly |
| `false` on subinterface | Parent annotation does not auto-mark subinterface | Add annotation/convention on child |
| `false` on class | Argument is not an interface | Pass `SomeMXBean.class` |
| `NullPointerException` | Passed null to `JMX.isMXBeanInterface` | Do not pass null |
| Instance has descriptor `mxbean=false` | Registered as Standard MBean, two-arg wrapper, or Standard priority | Check registration mode and constructor flag |
| Direct registration selects Standard | Implementation matches `ClassNameMBean` | Use explicit MXBean wrapper if desired |
| Direct registration rejected | Multiple unrelated MXBeans | Select most specific interface or explicit wrapper |
| Direct registration rejected | No valid management interface | Check public interface and convention |
| Wrapper cannot be created | Object does not implement selected interface | Fix contract/class |
| MXBean construction throws | Java method type is not OpenType-mappable | Design DTO/record/collection with valid mapping |
| Getter/attribute missing | Wrong `getN/isN/setN` naming or wrong interface selected | Inspect `MBeanInfo` attributes/operations |
| Client receives `String[]` instead of List | Reading raw OpenData MXBean | Use typed MXBean proxy or handle OpenData |
| Proxy conversion error | Proxy type mismatches registered MXBean/Standard, or reconstruction fails | Check descriptor and mapping |
| Standard MBean exports custom object hard to use remotely | No OpenData conversion | Switch to a valid MXBean |
| Duplicate registered ObjectName | MBean with same name already exists | Unregister / enforce unique ObjectName per policy |
| MBeanServer still retains object after test | Forgot to unregister | `finally` + `unregisterMBean` |
| Checked wrong platform server | Unintentionally used `ManagementFactory.getPlatformMBeanServer` | Use `MBeanServerFactory` to create a local test server |
| Remote JMX unreachable | No JMX connector configured | Local registration does not open remote endpoint |
| Remote JMX exposed | Connector opened without auth/TLS/network ACL | Secure management port, enforce authorization |

**Exception note:** In testing, explicit `StandardMBean(..., true)` with an unmappable type reports `IllegalArgumentException`. Direct `MBeanServer.registerMBean` with ambiguous interfaces reports `NotCompliantMBeanException`. The exact exception class and failure timing depend on the API path and provider/JDK; do not rely on a single exception type as a policy decision trigger.

## 18. Safety when using MXBeans: recognition is not access control

An MXBean is a **management interface**. An exported getter or operation can expose data or perform actions such as resetting counters, flushing caches, or changing configs. Ensure you:

1. Export only approved attributes/operations; never include secrets, credentials, access tokens, or raw customer data.
2. Separate read-only metrics from operations with side effects.
3. If `MBeanServer` is shared across modules in the same JVM, understand internal access scope; never treat a name suffix as a security boundary.
4. Never open a public JMX remote connector without authentication, authorization, TLS, and network ACLs.
5. Never let clients arbitrarily choose `ObjectName` or operation names without service-layer authorization checks.
6. Watch out for DoS: expensive getters/operations can stall JMX monitoring threads.
7. Never return mutable internal collections that expose state or allow out-of-contract mutation; MXBean OpenData mapping is type conversion, **not a security policy itself**.
8. When exporting complex structures, check whether fields/keys leak topology, internal data, or user identifiers.
9. Unregister/close connection resources in shutdown/test lifecycles; do not create unbounded MBean instances.

**`@MXBean(false)` does not stop a caller from creating a `StandardMBean(..., true)` wrapper if the caller has permission to do so.** Restricting access requires MBeanServer/connector governance and authorization, not annotation naming.

## 19. Recommended test matrix for MXBean recognition

| Case | Test design | Expected result |
| --- | --- | --- |
| Public interface with suffix | `CacheMXBean` | `isMXBeanInterface == true` |
| Public interface with `@MXBean` | `ServiceView` | `true` |
| Public interface with `@MXBean(true)` | `ActiveView` | `true` |
| Public interface with `@MXBean(false)` and suffix | `LegacyMXBean` | `false` |
| Public interface without suffix/annotation | `OrdinaryView` | `false` |
| Non-public interface with suffix | `HiddenMXBean` | `false` |
| Concrete class | `NotAnInterface.class` | `false` |
| Subinterface without annotation/suffix | `ChildView` extends annotated | `false` for `ChildView` itself |
| Null Class argument | `JMX.isMXBeanInterface(null)` | `NullPointerException` |
| Direct register single MXBean candidate | `new Cache()` | MXBean descriptor true |
| Direct register class with Standard pattern | `Dual implements DualMBean, DualMXBean` | Standard selected |
| Direct register multiple candidates with subtype | `ExtendedMXBean extends BaseMXBean` | Subtype selected |
| Direct register multiple unrelated candidates | `LeftMXBean + RightMXBean` | `NotCompliantMBeanException` |
| Two-argument wrapper | `new StandardMBean(cache, CacheMXBean.class)` | Standard descriptor |
| Explicit MXBean wrapper | `new StandardMBean(cache, CacheMXBean.class, true)` | MXBean descriptor |
| Explicit opt-out override | `@MXBean(false)` with wrapper flag true | MXBean if types valid |
| Standard opt-out registration | `new StandardMBean(legacy, LegacyMXBean.class)` | Readable via Standard proxy |
| OpenType mapping | `List<String> getTags()` | Raw `String[]`, typed proxy `List<String>` |
| Unsupported type | `Object getAnything()` | MXBean construction rejected |
| Getter naming | `getSize()` | Attribute `Size` |
| Operation naming | `clear()` | Operation `clear` |
| Proxy semantics | `JMX.newMXBeanProxy` | Reads and invokes operation properly |
| Descriptor metadata | `JMX.MXBEAN_FIELD` | Identifies registered kind |
| Existing ObjectName | Duplicate registration | Rejects/handles already-exists |
| Cleanup | `unregisterMBean`/release | Leaves no leftover demo MBeans |
| Remote management | No `JMXConnector` opened | No remote listener from unit tests |
| Java17 compatibility | `javac --release 17` | Both demos compile and run |

**Practical test checklist:** Verify interface classification, object registration, MBeanInfo metadata, OpenType data readback, and typed proxies. Do not test naming alone.

## 20. Self-check questions

**Question 1.** Does a public interface named `CacheMXBean` need `@MXBean`?

**Answer:** No, unless another annotation overrides it. The `MXBean` suffix alone is sufficient to recognize the interface by convention.

**Question 2.** How does `@MXBean` differ from `@MXBean(true)`?

**Answer:** In terms of recognition semantics, they are equivalent; the default annotation value is `true`.

**Question 3.** What does `@MXBean(false)` on `LegacyMXBean` do?

**Answer:** It prevents auto-recognition as an MXBean interface even though the name ends with the `MXBean` suffix.

**Question 4.** Is a non-public interface with the right suffix recognized?

**Answer:** No. The Javadoc rules require a public interface.

**Question 5.** Does `ChildView extends ServiceView` automatically inherit `@MXBean` from `ServiceView`?

**Answer:** No; if `ChildView` has neither the annotation nor the suffix, `JMX.isMXBeanInterface(ChildView.class)` remains false.

**Question 6.** Does `JMX.isMXBeanInterface` automatically create an MXBean instance?

**Answer:** No. It is a check on `Class<?>`, and does not instantiate or register an MBean.

**Question 7.** Why can `new StandardMBean(cache, CacheMXBean.class)` be a Standard MBean?

**Answer:** Because the two-argument constructor selects Standard MBean semantics. For an MXBean wrapper, use the constructor with `isMXBean=true`.

**Question 8.** When direct-registering a class implementing both `ClassNameMBean` and `ClassNameMXBean`, which takes priority?

**Answer:** Per the Javadoc, Standard MBean naming is checked before MXBean candidates, so Standard MBean can win.

**Question 9.** If a class implements two unrelated MXBean interfaces, what happens on direct registration?

**Answer:** Since there is no single interface or subinterface of all candidates, registration is rejected. Choose an explicit management interface or explicit wrapper.

**Question 10.** If a child interface extends a parent MXBean interface, can direct registration pick the child?

**Answer:** Yes, if the child is itself an MXBean candidate and is a subinterface of all other candidates. This is the multi-interface selection rule, not automatic annotation inheritance.

**Question 11.** Is `Object getAnything()` a valid default MXBean type?

**Answer:** No. MXBean must convert Java types to Open Types; an arbitrary `Object` has no general mapping.

**Question 12.** Why does raw JMX receive `String[]` when the interface declares `List<String>`?

**Answer:** MXBean maps `List<String>` to the OpenType array `String[]` so generic tools can read it.

**Question 13.** Which proxy should be used for an MXBean?

**Answer:** `JMX.newMXBeanProxy(...)`; for a Standard MBean, use `JMX.newMBeanProxy(...)` matching the registered semantics.

**Question 14.** How can you verify an instance is an MXBean after registration?

**Answer:** Inspect `MBeanInfo.getDescriptor().getFieldValue(JMX.MXBEAN_FIELD)` (or OpenMBeanInfo metadata) rather than inferring solely from the interface name.

**Question 15.** Must an `ObjectName` end with the `MXBean` suffix?

**Answer:** No. `ObjectName` is the MBean instance identity (domain/key properties), not the management interface class name.

**Question 16.** Do you need to open a JMX remote port to unit test registration?

**Answer:** No. A local `MBeanServer` is sufficient to test recognition, OpenTypes, proxies, and operations.

**Question 17.** Does `@MXBean(false)` prevent a caller from creating a `StandardMBean(...,true)` wrapper?

**Answer:** No; the explicit `isMXBean` flag dictates wrapper semantics if the interface satisfies compliance. Do not use this annotation as an authorization mechanism.

**Question 18.** Is a CPU-intensive getter safe simply because it is inside an MXBean?

**Answer:** No. MXBean only governs management representation; it does not add CPU timeouts, quotas, or authorization.

**Question 19.** When should registration failures be tested in CI?

**Answer:** Whenever changing methods, return/parameter types, inheritance, or annotations; always verify OpenType mapping and proxies, not just `isMXBeanInterface`.

**Question 20.** What is the most important principle?

**Answer:** **Public + suffix/annotation determines interface recognition; the registration path chooses Standard vs. MXBean; and type mapping determines compliance.** Verify all three layers.

**Remember:** An interface is recognized by JMX as an MXBean when it is **public** and (its name ends with `MXBean` without `@MXBean(false)`, or it has `@MXBean`/`@MXBean(true)`). Annotations do not automatically mark subinterfaces; JMX auto-registration prioritizes Dynamic/Standard patterns first before selecting a single or most specific MXBean candidate. `StandardMBean(impl, interface)` creates a Standard wrapper, whereas `StandardMBean(impl, interface, true)` creates an MXBean wrapper. Beyond that, valid OpenType mapping, successful registration, accurate `MBeanInfo`, and the matching proxy are still required. **Name recognition is no substitute for JMX compliance or security.**

### Current official documentation

- [Oracle Java SE 26 — MXBean annotation and MXBean specification](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MXBean.html): public/naming/annotation, direct-registration priority, OpenType mapping, method naming.
- [Oracle Java SE 26 — JMX](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/JMX.html): `isMXBeanInterface`, MXBean/Standard proxies, and descriptor constants.
- [Oracle Java SE 26 — StandardMBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/StandardMBean.html): wrapper constructors, `isMXBean` flag, compliance.
- [Oracle Java SE 26 — MBeanServer](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MBeanServer.html): register/unregister, access to attributes/operations.
- [Oracle Java SE 26 — MBeanInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MBeanInfo.html): metadata of a registered MBean.
- [Oracle Java SE 26 — OpenType](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/OpenType.html): OpenType variants.
- [Oracle Java SE 26 — CompositeData](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/CompositeData.html): OpenData for complex types.
- [Oracle Java SE 17 — MXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/javax/management/MXBean.html): API present in Java 17 LTS.