# Accessibility Conditions for Classes to Be Initialized in Java

When Java runs an application with many classes or a framework that **generates code at runtime**, the program sometimes needs to proactively ensure a class has been initialized **before** using it. Java 15 added the method **`MethodHandles.Lookup.ensureInitialized(Class<T>)`** for this purpose. This API still applies in modern Java.

The central requirement is: **the class to be initialized must be *accessible* to the `MethodHandles.Lookup` object making the call.** Holding a `Class<?>` reference does not mean every lookup is permitted to initialize that class. A lookup with only public access cannot arbitrarily initialize a `private` class, a package-private class, or a class in a module not exported to it.

This lesson belongs to **Initialization and Code Generation**, focusing on class access checks, the `ensureInitialized` method, JVM/JPMS conditions, exceptions, and safe practices when a framework needs to proactively initialize dynamically created or loaded classes.

## 1. Distinguishing Load, Link, and Initialize

Before considering access rights, distinguish the three JVM phases:

1. **Loading:** locates the class definition and creates the `Class<?>` representation structure in the JVM.
2. **Linking:** verifies, prepares required structures, and resolves symbolic references according to JVM rules.
3. **Initialization:** executes the class/interface initialization method, denoted **`<clinit>`** at the bytecode level; this step includes static initializers and static field initializations that need to execute.

Example:

```java
class Configuration {
    static final String VERSION = "1"; // Compile-time constant: note inlining.
    static int loadedCount;

    static {
        loadedCount++;
        System.out.println("Configuration initialized");
    }
}
```

Obtaining `Configuration.class` can create or return a `Class<?>` **without running** the static initializer. By contrast, accessing `Configuration.loadedCount` normally triggers initialization if the class is not yet initialized.

**Do not treat class loading and class initialization as the same thing.** A framework may already hold a class token or bytecode that has been loaded/linked, yet static initialization has not run. The `ensureInitialized` method provides an explicit way to request that a class be initialized per JVM rules, instead of reading a static field merely to trigger a side effect.

## 2. Core Java 15 API: `Lookup.ensureInitialized`

General signature:

```java
public <T> Class<T> ensureInitialized(Class<T> targetClass)
        throws IllegalAccessException;
```

This is **the API method signature**, not standalone runnable code. How to call it:

```java
import java.lang.invoke.MethodHandles;

MethodHandles.Lookup lookup = MethodHandles.lookup();
Class<?> initializedClass = lookup.ensureInitialized(SomeClass.class);
```

This example call is only valid if `SomeClass` is in scope and the lookup has access rights. Key behaviors:

- **If the class is not yet initialized:** the JVM performs the initialization procedure per **JVMS §5.5**.
- **If the class is already initialized:** the method does not run `<clinit>` again.
- **Return value:** the target `Class<T>` object itself, **not** a new instance of the class.
- **Access rights:** `targetClass` must be accessible to the lookup, equivalent to the class access check performed by `lookup.accessClass(targetClass)`.
- **Initialization synchronization:** the JVM coordinates initialization across threads; a normal thread calling while another thread is initializing follows the JVMS waiting rules. If **the current thread itself** is initializing that class, the method can return before that initialization completes because it is a recursive call on the same thread.

`ensureInitialized` was added in **Java 15** and requires no internal JDK APIs. In modern Java 17+ programs, it can be called directly.

**Emphasis:** `ensureInitialized` does not construct an object via a constructor, does not look up a class by string name, and does not grant the lookup new privileges. It only actively ensures initialization of an **already identified class** after checking access conditions.

## 3. What Does Accessible Mean in This Context?

A `MethodHandles.Lookup` carries a **lookup class** along with **lookup modes**. An object created by `MethodHandles.lookup()` holds privileges according to the class that **actually invoked** that method; when passed to other code, it retains the access context recorded in the lookup.

When checking accessibility of a target class, the JVM examines:

- The **lookup class** and the relationship between the lookup class and the target class.
- **Lookup modes**, such as `PUBLIC`, `PACKAGE`, `PRIVATE`, `MODULE`, or `UNCONDITIONAL`.
- **Package/runtime package, nest, module, and class loader scope**, wherever they affect access rules.
- **Java Platform Module System (JPMS):** `reads` and `exports` relationships between modules for public classes in another module.
- **Previous lookup class**, if the lookup resulted from certain lookup transfers across module boundaries; this can impose additional restrictions.

Practical cases:

| Target class | What does the lookup need? | Notes |
| --- | --- | --- |
| The lookup class itself or a class in the same nest | Lookup with appropriate `PRIVATE` access, or another valid access path | Private nested classes are typically accessed via nestmate relationships |
| Package-private class in the same runtime package | Appropriate `PACKAGE` access | Holding a class token does not mean `publicLookup` is permitted |
| Public class in the same module | Valid access, such as `MODULE`, or appropriate public/export conditions | Exact rules also depend on lookup modes |
| Public class in another module | Lookup needs appropriate public access, module-read relation, and the package exported to the accessing module | `public` on the class alone is insufficient if the package is not exported |
| Class in an unconditionally exported package | `MethodHandles.publicLookup()` can access if target is an appropriate public type | Public lookup has mode `UNCONDITIONAL`, not full-privilege lookup |
| Private nested class accessed by external code using only public lookup | Typically **rejected** | `IllegalAccessException`, even if the caller obtained `Class<?>` elsewhere |

This list shows how to read **typical cases**; exact conditions are specified by `Lookup.accessClass(...)` in the Javadoc. In particular, do not overgeneralize that `privateLookupIn(...)` is always required. To **proactively initialize an accessible public class**, the lookup only needs appropriate class access; it **does not need** permission to read private fields or invoke private methods of that class.

## 4. `accessClass` Checks Permission Without Running the Initializer

`MethodHandles.Lookup.accessClass(Class<?>)` determines whether a class is accessible to the lookup and returns the class token if valid:

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();
Class<?> checked = lookup.accessClass(Target.class);
```

This is an **illustrative snippet**, assuming `Target` and appropriate imports exist. Differences from `ensureInitialized`:

| API / operation | Checks class access | Proactively requests `<clinit>` if not yet run |
| --- | --- | --- |
| `Target.class` | Compile/link per expression context | **No** |
| `lookup.accessClass(Target.class)` | **Yes** | **No** |
| `lookup.ensureInitialized(Target.class)` | **Yes** | **Yes** |
| `new Target()` | Per language/JVM rules | **Yes**, before the instance constructor completes |
| Using a suitable static method/field | Per language/JVM rules | Often triggers class initialization |

Do not use `Class.forName(...)` or read a static field as a way to “check class access” instead of `lookup.accessClass(...)`: they serve different purposes and follow different rules. If you want to check access without triggering initialization side effects, **`accessClass` is the semantically right API**.

Even if another part of the system has already initialized a class that a lookup cannot access, that fact **does not grant permission to the lookup**. Access rights and initialized state are two independent conditions.

## 5. Complete Java 17+ Example: Sufficient Access, Missing Access, and Failing Initialization

Save the entire code as **`ClassInitializationAccessDemo.java`**:

```java
import java.lang.invoke.MethodHandles;

public class ClassInitializationAccessDemo {
    private static class Target {
        static int counter;

        static {
            counter++;
            System.out.println("Target.<clinit>");
        }
    }

    private static class FailingTarget {
        static {
            System.out.println("FailingTarget.<clinit>");
            if ("boom".length() > 0) {
                throw new IllegalStateException("initializer error");
            }
        }
    }

    public static void main(String[] args) throws IllegalAccessException {
        MethodHandles.Lookup owner = MethodHandles.lookup();
        Class<?> token = Target.class;

        // Obtaining a Class token does not run the static initializer.
        System.out.println("classToken=" + token.getSimpleName());

        // Access check only: does not initialize Target.
        System.out.println("accessOnly=" + (owner.accessClass(token) == token));

        // Public lookup cannot access this private nested class.
        try {
            MethodHandles.publicLookup().ensureInitialized(Target.class);
            System.out.println("publicAccess=allowed");
        } catch (IllegalAccessException ex) {
            System.out.println("publicAccess=denied");
        }

        System.out.println("beforeEnsure");

        // Outer class's lookup has access to private nestmates.
        Class<?> initialized = owner.ensureInitialized(Target.class);
        System.out.println("sameClass=" + (initialized == token));
        System.out.println("counter=" + Target.counter);

        // Successful initialization happens only once.
        owner.ensureInitialized(Target.class);
        System.out.println("counterAgain=" + Target.counter);

        // This API does not apply to primitives or array classes.
        try {
            owner.ensureInitialized(int.class);
        } catch (IllegalArgumentException ex) {
            System.out.println("primitive=IllegalArgumentException");
        }

        try {
            owner.ensureInitialized(String[].class);
        } catch (IllegalArgumentException ex) {
            System.out.println("array=IllegalArgumentException");
        }

        // Errors in the static initializer are propagated to the caller.
        try {
            owner.ensureInitialized(FailingTarget.class);
        } catch (ExceptionInInitializerError ex) {
            System.out.println("failure=ExceptionInInitializerError");
        }
    }
}
```

Compile and run on JDK 17 or newer:

```bash
javac -encoding UTF-8 ClassInitializationAccessDemo.java
java ClassInitializationAccessDemo
```

Output **verified on a modern JDK**:

```text
classToken=Target
accessOnly=true
publicAccess=denied
beforeEnsure
Target.<clinit>
sameClass=true
counter=1
counterAgain=1
primitive=IllegalArgumentException
array=IllegalArgumentException
FailingTarget.<clinit>
failure=ExceptionInInitializerError
```

### What to Notice in the Output

1. `classToken=Target` and `accessOnly=true` appear **before** `Target.<clinit>`. Class tokens and `accessClass` do not trigger the static initializer.
2. `publicAccess=denied` proves that holding `Target.class` **does not bypass** the access condition of a public lookup. In this program `Target` is a **private nested class**.
3. The first `owner.ensureInitialized(Target.class)` runs the static initializer, prints `Target.<clinit>`, increments the counter from 0 to 1, and returns the class token itself.
4. The second call does not re-run the initializer: `counterAgain=1`.
5. `int.class` and `String[].class` are rejected with `IllegalArgumentException`; they are not valid targets for `ensureInitialized`.
6. `FailingTarget` intentionally throws `IllegalStateException` in its initializer. The JVM reports `ExceptionInInitializerError` for the failed initialization call.

All primary code lives in a single file, requires no external libraries, and needs no `--add-opens` flag. The program only creates classes within one nest; it assumes no external modules or databases.

## 6. Exceptions and Errors to Understand

`ensureInitialized` declares `throws IllegalAccessException`, but runtime exceptions or errors can also arise due to JVM semantics:

| Scenario | Typical behavior | How to handle |
| --- | --- | --- |
| `targetClass` is not accessible to the lookup | `IllegalAccessException` | Use a lookup permitted to access it; review package/module instead of attempting to bypass access |
| `targetClass` is a primitive, `void`, or array | `IllegalArgumentException` | Pass only valid target classes/interfaces |
| `targetClass` is `null` | `NullPointerException` | Validate input / API contract |
| Static initializer throws an ordinary exception | `ExceptionInInitializerError` | Fix initialization logic, dependencies, or missing configuration |
| Class failed in a previous initialization | Subsequent uses may throw `NoClassDefFoundError` due to erroneous state | Do not retry in an infinite loop; handle root cause and class loader lifecycle |
| Linkage/verification error involving a generated class or dependency | Corresponding `LinkageError` | Check class file, class loader, binary API, and access rights |

**`IllegalAccessException` is a checked exception**, so it must be caught or declared; `ExceptionInInitializerError` and `NoClassDefFoundError` are subclasses of `Error`. Do not use `catch (Throwable)` to swallow all JVM errors and continue as if the system initialized successfully.

For logging, you can record the class name, initialization context, and root error without exposing sensitive information; however, when class initialization actually fails, treat that class object as being in a serious JVM error state, not a simple input mistake that can easily be corrected.

## 7. Relation to Lookup Modes, Nests, and Java Modules

### Nestmate Access and Private Classes

A nested class declared `private` is not automatically “invisible” to every other class: classes in the same **nest** can be granted private access under JVM rules. Therefore, calling `MethodHandles.lookup()` from the outer class in the example has access to the nested `Target`.

However, if the owner's lookup is replaced by `MethodHandles.publicLookup()`, the private nested target is no longer accessible. Nor should a lookup created via `dropLookupMode(MethodHandles.Lookup.PRIVATE)` be assumed equivalent to `publicLookup`: it may still retain `PACKAGE` or `MODULE` modes, and access decisions depend on **all class/mode conditions**, not a single bit.

### Modules and Exports

In modular programs, declaring a class `public` does not mean every external module can see it. For a public class in **another module**, typically:

- The lookup's module must **read** the target module.
- The package containing the class must be **exported** by the target module in a way that includes the calling module.
- The lookup must have suitable modes to access that class, including any restrictions from a previous lookup class if applicable.

Example target module:

```java
module library.model {
    exports com.example.model.api;
}
```

The snippet above is illustrative `module-info.java` content; it is valid only when those packages/modules exist. Its purpose is to export a public API externally. If `Product.class` is a public class in `com.example.model.api` and the caller module has the appropriate read relationship, a lookup from the caller can access it and then call `ensureInitialized(Product.class)` if the remaining conditions hold.

**Do not confuse `exports` with `opens`:** `opens` is generally important for deep reflection, such as when using `MethodHandles.privateLookupIn(...)` across modules. But if the goal is only to **initialize an accessible public class**, you should not unnecessarily open the entire package for deep reflection. Module access relationships for a specific call should be verified against the Javadoc rather than treating every `IllegalAccessException` with `--add-opens`.

## 8. Code-Generation Frameworks and Hidden Classes

In a framework, distinguish **defining a class**, **obtaining the class token**, **checking access**, **initializing the class**, and **executing one of its methods**.

High-level flow:

```text
Receive / generate valid bytecode
           |
           v
Create or define class using appropriate Lookup
           |
           v
Obtain Class<?> of newly created class
           |
           v
Check access with the intended lookup
           |
           v
Proactively call ensureInitialized if static initializer effects are needed
           |
           v
Instantiate / obtain MethodHandle / invoke actual API
```

Hidden class case (Java 15):

```java
MethodHandles.Lookup hiddenLookup =
        ownerLookup.defineHiddenClass(classFileBytes, false);

Class<?> hiddenType = hiddenLookup.lookupClass();
hiddenLookup.ensureInitialized(hiddenType);
```

This is **an illustrative snippet**, requiring an `ownerLookup` with sufficient privileges and `classFileBytes` containing valid bytecode in the lookup's runtime package. The snippet will not run by itself without bytecode and lookup. Its details:

- Passing `initialize=false` requests **not initializing immediately when defining the hidden class**.
- `hiddenLookup.lookupClass()` retrieves the token of the newly defined class.
- `hiddenLookup.ensureInitialized(hiddenType)` can explicitly trigger initialization in the context of a lookup with access to that hidden class.
- With `defineHiddenClass(..., true, ...)`, the definition call already requests initialization and no separate `ensureInitialized` step is needed solely for the same effect.

For a class defined via `Lookup.defineClass(byte[])`, that method creates and **links** a named class; the application may still need to initialize it explicitly afterward. Do not assume that receiving a `Class<?>` means the static initializer has already run.

**Do not hand a full-privilege `Lookup` or arbitrary bytecode to untrusted code.** Frameworks should control bytecode sources, lookup privileges, and class lifecycles. Calling `ensureInitialized` can execute static initializer code with side effects (reading configuration, registering services, allocating resources, etc.); it is **not a security check or sandbox API** for dynamically generated classes.

### Suitable Usage Pattern

An internal adapter generator defines a class and wants to ensure static registration/configuration runs before exposing the adapter to callers. If the class is reachable via a valid lookup, the framework can call `ensureInitialized` and handle errors explicitly.

Conversely, if you are merely creating a normal object with `new` or calling an ordinary static method, the JVM already knows when to initialize the class. There is no need to call `ensureInitialized` on every path just “to be safe”.

## 9. Distinguishing Similarly Named Methods

| API | Primary role | Proactively requests initialization? |
| --- | --- | --- |
| `MethodHandles.lookup()` | Obtains a lookup carrying the caller class's privileges | No |
| `lookup.accessClass(C.class)` | Checks whether a class is accessible to the lookup | No |
| `lookup.ensureInitialized(C.class)` | Ensures initialization of an accessible class | **Yes**, if the class is not yet initialized |
| `lookup.findClass("a.b.C")` | Finds a class by name in lookup context and checks access | Does not mean static initializer has run |
| `lookup.defineClass(bytes)` | Defines and links a named class from bytecode | Does not guarantee initialization |
| `lookup.defineHiddenClass(bytes, true, options)` | Defines a hidden class and requests initialization | **Yes** when `initialize=true` |
| `Class.forName(name)` | Finds/loads a class by name according to the overload used | Default overload requests initialization; boolean overload lets you choose |

Having a class token and having access to a class are two separate issues: `Class.forName(name, false, loader)` can load a class without initializing it, whereas `ensureInitialized` is specifically for requesting initialization **with lookup access checks**.

In modern Java, prefer the public `java.lang.invoke` APIs and specified JVM mechanisms, avoiding internal JDK APIs to force class initialization.

## 10. Common Mistakes

| Misconception | Correct understanding |
| --- | --- |
| Having `Target.class` means target is initialized | `Class<?>` does not automatically trigger `<clinit>` |
| `ensureInitialized` only needs a class token and skips access checks | Target **must be accessible** to the lookup; otherwise `IllegalAccessException` is thrown |
| `publicLookup()` can initialize any class whose token code holds | Only public classes accessible under public lookup rules |
| A lookup without private field access cannot initialize a public class | **Class accessibility** checks differ from accessing private members |
| `accessClass` and `ensureInitialized` are equivalent | The former only checks access; the latter may execute `<clinit>` |
| `int.class` and `String[].class` have static initialization like normal classes | `ensureInitialized` rejects primitives, `void`, and arrays |
| The static initializer runs on every call to `ensureInitialized` | The JVM initializes successfully only once per class identity |
| You can retry indefinitely if a static initializer throws an error | The class can enter an erroneous state, later throwing `NoClassDefFoundError` |
| A public class in another module is always accessible | Still depends on `reads`, `exports`, lookup modes, and module context |
| `--add-opens` is needed for every `ensureInitialized` call | Only valid **class access** is needed, not necessarily deep reflection |
| `defineClass` and `defineHiddenClass(..., false)` run initializers automatically | You must inspect initialization timing and the `initialize` option explicitly |
| Arbitrary bytecode can be safely initialized via hidden classes | Initialization executes code; hidden classes are not a sandbox |

## 11. Exercises and Answers

**Exercise 1.** Code contains `private static class Secret` inside `Host`. A lookup created by `Host` has full privileges; a lookup from `MethodHandles.publicLookup()` is also given `Secret.class`. Who can call `ensureInitialized(Secret.class)`?

**Exercise 2.** A framework receives a `Class<?>` for a public class in another module, but the package is not exported to the lookup's module. Does calling `lookup.ensureInitialized(token)` bypass JPMS?

**Exercise 3.** A class has a static block printing “READY”. The program calls `lookup.accessClass(C.class)` and then `lookup.ensureInitialized(C.class)` twice. How many times does the static block run if the class was uninitialized and the lookup has access?

**Exercise 4.** A framework calls `defineHiddenClass(bytes, false)` to define a hidden class. Has class initialization been requested yet?

**Exercise 5.** If a class's initializer throws `IllegalStateException` on the first run, what will the `ensureInitialized` call typically see? Should you keep retrying?

**Answers:**

1. The lookup created by `Host` can access its private nestmate according to its privileges; `publicLookup()` typically receives `IllegalAccessException` for a private target class.
2. No. Holding a token does not alter **class accessibility** rules or module relationships.
3. **Once**, when the first `ensureInitialized` actually triggers initialization; `accessClass` does not run the initializer and the subsequent `ensureInitialized` does not re-run it.
4. No; `initialize=false` does not request immediate execution of the static initializer. A valid subsequent trigger is needed, such as `hiddenLookup.ensureInitialized(hiddenType)`.
5. Typically `ExceptionInInitializerError` when an exception occurs inside `<clinit>`. The class can enter an erroneous state; you must fix the dependency/logic error rather than retrying indefinitely.

## Official Documentation Still Applicable

- [Oracle Java SE 25 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `ensureInitialized(...)`, `accessClass(...)`, lookup modes, module access, and `defineHiddenClass(...)`.
- [Oracle Java SE 25 — MethodHandles](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.html): `lookup()`, `publicLookup()`, and `privateLookupIn(...)`.
- [Java Virtual Machine Specification SE 25, §5.5 — Initialization](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-5.html#jvms-5.5): initialization timing and synchronization rules.
- [Oracle Java SE 15 — Lookup.ensureInitialized (since Java 15)](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): milestone introducing the API and initial access conditions.