# Records Implementing Interfaces and Contract-Based Behavior

## 1. Records Can Implement Interfaces

A record is a form of data-carrier class, yet it participates in the Java type system just like other classes. A record can implement one or more interfaces using the `implements` keyword. This lets you combine the data structure in the record header with behavioral contracts defined by interfaces.

```java
interface Identified {
    String id();
}

record Customer(String id, String name) implements Identified {}
```

The `Customer` record has an `id` component. Java automatically provides a public `id()` accessor, which simultaneously satisfies the `id()` method in the `Identified` interface. There is no need to rewrite the method if the signatures are compatible.

Records were finalized in Java 16, and the ability to implement interfaces remains a stable part of modern Java.

Lesson objectives:

- Understand the relationship between records and interfaces.
- Know that component-generated accessors can satisfy abstract interface methods.
- Implement missing behavior in the record body.
- Combine generic interfaces, default methods, and multiple interfaces.
- Resolve default method conflicts and signature differences.
- Choose appropriate interfaces for records to participate in application architecture.

## 2. `implements` Syntax in Record Declarations

Declaration structure:

```java
record RecordName(Type component1, Type component2)
        implements InterfaceA, InterfaceB {
    // Constructors and additional methods
}
```

A record can implement multiple interfaces, separated by commas. A record cannot `extends` another business class because every record's direct superclass is fixed as `java.lang.Record`; however, it can implement contracts from multiple interfaces.

Example:

```java
interface Identified {
    String id();
}

interface Describable {
    String description();
}

record Product(String id, String name)
        implements Identified, Describable {

    @Override
    public String description() {
        return id + " - " + name;
    }
}
```

`Product` implements two interfaces:

- `Identified` is satisfied by the `id()` accessor generated from the `id` component.
- `Describable` is satisfied by the `description()` method implemented by the record itself.

Calling code can depend on the interfaces without needing to know what components the record stores beyond what the public contracts expose.

## 3. Auto-Generated Accessors Can Implement Abstract Methods

An interface can declare an abstract method. If that method has the same name, takes no parameters, and has a return type compatible with a component's accessor, the auto-generated accessor can implement that method.

```java
interface HasName {
    String name();
}

record Person(String name, int age) implements HasName {}
```

The `Person` record does not need to write a `name()` method because the `name` component already causes the corresponding public accessor to be generated.

It can be used through the interface type:

```java
Person person = new Person("Lan", 25);

HasName named = person;
System.out.println(named.name()); // Lan
```

The actual object is still a `Person`. The `named` variable merely restricts callable operations to the `HasName` contract.

### Return Types Must Be Compatible

A default accessor has a return type equal to the component type. When satisfying an interface method, the return type must obey Java overriding rules.

For reference types, the component type can be a subtype of the interface's return type thanks to covariant returns:

```java
interface HasLabel {
    CharSequence label();
}

record ProductLabel(String label) implements HasLabel {}
```

`ProductLabel`'s `String label()` accessor can implement `CharSequence label()` because `String` is a subtype of `CharSequence`.

Conversely, if the component type is incompatible with the interface's return type, the accessor cannot satisfy that contract:

```java
interface HasCount {
    long count();
}

// Invalid: accessor count() returns int, cannot override long count().
// record ItemCount(int count) implements HasCount {}
```

You cannot declare another `count()` method differing only in return type to fix the error, because Java does not allow method overloading solely on return type. Rename the component or redesign the contract if needed.

### Interfaces Using JavaBean Getters Are Not Automatically Satisfied

Record accessors do not automatically add a `get` prefix:

```java
interface HasDisplayName {
    String getDisplayName();
}

// Component displayName creates displayName(), not getDisplayName().
record User(String displayName) implements HasDisplayName {
    @Override
    public String getDisplayName() {
        return displayName;
    }
}
```

In this case, the record must implement `getDisplayName()` explicitly. Do not assume a `displayName` component automatically satisfies an interface declaring `getDisplayName()`.

## 4. Implementing Missing Behavior in the Record Body

A record does not consist only of components and accessors. You can add instance methods to implement business contracts, provided you do not add instance fields outside the header.

```java
interface Billable {
    long totalInCents();
}

record OrderLine(String sku, int quantity, long unitPriceInCents)
        implements Billable {

    @Override
    public long totalInCents() {
        return quantity * unitPriceInCents;
    }
}
```

Components describe the input data; `totalInCents()` computes the result from that data. There is no need to store an extra total field that could go out of sync with `quantity` or `unitPriceInCents`.

Usage through the interface:

```java
Billable line = new OrderLine("SKU-01", 3, 25_000);
System.out.println(line.totalInCents()); // 75000
```

### Validating Data in the Constructor

Interfaces describe behavior provided by the object; constructors remain responsible for ensuring valid record state:

```java
import java.util.Objects;

interface Billable {
    long totalInCents();
}

record OrderLine(String sku, int quantity, long unitPriceInCents)
        implements Billable {

    OrderLine {
        sku = Objects.requireNonNull(sku, "sku").strip();
        if (sku.isEmpty()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (quantity <= 0 || unitPriceInCents < 0) {
            throw new IllegalArgumentException("Invalid order line values");
        }
    }

    @Override
    public long totalInCents() {
        return Math.multiplyExact(quantity, unitPriceInCents);
    }
}
```

The compact canonical constructor validates components when creating the record. `Math.multiplyExact` helps detect integer overflow instead of silently returning an incorrect result. This is how data invariants are combined with interface-based behavior.

## 5. Records Implementing Generic Interfaces

A record can implement generic interfaces like a regular class. Type parameters of the record can be passed to the interface:

```java
interface ValueProvider<T> {
    T value();
}

record ConstantValue<T>(T value) implements ValueProvider<T> {}
```

The `value()` accessor generated from the component satisfies the `value()` method in `ValueProvider<T>`.

Usage:

```java
ValueProvider<String> text = new ConstantValue<>("Java");
ValueProvider<Integer> number = new ConstantValue<>(16);

System.out.println(text.value());   // Java
System.out.println(number.value()); // 16
```

A record can also implement a generic interface with fixed types:

```java
interface Identifier {
    String id();
}

record CustomerId(String id) implements Identifier {}
```

Or implement an interface with multiple type parameters:

```java
interface Converter<S, R> {
    R convert(S source);
}

record StringLengthConverter(String name)
        implements Converter<String, Integer> {

    @Override
    public Integer convert(String source) {
        return source.length();
    }
}
```

In the last example, the record must implement `convert(String)` because no component produces a matching accessor. Declaring `implements Converter<String, Integer>` fixes the input and output types of the contract.

## 6. Combining Multiple Interfaces and Default Methods

Interfaces can provide default methods. A record can inherit those default methods without rewriting them:

```java
interface Described {
    String name();

    default String description() {
        return "Item: " + name();
    }
}

record Product(String name) implements Described {}
```

The auto-generated `name()` accessor satisfies `Described`'s abstract method. The `description()` method is inherited from the default method.

If the record needs to change the default behavior, it can override it:

```java
record Product(String name) implements Described {
    @Override
    public String description() {
        return "Product[" + name + "]";
    }
}
```

### Resolving Conflicts Between Default Methods

If two unrelated interfaces provide default methods with the same signature, the record must override the method to resolve the conflict:

```java
interface Printable {
    default String label() {
        return "Printable";
    }
}

interface Auditable {
    default String label() {
        return "Auditable";
    }
}

record Document(String id) implements Printable, Auditable {
    @Override
    public String label() {
        return Printable.super.label() + ":" + id;
    }
}
```

`Document` explicitly selects the implementation from `Printable` using the syntax `Printable.super.label()`. A record can combine results from multiple default methods if business logic requires it.

If one interface only declares an abstract method and the other provides a default method with a compatible signature, the default method can satisfy the abstract contract. However, when multiple conflicting default methods exist, an explicit override is required.

### Static Methods of Interfaces Are Not Inherited as Instance Methods

Static methods belong to the interface declaring them. A record does not call those static methods through an instance:

```java
interface Identifiers {
    static boolean isValid(String id) {
        return id != null && !id.isBlank();
    }
}

record CustomerId(String value) {}

class IdentifierDemo {
    public static void main(String[] args) {
        boolean valid = Identifiers.isValid("C-100");
        System.out.println(valid);
    }
}
```

Call it via the interface name `Identifiers.isValid(...)`. Do not use `customerId.isValid(...)` to invoke an interface's static method.

## 7. Using Interfaces for Polymorphism Across Records

A major benefit of interfaces is that processing code can work with many different records through a single contract.

```java
interface Shape {
    double area();
}

record Circle(double radius) implements Shape {
    Circle {
        if (radius < 0) {
            throw new IllegalArgumentException("radius must be non-negative");
        }
    }

    @Override
    public double area() {
        return Math.PI * radius * radius;
    }
}

record Rectangle(double width, double height) implements Shape {
    Rectangle {
        if (width < 0 || height < 0) {
            throw new IllegalArgumentException("dimensions must be non-negative");
        }
    }

    @Override
    public double area() {
        return width * height;
    }
}
```

Both `Circle` and `Rectangle` implement `Shape`. Calling code can process a list of shapes without knowing what components each record stores:

```java
import java.util.List;

List<Shape> shapes = List.of(
    new Circle(2),
    new Rectangle(3, 4)
);

double totalArea = shapes.stream()
    .mapToDouble(Shape::area)
    .sum();

System.out.println(totalArea);
```

This is polymorphism through interfaces. Records are responsible for representing data and implementing their own behavior; general code depends on the `Shape` contract.

### Pattern Matching `instanceof` with Interfaces

Pattern matching for `instanceof` has been an official feature since Java 16 (JEP 394). You can use it to check whether an object implements an interface:

```java
class ShapePrinter {
    static void printArea(Object value) {
        if (value instanceof Shape shape) {
            System.out.println(shape.area());
        } else {
            System.out.println("Unsupported object");
        }
    }
}
```

This works for any object implementing `Shape`, not just records. If you only need contract-based behavior, check the interface rather than depending on a specific record class.

## 8. Interfaces and Record Inheritance Constraints

A record can implement multiple interfaces, yet cannot extend another business class. Every record has `java.lang.Record` as its direct superclass and is implicitly `final`.

Therefore, when designing shared contracts:

- Use interfaces for behavior that multiple records or different classes need to provide.
- Use components to describe data specific to each record.
- Use default methods for shared behavior implementable in terms of interface methods.
- Use composition if collaboration with another class object is needed.
- Do not try to put shared state in a superclass when a record needs to implement that contract; consider interfaces and composed objects.

Example of an interface defining the contract while the record holds its own data:

```java
interface Auditable {
    String createdBy();
    java.time.Instant createdAt();

    default boolean createdBySystem() {
        return "system".equalsIgnoreCase(createdBy());
    }
}

record AuditEntry(
    String createdBy,
    java.time.Instant createdAt,
    String action
) implements Auditable {}
```

The two accessors `createdBy()` and `createdAt()` satisfy the interface; the default method `createdBySystem()` uses those accessors to provide shared behavior.

## 9. Signature Rules to Check When Using `implements`

| Contract Member | Rule |
| --- | --- |
| Abstract method | Record must implement via a compatible accessor or explicit method, unless satisfied by an inherited default method. |
| Component accessor | Has the exact component name, no parameters, `public`, and return type matching the component type. |
| Return type | Must be compatible under overriding rules; reference types can use covariant returns. |
| Method with parameters | Accessors cannot satisfy it because signatures differ; a dedicated method must be implemented. |
| Default method | Inherited if there is no conflict; can be overridden to customize. |
| Multiple default methods with same signature | Must be resolved by an explicit override. |
| Interface static method | Called via the interface name; not inherited as an instance method. |
| Generic interface | Type arguments must be supplied or forwarded from the generic record declaration. |

Example of an interface requiring a method with a parameter, which an accessor cannot satisfy:

```java
interface Validator<T> {
    boolean isValid(T value);
}

record EmailAddress(String value) implements Validator<String> {
    @Override
    public boolean isValid(String candidate) {
        return candidate != null && candidate.contains("@");
    }
}
```

The `value` component only creates parameterless `value()`. The `isValid(String)` method has a parameter, so it needs a separate implementation.

## 10. Complete Example: Record as DTO Implementing Contracts

The following example combines accessors, business methods, generic interfaces, default methods, and polymorphism. Save to **`Demo.java`**:

```java
import java.util.List;
import java.util.Objects;

public class Demo {
    interface Identified {
        String id();
    }

    interface Described {
        String description();

        default String display() {
            return description();
        }
    }

    interface RepositoryView<T> {
        T value();
    }

    record Customer(String id, String name)
            implements Identified, Described {

        Customer {
            id = Objects.requireNonNull(id, "id").strip();
            name = Objects.requireNonNull(name, "name").strip();

            if (id.isEmpty() || name.isEmpty()) {
                throw new IllegalArgumentException("id and name are required");
            }
        }

        @Override
        public String description() {
            return id + " - " + name;
        }
    }

    record DataView<T>(String key, T value)
            implements RepositoryView<T> {}

    public static void main(String[] args) {
        Customer customer = new Customer(" C-01 ", " Lan ");

        Identified identified = customer;
        Described described = customer;

        System.out.println(identified.id());       // C-01
        System.out.println(described.display());   // C-01 - Lan

        List<Described> items = List.of(
            customer,
            new Customer("C-02", "Minh")
        );

        items.stream()
            .map(Described::description)
            .forEach(System.out::println);

        RepositoryView<Integer> count =
            new DataView<>("active-users", 120);

        System.out.println(count.value()); // 120
    }
}
```

Compile and run on JDK 16 or later:

```bash
javac --release 16 Demo.java
java Demo
```

Points to observe:

1. `Customer` implements two interfaces; the `id()` accessor satisfies `Identified`, while `description()` is explicitly implemented.
2. `Described` has a default method `display()`; the record inherits this method.
3. A `List<Described>` can hold various different records as long as they implement the interface.
4. `DataView<T>` implements the generic interface `RepositoryView<T>`; the `value()` accessor satisfies the contract.
5. The compact constructor validates and normalizes data before the object is used through interfaces.

## 11. Common Mistakes and Fixes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Thinking components auto-generate JavaBean getters | Default accessor is `name()`, not `getName()`. | Implement the interface getter explicitly if the contract requires it. |
| Component has matching name but wrong interface return type | Accessor fails overriding rules. | Choose a compatible component type or rename the component and implement the method separately if feasible. |
| Forgetting to implement an abstract method with parameters | Accessors only have parameterless signatures. | Write a method with the exact signature in the record body. |
| Two interfaces have default methods with the same signature | No single default choice exists. | Override the method and explicitly choose `InterfaceName.super.method()`. |
| Calling an interface static method via an instance | Static methods belong to the interface, not inherited as instance methods. | Call via `InterfaceName.method()`. |
| Trying to `extends` a business class | Records already have `java.lang.Record` as their superclass. | Use interfaces or composition. |
| Using an interface just to access arbitrary components | Each record has its own header and accessors. | Declare interfaces describing the exact business contract needed. |
| Thinking implementing an interface makes a record mutable | Interfaces only specify behavior; component fields remain final. | Hold data via components and protect inner mutable objects when needed. |

## 12. Practice Exercises

1. Declare an `HasCode` interface with method `String code()`. Create a `Product(String code, String name)` record implementing the interface without rewriting the accessor.
2. Declare a `HasLabel` interface with `CharSequence label()`. Use a `String` record component to satisfy the method and explain covariant returns.
3. Declare a `Describable` interface with abstract method `description()` and default method `display()`. Write a record implementing the abstract method and calling the default method.
4. Create two interfaces both declaring a default method `label()`. Write a record implementing both and resolve the conflict.
5. Declare a generic interface `ValueProvider<T>` and a record `Value<T>(T value)` implementing the interface. Create instances for `String` and `Integer`.
6. Write an interface with a method taking a parameter, then demonstrate why an accessor cannot substitute for that method.
7. Create a `Shape` interface and two records `Circle` and `Rectangle`; use `List<Shape>` to compute total area.

## Key Takeaways

A record can implement one or more interfaces to participate in behavioral contracts within an application. Accessors generated from components can satisfy abstract methods if the name, parameter count, and return type are compatible; methods with parameters or differing signatures must be implemented explicitly. Records can also implement generic interfaces, inherit default methods, and override to resolve conflicts across multiple interfaces. Interface static methods are invoked via the interface name. Because records cannot extend business classes, interfaces are the key mechanism for sharing contracts while keeping data structures concise and clear. These rules are a stable part of Java records and interfaces, continuing to apply in modern Java.

**Official references:**

- [OpenJDK JEP 395 – Records](https://openjdk.org/jeps/395)
- [Java Language Specification – Record Classes, Section 8.10](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.10)
- [Java Language Specification – Interfaces, Section 9](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html)
- [Java Language Specification – Method Overriding, Section 8.4.8](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.4.8)
- [OpenJDK JEP 394 – Pattern Matching for instanceof](https://openjdk.org/jeps/394)
