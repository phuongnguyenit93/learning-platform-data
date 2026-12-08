# Relationship Between Structural Extension, Mixins, and Inheritance in AOP

> **Scope:** Aspect-Oriented Programming (AOP) knowledge from fundamentals to advanced topics. This lesson clarifies three concepts often used interchangeably: **structural extension / introduction**, **mixin**, and **inheritance**; and distinguishes them from composition, delegation, interface default methods, and proxies. The ability to add interfaces, methods, fields, or parent relationships to existing classes depends on the AOP language/tool model. The Java 17 examples illustrate principles and limits, not the syntax of a specific AOP weaver.

## 1. Why distinguish the three concepts?

A business class initially provides only core operations:

~~~text
Order
  - code
  + code()
  + calculateTotal()
~~~

Later, the system wants `Order`s to be taggable, record trace information, or participate in a new contract. There are at least three design directions:

1. **Inheritance:** defining a subtype that extends an existing parent type.
2. **Mixin:** reusing a group of behaviors across different types, usually without forcing them into a shared inheritance branch.
3. **Structural extension with AOP:** using a corresponding introduction/inter-type declaration mechanism to declare extra members or type relationships for target classes from outside the initial declaration.

All three directions can feel similar at the end point: the object gains an extra API or behavior. Yet **they differ in declaration source, application mechanism, type identity, method resolution order, and state lifecycle**.

The design question is not "how do we add a method?" but: *Who owns the new contract? Does the original object truly become a member of that interface? Where is the behavior installed? What happens when inheritance and extensions collide?*

## 2. Three core definitions

### 2.1. Inheritance

**Inheritance** is the relationship between subtype and supertype defined by the language/type system. In Java, a class can extend one direct parent class and implement multiple interfaces per language rules.

Inheritance can provide:

- Behavior inherited from the superclass.
- Method overriding per dynamic dispatch rules.
- Ability to use the subtype where the supertype is expected when the contract fits.
- Instance state from the superclass and corresponding initialization relationships.

Inheritance does not mean "every existing object automatically receives new code when we declare a subclass." An instance originally belonging to the base class does not turn itself into an instance of the new subclass.

### 2.2. Mixin

**Mixin** is the idea of reusing a piece of functionality across multiple types—such as tagging, auditing, or formatting methods—without necessarily describing a domain "is-a" relationship.

Mixins have many implementations depending on the language:

- Traits or modules with reusable methods.
- Interfaces with `default` methods when language capabilities permit.
- Delegate objects providing behavior.
- An object implementing an interface and sharing logic via composition.
- Structural introduction combining an interface with an implementation/delegate in a supporting AOP system.

**Mixin is a pattern for organizing/reusing behavior**, not by default a syntax, nor does it by default create a new superclass.

### 2.3. Structural extension in AOP

**Structural extension** is changing **the visible structure of a type or object via an intervention system**, rather than merely running advice before/after/around calls.

An introduction mechanism can, depending on the tool:

- Make a target class implement an additional interface.
- Provide one or more introduced methods.
- Provide additional state or delegates for new behavior.
- Add parent/child type relationships within limits supported by the mechanism.
- Change how compile/weave tools see added members.

Never assume every AOP engine has all of these capabilities. An engine with only runtime interception may **not support structural changes**.

## 3. Behavioral AOP and structural AOP differ

**Behavioral advice** adds behavior at join points:

~~~text
Caller -> Before/around/after advice -> Original method
~~~

The method and interface structure seen by callers can remain unchanged. For example, logging before `pay` does not mean the `PaymentService` object automatically implements `Loggable`.

**Structural introduction** aims at a change like:

~~~text
Before:
  class Order { code(); }

After introduction (conceptually):
  Order also supports interface Taggable
  + addTag(String)
  + tags()
~~~

An advice can use the new state after an introduction, yet **advice and introduction are not the same operation**. Advice acts on execution points; introduction acts on the structural/type model or the object's exterior per the mechanism.

## 4. Architecture-level comparison table

| Criterion | Inheritance | Mixin / trait | AOP structural extension |
|---|---|---|---|
| Primary purpose | Subtype relationship and type extension | Behavior reuse | Adding structure outside the target declaration |
| Where declared | Class/interface in source code | Trait/interface/delegate | Aspect or introduction rules |
| Does target need to know the feature? | Usually yes in subtype declaration | Depends on application style | Can reduce direct edits to target |
| Alters type system? | Yes, per language | Yes or no | Possibly, depending on weaving/proxy model |
| Adds instance state? | Via class/subclass | Depends on implementation | Depends on introduction kind |
| Method resolution | Language rules | Trait/default/delegate rules | Tool rules combined with language |
| Name contention | Override/overload | Conflict resolution | Can fail weaving or require precedence/resolution |
| Lifecycle | Follows object class | Follows owner/delegate | Per-target/per-instance/per-proxy depending on model |
| Execution tool | Java compiler/runtime | Compiler/runtime of chosen technique | Corresponding weaver/interceptor/adapter |

Do not equate the "alters type system" cell between a **proxy implementing an interface** and an **original class genuinely woven to implement an interface**.

## 5. Intuitive example: a tagging feature

Suppose several domain objects need operations:

~~~text
Taggable
  + addTag(tag)
  + tags()
~~~

The objects include `Order`, `Invoice`, and `Shipment`; they do not necessarily share a common domain superclass beyond `Object`.

An inheritance solution could create a `TaggedEntity` base class, yet that:

- Pushes tagging into the class hierarchy.
- May conflict with an already-chosen superclass.
- Risks turning the base class into a dumping ground of concerns.
- May force domain classes to depend on tagging infrastructure.

A mixin/delegate solution can let classes share `TagState`/`TagService` without needing the same superclass.

An introduction solution in AOP can declare externally that a group of target classes now supports `Taggable`, if the class-selection and interface/member-addition mechanism permits.

**The same output API does not imply the same type relationship or the same state storage location.**

## 6. Java's type system and single class inheritance

A Java class has only **one direct superclass**. A class can implement multiple interfaces, and interfaces can extend multiple other interfaces.

This affects mixin design:

- A Java class cannot extend two concrete base classes simultaneously.
- An interface `default` method can provide shared behavior, yet cannot hold instance fields the way an ordinary class does.
- If mixin behavior needs state, you must decide where state is stored: in the class, delegate, external map, or weaver-created structure.
- A structural AOP tool must not be understood as "ignoring all validity rules of the Java type system."

If an introduction wants to add a superclass relationship, it must obey **class hierarchy and bytecode constraints**. You cannot arbitrarily combine multiple concrete superclasses like an unconditional mixin.

## 7. Interfaces and mixins are not completely synonymous

An interface expresses a **type contract**. A Java interface can contain abstract methods, `default` methods, `static` methods, and `private` helper methods within language rules.

Mixin is the idea of **sharing implementation**. An interface with only abstract methods creates a contract without supplying shared code; an interface with `default` methods can play a mixin-like role.

Conceptual example:

~~~java
interface Describable {
    String code();

    default String description() {
        return "code=" + code();
    }
}
~~~

This is a valid Java fragment, though not a standalone runnable file.

A class implementing `Describable` must supply `code()`; it can then use the default `description()`. This is **mixin-like behavior in the Java language**, needing no structural weaver and not automatically introducing the interface to classes that do not already implement it.

## 8. Composition/delegation can also look like a mixin

A class can hold a delegate:

~~~text
Order
  has-a TagState
  addTag delegates to TagState.add
~~~

Advantages:

- Clear state owner.
- Delegate tested independently.
- No complex hierarchy needed.
- Easy to choose thread-safety/synchronization.
- Does not depend on bytecode weaving for the method to exist.

Disadvantages may be having to write forwarding methods, edit the target, or wrap the target in an adapter.

In some AOP systems, an introduction can be implemented via a **delegate**. However, this depends on the mechanism; never declare that every introduction equals manual composition.

## 9. Inheritance is a subtype relation, not pasting extra methods

If class `PriorityOrder extends Order`, the relationship:

~~~text
PriorityOrder is-an Order
~~~

carries meaning for overload resolution, subtype checks, and dynamic dispatch.

A `Taggable` mixin applied to `Order` may merely express:

~~~text
Order supports Taggable behavior
~~~

It does not necessarily create a domain relation "TaggedOrder is a sub-branch of Order." A structural introduction can provide interface membership, while whether a new superclass relation exists depends on the tool's capabilities.

**Type relationships should reflect contract meaning**, not merely coding convenience.

## 10. Java 17 Example 1: interface defaults, collisions, and inheritance

This program demonstrates three concrete Java rules:

1. A class implementing two interfaces supplying a `default` method with the same signature must resolve the conflict properly.
2. A subclass can override a method already resolved by its parent class.
3. A concrete method inherited from a superclass takes precedence over a corresponding interface `default` method in the illustrated case.

Save file **InheritanceMixinDemo.java**:

~~~java
public class InheritanceMixinDemo {
    interface LeftLabel {
        default String label() {
            return "LEFT";
        }
    }

    interface RightLabel {
        default String label() {
            return "RIGHT";
        }
    }

    static class Combined implements LeftLabel, RightLabel {
        @Override
        public String label() {
            return LeftLabel.super.label()
                    + "+"
                    + RightLabel.super.label();
        }
    }

    static class Specialized extends Combined {
        @Override
        public String label() {
            return "SPECIAL(" + super.label() + ")";
        }
    }

    static class BaseRecord {
        public String label() {
            return "BASE";
        }
    }

    static class DerivedRecord extends BaseRecord
            implements LeftLabel {
        // BaseRecord.label() already supplies the implementation.
    }

    public static void main(String[] args) {
        Combined combined = new Combined();
        Specialized specialized = new Specialized();
        DerivedRecord derived = new DerivedRecord();

        System.out.println("[combined] " + combined.label());
        System.out.println("[specialized] " + specialized.label());
        System.out.println("[class-wins] " + derived.label());
        System.out.println("[as-interface] "
                + ((LeftLabel) combined).label());
    }
}
~~~

Compile/run with JDK 17:

~~~bash
javac InheritanceMixinDemo.java
java InheritanceMixinDemo
~~~

**Exact stdout:**

~~~text
[combined] LEFT+RIGHT
[specialized] SPECIAL(LEFT+RIGHT)
[class-wins] BASE
[as-interface] LEFT+RIGHT
~~~

### 10.1. `Combined` must resolve the collision

`LeftLabel` and `RightLabel` both provide `label()`. `Combined` explicitly overrides and calls both default implementations via `InterfaceName.super`.

If `Combined` lacked an appropriate override rule, the Java compiler would report a default-method collision. The JVM never arbitrarily chooses the first interface in the `implements` list.

### 10.2. `Specialized` illustrates inheritance and dynamic dispatch

`Specialized` extends `Combined` and overrides `label`. When called on a `Specialized` object, the overridden implementation executes.

These are ordinary Java rules, not weaving or introduction. Having mixin-like behavior from interfaces does not erase subclass dispatch rules.

### 10.3. `BaseRecord` illustrates class-implementation precedence

`DerivedRecord` extends `BaseRecord` and implements `LeftLabel`. `BaseRecord` already provides a concrete `label`; therefore, in this situation, the class's method is used rather than the interface's default `label`.

Do not assume every introduction engine can easily apply a default method to overwrite an existing class method. Intercepting/replacing existing method behavior is a **behavioral advice/override/dispatch** topic distinct from structural addition, with its own conflict rules.

### 10.4. Calling via interface does not change dynamic implementation

When casting `combined` to `LeftLabel` and calling `label()`, the override in `Combined` is still used. The interface contract dictates type usage; dispatch targets the valid runtime implementation.

## 11. This is not yet structural AOP

`InheritanceMixinDemo` uses only features already built into Java source. The classes **declare `implements`/`extends` themselves**; no aspect adds an interface to an already-defined class.

What matters is using the example to understand the **type and conflict-resolution rules** an AOP implementation may have to respect, rather than treating Java default methods as a general introduction language.

To observe the effect of adding an interface outside target source, distinguish **adapter/proxy** from **weaving that genuinely alters class definitions**.

## 12. Introduction can have multiple levels

Conceptual forms of structural extension:

### 12.1. Interface introduction

The tool causes the target class to be seen as implementing a new interface. With full support, code compiled in an introduction-aware environment can invoke the interface's methods per contract.

### 12.2. Method introduction

A new method is added to the target class's structural model. How the compiler, class loader, and reflection see it depends on the weaving approach.

### 12.3. Field/state introduction

New state is organized to support the added behavior. It can attach per instance, to an aspect instance, a delegate, or an external store.

### 12.4. Parent-type introduction

Some AOP systems can alter or declare additional parent-type relationships within defined limits. Validity in the hierarchy must be checked; do not view this as a way to arbitrarily bypass single class inheritance rules.

### 12.5. Delegate-backed introduction

A new exterior is composed from target and delegate. Sometimes callers interact only through a wrapper/proxy; in that case, the original target may **not undergo real structural changes**.

These four/five levels are not automatically supported together by one engine.

## 13. Mixins in AOP are usually contract plus implementation

A typical conceptual design:

~~~text
Target: Order
Interface: Taggable
Implementation source: TagMixinDelegate

Introduction policy:
  target types matching criterion
  expose Taggable
  delegate Taggable methods to a suitable state holder
~~~

The goal is reusing the `Taggable` implementation across many target types without copying methods into each source class.

Points to settle:

- Who creates the delegate?
- One delegate per target, or shared across multiple targets?
- Who destroys or reclaims state?
- Can one target be represented by multiple proxies?
- Do introduced methods dispatch to the target or the delegate?
- Is the interface relationship visible from the original object, proxy, or woven class?
- When multiple introductions collide on a method signature, how are errors/precedence handled?

If left unspecified, a "mixin" can accidentally mix state across objects or cause memory leaks.

## 14. Proxies do not transform the target class

In Java, Dynamic Proxy can create a new object implementing a specified set of interfaces and forwarding calls to an `InvocationHandler`.

Example:

~~~text
Original object: Order
Proxy object:    OrderView + Taggable
                     |
                     +-- OrderView calls delegate to Order
                     +-- Taggable calls use extra state
~~~

Here **the proxy** implements `Taggable`, yet **the original `Order` does not implement `Taggable`**.

This differs from class-level structural weaving that actually causes the target class to be recognized as implementing the new interface.

A runtime interceptor can use a proxy as an "extended exterior," yet must accurately document its limits. Casting the original `Order` to `Taggable` may be invalid; casting the proxy can be valid.

## 15. Java 17 Example 2: proxy adds an interface without weaving the original object

This example uses Java Dynamic Proxy to **simulate an exterior adding `Taggable` behavior**. This is not an automatic structural AOP implementation.

Each proxy has its own `LinkedHashSet` storing tags. Two proxies delegating to the same original `Order` still have separate tag state. This illustrates why **per-proxy state** must not be confused with **per-target state**.

Save file **ProxyMixinDemo.java**:

~~~java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.util.LinkedHashSet;
import java.util.Set;

public class ProxyMixinDemo {
    interface OrderView {
        String code();
    }

    interface Taggable {
        void addTag(String tag);
        String tags();
    }

    static final class Order implements OrderView {
        private final String code;

        Order(String code) {
            this.code = code;
        }

        @Override
        public String code() {
            return code;
        }
    }

    static Object introduce(OrderView target) {
        Set<String> tags = new LinkedHashSet<>();

        InvocationHandler handler = (proxy, method, args) -> {
            Class<?> owner = method.getDeclaringClass();

            if (owner == Taggable.class) {
                if (method.getName().equals("addTag")) {
                    tags.add((String) args[0]);
                    return null;
                }
                if (method.getName().equals("tags")) {
                    return String.join(",", tags);
                }
            }

            if (owner == OrderView.class
                    && method.getName().equals("code")) {
                return target.code();
            }

            if (owner == Object.class) {
                return switch (method.getName()) {
                    case "toString" ->
                            "TaggedView(" + target.code() + ")";
                    case "hashCode" ->
                            System.identityHashCode(proxy);
                    case "equals" -> proxy == args[0];
                    default ->
                            throw new UnsupportedOperationException(
                                    method.toString());
                };
            }

            throw new UnsupportedOperationException(method.toString());
        };

        return Proxy.newProxyInstance(
                OrderView.class.getClassLoader(),
                new Class<?>[] {OrderView.class, Taggable.class},
                handler);
    }

    public static void main(String[] args) {
        Order original = new Order("ORD-7");
        Object proxyOne = introduce(original);
        Object proxyTwo = introduce(original);

        System.out.println("[original] taggable="
                + (((Object) original) instanceof Taggable));
        System.out.println("[proxy] taggable="
                + (proxyOne instanceof Taggable));
        System.out.println("[proxy] sameObject="
                + (proxyOne == proxyTwo));

        Taggable one = (Taggable) proxyOne;
        Taggable two = (Taggable) proxyTwo;
        one.addTag("hot");
        one.addTag("hot");
        one.addTag("review");

        System.out.println("[proxy-one] code="
                + ((OrderView) proxyOne).code());
        System.out.println("[proxy-one] tags=" + one.tags());
        System.out.println("[proxy-two] empty="
                + two.tags().isEmpty());
        System.out.println("[original] code=" + original.code());
    }
}
~~~

Compile and run with JDK 17:

~~~bash
javac ProxyMixinDemo.java
java ProxyMixinDemo
~~~

**Exact stdout:**

~~~text
[original] taggable=false
[proxy] taggable=true
[proxy] sameObject=false
[proxy-one] code=ORD-7
[proxy-one] tags=hot,review
[proxy-two] empty=true
[original] code=ORD-7
~~~

### 15.1. Why is `original` not `Taggable`?

`Order` only declares `implements OrderView`. It is an ordinarily compiled Java class and has not been altered by any weaver. The `Taggable` interface appears **on the proxy object** created by `Proxy.newProxyInstance`.

### 15.2. Why is the proxy `Taggable`?

`newProxyInstance` receives two interfaces: `OrderView` and `Taggable`. The runtime proxy class implements both, so `proxyOne instanceof Taggable` is true.

This only permits casting the **proxy object**; it provides no new cast for the **original object**.

### 15.3. Why do `proxyOne` and `proxyTwo` have different tags?

Each call to `introduce` creates a new `LinkedHashSet` inside the `InvocationHandler` closure. Both proxies point to target code `ORD-7`, yet `Taggable`'s state resides **per-proxy**, not inside `Order`.

If the real requirement is for tags to stay persistently attached to the **target**, the per-proxy design here does not satisfy it: accessing through another proxy misses previously saved tags. Key ownership and state lifetime must be defined at the target level.

### 15.4. Why does `hot` appear only once?

`LinkedHashSet` stores unique elements in insertion order. After calling `addTag("hot")` twice and `"review"` once, the joined string is `hot,review`.

This is a property of the data structure used in the demo, not an inherent rule of mixins.

### 15.5. Intentional limitations of the example

- No code weaving, inter-type compiler, or pointcut selection.
- Does not alter the original `Order` class.
- Dynamic Proxy only builds an exterior based on interfaces.
- `Object` methods are handled with proxy identity semantics in the demo, not an equality rule for all applications.
- `LinkedHashSet` in the handler is unsynchronized and unsafe if the same proxy is modified concurrently by multiple threads.
- The handler switches on explicit method names for the example, not a universal adapter for all overloaded methods.
- Does not cover the full checked-exception mechanism of reflection/proxies; if a handler uses `Method.invoke`, it must handle `InvocationTargetException` and appropriate `throws` contracts.

**Lesson:** a proxy can provide the experience of "an object supporting extra interfaces," yet you must know **which object is extended** and **what state is attached to**.

## 16. True structural weaving differs from proxy wrapping

Suppose an AOP tool with inter-type declarations genuinely weaves into a class:

~~~text
Source declares Order only.
Weaver transforms type model / bytecode.
Resulting Order class can expose added interface/members
within the supported configuration.
~~~

Then differences from a proxy can arise:

- Compatible code can view **instances of the `Order` class** as the new interface.
- Method introductions can be visible in class metadata or reflection depending on weaving.
- Callers do not always need to hold a separate proxy wrapper.
- Semantics of lifecycle and field storage depend on what the weaver added.

However, never say every weaving technique works as above in every phase. **Compile-time, post-compile, and load-time weaving** differ in timing, ability to affect already-compiled callers, instrumentation scope, and class loading.

## 17. Weaving timing affects API visibility

Three conceptual groups can be distinguished:

1. **Compile-time weaving:** source code and aspect rules are combined during the appropriate build step.
2. **Post-compile/binary weaving:** already-compiled class artifacts are transformed before use per the mechanism.
3. **Load-time weaving:** classes are transformed at load time, before the JVM defines the class if the mechanism supports it.

A structural change can affect the caller's **compile-time visible type**. If the caller was compiled without knowing the introduced method, it lacks source-level type checking and direct calls to that method.

Conversely, bytecode woven at the right time can provide runtime interface membership, yet that alone does not make **old source code suddenly sprout calls to the new method**.

Distinguish **API visibility at compile time**, **loaded runtime structure**, and **access mechanisms via proxy/adapter**.

## 18. Binary compatibility and class loading

Structural changes can interact with:

- Classes already loaded by the JVM.
- Multiple class loaders holding different class definitions.
- Module boundaries and access rules.
- Method descriptors/erasure.
- Callers compiled against old versions.
- Serialization contracts or reflection metadata.
- Interface method dispatch and default-method rules.

Do not assume that once the JVM has defined a class, the system can arbitrarily add methods/interfaces to it at any point. JVM class redefine/retransform APIs have **specific limitations**; structure may need to be decided before the class is defined.

Hence, structural AOP is usually more sensitive than pure observation advice to the build/deployment/class-loading environment.

## 19. Casting ability must match object identity

Three cases:

~~~text
1) Subclass object:
   new PriorityOrder() instanceof Order  -> true

2) Proxy implements Taggable:
   proxy instanceof Taggable             -> true
   underlying original may not be Taggable

3) Woven target type implements Taggable:
   actual woven instance may be Taggable
   depending on weaving model and load scope
~~~

You cannot conclude solely from a log saying "introduced `Taggable`" that **every reference to the original object** can be cast to `Taggable`. You must know whether it is just an exterior proxy or a real runtime class change.

This matters when one part of the code uses a proxy while another part holds a direct reference to the target.

## 20. Identity and equality when using mixins/proxies

With inheritance, an object instance has its own identity. With a wrapper/proxy, there are at least **two objects**: original and proxy.

If two proxies represent the same target:

~~~text
proxyOne != proxyTwo (identity)
proxyOne delegates to target X
proxyTwo delegates to target X
~~~

A proxy's `equals`/`hashCode` definition can be:

- Based on the proxy's identity.
- Based on the target's identity.
- Based on the target's business key.
- Based on a custom contract.

Each choice affects `Set`/`Map` caching, context storage, and mixin state. Do not blindly use the target's `equals` as the key for storing state if two targets are **business-equal yet are two distinct objects** whose state must remain separate.

If state should belong to each target instance, **object identity** and lifetime/GC must be clearly designed.

## 21. State ownership: per-instance, per-target, per-proxy, per-type

A mixin may need state:

| State model | Meaning | Risk |
|---|---|---|
| **Per-target instance** | One state per target object | Needs lifecycle tied to target/GC |
| **Per-proxy** | One state per proxy view | Two proxies of one target have different state |
| **Per-aspect singleton** | Scope-wide shared state | Multiple targets/requests mix data |
| **Per-type** | State shared per class/type | Does not hold instance-specific data |
| **Per-invocation** | Temporary state for one call | Does not outlive the call |
| **External keyed store** | State lives in external map/delegate | Keys/equality, retention, concurrency |

Do not put the current `requestId` into a long-lived mixin instance across multiple requests just because it is attached to a target. **Per-target is not per-request**.

An introduction creating a field on the target can have a lifetime tied to the target; a per-proxy delegate has a lifetime tied to the proxy. They are not interchangeable in data design.

## 22. Holding external state can cause memory leaks

If using a static map:

~~~text
Map<Target, MixinState>
~~~

and holding strong references, target objects may never be reclaimed even when the application no longer uses them.

A weak-key map can reduce retention in some designs, yet you must understand `equals`/`hashCode` semantics and ensure **values hold no back-reference to keys** if GC is the goal. Moreover, weak references can be collected at unpredictable times.

An identity map distinguishes object identity, yet still leaks if it holds strong keys. No single map type automatically solves all identity, lifecycle, and concurrency requirements.

If using a real field inside a woven object, state typically lives with the object. If using a proxy, state may live with the proxy. **Determine where state truly resides before choosing cleanup.**

## 23. Concurrency of mixin state

A mixin may be applied to a shared target called simultaneously by multiple threads. If an introduced field or delegate contains a mutable `HashMap`, `ArrayList`, or `LinkedHashSet`, thread safety cannot be assumed.

`ProxyMixinDemo` uses an unsynchronized `LinkedHashSet`. Safe in a sequential demo, it does not prove concurrent `addTag` calls are safe.

Options include:

- Immutable value replacement with proper publication.
- Thread-safe collections if semantics match.
- Narrowly scoped synchronization/locks.
- Atomic state when operations are simple enough.
- Per-invocation state if sharing is unnecessary.
- Thread-confined ownership or an appropriate actor model.

Do not use `synchronized` blindly if cross-cutting code can re-enter the target or invoke other advice, as that easily causes lock-ordering/deadlock issues.

## 24. Method lookup, overriding, and conflict resolution

If an added method has the same name as an existing method, name alone is insufficient to know "who wins."

You must check:

1. Full signature (name and parameter types, method descriptor when inspecting bytecode).
2. Visibility/access of both declarations.
3. Static vs instance method.
4. Whether return-type covariance is valid.
5. Abstract/default/concrete method.
6. Superclass/interface precedence.
7. Generic scope and type erasure.
8. Compiler-generated bridge methods.
9. Conflict rules of the structural AOP tool.
10. Any `final` methods or other unreplaceable constraints.

In Java, overriding an existing method differs from **adding a new method**. An introduction cannot automatically be assumed to have the right to override final methods or arbitrarily overwrite default resolution.

## 25. Two mixins supplying the same member

Suppose there are two mixins:

~~~text
TagMixin:
    label()

AuditMixin:
    label()
~~~

If both are applied to the same target with the same signature, the system can encounter a conflict.

Handling approaches **depend on the language/tool**:

- Report a compile/weave error.
- Require an explicit override/alias declaration.
- Define explicit precedence.
- Change the API into two non-overlapping names/namespaces.
- Use delegate composition and intentional forwarding.

Do not assume "the later-declared aspect always wins" or "the mixin closer to the target always wins." If order affects correctness, there must be real guarantees and tests.

Good design **avoids blurring ownership**: two distinct responsibilities should have two clear interface/method names instead of fighting over one generic method name.

## 26. Overloading differs from overriding

Two methods with the same name but different parameters are **overloaded**. A method in a subtype with a matching signature and valid return/access constraints is an **override**.

A mixin introducing:

~~~text
label()
label(Locale)
~~~

can create an overload. Yet adding `label()` with the same signature as an existing method can be a conflict or an override mechanism depending on rules.

AOP advice selecting method calls via pointcuts can also confuse overloads if the selection expression only matches by name. When performing structural introduction, check **signature contracts and type resolution**, not just the name printed in logs.

## 27. Generics and type erasure

Java generics have **type erasure**; much type-parameter information does not exist as distinct runtime method descriptors.

If an introduction/mixin tries to create methods differing only in generic type arguments that erase to the same descriptor, a name clash can occur.

Conceptual example:

~~~text
process(List<String>)
process(List<Integer>)
~~~

These two signatures cannot be two valid Java overloads based solely on generic arguments because both erase to `List`.

Pay attention to compiler-generated bridge methods in general override relationships. A weaving tool manipulating bytecode must be consistent with these rules; never promise adding arbitrary generic methods without checking collisions.

## 28. Inheritance and substitution

A type-valid subtype is not guaranteed to uphold every **behavioral** assumption. Design should respect substitutability: places expecting a supertype must not have invariants broken by a subtype or introduced behavior.

For instance, an introduction adding `Taggable` to `Order` should express **a contract `Order` genuinely fulfills**. If `addTag` is allowed yet `tags` always returns inconsistent data from another proxy, client expectations can be violated.

Behavioral contracts include:

- Pre/postconditions.
- Object invariants.
- Exception semantics.
- State consistency.
- Thread safety.
- Equality/identity.
- Persistence/serialization if applicable.
- Usability across different references.

Correct-looking structural typing does not guarantee correct behavior.

## 29. Mixins are not multiple class inheritance

Some languages support traits, modules, or multiple inheritance with specific linearization and conflict-resolution rules. Java class inheritance has no multiple concrete class inheritance.

Interface default methods bring a form of code reuse, yet:

- Do not inherit multiple concrete class states.
- Have clear default-method conflict rules.
- Do not automatically introduce interfaces to undeclared targets.
- Do not automatically solve state ownership.
- Do not replace composition for all needs.

Hence calling mixins "multiple inheritance" is only accurate when speaking of a specific language model with matching semantics, not as a universal definition.

## 30. AOP structural introduction and open classes

**Open class** is the idea of allowing declarations or behavior to be added to a class from outside its original module in an organized way.

Structural introduction in AOP can be seen as a form of open-class support in models permitting added members or parent types.

However, "open classes" is a broad design concept. Not every arbitrary runtime monkey-patching system shares the type checking or weaving semantics of structural AOP.

Points to examine:

- Are extensions resolved at compile time or runtime?
- Are they visible from other modules?
- Is there one unified class definition or multiple wrapper views?
- When are method conflicts detected?
- Does reflection metadata reflect them?
- To what degree is binary compatibility guaranteed?

## 31. Designing introductions to avoid over-coupling to targets

A structural aspect may need to select multiple classes:

~~~text
Apply Taggable to:
  Order
  Invoice
  Shipment
~~~

The reuse goal is clear, yet if selection is too broad:

- A class that already implements `Taggable` can collide.
- A new class accidentally receives a domain-inappropriate API.
- An introduced method accidentally collides with a new target method after refactoring.
- A new library version alters the hierarchy, rendering weaving invalid.
- A target from another module falls outside weaving scope.

Choose **meaningful application criteria** and include negative tests: classes that definitely **must not receive the extension**.

## 32. When to choose inheritance?

Inheritance fits when:

- There is a genuine subtype relationship with a clear contract.
- We control the source hierarchy.
- A shared base class does not block other extension needs.
- Superclass and subclass invariants are compatible.
- Extending does not turn the base class into a "god object."

Do not use inheritance just to lump logging, metrics, tagging, and auditing into one base class if they do not share domain essence.

If a feature is optional/cross-cutting, composition or mixins may express it better. If structure must be added to code you cannot or prefer not to edit, structural AOP can fit **when tools and deployment provide solid support**.

## 33. When to choose mixin/delegation?

Mixin/delegation fits when:

- Behavior is reused across many domain types.
- You do not want to force types under one shared concrete superclass.
- A clear interface can be defined.
- State is stored in a reasonable delegate or owner.
- Conflict resolution and thread safety are easy to control.
- Modifying bytecode or the target class's runtime type model is unnecessary.

An adapter/proxy can be the solution when callers are permitted to receive a new wrapper object. Document that **callers must use the wrapper**, and direct target references may lack the extended interface.

## 34. When to choose structural extension with AOP?

Consider it when:

- Multiple target classes need the same contract outside core concerns.
- Target source should not be edited or sits in a controllably extensible module.
- The AOP model has **well-defined structural introductions**.
- Build/deployment can guarantee weaving the right classes.
- Callers need the new type semantically, not just behavior interception.
- Conflicts, constructors/lifetime/state, and class loading have been evaluated.
- Integration tests cover casts, reflection, dispatch, and concurrency.

Do not use structural AOP just because you want to log a method: **behavioral advice** is usually more targeted and simpler.

## 35. Tests must verify which class was actually changed

Valuable test cases:

| Case | Expectation |
|---|---|
| Selected target class | Receives exact extension per model |
| Unselected class | Does not accidentally receive interface/member |
| Proxy attached with interface | Proxy can be cast |
| Original target after proxy wrapping | Cannot automatically be cast |
| Real woven class | Verify runtime interface membership when supported |
| Target already having same-signature method | Conflict/precedence matches specification |
| Two mixins with overlapping member | No dangerous implicit ordering |
| Subclass override | Dispatches per contract |
| Superclass method and interface default | Language rules upheld |
| Multiple proxies for same target | State ownership is right |
| Two equal targets with distinct identity | State is not mixed |
| Multiple threads using shared target | Mixin state does not race |
| Generic erasure collision | No invalid class produced |
| Reflection lookup | Only asserts methods actually present at runtime |
| Caller compiled before weaving | API visibility confirmed |
| Module/class loader boundary | Two same-named classes from different loaders not confused |
| GC/release | Targets not retained via static maps unintentionally |
| Exception from delegate | Does not mask original error or break API |

A unit test of the delegate alone is insufficient to prove structural weaving applied to the right class in a real runtime environment.

## 36. Common errors and fixes

**Error 1 — Equating mixin with inheritance.** Mixin organizes behavior reuse; inheritance has specific subtype semantics. Choose per contract.

**Error 2 — Assuming a proxy modified the original class.** A proxy is another object; distinguish original and proxy references.

**Error 3 — Treating interface default methods as state-bearing mixins.** Interfaces cannot hold arbitrary instance fields; a state owner must be designed.

**Error 4 — Putting all targets' state in a singleton aspect field.** Multiple objects can mix state.

**Error 5 — Using a strong-key map to hold per-target state forever.** Can keep targets alive indefinitely, causing memory leaks.

**Error 6 — Each proxy has its own state while the app expects per-target.** Two wrappers see inconsistent data. Specify scope clearly.

**Error 7 — Ignoring thread safety.** Introduced fields/delegates are still subject to concurrency just like normal fields.

**Error 8 — Two introductions with the same name relying on accidental order.** Use guaranteed naming/overrides/precedence or report conflicts.

**Error 9 — Assuming every AOP engine supports adding methods/fields.** Check exact join-point and introduction capabilities.

**Error 10 — Confusing advice with introduction.** Intercepting calls does not create new type members.

**Error 11 — Treating a successful cast on a proxy as proof the target can be cast.** Test both references.

**Error 12 — Ignoring generic erasure and bridge methods.** Easily causes unexpected collisions/dispatch.

**Error 13 — Changing hierarchy without considering binary compatibility.** Callers and class loaders may use different versions.

**Error 14 — Creating a mixin that breaks subtype invariants.** Type-level interface membership does not guarantee behavioral contract compliance.

**Error 15 — Failing to test negative selection.** Out-of-scope classes may still be unintentionally extended.

## 37. Workflow for analyzing a structural extension

1. Identify the **new contract** to provide.
2. Determine whether the requirement is **behavioral advice** or a **structural API change**.
3. Check whether inheritance reflects a genuine domain relationship.
4. Check whether mixin/delegate can reuse behavior without editing the target.
5. If using AOP introduction, verify to what extent the tool supports interfaces/methods/fields/parents.
6. Identify **which object receives the interface**: real target, woven instance, or proxy view.
7. Identify **state owner**: per-instance, per-target, per-proxy, or per-type.
8. Determine method lookup order, overrides, and conflicts.
9. Check Java inheritance, generic erasure, and access constraints.
10. Check compile-time API visibility against runtime structure.
11. Check class loading, module boundaries, and build/deployment.
12. Define thread safety and release/GC policies.
13. Test casts, reflection, delegate behavior, and negative target selection.
14. Measure overhead and impact on debugging/stack traces.
15. Document conditions under which the extension works and where it does not.

Do not start by hunting for the "fastest syntax to add an interface" before knowing **what the type and state mean at runtime**.

## 38. Self-check exercises

### Question 1. Mixin and superclass

`Order` and `Shipment` need tagging yet belong to two different hierarchies. Must they be placed under a common `TaggableBase` superclass?

**Answer:** No. You can use interface + delegation, default methods where sufficient, or structural introduction if supported by the mechanism.

### Question 2. Proxy and cast

A proxy implements `Taggable`, the original target does not. Can the original target be cast to `Taggable` just because its proxy can?

**Answer:** No. Proxy and target are two objects whose type memberships can differ.

### Question 3. Two default methods

Two interfaces provide the same `default label()`. Can a class implementing both rely on the `implements` order to pick a method?

**Answer:** No. Conflict-resolution rules must be obeyed, such as an explicit override as in the first program.

### Question 4. Superclass and interface

`BaseRecord` has concrete `label`, `DerivedRecord extends BaseRecord implements LeftLabel` which has default `label`. Which method is used in the example?

**Answer:** The method from `BaseRecord`.

### Question 5. Two proxies, same target

`ProxyOne` and `ProxyTwo` are created from one `Order`, yet each handler has its own state. Do tags added to `ProxyOne` automatically appear on `ProxyTwo`?

**Answer:** Not in the illustrative program. State is allocated per-proxy.

### Question 6. Per-target and per-request

A long-lived target service serves many requests. Should `currentRequestId` be stored in a per-target introduced field and treated as request scope?

**Answer:** No. Per-target lifetime can outlive requests, causing data mix-ups and concurrency issues.

### Question 7. Advice and introduction

An advice logs before `calculateTotal`. Does `Order` automatically become a `Loggable` interface?

**Answer:** No. Behavioral advice does not by default change type structure.

### Question 8. Generic overload

Can two overloads `process(List<String>)` and `process(List<Integer>)` be added solely based on generic arguments in Java?

**Answer:** No, because type erasure causes signatures to collide.

### Question 9. Field introduction and GC

A static map has strong keys that are target objects and holds mixin state. What is the risk?

**Answer:** The map can keep targets alive longer than intended and cause memory retention.

### Question 10. Class loading

An app loaded a class before the transformer had a chance to add an interface. Can it be assumed every created object receives the new interface?

**Answer:** No. Examine the weaving phase and JVM/class-redefinition limits.

### Question 11. Adding an existing method

An introduction declares a method with the same signature as a target method. Is the introduction guaranteed to override as the author expects?

**Answer:** No. It may conflict or follow a specific precedence/dispatch depending on the tool; verify the specification.

### Question 12. Choosing a technique

Logging must be attached to every `pay` call without changing the public API. Is structural introduction necessary?

**Answer:** No. Behavioral advice is generally better suited.

### Question 13. Trait and multiple inheritance

Can every mixin in Java be called multiple concrete class inheritance?

**Answer:** No. Java does not allow one class to extend two concrete superclasses; mixin-like behavior via interfaces/delegates has different semantics.

### Question 14. Runtime type identity

Are two classes with the same name loaded by two different class loaders by default the same Java runtime type?

**Answer:** No. Class loader identity is part of runtime type identity; weaving/casting needs the right loader scope.

### Question 15. Interface contract

A target is introduced with `Taggable`, yet the `addTag` and `tags` implementations are inconsistent. Is `instanceof` succeeding enough to confirm a valid design?

**Answer:** No. Behavioral contracts, state consistency, and substitutability must still be tested.

## 39. Final checklist

- [ ] Clearly distinguish inheritance, mixin, introduction, and delegation.
- [ ] Know which object genuinely carries the new interface.
- [ ] Do not confuse proxy surface with class-level weaving.
- [ ] Have defined type and behavioral contracts.
- [ ] Check Java's single-direct-superclass constraint.
- [ ] Have rules to resolve duplicate methods/fields.
- [ ] Determine state lifetime: per-target/per-proxy/per-instance.
- [ ] Do not use singleton state for per-target or per-request data.
- [ ] Consider concurrency and GC retention.
- [ ] Consider binary compatibility and load-time scope.
- [ ] Do not assume every tool supports every introduction.
- [ ] Have positive/negative tests for target selection.
- [ ] Have casting tests on both target and proxy where applicable.
- [ ] Have tests for default-method conflicts, overriding, and generics erasure.
- [ ] Have integration tests against real build/runtime.
- [ ] Document conditions and limits so API users are not misled.

## 40. Summary

**Inheritance** expresses subtype relationships and reuse along a hierarchy. **Mixin** expresses reusing a group of behaviors, implementable via default methods, delegation, traits, or other language mechanisms. **Structural extension in AOP** uses a corresponding introduction mechanism to bring new interfaces, members, or type relationships into target classes' models, if supported by tools.

Distinctions to remember:

- **Adding advice does not mean adding structural APIs.**
- **A proxy implementing an interface does not make the original class implement that interface.**
- **Mixins are not by default multiple concrete class inheritance.**
- **Java default methods have clear conflict/dispatch rules, not arbitrary declaration order.**
- **State ownership determines whether data is shared per-target or per-proxy.**
- **Class loading/weaving phase determines the presence of structural members.**
- **Casting, reflection, method resolution, generics, and binary compatibility must be verified at real runtime.**
- **A type-valid structure must still preserve behavioral contracts and thread safety.**

**The decisive design question:** *Do we want a true subtype relationship, a reusable group of behaviors, or a new API brought into existing classes from outside — and is the caller interacting with the original object, a proxy view, or a woven class?*