# Initialization Order of Superclasses, Static Fields, and Static Blocks

## 1. Why Does Class Initialization Order Matter?

In Java, a class can declare `static` fields, `static { ... }` initializer blocks, and inherit from another class. These parts do not run arbitrarily when the JVM reads a `.class` file. The JVM performs class initialization according to deterministic rules to guarantee that static state is set up before the class is actively used.

When a subclass is initialized for the first time, the JVM processes its superclass first. Within each class, static field initializer assignments and static blocks run in the order they appear in the class body. Consequently, declaration order in source code can determine final field values and log output at application startup.

For example, with `Child extends Parent`, the general order is:

1. Prepare class data and set default values for fields.
2. Initialize superclass `Parent` if it is not yet initialized.
3. Initialize relevant superinterfaces that declare default methods according to JVM rules.
4. Run static field initializers and static blocks of `Child` in textual order.
5. Only after class initialization completes does the JVM proceed with the active operation requiring the class, such as creating an object or invoking a static method.

This rule allows superclasses to establish baseline state before subclasses use or override behavior built on top of that state.

## 2. Distinguishing Loading, Preparation, and Initialization

Class initialization is one stage in the class lifecycle. Do not confuse the JVM having loaded a class with the class's static code having executed.

| Stage | Primary work | Does static code run? |
|---|---|---|
| Loading | Finds bytecode and creates the class definition in the JVM | Not yet |
| Verification | Checks structure and validity of bytecode | Not yet |
| Preparation | Allocates storage for static fields and sets default values; handles constant values per class file rules | Regular initializer expressions do not run yet |
| Resolution | Converts symbolic references to runtime references when needed | Not the step where static blocks run |
| Initialization | Executes static initializers of the class/interface | Yes |

During the preparation stage, numeric static fields receive `0`, booleans receive `false`, and reference fields receive `null`. Assignments like `static int count = 10` and code inside `static { ... }` are executed during initialization in the specified order.

There is an exception to remember: a `static final` field that is a **constant variable** as defined by Java (primitive type or `String`, initialized with a constant expression) can be assigned via the `ConstantValue` attribute in the class file. This constant value is set during preparation. A `static final Integer` field, or a field whose initializer expression calls a method, is not a constant variable under that definition.

## 3. What Triggers Initialization?

The JVM does not necessarily initialize every class as soon as an application starts. A class is usually initialized immediately before its first active use. Typical operations that trigger initialization include:

- Creating an instance of the class with `new`.
- Invoking a static method declared in the class (`invokestatic`).
- Reading or writing a static field declared in the class (`getstatic` or `putstatic`), except when reading a constant variable per Java rules.
- Certain reflection operations or runtime APIs that require class initialization.
- Calling the single-argument form `Class.forName(name)`, because this form requests class initialization.

Operations that usually do not by themselves trigger initialization:

- Referencing a class literal such as `SomeType.class`.
- Creating an array whose elements are of a class type, e.g., `new SomeType[10]`.
- Reading a compile-time constant embedded into the bytecode of the consuming class.
- Loading a class via `Class.forName(name, false, loader)`, because the `false` argument requests no initialization.

Example:

```java
class Settings {
    static {
        System.out.println("Settings initialized");
    }

    static void printMode() {
        System.out.println("mode=production");
    }
}

public class TriggerDemo {
    public static void main(String[] args) throws Exception {
        System.out.println("before load");
        Class.forName("Settings", false, TriggerDemo.class.getClassLoader());
        System.out.println("after load");
        Settings.printMode();
    }
}
```

Provided the loader finds `Settings`, the output illustrates:

```text
before load
after load
Settings initialized
mode=production
```

Calling `Class.forName(..., false, ...)` loads the class without running static initializers. Calling `Settings.printMode()` is a static active use and triggers initialization before the method body runs.

### 3.1. Static Fields Declared in a Superclass

When accessing a static field via a subclass name while the field is actually declared in a superclass, the class initialized by the access is the class **declaring the field**. For example, `Child.PARENT_VALUE` when `PARENT_VALUE` is only declared in `Parent` triggers `Parent`; writing `Child` as the qualifier does not automatically require initializing `Child`.

This matters when reading code with inherited static fields. Identify the class declaring the field or method, not just the class name before the dot.

## 4. Superclasses Are Always Initialized Before Subclasses

When the JVM initializes a normal class, it ensures its superclass has already been initialized. If the superclass has another superclass, the process continues recursively upward. After the superclass chain, the JVM processes superinterfaces declaring default methods per specification rules, and only then runs static initialization for the current class.

Example:

```java
class Parent {
    static String PARENT_VALUE = mark("Parent: static field");

    static {
        mark("Parent: static block");
    }

    static String mark(String message) {
        System.out.println(message);
        return message;
    }
}

class Child extends Parent {
    static String CHILD_VALUE = mark("Child: static field");

    static {
        mark("Child: static block");
    }
}

public class ParentChildOrderDemo {
    public static void main(String[] args) {
        System.out.println("Before new Child");
        new Child();
        System.out.println("After new Child");
    }
}
```

Output:

```text
Before new Child
Parent: static field
Parent: static block
Child: static field
Child: static block
After new Child
```

When `new Child()` executes, the JVM must initialize `Child` before creating the instance. Since `Child` extends `Parent`, `Parent` is initialized first. The static initializer of each class runs only once per class definition in the JVM.

If `new Child()` is called a second time, static fields and static blocks do not re-run. Subsequent object creations only perform instance initialization and constructor execution.

## 5. Static Fields and Static Blocks Run in Textual Order

Within the same class, the JVM executes static field initializers and static blocks in the order they appear in the class body. They are not grouped into two separate batches like "all fields first, then all blocks."

Example:

```java
class StartupSequence {
    static int first = mark("field A");

    static {
        mark("block A");
    }

    static int second = mark("field B");

    static {
        mark("block B");
    }

    static int mark(String label) {
        System.out.println(label);
        return 1;
    }
}

public class StaticTextOrderDemo {
    public static void main(String[] args) {
        System.out.println(StartupSequence.first);
    }
}
```

Output:

```text
field A
block A
field B
block B
1
```

You can think of static initializers in a class as a sequence of operations executed from top to bottom. Reordering static fields or static blocks can change initialization behavior even when field names and types remain unchanged.

### 5.1. Example of Reading a Field Before Its Initialization Line

Java assigns default values to all fields before running initializers. Thus, if an initializer calls a method that reads a static field declared further down, the method can observe the default value.

```java
class DefaultsDuringInit {
    static int first = readSecond();
    static int second = 10;

    static int readSecond() {
        return second + 1;
    }
}

public class DefaultValueDemo {
    public static void main(String[] args) {
        System.out.println(DefaultsDuringInit.first);
        System.out.println(DefaultsDuringInit.second);
    }
}
```

Output:

```text
1
10
```

When `first` is initialized, `second` still holds its default value `0`; therefore `readSecond()` returns `1`. Afterward, `second`'s initializer assigns `10`. This example reads via a getter method to avoid compile-time forward-reference errors when directly referencing a field declared later in certain contexts.

Avoid making static initializers depend on fields that have not been set yet. If there are dependencies between fields, arrange the order clearly or consolidate logic into an explicit initialization method.

## 6. Ordering with Interfaces Having Default Methods

Interface initialization rules differ in one key respect from classes: **initializing an interface does not automatically initialize its superinterfaces**. However, when initializing a class, the JVM initializes superinterfaces in the hierarchy that declare at least one default method, in the specified order, recursively handling relevant superinterfaces.

Example:

```java
class InitLog {
    static String show(String text) {
        System.out.println(text);
        return text;
    }
}

interface RootFeature {
    String ROOT = InitLog.show("RootFeature initialized");

    default void rootAction() {}
}

interface ExtraFeature extends RootFeature {
    String EXTRA = InitLog.show("ExtraFeature initialized");

    default void extraAction() {}
}

class BaseService implements ExtraFeature {
    static String BASE = InitLog.show("BaseService initialized");
}

class SpecialService extends BaseService {
    static String SPECIAL = InitLog.show("SpecialService initialized");
}

public class InterfaceInitOrderDemo {
    public static void main(String[] args) {
        new SpecialService();
    }
}
```

When initializing `SpecialService`, its superclass `BaseService` is initialized first. During initialization of `BaseService`, relevant superinterfaces with default methods are processed in order: `RootFeature` before `ExtraFeature`, and then `BaseService`'s static initializer. Next, the JVM runs `SpecialService`'s initializer.

Illustrative output:

```text
RootFeature initialized
ExtraFeature initialized
BaseService initialized
SpecialService initialized
```

If an interface declares no default methods, initializing a class that implements that interface does not automatically initialize the interface merely because the `implements` relationship exists. The interface is still initialized when it itself is actively used under initialization rules.

## 7. Constant Variables and static final Fields

Not every `static final` field is a compile-time constant. Java only considers a field a **constant variable** when it is of primitive type or `String`, declared `final`, and initialized with a constant expression.

```java
class AppConfig {
    static {
        System.out.println("AppConfig initialized");
    }

    static final int MAX_RETRIES = 3;
    static final String MODE = "production";
    static final Integer TIMEOUT_SECONDS = 30;
    static final int DYNAMIC_LIMIT = Integer.parseInt("30");
}

public class ConstantDemo {
    public static void main(String[] args) {
        System.out.println(AppConfig.MAX_RETRIES);
        System.out.println(AppConfig.MODE);
        System.out.println(AppConfig.TIMEOUT_SECONDS);
    }
}
```

`MAX_RETRIES` and `MODE` are constant variables. The compiler can embed their values into the bytecode of the consuming class; reading them does not require initializing `AppConfig`. `TIMEOUT_SECONDS` has the wrapper type `Integer`, and `DYNAMIC_LIMIT` calls a method in its initializer expression, so neither is a constant variable. Reading `TIMEOUT_SECONDS` triggers initialization of `AppConfig` before the value is accessed.

Observable output:

```text
3
production
AppConfig initialized
30
```

This also explains certain issues when upgrading libraries: if a constant field was embedded into the application's bytecode, changing the constant's value in the library does not necessarily take effect for previously compiled applications. Consumers must be recompiled to pick up the new constant value.

## 8. Initialization Happens Once and Is Synchronized

The JVM ensures that initialization of a class/interface definition happens once. When multiple threads first use a class concurrently:

1. One thread acquires the right to perform the initialization process.
2. That thread executes initializers in the proper order.
3. Other threads needing to use the class wait until initialization completes.
4. Once initialization succeeds, subsequent threads use the established state.

Initialization synchronization is managed by the JVM. Developers do not need to wrap static initializers in `synchronized` themselves. This mechanism also provides safe publication guarantees for static state established during successful initialization.

If the same thread currently initializing a class requests initialization of that very class again (directly or indirectly), the JVM recognizes the ongoing process and does not re-run the initializer. However, fields not yet assigned may still hold default values. This is one reason circular dependencies between static initializers produce confusing results.

## 9. Circular Dependencies Between Classes

Example:

```java
class Alpha {
    static int VALUE = Beta.VALUE + 1;
}

class Beta {
    static int VALUE = Alpha.VALUE + 1;
}

public class CircularInitDemo {
    public static void main(String[] args) {
        System.out.println(Alpha.VALUE);
        System.out.println(Beta.VALUE);
    }
}
```

If `Alpha` initializes first, `Alpha.VALUE` starts at `0`. When `Alpha`'s initializer reads `Beta.VALUE`, the JVM begins initializing `Beta`. Meanwhile, `Beta` reads `Alpha.VALUE`; because the same thread is already in the middle of initializing `Alpha`, the JVM does not re-run `Alpha`, and the current value remains `0`. `Beta.VALUE` becomes `1`, and then `Alpha.VALUE` becomes `2`.

Illustrative output:

```text
2
1
```

If the program starts with `Beta.VALUE`, the result can differ because the initial initialization order differs. Avoid designing static initializers of two classes to call each other or read unready static state. You can move dependency setup into a factory or explicit bootstrap step to control order.

## 10. When a Static Initializer Fails

If code inside a static field initializer or static block throws an exception, initialization fails. The JVM marks that class definition as erroneous; it does not retry running the initializer like a fresh startup.

Example:

```java
class BrokenConfig {
    static {
        if (System.getProperty("app.mode") == null) {
            throw new IllegalStateException("app.mode is required");
        }
    }

    static void touch() {
        // Empty method to trigger initialization when invoked.
    }
}

public class InitFailureDemo {
    public static void main(String[] args) {
        try {
            System.out.println(BrokenConfig.class.getName());
            BrokenConfig.touch();
        } catch (Throwable error) {
            error.printStackTrace();
        }
    }
}
```

The snippet illustrates an error occurring when the class is actively used; merely obtaining the class literal `BrokenConfig.class` does not force class initialization. If the initializer throws a non-`Error` exception, the JVM typically wraps it in `ExceptionInInitializerError`. Subsequent active uses may receive `NoClassDefFoundError` because the class has been marked uninitializable.

When investigating, look for **the first error** and the root cause in the stack trace. A `NoClassDefFoundError: Could not initialize class ...` appearing in later uses may merely be the consequence of an earlier failed initialization.

## 11. Observing Initialization Order in Bytecode

The Java compiler typically groups regular static field assignments and static blocks of a class into a class initialization method specially named `<clinit>` in bytecode.

For the `StartupSequence` example, you can compile and inspect the bytecode:

```bash
javac -d out StaticTextOrderDemo.java
javap -c -p -classpath out StartupSequence
```

In the output, look for the section:

```text
static {};
  Code:
     ...
```

`javap`'s display name may be `static {}`; inside the class file, the class initialization method is named `<clinit>` with descriptor `()V`. The instructions inside reflect the order of initializers generated by the compiler.

You can use `javap -v` to additionally inspect the `ConstantValue` attribute of constant variables:

```bash
javap -v -classpath out AppConfig
```

If a field has a constant value recorded by the compiler in the `ConstantValue` attribute, that serves as an indicator distinguishing it from assignments executed inside `<clinit>`. Exact bytecode layout depends on the compiler, but observable behavior must conform to the Java specification.

## 12. Workflow for Reading a Class Initialization Scenario

When explaining why a log line or static value appears before or after another, check in sequence:

1. Identify which operation triggers initialization: `new`, static method call, static field read/write, or reflection API.
2. Identify the class actually being initialized and its defining class loader.
3. Walk down the superclass chain from top to bottom to see which ancestor classes are not yet initialized.
4. Check superinterfaces declaring default methods and declaration order in `implements`/`extends`.
5. Within each class, read field initializers and static blocks from top to bottom.
6. Distinguish constant variables set during preparation from regular static assignments.
7. Look for circular dependencies or methods invoked indirectly inside initializers.
8. If an error occurs, find the first exception in `<clinit>` and check the erroneous state on subsequent uses.

## 13. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| The JVM runs all static fields first, then all static blocks | Field initializers and static blocks run interleaved in order of appearance in the class |
| Initializing a subclass runs the subclass's static code first | Superclasses are initialized before subclasses |
| Loading a class is synonymous with running static initializers | Loading and initialization are two distinct stages |
| Every `static final` field is a compile-time constant | Only constant variables of primitive type or `String` with a constant expression meet the definition |
| Implementing an interface always initializes that interface | Class initialization only pulls in superinterfaces with default methods per specification rules |
| Reading `Child.PARENT_FIELD` always initializes `Child` | If the field is declared in `Parent`, the class declaring the field is initialized by that access |
| A static initializer can re-run if the previous attempt failed | A class with failed initialization is marked erroneous; later uses may receive `NoClassDefFoundError` |
| Creating `SomeType.class` always runs static blocks | A class literal does not itself trigger initialization |

## 14. Self-Check Questions

1. Distinguish preparation from initialization. In which step are default values of static fields set?
2. When calling `new Child()`, why does `Parent`'s static initializer run first?
3. Within a class, how is the order of field initializers and static blocks determined?
4. Why can reading a `static final int` field with a constant expression avoid initializing its declaring class?
5. How does `Class.forName(name, false, loader)` differ from `Class.forName(name)`?
6. When a class implements interfaces with default methods, which interfaces can be initialized before the class's static initializer?
7. Why can a static initializer read the value `0` from a field declared lower down?
8. How does the JVM handle multiple threads concurrently requesting initialization of the same class?
9. What outcomes can circular dependencies between two static initializers produce?
10. Why can `NoClassDefFoundError` appear after an `ExceptionInInitializerError`?

## 15. Key Takeaways

The JVM sets default values for static fields during preparation, and then initialization runs when the class is actively used. When initializing a class, the JVM initializes its superclass first, processes superinterfaces with default methods per specification rules, and then executes the class's field initializers and static blocks in textual order. Constant variables may be set early during preparation and embedded into consumer bytecode. Understanding this exact order helps explain startup logs, unexpected static values, circular dependencies, and errors inside `<clinit>`.
