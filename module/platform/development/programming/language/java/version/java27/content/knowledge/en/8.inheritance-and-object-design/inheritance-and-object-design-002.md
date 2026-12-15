# Method Overriding, Polymorphism, and Dynamic Dispatch

In Java 27, **method overriding** allows a subclass to provide its own implementation for an inherited instance method. **Polymorphism** allows a single reference type, such as a superclass or interface, to represent objects of multiple distinct types. **Dynamic dispatch** is the runtime mechanism that selects the appropriate instance method implementation based on the actual class of the target object receiving the call.

These three concepts work together so code can program against a shared contract without knowing each concrete implementation class. They form the foundation of object-oriented design, though it is important to understand their scope: Java performs dynamic dispatch via overriding only for overridable instance methods; overload resolution, field access, and static method calls follow different rules.

## 1. What Is Method Overriding?

Consider an **Animal** class with a **makeSound()** method and two subclasses, **Dog** and **Cat**:

~~~java
class Animal {
    void makeSound() {
        System.out.println("Animal sound");
    }
}

class Dog extends Animal {
    @Override
    void makeSound() {
        System.out.println("Woof");
    }
}

class Cat extends Animal {
    @Override
    void makeSound() {
        System.out.println("Meow");
    }
}
~~~

**Dog** and **Cat** inherit from **Animal** using the **extends** keyword. Both override **makeSound()** to provide their respective behaviors.

~~~java
Animal first = new Dog();
Animal second = new Cat();

first.makeSound();
second.makeSound();
~~~

Output:

~~~text
Woof
Meow
~~~

Even though **first** and **second** are declared with type **Animal**, the method executed depends on the object each variable references. That is polymorphic behavior through overriding.

A subclass also inherits valid instance methods that it does not override. If **Animal** has a **sleep()** method and **Dog** does not override it, a **Dog** object still uses the inherited implementation.

## 2. Rules of Method Overriding

To actually override a method, the subclass method must satisfy Java's rules for method signature, return type, accessibility, and exceptions.

### Method Signature

In standard cases, the method name and parameter type list must match the overridden method. The return type is not part of the signature used to distinguish overloads.

~~~java
class Parent {
    void process(String text) {
        System.out.println("Parent: " + text);
    }
}

class Child extends Parent {
    @Override
    void process(String text) {
        System.out.println("Child: " + text);
    }
}
~~~

This is overriding because **Child.process(String)** replaces the implementation of **Parent.process(String)**.

If the subclass changes the parameter list, the new method is usually **overloading** rather than overriding:

~~~java
class Parent {
    void process(String text) {
        System.out.println(text);
    }
}

class Child extends Parent {
    void process(int number) {
        System.out.println(number);
    }
}
~~~

In the second example, **Child** adds **process(int)** while still inheriting **process(String)**.

With generics and type erasure, Java also applies *subsignature* rules to determine whether a method validly overrides another. In everyday code, keep names and parameter lists consistent and use **@Override** so the compiler verifies it.

### The @Override Annotation

**@Override** indicates that a method declaration is intended to override a superclass method or implement an interface method.

~~~java
class Vehicle {
    void start() {
        System.out.println("Starting");
    }
}

class Car extends Vehicle {
    @Override
    void start() {
        System.out.println("Car starting");
    }
}
~~~

If you accidentally write **starts()** instead of **start()**, the **@Override** annotation causes the compiler to report an error because no matching method is found to override.

~~~java
class Car extends Vehicle {
    // @Override // Uncommenting the annotation produces a compile-time error.
    void starts() {
        System.out.println("Car starting");
    }
}
~~~

Always use **@Override** when overriding or implementing interface methods; the annotation catches typos and signature mismatches at compile time.

### Accessibility Must Not Be Narrowed

An overriding method must not reduce the access level compared to the overridden method.

~~~java
class Service {
    protected void execute() {
        System.out.println("Service");
    }
}

class NetworkService extends Service {
    @Override
    public void execute() {
        System.out.println("Network service");
    }
}
~~~

Changing **protected** to **public** is valid because accessibility is widened. Conversely, overriding a **public** method as **protected** or **private** causes a compile-time error.

### Compatible Return Types

An overriding method must have a return type compatible with the original method. For reference types, Java allows a **covariant return type**: a subclass can return a more specific subtype.

~~~java
class Document {
    Document copy() {
        return new Document();
    }
}

class PdfDocument extends Document {
    @Override
    PdfDocument copy() {
        return new PdfDocument();
    }
}
~~~

**PdfDocument.copy()** is valid because **PdfDocument** is a subtype of **Document**. For primitive return types, you cannot arbitrarily change to another primitive type just because values can be converted between them.

### Checked Exceptions Must Not Be Broadened

An overriding method must not declare new or broader checked exceptions beyond those permitted by the original method.

~~~java
import java.io.IOException;

class DataSource {
    void load() throws IOException {
        System.out.println("Loading");
    }
}

class MemorySource extends DataSource {
    @Override
    void load() {
        System.out.println("Loaded from memory");
    }
}
~~~

**MemorySource.load()** is valid because an overriding method can declare fewer checked exceptions, or none at all. Declaring **throws Exception** in this example would fail to compile because **Exception** is broader than **IOException**. Unchecked exceptions such as **RuntimeException** are not subject to this restriction in the same way.

## 3. Polymorphism Through a Superclass

Polymorphism allows you to write code against a superclass and handle objects of any subclass.

~~~java
class Animal {
    String move() {
        return "Moving";
    }
}

class Bird extends Animal {
    @Override
    String move() {
        return "Flying";
    }
}

class Fish extends Animal {
    @Override
    String move() {
        return "Swimming";
    }
}

class Zoo {
    static void showMovement(Animal animal) {
        System.out.println(animal.move());
    }

    public static void main(String[] args) {
        showMovement(new Bird());
        showMovement(new Fish());
    }
}
~~~

Output:

~~~text
Flying
Swimming
~~~

The **showMovement(Animal)** method does not need to check whether the object is a **Bird** or a **Fish**. Any object whose type is compatible with **Animal** can be passed to the method.

Key points:

- The parameter type **Animal** determines the set of members callable at compile time.
- The actual **Bird** or **Fish** object determines which implementation of **move()** is selected at runtime.
- Adding a new subclass that overrides **move()** typically does not require modifying **showMovement()**.

Polymorphism is useful when multiple object types adhere to a shared contract while providing distinct implementations.

## 4. How Does Dynamic Dispatch Work?

Java separates method call checking into two phases:

1. **Compile time:** checks the type of the receiver expression, determines which methods can be invoked, and verifies arguments and accessibility.
2. **Runtime:** for overridable instance method calls, selects the appropriate implementation based on the actual class of the receiving object.

Example:

~~~java
class Message {
    void deliver() {
        System.out.println("Deliver message");
    }
}

class EmailMessage extends Message {
    @Override
    void deliver() {
        System.out.println("Send email");
    }
}

Message message = new EmailMessage();
message.deliver();
~~~

Output:

~~~text
Send email
~~~

Step-by-step explanation:

1. The **message** variable has the declared type **Message**.
2. **Message** defines an instance method **deliver()**, so the call **message.deliver()** is valid at compile time.
3. The value stored in **message** is a reference to an **EmailMessage** object.
4. At runtime, Java selects the **deliver()** version overridden in **EmailMessage**.

If you later assign **message = new Message()** and call it again, **Message**'s implementation is used. The exact same method call statement can produce different behavior depending on the target object.

Dynamic dispatch is often described as **late binding** for instance methods. Do not assume all calls in Java are decided purely at runtime: compilation still checks type validity and selects the method signature.

### Multi-Level Overriding

When a hierarchy has multiple inheritance levels, Java selects the most specific overriding implementation for the object's actual type.

~~~java
class A {
    void show() {
        System.out.println("A");
    }
}

class B extends A {
    @Override
    void show() {
        System.out.println("B");
    }
}

class C extends B {
    @Override
    void show() {
        System.out.println("C");
    }
}

A value = new C();
value.show(); // C
~~~

The output is **C** because the actual object is of class **C** and that class provides an overriding version of **show()**.

## 5. Polymorphism Through Interfaces

Java does not require a concrete superclass to use polymorphism. An **interface** defines a contract that multiple classes can implement independently.

~~~java
interface PaymentMethod {
    void pay(long amountInCents);
}

class CardPayment implements PaymentMethod {
    @Override
    public void pay(long amountInCents) {
        System.out.println("Card payment: " + amountInCents);
    }
}

class BankTransfer implements PaymentMethod {
    @Override
    public void pay(long amountInCents) {
        System.out.println("Bank transfer: " + amountInCents);
    }
}

class Checkout {
    static void complete(PaymentMethod method, long amountInCents) {
        method.pay(amountInCents);
    }

    public static void main(String[] args) {
        complete(new CardPayment(), 50_000);
        complete(new BankTransfer(), 75_000);
    }
}
~~~

Output:

~~~text
Card payment: 50000
Bank transfer: 75000
~~~

**Checkout.complete()** depends only on the **PaymentMethod** interface, so it can work with any class implementing that interface. Java selects the **pay()** implementation corresponding to the actual object.

A method implementing a **public** interface method must be declared **public**. Writing **void pay(...)** with package-private access in the implementing class will fail to meet the accessibility requirement.

### Interface Default Methods and Overriding

Interfaces can provide **default methods**. An implementing class can use the default implementation or override it.

~~~java
interface Greeter {
    default String greet() {
        return "Hello";
    }
}

class VietnameseGreeter implements Greeter {
    @Override
    public String greet() {
        return "Xin chao";
    }
}
~~~

Calling **greet()** on a **VietnameseGreeter** instance invokes the class's version. When a class needs to explicitly call a default method from an applicable superinterface, it can use the syntax **InterfaceName.super.methodName()** in a valid context.

If multiple default methods with the same signature are inherited from different interfaces, the implementing class may need to resolve the conflict by providing an explicit overriding method.

## 6. Overriding vs. Overloading

These two mechanisms are frequently confused:

| Criterion | Overriding | Overloading |
|---|---|---|
| Purpose | Replaces the implementation of an inherited method | Provides multiple methods with the same name and different parameter lists |
| Where it occurs | In class inheritance or interface implementation | Within the same class or across classes in an inheritance hierarchy |
| Signature | Must satisfy override/subsignature rules | Distinguished by parameter types or count |
| Selection | Instance method implementation depends on the receiver's actual type at runtime | Overload selection is based on compile-time types |
| Annotation | Typically uses **@Override** | Does not use **@Override** to indicate overloading |

Example showing the difference between declared type and runtime type:

~~~java
class Animal {}
class Dog extends Animal {}

class Printer {
    void print(Animal animal) {
        System.out.println("Animal overload");
    }

    void print(Dog dog) {
        System.out.println("Dog overload");
    }
}

Animal pet = new Dog();
Printer printer = new Printer();
printer.print(pet);
~~~

Output:

~~~text
Animal overload
~~~

Even though the actual object is a **Dog**, the compiler chooses **print(Animal)** because the expression **pet** has compile-time type **Animal** at the call site. This is overloading.

Now override the **print(Animal)** overload in a subclass:

~~~java
class SpecialPrinter extends Printer {
    @Override
    void print(Animal animal) {
        System.out.println("Special animal");
    }
}

Printer printer = new SpecialPrinter();
Animal pet = new Dog();
printer.print(pet);
~~~

Output:

~~~text
Special animal
~~~

The compiler still selects the **print(Animal)** signature, while dynamic dispatch selects the implementation overridden in **SpecialPrinter** at runtime. Both rules can participate in the same call.

## 7. Members Not Subject to Dynamic Dispatch via Overriding

Not every inherited member is overridden in the manner of an instance method.

### Static Methods: Method Hiding

**static** methods belong to the class. If a subclass declares a static method with the same signature as an inheritable static method in the superclass, this is **method hiding**, not overriding.

~~~java
class Base {
    static String typeName() {
        return "Base";
    }
}

class Derived extends Base {
    static String typeName() {
        return "Derived";
    }
}

Base reference = new Derived();

System.out.println(Base.typeName());     // Base
System.out.println(Derived.typeName());  // Derived
~~~

Static methods should be called using the class name to make their defining class clear. If a static method is called through a reference variable (though discouraged), the compile-time type of the expression determines which method is invoked; Java does not select a static method by runtime type as it does for instance methods.

You must not put **@Override** on a static method intending to override a superclass static method.

### Fields: Field Hiding

Fields are not overridden via dynamic dispatch. If a subclass declares a field with the same name, the field accessed is resolved based on the compile-time type and access context.

~~~java
class Base {
    String label = "Base field";

    String describe() {
        return "Base method";
    }
}

class Derived extends Base {
    String label = "Derived field";

    @Override
    String describe() {
        return "Derived method";
    }
}

Base object = new Derived();

System.out.println(object.label);
System.out.println(object.describe());
~~~

Output:

~~~text
Base field
Derived method
~~~

**object.label** accesses **Base**'s field because the declared type of **object** is **Base**. **object.describe()** invokes the method overridden in **Derived** because the actual object is a **Derived**.

Declaring fields with the same name in both superclass and subclass is error-prone; field hiding should generally be avoided in design.

### final, private, and Constructors

- **final instance method:** cannot be overridden by subclasses.
- **private method:** is not inherited in a way that allows subclasses to override it; a subclass can declare a method with the same name and parameters, but that is not overriding the private method.
- **Constructor:** is not inherited or overridden. Subclasses initialize superclass state according to constructor invocation rules.
- **static method:** cannot be overridden by an instance method or vice versa.

Example:

~~~java
class Account {
    public final String id() {
        return "fixed-id";
    }

    private void audit() {
        System.out.println("Internal audit");
    }
}

class SavingsAccount extends Account {
    // public String id() { ... } // Compile-time error: id() is final.

    void audit() {
        System.out.println("Savings account audit");
    }
}
~~~

**SavingsAccount.audit()** is the subclass's own distinct method; it does not override **Account.audit()**.

## 8. super, this, and Accessing Superclass Implementations

Inside a subclass instance method, **this** refers to the current object; **super** allows invoking an inherited superclass method or accessing an inherited member under Java's rules.

~~~java
class Logger {
    void log(String message) {
        System.out.println("LOG: " + message);
    }
}

class TimestampLogger extends Logger {
    @Override
    void log(String message) {
        super.log("[timestamp] " + message);
    }
}
~~~

Here, **super.log(...)** invokes **Logger**'s implementation from within the overriding method in **TimestampLogger**. This lets you extend superclass behavior instead of rewriting it completely.

**super.method()** does not perform runtime dispatch based on the receiver's dynamic type like a regular instance call; it explicitly selects the implementation inherited from the superclass under Java's rules.

**super(...)** can be used in a constructor to invoke a superclass constructor, which is an object initialization mechanism rather than method overriding.

You cannot use **this** or **super** in a static context in a way that requires a current instance.

## 9. Combining Polymorphism with Interfaces and Modern Java Types

Polymorphism does not occur only in deep class inheritance trees. Modern Java supports **records** and **sealed interfaces** to model a data domain with well-defined boundaries.

For example, a system with two operation result types:

~~~java
sealed interface OperationResult permits Success, Failure {
    String summary();
}

record Success(String value) implements OperationResult {
    @Override
    public String summary() {
        return "Success: " + value;
    }
}

record Failure(String reason) implements OperationResult {
    @Override
    public String summary() {
        return "Failure: " + reason;
    }
}

class ResultDemo {
    static void show(OperationResult result) {
        System.out.println(result.summary());
    }

    public static void main(String[] args) {
        show(new Success("Saved"));
        show(new Failure("Invalid input"));
    }
}
~~~

Output:

~~~text
Success: Saved
Failure: Invalid input
~~~

Here:

- **OperationResult** is the shared contract.
- **sealed** restricts which types are permitted to implement the interface directly, as listed in **permits**.
- **Success** and **Failure** are records, automatically getting the standard data members Java generates from record components.
- Both records override **summary()**, so calls through an **OperationResult** reference dispatch to the actual object's implementation.

Records are classes that cannot be extended via **extends**, yet they can implement interfaces. For simple data, combining records and interfaces reduces boilerplate while preserving polymorphism.

If a system needs type-specific handling, Java also supports pattern matching such as **instanceof** patterns and pattern **switch**. However, when behavior naturally belongs to each type, calling a polymorphic method keeps the logic closer to the type's data.

## 10. Calls in Constructors and the Risk of Premature Dispatch

Dynamic dispatch still applies when a superclass constructor calls an overridable instance method. This can cause a subclass method to execute **before subclass initialization has completed**.

~~~java
class Base {
    Base() {
        printStatus();
    }

    void printStatus() {
        System.out.println("Base");
    }
}

class Child extends Base {
    private String status = "ready";

    @Override
    void printStatus() {
        System.out.println(status);
    }
}
~~~

When executed:

~~~java
new Child();
~~~

Output:

~~~text
null
~~~

Explanation: while **Base**'s constructor is executing, the object already has the runtime type **Child**, so **printStatus()** dispatches to **Child.printStatus()**. However, the **status** field of the subclass has not yet been assigned its explicit initializer **"ready"**; at that moment it still holds the default value **null**.

Therefore, avoid calling overridable methods from constructors if those methods might depend on subclass state. You can use **private** or **final** methods for internal initialization logic that does not need polymorphism, or finish object construction before invoking extensible behaviors.

## 11. Object-Oriented Design with Overriding and Polymorphism

Overriding is useful when a subclass is genuinely a specialized form of a superclass and must uphold a shared contract. A good design preserves substitutability: code written against a superclass or interface must continue to work correctly when given a subclass instance.

Common guiding principles:

- **Depend on abstractions:** write code accepting an interface or abstract class when multiple valid implementations exist.
- **Use @Override:** lets the compiler verify overriding intent and prevents signature mismatches.
- **Preserve behavioral contracts:** subclasses must not break fundamental guarantees that callers expect from the superclass.
- **Design extensibility intentionally:** open methods for overriding only when truly needed; use **final** when behavior must remain fixed.
- **Avoid overusing inheritance:** if one class merely uses another class's functionality, composition is usually better than `extends`.
- **Avoid cascading type checks:** if multiple **instanceof** branches exist solely to select different behaviors, consider moving that behavior into a polymorphic method.
- **Keep APIs clear:** expose necessary contracts; avoid relying on implementation details, field hiding, or static method hiding.

Example illustrating composition instead of inappropriate inheritance:

~~~java
interface MessageSender {
    void send(String message);
}

class EmailSender implements MessageSender {
    @Override
    public void send(String message) {
        System.out.println("Email: " + message);
    }
}

class NotificationService {
    private final MessageSender sender;

    NotificationService(MessageSender sender) {
        this.sender = sender;
    }

    void notifyUser(String message) {
        sender.send(message);
    }
}
~~~

**NotificationService** uses a **MessageSender** through a field rather than inheriting from a sender. When the delivery channel needs to change, another implementation can be supplied without altering the service logic.

## 12. Common Errors and Fixes

| Symptom | Common cause | Fix |
|---|---|---|
| Subclass method is not called | Wrong signature created an overload, or method is not overridable | Use **@Override** and check parameter types, name, and modifiers |
| Compile error when overriding | Narrowed access, incompatible return type, or broadened checked exceptions | Keep valid accessibility, return type, and exception contracts |
| Static method call gives superclass result | Static methods are resolved by compile-time type | Call through the class name; do not expect dynamic dispatch for static methods |
| Field access returns superclass value | Field hiding does not use dynamic dispatch | Avoid duplicate field names; use accessor methods if polymorphic behavior is needed |
| **@Override** fails on a private method | Private superclass methods are not targets for overriding | Redesign visibility if extensibility is genuinely needed |
| Subclass method called from superclass constructor sees **null** state | Dispatch happened before subclass fields were explicitly initialized | Avoid calling overridable methods in constructors |
| Downcasting superclass to subclass throws **ClassCastException** | Actual object is not of the target subtype | Avoid unnecessary downcasts; if needed, check with **instanceof** |
| Subclass method fails to satisfy interface contract | Implementing method is not **public** or signature does not match | Keep matching signature and **public** access |
| Confusing overloading with overriding | Looking at runtime type when predicting overload resolution | Resolve overloading by compile-time types first, then overriding at runtime |

### Safe Type-Checking Example

~~~java
Animal animal = new Dog();

if (animal instanceof Dog dog) {
    System.out.println("The animal is a dog");
}
~~~

The **instanceof** pattern checks the object's type at runtime and introduces the variable **dog** if the check succeeds. This avoids unsafe casts when working with subclass-specific features.

## 13. Comprehensive Example: Shipping Fee Calculation

The following example uses an interface as the shared contract, implementing classes that override the fee calculation method, and a service class working purely against the interface.

~~~java
interface ShippingPolicy {
    long calculateFee(long orderTotalInCents);
}

class StandardShipping implements ShippingPolicy {
    @Override
    public long calculateFee(long orderTotalInCents) {
        return 3_000;
    }
}

class FreeShippingOverThreshold implements ShippingPolicy {
    private final long thresholdInCents;

    FreeShippingOverThreshold(long thresholdInCents) {
        this.thresholdInCents = thresholdInCents;
    }

    @Override
    public long calculateFee(long orderTotalInCents) {
        return orderTotalInCents >= thresholdInCents ? 0 : 3_000;
    }
}

class ShippingCalculator {
    static long totalWithShipping(
            long orderTotalInCents,
            ShippingPolicy policy) {
        return orderTotalInCents + policy.calculateFee(orderTotalInCents);
    }

    public static void main(String[] args) {
        ShippingPolicy standard = new StandardShipping();
        ShippingPolicy promotion = new FreeShippingOverThreshold(50_000);

        System.out.println(totalWithShipping(60_000, standard));
        System.out.println(totalWithShipping(60_000, promotion));
        System.out.println(totalWithShipping(20_000, promotion));
    }
}
~~~

Output:

~~~text
63000
60000
23000
~~~

**ShippingCalculator** is compiled against the **ShippingPolicy** interface. At runtime, **policy.calculateFee(...)** selects the implementation in **StandardShipping** or **FreeShippingOverThreshold** depending on the actual object. This combines **method overriding**, **polymorphism**, and **dynamic dispatch**.

When learning or reading Java 27 code, distinguish three questions: which methods are callable based on the declared type; which instance method version executes based on the actual object; and whether the call involves overriding, overloading, static hiding, or field access. Answering these three questions accurately helps predict program behavior and design classes that are extensible, testable, and maintainable.
