# GuardedInvocation and Guard Conditions in Java Dynalink

## 1. What Is GuardedInvocation?

`GuardedInvocation` is a class in the `jdk.dynalink.linker` package of the `jdk.dynalink` module. It represents a `MethodHandle` that is valid only while its linkage conditions remain true.

A `GuardedInvocation` bundles four components:

1. **Invocation**: the `MethodHandle` that performs the linked operation.
2. **Guard**: a `MethodHandle` returning `boolean` to check whether the invocation is suitable for the current arguments.
3. **SwitchPoint**: one or more external linkage invalidation points.
4. **Exception type**: an exception class such that if the invocation throws it, the linkage is considered no longer valid.

The guard, `SwitchPoint`, and exception type can all be omitted. If none of the three are present, the invocation is unconditional: it has no accompanying guard condition or invalidation mechanism.

`GuardedInvocation` is an immutable object. When the invocation, guard, or switch point needs to change, the API creates a new `GuardedInvocation`.

## 2. What Problem Does Dynalink Solve?

Dynalink is a JDK library for dynamically linking high-level operations on objects, such as:

- Reading or writing properties.
- Accessing collection elements.
- Calling functions or methods.
- Selecting methods based on argument types at runtime.
- Performing type conversions according to a language's object model.

These operations are typically represented by `invokedynamic` call sites. Actual object types can change between calls, so call sites must be relinked when the old target is no longer valid.

Dynalink uses `java.lang.invoke`, `MethodHandle`, and `CallSite` to manage linking. `GuardedInvocation` is the result a linker can return to describe the current target along with the condition under which that target remains valid.

The `jdk.dynalink` module was introduced into the JDK in Java 9 and remains present in current JDKs. `GuardedInvocation` is a public API of this module; Nashorn is not required to use it.

In an application using named modules, declare the dependency:

~~~java
module example.app {
    requires jdk.dynalink;
}
~~~

## 3. The Four Components of a GuardedInvocation

### Invocation MethodHandle

The invocation is the `MethodHandle` that performs the actual operation. It must not be `null`.

Example of a handle calling a property-reading method:

~~~java
MethodHandle invocation = lookup.findStatic(
    PropertyLinker.class,
    "readName",
    MethodType.methodType(Object.class, Object.class)
);
~~~

A `MethodHandle` is strongly typed. Its parameter types must match the call site's type after adaptation by the linker.

### Guard MethodHandle

A guard is a `MethodHandle` returning `boolean`:

- `true`: the invocation is suitable for the current arguments.
- `false`: the invocation is unsuitable; the call site needs to run its fallback to handle or relink.

Example of a guard checking whether the receiver is a `String`:

~~~java
private static boolean isString(Object value) {
    return value instanceof String;
}
~~~

The guard must be compatible with the invocation according to the rules of `MethodHandles.guardWithTest`. A guard typically accepts arguments corresponding to the invocation and returns `boolean`.

Guards should be cheap, stable, and side-effect free. If a guard checks the wrong condition, the call site may invoke the wrong implementation or encounter type errors.

### SwitchPoint

A `SwitchPoint` allows another component to invalidate a previously created linkage. It is useful when metadata, configuration, or object structure changes.

~~~java
SwitchPoint switchPoint = new SwitchPoint();

GuardedInvocation guarded =
    new GuardedInvocation(invocation, guard, switchPoint);
~~~

When invalidation is needed:

~~~java
SwitchPoint.invalidateAll(new SwitchPoint[] { switchPoint });
~~~

A `SwitchPoint` only transitions from valid to invalidated; there is no operation to re-enable the same `SwitchPoint`. When state changes again, create a new `SwitchPoint` for the new generation.

If a `GuardedInvocation` has multiple `SwitchPoint`s, invalidating just one `SwitchPoint` renders the linkage invalid.

### Exception Type

A constructor can accept a `Throwable` class. If the invocation throws an exception of the declared type, the linkage is considered no longer valid and the fallback is invoked when the handle has been composed.

~~~java
GuardedInvocation guarded = new GuardedInvocation(
    invocation,
    guard,
    switchPoint,
    ClassCastException.class
);
~~~

This is useful when a rare exception meaningfully indicates that a linkage assumption no longer holds. Do not declare ordinary business exceptions if they do not mean relinking is required.

## 4. Which Constructor Creates GuardedInvocation?

Main constructors:

| Constructor | Purpose |
|---|---|
| `GuardedInvocation(invocation)` | Invocation without guard or invalidation |
| `GuardedInvocation(invocation, guard)` | Invocation with a guard condition |
| `GuardedInvocation(invocation, switchPoint)` | Invocation that can be invalidated by a `SwitchPoint` |
| `GuardedInvocation(invocation, guard, switchPoint)` | Combines a guard and one `SwitchPoint` |
| `GuardedInvocation(invocation, guard, switchPoint, exception)` | Guard, `SwitchPoint`, and exception invalidation |
| `GuardedInvocation(invocation, guard, switchPoints, exception)` | Guard, multiple `SwitchPoint`s, and exception invalidation |

`invocation` must be non-null. `guard` and `switchPoint` can be `null`; the exception type is also optional in the corresponding constructors.

If guard, switch point, and exception are all absent, the invocation is unconditional.

## 5. How Do Guard Conditions Work?

Suppose a call site takes an `Object` argument. A linker finds an optimized implementation for `String`:

~~~text
runtime argument
      |
      v
   guard?
   /    \
 true   false
  |       |
  v       v
invocation fallback
~~~

When the guard returns `true`, the invocation is executed. When the guard returns `false`, the invocation is skipped and the fallback is executed.

Examples:

- Argument is `String`: guard returns `true`, fast path is used.
- Argument is `Integer`: guard returns `false`, fallback is used.
- `SwitchPoint` is invalidated: the old linkage is no longer used, fallback runs.
- Invocation throws the declared exception: fallback handles the invalidation scenario.

The guard only determines whether the invocation is appropriate for the current arguments. It does not replace type checks, access checks, or business logic inside the implementation.

## 6. compose Creates a MethodHandle with a Fallback

`GuardedInvocation.compose(fallback)` combines the invocation, guard, `SwitchPoint`, and exception into a single composite `MethodHandle`:

~~~java
MethodHandle linked = guarded.compose(fallback);
~~~

The fallback must have a type compatible with the invocation. The composite handle invokes:

- The invocation when the guard passes, all `SwitchPoint`s remain valid, and no invalidating exception is thrown.
- The fallback when the guard returns `false`.
- The fallback when a `SwitchPoint` is invalidated.
- The fallback when the invocation throws the declared exception type.

`compose` does not itself modify a `CallSite` or create a new linker. It only produces a composite `MethodHandle`. In real Dynalink usage, the fallback is typically the relink-and-invoke handle provided by the call site to locate a new `GuardedInvocation` and re-execute the operation.

If separate fallbacks are needed for each cause, use the three-argument overload:

~~~java
MethodHandle linked = guarded.compose(
    guardFallback,
    switchpointFallback,
    catchFallback
);
~~~

All three handles must be compatible with the invocation type:

- `guardFallback` runs when the guard returns `false`.
- `switchpointFallback` runs when a `SwitchPoint` is invalidated.
- `catchFallback` runs when exception invalidation occurs.

## 7. Complete Example: Guard, Fast Path, Fallback, and SwitchPoint

The following example creates a `GuardedInvocation` for `String`. When the argument is a `String`, the fast path is called. When the argument is not a `String`, the guard fails and the fallback is called. After the `SwitchPoint` is invalidated, all subsequent calls go through the fallback.

**File GuardedInvocationDemo.java:**

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.SwitchPoint;
import jdk.dynalink.linker.GuardedInvocation;

public class GuardedInvocationDemo {
    private static String fastPath(Object value) {
        return "fast: " + value;
    }

    private static boolean isString(Object value) {
        return value instanceof String;
    }

    private static String fallback(Object value) {
        return "fallback: " + value;
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();
        MethodType callType =
                MethodType.methodType(String.class, Object.class);

        MethodHandle invocation = lookup.findStatic(
                GuardedInvocationDemo.class, "fastPath", callType);
        MethodHandle guard = lookup.findStatic(
                GuardedInvocationDemo.class, "isString",
                MethodType.methodType(boolean.class, Object.class));
        MethodHandle fallback = lookup.findStatic(
                GuardedInvocationDemo.class, "fallback", callType);

        SwitchPoint switchPoint = new SwitchPoint();
        GuardedInvocation guarded =
                new GuardedInvocation(invocation, guard, switchPoint);

        MethodHandle linked = guarded.compose(fallback);

        System.out.println((String) linked.invokeExact((Object) "hello"));
        System.out.println((String) linked.invokeExact((Object) 42));
        System.out.println("invalidated before: "
                + guarded.hasBeenInvalidated());

        SwitchPoint.invalidateAll(new SwitchPoint[] { switchPoint });

        System.out.println("invalidated after: "
                + guarded.hasBeenInvalidated());
        System.out.println((String) linked.invokeExact(
                (Object) "after invalidation"));
    }
}
~~~

Compile and run on JDK 17 or later:

~~~bash
javac --release 17 --add-modules jdk.dynalink -Xlint:all GuardedInvocationDemo.java
java --add-modules jdk.dynalink -cp . GuardedInvocationDemo
~~~

Output:

~~~text
fast: hello
fallback: 42
invalidated before: false
invalidated after: true
fallback: after invalidation
~~~

The first call satisfies the guard and therefore uses `fastPath`. The second call passes an `Integer`, so the guard returns `false` and `fallback` is invoked. After invalidating the `SwitchPoint`, `hasBeenInvalidated()` returns `true` and the subsequent `String` call also goes through `fallback`.

## 8. Where Does GuardingDynamicLinker Create a GuardedInvocation?

In Dynalink, a linker implements `GuardingDynamicLinker` and provides the method:

~~~java
GuardedInvocation getGuardedInvocation(
    LinkRequest linkRequest,
    LinkerServices linkerServices
)
~~~

`LinkRequest` describes the linking request for an operation at a call site. `LinkerServices` provides shared services such as type conversion and calling back into the dynamic linker.

A linker typically performs these steps:

1. Read the operation and argument types from `LinkRequest`.
2. Inspect the current object or receiver.
3. Select a suitable `MethodHandle`.
4. Create a guard describing when that `MethodHandle` remains valid.
5. Optionally add a `SwitchPoint` or exception invalidation.
6. Return the `GuardedInvocation`.

If the linker cannot handle the request, it returns `null` so another linker gets a chance to handle it.

Illustrative code pattern:

~~~java
@Override
public GuardedInvocation getGuardedInvocation(
        LinkRequest request,
        LinkerServices services) throws Exception {

    Object receiver = request.getReceiver();

    if (!(receiver instanceof MyObject)) {
        return null;
    }

    MethodHandle invocation = createInvocation(request, services);
    MethodHandle guard = createReceiverGuard(MyObject.class);

    return new GuardedInvocation(invocation, guard);
}
~~~

This is an illustrative structure; `createInvocation` and `createReceiverGuard` are application-defined helper methods in the linker. A real implementation must produce a `MethodHandle` whose type matches the request's `CallSiteDescriptor`.

## 9. Built-in Guard Helpers in Dynalink

The `jdk.dynalink.linker.support` package provides the `Guards` class for creating common guards:

| API | Meaning |
|---|---|
| `Guards.getClassGuard(clazz)` | Checks that the first argument has the exact class, not accepting subclasses |
| `Guards.getInstanceOfGuard(clazz)` | Checks that the first argument is an instance of the class or a subclass |
| `Guards.getIdentityGuard(object)` | Checks that the reference has the same identity |
| `Guards.isNull()` | Checks that the first argument is `null` |
| `Guards.isNotNull()` | Checks that the first argument is non-null |
| `Guards.isArray(pos, type)` | Checks that the argument at the specified position is an array |
| `Guards.isInstance(clazz, pos, type)` | Creates a guard checking the type at the specified position |
| `Guards.asType(test, type)` | Adapts the guard type while preserving the `boolean` return type |

Example creating a guard checking that the receiver is an instance:

~~~java
MethodHandle guard =
    Guards.getInstanceOfGuard(MyObject.class);
~~~

If an exact class is required, without accepting subclasses:

~~~java
MethodHandle guard =
    Guards.getClassGuard(MyObject.class);
~~~

Choose the right kind of check. An exact-class guard can fit an optimized implementation based on the exact class structure; an instance guard fits when subclasses also obey the same contract.

## 10. Type Adaptation and Transforming GuardedInvocation

`MethodHandle` is statically typed. When an invocation needs to conform to a call site descriptor, `GuardedInvocation` provides transformation methods:

| API | Effect |
|---|---|
| `asType(MethodType)` | Adapts the types of the invocation and guard |
| `asType(CallSiteDescriptor)` | Adapts to the type of the call site descriptor |
| `asType(LinkerServices, MethodType)` | Adapts types using the linker's conversion services |
| `asTypeSafeReturn(LinkerServices, MethodType)` | Adapts the return type using lossless conversion rules |
| `filterArguments(pos, filters)` | Filters arguments of both the invocation and guard |
| `dropArguments(pos, types)` | Adds ignored arguments to both the invocation and guard |
| `addSwitchPoint(point)` | Creates a new `GuardedInvocation` with an added `SwitchPoint` |
| `replaceMethods(invocation, guard)` | Replaces the invocation and guard in a new instance |

When using `asType`, the invocation is adapted per `MethodHandle.asType`. The guard is also adapted to return `boolean` and have the matching number of parameters.

If a language has custom type conversions, prefer the overload accepting `LinkerServices` to leverage the conversion factories managed by Dynalink.

Do not force arbitrary casts just to make a `MethodHandle` match a signature. Ensure conversions respect language semantics and do not cause unintended data loss.

## 11. Invalidation and Relinking

`GuardedInvocation` helps call sites avoid looking up the target on every invocation. While the target remains valid, the linked invocation is used directly.

The linkage needs to be refreshed when:

- The guard returns `false` because the receiver or shape changed.
- A `SwitchPoint` is invalidated because metadata or configuration changed.
- The invocation throws an exception type declared as an invalidating exception.

Fallbacks in a Dynalink system typically invoke the call site's relink mechanism again. The linker finds a new suitable target, creates a new `GuardedInvocation`, and replaces the call site's target.

With `SimpleRelinkableCallSite`, the call site typically remembers the most recent linkage. `ChainedCallSite` can retain multiple valid linkages to support a polymorphic inline cache. These call sites are components of Dynalink; `GuardedInvocation` simply describes one conditional linkage.

`hasBeenInvalidated()` only reports whether a `SwitchPoint` has been invalidated. It does not indicate whether a guard has ever returned `false`, nor is it an aggregate flag for exception invalidation.

## 12. Common Mistakes

- **Using an invocation with the wrong signature:** the `MethodHandle` must conform to the call site type after adaptation.
- **Guard not returning boolean:** the guard must have a `boolean` return type per the `guardWithTest` contract.
- **Guard incompatible with the invocation:** verify arity and parameter types before creating a `GuardedInvocation`.
- **Guard with side effects:** guards may be called multiple times; keep checks pure and cheap.
- **Guard checking insufficient conditions:** an optimized invocation could run with an incompatible receiver.
- **Not having a valid fallback:** `compose` requires a fallback whose type is compatible with the invocation.
- **Confusing a false guard with exception invalidation:** a false guard means the condition does not match; exception invalidation happens when the invocation throws the exact declared exception type.
- **Misunderstanding `hasBeenInvalidated()`:** this method checks `SwitchPoint`s only.
- **Assuming SwitchPoint automatically relinks a call site:** a `SwitchPoint` only invalidates the old linkage; the fallback must perform relinking if the application needs it.
- **Not creating a new SwitchPoint after invalidation:** an invalidated `SwitchPoint` cannot be reactivated.
- **Using an overly broad exception type:** choose only an exception type that truly means the linkage assumption has broken.
- **Not returning `null` when a linker cannot handle a request:** other linkers need a chance to handle it.
- **Assuming `compose` updates a CallSite:** `compose` only produces a composite `MethodHandle`; the call site must install or use that handle.

## 13. Choosing a Mechanism by Scenario

| Need | Mechanism |
|---|---|
| Select implementation by receiver type | Guard `MethodHandle` |
| Check exact class | `Guards.getClassGuard` |
| Accept subclasses | `Guards.getInstanceOfGuard` |
| Check receiver identity | `Guards.getIdentityGuard` |
| Metadata can change independently of arguments | `SwitchPoint` |
| A rare exception indicates the old linkage is no longer valid | Exception type |
| Create an executable handle with fallback | `GuardedInvocation.compose` |
| Convert types according to a dynamic language | `asType(LinkerServices, MethodType)` |
| Transform both invocation and guard simultaneously | `filterArguments` or `dropArguments` |
| System needs to find a new implementation when conditions change | Relink-and-invoke fallback |

## 14. Key Takeaways

`GuardedInvocation` in `jdk.dynalink` encapsulates an invocation `MethodHandle` along with an optional guard, `SwitchPoint`, and exception type. A `true` guard indicates the invocation applies; a `false` guard transfers control to the fallback. `SwitchPoint` allows invalidating the linkage externally, while an exception type lets a specific error trigger the fallback. `compose` creates a composite `MethodHandle` handling fallback paths; in real Dynalink usage, the fallback typically performs call site relinking. Ensure that the invocation, guard, and fallback have compatible signatures, keep guards cheap and accurate, and create a new `SwitchPoint` whenever linkage state changes.

## 15. References

- [GuardedInvocation – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.dynalink/jdk/dynalink/linker/GuardedInvocation.html)
- [Guards – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.dynalink/jdk/dynalink/linker/support/Guards.html)
- [jdk.dynalink – Java SE 25 Module](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.dynalink/module-summary.html)
- [GuardingDynamicLinker – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.dynalink/jdk/dynalink/linker/GuardingDynamicLinker.html)
- [ChainedCallSite – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.dynalink/jdk/dynalink/support/ChainedCallSite.html)
