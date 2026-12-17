# Operations That Trigger Class or Interface Initialization

In Java, a class may already be loaded and linked while still remaining uninitialized. Class initialization is the point at which the JVM executes the **static** field initializers and **static** blocks of the class. For an interface, the JVM executes the field initializers of the interface. These operations may establish connections, read configuration, register components, or initialize buffers, so understanding precisely when they run is critical when analyzing runtime behavior.

The core rule is: **a class or interface is only initialized upon an active use as specified by Java**. Mentioning a type name or loading the bytecode of that type does not necessarily initialize it. The primary rules are described in JLS §12.4.1; at the JVM level, they are enforced according to the type initialization mechanism in JVMS §5.5.

## 1. Distinguishing Loading, Linking, and Initialization

These three phases serve different purposes:

| Phase | What the JVM performs | Does static initialization code run? |
|---|---|---|
| Loading | Locates bytecode and creates the Class representation for the type | No |
| Linking | Verifies bytecode, prepares storage for static fields, and may resolve references | No |
| Initialization | Executes static field initializers and static blocks in source code order | Yes |

During the preparation step of linking, the JVM allocates storage for static fields and assigns default values such as 0, false, or null. Values assigned by initializer expressions in Java code are only set when the class actually initializes.

Example:

~~~java
class Cache {
    static int capacity = 128;

    static {
        System.out.println("Cache initialized");
    }
}
~~~

Loading `Cache` does not by itself print the message. The message only appears when an operation that triggers the initialization of `Cache` occurs. Once initialization begins, the JVM executes field initializers and static blocks in textual order within the class body.

The general flow can be visualized as follows:

~~~mermaid
flowchart TD
    A["Class loading"] --> B["Linking"]
    B --> C{"Active use occurred?"}
    C -- "Not yet" --> D["Class may remain uninitialized"]
    C -- "Yes" --> E["Initialize superclass and required superinterfaces"]
    E --> F["Run type initializer"]
    F --> G["Continue invocation, read, write, or object creation"]
~~~

## 2. Operations That Trigger Initialization of a Class

According to JLS §12.4.1, a class is initialized immediately before the first occurrence of one of the following operations.

### 2.1. Creating an Instance of the Class

When a program creates an instance using the **new** operator, the object's class must be initialized before the JVM allocates the object and invokes the constructor.

~~~java
class ConnectionPool {
    static {
        System.out.println("ConnectionPool initialized");
    }

    ConnectionPool() {
        System.out.println("ConnectionPool constructor");
    }
}

ConnectionPool pool = new ConnectionPool();
~~~

Output:

~~~text
ConnectionPool initialized
ConnectionPool constructor
~~~

Class initialization happens before the constructor runs. If the class is not yet initialized, the JVM also processes its superclass and superinterfaces that declare default methods according to the rules in a later section.

Creating an array whose elements are of a class type is not equivalent to creating an instance of that class:

~~~java
ConnectionPool[] pools = new ConnectionPool[10];
~~~

This line creates an array holding `ConnectionPool` references, not `ConnectionPool` objects; therefore, it does not itself trigger initialization of `ConnectionPool`.

### 2.2. Invoking a Static Method Declared in the Class

When a static method is invoked, the class or interface **that declares that method** must be initialized before the method body is executed.

~~~java
class Metrics {
    static {
        System.out.println("Metrics initialized");
    }

    static void record() {
        System.out.println("recording");
    }
}

Metrics.record();
~~~

Output:

~~~text
Metrics initialized
recording
~~~

Note that the type used at the call site is not necessarily the type that declares the method. A static method can be accessed via a subclass name if Java permits inheritance of that method, yet the operation still initializes the type that actually declares the method.

~~~java
class Base {
    static {
        System.out.println("Base initialized");
    }

    static void ping() {}
}

class Derived extends Base {
    static {
        System.out.println("Derived initialized");
    }
}

Derived.ping();
~~~

The call above uses the `ping` method declared in `Base`, so it triggers `Base`. It does not itself trigger `Derived` merely because the name `Derived` appears at the call site.

### 2.3. Assigning a Static Field Declared in the Class

Assigning a value to a static field is an active use. The class declaring the field must be initialized before the assignment is performed.

~~~java
class RuntimeConfig {
    static {
        System.out.println("RuntimeConfig initialized");
    }

    static int timeout;
}

RuntimeConfig.timeout = 5000;
~~~

Before the assignment updates `timeout`, the JVM initializes `RuntimeConfig`. This rule applies to write operations on a static field, even when the write occurs inside another method.

### 2.4. Reading or Using a Non-Constant Static Field

Reading a static field also triggers initialization of the class declaring that field, unless the field is a **constant variable** as defined by Java.

~~~java
class FeatureFlags {
    static {
        System.out.println("FeatureFlags initialized");
    }

    static boolean enabled = true;
}

boolean current = FeatureFlags.enabled;
~~~

Reading `FeatureFlags.enabled` triggers initialization of `FeatureFlags` because `enabled` is not a constant variable.

A constant variable must be a `final` variable of primitive type or `String`, initialized with a constant expression. Example:

~~~java
class Protocol {
    static {
        System.out.println("Protocol initialized");
    }

    static final int PORT = 8080;
    static final String NAME = "HTTP";
    static final Integer RETRIES = 3;
    static final String VERSION = new String("1");
}
~~~

| Field | Constant variable? | Does reading the field trigger Protocol initialization? |
|---|---:|---:|
| PORT | Yes | No |
| NAME | Yes | No |
| RETRIES | No, because the type is Integer | Yes |
| VERSION | No, because the String creation expression is not a constant expression | Yes |

The compiler typically replaces reads of a constant variable with the constant value itself in the bytecode of the consuming class. Consequently, when a program reads `Protocol.PORT`, the bytecode usually does not need to access the field at runtime and does not trigger initialization of `Protocol`.

The `final` keyword alone is not sufficient to make a field a constant variable. Both the field type and the initializer expression must satisfy the definition above.

### 2.5. Executing an Assert Statement Inside a Top-Level Class

The JLS also specifies that a top-level class is initialized when an `assert` statement lexically contained within that class is executed.

This is a special rule that is less commonly encountered than `new`, static method calls, or static field accesses. `assert` should not be used as a mechanism to control side effects or as a substitute for explicit initialization.

## 3. Operations That Trigger Interface Initialization

Interfaces also have their own initialization state. However, an interface cannot be instantiated directly, and fields declared in an interface are implicitly `public static final`. Common usages that trigger interface initialization are:

- Invoking a static method declared in the interface.
- Reading a field declared in the interface if that field is not a constant variable.
- Initializing a class that has a superinterface declaring a default method; this rule is presented in Section 3.2.

Example of interface static methods and fields:

~~~java
interface Registry {
    int SIZE = initialize();

    static int initialize() {
        System.out.println("Registry initialized");
        return 10;
    }

    static void refresh() {
        System.out.println("refresh");
    }
}

Registry.refresh();
~~~

Calling `Registry.refresh()` triggers initialization of `Registry` before running the method. The initializer expression for field `SIZE` is executed during that process.

If an interface only declares constant variables, reading those constants does not itself initialize the interface. The constant variable rule applies to interface fields just as it does to class fields.

### 3.1. Initializing an Interface Does Not Automatically Initialize Superinterfaces

This is an important distinction between class initialization and interface initialization.

When an interface is initialized directly, the JVM does not automatically initialize its superinterfaces. Example:

~~~java
final class InitLog {
    static int mark(String name) {
        System.out.println(name + " initialized");
        return 1;
    }
}

interface RootApi {
    int ROOT_VALUE = InitLog.mark("RootApi");
}

interface ChildApi extends RootApi {
    int CHILD_VALUE = InitLog.mark("ChildApi");
}
~~~

If we execute:

~~~java
System.out.println(ChildApi.CHILD_VALUE);
System.out.println(RootApi.ROOT_VALUE);
~~~

Reading `ChildApi.CHILD_VALUE` initializes only `ChildApi`; it does not automatically initialize `RootApi`. Only when the line reading `RootApi.ROOT_VALUE` runs is `RootApi` initialized.

The type declaring the field must be distinguished from the type written on the left-hand side of the expression. If a field is inherited from a parent interface, that field is still declared in the parent interface. Accessing the field through the child interface name triggers the interface that actually declares the field if the field requires initialization.

### 3.2. Initializing a Class Initializes Superinterfaces That Declare Default Methods

Before a class is initialized, the JVM initializes its superclass and any superinterfaces (direct or indirect) that declare a default method. These interfaces are processed before the JVM runs the field initializers and static blocks of the class.

~~~java
interface HasDefaultMethod {
    int READY = InitLog.mark("HasDefaultMethod");

    default void run() {
        System.out.println("run");
    }
}

interface MarkerOnly {
    int READY = InitLog.mark("MarkerOnly");
}

class Worker implements HasDefaultMethod, MarkerOnly {
    static {
        System.out.println("Worker initialized");
    }
}
~~~

When executing:

~~~java
Worker worker = new Worker();
~~~

The JVM initializes `HasDefaultMethod` before `Worker`, because `HasDefaultMethod` declares a default method. `MarkerOnly` is not initialized merely because `Worker` implements this interface, since `MarkerOnly` does not declare a default method.

Output corresponding to the messages in the example:

~~~text
HasDefaultMethod initialized
Worker initialized
~~~

This rule also considers superinterfaces at deeper ancestor levels in the interface inheritance hierarchy. The JVM does not unconditionally initialize every interface that a class implements.

Two cases to remember:

- Direct initialization of interface `I`: does not automatically initialize superinterfaces of `I`.
- Initialization of class `C`: initializes the superclass and superinterfaces of `C` that declare default methods before initializing `C`.

## 4. Operations That Do Not Automatically Trigger Initialization

Many operations require the JVM to know information about a type but are not active uses. They may cause the type to be loaded or resolved without running initialization code.

| Operation | Example | Result |
|---|---|---|
| Obtaining a class literal | `Widget.class` | Does not automatically initialize `Widget` |
| Creating an array of the type | `new Widget[10]` | Does not automatically initialize `Widget` |
| Casting or type checking | `(Widget) value`, `value instanceof Widget` | Does not automatically initialize `Widget` |
| Loading a class via class loader | `loader.loadClass("app.Widget")` | Loads the class but does not automatically initialize it |
| Calling `Class.forName` with `false` flag | `Class.forName(name, false, loader)` | Does not initialize the class |
| Reading a constant variable | `Widget.DEFAULT_SIZE` | Does not automatically initialize the class declaring the constant |

Two ways of using `Class.forName` must be clearly distinguished:

~~~java
Class.forName("app.Widget");
~~~

The single-argument overload initializes the class by default. Meanwhile:

~~~java
Class.forName("app.Widget", false, loader);
~~~

Loads the class using the specified class loader without instructing the JVM to initialize the class. The boolean parameter is an important choice when a framework wants to inspect or discover a type before deciding whether to use it.

Reflection APIs also follow active use rules when actually performing the corresponding operation. For example, invoking a static method via `Method.invoke`, reading or writing a static field via `Field.get`/`Field.set`, or creating an instance via `Constructor.newInstance` can trigger initialization of the type declaring that member. Merely retrieving metadata of a class does not mean every static initializer of the class will run.

## 5. From the Bytecode and JVM Perspective

At the bytecode level, instructions commonly associated with active use include:

| Bytecode instruction | Java operation typically generated | Type requiring initialization |
|---|---|---|
| `new` | `new C()` | Class `C` |
| `invokestatic` | `C.run()` | Class or interface declaring the resolved method |
| `getstatic` | Reading `C.value` | Class or interface declaring the resolved field |
| `putstatic` | Assigning `C.value = ...` | Class or interface declaring the resolved field |

The JVM initializes the required type before executing the corresponding instruction. When resolving a field or method reference, the actual declaring type may differ from the type written in source code. This is why `Child.value` can initialize `Parent` if field `value` is declared in `Parent`.

For constant variables, the Java compiler usually embeds the constant value directly into the bytecode of the consuming class. In that case, there is no `getstatic` instruction for a normal constant read. This is how bytecode implements the constant variable exception in the JLS.

A class literal such as `C.class` is represented by obtaining the corresponding `Class` object, not an object creation `new` instruction, and does not automatically initialize `C`.

## 6. Combined Example: Determining Which Class Is Initialized

Consider the following classes:

~~~java
class Parent {
    static {
        System.out.println("Parent initialized");
    }

    static int value = 10;
    static final int LIMIT = 5;
}

class Child extends Parent {
    static {
        System.out.println("Child initialized");
    }

    static void ping() {
        System.out.println("Child.ping");
    }
}

class Fresh {
    static {
        System.out.println("Fresh initialized");
    }
}
~~~

Running the program:

~~~java
public class TriggerDemo {
    public static void main(String[] args) {
        System.out.println("A");
        Class<?> type = Child.class;

        System.out.println("B");
        System.out.println(Child.LIMIT);

        System.out.println("C");
        System.out.println(Child.value);

        System.out.println("D");
        Child.ping();

        new Fresh();
        new Child();
    }
}
~~~

Output:

~~~text
A
B
5
C
Parent initialized
10
D
Child initialized
Child.ping
Fresh initialized
~~~

Step-by-step explanation:

1. `Child.class` obtains the class literal. The JVM may load `Child`, but does not initialize `Child`.
2. `Child.LIMIT` reads a constant variable declared in `Parent`. The compiler can inline the value `5`, so neither class is initialized by this read.
3. `Child.value` references a field declared in `Parent`. Because `value` is not a constant variable, the JVM initializes `Parent`. `Child` is still not initialized.
4. `Child.ping()` invokes a static method declared in `Child`. The JVM initializes `Child`; superclass `Parent` is already initialized so it does not run again. Then the method body executes.
5. `new Fresh()` triggers initialization of `Fresh` before creating the instance.
6. `new Child()` does not re-run the static initializer of `Child`, because this class was already initialized in step 4.

This example shows that the type name appearing in an expression does not by itself determine which class is initialized. You must determine where the member is declared and whether the operation is reading, writing, invoking, or creating an instance.

## 7. One-Time Initialization and Error Consequences

Within a class loader, the JVM initializes each runtime class or interface only once. If multiple threads concurrently touch an uninitialized class, the JVM guarantees that only one thread executes the initialization process; other threads must wait until the initialization state is determined. Therefore, static initializers are often used to set up shared state.

If initialization code fails, the JVM marks that class or interface as being in an erroneous initialization state. The first use may receive `ExceptionInInitializerError` if the cause is a non-`Error` exception; subsequent active uses may receive `NoClassDefFoundError` because the type could not be initialized successfully.

Classes with the same name but defined by two different class loaders are two distinct runtime types. Each definition has its own initialization state, so static initializers can run once per class loader.

## 8. How to Investigate When a Static Initializer Runs Unexpectedly

When a log message appears earlier than expected or an operation that looks like a metadata-only read triggers side effects, check the following in order:

1. Identify the class or interface that actually declares the accessed static field or static method. Do not just look at the type name on the left-hand side.
2. Find the first active use operation: `new`, static method call, non-constant field read, or static field write.
3. Check whether the field is truly a constant variable. `final` with type `Integer`, or a `String` created with `new`, does not satisfy the condition.
4. For interfaces, check whether the interface was initialized directly or pulled in by a class with a superinterface declaring a default method.
5. Check the class loader if the same class name appears across multiple modules, plugins, or application contexts.

JDK tools can be used to verify hypotheses:

~~~shell
# Inspect caller bytecode to find new, invokestatic, getstatic, and putstatic
javap -c -p -v app.TriggerDemo

# JDK 9 and later: log class initialization events
java -Xlog:class+init=info app.TriggerDemo
~~~

`javap` helps determine which instructions the compiler generated and whether constant variables were inlined. The `class+init` log allows observing initialization order in the HotSpot JVM. When reading logs, correlate each initialization event with the instruction or API that triggered it.

## 9. Key Takeaways

- Loading or linking a class is not equivalent to initializing the class.
- Creating an instance, invoking a static method, writing a static field, or reading a non-constant static field are the main active uses.
- Reading a constant variable does not automatically initialize the declaring type because the compiler typically inlines the constant value.
- Initializing an interface does not automatically initialize its superinterfaces.
- Initializing a class initializes its superclass and superinterfaces that declare default methods before running the class's static initializer.
- The type name used in source code is not necessarily the type that gets initialized; look for the type that actually declares the field or method.

When analyzing a runtime issue related to static initializers, identify **the first active use** and **the type that actually declares the accessed member**. These two pieces of information usually explain why a class or interface begins initializing at the observed point in time.
