# CallSiteDescriptor, Operation, and CallSite

In Java dynamic linking, the three concepts `CallSiteDescriptor`, `Operation`, and `CallSite` are closely related but serve three distinct roles. The descriptor describes a call point to be linked; `Operation` expresses a language-level action such as reading a property or calling a function; `CallSite` holds the target `MethodHandle` that the JVM will invoke.

In the Dynalink ecosystem, `CallSiteDescriptor` and `Operation` belong to the `jdk.dynalink` module. The foundational `CallSite` belongs to `java.lang.invoke`. Dynalink combines them to turn a dynamic operation into a `MethodHandle` suited to the actual object, and can relink when the object's type changes.

## 1. The Big Picture

Suppose a dynamic language allows writing:

~~~text
value = object.color
~~~

At compile time, the actual type of `object` may be unknown. The runtime can represent this operation with an `invokedynamic` call site:

~~~text
invokedynamic GET:PROPERTY:color (Object)Object
~~~

When the instruction is invoked for the first time, the bootstrap method creates a descriptor and call site and hands them to `DynamicLinker`. The linker finds a `MethodHandle` that can read the `color` property on the actual object type, attaches an appropriate guard condition, and installs that `MethodHandle` as the target.

On subsequent calls:

1. The call site runs the linked target.
2. The guard checks the assumption that the target relies on, typically the receiver type or relevant state.
3. If the guard still holds, the target `MethodHandle` is invoked.
4. If the guard fails or the linkage is invalidated, the call site falls back to the relink mechanism.
5. The linker creates a new `GuardedInvocation` and updates the target.

As a result, a single source expression can work across many object types without knowing every type ahead of time at compile time.

## 2. Distinguishing the Three Concepts

| Component | Package | Responsibility |
|---|---|---|
| `CallSiteDescriptor` | `jdk.dynalink` | Holds the `Lookup`, `Operation`, and `MethodType` of a call point |
| `Operation` | `jdk.dynalink` | Describes a language-level dynamic operation |
| `CallSite` | `java.lang.invoke` | Holds the target `MethodHandle` and provides `dynamicInvoker` |
| `RelinkableCallSite` | `jdk.dynalink` | Adds the protocol for `DynamicLinker` to replace the target when relinking is needed |
| `DynamicLinker` | `jdk.dynalink` | Orchestrates finding a linker and installing the target for the call site |

Do not confuse `CallSiteDescriptor` with `CallSite`. The descriptor is metadata describing a linking request; `CallSite` is the runtime object holding the target `MethodHandle`.

Also do not confuse `Operation` with `MethodHandle`. `Operation` states what the program wants to do, whereas `MethodHandle` is the concrete way to carry out that operation on a given object type.

## 3. CallSiteDescriptor

`CallSiteDescriptor` belongs to the `jdk.dynalink` package. Its main constructor takes three components:

~~~java
new CallSiteDescriptor(lookup, operation, methodType)
~~~

- `Lookup`: the `MethodHandles.Lookup` of the class containing the call point. It carries the access context and lookup privileges granted to the bootstrap method.
- `Operation`: the dynamic operation to perform.
- `MethodType`: the call site signature, consisting of parameter types and return type.

Example:

~~~java
MethodType type = MethodType.methodType(
        Object.class,
        Object.class
);

Operation operation = StandardOperation.GET
        .withNamespace(StandardNamespace.PROPERTY)
        .named("color");

CallSiteDescriptor descriptor =
        new CallSiteDescriptor(
                MethodHandles.lookup(),
                operation,
                type
        );
~~~

Here `MethodType` has the form `(Object)Object`: it takes a receiver of type `Object` and returns `Object`. The property name `color` is already attached to `NamedOperation`, so an extra property name argument does not need to be passed on invocation.

### Descriptors Are Immutable

`CallSiteDescriptor` is designed to be immutable. When you need to change the operation or `MethodType`, the `changeOperation` and `changeMethodType` methods create or locate a different descriptor:

~~~java
CallSiteDescriptor propertyDescriptor =
        descriptor.changeOperation(
                StandardOperation.GET
                        .withNamespace(StandardNamespace.PROPERTY)
                        .named("title")
        );

CallSiteDescriptor newTypeDescriptor =
        descriptor.changeMethodType(
                MethodType.methodType(
                        String.class,
                        Object.class
                )
        );
~~~

These variants do not mutate the original descriptor. Immutability makes descriptors safe to use as descriptive data and comparison keys during linking.

`Lookup` must be obtained from the bootstrap method of the corresponding call site. Do not replace it with a broader-privileged `Lookup` merely to make linking succeed; doing so can unintentionally widen access rights.

## 4. Operation Describes a Dynamic Action

`Operation` is an interface in `jdk.dynalink`. It does not read or write data itself. It describes intent so linkers can choose how to execute it.

Java 9 provides `StandardOperation` with the core operations:

| Operation | Meaning |
|---|---|
| `GET` | Read a value from a namespace |
| `SET` | Write a value into a namespace |
| `CALL` | Invoke a callable object |
| `NEW` | Invoke a constructor |

`StandardOperation.REMOVE` was added in Java 10 and is not an API available in Java 9. When writing code that must run on Java 9, do not reference this constant.

### NamespaceOperation

`GET` and `SET` must be combined with at least one namespace to specify the kind of data space to access. `StandardNamespace` defines three standard namespaces:

- `PROPERTY`: property of an object.
- `ELEMENT`: element in a collection or similar structure.
- `METHOD`: method that can be looked up on an object.

Example:

~~~java
Operation propertyGet =
        StandardOperation.GET.withNamespace(
                StandardNamespace.PROPERTY
        );

Operation elementGet =
        StandardOperation.GET.withNamespace(
                StandardNamespace.ELEMENT
        );

Operation methodGet =
        StandardOperation.GET.withNamespace(
                StandardNamespace.METHOD
        );
~~~

A language can use multiple namespaces in the same operation when source syntax allows one expression to look up multiple kinds of members.

### NamedOperation

`NamedOperation` attaches a fixed name to an operation:

~~~java
Operation getColor = StandardOperation.GET
        .withNamespace(StandardNamespace.PROPERTY)
        .named("color");
~~~

The name `color` is bound to the operation and is no longer a runtime parameter of the call site. Therefore, the signature changes from `(receiver, name) -> value` to `(receiver) -> value`.

`NamedOperation` can also attach a diagnostic name to `CALL` or `NEW`. In that case, the name helps describe the operation in logs or error messages without changing the call site's signature.

## 5. CallSite in java.lang.invoke

`java.lang.invoke.CallSite` is a holder for a `MethodHandle` called the target. Once linked, an `invokedynamic` instruction delegates invocations to the `CallSite`'s current target.

Important methods:

~~~java
MethodType type()
MethodHandle getTarget()
void setTarget(MethodHandle newTarget)
MethodHandle dynamicInvoker()
~~~

`type()` returns the fixed `MethodType` of the call site. The target can be changed on certain call site types, but the new target must have a `MethodType` strictly equal to the initial `MethodType`. Otherwise, `setTarget` throws `WrongMethodTypeException`.

`dynamicInvoker()` returns a `MethodHandle` with the same type as the call site that always calls the current target. When the target changes, callers continue using the same dynamic invoker.

`CallSite` is an abstract class managed by the JDK with three main concrete types: `ConstantCallSite`, `MutableCallSite`, and `VolatileCallSite`.

## 6. Three Kinds of CallSite

| Type | Can target change? | How updates are observed |
|---|---|---|
| `ConstantCallSite` | No | Target is fixed for its entire lifetime |
| `MutableCallSite` | Yes | Similar to a normal variable; may require `syncAll` |
| `VolatileCallSite` | Yes | Target has volatile semantics |

### ConstantCallSite

`ConstantCallSite` is appropriate when the target is already known and does not need relinking:

~~~java
ConstantCallSite site = new ConstantCallSite(target);
~~~

The target is fixed. Calling `setTarget` throws `UnsupportedOperationException`. Because the target never changes, `dynamicInvoker` can return the fixed target directly.

### MutableCallSite

`MutableCallSite` is appropriate when the target needs to change, without requiring every thread to observe updates immediately:

~~~java
MutableCallSite site = new MutableCallSite(initialTarget);
MethodHandle invoker = site.dynamicInvoker();

site.setTarget(newTarget);
MutableCallSite.syncAll(
        new MutableCallSite[] { site }
);
~~~

`setTarget` has semantics similar to writing to a normal variable. Other threads may continue using the old target without proper synchronization.

`syncAll` creates a synchronization point so other threads observe the new target on subsequent reads. It does not roll back calls that have already started with the old target. `setTarget` and `syncAll` generally need to be coordinated under mutual exclusion if multiple threads perform updates.

`syncAll` can incur significant cost; batch multiple call sites into a single call when appropriate.

### VolatileCallSite

`VolatileCallSite` is appropriate when target changes must be observed with volatile semantics:

~~~java
VolatileCallSite site = new VolatileCallSite(initialTarget);
MethodHandle invoker = site.dynamicInvoker();

site.setTarget(newTarget);
~~~

A subsequent target read must observe the latest volatile update under the Java Memory Model. `VolatileCallSite` does not require `syncAll`. In return, strict synchronization between readers and writers can increase overhead compared to `MutableCallSite`.

Choose the call site type based on target update frequency and cross-thread visibility requirements. Do not use `VolatileCallSite` merely to feel safer if the target does not actually need frequent updates or immediate visibility.

## 7. RelinkableCallSite in Dynalink

Dynalink needs the added ability to replace the target when a guard no longer holds. Therefore, a call site managed by `DynamicLinker` must implement the `RelinkableCallSite` interface.

This interface provides the key operations:

- `initialize`: installs the initial `MethodHandle`.
- `getDescriptor`: returns the `CallSiteDescriptor`.
- `relink`: integrates a new `GuardedInvocation` into the target.
- `resetAndRelink`: discards old linkage state as requested and installs a new linkage.

In the support library, `AbstractRelinkableCallSite` extends `MutableCallSite` and implements `RelinkableCallSite`. Thus, `SimpleRelinkableCallSite` and `ChainedCallSite` are both `java.lang.invoke.CallSite` instances and call sites manageable by Dynalink.

Two common implementations:

- `SimpleRelinkableCallSite` uses a monomorphic inline cache: it retains one current linkage and replaces it when encountering a different receiver type.
- `ChainedCallSite` uses a polymorphic inline cache: it can retain a chain of multiple still-valid `GuardedInvocation` instances to support multiple receiver types.

`ChainedCallSite` has a chain length limit and can evict older linkages when the limit is exceeded. The limit can be customized by subclassing according to the API.

## 8. DynamicLinker and the Linking Process

`DynamicLinker` is Dynalink's main orchestrator. Typically, a runtime creates a `DynamicLinker` through `DynamicLinkerFactory`:

~~~java
DynamicLinker linker =
        new DynamicLinkerFactory().createLinker();
~~~

The bootstrap method creates a `CallSiteDescriptor` and a `RelinkableCallSite`, then calls:

~~~java
CallSite site = linker.link(relinkableCallSite);
~~~

`link()` installs an initial `MethodHandle` into the call site to invoke the relink mechanism. When the call site is invoked for the first time, the linker receives the actual arguments and finds a suitable `GuardingDynamicLinker`.

For ordinary Java objects, `DynamicLinkerFactory` provides `BeansLinker` by default to apply Java bean access semantics. If the runtime implements its own object model or custom conversions, the corresponding `GuardingDynamicLinker` can be registered.

### GuardedInvocation

A linker typically returns a `GuardedInvocation`, containing:

- The `MethodHandle` performing the operation.
- A guard verifying the assumptions on which the invocation depends.
- Optionally a `SwitchPoint` to invalidate the linkage when related state changes.
- Optionally an exception declaration acting as an invalidation condition per the API contract.

When a guard no longer holds or a `SwitchPoint` is invalidated, the call site uses its fallback to ask the linker to create a new linkage. Guards allow fast target reuse while assumptions still hold without re-analyzing the operation on every call.

## 9. Illustrative Bootstrap Flow

A minimal bootstrap method might look like this:

~~~java
private static final DynamicLinker LINKER =
        new DynamicLinkerFactory().createLinker();

static CallSite bootstrap(
        MethodHandles.Lookup lookup,
        String name,
        MethodType type) {

    Operation operation = StandardOperation.GET
            .withNamespace(StandardNamespace.PROPERTY)
            .named(name);

    CallSiteDescriptor descriptor =
            new CallSiteDescriptor(
                    lookup,
                    operation,
                    type
            );

    return LINKER.link(
            new SimpleRelinkableCallSite(descriptor)
    );
}
~~~

In actual bytecode, the JVM calls the bootstrap method when linking an `invokedynamic` instruction. The bootstrap receives `Lookup`, the call site name, and `MethodType`. The runtime turns the name into an `Operation`, creates a descriptor, and returns a `CallSite` that the JVM can invoke.

When not using a compiler that emits `invokedynamic` bytecode, an interpreter program can still create a `CallSite` directly and store it in its AST representation or language execution structure.

## 10. Runnable Example with Java 17+

The example below uses default Dynalink to read the `color` property across three different Java object types. A single call site is reused. `SimpleRelinkableCallSite` relinks when the receiver changes type.

Create the file **DynalinkCallSiteDemo.java**:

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

public class DynalinkCallSiteDemo {
    public static class A {
        public String color;

        public A(String color) {
            this.color = color;
        }
    }

    public static class B {
        private final String color;

        public B(String color) {
            this.color = color;
        }

        public String getColor() {
            return color;
        }
    }

    public static class C {
        private final int color;

        public C(int color) {
            this.color = color;
        }

        public int getColor() {
            return color;
        }
    }

    private static final DynamicLinker LINKER =
            new DynamicLinkerFactory().createLinker();

    static CallSite bootstrap(
            MethodHandles.Lookup lookup,
            String propertyName,
            MethodType type) {

        Operation operation = StandardOperation.GET
                .withNamespace(StandardNamespace.PROPERTY)
                .named(propertyName);

        CallSiteDescriptor descriptor =
                new CallSiteDescriptor(lookup, operation, type);

        return LINKER.link(
                new SimpleRelinkableCallSite(descriptor)
        );
    }

    public static void main(String[] args) throws Throwable {
        MethodType type = MethodType.methodType(
                Object.class,
                Object.class
        );

        CallSite site = bootstrap(
                MethodHandles.lookup(),
                "color",
                type
        );

        MethodHandle invoker = site.dynamicInvoker();

        System.out.println(invoker.invokeExact((Object) new A("red")));
        System.out.println(invoker.invokeExact((Object) new B("green")));
        System.out.println(invoker.invokeExact((Object) new C(255)));
    }
}
~~~

Compile and run on JDK 17+:

~~~bash
javac DynalinkCallSiteDemo.java
java DynalinkCallSiteDemo
~~~

Stdout result:

~~~text
red
green
255
~~~

Explanation:

1. `Operation` describes a `GET` action in the `PROPERTY` namespace with the name `color` attached.
2. `MethodType` specifies that the call site takes `Object` and returns `Object`.
3. `CallSiteDescriptor` holds `Lookup`, `Operation`, and `MethodType`.
4. `DynamicLinker` creates the first linkage for receiver `A`.
5. When the receiver becomes `B` and then `C`, the guard of the previous linkage no longer matches; `SimpleRelinkableCallSite` asks the linker to relink.
6. `BeansLinker` locates the public field or matching JavaBean getter and adapts the result to `Object`.

The example was compiled against Java 9 APIs with `javac --release 9` and run on JDK 24.0.2. The demo classes are declared `public` so the default linker can access their public members.

## 11. Example Updating a MutableCallSite

The foundational `CallSite` can be used independently of Dynalink to swap a target `MethodHandle`:

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();
MethodHandle upper = lookup.findVirtual(
        String.class,
        "toUpperCase",
        MethodType.methodType(String.class)
);
MethodHandle lower = lookup.findVirtual(
        String.class,
        "toLowerCase",
        MethodType.methodType(String.class)
);

MutableCallSite site = new MutableCallSite(upper);
MethodHandle invoker = site.dynamicInvoker();

System.out.println((String) invoker.invokeExact("Java"));

site.setTarget(lower);
MutableCallSite.syncAll(
        new MutableCallSite[] { site }
);

System.out.println((String) invoker.invokeExact("Java"));
~~~

Stdout result:

~~~text
JAVA
java
~~~

`dynamicInvoker` is created once, yet each invocation goes through the current target. After `setTarget`, `syncAll` helps other threads adopt the new target according to `MutableCallSite` semantics.

## 12. Common Mistakes

**Confusing CallSiteDescriptor with CallSite:** the descriptor is an immutable description; `CallSite` holds the invocable target `MethodHandle`.

**Using GET or SET without a namespace:** these standard operations require `NamespaceOperation` to specify the property, element, or method namespace.

**Forgetting NamedOperation:** if the property name is fixed, `named("color")` removes the name from the call site's runtime parameters. Without attaching the name, `MethodType` must include the `name` argument.

**Using the wrong MethodType:** the descriptor's `MethodType` must match the call site signature, and any installed target `MethodHandle` must have that exact type.

**Passing a plain CallSite to DynamicLinker:** the linker requires a `RelinkableCallSite`. Use `SimpleRelinkableCallSite`, `ChainedCallSite`, or a custom implementation conforming to the interface.

**Holding a Lookup with overly broad privileges:** the bootstrap should pass the `Lookup` supplied by the JVM. Do not unnecessarily substitute a privileged lookup.

**Assuming the target always stays unchanged:** `DynamicLinker` can relink when a guard fails or a linkage is invalidated.

**Using SimpleRelinkableCallSite for many receivers while expecting all caches to be kept:** `SimpleRelinkableCallSite` is monomorphic. Consider `ChainedCallSite` if the workload has multiple recurring receiver types.

**Confusing MutableCallSite with VolatileCallSite:** `MutableCallSite` does not guarantee other threads see the new target immediately; `VolatileCallSite` has volatile semantics.

**Forgetting syncAll after updating MutableCallSite:** if other threads need to adopt the new target, use `syncAll` or an appropriate synchronization protocol.

**Attempting to change the target of ConstantCallSite:** the target of `ConstantCallSite` cannot be changed; `setTarget` always throws `UnsupportedOperationException`.

## 13. How to Choose

| Need | Choice |
|---|---|
| Represent a dynamic operation such as GET property or CALL | `Operation` |
| Hold `Lookup`, operation, and bootstrap signature | `CallSiteDescriptor` |
| Hold the target `MethodHandle` for `invokedynamic` | `CallSite` |
| Link and automatically relink by receiver | `DynamicLinker` + `RelinkableCallSite` |
| Only need one current linkage | `SimpleRelinkableCallSite` |
| Cache multiple receiver types | `ChainedCallSite` |
| Target never changes | `ConstantCallSite` |
| Target changes, batch synchronization is acceptable | `MutableCallSite` |
| Target changes and volatile visibility is required | `VolatileCallSite` |

Dynalink is best suited when building runtimes for dynamic languages, interpreters, or systems that require runtime dispatch by object type. For ordinary statically typed Java applications, direct method calls are usually simpler.

## 14. Design Checklist

- Clearly distinguish `jdk.dynalink` and `java.lang.invoke`.
- Create `Operation` with the right namespace and operation name.
- Ensure the descriptor's `MethodType` matches the `invokedynamic` signature.
- Pass the proper `Lookup` from the bootstrap method.
- Keep `CallSiteDescriptor` immutable and create a new descriptor when changing the operation/type.
- Use `RelinkableCallSite` when handing a call site to `DynamicLinker`.
- Choose `SimpleRelinkableCallSite` or `ChainedCallSite` according to the typical number of receiver types.
- Verify guards, `SwitchPoint`s, and invalidation conditions in custom linkers.
- Keep the target's `MethodType` stable across all relinks.
- Choose `ConstantCallSite`, `MutableCallSite`, or `VolatileCallSite` based on target update and cross-thread visibility semantics.
- Use `javac --release 9` to verify Java 9 compatibility; do not introduce APIs added in later versions into a Java 9 baseline.

## References

- [jdk.dynalink module — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.dynalink/module-summary.html)
- [DynamicLinker — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.dynalink/jdk/dynalink/DynamicLinker.html)
- [StandardOperation — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.dynalink/jdk/dynalink/StandardOperation.html)
- [CallSite — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/CallSite.html)
- [MutableCallSite — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/MutableCallSite.html)
- [ConstantCallSite — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/ConstantCallSite.html)
