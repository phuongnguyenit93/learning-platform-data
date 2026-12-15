# The Role of jdk.dynalink in Dynamically Typed Languages

## Objectives

- Explain the role of the `jdk.dynalink` module in a dynamically typed language runtime on the JVM.
- Distinguish Dynalink from `invokedynamic` and `java.lang.invoke`.
- Describe how a call site is linked based on the actual type of the receiver.
- Understand `DynamicLinkerFactory`, `DynamicLinker`, `CallSiteDescriptor`, `Operation`, and `RelinkableCallSite`.
- Explain guards, relinking, and monomorphic/polymorphic inline caches.
- Use the default linker to access Java fields and JavaBean properties.
- Determine when a custom `GuardingDynamicLinker` is needed and when Dynalink is not needed.

## 1. The Problem Dynalink Solves

In ordinary Java, the compiler knows the receiver type at compile time:

~~~java
String color = car.getColor();
~~~

The compiler generates the appropriate call because the type of `car` is already determined.

In a dynamically typed language, a program may write:

~~~text
color = object.color
~~~

At compile time, the runtime may not yet know which class `object` belongs to. At runtime, it may successively receive an object with a public `color` field, a JavaBean with `getColor()`, an object from the language's own object model, or an object from another runtime.

The runtime needs to perform the same semantic operation — reading the `color` property — on each object. If it writes reflection and dispatch logic manually, the runtime has to manage lookups, method handles, caching, guards, type conversions, and relinking when the receiver changes.

`jdk.dynalink` provides a framework for this high-level dynamic linking layer. The runtime represents operations such as GET property, SET property, element access, or method invocation as an operation at a call site. Dynalink finds the appropriate method handle based on the actual arguments, installs it into the call site, and relinks when the linkage conditions no longer hold.

Dynalink does not replace a parser, type checker, interpreter, compiler, or bytecode generator. Those components still belong to the language's runtime.

## 2. Dynalink, invokedynamic, and MethodHandle

These three components are related but address different layers:

| Component | Role |
|---|---|
| `invokedynamic` | JVM bytecode instruction that creates a call site dynamically linked via a bootstrap method |
| `java.lang.invoke` | Low-level API for creating, combining, and invoking `MethodHandle`, `CallSite`, and bootstrap methods |
| `jdk.dynalink` | High-level framework for describing operations on objects, selecting linkers, and managing relinking |

`invokedynamic` does not inherently understand the expression `object.color`. It creates a dynamic call point and delegates setting up the call site to a bootstrap method.

`MethodHandle` represents a typed call to a method, constructor, or other operation. The `java.lang.invoke` API does not itself define property semantics, element semantics, method namespaces, or a language's type conversion rules.

Dynalink adds that semantic layer. The runtime describes its intent using an `Operation`, and lets `DynamicLinker` find the method handle that performs the operation on the current receiver.

## 3. The jdk.dynalink Module

`jdk.dynalink` is a JDK module available since Java 9. Main packages:

| Package | Contents |
|---|---|
| `jdk.dynalink` | Operations, call site descriptors, dynamic linker, and factory |
| `jdk.dynalink.beans` | Linker for ordinary Java objects |
| `jdk.dynalink.linker` | Interfaces for runtimes to implement custom linkers and type conversions |
| `jdk.dynalink.linker.support` | Support classes for custom linkers |
| `jdk.dynalink.support` | Implementations and utilities for call sites |

For applications using the classpath on a JDK that includes this module, the API can be imported directly. If the application is a named module, declare the dependency in `module-info.java`:

~~~java
module example.dynamic.runtime {
    requires jdk.dynalink;
}
~~~

Dynalink is a dynamic linking API, not a language or script engine. The fact that the JDK provides this module does not mean the JDK provides a built-in parser or runtime for a specific dynamic language.

## 4. Operations and Namespaces

Dynalink represents operation intent using `Operation`. The standard operations are in `StandardOperation`:

- `GET`: read a property, element, or method.
- `SET`: write a property or element.
- `CALL`: invoke a function or an obtained method.
- `NEW`: create an object via a constructor.
- `REMOVE`: remove an element when supported by the linker.

GET/SET must be combined with a namespace to specify the kind of member being accessed:

| Namespace | Meaning |
|---|---|
| `PROPERTY` | Property of an object |
| `ELEMENT` | Element of an array, `List`, `Map`, or corresponding object model |
| `METHOD` | Method retrieved to be invoked |

For example, an expression reading the `color` property is represented as follows:

~~~java
Operation operation = StandardOperation.GET
        .withNamespace(StandardNamespace.PROPERTY)
        .named("color");
~~~

`named("color")` creates a `NamedOperation`, attaching the property name to the operation. The call site describes a GET property operation named `color`.

A language can define its own resolution rules. The syntax `object.name` might try property first, and then try method or another namespace. Dynalink supports `NamespaceOperation` to describe operations involving multiple namespaces.

## 5. CallSiteDescriptor and RelinkableCallSite

`CallSiteDescriptor` stores the information needed for linkers to process and relink:

1. `MethodHandles.Lookup`: the lookup of the class containing the call site, used for access rights.
2. `Operation`: the dynamic operation to perform.
3. `MethodType`: the parameter types and return type of the call site.

For example, a property getter takes a receiver of type `Object` and returns `Object`:

~~~java
MethodType type = MethodType.methodType(
        Object.class, Object.class);
~~~

Dynalink manages call sites that implement `RelinkableCallSite`. Two built-in implementations are available:

- `SimpleRelinkableCallSite`: keeps the most recent linkage, commonly called a monomorphic inline cache.
- `ChainedCallSite`: keeps multiple linkages for different receiver types, commonly called a polymorphic inline cache.

The choice of call site affects caching when a call point receives multiple receiver types. There is no single optimal choice for every workload; the runtime should measure against the actual distribution of data types.

## 6. DynamicLinkerFactory and DynamicLinker

`DynamicLinkerFactory` configures and creates a `DynamicLinker`:

~~~java
DynamicLinkerFactory factory = new DynamicLinkerFactory();
DynamicLinker linker = factory.createLinker();
~~~

Commonly used configurations:

- `setPrioritizedLinkers(...)`: the current language's linkers are consulted first.
- `setFallbackLinkers(...)`: fallback linkers are consulted afterward.
- `setClassLoader(...)`: class loader used to discover linker exporters via `ServiceLoader`.
- `setPrelinkTransformer(...)`: transforms a guarded invocation before it is installed into the call site.
- `setSyncOnRelink(...)`: configures `MutableCallSite` synchronization after relinking.

If the default fallback is not changed, the factory creates a linker with `BeansLinker` as the fallback for ordinary Java objects.

After creating a call site descriptor, the runtime calls:

~~~java
CallSite linked = linker.link(relinkableCallSite);
~~~

`DynamicLinker.link()` installs the relink mechanism into the call site. When the call site is invoked with actual arguments, Dynalink finds a linker that can handle the operation and receiver, then installs the appropriate target method handle.

## 7. Guards, Method Handles, and Relinking

A linkage typically consists of two parts:

- **Target method handle:** the actual operation, such as reading a public field or calling a getter.
- **Guard:** the condition under which the target remains valid, such as the receiver belonging to a specific type or satisfying a specific condition.

A linker can return a `GuardedInvocation`, which represents a conditional method handle.

General processing flow:

1. The call site is invoked for the first time and does not yet have a suitable target.
2. The relink mechanism receives the actual arguments and creates a `LinkRequest`.
3. Each `GuardingDynamicLinker` is consulted to find an implementation.
4. A matching linker returns a `GuardedInvocation`.
5. Dynalink installs the target and guard into the call site.
6. Subsequent calls whose receivers satisfy the guard go to the linked target.
7. If a new receiver fails the guard, the call site is relinked to find another target.

The same expression `object.color` can link successively to a public field of class A and a getter of class B. The runtime does not need to generate two different source expressions.

Guards allow reusing a linkage while conditions still hold. Relinking allows the call site to adapt when the receiver's type or characteristics change.

## 8. BeansLinker and Java Objects

`DynamicLinkerFactory` provides `BeansLinker` as the default fallback. As a result, a runtime can access ordinary Java objects without needing a custom linker for every class.

Main capabilities:

- Public fields are exposed as properties.
- Public `getXxx()`, `isXxx()`, and `setXxx()` methods are exposed as property getters/setters.
- Record component accessors are exposed as property getters.
- Java arrays, `List`, and `Map` are accessed through the element namespace.
- Collections, `Map`, and arrays have a `length` property according to the linker's rules.
- Methods can be retrieved through the method namespace and then invoked using `CALL`.
- Constructors can be invoked via `NEW` when using the corresponding `StaticClass` representation.

`BeansLinker` follows ordinary Java rules. If a language's object model has different rules — such as prototypes, dynamic conversions, or multi-argument dispatch — the runtime must provide its own linker.

## 9. Runnable Example: One Property Across Two Java Object Types

This example creates a GET property `color` call site. The call site first reads a public field on `FieldObject`, and then receives a `BeanObject` with a private field and a public getter. The same call site is relinked by Dynalink for the second receiver.

Create the file **DynalinkPropertyDemo.java**:

~~~java
import java.lang.invoke.CallSite;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

import jdk.dynalink.CallSiteDescriptor;
import jdk.dynalink.DynamicLinker;
import jdk.dynalink.DynamicLinkerFactory;
import jdk.dynalink.Operation;
import jdk.dynalink.StandardNamespace;
import jdk.dynalink.StandardOperation;
import jdk.dynalink.support.SimpleRelinkableCallSite;

public class DynalinkPropertyDemo {

    private static final DynamicLinker LINKER =
            new DynamicLinkerFactory().createLinker();

    public static class FieldObject {
        public String color;

        public FieldObject(String color) {
            this.color = color;
        }
    }

    public static class BeanObject {
        private final String color;

        public BeanObject(String color) {
            this.color = color;
        }

        public String getColor() {
            return color;
        }
    }

    public static CallSite bootstrap(
            MethodHandles.Lookup lookup,
            String propertyName,
            MethodType callSiteType) {

        Operation operation = StandardOperation.GET
                .withNamespace(StandardNamespace.PROPERTY)
                .named(propertyName);

        CallSiteDescriptor descriptor =
                new CallSiteDescriptor(lookup, operation, callSiteType);

        return LINKER.link(new SimpleRelinkableCallSite(descriptor));
    }

    public static void main(String[] args) throws Throwable {
        MethodType type =
                MethodType.methodType(Object.class, Object.class);

        MethodHandle getter = bootstrap(
                MethodHandles.lookup(), "color", type).dynamicInvoker();

        Object first = (Object) getter.invokeExact(
                (Object) new FieldObject("red"));

        Object second = (Object) getter.invokeExact(
                (Object) new BeanObject("green"));

        System.out.println("field-backed property = " + first);
        System.out.println("bean-backed property = " + second);
    }
}
~~~

Compile and run with JDK 17:

~~~bash
javac --release 17 -Xlint:all -d out DynalinkPropertyDemo.java
java -cp out DynalinkPropertyDemo
~~~

Exact output:

~~~text
field-backed property = red
bean-backed property = green
~~~

On the first call, `BeansLinker` links the operation to the public field `FieldObject.color`. When the same call site receives `BeanObject`, the guard from the previous linkage no longer matches and Dynalink relinks the operation to `BeanObject.getColor()`.

This example calls the bootstrap method directly to observe the call site in an ordinary Java program. In a runtime that compiles a dynamic language to bytecode, the JVM invokes this bootstrap method when linking an `invokedynamic` instruction. Dynalink does not generate bytecode for the compiler itself.

The example is compatible with Java 9 and later. You can verify baseline API compatibility with:

~~~bash
javac --release 9 -Xlint:all -d out9 DynalinkPropertyDemo.java
~~~

## 10. When Is a Custom GuardingDynamicLinker Needed?

If a language has its own object model, `BeansLinker` may not be sufficient. The runtime can implement `GuardingDynamicLinker` or `TypeBasedGuardingDynamicLinker`.

A custom linker typically needs to:

- Receive a `LinkRequest` to inspect the operation, call site, and current arguments.
- Determine whether the object belongs to the object model managed by the linker.
- Create a method handle that performs the operation.
- Create a guard describing when the method handle remains valid.
- Return a `GuardedInvocation`, or indicate it cannot handle the operation so the next linker can try.
- Use `LinkerServices` when type conversion or method handle composition is needed.

The runtime can configure its language linker as a prioritized linker. Fallback linkers handle operations not recognized by the primary linker or throw an error appropriate for the language.

If multiple language runtimes need interoperability, a runtime can export its linker via `GuardingDynamicLinkerExporter`. `DynamicLinkerFactory` uses `ServiceLoader` and the configured class loader to discover exporters. An object from runtime B passed into runtime A's code can be interpreted by B's linker.

## 11. Dynalink Does Not Replace the Language Runtime

Dynalink handles linking an operation to a method handle. The runtime must still decide:

- The syntax and meaning of source expressions.
- When an access is a property, element, or method.
- Name lookup rules and handling of nonexistent properties.
- Type conversion rules and overload dispatch.
- How the language represents objects, functions, classes, and modules.
- How to generate bytecode or how an interpreter invokes call sites.
- How to report errors to programmers writing in that language.

A language runtime can use Dynalink alongside its own parser, AST, compiler, interpreter, `MethodHandle`, and data structures. Dynalink is the dynamic linking component in that architecture.

## 12. When Should You Use Dynalink?

Dynalink is suitable when:

- Building a language or DSL on the JVM that needs to access objects whose types are only determined at runtime.
- A single source expression can operate on multiple kinds of receivers.
- Method handles need to be cached and call sites relinked when actual types change.
- Interoperability between a custom object model and Java objects is required.
- Unified property, element, method, or constructor operations are needed.

Dynalink is usually unnecessary when:

- A Java application already knows receiver types at compile time.
- Only fixed methods need to be called or known fields read.
- Only a single simple reflection call is needed.
- There is no dynamic dispatch, custom object model, or relinking requirement.

Use Dynalink when the benefits of the call site and linker model outweigh the runtime complexity.

## 13. Common Mistakes

### Confusing Dynalink with invokedynamic

`invokedynamic` is a bytecode call site; Dynalink is a framework that can manage that call site. The JVM does not impose property or element operations on its own.

### Thinking Dynalink is a language or script engine

Dynalink does not provide syntax, a parser, an interpreter, or a compiler. The language runtime must build those components.

### Using only Java reflection and dispatching every call manually

Reflection suffices for a simple operation, but a larger runtime also needs guards, caching, relinking, type conversions, and coordination across multiple object models. Dynalink provides the abstraction for this linking layer.

### Assuming a call site stays bound to one class forever

The receiver can change type. A failing guard causes the call site to relink. Choose an inline cache suitable for the typical number of types encountered.

### Choosing SimpleRelinkableCallSite for polymorphic workloads without measuring

`SimpleRelinkableCallSite` keeps only the most recent linkage. `ChainedCallSite` can hold multiple linkages. Measure the actual receiver distribution and performance.

### Ignoring MethodType

The target method handle must be compatible with the call site type. Mismatched parameter or return types can cause linkage to fail or require conversion through `LinkerServices`.

### Assuming BeansLinker understands custom object models

`BeansLinker` applies Java semantics. A different object model needs a custom `GuardingDynamicLinker` and corresponding conversion rules.

### Assuming Dynalink generates bytecode automatically

Dynalink manages call site linking. The compiler must still emit classes and `invokedynamic` instructions, unless the runtime explicitly creates call sites in an interpreter.

## 14. Checklist

- [ ] Distinguished `invokedynamic`, `MethodHandle`, and Dynalink.
- [ ] Understood that the `jdk.dynalink` module has been available since Java 9.
- [ ] Represented operations using `Operation`, `Namespace`, and `NamedOperation`.
- [ ] Understood the roles of `CallSiteDescriptor` and `RelinkableCallSite`.
- [ ] Understood `DynamicLinkerFactory` and `DynamicLinker`.
- [ ] Understood `GuardedInvocation`, guards, and relinking.
- [ ] Distinguished `SimpleRelinkableCallSite` from `ChainedCallSite`.
- [ ] Learned that `BeansLinker` supports Java fields, JavaBean properties, and collection elements.
- [ ] Identified when a custom `GuardingDynamicLinker` is needed.
- [ ] Checked interoperability via linker exporters if the architecture requires it.
- [ ] Compiled and run the example with Java 9+.

## 15. References

- [Java SE 24 API: Module jdk.dynalink](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.dynalink/module-summary.html)
- [Java SE 24 API: DynamicLinker](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.dynalink/jdk/dynalink/DynamicLinker.html)
- [Java SE 24 API: DynamicLinkerFactory](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.dynalink/jdk/dynalink/DynamicLinkerFactory.html)
- [Java SE 24 API: BeansLinker](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.dynalink/jdk/dynalink/beans/BeansLinker.html)
