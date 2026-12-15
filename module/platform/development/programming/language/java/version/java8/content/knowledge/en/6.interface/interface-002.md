# Declaring, Inheriting, and Overriding Default Methods in Java Interfaces

## 1. Objectives and Current Context

A **default method** is an instance method with an implementation right inside an interface, declared using the `default` keyword. Introduced in Java 8, this mechanism **continues to be supported and widely used in modern Java** across standard libraries, enabling default behavior to be added to an interface without forcing all existing implementations to rewrite code immediately.

This lesson answers three central questions:

1. **Declaration:** The syntax and requirements for defining a default method; how it differs from `abstract`, `static`, and `private` interface methods.
2. **Inheritance:** When a class implements or a subinterface extends an interface, which default method is inherited? When do conflicts occur?
3. **Overriding:** How classes/subinterfaces override, how an implementation is chosen when two defaults share a signature, and how to call a superinterface's implementation via `InterfaceName.super.method()`.

All core concepts below still apply on currently maintained JDKs. The main example uses Java 8 syntax so it can be compiled with `javac --release 8` on JDKs supporting that option, rather than requiring an outdated, unmaintained JDK 8.

## 2. Declaration Syntax and Meaning

An interface can declare both abstract methods (without a body) and default methods (with a body):

~~~java
interface Notifier {
    void send(String recipient, String message); // abstract

    default boolean canSend(String recipient) {
        return recipient != null && !recipient.trim().isEmpty();
    }
}

class ConsoleNotifier implements Notifier {
    @Override
    public void send(String recipient, String message) {
        if (!canSend(recipient)) {
            throw new IllegalArgumentException("Invalid recipient");
        }
        System.out.println(recipient + ": " + message);
    }
}
~~~

Here `ConsoleNotifier` **must** implement `send` because it is an abstract method with no implementation. However, the class **is not required** to write `canSend`; it inherits the default method from `Notifier`. When `notifier.canSend("Lan")` is called, the default method runs on the `ConsoleNotifier` instance.

Characteristics to remember:

- A default method is an **instance method** of the interface: an object implementing the interface is required to invoke it.
- Inside an interface, write `default ReturnType method(Parameters) { ... }`; a body is mandatory.
- Methods of this form are **public** by interface rules; writing `public default` is allowed but not required.
- Do not declare a default method as `static` or `abstract` at the same time; those two kinds have different contracts.
- Do not use `default` on fields. This keyword is only used to declare methods that have an implementation in an interface.
- A default method can invoke abstract methods of the same interface, thereby providing a **common algorithm** while letting implementations supply specific data or behavior.
- `@Override` should be placed on overriding methods in classes or subinterfaces so the compiler catches signature mistakes.

A default method does not turn an interface into a regular class: **an interface has no instance fields of its own** to store object state. Default logic should rely on abstract methods/arguments or state supplied by the implementation.

### Default Methods Using Abstract Methods as Extension Points

~~~java
interface Identified {
    String id();

    default String displayName() {
        return "Item-" + id();
    }
}

class Product implements Identified {
    private final String productId;

    Product(String productId) {
        this.productId = productId;
    }

    @Override
    public String id() {
        return productId;
    }
}
~~~

`new Product("42").displayName()` returns `"Item-42"`. The default method does not need to know whether the implementation stores `id` in a field, a database, or a computed function; it relies solely on the abstract contract `id()`.

This design fits **small, stable shared behaviors**; if a workflow is overly complex and holds substantial state, consider extracting a service/class instead of stuffing excessive logic into an interface.

## 3. Inheriting Default Methods Without Overriding

If a class implements an interface with a default method and there is no higher-priority implementation, the class inherits that default:

~~~java
interface Greeting {
    default String greet(String name) {
        return "Hi " + name;
    }
}

class BasicGreeter implements Greeting {
    // No need to declare greet().
}

// new BasicGreeter().greet("Lan") -> "Hi Lan"
~~~

A **subinterface** can inherit a default method without writing anything:

~~~java
interface FriendlyGreeting extends Greeting {
    // Inherits Greeting.greet(String).
}

class FriendlyService implements FriendlyGreeting {
}

// new FriendlyService().greet("Lan") -> "Hi Lan"
~~~

In this case, both `BasicGreeter` and `FriendlyService` can invoke `greet`, even though the class code does not define that method. This is the **compatibility benefit when extending an API**: a new default can provide behavior to existing implementations without forcing them to add the same method.

However, there is **no guarantee that every addition of a default method is unconditionally compatible**. If another interface or a superclass already has a method with the same signature, priority rules, conflicts, or resolution changes may occur; you must test implementations and client code when releasing a new API.

## 4. Overriding Default Methods in a Class

A class can override a default method just like overriding an ordinary instance method, provided it follows the rules for signatures, visibility, return types, and checked exceptions:

~~~java
interface Greeting {
    default String greet(String name) {
        return "Hi " + name;
    }
}

class FormalGreeter implements Greeting {
    @Override
    public String greet(String name) {
        return "Xin chào " + name;
    }
}
~~~

In `FormalGreeter`, `greet("Lan")` returns `"Xin chào Lan"`. The overriding method must be **public** because interface methods are public; you cannot reduce visibility to `protected` or package-private.

### Constraints When Overriding

- **Return type** must be compatible; for reference types, *covariant return types* may be used when valid.
- **Checked exceptions** in an overriding method cannot be arbitrarily broadened beyond the contract of the overridden method. Unchecked exceptions are not restricted by the compiler in the same way.
- **Do not reduce access** from public down to private/protected.
- **Method name and parameter types** must match the overridden signature. Changing parameters can turn it into an overload, leaving the old default active and causing unintended behavior.
- **`@Override`** is not required by the language, but it is a good practice that catches misspelled names or mismatched signatures.

~~~java
interface LabelProvider {
    default CharSequence label() {
        return "default";
    }
}

class StringLabelProvider implements LabelProvider {
    @Override
    public String label() { // String is a subtype of CharSequence.
        return "custom";
    }
}
~~~

The `StringLabelProvider` example is valid due to covariant return types. However, you cannot override with a completely incompatible return type.

## 5. Subinterfaces Have Three Options for a Default Method

For an inherited default method, a subinterface can:

1. **Keep it as-is** by not redeclaring it.
2. **Override it with a new default** to change behavior.
3. **Redeclare it as abstract** to force concrete implementations to provide their own version.

~~~java
interface Mode {
    default String mode() {
        return "basic";
    }
}

// 1. Keep as-is.
interface InheritedMode extends Mode {
}

// 2. Override with a new default.
interface AdvancedMode extends Mode {
    @Override
    default String mode() {
        return "advanced";
    }
}

// 3. Redeclare abstract, dropping the default implementation.
interface RequiredMode extends Mode {
    @Override
    String mode();
}

class RequiredService implements RequiredMode {
    @Override
    public String mode() {
        return "service";
    }
}
~~~

`InheritedMode` keeps `Mode.mode()`. `AdvancedMode` supplies `"advanced"` as the default for implementing classes. `RequiredMode` no longer supplies that default to concrete classes, so `RequiredService` must define `mode()` itself.

**Common pitfall:** redeclaring as abstract in a subinterface is an intentional feature to tighten the contract, **not an "implicit call" to the superinterface's implementation**. When a concrete class implements `RequiredMode`, it must have an appropriate implementation from the class itself or a superclass; it cannot skip implementing it just because `Mode` previously had a default.

## 6. Precedence Order When Inheriting from Multiple Sources

Practical rules when resolving an instance method with the same signature:

1. **A matching method in the class/superclass takes precedence over an interface default** (*class wins*). If a superclass provides a compatible concrete method, it is used.
2. **A more specialized override declaration can shadow a superinterface declaration**, such as a subinterface that overrode its parent interface's default.
3. **Two independent defaults with the same signature and no prioritized candidate** cause a compile-time error for the specific class/interface; it must be resolved with an explicit override.
4. Multiple inheritance paths leading to **the same single default declaration** do not by themselves cause a conflict.

These rules are part of the Java specification and do not depend on the order of interfaces in `implements A, B`. Swapping to `implements B, A` does not pick a different default.

### 6.1. Class Wins

~~~java
class BaseStatus {
    public String status() {
        return "class";
    }
}

interface Status {
    default String status() {
        return "interface";
    }
}

class StatusService extends BaseStatus implements Status {
    // No override; BaseStatus.status() is selected.
}

// new StatusService().status() -> "class"
~~~

This is not an arbitrary choice: Java prioritizes instance methods inherited from the class hierarchy over matching interface default methods.

**Important limitation:** If a superclass has an abstract method with the same signature, a concrete subclass must still have a valid implementation under class rules; do not assume an interface default automatically "fills in" an abstract method in the class hierarchy.

### 6.2. More Specialized Subinterface Beats Parent Interface

~~~java
interface BaseGreeting {
    default String text() {
        return "base";
    }
}

interface SpecialGreeting extends BaseGreeting {
    @Override
    default String text() {
        return "special";
    }
}

class SpecialService implements BaseGreeting, SpecialGreeting {
}

// new SpecialService().text() -> "special"
~~~

`SpecialGreeting` directly overrides `BaseGreeting.text`. They are not two independent competing defaults. Even when referenced via `BaseGreeting`, virtual invocation still executes the implementation selected on the actual instance.

### 6.3. Two Independent Defaults Conflict

~~~java
interface Printable {
    default String render() {
        return "Printable";
    }
}

interface Exportable {
    default String render() {
        return "Exportable";
    }
}

// ERROR if uncommented: ambiguous which render() to pick.
// class BrokenDocument implements Printable, Exportable { }

// FIX: class overrides it.
class Document implements Printable, Exportable {
    @Override
    public String render() {
        return Printable.super.render()
            + " + " + Exportable.super.render();
    }
}
~~~

`Printable.super.render()` and `Exportable.super.render()` explicitly designate the default implementation from the **appropriate superinterface**. The class may choose one side, combine both, or supply custom logic, as long as it resolves the conflict per the business contract.

**Note:** The snippets above are top-level class/interface examples; placing multiple examples in the same file could cause name collisions, so **only the complete program in Section 8 is a standalone runnable file**.

### 6.4. Diamond with the Same Origin Does Not Inherently Cause an Error

~~~java
interface Root {
    default String identity() {
        return "root";
    }
}

interface Left extends Root { }
interface Right extends Root { }

class Combined implements Left, Right { }

// new Combined().identity() -> "root"
~~~

Both inheritance paths lead to **the same declaration of `Root.identity`**, so there are not two competing implementations. If `Left` overrides `identity` while `Right` merely inherits from `Root`, `Left`'s implementation takes precedence because it overrides the declaration in `Root`. Do not confuse every multiple-inheritance diamond with a conflict.

### 6.5. A Default Combined with an Abstract Method from Two Branches

A subinterface or class can encounter two superinterfaces with methods of **matching signatures**, one default and one abstract that do not override each other. This can also create a **compile-time conflict**; there is no rule that "default always beats abstract":

~~~java
interface Cached {
    default String get() {
        return "cached";
    }
}

interface Required {
    String get();
}

// INVALID if uncommented; must declare explicitly:
// interface Mixed extends Cached, Required { }

// VALID: resolved with a new declaration.
interface Resolved extends Cached, Required {
    @Override
    default String get() {
        return Cached.super.get();
    }
}
~~~

Note that default selection rules carry different constraints between **class hierarchies** and **interface inheritance**. The safest approach is to override explicitly to clarify behavior rather than guessing that the compiler will pick the default automatically.

## 7. Using `InterfaceName.super.method()` Properly

Inside a class that directly `implements` an appropriate superinterface, the syntax `InterfaceName.super.method(args)` lets you **invoke the default body** of that superinterface when overriding:

~~~java
interface Traceable {
    default String trace() {
        return "trace";
    }
}

class AuditTrace implements Traceable {
    @Override
    public String trace() {
        return Traceable.super.trace() + "+audit";
    }
}
~~~

`new AuditTrace().trace()` returns `"trace+audit"`. This allows extending behavior before or after a chosen default without duplicating logic.

Things you should **not** assume:

- `InterfaceName.super.method()` cannot arbitrarily invoke any interface in the system; the qualifier must satisfy the direct/permitted superinterface relationship at the call site per the JLS.
- You cannot invoke `InterfaceName.super.method()` from a class that has **no relationship** with that interface.
- If a parent interface has already been overridden by a direct subinterface in a way that makes bypassing invalid, you cannot use a qualifier to arbitrarily skip the specialized override.
- Plain `super.method()` belongs to the class hierarchy; it does not substitute for `InterfaceName.super.method()` to pick among interface defaults.
- A default method can use `this`: that refers to **the instance of the actual implementing class**, not a separate "interface object."

Example illustrating `this`:

~~~java
interface Named {
    String id();

    default String describe() {
        return this.getClass().getSimpleName() + ":" + id();
    }
}

class NamedTask implements Named {
    @Override
    public String id() {
        return "T-1";
    }
}

// new NamedTask().describe() -> "NamedTask:T-1"
~~~

When calling a default method through a `NamedTask` instance, `this` points to the `NamedTask` instance. Still, do not use the runtime class name as a stable business identifier; the example merely helps visualize the receiver.

## 8. Complete Program: Demonstrating Six Rules

Create **`DefaultMethodsDemo.java`** with UTF-8 encoding. All interfaces and classes are nested types inside a single public class, so only one file is needed.

~~~java
public class DefaultMethodsDemo {
    interface Printable {
        default String render() {
            return "Printable";
        }
    }

    interface Exportable {
        default String render() {
            return "Exportable";
        }
    }

    static final class Document implements Printable, Exportable {
        @Override
        public String render() {
            return Printable.super.render()
                + " + " + Exportable.super.render();
        }
    }

    interface Greeting {
        default String greet(String name) {
            return "Hi " + name;
        }
    }

    interface FriendlyGreeting extends Greeting {
        @Override
        default String greet(String name) {
            return "Hello " + name;
        }
    }

    static final class Person implements FriendlyGreeting {
    }

    static class Base {
        public String status() {
            return "from class";
        }
    }

    interface Status {
        default String status() {
            return "from interface";
        }
    }

    static final class Child extends Base implements Status {
    }

    interface Trace {
        default String trace() {
            return "trace";
        }
    }

    static final class Audit implements Trace {
        @Override
        public String trace() {
            return Trace.super.trace() + " + audit";
        }
    }

    interface Resettable {
        default String reset() {
            return "default";
        }
    }

    interface StrictReset extends Resettable {
        @Override
        String reset();
    }

    static final class ResetJob implements StrictReset {
        @Override
        public String reset() {
            return "required";
        }
    }

    @FunctionalInterface
    interface Transformer {
        String apply(String input);

        default String label() {
            return "transformer";
        }
    }

    public static void main(String[] args) {
        System.out.println("conflict: " + new Document().render());
        System.out.println("inherit: " + new Person().greet("Lan"));
        System.out.println("class wins: " + new Child().status());
        System.out.println("override: " + new Audit().trace());
        System.out.println("reabstract: " + new ResetJob().reset());

        Transformer upper = text -> text.toUpperCase(java.util.Locale.ROOT);
        System.out.println("functional: " + upper.apply("java"));
        System.out.println("default helper: " + upper.label());
    }
}
~~~

With a maintained JDK and a compiler supporting target 8:

~~~text
javac --release 8 -encoding UTF-8 DefaultMethodsDemo.java
java DefaultMethodsDemo
~~~

If the application does not require Java 8 bytecode output, you can compile with the toolchain version configured for the project. `--release 8` helps the compiler check API/source/bytecode compatibility, though it **does not replace** dependency testing or decisions about supported runtimes.

**Expected stdout, exactly 7 lines:**

~~~text
conflict: Printable + Exportable
inherit: Hello Lan
class wins: from class
override: trace + audit
reabstract: required
functional: JAVA
default helper: transformer
~~~

**Exact line-by-line explanation:**

1. `Document` receives two independent defaults from `Printable` and `Exportable`, so it **overrides** and explicitly calls `Printable.super.render()` and `Exportable.super.render()`; result `Printable + Exportable`.
2. `FriendlyGreeting` overrides `Greeting`'s default, so `Person` inherits `"Hello Lan"` instead of `"Hi Lan"`.
3. `Child` inherits the concrete method `Base.status()`; the class method takes priority over default `Status.status()`.
4. `Audit` overrides `Trace.trace()` and calls the default via `Trace.super.trace()`, then appends ` + audit`.
5. `StrictReset` redeclares `reset()` as abstract, so `ResetJob` provides its own implementation `"required"`.
6. `Transformer` has only **one abstract method**, `apply`. The lambda converts `"java"` to `"JAVA"` using a neutral locale.
7. `Transformer.label()` is a default method, **does not** violate functional interface conditions, and returns `"transformer"`.

This example does not rely on network/file access, clocks, or non-deterministic iteration order, so the output is completely determined by the code.

## 9. Default Methods and Functional Interfaces

Default methods **are not counted** when determining the number of abstract methods of a functional interface. Therefore, an interface with one SAM plus multiple default/helper methods can still be annotated with `@FunctionalInterface`:

~~~java
@FunctionalInterface
interface StringRule {
    boolean accept(String value); // SAM

    default boolean reject(String value) {
        return !accept(value);
    }

    default String description() {
        return "StringRule";
    }
}

// Inside a method:
StringRule nonBlank = text -> text != null && !text.trim().isEmpty();
System.out.println(nonBlank.accept("Java")); // true
System.out.println(nonBlank.reject(" "));    // true
~~~

If an independent **abstract method** `int priority();` is added to this interface, `@FunctionalInterface` will cause the compiler to report an error; meanwhile `reject`/`description` remain defaults and do not violate the rule.

**Advanced point:** Certain interface methods whose signatures correspond to public instance methods of `Object` are not counted as separate SAMs; however, you may not use `default` to arbitrarily re-implement `equals(Object)`, `hashCode()`, or `toString()` via default methods in an interface. Java imposes special restrictions to preserve `Object`'s fundamental semantics.

## 10. How Default Methods Differ from `static` and `private` Interface Methods

| Interface method kind | Has body? | Called via instance? | Inherited by implementing class? | Availability |
| --- | --- | --- | --- | --- |
| Abstract | No | Via concrete implementation | Obligated to implement if no implementation exists | Fundamental to Java interfaces |
| Default | Yes | Yes | Yes, subject to resolution rules | Java 8 onward |
| Static | Yes | No, called via interface name | **Not** inherited as an instance method | Java 8 onward |
| Private helper | Yes | Only inside the interface itself | No | Java 9 onward |

Static method example:

~~~java
interface TextRules {
    static boolean isBlankAfterTrim(String value) {
        return value == null || value.trim().isEmpty();
    }

    default boolean isValid(String value) {
        return !TextRules.isBlankAfterTrim(value);
    }
}

// Call: TextRules.isBlankAfterTrim("  ")
// Do not call: new Implementation().isBlankAfterTrim("  ")
~~~

The example above uses `String.trim` because the program targets Java 8 APIs. `String.isBlank()` was added in Java 11 and **cannot be used with `--release 8`**. If a project targets Java 11+, `isBlank()` may be more appropriate because it checks whitespace using Unicode semantics; the two approaches are not strictly equivalent. Choose according to requirements and target runtime.

**Private interface methods** are supported from Java 9 and are useful for sharing helper code inside an interface's own default/static methods. If you must compile with `--release 8`, do not use `private` inside an interface. In modern Java deployments, it is a valid feature and not legacy; the difference lies strictly in the source version you need to support.

## 11. Design and Compatibility Issues When Developing Libraries

### Why Were Default Methods Added?

Suppose v1 of a library defines:

~~~java
interface Store<T> {
    void save(T entity);
}
~~~

If v2 needs to add a null-checking operation built on `save`, it can declare a default:

~~~java
interface Store<T> {
    void save(T entity);

    default void saveIfPresent(T entity) {
        if (entity != null) {
            save(entity);
        }
    }
}
~~~

Old implementations that only implement `save` can still benefit from `saveIfPresent` without rewriting code. This is a major motivation making default methods valuable for API evolution.

However, compatibility is **conditional**:
- An implementation might already define a method with the same signature and different behavior; adding a default is not simply a "new feature that touches nothing."
- Two independent interfaces that both gain defaults with the same signature after an update can create a conflict for classes implementing both.
- A new default may clarify or expose issues around contracts, null handling, state, and exceptions.
- Do not apply the "class wins" rule to conclude that conflicts need no review. Check both **source compatibility** and runtime behavior of clients.

### When Should a Default Method Be Placed in an Interface?

Use one when:
- The behavior is short and can be expressed using abstract methods already defined by the interface.
- There is a sensible default for most implementations; specialized implementations can still override it.
- It improves API usability without forcing every class to repeat the same boilerplate.
- The default has stable semantics with clearly documented inputs/outputs and error states.

Consider extracting a helper/service when:
- Logic requires multiple independent fields/state and its own lifecycle.
- Behavior relies on databases, networks, transactions, or complex business policies.
- Adding a default risks colliding with a broad interface ecosystem.
- Subclasses need to coordinate multiple steps with mutable state, making the interface contract overly vague.

**Note on concurrency:** Default methods are not automatically thread-safe merely by residing in an interface. For example, `Map.computeIfAbsent` is a popular API, but atomicity/concurrency semantics depend on the **specific implementation**, so you must especially distinguish an ordinary `Map` from `ConcurrentMap` or `ConcurrentHashMap`. Consult the contract of the collection type used in your application before making assumptions.

## 12. Default Method Examples in the Standard Library Still Used Today

Several methods introduced in Java 8 remain common today:

- `Iterable.forEach(Consumer<? super T>)`: allows processing each element with a callback; ordering behavior follows the data source's characteristics.
- `Collection.removeIf(Predicate<? super E>)`: removes elements matching a predicate when the collection supports modification; may throw `UnsupportedOperationException` if removal is unsupported.
- `List.replaceAll(UnaryOperator<E>)`: replaces each element with a transformation result, obeying the implementation's characteristics.
- `Map.getOrDefault(Object,V)`: returns the value mapped to the key or the default when no mapping exists; you must distinguish a mapped `null` value from no mapping per the contract.
- `Map.forEach(BiConsumer)`: processes key/value pairs; does not automatically guarantee order for every `Map`.
- `Comparator.reversed()`: creates a `Comparator` in reverse order; this is a **default method** on `Comparator`.

A short example, runnable when placed inside a method with imports:

~~~java
java.util.List<String> values =
    new java.util.ArrayList<String>(
        java.util.Arrays.asList("A", "", "B", " ")
    );

values.removeIf(text -> text.trim().isEmpty());
values.replaceAll(String::toLowerCase);

System.out.println(values); // [a, b]
~~~

This example illustrates using collection default methods; remember that some collections are immutable or do not support removal/replacement despite sharing the `List`/`Collection` interface. In modern Java, Java 9+ also provides unmodifiable factory collections; do not assume a default API always has permission to mutate an object.

## 13. Common Mistakes and How to Fix Them

### Mistake 1 — Forgetting `default` Despite Having a Body

~~~java
// ERROR:
// interface Logger {
//     void log(String message) { System.out.println(message); }
// }

// CORRECT:
interface Logger {
    default void log(String message) {
        System.out.println(message);
    }
}
~~~

An instance method with a body inside an interface needs `default` (aside from other forms with appropriate modifiers such as `private` in Java 9+). `abstract` methods do not have a body.

### Mistake 2 — Overriding While Lowering Visibility

~~~java
interface Check {
    default boolean enabled() {
        return true;
    }
}

// ERROR if uncommented:
// class CheckImpl implements Check {
//     @Override boolean enabled() { return false; }
// }

// CORRECT:
class CheckImpl implements Check {
    @Override
    public boolean enabled() {
        return false;
    }
}
~~~

### Mistake 3 — Failing to Resolve Two Independent Defaults

~~~java
interface A {
    default String key() { return "A"; }
}
interface B {
    default String key() { return "B"; }
}

// ERROR: class C implements A, B { }

// CORRECT:
class C implements A, B {
    @Override
    public String key() {
        return A.super.key();
    }
}
~~~

There is no rule that "the interface listed first in `implements` wins." To combine two defaults, override explicitly and invoke both if the contract permits.

### Mistake 4 — Using `super.method()` Instead of Qualified Interface `super`

When a class wants to invoke a **specific interface's default**, use the `A.super.method()` syntax where valid at the implementation site. `super.method()` normally targets the superclass in the class hierarchy; it cannot select an independent default from the list of interfaces.

### Mistake 5 — Assuming a Default Method Always Replaces an Abstract Method

If a subinterface **re-abstracts** a default or the class hierarchy has a matching abstract method, a concrete class may still need to override it. A compiler error is a signal to re-read the contract, not a reason to drop `@Override` or use a cast.

### Mistake 6 — Relying on Implicit Execution Order

A default method is a normal instance method: whether it runs depends on calls. It is not automatically called before or after an override. If a class wants to use the original behavior, it must explicitly call `InterfaceName.super.method()` when rules allow.

### Mistake 7 — Assuming Every New Java API Is Java 8–Compatible

Default methods still apply; however, `private` in interfaces is Java 9+, `String.isBlank` is Java 11+, `List.of` is Java 9+, and other APIs have their own baselines. Use `--release 8` when Java 8 compatibility is needed, check dependencies, and run on an up-to-date runtime.

## 14. Practice Exercises with Guided Answers

**Exercise 1 — Declaration:** Write `interface Validatable` with abstract `boolean valid()` and default `String status()` returning `"OK"` if `valid()` is true, otherwise `"INVALID"`. Create concrete classes for both cases and print the results.

**Exercise 2 — Inheritance:** Define `interface Parent` with default `name() -> "P"`, `interface Child extends Parent` without overriding, and `class User implements Child`. `new User().name()` returns **P**. Explain why `User` does not need to implement the method.

**Exercise 3 — Subinterface override:** In `Child`, add `@Override default String name() { return "C"; }`. Explain why `User.name()` changes to **C** without modifying the class.

**Exercise 4 — Re-abstract:** Create `interface StrictChild extends Parent { @Override String name(); }`. Try `class StrictUser implements StrictChild { }` and observe the error. Fix with `public String name() { return "S"; }`; result is **S**.

**Exercise 5 — Class wins:** Write a superclass with `public String name()` returning `"class"` and an interface with a matching default returning `"interface"`. Create a subclass that `extends` the superclass and `implements` the interface. Predict **class**.

**Exercise 6 — Conflict:** Write `interface Left`/`Right` each with its own default `id()`. Create a class implementing both; fix the compile error by overriding to pick `Left.super.id()`, then change it to combine both.

**Exercise 7 — Non-conflicting diamond:** Create `Root` with default `id()`, `Left extends Root` and `Right extends Root` without overriding, and a class implementing both. Explain why there is **no** error despite two inheritance paths.

**Exercise 8 — Functional interface:** Create `@FunctionalInterface interface StringMapper` with abstract `String map(String)` and default `String help()`. Assign a lambda to `map`, call `help`, and verify there is only one SAM.

**Exercise 9 — Standard library:** Create an `ArrayList<String>` containing `"a"`, `""`, `"b"`; call `removeIf(String::isEmpty)` then `replaceAll(String::toUpperCase)`. Expected `[A, B]`. Explain why similar operations are not necessarily valid on an unmodifiable list.

**Exercise 10 — API review:** You are about to add a new default method to a public interface with many implementations. Create a checklist: signature collisions with classes/superinterfaces, return/`throws` contract, nulls, concurrency, behavior of old implementations, source/binary compatibility tests.

**Success criteria:** You can write default methods, distinguish abstract/default/static/private methods by version, accurately predict inheritance/overriding/conflicts, invoke `InterfaceName.super` legitimately, and run `DefaultMethodsDemo.java` matching all 7 lines of stdout.

## 15. Official References

- Java Language Specification, Chapter 9 — Interfaces, especially `9.4 Interface Method Declarations` and `9.4.1.3 Inheriting Methods with Override-Equivalent Signatures`: https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html
- Java Language Specification, `8.4.8.3 Requirements in Overriding and Hiding`: https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8.3
- Java SE API `Iterable`, `Collection`, `List`, `Map`, and `Comparator`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/package-summary.html
- Oracle, guide on inheriting and overriding interface methods: https://docs.oracle.com/javase/tutorial/java/IandI/override.html

**Takeaway:** A default method is an **inheritable and overridable default implementation**, not an unrestricted right to "multiple inheritance of code." When multiple sources share the same signature, apply Java's class-first/specificity/conflict rules and explicit overrides to keep behavior clear, modern, and testable.
