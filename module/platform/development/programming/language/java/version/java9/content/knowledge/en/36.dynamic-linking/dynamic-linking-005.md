# Relinking When Types or Assumptions Change

In a system using `MethodHandle` and `invokedynamic`, a call site can be optimized for an input type or an assumption about program state. For example, a call might initially receive a `String`, a receiver might always belong to the same class, or the current configuration might select a specific implementation. When the actual type or that assumption changes, the old target may no longer be appropriate. The runtime must then take a fallback path, construct a new appropriate target, and update the call site.

Java provides the building blocks for this in `java.lang.invoke`: `CallSite`, `MutableCallSite`, `VolatileCallSite`, `MethodHandle.asType()`, `SwitchPoint`, and combinators such as `guardWithTest()`. These APIs do not guess the application's relinking logic on their own. The call site designer must determine which assumption is being cached, how to detect invalidation of that assumption, and how to construct the new target.

## 1. CallSite Stores a Target with a Fixed Type

`CallSite` pairs a target `MethodHandle` with a `MethodType`. The type of the call site is determined when the site is created and cannot be changed afterward:

```java
MethodType type = MethodType.methodType(String.class, String.class);
MutableCallSite site = new MutableCallSite(type);
```

In this example, the site accepts a `String` and returns a `String`. Every target installed into the site must have this exact `MethodType`. `setTarget()` does not alter the site's signature; if a target has a different type, setting the target fails with `WrongMethodTypeException`.

This is an important distinction when talking about "types changing": the runtime type of the receiver or data can change while the call site's signature remains stable. If the descriptor of the call site itself must change, a new site with the new `MethodType` must be created. An existing `CallSite` cannot change its `type()`.

## 2. Adapting a Target with `MethodHandle.asType()`

If the site has a stable signature, but a new implementation has a narrower type or different parameter/return types, you can try adapting the target to the site's exact type using `asType()`.

For example, the target has type `(String)String`, while the site uses the general signature `(Object)Object`:

```java
MethodType typedType =
        MethodType.methodType(String.class, String.class);
MethodType siteType =
        MethodType.methodType(Object.class, Object.class);

MethodHandle typedTarget = lookup.findStatic(
        Formatter.class, "render", typedType);
MethodHandle siteTarget = typedTarget.asType(siteType);
```

`asType()` creates a handle adapted to the target signature when the conversions are supported by `MethodHandle`. In this example, the `Object` argument is cast to `String` on invocation, and the `String` result is widened to `Object`. If the caller passes an object that is not a `String`, the call may throw a `ClassCastException` in the adapter.

`asType()` does not convert every type into every other type and does not replace business type checks. If the runtime type can take multiple forms, place a type guard or use a general target with explicit checks. If no valid conversion exists, creating the adapter can fail with `WrongMethodTypeException`.

### `invokedynamic` Signatures Have Their Own Descriptor

For the `invokedynamic` bytecode instruction, the descriptor in the constant pool is the signature of that instruction. The bootstrap method produces a `CallSite` whose type matches the descriptor; the JVM enforces this contract during linking. If the logic must handle multiple runtime types, a general descriptor is usually kept stable while branching/adapting targets internally. When a genuinely different descriptor is needed, that is a different linkage site, not changing the type of an existing site.

## 3. Three Types of CallSite and How to Choose

| Type | Can target change? | How updates are observed |
| --- | --- | --- |
| `ConstantCallSite` | No | Target is fixed after creation |
| `MutableCallSite` | Yes, via `setTarget()` | Other threads may not see the new target immediately; use `syncAll()` to synchronize publication |
| `VolatileCallSite` | Yes, via `setTarget()` | Target accesses have volatile semantics; changes are published under volatile rules |

`ConstantCallSite` is suitable when the target never changes during the site's lifetime. `MutableCallSite` is suitable when the target can change, updates are relatively infrequent, and the application explicitly synchronizes publication. `VolatileCallSite` is suitable when threads need to observe the new target under volatile semantics without calling `syncAll()` after each update.

Do not choose `MutableCallSite` and assume every thread will immediately execute the new target right after `setTarget()`. If multiple threads can invoke the site, use `MutableCallSite.syncAll()` after changing the target to publish the update per the API contract. Synchronizing the target does not switch an already in-progress call to the new implementation; invocations that have already begun may still finish with the old target.

## 4. Invalidating Assumptions with SwitchPoint

`SwitchPoint` represents an assumption that is either still valid or has been invalidated. It is commonly used to guard a fast path built on a condition such as:

- A specific class remains the selected implementation.
- An inheritance hierarchy or dispatch rule has not changed.
- A configuration or schema version is still valid.
- A cache entry or linkage to an implementation has not been replaced.

`switchPoint.guardWithTest(target, fallback)` creates a method handle with the same type as the two input handles. While the switch point remains valid, calls go to `target`; after the switch point is invalidated, calls go to `fallback`.

```java
MethodHandle guarded = switchPoint.guardWithTest(fastTarget, fallbackTarget);
```

When the assumption no longer holds, call:

```java
SwitchPoint.invalidateAll(new SwitchPoint[] { switchPoint });
```

Invalidation is one-way: an invalidated switch point never returns to the valid state. The fallback can inspect the current type/state, build a new target, and update the `MutableCallSite` so subsequent invocations go straight to the new target.

## 5. Common Relinking Workflow

A call site can organize relinking in a cycle:

1. Bootstrap or initialize the site, establishing a stable `MethodType` and initial target.
2. Create a guard for the current assumption, such as the receiver belonging to a class or a switch point still being valid.
3. When the assumption changes, invalidation causes the guard to route to the fallback.
4. The fallback observes the current type/state and builds an appropriate target.
5. The fallback calls `setTarget()` to replace the target of the `MutableCallSite`.
6. Call `MutableCallSite.syncAll()` if other threads need to observe the update.
7. Subsequent invocations use the new target; if the assumption changes again, the system can install a new guard or switch point.

The fallback needs a strategy for when multiple threads enter relinking concurrently. If constructing the target is expensive or not idempotent, coordinate using a lock, atomic state, or a single publication mechanism. If any thread can install a target simultaneously, ensure targets are built from consistent valid state and do not accidentally overwrite a newer version.

## 6. Complete Example: Invalidation Followed by Relinking a MutableCallSite

The following program creates a site with signature `(String)String`. Initially, the site uses a fast path. When the switch point is invalidated, the guard routes the first subsequent invocation to the fallback. The fallback installs a new target into the site and calls `syncAll()`. Later invocations go directly to the new target.

Create the file `DynamicRelinkDemo.java`:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.MutableCallSite;
import java.lang.invoke.SwitchPoint;

public class DynamicRelinkDemo {
    private static final MethodType TYPE =
            MethodType.methodType(String.class, String.class);
    private static final MethodHandle FAST;
    private static final MethodHandle REPLACEMENT;
    private static final MethodHandle RELINK;
    private static final MutableCallSite SITE;
    private static final SwitchPoint ASSUMPTION;

    static {
        try {
            MethodHandles.Lookup lookup = MethodHandles.lookup();
            FAST = lookup.findStatic(DynamicRelinkDemo.class, "fast", TYPE);
            REPLACEMENT = lookup.findStatic(
                    DynamicRelinkDemo.class, "replacement", TYPE);
            RELINK = lookup.findStatic(DynamicRelinkDemo.class, "relink", TYPE);
            SITE = new MutableCallSite(TYPE);
            ASSUMPTION = new SwitchPoint();
            SITE.setTarget(ASSUMPTION.guardWithTest(FAST, RELINK));
        } catch (ReflectiveOperationException ex) {
            throw new ExceptionInInitializerError(ex);
        }
    }

    private static String fast(String value) {
        return "fast:" + value;
    }

    private static String replacement(String value) {
        return "new:" + value;
    }

    private static String relink(String value) throws Throwable {
        SITE.setTarget(REPLACEMENT);
        MutableCallSite.syncAll(new MutableCallSite[] { SITE });
        return (String) REPLACEMENT.invokeExact(value);
    }

    public static void main(String[] args) throws Throwable {
        MethodHandle invoker = SITE.dynamicInvoker();

        String before = (String) invoker.invokeExact("item");
        System.out.println("Before invalidation: " + before);

        SwitchPoint.invalidateAll(new SwitchPoint[] { ASSUMPTION });

        String firstAfter = (String) invoker.invokeExact("item");
        System.out.println("First call after invalidation: " + firstAfter);

        String nextAfter = (String) invoker.invokeExact("item");
        System.out.println("Next call after relinking: " + nextAfter);
    }
}
```

Compile and run with JDK 9 or later:

```bash
javac --release 9 -Xlint:all DynamicRelinkDemo.java
java DynamicRelinkDemo
```

Stdout result:

```text
Before invalidation: fast:item
First call after invalidation: new:item
Next call after relinking: new:item
```

At first, the switch point is still valid so `FAST` is called. After `invalidateAll()`, the guard routes to `RELINK`. The fallback replaces the site's target with `REPLACEMENT` and calls `syncAll()`. The next invocation uses the new target without going through the fallback again.

The example intentionally uses a single thread to make the cycle clear. In a multi-threaded system, multiple invocations may hit the fallback near the time of invalidation; the fallback must be designed to run safely under concurrency. If the new target depends on state that can continue to change, verify the version/assumption before publishing the target to avoid installing a stale target.

## 7. `MutableCallSite.syncAll()` and `VolatileCallSite`

### MutableCallSite

`setTarget()` updates the target of a `MutableCallSite`, but other threads may continue using cached targets. After updating one or more sites, call:

```java
MutableCallSite.syncAll(new MutableCallSite[] { siteA, siteB });
```

This creates a synchronization mechanism to publish the new targets to other threads according to the `MutableCallSite` contract. Multiple sites can be batched into a single `syncAll()` call after batch updates. There is no need to call it after every statement if updates can be grouped before publication.

`syncAll()` is not a mechanism to cancel in-flight invocations and does not remove old targets from stack frames that have already started. It addresses visibility of the new target for invocations occurring after synchronization.

### VolatileCallSite

If the target must be published with volatile semantics whenever it changes, you can use `VolatileCallSite`:

```java
VolatileCallSite site = new VolatileCallSite(type);
site.setTarget(newTarget);
```

A `VolatileCallSite`'s target is read/written with volatile semantics. This is convenient when multiple threads must observe the new target immediately under volatile rules, though it can have higher synchronization overhead than a batch-updated `MutableCallSite`. Measure your actual workload rather than choosing solely on performance assumptions.

## 8. Relinking When Runtime Types Change

Suppose a general site takes `Object`, but has a specialized fast path for `String`. You can keep a stable `MethodType` `(Object)Object`, use a guard to check the receiver/argument type, invoke the specialized target when matched, and fall back when another type appears.

In principle:

```java
MethodType siteType =
        MethodType.methodType(Object.class, Object.class);
MethodHandle stringTarget = /* handle of type (String)String */;
MethodHandle adapted = stringTarget.asType(siteType);
```

The adapter satisfies the call site signature, but it can still throw `ClassCastException` if the caller passes an incompatible object. In a multi-type system, the fallback should classify the actual type and choose the right target instead of blindly casting everything to the specialized target.

If the runtime type changes from class A to class B, a common strategy is to guard a target for A and fall back to a general handler. When the fallback receives B, it builds a target for B and updates the call site. If the system needs to support multiple alternating types, you can build a chain of guards or a type-keyed dispatch cache; be sure to bound cache size and establish an invalidation policy.

Do not confuse runtime types with the site's `MethodType`. Runtime types can change between calls while the site maintains a stable general signature. A site's signature only changes when creating a different site.

## 9. Bootstrap Methods and invokedynamic

With `invokedynamic`, the JVM calls the bootstrap method to link the instruction the first time. The bootstrap method returns a `CallSite`; the site's type must match the instruction's descriptor exactly. `CallSite.dynamicInvoker()` provides a method handle to invoke the site's current target.

The bootstrap can create a `ConstantCallSite` if the linkage never changes, a `MutableCallSite` if the runtime needs to change targets, or a `VolatileCallSite` if volatile visibility is needed for updates. A bootstrap method often prepares guards, caches, or fallbacks right during initial linking.

Changing the target of a `MutableCallSite` is application-managed relinking at the call site level. It does not mean the bootstrap method is automatically invoked again every time the target changes. The bootstrap method is used to establish initial linkage; fallback logic builds and publishes new targets by design.

## 10. Common Mistakes

- **Trying to change `CallSite.type()`:** the site type is fixed from the constructor; create a new site if the descriptor genuinely differs.
- **Installing a target with the wrong type:** the target of `setTarget()` must have a `MethodType` exactly equal to the site's type; use `asType()` when conversion is valid.
- **Assuming `asType()` handles every type:** adapters only perform conversions supported by `MethodHandle`; runtime casts can throw `ClassCastException`.
- **Forgetting `syncAll()` with MutableCallSite:** other threads may not see the new target yet; publish after updating.
- **Treating SwitchPoint like a re-enableable toggle:** invalidation is one-way; create a new switch point for the next assumption generation.
- **Assuming invalidation updates the target automatically:** a switch point only makes the guard choose the fallback; the fallback must construct and install the new target itself if relinking is desired.
- **Thread-unsafe fallback under concurrent execution:** coordinate target construction/publication or make the fallback idempotent.
- **Not checking assumptions before publishing:** a new target can already be stale if state changed during relinking.
- **Confusing relinking with halting in-flight calls:** invocations already started with the old target can still complete.
- **Choosing VolatileCallSite or MutableCallSite by intuition:** decide based on visibility requirements and actual performance measurements.

## 11. Relinking Design Workflow

1. Choose a stable `MethodType` for the call site; identify which runtime types need specialization.
2. List the assumptions that the fast path depends on: receiver class, class hierarchy, configuration, version, or cache entry.
3. Choose `ConstantCallSite`, `MutableCallSite`, or `VolatileCallSite` based on update frequency and visibility requirements.
4. Create targets and guards matching the site's `MethodType`; use `asType()` when adaptation is meaningful and safe.
5. Build a fallback capable of inspecting current assumptions and creating an appropriate target.
6. When an assumption becomes invalid, invalidate the `SwitchPoint` or trigger the corresponding guard/fallback.
7. Publish the new target via `setTarget()`; call `MutableCallSite.syncAll()` when using a mutable site and needing to publish to other threads.
8. Coordinate concurrent fallbacks and guard against publishing a target older than the current state.
9. Test type compatibility, invalidation, concurrent invocations, and coexistence of old and new targets in active invocations.

Relinking is the process of managing targets according to current types and assumptions. `CallSite` holds a fixed signature; `asType()` adapts targets when valid conversions exist; `SwitchPoint` routes calls to fallback when assumptions are invalidated; `MutableCallSite` or `VolatileCallSite` publishes new targets under their respective memory semantics. Designing these steps clearly enables dynamic dispatch to adapt to changing types or states while maintaining the type contract and cross-thread visibility.
