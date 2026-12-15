# Default Methods vs. Abstract Classes in Java

**Interface default methods** and **abstract classes** both help Java share behavior across multiple object types, yet they solve **two different design problems**:

- **Default methods in interfaces** supply a default implementation for **a capability/contract** that many classes can implement together. A class can implement multiple interfaces, allowing it to combine multiple groups of default behaviors.
- **Abstract classes** serve as the **base class** for a family of objects that can share **instance state, constructors, business invariants, implemented methods, and methods subclasses must complete**. A class directly `extends` only **one** superclass.

Both support polymorphism, overriding, and code reuse. They are **not interchangeable**: adding `default` to an interface does not turn it into a class with constructors and instance fields; writing an abstract class does not give Java multiple inheritance of classes.

The core mechanisms date back to Java 8 and **still apply in modern Java**. The complete executable example uses JDK 17+; portions using post–Java 8 APIs have their versions explicitly noted.

## 1. Quick Identification of Both Concepts

### Interface with a Default Method

~~~java
interface Identified {
    String id(); // Abstract contract

    default String summary() {
        return "interface:" + id();
    }
}
~~~

This is a **type declaration**, not a standalone program. `summary()` already has an implementation, calling `id()` to obtain data from each implementing object. An implementing class does not necessarily need to override `summary()`; it only needs to provide a valid `id()`.

The `default` keyword in an interface means **an instance method with a body inherited under interface rules**. It is **not** Java's "default/package-private access." Default methods in interfaces are **public**.

### Abstract Class with State and Incomplete Contract

~~~java
abstract class BaseEntity {
    private final String id;

    protected BaseEntity(String id) {
        this.id = java.util.Objects.requireNonNull(id);
    }

    public final String id() {
        return id;
    }

    public abstract String kind();

    public String summary() {
        return kind() + ":" + id;
    }
}
~~~

The base class above has:

- **Instance field** `id`, giving each object its own value.
- **Constructor** initializing and validating data.
- Concrete method `id()` marked `final`: subclasses cannot override it.
- Abstract method `kind()`: concrete subclasses must implement it.
- Concrete method `summary()` that can invoke abstract methods to customize part of a workflow.

You cannot call `new BaseEntity(...)` because the class is declared `abstract`. However, **`BaseEntity`'s constructor still runs when creating a subclass**, via `super(...)`.

### Core Comparison Table

| Criterion | Interface default method | Abstract class |
| --- | --- | --- |
| Nature | Method with a body inside an interface | A class not permitted to be instantiated directly |
| Syntax | `default ReturnType method(...) { ... }` | `abstract class Name { ... }` |
| Required contract | Abstract methods of the interface | Abstract methods in the base class and inherited contracts |
| Shared behavior | Default methods | Concrete instance methods |
| Instance state owned by the declaring type | **No** instance fields in interfaces | **Has** instance fields, initializers, and constructors |
| Constructor to initialize implementing classes | No constructors in interfaces | Has constructors on the abstract class |
| Multiple-source inheritance | Interfaces can `extends` multiple interfaces; classes can `implements` multiple interfaces | Each class directly `extends` only one superclass |
| Modifiers and method visibility | Default methods are public instance methods; cannot be `final`/`protected` | Concrete methods can be `public`, `protected`, package-private, or `private` as needed; can be `final` |
| Overriding | Implementing classes can override eligible defaults | Subclasses override non-`final` concrete methods and implement abstract methods |
| Calling parent implementation | `InterfaceName.super.method()` in valid contexts | `super.method()` from subclasses |
| Appropriate problem | Adding default behavior for a broad **capability** | Sharing **identity, invariants, state, and lifecycle** of an object family |
| Relationship with lambdas | Default methods do not increase SAM count if the interface is functional | Abstract classes **cannot** serve as lambda target types |

**Reading "abstract" accurately**: interfaces have abstract methods and may simultaneously have default methods. Conversely, an abstract class might **declare zero abstract methods** yet still cannot be instantiated directly. These concepts lie on two different axes: **interface type** vs. **class type**, and **implemented** vs. **unimplemented**.

## 2. What Problem Do Default Methods Solve?

Before default methods, adding an abstract method to a public interface could force existing implementing classes to add implementations. Default methods let API authors provide a default behavior via an instance method with a body inside the interface.

Example:

~~~java
interface Printable {
    String text();

    default void print() {
        System.out.println(text());
    }
}
~~~

An implementing class only supplies `text()`. When `print()` is called, the default method uses that object's `text()` implementation. That combines an **abstract contract** with **reusable behavior**.

Several standard Java APIs using default methods remain in active use:

- `Iterable.forEach(Consumer<? super T>)`: iterates and applies an action.
- `Collection.removeIf(Predicate<? super E>)`: defaults to removing matching elements using an iterator; implementations can override to optimize or define behavior.
- `List.replaceAll(UnaryOperator<E>)`: replaces each element's value via an operator.
- `Map.getOrDefault(Object key, V defaultValue)`: returns the value mapped to the key or the fallback under `Map`'s contract.
- `Map.forEach(BiConsumer<? super K,? super V>)`: processes each key/value pair.

Example placed inside a method:

~~~java
List<String> labels = new ArrayList<>(List.of("ok", "", "ready"));
labels.removeIf(String::isEmpty);
labels.replaceAll(String::toUpperCase);
// labels: ["OK", "READY"]
~~~

Requires `import java.util.*`. `List.of` was added in Java 9, while `removeIf` and `replaceAll` have existed since Java 8. Here a mutable `ArrayList` is constructed from the source list, so mutation operations make sense. Do not run `List.of(...).removeIf(...)` expecting mutation to succeed: lists from `List.of` are unmodifiable.

### Default Methods Do Not Mean API Evolution Is Always "Non-Breaking"

Adding a default method usually **reduces the requirement** to add a method to every implementation, yet it can still create **name/signature conflicts** with other interfaces or affect overload resolution and inheritance behavior in certain hierarchies. When evolving a public library, always test implementation types combining multiple interfaces and assess source, binary, and behavioral compatibility. Avoid the slogan "adding a default method is always unconditionally safe."

## 3. Default Methods Have No Instance State of Their Own

An interface can declare fields, though under Java rules those fields are all **`public static final`**, not instance fields attached separately to each object.

~~~java
interface Thresholds {
    int LIMIT = 100; // public static final
}
~~~

`LIMIT` is an interface constant. You **cannot** write:

~~~java
// ERROR – interfaces do not allow instance fields:
interface Invalid {
    private int count;
}
~~~

Since Java 9, interfaces can have **private helper methods** to reuse code among default/static methods, though that **adds neither constructors nor instance fields**. Private interface methods are also not inherited by implementing classes as a callable API.

However, a default method **can observe and mutate the implementing object's state** through methods exposed by the interface. Example:

~~~java
interface Adjustable {
    int value();
    void setValue(int value);

    default void increment() {
        setValue(value() + 1);
    }
}
~~~

`increment()` does not own a `value` field; it calls two abstract methods to ask the implementation to store state. If the implementation uses mutable state, the behavior still produces side effects. Thus, "interfaces have no instance fields" **does not mean** "default methods are always pure functions" or "automatically thread-safe."

Conversely, an abstract class can hold `private final String id` and force every subclass through a constructor to enforce shared invariants. This is a strong advantage when classes share a genuine state model.

## 4. Abstract Classes: Sharing State, Workflows, and Invariants

An abstract class fits when variants genuinely belong to **the same family of objects**, sharing data and rules that must be enforced consistently.

~~~java
abstract class AbstractAccount {
    private final String accountId;
    private long balance;

    protected AbstractAccount(String accountId, long openingBalance) {
        this.accountId = java.util.Objects.requireNonNull(accountId);
        if (openingBalance < 0) {
            throw new IllegalArgumentException("negative balance");
        }
        this.balance = openingBalance;
    }

    public final String accountId() { return accountId; }

    public final long balance() { return balance; }

    protected final void add(long amount) {
        if (amount < 0) throw new IllegalArgumentException("negative amount");
        balance = Math.addExact(balance, amount);
    }

    public abstract String accountType();
}
~~~

This is an **illustrative class declaration** with no `main`. Note that `Math.addExact` checks overflow, yet the snippet is not complete enough for a real accounting system—it lacks concurrency control, transactional consistency, and data access. Its goal is to illustrate **holding state and centralizing invariants**.

An abstract class can:
- Initialize state through constructors and validate conditions before the object becomes usable.
- Keep fields `private`, exposing getters or controlled `protected` operations.
- Use `final` on methods subclasses must not break invariants on.
- Have multiple concrete methods alongside abstract methods.
- Have `protected` abstract methods when they do not need to satisfy a `public` interface contract.
- Implement one or more interfaces to participate in shared capabilities.

**Do not choose an abstract class merely because two lines of code look alike.** If types do not share a lifecycle and invariants, consider utilities, helpers, composition, or an appropriate default method. Abstract classes also impose an **inheritance constraint**: a class that already `extends` another class cannot `extends` another abstract base class.

## 5. Combining Both: One Class with State and Multiple Capabilities

Java allows a class to **extend an abstract/concrete class** while **implementing multiple interfaces**:

~~~java
interface Identified {
    String id();
    default boolean hasId() { return !id().isBlank(); }
}

interface Priced {
    int amount();
    default String receipt() { return "receipt:" + amount(); }
}

abstract class BaseEntity implements Identified {
    private final String id;

    protected BaseEntity(String id) {
        this.id = java.util.Objects.requireNonNull(id);
    }

    @Override public final String id() { return id; }
    public abstract String kind();
}

final class Order extends BaseEntity implements Priced {
    private final int amount;

    Order(String id, int amount) {
        super(id);
        this.amount = amount;
    }

    @Override public int amount() { return amount; }
    @Override public String kind() { return "order"; }
}
~~~

These are **illustrative declarations** (which can reside in one file with a single appropriate top-level `public` class). For `Order`:

- `BaseEntity` is responsible for **the ID, constructor, and storing identity**.
- `Identified` defines the **`id()` contract** and supplies default `hasId()`.
- `Priced` defines the **`amount()` contract** and supplies default `receipt()`.
- `Order` implements concrete behaviors `kind()` and `amount()`.

Classes are not forced to pick "default method **or** abstract class"; in many good designs, they **complement** each other.

A sound mental model is: **interfaces describe *what it can do***, while abstract classes describe *what kind of object it is / which shared state and invariants it holds*. For instance, completely unrelated objects can still be `Priced` without sharing `BaseEntity`.

### Why Avoid Overly Large Abstract Classes?

If `BaseEntity` accumulates every capability such as auditing, pricing, notifications, serialization, and validation, many subclasses inherit behaviors they do not need. Using small, capability-named interfaces with narrowly scoped default methods usually produces a cleaner model. When an implementation requires heavy resources or complex state, place logic in **services/composition** rather than cramming everything into default methods.

## 6. Priority Rules: Class Methods vs. Interface Methods

This is the easiest area to misunderstand when comparing default methods with abstract classes.

### 6.1. Concrete Instance Methods in a Superclass Take Priority

~~~java
interface Greeting {
    default String greet() { return "interface"; }
}

class BaseGreeting {
    public String greet() { return "class"; }
}

class ChildGreeting extends BaseGreeting implements Greeting {
}
~~~

`new ChildGreeting().greet()` returns `"class"`. The inherited class implementation `greet()` takes priority over the interface default method with the same signature. A helpful shorthand is **"class wins"**, though understand it refers to **valid concrete class methods** and specific inheritance/override rules, not that every class-originated method automatically beats every default.

In the complete runnable program in Section 9, this is demonstrated by `classWins=class`.

### 6.2. An Abstract Method in a Superclass Does Not Become a Default Implementation

~~~java
interface AutoCheck {
    default String check() { return "default-check"; }
}

abstract class NeedsCheck {
    public abstract String check();
}

// Concrete subclass must supply an implementation:
class ExplicitCheck extends NeedsCheck implements AutoCheck {
    @Override public String check() { return "explicit-check"; }
}
~~~

A concrete class must satisfy abstract methods it inherits from its class hierarchy. **Do not assume that default `AutoCheck.check()` will automatically fill in abstract `NeedsCheck.check()`.** Removing the override in `ExplicitCheck` causes the compiler to report that the concrete class still has an unimplemented abstract method. This case is also included in the Java 17 demo later.

This is an important design distinction: an abstract class can intentionally **force every subclass branch to make a decision**, rejecting an unrelated interface default method from accidentally serving as the implementation.

### 6.3. Same Interface with a Default Method, Explicit Class Override

~~~java
interface Described {
    default String description() { return "generic"; }
}

class Detailed implements Described {
    @Override
    public String description() {
        return "detailed";
    }
}
~~~

The class's overriding method must have visibility compatible with the **public** interface contract. You cannot implement `description()` as `protected` or package-private to narrow access.

In an abstract class, a concrete method can also override an interface default to unify behavior across all subclasses. If the designer marks that implementation `final`, subclasses cannot alter it; an interface default method itself cannot be declared `final`.

## 7. Conflicts Between Multiple Default Methods: Must Be Resolved Explicitly

A class can implement multiple interfaces. If both supply default methods **with the same signature and different implementations**, Java **does not arbitrarily pick** the interface appearing earlier or later in `implements`.

~~~java
interface Alpha {
    default String label() { return "A"; }
}

interface Beta {
    default String label() { return "B"; }
}

// ERROR: cannot inherit two same-signature defaults as-is.
class Ambiguous implements Alpha, Beta {
}
~~~

This code **intentionally fails to compile** and serves only to explain conflicts. How to resolve it:

~~~java
final class Resolved implements Alpha, Beta {
    @Override
    public String label() {
        return Alpha.super.label() + "+" + Beta.super.label();
    }
}
~~~

`Resolved.label()` **explicitly** chooses how to combine both interfaces' behaviors, returning `"A+B"`. The syntax `Alpha.super.label()` accesses the default implementation of an **eligible direct superinterface** from the implementing class; this differs from `super.label()`, which targets the superclass.

You can also override and write a completely new implementation if you do not wish to combine them. What matters is that **the programmer decides which contract is right**, rather than leaving it to interface listing order.

### When a Subinterface Itself `extends` Multiple Interfaces

~~~java
interface Left {
    default String name() { return "L"; }
}

interface Right {
    default String name() { return "R"; }
}

// ERROR: inherits two override-equivalent defaults without handling them.
interface Broken extends Left, Right {
}

// CORRECT:
interface Combined extends Left, Right {
    @Override
    default String name() {
        return Left.super.name() + Right.super.name();
    }
}
~~~

A subinterface must also resolve the conflict by overriding rather than waiting for an implementing class.

**One default method and one abstract method with the same signature** inherited from two interfaces without an appropriate priority relationship can also cause a compile-time conflict. Do not rely on "default beats abstract"; the subinterface should explicitly override to lock down behavior.

### Specificity of the Interface Hierarchy Also Matters

If a subinterface overrides a superinterface's default method, the implementation from **the more specific subinterface** is seen under inheritance rules; there are no "two independent defaults" to resolve merely because they appear along two paths. However, do not simplify every scenario to "the closer interface always wins": check **signatures, subinterface relationships, and overrides** per the JLS.

## 8. What Cannot Be Turned into a Default Method?

Several restrictions on default methods distinguish them from concrete methods of abstract classes.

### 8.1. Do Not Declare Defaults for `Object` Methods

~~~java
interface InvalidObjectDefault {
    // ERROR: a default method cannot be override-equivalent to a
    // public non-private method of java.lang.Object.
    default String toString() { return "value"; }
}
~~~

This code **intentionally fails to compile**. Java forbids interfaces from defining default implementations override-equivalent to `public` non-private instance methods of `Object`, such as `toString()`, `equals(Object)`, and `hashCode()`. The reason is that every implementing class already inherits from `Object`.

Classes (including abstract classes) can freely provide concrete `public String toString()` overrides when appropriate. If an interface needs to prescribe formatting, define a differently named method like `displayText()` and let classes decide whether to call it from `toString()`.

### 8.2. No Constructors or Instance Fields in Interfaces

Default methods contain code, yet do not allow interfaces to be instantiated with `new Interface()`. An interface can only be implemented by objects of classes, anonymous classes, or via lambdas when it is a functional interface. The actual object remains an **instance of a class**, with lifecycle and state owned by that class.

### 8.3. No `final`, `protected`, or `private default` Modifiers

Default methods are **public instance methods** of an interface and permit overriding. If you only need helpers hidden from the contract, since **Java 9** you can use `private` methods in an interface (declared without `default`), or extract appropriate helpers. Abstract classes can use `private`, `protected`, and `final` methods for each role.

### 8.4. Default Methods Are Not "Free" Regarding Side Effects or Concurrency

A default method can invoke `setValue`, traverse collections, trigger callbacks, throw exceptions, or run I/O. There are no automatic guarantees of atomicity, transactions, retries, idempotency, or thread safety. All rules of the concrete implementation still apply.

### 8.5. Distinguishing `static`, `private`, and `default` Interface Methods

| Interface method kind | Counted as abstract contract? | Inherited as instance method? | Use case |
| --- | --- | --- | --- |
| `void run();` (abstract) | Yes, after inheritance rules | Yes | Concrete classes must implement |
| `default void run() { ... }` | No | Yes, unless overridden/conflicting | Default instance behavior |
| `static Helper create() { ... }` | No | **No** via instance call syntax | Invoked via declaring interface name |
| `private void helper() { ... }` (Java 9+) | No | No | Helper used internally inside the interface |

Adding default methods to a **functional interface** does not increase the abstract method count, so if the interface still has one functional method per the JLS, lambdas still work. By contrast, an **abstract class—even with only one abstract method—does not** become a functional interface and cannot take a lambda directly as a target type.

## 9. Complete Program: Inheritance, State, Conflicts, and Priority

The following example is self-contained, uses **JDK 17+**, and demonstrates cases still applicable today. Save the code as **DefaultVsAbstractDemo.java**:

~~~java
import java.util.Objects;

public class DefaultVsAbstractDemo {
    interface Identified {
        String id();
        default String summary() { return "interface:" + id(); }
        default boolean hasId() { return !id().isBlank(); }
    }

    interface Priced {
        int amount();
        default String receipt() { return "receipt:" + amount(); }
    }

    abstract static class BaseEntity implements Identified {
        private final String id;

        protected BaseEntity(String id) {
            this.id = Objects.requireNonNull(id);
        }

        @Override public final String id() { return id; }
        @Override public String summary() { return "base:" + id; }

        public abstract String kind();

        protected String detail() {
            return kind() + "#" + id.length();
        }
    }

    static final class Order extends BaseEntity implements Priced {
        private final int amount;
        Order(String id, int amount) {
            super(id);
            this.amount = amount;
        }
        @Override public String kind() { return "order"; }
        @Override public int amount() { return amount; }
    }

    interface Alpha {
        default String label() { return "A"; }
    }
    interface Beta {
        default String label() { return "B"; }
    }
    static final class Resolved implements Alpha, Beta {
        @Override public String label() {
            return Alpha.super.label() + "+" + Beta.super.label();
        }
    }

    static class BaseGreeting {
        public String greet() { return "class"; }
    }
    interface Greeting {
        default String greet() { return "interface"; }
    }
    static final class ChildGreeting extends BaseGreeting implements Greeting { }

    interface AutoCheck {
        default String check() { return "default-check"; }
    }
    abstract static class NeedsCheck {
        public abstract String check();
    }
    static final class ExplicitCheck extends NeedsCheck implements AutoCheck {
        @Override public String check() { return "explicit-check"; }
    }

    public static void main(String[] args) {
        Identified record = new Order("O-7", 120);
        Order order = (Order) record;

        System.out.println("summary=" + record.summary());
        System.out.println("id=" + record.id() + ",valid=" + record.hasId());
        System.out.println("kind=" + order.kind() + ",detail=" + order.detail());
        System.out.println("receipt=" + order.receipt());
        System.out.println("conflict=" + new Resolved().label());
        System.out.println("classWins=" + new ChildGreeting().greet());
        System.out.println("abstractRequires=" + new ExplicitCheck().check());
    }
}
~~~

Run from the directory containing the file:

~~~bash
javac --release 17 -encoding UTF-8 DefaultVsAbstractDemo.java
java DefaultVsAbstractDemo
~~~

Stdout **verified by compilation and execution**:

~~~text
summary=base:O-7
id=O-7,valid=true
kind=order,detail=order#3
receipt=receipt:120
conflict=A+B
classWins=class
abstractRequires=explicit-check
~~~

### Line-by-Line Explanation

1. `Identified record = new Order(...)`: the variable is declared with the interface type, while the object is an `Order` with superclass `BaseEntity`. This is standard polymorphism.
2. `record.summary()` produces `base:O-7`, **not** `interface:O-7`, because `BaseEntity` overrode default `Identified.summary()` with a concrete method.
3. `record.hasId()` uses the interface default method and calls `id()` implemented by `BaseEntity`; the string `"O-7"` is non-blank, returning `true`. `String.isBlank` was added in **Java 11**.
4. `order.kind()` is implemented by the concrete class from the base's abstract method; `detail()` is a concrete method from the abstract class that calls `kind()` polymorphically and appends `#` with the ID length of 3.
5. `order.receipt()` uses the default method from the `Priced` interface, returning `receipt:120`. Thus `Order` combines state from the base class and pricing capability without inheriting an extra superclass.
6. `Resolved.label()` resolves the default method conflict using `Alpha.super.label()` and `Beta.super.label()`, producing `A+B`.
7. `ChildGreeting` inherits concrete `greet()` from class `BaseGreeting`; this method beats the same-signature default of interface `Greeting`, so `classWins=class`.
8. `NeedsCheck.check()` is an abstract superclass method. `AutoCheck` has a matching default, yet does not automatically supply the implementation for concrete `ExplicitCheck`; the subclass overrides and returns `explicit-check`.

The intentionally invalid snippets in Sections 7–8 **are not placed in the runnable file**, as they would cause deliberate compile errors.

## 10. Design Choices in Real-World Scenarios

### Case A: Unrelated Objects Sharing One Capability

For example, invoices, inventory records, and service fees may all "have a monetary amount" without sharing identity or lifecycle. Using a `Priced` interface with `amount()` and `receipt()` can make more sense than forcing all of them to extend `AbstractPricedObject`. Classes remain free to extend another class if needed.

**Criterion:** classes share a **capability contract** without sharing state structure or initialization rules.

### Case B: A Whole Family of Objects Must Share State and Invariants

For example, multiple account types must all have an immutable account ID, valid balance, controlled updates, and a shared initialization flow. An abstract class with a constructor and `protected`/`final` methods centralizes constraints better than copy-pasting code into every implementation.

**Criterion:** shared **identity, lifecycle, invariants, and substantial implementation**.

### Case C: Needing Both a Base Class and Multiple Capabilities

The `Order extends BaseEntity implements Priced` pattern is a common choice: the base holds data, interfaces express behavior. If a capability requires extensive state or its own dependencies, consider **composition**: the object holds a member service and default methods coordinate only through public contracts when genuinely needed.

### Case D: Public API Wishing to Add an Operation

You can consider adding a default method with a sensible implementation built on existing abstract methods:

~~~java
interface HasCode {
    String code();

    default boolean hasCode() {
        String current = code();
        return current != null && !current.isBlank();
    }
}
~~~

`hasCode()` provides a common check without making implementing classes repeat it. **However**, if the default implementation does not make sense for all objects, do not add it merely to avoid bumping the API version; a new method with a clear contract or a new interface may be safer.

### Case E: Staged Framework Logic

If a framework wants to preserve a workflow's structure while letting subclasses customize a few "hooks," the **Template Method pattern** in an abstract class is usually a good fit:

~~~java
abstract class TaskPipeline {
    public final void execute() {
        validate();
        process();
    }

    protected void validate() {
        // Can be overridden if the contract permits.
    }

    protected abstract void process();
}
~~~

This is an **illustrative class declaration**, not a standalone program. `execute()` is `final` to lock the sequence, `process()` requires subclasses to implement it, and `validate()` has a default implementation. Interface default methods can create shared behavior, yet lack the same ability to **hold state and `final` instance template methods** directly in the interface.

## 11. Frequently Misunderstood API Decisions

### Do Default Methods Make Interfaces "Like Abstract Classes"?

They are similar in **having some pre-implemented methods**, yet differ in:
- ability to own instance fields;
- constructors/invariants;
- number of superclasses allowed;
- visibility/finality of instance methods;
- conflict/overriding rules.

Say **"default methods let interfaces provide behavior,"** not "interfaces have become abstract classes."

### Can You Have an Abstract Class Without Any Abstract Methods?

Yes. `abstract class Holder { ... }` is valid even when every method is concrete. `abstract` then prevents direct instantiation of that class. Whether to do so is a design choice; it is commonly used to define a base class that is conceptually incomplete even though its code has implementations.

### Can You Have an Interface with Only Default Methods?

Yes. An interface can have default methods and no dedicated abstract methods of its own (aside from inherited member rules). It remains a normal interface and is **not necessarily** a functional interface. Do not try to use a lambda to implement an interface without a SAM contract.

### Can `InterfaceName.super.method()` Be Used Anywhere?

No. This syntax has **context and superinterface relationship constraints** under the JLS. It cannot be treated as a static call or invoked from an unrelated class. For superclass methods, use `super.method()` per class rules. If reusing default behavior across complex hierarchies, verify with the compiler for your target JDK.

### When a Class Inherits an `Object` Implementation, Does an Interface Default Win?

You cannot declare an interface default override-equivalent to public non-private methods of `Object` such as `toString()`. Classes can override `toString()` themselves, or expose an interface method `displayText()` and let the class decide how to use it. Do not use interface defaults to replace `Object`'s core contract.

### Can a Default Method Return `void` and Have Side Effects?

Yes. `Iterable.forEach` is a default method taking a `Consumer` and returning nothing. Returning `void` says nothing about safety or concurrency; side effects must be designed explicitly.

## 12. Checklist Before Choosing Default Method vs. Abstract Class

1. **Do objects share a state/invariant model?** If so, an abstract class may be the right tool; if only a capability, prefer an interface.
2. **Does a class need to combine multiple independent capabilities?** Java allows `implements` of many interfaces, but only one superclass.
3. **Do I need constructors, `private` fields, or `final` methods in the base?** Only abstract/concrete classes satisfy all of those.
4. **Is the default implementation valid for every legitimate implementation?** If not, do not force behavior into the interface.
5. **Is there already a same-signature default method in another interface?** Check conflicts and overrides.
6. **Does a superclass have a concrete or abstract method with the same signature?** Concrete class methods take priority; abstract class methods can force concrete subclasses to override.
7. **Does extending a public API break source/binary/behavioral compatibility?** Test with multiple-inheritance implementations.
8. **Do state and side effects impact concurrency?** The `default` keyword does not grant thread safety, nor does an abstract class automatically guarantee it.
9. **Is there a risk of forcing classes without a true "is-a" relationship into a shared base?** Consider interfaces and composition.
10. **Can it be expressed more clearly with a helper/service instead of inheritance?** Do not abuse either default methods or abstract classes merely to reuse a few lines.

## 13. Common Mistakes

| Misconception / problematic code | Explanation | Correct approach |
| --- | --- | --- |
| "Default methods let interfaces hold instance fields" | Interface fields are `public static final`, not per-object fields | Store state in classes or components; interfaces invoke contracts |
| "Default methods have package-private access" | Confusing the `default` keyword with *default access* | Interface default methods are public |
| "Abstract classes must have abstract methods" | Can be abstract to prohibit direct instantiation | Do not equate the keyword with method count |
| "Having default methods means never implementing any methods" | Interfaces still have abstract contracts | Concrete classes must fulfill remaining contracts |
| "Java has multiple class inheritance because of multiple default methods" | Only multiple inheritance of interface contracts/behavior, not class state and constructors | `extends` one class, `implements` many interfaces |
| "Two same-signature default methods automatically pick the first interface" | Java reports a conflict in many cases | Override explicitly and call `Interface.super` if needed |
| "Default methods always beat superclass abstract methods" | Abstract methods from classes follow different priority rules | Concrete subclasses implement the method |
| "When class and interface share a signature, interface wins because it is newer" | Concrete class implementations take precedence | Check inherited/overridden class methods |
| "Default methods can be `final`" | Interface defaults cannot have the `final` modifier | To lock down behavior, consider a `final` method in a class |
| "`default toString()` in an interface is valid" | JLS forbids default methods override-equivalent to public `Object` instance methods | Use a differently named interface method or override in the class |
| "You can call `new AbstractBase()` because the class has a constructor" | Abstract classes cannot be instantiated directly | Create a concrete subclass; base constructors run via `super` |
| "Default methods are always pure and thread-safe" | Can mutate state indirectly and perform I/O | Design concurrency and side effects explicitly |
| "Adding a default to a public interface never breaks compatibility" | Can introduce conflicts or change inheritance semantics | Test multi-interface combinations and API upgrades |
| "An abstract class is a functional interface if it has one abstract method" | Functional interfaces must be interfaces per the JLS | Use an `@FunctionalInterface` interface for lambdas |
| "`List.of` is mutable like `ArrayList`" | Lists from `List.of` are unmodifiable | Use `new ArrayList<>(List.of(...))` when mutation is needed |
| "Use default methods to share `private` fields across classes" | Interfaces do not own per-instance fields | Use an abstract base or composition |

## 14. Self-Check Questions

1. Distinguish `default String name()` in an interface from concrete `String name()` in an abstract class. Do they have the same default access level?
2. Why does `interface Priced { int amount(); default String receipt() {...} }` not need to know how `Order` stores `amount`?
3. What benefits does an abstract class with a constructor taking `id` and a `private final id` field provide compared to an interface with default `id()`?
4. Write a class `Order extends BaseEntity implements Priced`. Identify which methods come from the base class, the interfaces, and the subclass itself.
5. If a class extends `BaseGreeting` having concrete `greet()`, and simultaneously implements an interface with default `greet()`, which method executes?
6. If a superclass declares `abstract String check()`, and an independent interface has `default String check()`, can a concrete subclass skip overriding? Why?
7. Two interfaces both have `default String label()`; resolve the conflict by overriding in the class and combining both strings.
8. Can you write a `default` `toString()` method in an interface? If formatting support is needed, what API naming should you use?
9. Explain why adding `default void log()` to a public interface can carry risk even if it does not force every implementation to add the method.
10. An interface has default `increment()` calling `setValue(value()+1)`. Does it have its own state, and what must be watched if multiple threads invoke it concurrently?
11. Propose how to divide responsibilities among interfaces, abstract classes, and services for objects that share service fees yet differ in persistence workflows.
12. Why can `@FunctionalInterface` contain default methods, whereas an abstract class with a single abstract method cannot serve as a target type for a lambda?

## Standard References Still Applicable

- [Java Language Specification — Interfaces, `9.4` and `9.4.1`](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html#jls-9.4)
- [Java Language Specification — Inheriting Methods with Override-Equivalent Signatures, `8.4.8.4`](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.4.8.4)
- [Java Language Specification — Abstract Classes, `8.1.1.1`](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.1.1.1)
- [Java SE 17 — Iterable.forEach](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Iterable.html#forEach(java.util.function.Consumer))
- [Java SE 17 — Collection.removeIf](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collection.html#removeIf(java.util.function.Predicate))
- [Java SE 17 — List.replaceAll](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/List.html#replaceAll(java.util.function.UnaryOperator))
- [Java SE 17 — Map.getOrDefault](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html#getOrDefault(java.lang.Object,java.lang.Object))

**Conclusion:** Choose an **interface default method** when you need to provide shared behavior for **a capability contract** applicable across multiple class hierarchies. Choose an **abstract class** when multiple classes genuinely share **identity, constructors, instance state, invariants, and core workflows**. Both can be combined, provided you understand the rules: **class methods take priority, abstract class methods can still force overrides, and default conflicts must be resolved explicitly**. Design intent matters more than maximizing code reuse through inheritance.
