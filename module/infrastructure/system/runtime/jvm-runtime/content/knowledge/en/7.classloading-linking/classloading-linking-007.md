# Loading Constraints When Classes Inherit From or Call Each Other

In a simple Java application, classes are usually loaded by the same class loader, so inheritance relationships and method calls work naturally. In plugin systems, application servers, or environments with multiple library versions, classes may come from different class loaders. In such cases, two classes with the same name are not necessarily the same runtime type.

The JVM uses **loading constraints** to ensure that types appearing at certain linking boundaries are viewed consistently. These constraints are especially important when a subclass overrides a superclass method, or when one class resolves a method or field declared by a class defined by another loader. If two loaders provide different definitions for a type that the JVM requires to be unified, linking can fail with a `LinkageError`.

## 1. Class Identity Depends on Name and Defining Class Loader

### 1.1 Same Name Does Not Necessarily Mean Same Type

The JVM identifies an ordinary class by two factors:

- The binary name of the class, such as `com.acme.api.Message`.
- The **defining class loader**: the class loader that actually defined that class.

Therefore, if two different loaders each define `com.acme.api.Message`, the JVM creates two distinct runtime types, even if both `.class` files have identical contents.

```java
Class<?> fromA = loaderA.loadClass("com.acme.api.Message");
Class<?> fromB = loaderB.loadClass("com.acme.api.Message");

System.out.println(fromA.getName().equals(fromB.getName())); // true
System.out.println(fromA == fromB);                          // can be false
System.out.println(fromA.getClassLoader());
System.out.println(fromB.getClassLoader());
```

If `fromA` and `fromB` are two different definitions, an instance of the first class cannot be cast to the second class. This explains certain `ClassCastException` errors whose messages report the exact same class name on both sides.

### 1.2 Defining Loader and Initiating Loader

Two loader roles must be distinguished:

| Role | Meaning |
|---|---|
| Defining loader | The loader that invoked the definition mechanism and created the runtime class definition. It determines the namespace and type identity. |
| Initiating loader | The loader that initiated the class loading request. It may define the class itself or delegate to another loader. |

For example, a child loader requests `java.lang.String` and delegates to the bootstrap loader. The child loader is the initiating loader for that request, while the bootstrap loader is the defining loader. When calling `Class.getClassLoader()`, the program observes the defining loader; for classes defined by the bootstrap loader, the result is `null`.

A class defined by a parent can still be requested and shared by multiple child loaders. This differs from the case where each child loader defines its own copy with the same name.

When defining a subclass, the subclass's class loader also initiates loading of its direct superclass and superinterfaces. That loader may delegate to its parent, so having a subclass defined by a child loader inherit from a superclass defined by a parent loader is normal. The JVM does not require the entire inheritance tree to share the same defining loader; consistency requirements focus on type identity at specific linking boundaries.

## 2. Delegation Mechanisms Create Class Namespaces

### 2.1 Parent-First Is the Common Default Behavior

The default implementation of `ClassLoader.loadClass` typically proceeds in this order:

1. Check if the current loader has already loaded the class (`findLoadedClass`).
2. Try asking the parent loader to load the class.
3. If the parent does not find it, the current loader calls `findClass` to locate bytecode.
4. Define the class with `defineClass`; if requested by the caller, continue resolving the class.

This model is commonly called **parent delegation** or parent-first. It ensures shared APIs are defined in a single place, allowing application classes across multiple loaders to exchange the same `Message`, `Request`, or `Service` types.

### 2.2 Child-First and Plugin Isolation

Some frameworks need child-first loading so each plugin can bring its own library versions. The child loader searches its own scope first before asking its parent. This policy is useful for isolating implementations, yet care must be taken with API types that must be exchanged across plugin boundaries.

A commonly used design rule:

- Common APIs, communication interfaces, exchanged DTOs, and platform types should be defined in the parent loader or a shared loader.
- Internal implementations and plugin-private dependencies can be defined in the child loader.
- Avoid bundling copies of API types inside each plugin if instances will be passed back and forth between plugin and host.

If host and plugin use two different definitions for the same API type, method calls, overrides, casts, or reflection can fail even when the class names and signatures look identical.

## 3. What Is a Loading Constraint?

### 3.1 How Constraints Are Represented

The JVM specification describes a loading constraint in terms of a type name and two class loaders. Conceptually, it can be written as:

```text
N ^ L1 = N ^ L2
```

This means: when the binary name `N` is viewed from loaders `L1` and `L2`, both sides must resolve to the **exact same `Class` object**. The JVM does not just compare name strings; it requires the runtime identity of the type to match.

A constraint can be imposed before either loader actually loads that type. When one or both sides request loading, the JVM must ensure the outcome satisfies the constraint. Constraints on the same type name combine transitively: if `N ^ L1 = N ^ L2` and `N ^ L2 = N ^ L3`, then all three loaders must see the same definition of `N`. If one loader has already defined `N` as a different `Class` than required by the constraint, the JVM detects the violation and throws a linkage error.

### 3.2 Not Every Class With the Same Name Is Forced to Be Identical

A loading constraint is not a global rule saying every class with the same name across the entire JVM must be one single class. Multiple applications or plugins can isolate internal classes of the same name without conflict, as long as those types do not need to be unified at a JVM-mandated linking boundary.

Constraints mainly arise when the JVM must guarantee type consistency across inheritance, overriding, or resolution of members and their descriptors. If two plugins keep implementation classes completely private and never exchange those types through a shared API, they can share a binary name while operating independently.

### 3.3 Descriptors Are Where Types Appear in Signatures

Loading constraints frequently involve reference types appearing in field or method descriptors. For example:

```text
(Lcom/acme/api/Message;)Lcom/acme/api/Result;
```

The descriptor above describes a method taking `Message` and returning `Result`. If the method is declared in a superclass defined by a parent loader, while a subclass defined by a child loader defines a method with the same name and descriptor yet resolves `Message` or `Result` to different definitions, the JVM cannot treat those two signatures as the same type contract.

Array types also depend on their element types. For example, `Message[]` is an array type whose component is `Message`; if two loaders see two different `Message` definitions, the corresponding array types also differ.

## 4. Constraints During Inheritance and Method Overriding

### 4.1 Inheritance Sharing Signature Types

Suppose the host defines an API in two separate files `Message.java` and `Service.java`.

`Message.java`:

```java
package api;

public class Message {
    public String text;
}
```

`Service.java`:

```java
package api;

public class Service {
    public Message process(Message input) {
        return input;
    }
}
```

The plugin defines a subclass:

```java
package plugin;

public class PluginService extends api.Service {
    @Override
    public api.Message process(api.Message input) {
        // Process the host's message.
        return input;
    }
}
```

In a proper design, `PluginService` uses the same `api.Message` definition as `Service`. The overriding method signature is then consistent in both name and type identity.

If the plugin's loader defines its own copy of `api.Message`, the method signature in `PluginService` may reference the child loader's `api.Message`, whereas the method in `Service` uses the parent loader's `api.Message`. Both descriptors have the same name string, yet different referenced types. The JVM enforces a loading constraint to ensure types in an overriding signature match; violating it can result in a `LinkageError` of type loader constraint violation.

### 4.2 Override and Overload Are Not the Same

This is an important distinction when diagnosing:

- **Override**: a subclass method replaces the implementation of an inherited method under Java/JVM rules. Types in the descriptor must match the overridden method.
- **Overload**: same method name but different descriptors, such as different parameter counts or types. This is a separate method; matching names alone do not create an override relationship.

Two methods whose descriptors contain identical class name strings yet refer to two different type definitions may not form the same runtime signature. Do not conclude overriding solely by looking at source code text or method names.

### 4.3 Interfaces Also Create Type Boundaries

Similar constraints apply when a class implements an interface. If an interface defined by a parent loader has the method:

```java
public interface Handler {
    Result handle(Request request);
}
```

then an implementation defined by a child loader must use the same runtime definitions of `Request` and `Result` in its corresponding signature. If the plugin loads its own copy of one of these API types, linking the implementation with the interface can violate a loading constraint.

This commonly occurs in SPIs, service providers, proxies, dependency injection, and plugin systems: the interface is visible from the parent loader, yet the implementation or DTOs in the method descriptor are loaded separately by a child loader.

## 5. Constraints When Classes Invoke Methods or Access Fields of Each Other

### 5.1 Method Calls Go Through Symbolic References

When the compiler compiles the call:

```java
public class Client {
    public Result execute(Service service, Request request) {
        return service.handle(request);
    }
}
```

`Client`'s class file contains a symbolic reference in its constant pool describing the class, method name, and descriptor, such as:

```text
api/Service.handle:(Lapi/Request;)Lapi/Result;
```

When the JVM resolves the method reference, it locates the target class and method, checks access permissions, and ensures types appearing in the descriptor are viewed consistently between the referencing class's loader and the loader defining the resolved member. This is a situation that can impose a loading constraint.

Thus, merely having class A call class B does not merge all types in the two namespaces. Constraints focus on types that must agree according to resolution rules and the descriptors of involved members.

### 5.2 Field References Also Contain Descriptors

A field reference in the constant pool contains the declaring class name, field name, and field type descriptor. For example:

```text
api/Envelope.payload:Lapi/Message;
```

When the JVM resolves this field, the `api.Message` type in the descriptor must be interpreted consistently across the relevant loader contexts. If both sides hold incompatible definitions of type identity at a boundary requiring agreement, linking can fail.

### 5.3 Calling Through `Object` Does Not Force All Internal Types to Match

An API may intentionally use a generic type such as `Object` or a shared interface:

```java
public interface Plugin {
    Object execute(Object input);
}
```

Two plugins can keep their own internal types inside their implementations. However, if an internal object is passed out as `Object`, the receiving side still cannot cast it to a same-named copy defined by another loader. A constraint on the `Object` signature does not turn private implementation types into a shared type.

API design should clearly specify which types are allowed to cross loader boundaries. If payloads must be exchanged, use DTOs or interfaces defined in a shared loader, or use a neutral representation such as serialized data.

## 6. Errors Related to Class Relationships and Loading Constraints

### 6.1 `LinkageError: loader constraint violation`

This is a classic symptom showing the JVM needed two loaders to view the same type name as a single definition, yet loading produced different results.

The error message typically mentions:

- The class name violating the constraint.
- The loader attempting to define or resolve the class.
- Another loader or definition previously used in linking.
- The method or signature associated with the constraint.

Exact message wording varies by JVM and when the error is detected. Because resolution can be lazy, the error may surface when a method is invoked or a member is used, not necessarily when the class file is first discovered.

### 6.2 `ClassCastException` With Identical Class Names

Example message:

```text
com.acme.api.Message cannot be cast to com.acme.api.Message
```

At first glance this looks absurd, yet the two identical names can belong to two different defining loaders. Print `getClassLoader()` of the actual object's class and the target class to identify the namespaces.

### 6.3 `ClassCircularityError`

Loading constraints and circularity are two different issues. If superclass or superinterface relationships form a cycle, such as `A extends B` and `B extends A`, the JVM cannot complete loading/linking the type hierarchy and may throw `ClassCircularityError`.

Conversely, two classes calling each other's methods does not create class circularity by itself. For example, `A.callB()` calling `B.callA()` is a runtime control relationship; it may cause infinite recursion or deadlock, but not an inheritance cycle.

### 6.4 Other Linkage Errors

| Error | Possible Causes |
|---|---|
| `NoClassDefFoundError` | Referenced class cannot be supplied in the runtime environment, or the class previously failed initialization. |
| `NoSuchMethodError` | Method with expected name/descriptor from bytecode does not exist in the loaded class version. |
| `NoSuchFieldError` | Referenced field does not exist with expected name/descriptor. |
| `IncompatibleClassChangeError` | Class/interface or member kind changed incompatibly with compiled bytecode. |
| `IllegalAccessError` | Member found but inaccessible under runtime/package/module rules. |
| `ClassCircularityError` | Superclass or superinterface relationship forms a cycle. |

These errors can appear together in applications with duplicate dependencies or custom class loaders, yet not all of them are loading constraint violations.

## 7. Plugin Design Example Avoiding Type Conflicts

### 7.1 Loader Structure With Shared APIs

Suppose an application has a host and two plugins:

```mermaid
flowchart TD
    B[Bootstrap / Platform loaders]
    P[Application parent loader\napi: Plugin, Request, Result]
    C1[Plugin loader A\nimplementation A + private dependencies]
    C2[Plugin loader B\nimplementation B + private dependencies]
    B --> P
    P --> C1
    P --> C2
```

The host defines shared interfaces and DTOs in the parent loader. Each plugin loader can load its own implementation and private dependencies, while shared API types must be delegated to the parent. When a plugin returns `Result` or receives `Request`, both host and plugin see the exact same `Class` object for each API type.

### 7.2 Common Ways Conflicts Happen

- Re-packaging the API JAR inside the plugin directory even though the host already provides that API.
- Applying child-first loading to API packages that need to be shared.
- Creating multiple independent loaders yet passing DTOs directly from one loader to another.
- Reloading a plugin with a new loader while caches, static fields, or threads still hold instances/`Class` objects from the old loader.
- Using the same package name for classes across two loaders and expecting package-private access to be shared; a runtime package also depends on the defining loader.

### 7.3 Isolating Dependencies While Sharing Contracts

A safe strategy is usually clear partitioning:

| Class Group | Recommended Loader | Reason |
|---|---|---|
| Plugin interfaces and exchanged DTOs | Parent/shared loader | Guarantees identical type identity on both sides. |
| Plugin implementations | Plugin loader | Allows loading, replacing, and isolating implementations. |
| Libraries used strictly internally by a plugin | Plugin loader | Can use independent versions if types are not exposed through the API. |
| Java platform classes | Bootstrap/platform per JVM | Keeps platform types consistent. |

No single parent-first or child-first policy fits every system. What matters is that API packages meant to be shared follow a consistent delegation policy, while only internal dependencies are isolated.

## 8. Loading, Linking, and Initialization Are Not One Step

When investigating errors between related classes, separate the phases:

1. **Loading:** the loader locates bytecode and the JVM creates the class definition.
2. **Verification:** the JVM checks class file structure, bytecode, types, and safety rules.
3. **Preparation:** allocates storage for static fields and sets default values; `ConstantValue` constants are handled per class file rules.
4. **Resolution:** symbolic references in the runtime constant pool are turned into runtime links. Loading constraints can be enforced in relevant resolution or override situations.
5. **Initialization:** the JVM runs class initialization code, consisting of static field initializers and static blocks.

When initializing a class, required superclasses are initialized first. Initialization rules for superinterfaces with default methods are also specified. Two classes referencing each other's static fields can expose default values or order-dependent initialization behavior, yet this does not equate to class circularity.

For example, `A` has a static initializer calling `B.value()` and `B` has a static initializer referencing back to `A`. This is an initialization-ordering issue that can expose unassigned values; it differs from `A extends B` and `B extends A`, which is a cycle in the type hierarchy.

## 9. How to Diagnose Loading Constraint Violations

### 9.1 Read the Full LinkageError Message

Do not grab only the first line of the exception. Keep the class names, method name, descriptor, and loader details in the message. They identify which type must be unified and which loaders are providing differing definitions.

### 9.2 Print Defining Loaders and Class Sources

You can add a diagnostic snippet to the application:

```java
static void describe(Class<?> type) {
    ClassLoader loader = type.getClassLoader();
    var source = type.getProtectionDomain().getCodeSource();

    System.out.println("type   = " + type.getName());
    System.out.println("loader = " + loader);
    System.out.println("source = " + (source == null ? null : source.getLocation()));
}
```

Invoke this for the superclass, subclass, interfaces, and parameter/return types in the method descriptor. If the name is identical yet the loader or source differs, verify whether it is an API meant to be shared or an internal dependency intentionally isolated.

### 9.3 Enable Class Loading Logs

On modern JDKs, you can run:

```bash
java -Xlog:class+load=info,class+unload=info -jar app.jar
```

Logs reveal from which source classes were loaded and whether they unload. On older JDKs, `-verbose:class` is a common option.

### 9.4 View Class Loader Statistics

On HotSpot, run:

```bash
jcmd <pid> VM.classloader_stats
```

This command provides loader statistics and associated class metadata volume. Command names and support vary by JDK version; run `jcmd <pid> help` to see available commands.

### 9.5 Inspect Descriptors in Class Files

Use `javap` to confirm the method recorded by the compiler in the class file:

```bash
javap -classpath app.jar -p -s -c -v com.acme.api.Service
javap -classpath plugin.jar -p -s -c -v plugin.PluginService
```

Useful options:

- `-s`: prints field and method descriptors.
- `-p`: shows private members as well.
- `-c`: prints bytecode.
- `-v`: prints constant pool, access flags, exception table, and detailed metadata.

Compare the descriptor of the parent/interface method with the implementing method. If the descriptor contains an API type, determine which loader will define that type at runtime.

### 9.6 Practical Investigation Workflow

1. Identify the class and method mentioned in the `LinkageError`.
2. Identify the defining loaders of the referencing class, the method-declaring class, and the subclass/implementation.
3. Inspect parameter and return types in the descriptor.
4. Identify which loader is defining a duplicate copy of the API type.
5. Enable class loading logs to confirm the actual bytecode source.
6. Check parent-first/child-first policies and dependency order in the plugin or application server.
7. Share a single API definition through a parent loader, or change the API boundary so internal types are not passed across.
8. Restart in a clean environment and verify classes load through the expected loaders.

## 10. Key Takeaways

- Runtime class identity is the binary name plus the defining class loader. Two classes with the same name from two different defining loaders are two distinct types.
- The initiating loader triggers the load request; the defining loader actually creates the class definition.
- Parent delegation lets multiple child loaders share one API definition. Child-first is useful for dependency isolation, yet shared contract types must be excluded from isolation.
- A loading constraint takes the form `N ^ L1 = N ^ L2`: two loaders must see the same runtime definition for type `N` in contexts requiring unification.
- Constraints commonly involve types in descriptors when resolving members or checking override/implementation relationships.
- Overriding requires unifying the identity of types in the signature with the inherited method; matching method names alone is insufficient to establish overriding.
- Two classes calling each other do not automatically create class circularity. A superclass/superinterface cycle is what can trigger `ClassCircularityError`.
- `LinkageError: loader constraint violation`, `ClassCastException` with identical class names, and `NoSuchMethodError`/`NoSuchFieldError` are signals to inspect loaders and class versions.
- Use class loading logs, `jcmd VM.classloader_stats`, `Class.getClassLoader()`, and `javap -s -v` to cross-check class origins, loaders, and descriptors.

When classes inherit from or invoke each other across multiple class loaders, check three things: **which class defines the method**, **which types appear in the descriptor**, and **which loader defines each of those types**. If a type must be shared across a linking boundary, the involved loaders must agree on a single runtime definition.
