# Distinguishing Class Literals, Constant Reads, and Regular Static Field Access

Not every mention of a class in Java causes the JVM to run that class's static initializer. The expression `SomeType.class`, reading a compile-time constant such as `SomeType.MAX_SIZE`, reading a regular static field, and invoking a static method can look quite similar in source code while having different initialization behaviors.

This difference matters when designing libraries, plugins, registries, configuration, and application startup systems. A class literal can be used to register a type without yet executing that type's static code. A constant variable can be embedded directly into the caller by the compiler. Meanwhile, reading a non-constant static field or invoking a static method triggers initialization of the class declaring the member according to JVM rules.

This lesson focuses on three main scenarios: **class literals**, **reading constant variables**, and **accessing regular static members**; then extends to class loading, reflection, and initialization order to help determine precisely when initialization code executes.

## 1. Loading, Linking, and Initialization Are Separate Steps

When the JVM encounters a type that has not yet been used, it may need to load the class file, link the type, and eventually initialize it. These three concepts are not synonymous:

- **Loading:** locates bytecode and creates the runtime representation of the class or interface.
- **Linking:** verifies bytecode, prepares data structures, and resolves symbolic references.
- **Initialization:** executes static initializer expressions and the static initializer of the class in the special `<clinit>` method.

~~~mermaid
flowchart TD
    A["Request to use a type"] --> B["Loading"]
    B --> C["Linking"]
    C --> D["Verification"]
    D --> E["Preparation"]
    E --> F["Resolution"]
    F --> G{"Initialization required?"}
    G -- "No" --> H["Type loaded/linked, <clinit> not yet run"]
    G -- "Yes" --> I["Initialization"]
    I --> J["Run static field initializers and static blocks"]
    J --> K["Continue Java operation"]
~~~

A class may be loaded without being initialized. This is the common state when using class literals or calling class-loading APIs that do not request initialization.

Do not infer that "the JVM knows about the class" means "the class's static block has run." If you need to know for sure, observe the effects of the static initializer or enable class initialization logging.

## 2. Class Literal: SomeType.class

A class literal is an expression that obtains the `Class` object representing a type:

~~~java
Class<?> type = PaymentService.class;
~~~

The expression `PaymentService.class` allows a program to retrieve metadata representing the `PaymentService` type. It may cause the JVM to load or resolve the type in order to supply the `Class` object, but **does not by itself initialize PaymentService** and does not run the class's static initializer.

Example:

~~~java
class PaymentService {
    static {
        System.out.println("[init] PaymentService");
    }
}

public class ClassLiteralDemo {
    public static void main(String[] args) {
        System.out.println("before");
        Class<?> type = PaymentService.class;
        System.out.println(type.getName());
        System.out.println("after");
    }
}
~~~

Expected output:

~~~text
before
PaymentService
after
~~~

The line `[init] PaymentService` does not appear. The class was referenced via a class literal, yet the static initializer has not run.

### 2.1. A Class Literal Is Not Equivalent to Creating an Object

`PaymentService.class` is not equivalent to:

~~~java
new PaymentService()
~~~

`new` is an active use and triggers initialization of the class before creating the instance. A class literal only retrieves the `Class` metadata object; it does not create an instance of `PaymentService`.

### 2.2. Class Literals for Arrays and Primitive Types

Class literals also apply to arrays and primitive types:

~~~java
Class<?> stringType = String.class;
Class<?> arrayType = String[].class;
Class<?> intType = int.class;
Class<?> voidType = void.class;
~~~

A few points to remember:

- `String[].class` represents the `String` array type.
- A class literal of an array type does not trigger initialization of the element type.
- `int.class`, `boolean.class`, `void.class` return `Class` objects representing primitive types or `void`.
- `T.class` is invalid if `T` is a type parameter; a type variable has no direct class literal.

Class literals are very useful in registries, dependency injection, serialization, reflection, and APIs accepting types. You can register `PaymentService.class` without yet running `PaymentService`'s static initialization logic.

## 3. Reading Constant Variables: Is a static final Field Always a Constant?

Not every `static final` field is a compile-time constant. According to the Java language, a **constant variable** is a `final` variable of primitive type or `String` that is initialized with a constant expression.

Examples of constant variables:

~~~java
class Limits {
    static final int MAX_RETRIES = 3;
    static final long TIMEOUT_MS = 5_000L;
    static final String REGION = "ap" + "-southeast";
}
~~~

The fields above are constant variables because:

- They have the `final` modifier.
- Their type is primitive or `String`.
- Their initializer value is a constant expression computable at compile time.

The following examples are **not** constant variables:

~~~java
class RuntimeSettings {
    static final Integer RETRIES = 3;             // Integer is not primitive/String
    static final int PORT = readPort();           // method call
    static final String NAME = new String("api"); // object creation
    static int DEFAULT_SIZE = 128;                 // missing final

    static int readPort() {
        return 8080;
    }
}
~~~

Seeing `final` in a field declaration is not enough to conclude it is a constant variable. The type and initializer expression must also meet the criteria.

### 3.1. Reading a Constant Variable Does Not Trigger Initialization

When other code reads a constant variable, the Java compiler typically replaces the field reference with the constant value itself. The caller does not need to read the static field at runtime.

~~~java
class Protocol {
    static {
        System.out.println("[init] Protocol");
    }

    public static final int VERSION = 7;
    public static final String NAME = "JVM" + "-Runtime";
}

public class ConstantReadDemo {
    public static void main(String[] args) {
        System.out.println(Protocol.VERSION);
        System.out.println(Protocol.NAME);
    }
}
~~~

Output:

~~~text
7
JVM-Runtime
~~~

The static initializer of `Protocol` does not run. The caller uses the values known at compile time instead of performing a regular static field read.

In the class file, the value of a constant variable may be recorded in the `ConstantValue` attribute. The compiler may also emit bytecode that loads the value directly, such as `bipush`, `sipush`, or `ldc`, rather than a `getstatic` instruction referencing the field.

### 3.2. String Constants Can Also Be Constant Variables

A string concatenation expression consisting only of compile-time constants can still be a constant expression:

~~~java
static final String SERVICE = "order" + "-" + "api";
~~~

Conversely, expressions requiring a method call or object creation are not constant expressions:

~~~java
static final String SERVICE = System.getProperty("service.name");
static final String LABEL = new String("order-api");
~~~

Even though the end result might appear to be a fixed string, these two expressions are evaluated at runtime and are not constant variables.

### 3.3. Reading a Non-Constant static final Field Triggers Initialization

Example:

~~~java
class FeatureFlags {
    static {
        System.out.println("[init] FeatureFlags");
    }

    static final Integer ENABLED = 1;
    static final int LIMIT = loadLimit();

    private static int loadLimit() {
        System.out.println("[init] loadLimit");
        return 20;
    }
}

public class NonConstantReadDemo {
    public static void main(String[] args) {
        System.out.println(FeatureFlags.ENABLED);
    }
}
~~~

Output:

~~~text
[init] FeatureFlags
[init] loadLimit
1
~~~

`ENABLED` is `static final`, but its `Integer` type is a reference type, so it is not a constant variable. Reading this field triggers initialization of `FeatureFlags`. During that process, the static block and other initializers of the class are executed in textual order.

## 4. Accessing Regular Static Fields

Reading or writing a non-constant static field is an active use. Before performing the operation, the JVM ensures that the class or interface actually declaring the field has been initialized.

Example:

~~~java
class DatabaseConfig {
    static {
        System.out.println("[init] DatabaseConfig");
    }

    static int poolSize = 10;
}

public class StaticFieldDemo {
    public static void main(String[] args) {
        System.out.println(DatabaseConfig.poolSize);
        DatabaseConfig.poolSize = 20;
    }
}
~~~

The first read `DatabaseConfig.poolSize` triggers initialization. The subsequent write does not re-run the static initializer because a class is initialized only once per class identity in the JVM.

### 4.1. Both Reading and Writing a Field Can Trigger Initialization

Both operations are active uses if the field is not a constant variable:

~~~java
int size = DatabaseConfig.poolSize; // getstatic
DatabaseConfig.poolSize = 30;       // putstatic
~~~

In bytecode, these operations typically correspond to `getstatic` and `putstatic`. When executing either instruction, the JVM checks the initialization state of the class declaring the field.

### 4.2. Accessing a Field via a Subclass Name

A static field can be accessed using a subclass name if the field is inherited:

~~~java
class ParentConfig {
    static {
        System.out.println("[init] ParentConfig");
    }

    static int VALUE = 10;
}

class ChildConfig extends ParentConfig {
    static {
        System.out.println("[init] ChildConfig");
    }
}

public class InheritedStaticFieldDemo {
    public static void main(String[] args) {
        System.out.println(ChildConfig.VALUE);
    }
}
~~~

Output:

~~~text
[init] ParentConfig
10
~~~

`VALUE` is declared in `ParentConfig`. Writing `ChildConfig.VALUE` does not cause `ChildConfig` to be initialized; the JVM initializes the class that actually declares the field, `ParentConfig`.

This is a common source of confusion: the class name before the dot in source code is not necessarily the class that gets initialized. Determine where the field is declared.

## 5. Invoking a Static Method Also Triggers Initialization

When a static method is invoked for the first time, the JVM initializes the class declaring the method before executing the call.

~~~java
class Metrics {
    static {
        System.out.println("[init] Metrics");
    }

    static void report() {
        System.out.println("[call] report");
    }
}

public class StaticMethodDemo {
    public static void main(String[] args) {
        Metrics.report();
    }
}
~~~

Output:

~~~text
[init] Metrics
[call] report
~~~

If a static method is inherited and called via a subclass name, the class that actually declares the method is the one initialized under active use rules. As with fields, identify the declaration owner rather than only looking at the qualifier in source code.

## 6. Common Active Uses

Under Java's initialization rules, a class is typically initialized immediately before the first occurrence of one of the following active uses:

1. Creating an instance of the class with `new`.
2. Invoking a static method declared in the class.
3. Assigning a static field declared in the class.
4. Reading a static field declared in the class if that field is not a constant variable.
For interfaces, pay attention to the specific rules regarding initialization of interfaces and superinterfaces.

In addition to active uses in Java code, certain APIs also instruct the JVM to initialize a class. For example, `Class.forName(name)` initializes the class by default; the overload with a boolean parameter allows loading without initializing.

The following activities are not in themselves active uses:

- Using `SomeType.class`.
- Reading a constant variable.
- Calling `ClassLoader.loadClass(name)` to load the class.
- Calling `Class.forName(name, false, loader)`.
- Retrieving certain reflection metadata such as field or method lists without reading or invoking static members.

Specific reflection APIs can trigger initialization when actually accessing a static field, invoking a static method, or creating an instance. Therefore, distinguish retrieving metadata from performing operations on members.

## 7. Class.forName and ClassLoader.loadClass

Two APIs frequently confused when investigating class initialization:

### Class.forName(String)

~~~java
Class<?> type = Class.forName("com.example.Plugin");
~~~

The single-argument overload corresponds to requesting both loading and initializing the class. If the static initializer has side effects, they may run during this call.

### Class.forName(String, boolean, ClassLoader)

~~~java
Class<?> type = Class.forName(
    "com.example.Plugin",
    false,
    pluginClassLoader
);
~~~

Passing `initialize=false` requests loading the class without initializing it. This is a useful option when a framework wants to inspect types, annotations, or metadata before deciding whether to actually instantiate them.

If `true` is passed, the JVM initializes the class:

~~~java
Class<?> type = Class.forName(
    "com.example.Plugin",
    true,
    pluginClassLoader
);
~~~

### ClassLoader.loadClass

~~~java
Class<?> type = pluginClassLoader.loadClass("com.example.Plugin");
~~~

`ClassLoader.loadClass(String)` normally loads a class without initializing it. A class loader may resolve the class according to internal parameters, but resolution/linking is not the same as initialization.

### Comparison Table

| Operation | May load/resolve? | Automatically triggers initialization? |
|---|---|---|
| `Plugin.class` | Yes, if needed to obtain the Class object | No |
| `Class.forName("Plugin")` | Yes | Yes |
| `Class.forName("Plugin", false, loader)` | Yes | No |
| `Class.forName("Plugin", true, loader)` | Yes | Yes |
| `loader.loadClass("Plugin")` | Yes | No |
| `new Plugin()` | Yes | Yes |
| `Plugin.staticMethod()` | Yes | Yes |
| Reading a static non-constant field | Yes | Yes |
| Reading a constant variable | Usually no runtime field access needed | No |

Class names in the examples represent fully qualified binary names, such as `com.example.Plugin`.

## 8. Reflection: Retrieving Metadata vs. Actually Accessing Members

Reflection lets a program inspect class structure at runtime. However, not every reflection operation initializes a class.

Example of retrieving metadata:

~~~java
Class<?> type = Class.forName(
    "com.example.Report",
    false,
    Thread.currentThread().getContextClassLoader()
);

var fields = type.getDeclaredFields();
var methods = type.getDeclaredMethods();
~~~

Retrieving the list of fields or methods is not automatically equivalent to calling a static method or reading a static field. It primarily retrieves metadata.

Conversely, accessing a static field's value via reflection initializes the declaring class if it has not yet been initialized:

~~~java
var field = type.getDeclaredField("DEFAULT_LIMIT");
field.setAccessible(true);
Object value = field.get(null); // static field: may trigger initialization
~~~

`Field.get(null)` uses `null` as the receiver because the field is static. This is an actual read of the field's value, unlike merely obtaining the `Field` object.

Invoking a static method via reflection can also trigger initialization:

~~~java
var method = type.getDeclaredMethod("start");
method.invoke(null);
~~~

Creating an instance via `Constructor.newInstance()` also requires the class to be initialized before the constructor executes.

## 9. Special Cases with Interfaces

Interfaces can declare fields and static methods. An interface does not allow writing a static initializer block like a class, yet field initializer expressions can be placed by the compiler into the `<clinit>` method. Fields declared in an interface are implicitly `public static final`, though not every field is a constant variable.

Example:

~~~java
interface RuntimeOptions {
    int FIXED_LIMIT = 5; // constant variable
    Integer DYNAMIC_LIMIT = loadLimit(); // not a constant variable

    static Integer loadLimit() {
        System.out.println("[init] RuntimeOptions");
        return 50;
    }
}
~~~

Reading `RuntimeOptions.FIXED_LIMIT` does not initialize the interface because it is a constant variable. Reading `RuntimeOptions.DYNAMIC_LIMIT` will initialize the interface.

An important distinction:

- Initializing a class can trigger initialization of its superclass and superinterfaces that declare default methods according to JVM rules.
- Initializing an interface does not automatically initialize its superinterfaces.

An interface containing only abstract methods and constants does not necessarily get initialized merely because a class implementing that interface is initialized. This rule avoids cascading initialization of interfaces solely due to an `implements` relationship.

## 10. Initialization Order of Class and Superclass

When a class is initialized, the JVM ensures its superclass has been initialized first. Superinterfaces with default methods are also processed in the specified order.

Example:

~~~java
class Base {
    static {
        System.out.println("[init] Base");
    }
}

class Derived extends Base {
    static {
        System.out.println("[init] Derived");
    }
}

public class OrderDemo {
    public static void main(String[] args) {
        new Derived();
    }
}
~~~

Output:

~~~text
[init] Base
[init] Derived
~~~

When creating an instance of `Derived`, the JVM initializes `Base` first and then initializes `Derived`. The constructors of the classes execute after the required initialization completes.

## 11. Constant Variables and Binary Compatibility

Because the compiler can embed the value of a constant variable into caller classes, changing a constant value in a library does not automatically update previously compiled callers.

Suppose library version 1 has:

~~~java
public class ApiVersion {
    public static final int LEVEL = 1;
}
~~~

Caller:

~~~java
public class Client {
    public static void main(String[] args) {
        System.out.println(ApiVersion.LEVEL);
    }
}
~~~

Later the library is replaced with version 2:

~~~java
public class ApiVersion {
    public static final int LEVEL = 2;
}
~~~

If only the library JAR is replaced without recompiling `Client`, the old `Client` may still print `1` because the value was embedded into its bytecode by the compiler. Recompiling `Client` embeds the new value `2`.

This is why public constants in an API need careful design. If a value needs to change based on configuration or be read dynamically, a static method can be used:

~~~java
public class ApiVersion {
    public static int level() {
        return Configuration.currentLevel();
    }
}
~~~

A method call is not inlined like a constant variable under language rules, even though the JIT may still optimize it based on runtime behavior.

## 12. Observing Differences Using javap

Let us create an example:

~~~java
class RuntimeInfo {
    static {
        System.out.println("[init] RuntimeInfo");
    }

    static final int BUILD = 42;
    static final String LABEL = "runtime" + "-demo";
    static final Integer RETRIES = 3;
    static int timeout = 500;

    static int defaultTimeout() {
        return timeout;
    }
}

public class AccessKinds {
    public static void main(String[] args) {
        System.out.println(RuntimeInfo.class.getName());
        System.out.println(RuntimeInfo.BUILD);
        System.out.println(RuntimeInfo.LABEL);
        System.out.println(RuntimeInfo.RETRIES);
        System.out.println(RuntimeInfo.timeout);
        System.out.println(RuntimeInfo.defaultTimeout());
    }
}
~~~

Compile:

~~~bash
javac -g AccessKinds.java
~~~

Inspect the caller's bytecode:

~~~bash
javap -c -v -p AccessKinds
~~~

Notable operations:

| Source code | Typical caller bytecode | Initialization of RuntimeInfo? |
|---|---|---|
| `RuntimeInfo.class` | Loads class literal using an instruction related to `ldc` | No |
| `RuntimeInfo.BUILD` | Directly loads 42, e.g., `bipush` | No |
| `RuntimeInfo.LABEL` | Directly loads String constant via `ldc` | No |
| `RuntimeInfo.RETRIES` | `getstatic` | Yes |
| `RuntimeInfo.timeout` | `getstatic` | Yes |
| `RuntimeInfo.defaultTimeout()` | `invokestatic` | Yes |

The exact instructions may vary depending on the compiler, JDK version, and how expressions are optimized. What to look for is whether the caller references the field/method at runtime or the compiler replaced the expression with a constant value.

To inspect constant value information and the class's initializer:

~~~bash
javap -v -p RuntimeInfo
~~~

In the output, you can see:

- The `ConstantValue` attribute on constant variables.
- The `<clinit>` method containing static blocks and non-constant initializer expressions.
- The descriptors and bytecode of static methods.

## 13. Observing Initialization Timing Using Unified Logging

On HotSpot, class loading and initialization logging can be enabled:

~~~bash
java -Xlog:class+load=info,class+init=info AccessKinds
~~~

`class+load` shows from which source a class was loaded. `class+init` records initialization activity. When compared against program output, you can verify that class literals or constant reads do not cause initialization, whereas regular static field accesses appear at the expected point.

If the log volume is too high, filter by class name or use an appropriate log level. Supported tags and verbosity levels depend on the JVM; you can view the list using:

~~~bash
java -Xlog:help
~~~

For a running process, `jcmd` can be used to obtain runtime information:

~~~bash
jcmd -l
jcmd <pid> VM.classloader_stats
~~~

These commands help identify class loaders and class counts, though they are not a general API to query the initialized state of every class. To verify behavior, class initialization logs or an example with a static side effect are usually clearer.

## 14. Initialization Runs Only Once and Is Synchronized

For a given class identity in the JVM, initialization is performed only once. The JVM coordinates threads to ensure that no two threads concurrently execute the static initializer of the same class.

If multiple threads hit an active use at the same time:

- One thread performs the initialization.
- Other threads wait until initialization completes.
- Upon success, the threads proceed to use the initialized class.

Initialization can be reentrant on the same thread. If a static initializer directly or indirectly references the class currently being initialized, the JVM applies reentrant initialization rules instead of running the initializer a second time.

### Failed Initialization

If a static initializer throws an exception:

- If the original error is not an `Error` object, the JVM typically wraps it in `ExceptionInInitializerError`.
- If the original error is an `Error`, that error can be propagated directly.
- The class is marked as erroneous; subsequent active uses may receive `NoClassDefFoundError`.

Example:

~~~java
class BrokenConfig {
    static {
        if (System.getProperty("config.path") == null) {
            throw new IllegalStateException("Missing config.path");
        }
    }
}
~~~

If the first access to a static member causes initialization to fail, subsequent accesses do not re-run the static block as if starting fresh. You must find the root cause in the first initialization attempt.

## 15. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| `SomeType.class` initializes the class | A class literal retrieves the Class object; it does not itself run static initializers. |
| Every `static final` field is a constant | Only final primitive/String fields initialized with a constant expression are constant variables. |
| Reading constants always uses `getstatic` | The compiler typically embeds the constant value into the caller. |
| Reading a static field via a subclass initializes the subclass | The JVM initializes the class that actually declares the field. |
| `ClassLoader.loadClass` always initializes | Loading a class and initializing it are two distinct steps; `loadClass` normally does not initialize. |
| `Class.forName(name)` is identical to `loadClass` | The single-argument overload initializes the class; the overload with a boolean flag lets you choose. |
| Retrieving reflection metadata always runs static blocks | Retrieving metadata differs from reading static fields, invoking static methods, or creating instances. |
| Interfaces always initialize along with the implementing class | Class initialization only pulls in superinterfaces with default methods per JVM rules; interface init does not auto-init superinterfaces. |

## Key Takeaways

`SomeType.class` retrieves a type's metadata object without running static initializers. Reading a constant variable—a final primitive or `String` initialized by a constant expression—is usually embedded directly into the caller by the compiler and thus does not trigger initialization of the declaring class. Reading or writing a regular static field, invoking a static method, or creating an instance is an active use and triggers initialization of the class declaring that member under Java rules.

When investigating why a static block ran early or has not run yet, identify the actual expression, check whether the field is a constant variable, determine which class actually declares the member, and then inspect the bytecode with `javap -c -v` and `class+init` logs. Clearly distinguishing loading, linking, and initialization helps avoid false assumptions about when side effects occur.
