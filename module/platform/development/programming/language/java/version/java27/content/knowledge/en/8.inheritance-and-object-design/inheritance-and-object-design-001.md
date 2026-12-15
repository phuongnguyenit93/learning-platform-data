# Class Inheritance, Object, and Subtyping

In Java 27, **class inheritance** lets you build a specialized class from a more general class. A subclass can use inherited members, add its own state and behavior, and override overridable methods. **Subtyping** allows an object of a specific type to be used wherever a more general type is expected. This is the foundation of polymorphism in Java.

Inheritance is useful when objects genuinely share an *is-a* relationship ("is a kind of"). However, modern Java also provides interfaces, records, sealed classes, and composition to express contracts or reuse behavior. Understanding the differences helps you design extensible systems without creating unnecessary class hierarchies.

## 1. Superclasses, Subclasses, and `extends`

An ordinary class uses the `extends` keyword to specify **one direct superclass**:

```java
class Document {
    public String category() {
        return "Document";
    }
}

class Invoice extends Document {
    public String invoiceNumber() {
        return "INV-2026-001";
    }
}
```

`Invoice extends Document` indicates that `Invoice` is a direct subclass of `Document`. An `Invoice` object can call both the inherited `category()` method and the `invoiceNumber()` method declared by the subclass:

```java
Invoice invoice = new Invoice();
System.out.println(invoice.category());      // Document
System.out.println(invoice.invoiceNumber()); // INV-2026-001
```

Key terms to distinguish:

| Term | Meaning | In the example |
|---|---|---|
| Superclass | A parent class that provides part of the behavior and state | `Document` |
| Subclass | A child class that specializes the superclass | `Invoice` |
| `extends` | Declares the direct superclass of an ordinary class | `Invoice extends Document` |
| Inherited members | Members that the subclass inherits according to access and inheritance rules | `category()` |
| Subtype | A type that can be used in contexts expecting a supertype or superinterface | `Invoice` is a subtype of `Document` |

An ordinary Java class can `extends` only one direct superclass. However, a class can indirectly inherit from multiple classes in a chain, such as `SpecialInvoice extends Invoice extends Document`, **if** `Invoice` allows extension. Java does not support direct multiple class inheritance (`class X extends A, B` is a syntax error), because that creates complex conflicts over state and methods.

## 2. `java.lang.Object` as the Root of the Class Hierarchy

`Object` belongs to the `java.lang` package, which is automatically imported into every Java source file. **Every class has `Object` in its superclass chain**, directly or indirectly. If an ordinary class has no `extends` clause, its implicit direct superclass is `Object`.

```java
class Customer { }           // implicitly extends Object
class PremiumCustomer extends Customer { }

Object first = new Customer();
Object second = new PremiumCustomer();
```

Relationship diagram:

```mermaid
flowchart TD
    O["java.lang.Object"] --> C["Customer"]
    C --> P["PremiumCustomer"]
```

`Object` **has no superclass**. It is the sole exception at the root of the class hierarchy. Arrays are also objects and can be referenced through the `Object` type:

```java
Object text = "Java 27";    // String is a subclass of Object
Object numbers = new int[] {1, 2, 3};

System.out.println(text.getClass().getSimpleName());    // String
System.out.println(numbers.getClass().isArray());        // true
```

Primitive types such as `int`, `boolean`, or `double` are not subclasses of `Object`. For example, `Object value = 10;` is accepted through **boxing** from `int` to `Integer`, followed by a reference widening conversion to `Object`; `int` itself does not inherit from `Object`.

### Common Methods of `Object`

| Method | Role | Design notes |
|---|---|---|
| `toString()` | Produces a string representation of the object | Can be overridden to support logging/observability; avoid exposing sensitive data |
| `equals(Object)` | Compares equality according to the type's contract | `Object`'s default compares reference identity; value types usually need to override it |
| `hashCode()` | Provides a hash code for structures such as `HashMap` and `HashSet` | If you override `equals`, you must generally override `hashCode` consistently |
| `getClass()` | Returns the `Class<?>` representing the actual runtime class | This is a `final` method and cannot be overridden |

`Object` also has APIs related to monitor-level synchronization and object cloning. In new programs, prefer high-level concurrency utilities and explicit copying contracts. The `finalize()` method is **deprecated for removal** and must not be used to manage resource lifecycles; for resources that need closing, prefer `AutoCloseable` and `try`-with-resources.

## 3. Complete Example: Inheritance and Dynamic Polymorphism

A program can declare an abstract superclass containing shared rules and a subclass that implements specific behavior. The following example can be placed entirely in `InheritanceDemo.java`:

```java
import java.util.Objects;

public class InheritanceDemo {
    public static void main(String[] args) {
        Message message = new EmailMessage("lan@example.com", "Hello");

        System.out.println(message.recipient());
        System.out.println(message.summary());
        System.out.println(message.getClass().getSimpleName());
    }
}

abstract class Message {
    private final String recipient;

    protected Message(String recipient) {
        this.recipient = Objects.requireNonNull(recipient, "recipient");
    }

    public final String recipient() {
        return recipient;
    }

    public abstract String summary();
}

final class EmailMessage extends Message {
    private final String content;

    EmailMessage(String recipient, String content) {
        super(recipient);
        this.content = Objects.requireNonNull(content, "content");
    }

    @Override
    public String summary() {
        return "Email to " + recipient() + ": " + content;
    }
}
```

Compile and run with JDK 27:

```bash
javac --release 27 InheritanceDemo.java
java InheritanceDemo
```

Output:

```text
lan@example.com
Email to lan@example.com: Hello
EmailMessage
```

A key point: the `message` variable has the **declared type** `Message`, while the actual runtime object is `EmailMessage`. When `message.summary()` is called, the JVM selects the overridden implementation in `EmailMessage`. This is **runtime polymorphism** (dynamic dispatch) for instance methods.

Meanwhile, the compiler only allows calling methods exposed by the `Message` type. If only `EmailMessage` has a `subject()` method, you cannot call `message.subject()` directly even though the runtime object is `EmailMessage`, unless you refine or narrow to an appropriate type.

## 4. Constructors, `super`, and Subclass Access

**Constructors are not inherited.** Each class declares the constructors used to create objects of that type. A subclass constructor must ensure that a valid superclass constructor is invoked to initialize the state owned by the superclass.

Example:

```java
class Account {
    private final String id;

    protected Account(String id) {
        this.id = Objects.requireNonNull(id, "id");
    }

    public final String id() {
        return id;
    }
}

final class SavingsAccount extends Account {
    private final int interestBasisPoints;

    SavingsAccount(String id, int interestBasisPoints) {
        super(id);
        this.interestBasisPoints = interestBasisPoints;
    }

    public int interestBasisPoints() {
        return interestBasisPoints;
    }
}
```

In this example, `import java.util.Objects;` is required. The statement `super(id)` calls `Account`'s constructor; the superclass validates and stores the identifier. After superclass initialization completes, the subclass constructor proceeds to initialize its own state.

If no explicit constructor invocation is written, Java normally inserts an implicit `super()` call. When the superclass has no accessible no-argument constructor, you must specify an appropriate constructor using `super(...)`. **Do not assume** a subclass automatically receives constructors with the same parameters as its superclass.

A `super.method()` call can be used when a subclass method needs to extend the behavior of the superclass:

```java
class Report {
    public String title() {
        return "Report";
    }
}

class SalesReport extends Report {
    @Override
    public String title() {
        return super.title() + " - Sales";
    }
}
```

Here `super.title()` selects `Report`'s implementation, whereas `this.title()` from another method dispatches to the version appropriate for the current object.

### Important Access Boundaries

- `public`: accessible wherever the class and member are permitted to be used under package/module rules.
- `protected`: accessible within the same package and in subclasses in other packages under Java's access rules; it does not mean "any code holding a subclass instance can access it."
- No modifier (package-private): accessible only within the same package; it does not automatically become public when a subclass resides in another package.
- `private`: private members of the superclass remain part of the object's implementation, but the subclass cannot access them directly by name as inherited members. Use an appropriate superclass API instead.

Good practice is to keep state `private`, expose necessary methods, and use `protected` only for intentionally designed extension points. Making too many fields `protected` tightly couples subclasses to the superclass's implementation details.

## 5. Overriding, Overloading, and `static` Members

**Overriding** occurs when a subclass provides a new version of an instance method with a compatible signature to an inherited method. Use `@Override` so the compiler verifies that you are actually overriding:

```java
class Animal {
    public String sound() {
        return "Sound";
    }
}

final class Dog extends Animal {
    @Override
    public String sound() {
        return "Woof";
    }
}

Animal animal = new Dog();
System.out.println(animal.sound()); // Woof
```

For an overridden instance method call, the **actual runtime type of the object** determines which implementation runs. The static type of the expression still determines which methods are allowed to be called and which overload resolution rules apply at compile time.

**Overloading** is declaring methods with the same name but different parameter lists. It does not require an inheritance relationship:

```java
void send(String text) { /* ... */ }
void send(String text, int priority) { /* ... */ }
```

Do not confuse **hiding** of `static` methods or fields with overriding. A `static` method is selected by type and class name at compile time and does not participate in dynamic polymorphism like an instance method:

```java
class Parent {
    static String type() { return "Parent"; }
    String name() { return "Parent"; }
}

class Child extends Parent {
    static String type() { return "Child"; }

    @Override
    String name() { return "Child"; }
}

Parent value = new Child();
System.out.println(value.name());  // Child: instance method dispatch
System.out.println(Parent.type()); // Parent: explicit call via class
System.out.println(Child.type());  // Child: subclass static method
```

Calling static methods via the class name makes the intent clear. Avoid redeclaring fields with the same name in a subclass because field access does not follow instance method overriding; this easily causes confusion when referencing through a superclass type.

### Constraints on Overriding

| Rule | Meaning |
|---|---|
| Compatible signature | Name and parameters must satisfy overriding rules; changing the parameter list creates an overload |
| Return type | A narrower return type may be used for reference types under *covariant return* rules |
| Access level | Must not reduce the accessibility of the overridden method |
| Checked exceptions | Must not arbitrarily broaden the checked exceptions beyond the superclass declaration |
| `final` instance method | Cannot be overridden |
| `private` method | Not inherited or overridden in the standard sense |
| `static` method | Can be hidden according to the corresponding rules; no dynamic dispatch |

Example of a covariant return:

```java
class Factory {
    Number create() { return 1; }
}

class IntegerFactory extends Factory {
    @Override
    Integer create() { return 42; }
}
```

`Integer` is a subtype of `Number`, so returning `Integer` is valid when overriding `create()`. With primitive return types, you cannot arbitrarily change the type in this way.

## 6. Subtyping and Reference Assignment

Class inheritance is one way to form a subtype relationship, but **subtyping is broader than the superclass–subclass relationship**: a class implementing an interface is also a subtype of that interface, and an interface can extend multiple other interfaces.

```java
interface Payable {
    void pay();
}

class Invoice implements Payable {
    @Override
    public void pay() {
        System.out.println("Paid");
    }
}

Payable payment = new Invoice();  // assign to interface type
Object object = payment;          // reference as Object
```

Assigning a value of a subtype to a variable of a supertype is called **upcasting**. When compatibility is known to the compiler, upcasting occurs implicitly and does not alter the object:

```java
Dog dog = new Dog();
Animal animal = dog;
Object object = animal;

System.out.println(dog == animal); // true: same object
```

`Dog`, `Animal`, and `Object` here are different reference types pointing to **the same object**. Upcasting does not create a copy or remove any members from the object; it only makes the set of operations the compiler allows through that variable more general.

### Downcasting and `instanceof` with Pattern Variables

Casting down to a subtype (*downcasting*) can fail if the actual object is not of that type:

```java
Animal animal = new Dog();
Dog dog = (Dog) animal; // valid at runtime because the actual object is a Dog
```

Conversely, casting an object of an incompatible class throws `ClassCastException`. In Java 27, the standard and clearest way to check and then use an object is **pattern matching for `instanceof`**:

```java
static void inspect(Animal animal) {
    if (animal instanceof Dog dog) {
        System.out.println(dog.sound());
    } else {
        System.out.println("Not a Dog");
    }
}
```

The pattern `Dog dog` both checks the type and binds the variable `dog` within the scope where the compiler proves the check succeeded. `instanceof` returns `false` for a `null` reference, so it cannot replace all explicit null checks required by an API contract.

If you need to match **one exact concrete class**, you can inspect `getClass()`. If you want to accept subtypes as well, `instanceof` or a common interface is usually more appropriate. Avoid scattering `getClass()` checks just to select different logic per subclass; consider polymorphism or pattern `switch` instead.

## 7. Inheriting from `Object`: Distinguishing Identity and Value Equality

In Java, two variables can reference the exact same object, or reference two distinct objects holding the same data:

```java
String first = new String("java");
String second = new String("java");

System.out.println(first == second);      // false: two different references
System.out.println(first.equals(second)); // true: String compares content
```

- `==` on two references checks whether they point to **the same object**.
- `equals(Object)` allows a class to define what constitutes **equality by value or type semantics**.
- If a class does not override `equals`, `Object`'s implementation is equivalent to reference identity (`==`) for two non-null references.

When defining a value class manually, keep the `equals` and `hashCode` contracts consistent. A simple example:

```java
import java.util.Objects;

public final class ProductId {
    private final String value;

    public ProductId(String value) {
        this.value = Objects.requireNonNull(value, "value");
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof ProductId that
                && value.equals(that.value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }

    @Override
    public String toString() {
        return value;
    }
}
```

Because `ProductId` is `final`, no subclass can alter the equality semantics defined here. If two `ProductId` instances have the same `value`, they are equal and produce the same hash code. If two objects are not equal, they **can** still have the same hash code; a hash code is not a unique identifier.

The `equals` contract includes reflexivity, symmetry, transitivity, consistency, and `x.equals(null)` returning `false`. `hashCode` must return the same result for two equal objects. If an object is used as a key in a `HashMap` or an element in a `HashSet`, the fields used to compute equality and hash code should remain immutable while the object resides in that structure.

### `record` as the Modern Way for Simple Data Carriers

If the primary purpose is simply to hold named data components, Java provides `record`:

```java
import java.util.Objects;

public record ProductId(String value) {
    public ProductId {
        Objects.requireNonNull(value, "value");
        if (value.isBlank()) {
            throw new IllegalArgumentException("ProductId must not be blank");
        }
    }
}
```

A `record` automatically generates a canonical constructor, accessors, `equals`, `hashCode`, and `toString` based on the declared components, with the ability to customize validation when needed. Every record is **implicitly `final`** and directly extends `java.lang.Record`, which itself extends `Object`. A record cannot `extends` an arbitrary class, but it can `implements` interfaces. Records are *shallowly immutable* data carriers; if a component holds a mutable object such as a modifiable `List`, you still need to consider defensive copies and internal immutability.

Choose a record when the model primarily represents values. Choose an ordinary class when an object has mutable state, a complex lifecycle, or needs specialized identity control. There is no need to build multi-layer inheritance hierarchies just to reuse `equals`, `hashCode`, and accessors.

## 8. How Do `abstract class`, `interface`, and `final class` Differ?

| Construct | Key characteristics | Appropriate use cases |
|---|---|---|
| `abstract class` | Can contain instance state, constructors, concrete methods, and abstract methods; subclasses use `extends` | Multiple subclasses genuinely share the same nature and need to share defined state/behavior |
| `interface` | Describes a behavioral contract; classes use `implements`; a class can implement multiple interfaces | Multiple unrelated object types need to share a capability |
| `final class` | Disallows inheritance by other classes | Types with complete semantics, value objects, or designs protecting invariants |
| `sealed class` / `sealed interface` | Restricts permitted direct subtypes | A domain with a controlled set of variants |
| `record` | A `final` class carrying a fixed set of components with built-in value methods | DTOs or data needing clear structure and component-based equality |

Example of a class extending `Account` while implementing multiple contracts:

```java
interface Auditable {
    String auditLabel();
}

interface Exportable {
    String export();
}

class BusinessAccount extends Account implements Auditable, Exportable {
    BusinessAccount(String id) {
        super(id);
    }

    @Override
    public String auditLabel() {
        return "Account " + id();
    }

    @Override
    public String export() {
        return id();
    }
}
```

In this example, `Account` is a superclass with a constructor and state, while `Auditable` and `Exportable` represent two capabilities of `BusinessAccount`. Java allows a class to implement multiple interfaces. An interface can also `extends` one or more other interfaces; this is interface inheritance, not multiple class inheritance.

An interface can declare `default` methods and `static` methods. However, an interface does not hold instance fields the way a class does. If two interfaces provide `default` methods with conflicting signatures, the implementing class may have to override the method to resolve the conflict explicitly.

## 9. Controlling the Inheritance Hierarchy with `sealed`, `non-sealed`, and `final`

Java 27 supports **sealed classes and interfaces** as a stable feature. They allow modeling a fixed set of permitted subtypes rather than letting arbitrary code extend the hierarchy.

```java
sealed abstract class Delivery permits StandardDelivery, ExpressDelivery {
    public abstract int estimatedDays();
}

final class StandardDelivery extends Delivery {
    @Override
    public int estimatedDays() {
        return 5;
    }
}

non-sealed class ExpressDelivery extends Delivery {
    @Override
    public int estimatedDays() {
        return 2;
    }
}
```

Here `Delivery` permits only `StandardDelivery` and `ExpressDelivery` as **direct** subtypes. `StandardDelivery` is declared `final`, preventing further extension. `ExpressDelivery` is `non-sealed`, so other classes can inherit from it under normal access rules.

A class directly extending a sealed class must declare one of the three allowed modifiers: `final`, `sealed`, or `non-sealed` (records and enums have their own implicit rules). Direct subtypes of a sealed type must satisfy the package or module constraints and `permits` list rules defined by the JLS.

In data modeling, combining a sealed interface with records is concise:

```java
sealed interface PaymentResult permits Paid, Rejected { }

record Paid(String transactionId) implements PaymentResult { }
record Rejected(String reason) implements PaymentResult { }

static String describe(PaymentResult result) {
    return switch (result) {
        case Paid paid -> "Paid: " + paid.transactionId();
        case Rejected rejected -> "Rejected: " + rejected.reason();
    };
}
```

A pattern `switch` over a sealed interface can check exhaustiveness at compile time. Because the two branches cover all permitted direct subtypes, the expression does not need a `default` branch for non-null values; **still define the contract for `null`**. If `result == null`, this `switch` throws `NullPointerException` unless `case null` is added.

These types are particularly useful when the model is not an unbounded open hierarchy, but a known set of outcomes such as `Paid`/`Rejected`, `Success`/`Failure`, or known event types. A record cannot extend a domain class, but it can implement a sealed interface.

## 10. Common Subtyping Pitfalls: Generics and Arrays

The relationship `Dog extends Animal` does not mean every composite type containing `Dog` is a subtype of the composite type containing `Animal`. This is especially important with generics.

### Generics Are Invariant in Type Arguments

Assume `Dog extends Animal`:

```java
List<Dog> dogs = List.of(new Dog());

// Invalid: List<Dog> is not a subtype of List<Animal>.
// List<Animal> animals = dogs;

List<? extends Animal> animals = dogs;
Animal animal = animals.get(0);
```

`List<? extends Animal>` allows **reading** elements as `Animal`, but you cannot arbitrarily add an `Animal`, `Dog`, or `Cat` to that list because the concrete element type might be another subtype. If an API primarily **writes `Dog` values into a structure**, `List<? super Dog>` may be appropriate. Choose type bounds based on actual read/write needs rather than unsafe casts.

One reason generics do not allow `List<Dog>` to become `List<Animal>` is that if such an assignment were legal, callers could insert a `Cat` into a list that is actually only allowed to hold `Dog` instances.

### Reference Arrays Are Covariant and Checked at Runtime

Unlike generics, Java reference arrays allow a subtype array to be assigned to a supertype array variable. As a result, a runtime error can occur when writing an element:

```java
class Cat extends Animal { }

Animal[] animals = new Dog[1];
animals[0] = new Cat(); // Throws ArrayStoreException at runtime
```

The actual array created is `Dog[]`, so it cannot hold a `Cat`. Although the compiler permits `animals[0] = new Cat()` based on the reference type `Animal[]`, the JVM checks the actual element type and rejects the assignment. When designing new APIs, prefer strongly typed generic collections when you need flexible object containers.

## 11. Choosing Inheritance, Interface, or Composition

**Composition** means a class holds a reference to a collaborating object and delegates work to it, rather than inheriting from a class that performs that work.

Example of a notification service:

```java
interface MessageSender {
    void send(String recipient, String content);
}

final class ReminderService {
    private final MessageSender sender;

    ReminderService(MessageSender sender) {
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    public void remind(String recipient) {
        sender.send(recipient, "You have an upcoming appointment");
    }
}
```

This example requires `import java.util.Objects;`. `ReminderService` **has a** `MessageSender`, but it **is not** a `MessageSender`. Composition therefore expresses the model more accurately than `ReminderService extends SomeSender`. You can swap the sender for an email implementation, a test logger, or another service without changing the class hierarchy.

Before choosing `extends`, ask:

1. Is the subclass truly **a kind of** the superclass in both data and behavior, or do you just want to reuse a few lines of code?
2. If a method expects the superclass, can it be replaced with any valid subclass without breaking the caller's assumptions?
3. Do the subclasses share the superclass's invariants and lifecycle, or do they need independent implementations?
4. Should external code be allowed to add subtypes, or should the hierarchy be restricted with `sealed`/`final`?
5. Would it be simpler to express the capability with an interface and reuse logic via composition?

This is how you apply the **Liskov Substitution Principle**: a subclass must uphold the promises made by the superclass API. For instance, if a superclass promises to allow withdrawing any valid amount without additional limits, a subclass should not secretly add a rejection rule that contradicts that contract. If two types have fundamentally different rules, a shared interface or separate abstractions are safer.

### When Is Each Option Appropriate?

| Scenario | Usually appropriate choice | Reason |
|---|---|---|
| Variants genuinely share state, invariants, and core behavior | `abstract class` + subclass | Models a common kind of object with shared implementation |
| Objects outside the same class family share a capability | `interface` + `implements` | Separates contract from implementation |
| Simply need another service to perform work | Composition | *Has-a* relationship; easy dependency substitution |
| Domain has a known set of variants and compiler exhaustiveness checks are desired | `sealed interface` / `sealed class` | Restricts permitted subtypes |
| Simple data with component-based equality | `record` | Concise code, clear data contract |
| Type has invariants that must be protected and should not be extended | `final class` | No subclasses can alter semantics |

## 12. Common Design Mistakes

### 12.1. Using `extends` Just for Code Reuse

A report-processing class should not `extends` a utility class merely because it needs a formatting method. It is better to create a service or utility with a clear responsibility and call it via composition. Class hierarchies should reflect the object model, not become a tight implementation dependency.

### 12.2. Misunderstanding `private` Members or Constructor Inheritance

`private` fields of a superclass must be accessed through intentionally exposed APIs. Superclass constructors must be called as part of object initialization, but they do not become constructors of the subclass. If the superclass only has parameterized constructors, the subclass must invoke an appropriate one.

### 12.3. Forgetting `@Override` or Creating Accidental Overloads

A typo or wrong parameter type can create a new method instead of overriding. Annotate overridden methods with `@Override` so the compiler catches mismatches. Never add the `static` modifier to a method intended to override an instance method.

### 12.4. Defining `equals` Without `hashCode`

Objects that compare equal via `equals` but produce different hash codes can cause `HashMap`/`HashSet` to behave unexpectedly. For simple value types, consider a record instead of writing the entire contract by hand. The two `ProductId` examples earlier are **two alternative implementations** of the same concept; do not declare both in the same package.

### 12.5. Downcasting Without Checking

Repeatedly having to downcast is often a sign that the abstraction is missing a shared behavior. If type-specific handling is still needed, prefer `instanceof` patterns or type-checked pattern `switch`. Do not assume every object of a supertype is a specific subtype.

### 12.6. Calling Overridable Methods from a Superclass Constructor

When a superclass constructor invokes an overridable instance method, Java can dispatch to the subclass implementation **before fields managed by the subclass constructor are fully initialized**. This easily creates subtle bugs. Avoid calling overridable methods in constructors; prefer initializing superclass fields directly and keeping extension hooks for after object construction completes.

### 12.7. Leaving a Class Hierarchy Open Arbitrarily

A superclass with critical invariants that allows any subclass to arbitrarily change behavior can lead to substitution bugs. Mark it `final` if extension is not supported, use `sealed` if only specific variants are defined, or expose controlled extension points via `protected`/abstract methods when truly needed.

## 13. Checklist for Building a Class Hierarchy

- Clearly establish the *is-a* relationship between superclass and subclass, and the role of interfaces.
- Document the contract of methods callers can invoke through the supertype.
- Encapsulate state with `private`; expose `protected` deliberately.
- Ensure constructors establish invariants properly and subclasses invoke a valid `super(...)`.
- Add `@Override` to overridden methods and check return type, exception, and access rules.
- Avoid relying on `getClass()` or casts to implement logic that polymorphism can handle.
- Verify `equals`/`hashCode` if the object has value semantics; consider using a record.
- Choose `final`/`sealed` to reflect extension intent; do not leave superclasses open unintentionally.
- Test using supertype variables holding different subclass instances; results must still conform to the superclass contract.
- For generic collections, determine the proper variance and avoid unsafe casts.

## 14. Practice Exercises

1. Create an abstract class `Document` with an `id`, a constructor validating `id`, and an abstract method `render()`. Create two subclasses, `InvoiceDocument` and `ReportDocument`, overriding `render()` in two different ways.
2. Create a `List<Document>` containing both document types and write a loop calling `render()` without downcasting. Explain why each object produces the right output.
3. Create a record `DocumentId(String value)`, validate against blank strings in a compact constructor, and compare two distinct instances with the same `value` using `equals`.
4. Model two document export outcomes as a `sealed interface ExportResult` with two records, `Exported` and `ExportFailed`. Write an exhaustive `switch` expression covering all cases.
5. Write an example demonstrating why `List<Child>` cannot be assigned to `List<Parent>`, then fix it with `List<? extends Parent>` when only reading values is required.

## 15. Official References

- [Java SE 27 Language Specification — Chapter 4: Types, Values, and Variables](https://docs.oracle.com/javase/specs/jls/se27/html/jls-4.html): distinguishes reference types and primitive types, subtypes, supertypes, generics, and arrays.
- [Java SE 27 Language Specification — Chapter 8: Classes](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html): class declarations, `extends`, constructors, overriding, `final`, `sealed`, records, and enums.
- [Java SE 27 Language Specification — Chapter 9: Interfaces](https://docs.oracle.com/javase/specs/jls/se27/html/jls-9.html): `implements`, interface extension, and subtyping through interfaces.
- [Java SE 27 Language Specification — Chapter 15: Expressions](https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html): method invocation, `instanceof`, field access, and expressions.
- [Java SE 27 — `java.lang.Object`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html): root of the class hierarchy and the contracts of `equals`, `hashCode`, `getClass`, and `toString`.
- [Java SE 27 — `java.lang.Record`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Record.html): superclass of records and automatically synthesized data methods.

Class inheritance is a powerful tool when types truly share the same nature and can be substituted through a common contract. Remember that `Object` sits at the root of the class hierarchy, subtyping determines type compatibility, and overriding lets instance behavior depend on the actual runtime object. In Java 27, combining class inheritance with interfaces, records, sealed hierarchies, and composition produces cleaner object designs, keeps extensibility under control, and avoids unnecessary coupling.
