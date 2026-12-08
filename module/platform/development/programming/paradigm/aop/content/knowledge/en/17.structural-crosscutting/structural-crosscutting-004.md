# Access Limits and Name Collisions When Adding Members in Aspect/AOP

In Aspect-Oriented Programming (**AOP**), beyond before/after/around advice, some mechanisms also support **changing type structure** (*structural crosscutting*): adding methods, data fields, constructors, implemented interfaces, or inheritance relationships to existing classes. In models such as AspectJ, this capability is commonly described using **inter-type declarations (ITD)** or *introductions*. Another approach is **mixin via adapter/proxy**, which only exposes added capabilities when going through an adapting object, without necessarily modifying the target class's structure.

The ability to "add members" is powerful, but raises important questions:

1. Does the new member have **access permissions** to `private`, `protected`, package-private, and `public` data of the target class?
2. If the class already has a method/field **with the same name**, or multiple aspects add the same member, who owns that name?
3. If an added interface has a method with a matching signature or multiple `default` methods, how do the compiler/weaver resolve it?
4. If the class uses generics, overloading, inheritance, static members, or final modifiers, are there **signature clash**, erasure, or dispatch-meaning changes?
5. If the class is in another module/package/class loader, is the AOP mechanism actually permitted to **weave or access** the needed member?
6. If it cannot be added safely, should you rename, use a contract interface, adapter, composition, or drop structural intervention?

**Core principle:** AOP does not automatically grant "access to everything," nor does it guarantee two colliding declarations will be safely combined in priority order. **The rules of Java, of bytecode, of the AOP language, and of the weaver/proxy mechanism must each be examined separately.**

This lesson discusses **general Aspect/AOP, from fundamentals to advanced topics**, without tying itself to a specific application framework. Snippets with AspectJ syntax are marked as **illustrative of a language supporting ITD**, not ordinary Java syntax. The runnable Java 17 program in the practice section illustrates **interface mixin via proxy and method collisions**, while clearly stating what a proxy does *not* do.

## 1. Learning objectives

After this lesson, you can:

- Distinguish modifying class structure via **inter-type declaration** from **advice** and from mixins via **adapter/proxy**.
- Understand Java's visibility levels: `public`, `protected`, **package-private**, `private`; avoid interpreting ITD permissions by naive intuition.
- Identify **same-name, same-signature, same-field, overload, inheritance, interface default method, and generic erasure** collisions.
- Explain why **field hiding** is not method overriding, and why a new member does not automatically replace an old member.
- Check `final`, `static`, bridge methods, constructors, and constraints from class/interface contracts.
- Understand limitations of **JPMS modules**, **reflection**, **class-loader identity**, weaving scope, and proxy modes.
- Design member additions with **stable names, clear ownership, and compatibility** as library versions evolve.
- Run a Java 17 example featuring a `default` method conflict, an interface adapter via JDK proxy, and two interfaces with colliding signatures.
- Build a test matrix to catch conflicts at **compile time, weaving time, class loading time, and runtime**.

## 2. Recap: changing behavior differs from changing structure

In AOP, two categories of functionality are easily mixed up:

| Category | Typical impact | Example |
| --- | --- | --- |
| **Behavioral crosscutting** | Selects join points and runs advice | Checking permissions before calling `pay()` |
| **Structural crosscutting** | Adds members or type relationships if language/tool supports it | Adding `traceId()` to `Order` |
| **Adapter/mixin proxy** | Wrapper object exposes an additional interface or behavior | Proxy is both `OrderView` and `Auditable` |
| **Ordinary composition** | One object uses another object via field/interface | `OrderAuditAdapter` holds `Order` |
| **Ordinary inheritance** | Subclassing or extending per Java rules | `AuditedOrder extends Order` if permitted |

**Advice** does not mean the class actually gained a method. An around advice can alter behavior when calling `save()`, but does not allow the Java compiler to accept `order.traceId()` if `order`'s type does not declare that method and no valid introduction mechanism exists.

A **proxy adapter** differs from true ITD: the proxy object can implement a new interface, yet **the original target** does not thereby gain fields/methods in its class file. Anyone holding the original reference still sees the old API. If a weaver modifies type structure per the AOP language's contract, the woven artifact's API can differ from the pre-weaving API.

### 2.1. Three levels of impact to verify

- **Source-level visibility:** which declarations and classpath/modulepath is the compiler compiling against?
- **Bytecode/runtime structure:** does the actually loaded class file have the new field/method/interface?
- **Call-site behavior:** are callers invoking through the expected proxy, adapter, or woven class?

A program succeeding with a special IDE plugin does not guarantee it **compiles with plain `javac`**, or that the final deployment artifact contains the introductions.

## 3. What do inter-type declarations and mixins actually do?

An AOP language supporting ITD can allow declaring outside a target class that the class has additional members or type relationships. Conceptual model:

```text
Original class:
  Order { id(), total() }

Structural aspect / introduction:
  Order implements Auditable
  Order.auditTag()

Woven result (conceptually):
  Order { id(), total(), auditTag() }
  Order is assignable to Auditable
```

This is a conceptual diagram. How bytecode is generated, access permissions, bridge/synthetic method names, and weaving time depend on the tool.

If replaced with a proxy:

```text
Order target { id(), total() }
       |
       v
Adapter/Proxy implements OrderView, Auditable
       |
       +--> calls target.id(), target.total()
       +--> implements auditTag() itself
```

Target `Order` does not necessarily implement `Auditable`. **Only the proxy** may carry the new interface; `order instanceof Auditable` can remain false while `proxy instanceof Auditable` is true.

### 3.1. Not every AOP suite permits structural introduction

Some tools only support **method execution interception** or a limited set of join points; they cannot add fields, constructors, or modify the class hierarchy. Some tools allow **`declare parents`**, some only allow **adding interfaces via proxy**, and some support nothing beyond advice.

Before designing, verify actual capabilities: **AOP language**, weaving time, target class kind, bytecode format, JDK version, loader/module restrictions, and which components are woven.

## 4. Access limits in Java

Four common member access control levels:

| Modifier | Same declaring class | Same package | Subclass in different package | Non-inheriting code in different package |
| --- | --- | --- | --- | --- |
| `public` | Yes | Yes | Yes | Yes, if class/package/module also grants access |
| `protected` | Yes | Yes | Yes per Java subclass and qualifier rules | No |
| No modifier (**package-private**) | Yes | Yes per matching runtime/compiler package | Not merely because it is a different-package subclass | No |
| `private` | Yes within private/nestmate rules in Java | Not merely because same package | Not merely because of inheritance | No |

This is a **summary**: a `public` member in a class cannot be accessed where **the declaring class is inaccessible**, and strong modules can restrict linking classes/packages across module boundaries. For `protected` in another package, Java also regulates **the type of expression used as the receiver** for instance members; it cannot be simplified to "subclasses anywhere can call it on any instance."

### 4.1. `private` does not become public because of an aspect

If a class has:

```java
public class Account {
    private long balance;
    public long balance() { return balance; }
}
```

External code **does not automatically gain permission** to read `balance` just because it resides in an aspect. An AOP language with **special privileged mechanisms**, or a weaver able to insert accessor methods, may offer specific capabilities — yet that is an **extension contract of the language/tool**, not standard Java rules.

At the design level, prefer **stable public or package-facing APIs** aligned with permissions. Do not bring in ITD just to break encapsulation of a class you do not own, especially when it holds sensitive data.

### 4.2. `protected` has receiver rules

Suppose a subclass in another package inherits a protected method. Access can be valid on `this` or a receiver of an appropriate subclass type, but is not automatically valid on an expression of an arbitrary base type. Aspect/ITD code may be compiled in a context different from the subclass's context, so do not over-infer from the modifier name.

### 4.3. Package-private depends on package/module and loader boundaries

Two classes with identical literal package names are not guaranteed to have package-private access to each other at runtime if loaded under **different class loaders**. On the JVM, runtime package identity involves **package name and defining class loader**, and JPMS adds rules regarding named modules and encapsulation.

Hence, an introduction/proxy on a class in another loader can fail due to **inaccessible type**, linkage checks, or module rules, even when the author sees identical package names.

### 4.4. Visibility of *added* members

An ITD creating a `public` method carries public API significance on the woven artifact, while a `private`/package-private method has narrow usage scope per tool semantics. Do not assume a private member "added to the target" follows the exact lexical rules of code declared directly inside the target; AOP compilers can enforce distinct rules on **who owns, who sees, and in what context the body is compiled**.

## 5. Interface `public` is an un-downgradable contract

Abstract methods of a Java interface are normally **public**. If a class or ITD is used to satisfy an interface:

```java
interface Identifiable {
    String id();
}
```

then the corresponding implementation must be publicly accessible per the interface contract. You cannot implement it with a `private String id()` or package-private method and expect the compiler to accept it as a valid implementation.

A common mistake is when a class already has a package-private `String id()`, and then an aspect "introduces" `implements Identifiable`. Having a method **with matching name and parameters** but lacking visibility does not automatically fulfill the interface validly. There must be an implementation with the proper signature/access, per what the technology allows.

## 6. Name collisions: classifying accurately

Having the same name is not enough to conclude an error. Check:

1. Is the member a **field, method, constructor, nested type, or interface**?
2. Same name in the **same class** or inherited from a superclass/interface?
3. For methods: same **parameter types** after erasure, and are return types compatible?
4. Is the member **instance** or **static**?
5. Are accessibility and overriding/hiding valid?
6. Was the member already in the original class or introduced by **multiple different aspects**?
7. Does compilation/weaving generate **synthetic or bridge methods**?
8. Are there multiple **`default` methods** with the same signature?
9. Did a newer library/artifact version add a member colliding with an old introduction?

| Situation | Risk | Direction to handle |
| --- | --- | --- |
| Two ITDs both add `auditTag()` to one target | Contention over the same signature | Pick one owner, change API, drop one introduction |
| Original class already has `auditTag()` | Unexpected change/override/hiding or rejection | Respect original member and check precedence/collision rules |
| ITD adds `id(String)`, class has `id()` | May simply be a valid overload | Evaluate ambiguity and binary compatibility |
| Two methods differ only in generic type arguments, same erasure | Name clash | Rename/design a different type-safe API |
| Two interfaces have `default label()` | No unique default | Class must explicitly resolve per Java rules |
| Same-named field in parent/child class | Field hiding, no dynamic dispatch | Use contracted accessors instead of relying on field names |
| Interface needs public method, class only has package-private method | Contract not satisfied | Add a valid public implementation |
| Static and instance methods with same signature | Static hiding cannot be treated as instance overriding | Change design/names |
| Attempt to override a `final` method | Invalid | Switch to composition or a different API |
| Proxy adds interface with duplicate signature | Handler cannot distinguish views by `Method` | Establish a unified behavior |

**Configuring aspect ordering is not a way to "resolve" all member duplicates.** Behavioral advice ordering/precedence **differs** from declaration collision rules in the type system.

## 7. Method signatures, overloading, and erasure collisions

In Java, two methods can validly overload when their **parameter type lists** differ. However, differing only in **return type** does not create a valid overload:

```java
// INTENTIONALLY DOES NOT COMPILE: cannot overload solely by return type.
int size() { return 1; }
String size() { return "one"; }
```

These are two hypothetical methods placed in the same class. An ITD adding a method with the same name/parameters but a different return type to a class that already has that member can also be invalid or cause a collision per tool rules; never assume "the compiler chooses from the return context."

### 7.1. Generic erasure causes name clashes

The snippet below **intentionally does not compile**:

```java
import java.util.List;

class ErasureClash {
    void inspect(List<String> values) {}
    void inspect(List<Integer> values) {}
}
```

After *type erasure*, both have parameter type `List`, so two overloads cannot be created solely from type arguments `String` and `Integer`. If an aspect adds `inspect(List<Integer>)` to a class that already has `inspect(List<String>)`, account for **erasure and any bridge/synthetic methods that may be generated**, not just the source generic signature.

### 7.2. Covariant returns and overriding

An override can narrow the **reference return type** per covariant return rules:

```java
class Base {
    Number value() { return 1; }
}
class Child extends Base {
    @Override Integer value() { return 2; }
}
```

This is an illustrative Java snippet. Return types cannot be changed arbitrarily: for instance, `String` is not a subtype of `Number`. When the compiler generates a **bridge method**, bytecode can contain an extra member to preserve compatibility. A weaver/ITD must handle conflicts at the bytecode and type-system levels, not merely at the surface source signature.

### 7.3. Varargs and arrays

In Java, `String...` is varargs parameter syntax backed by `String[]`. If a method `log(String[])` already exists, you cannot introduce a method `log(String...)` into the same class and treat it as a distinct overload. Representations that look different in source still share the **same descriptor**.

## 8. Field hiding is not method overriding

Field resolution in Java differs from virtual method dispatch. Example:

```java
class Parent {
    public String label = "parent";
    public String label() { return "parent-method"; }
}
class Child extends Parent {
    public String label = "child";
    @Override public String label() { return "child-method"; }
}
```

This is an illustrative snippet. If `Parent p = new Child()`, the expression `p.label` references `Parent`'s field according to the **compile-time type of the expression**, whereas `p.label()` calls `Child`'s overridden method via dynamic dispatch.

Therefore, when ITD adds a **field with the same name as an inherited field**, do not treat it as "state overriding." It can **hide** a field and create two separate storage locations on one object. That easily leads to advice reading one value while business code reads another.

### 8.1. Field and method names can coincide

Java allows a field and a method to share the same name in a class in valid forms, because access syntax contexts differ (`obj.value` vs `obj.value()`). However, that **does not make the API design easy to understand**; an ITD adding a method with the same name as a field can confuse readers about intent.

Added names should describe the **contract** and avoid existing members rather than exploiting every legal loophole of syntax.

### 8.2. Static hiding and `final` restrictions

A static method is not overridden in the dynamic-dispatch sense of instance methods; it has its own **hiding** mechanism. A `final` method cannot be overridden in standard Java. A `final` class cannot be subclassed, though an adapter or interface proxy can be built alongside it.

With ITD/weaving, the ability to modify structure or add new methods to a final class **depends on the tool**; do not infer from that permission to override final methods or violate bytecode constraints. When dealing with final/binary libraries, always verify tool support rather than guessing.

## 9. Multiple interfaces and `default` method collisions

Java allows interfaces to declare `default` methods. If a class implements **two independent interfaces with the same default signature**, Java cannot silently pick one branch. The class must supply a resolving override.

Example:

```java
interface Left {
    default String label() { return "left"; }
}
interface Right {
    default String label() { return "right"; }
}
final class Combined implements Left, Right {
    @Override public String label() {
        return Left.super.label() + "+" + Right.super.label();
    }
}
```

This snippet can compile when placed inside the right file/class or valid top-level package-private classes. The overridden method expresses the **class owner's explicit decision**. An introduction making a class implement an extra interface with a default method can cause **new collisions** to appear, even if the class source did not change.

### 9.1. Rules to remember

- A **valid class method** normally takes precedence over a corresponding interface default per Java rules.
- Two defaults from interfaces with no priority relationship can force the class to resolve via an override.
- An abstract method from another interface can affect inheritance rules and cause compile errors if the class does not yet satisfy the contract.
- When an introduction adds multiple interfaces, check the **entire inherited member set**, not just the methods of the newly added interface.
- If an interface evolves from library version A to B and adds a new default method, previously valid source may encounter conflicts or changed dispatch on rebuild.

Do not try to solve default collisions merely by "which aspect runs first," because this is a **type/interface contract** issue, not advice execution order.

## 10. AspectJ-specific structural introduction syntax

The example illustrates **AspectJ syntax** only, not standard Java; it requires a compiler/weaver that understands this language and the corresponding target class/interface:

```java
// File: TagIntroduction.aj (AspectJ language illustration)
// Assume demo.Order exists, and demo.TraceTag is an interface
// with method: String traceTag();

public aspect TagIntroduction {
    declare parents: demo.Order implements demo.TraceTag;

    public String demo.Order.traceTag() {
        return "tagged";
    }
}
```

Idea: the `declare parents` part adds the interface-implementation relationship for the target, while the **inter-type method** provides the `traceTag()` implementation on the applied class per tool capabilities.

This code is **not standalone runnable** with `javac`; executing it requires the target classes, corresponding interfaces, and the right AspectJ toolchain. Do not cite this example as proof that every weaver or proxy has the authority to alter a class's `implements` relationships.

### 10.1. Conflict example *not meant for compilation*

Suppose two aspects both want to introduce a method with the same signature:

```java
// Two declarations DESCRIBING A CONFLICT (do not combine to compile).
public String demo.Order.traceTag() { return "A"; }
public String demo.Order.traceTag() { return "B"; }
```

You cannot design an API expecting "the weaver will pick B because it runs later." The technology may report a conflict, enforce restrictive precedence rules, or limit introductions based on class hierarchy. Rely on documentation and testing for your specific **toolchain/version**, and fix the design so **one owner** is responsible for each member.

### 10.2. Private inter-type state

An ITD can introduce private state in supporting models. Yet **where** that field is declared, who can read it, which synthetic helper methods/fields the compiler generates, and object lifetime all require verification against actual AspectJ/weaver rules.

An introduced `private` field does not mean arbitrary Java source in the target can access it like a field written directly in the target. Conversely, a privileged aspect in a supporting technology may have special access, yet that mechanism should not become an **implicit dependency on internals** of an unowned library.

## 11. JPMS, reflection, and class-loader boundaries

Since Java 9, the **Java Platform Module System (JPMS)** adds encapsulation boundaries. A module can **`exports`** a package so other modules' code can access public types, while **`opens`** permits certain forms of reflection to access non-public members. The two concepts have different purposes and effects.

A program using reflection might try:

```java
field.setAccessible(true);
```

However, in a strong-module environment, that operation can fail—for instance with `InaccessibleObjectException`—if the package/module does not grant appropriate deep reflection. Nor is there any rule that adding an option to open a package will automatically resolve all ITD conflicts or authorize every form of bytecode rewriting.

### 11.1. Distinguishing `exports` and `opens`

| Goal | Requirement to check |
| --- | --- |
| Code in another module calls public API | `exports`, module readability, accessibility |
| Reflection to non-public member | `opens`/deep-reflection permission where applicable |
| Adding members via weaving | Tool support for modules/class loading and bytecode structure |
| Proxy implements non-public interface | Package/module and interface-list constraints of JDK Proxy |
| Loading same-named class from two loaders | Runtime type identity and cast/linkage |
| Hot-reloading a library | Whether caches/proxies/weavers retain old class loaders |

**Two `Class` objects with the same binary name belonging to different defining class loaders can be two distinct runtime types.** A method signature on an object from loader A does not automatically satisfy an identically named interface from loader B.

### 11.2. Do not use `setAccessible` as a default design

Opening private access via reflection can cause module errors, hinder maintainability, and weaken encapsulation. To add state-reading behavior, prefer a **minimal public API** or coordinate across modules through stable interfaces. Only use special access privileges when justified with an explicit support contract.

## 12. Runnable Java 17: mixin proxy and method collisions

The following program uses no AOP compiler. It illustrates three situations:

1. **Two default methods with matching signatures** resolved by an explicit override.
2. **JDK dynamic proxy** adding an observation interface onto **the proxy object**, without modifying the original target class.
3. **Two interfaces declaring the same method signature** on one proxy: the handler cannot tell which reference type the call came through solely from `Method.getDeclaringClass()`; JDK Proxy passes a `Method` belonging to the priority interface in the list when methods overlap.

Put everything in the file `StructuralMixinDemo.java`:

```java
import java.lang.reflect.Proxy;

public class StructuralMixinDemo {
    public interface Named {
        String name();
    }

    public interface AuditTag {
        String auditTag();
    }

    public static final class Order implements Named {
        private final String id;

        public Order(String id) {
            this.id = id;
        }

        @Override
        public String name() {
            return "order-" + id;
        }
    }

    public interface Left {
        default String label() {
            return "left";
        }
    }

    public interface Right {
        default String label() {
            return "right";
        }
    }

    public static final class Combined implements Left, Right {
        @Override
        public String label() {
            return Left.super.label() + "+" + Right.super.label();
        }
    }

    public interface FirstCode {
        String code();
    }

    public interface SecondCode {
        String code();
    }

    static Object adapt(Order target) {
        return Proxy.newProxyInstance(
                StructuralMixinDemo.class.getClassLoader(),
                new Class<?>[] { Named.class, AuditTag.class },
                (proxy, method, args) -> {
                    if (method.getName().equals("name")
                            && method.getParameterCount() == 0) {
                        return target.name();
                    }
                    if (method.getName().equals("auditTag")
                            && method.getParameterCount() == 0) {
                        return "audit:" + target.name();
                    }
                    if (method.getName().equals("toString")
                            && method.getParameterCount() == 0) {
                        return "AugmentedOrder";
                    }
                    throw new UnsupportedOperationException(
                            method.getName());
                });
    }

    static Object duplicateMethods() {
        return Proxy.newProxyInstance(
                StructuralMixinDemo.class.getClassLoader(),
                new Class<?>[] { FirstCode.class, SecondCode.class },
                (proxy, method, args) ->
                        method.getDeclaringClass().getSimpleName());
    }

    public static void main(String[] args) {
        Order target = new Order("7");
        Object adapted = adapt(target);

        System.out.println("DOMAIN " + target.name());
        System.out.println("MIXIN_NAME " + ((Named) adapted).name());
        System.out.println("MIXIN_TAG " + ((AuditTag) adapted).auditTag());
        System.out.println("TARGET_TAG "
                + AuditTag.class.isInstance(target));
        System.out.println("PROXY_TAG " + (adapted instanceof AuditTag));
        System.out.println("DEFAULT " + new Combined().label());

        Object duplicate = duplicateMethods();
        System.out.println("DUP_FIRST "
                + ((FirstCode) duplicate).code());
        System.out.println("DUP_SECOND "
                + ((SecondCode) duplicate).code());
    }
}
```

Compile and run with Java 17 or higher:

```bash
javac -encoding UTF-8 StructuralMixinDemo.java
java StructuralMixinDemo
```

Exact expected stdout:

```text
DOMAIN order-7
MIXIN_NAME order-7
MIXIN_TAG audit:order-7
TARGET_TAG false
PROXY_TAG true
DEFAULT left+right
DUP_FIRST FirstCode
DUP_SECOND FirstCode
```

### 12.1. Why does the target still lack `AuditTag`?

`adapt(target)` creates **another proxy object** implementing `Named` and `AuditTag`. The invocation handler delegates `name()` to the target and supplies `auditTag()` itself. Because the original `Order` class **does not implement `AuditTag`**, `TARGET_TAG false` is right; only the proxy object prints `PROXY_TAG true`.

**Do not conclude that proxy-based AOP "added a method to the `Order` class."** It creates another view/adapter. Anyone holding the original target still cannot call `target.auditTag()` at Java compile time.

### 12.2. Why does `Combined` need an override?

`Left` and `Right` both supply `default String label()`. Class `Combined` cannot silently pick one of the two. It overrides and chooses to combine `Left.super.label()` with `Right.super.label()`, producing `left+right`.

An introduction adding an interface with a default method to a class that already has another interface must account for similar conflicts.

### 12.3. Why do both reference types receive `FirstCode`?

Both interfaces `FirstCode` and `SecondCode` declare `String code()`. The proxy executes one implementation for overlapping signatures; when the handler receives `Method`, it has no information that "the caller cast to `SecondCode` before calling." In JDK Proxy, the `Method` for duplicate signatures is chosen per the rule for **the interface appearing first** in the proxy's interface list.

Because `FirstCode.class` precedes `SecondCode.class`, the handler returns `"FirstCode"` for both calls. This is why you **must not use `getDeclaringClass()` to decide different permissions/meanings for two views sharing the same signature on one proxy**.

### 12.4. Limitations and safety of the example

- The proxy here only supports the two methods `name()` and `auditTag()` plus `toString()` in the handler; any other method (such as `equals`, `hashCode`) intentionally has no handling policy. **Do not use as an incomplete production adapter**.
- Because all selected interfaces are public, the example avoids special handling for package-private interfaces from multiple packages/modules.
- The example has no ITD, does not alter bytecode, and does not open `private` access on the target; `id` is used internally only via `name()`.
- No fields are added to `Order`; if per-proxy state is needed, the handler/coordinator must manage its lifecycle, concurrency, and cleanup.
- If two interfaces share a name/parameters with incompatible return types, JDK Proxy has creation restrictions and may throw an error; the demo program uses the same `String` for deterministic output.
- Callers must actually use the **proxy instance**, not the original target, for the additions to be present.

## 13. Controlling names and compatibility during upgrades

Suppose the `Order` library in version 1 lacks `auditTag()`. An aspect successfully introduces that method. In version 2, the library author **adds** `auditTag()` themselves with the same signature or a different meaning. Now there is a risk of source, bytecode, or semantic conflict.

To avoid this:

1. Prefer adding **interfaces with dedicated ownership** and distinctive method names, such as `AuditTraceView.traceTag()`, rather than generic names like `getId`, `status`, `save`.
2. Publish the **API contract**: who owns it, whether names/types may change, return/throw guarantees, and thread safety.
3. Check **collisions across the entire class hierarchy**, including inherited members.
4. Check **generics erasure, overloads, bridge methods**, and static/instance.
5. Include **binary compatibility tests** on woven artifacts, not just unit tests on source.
6. Evaluate results when libraries upgrade: do new members on the target collide with existing introductions?
7. Do not leak a "public synthetic feature" that other modules accidentally depend on as an API before committing to maintain it.
8. When you need to avoid changing the target's API, prefer **composition or adapters**.

### 13.1. Binary compatibility does not equal source compatibility

A woven class gaining methods and interfaces can alter reflection results, dispatch, and `instanceof` checks. Callers compiled against the introduced API may require an **appropriately woven** artifact at runtime. If runtime loads an unwoven version, `NoSuchMethodError`, `ClassCastException`, or other linking errors can occur depending on usage.

Do not judge by running a `javac` command on unwoven classes and concluding introductions are useless. Conversely, do not take one woven artifact as proof that every classpath/modulepath environment sees the same API.

## 14. Inheritance, constructors, and target structure constraints

An introduction can target classes or interfaces per the tool model, yet the following cases require caution:

- Target is a **`final` class**: cannot be subclassed normally, though a weaver may be able to add certain members without subclassing; verify specifically.
- Target has a **`final` method**: cannot be overridden in Java like an ordinary method; if behavior needs changing, advice differs from overriding.
- Target has constructors enforcing invariants: adding a new field does not mean the field is assigned properly across all construction/deserialization paths.
- Target uses reflection/serialization: added fields can affect structural inspection, serialization strategies, or layout.
- Target is a record/sealed class: the JVM and Java enforce special constraints on state, inheritance, and permitted subclasses; do not assume an arbitrary ITD is allowed to break those constraints.
- Target interface has private/default/static members: each kind has different inheritance/access rules.
- Target is loaded before the corresponding weaving mechanism applies: member-addition capabilities may be restricted by **load/redefine/retransform timing**.

### 14.1. Added state must have a lifecycle

If an aspect introduces a new field per target, ask:

- When is the field initialized, and is its default meaningful?
- Can the target object be created via reflection, deserialization, factory, or bytecode instrumentation?
- Can multiple threads write to the introduced field?
- Does the field retain request/context objects for too long?
- If the target is cloned or serialized, how must the new field's value be handled?
- Is there an appropriate cleanup/close method?

ITD does not automatically make new fields **thread-safe**, nor does it automatically release off-heap resources.

## 15. Conflicts when multiple aspects extend the same type

A codebase can have two different AOP modules:

```text
AuditAspect  -> introduces Order.trace()
MetricAspect -> introduces Order.trace()
```

If two features want different meanings yet use the same signature, sitting in two separate files does not make the conflict disappear. A build may fail, a mechanism may require precedence, or certain combinations may be disallowed; **there is no universal rule that "the latest aspect wins."**

Sensible resolutions:

1. Identify the **actual contract** both components intend to provide.
2. If it is the same capability, unify under **one interface/owner** instead of creating two competing entities.
3. If they are two different capabilities, **choose distinct context-appropriate names** (e.g., `auditTraceId` and `metricSeriesId`).
4. If one capability needs to reuse the other's result, switch to an **explicit coordinating API**.
5. If you do not own the target or the library changes often, use **adapter/composition** to avoid occupying the target's namespace.
6. Test results on the real post-weaving artifact with both aspects enabled together.

Adding random prefixes/suffixes to avoid compiler errors does not fix a **semantic collision** if one method name genuinely demands two conflicting behaviors.

## 16. Checklist before adding members with AOP

| Question | What to confirm |
| --- | --- |
| Does the tool support **structural introduction**? | ITD, `declare parents`, interface introduction, or proxy adapter only |
| Is the target class within processing scope? | Build, weaver, loader, module, package, artifact |
| Are there colliding members in target or superclasses? | Field/method signatures, static, return types |
| Do multiple aspects extend the target? | Conflicts/owner/precedence if any |
| Are there overlapping interface default methods? | Java multiple-inheritance resolution |
| Does the member satisfy visibility and interface contracts? | Public/protected/package/private, accessible types |
| Are there generic erasure/bridge clashes? | Erased signatures and binary descriptors |
| Are there `final`, sealed, record, constructor constraints? | Supported class/bytecode constraints |
| Are there module/classloader boundaries? | `exports`/`opens`, defining loader, runtime package |
| Do callers use the right object/artifact? | Proxy vs original target; woven vs unwoven class |
| Are there bypass paths or different compilers? | Direct target calls, self-invocation, build cache |
| Does the new member hold state/resources? | Thread safety, lifetime, cleanup, serialization |
| What about library upgrades? | API collisions and binary compatibility |
| Is there a less invasive option? | Public API, adapter, decorator, composition |

## 17. Testing at different stages

| Stage | Examples of errors to catch |
| --- | --- |
| **Compile source** | Duplicate methods, generic erasure, missing public implementation |
| **Aspect compilation** | ITD conflicts or wrong target name/signature |
| **Weaving** | Unable to alter class structure, incompatibilities, missing classes |
| **Class loading/linking** | Loader mismatch, module access, `VerifyError`/`LinkageError` |
| **Runtime calling** | `ClassCastException`, nonexistent method, wrong proxy view |
| **Reflection** | `getDeclaredMethods` differs from expectations between woven/unwoven |
| **Concurrency** | Added fields written concurrently, races, and retention |
| **Serialization** | Added state mismatches version policy |
| **Library upgrade** | New original API claims the introduction's name |
| **Regression** | Two aspects declare the same member, ordering/coverage changes |

### 17.1. Positive and negative testing

Do not only test "calling the new method works." Verify:

- There are no **two incompatible definitions** in the artifact.
- Callers through the new interface see the right implementation/return/throw.
- Callers holding the original target in a proxy model **do not falsely receive** the new API.
- A `private` method in the target preserves its designed access boundary.
- `default` conflicts are explicitly resolved.
- New library versions with or without colliding members are caught early.
- Another module/class loader is not granted "accidental" access.
- A call on an exception path does not hold state/resources past its lifecycle.
- If the structural change is a required feature, an **unwoven** deployment is detected rather than silently running missing the feature.

### 17.2. Verify the final artifact

A build can compile successfully while the actual program loads a different artifact (e.g., the original unwoven class). Then tests running in the IDE may pass while deployment fails on `instanceof` or calling the introduced method.

Check the exact **runtime artifact**, classpath/modulepath, JVM version, and class loader order. If needed, inspect the public API via reflection **in a controlled way** and run end-to-end tests on the exact artifact intended for deployment.

## 18. Common mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Treating ITD as a default feature of all AOP | Writing code unsupported by tools | Verify toolchain capabilities |
| Thinking aspects read any private field | Breaks encapsulation or compile/access fails | Use API/contracts or special privileges when supported |
| Confusing `protected` with "any subclass calls on any object" | Illegal access | Apply exact subclass/receiver rules |
| Same package name suffices for package-private | Classloader/runtime package mismatch | Check loaders and modules |
| ITD adds method colliding with original method | Collision/altered behavior | Single owner, rename, adapter |
| Differing only in return type called an overload | Compile conflict | Change params or name per contract |
| Treating `List<String>` vs `List<Integer>` as an overload | Generic erasure clash | Design a different interface/type-safe API |
| Treating field hiding like overriding | Reading two different states | Use clear accessors |
| Mixing static methods with instance overriding | Wrong dispatch | Separate strategies, rename |
| Two default methods with same signature left unresolved | Compile conflict | Explicit override |
| Guessing Proxy handler knows caller's interface | Wrong for duplicate methods | Specify unified behavior |
| Thinking proxy modified target class | `instanceof`/original method calls fail | Use right proxy or woven artifact |
| Relying on `setAccessible(true)` across all modules | Possible `InaccessibleObjectException` | Contracted `exports`/`opens` or public API |
| Not testing on library upgrades | New member collision/binary break | Compatibility matrix |
| Not checking woven bytecode | Runtime lacks member | Artifact-level validation |
| Adding fields that hold requests long-term | Memory retention/races | Scoped state, owner/cleanup |

## 19. Practice exercises with answers

### Exercise 1 — Two aspects with the same name

`AuditAspect` and `TraceAspect` both introduce `Order.traceId()` with different meanings. Can both be kept and advice precedence used to pick a version?

**Answer:** Do not assume so. This is a **structural member collision**, not merely an advice-ordering issue. Identify an owner or separate into distinct contracts/names.

### Exercise 2 — Package-private and modules

An ITD is compiled in a package with the same literal name as the target, yet code loads from a different class loader. Can you assume package-private fields are accessible?

**Answer:** No. Runtime package and module/class-loader identity must be examined specifically; identical string package names do not guarantee permission.

### Exercise 3 — Generic erasure

Target already has `inspect(List<String>)`. Aspect wants to add `inspect(List<Integer>)`. Why is this risky?

**Answer:** Same erasure `inspect(List)`; not two valid overloads based on generic type arguments. Rename or build a different API.

### Exercise 4 — Return type

A class already has `int count()`; an aspect adds `String count()`. Does the compiler pick the method based on the assignment target?

**Answer:** No. Java does not overload solely on return type. Additions need valid names/signatures per the type system and toolchain.

### Exercise 5 — Default methods

A class implements both `Left` and `Right`, each interface having `default label()`. How to resolve?

**Answer:** Provide an explicit `label()` override, optionally calling `Left.super.label()` and `Right.super.label()` as Java allows.

### Exercise 6 — Proxy and target

From the runnable program, why is `AuditTag.class.isInstance(target)` false while the proxy returns true?

**Answer:** The proxy is **a different object** implementing the extra interface; it does not mutate the original `Order` class.

### Exercise 7 — Duplicate proxy methods

Why does `((SecondCode) duplicate).code()` still print `FirstCode`?

**Answer:** Both interfaces have the same signature and the proxy implementation does not know which view the caller cast to. The `Method` passed to the handler is bound to the first interface per JDK Proxy rules for duplicate methods.

### Exercise 8 — Public interface contract

An interface requires `public String id()`; a class has a method with the same signature that is package-private. Is merely declaring `implements` on the interface enough?

**Answer:** Not yet. The implementation must satisfy visibility and the contract; a valid public method is required per tool capabilities.

### Exercise 9 — Field vs method

When a subclass has a field with the same name as the superclass, why can `Parent p = new Child(); p.label` and `p.label()` differ?

**Answer:** Field access binds according to the expression's compile-time type, whereas overridden instance methods use dynamic dispatch.

### Exercise 10 — Artifact

Code using a method added by ITD runs when built with the AOP compiler, yet fails on deployment. What cause should be checked first?

**Answer:** Whether deployment loads the **right woven class**, whether classpath/modulepath/class loaders mix woven and unwoven classes, and whether the actual runtime API has the expected method/implemented interface.

### Exercise 11 — Private field

An aspect wants to read sensitive data from a `private` field of the target. Should this be treated as a default right of AOP?

**Answer:** No. Check the specific access mechanism and security responsibility; generally, expose a minimal API permitted by the class owner instead of breaking encapsulation.

## 20. Takeaways

- **Structural introduction differs from advice**: adding methods/fields/interfaces is not the same as running before/after a join point.
- **ITD/weaving differs from proxy mixins**: a proxy usually only makes a wrapper object carry an extra interface without modifying the original target class.
- Access permissions `public/protected/package-private/private` are also subject to rules of **class accessibility, modules, loaders, and the AOP compiler**; aspects are not automatic exceptions to every limit.
- **Name collisions** must consider member kind, method signature, static/instance, inheritance, generic erasure, and interface default methods; not everything can be solved by advice precedence.
- **Field hiding is not overriding**, **different return types do not create overloads**, and **default method conflicts** require explicit resolution.
- Interface introduction must satisfy **public method contracts**; introduced private state does not automatically become public API.
- **JPMS `exports` differs from `opens`**; reflection or weaving only works when permissions/toolchain support it, not based on matching package names.
- Introduction names must have clear owners and survive **library upgrades**; prefer adapters/composition when changing target bytecode is unnecessary.
- Test on the **exact woven artifact or proxy** across error paths, modules, loaders, collisions, and runtime behavior, not just the happy path.