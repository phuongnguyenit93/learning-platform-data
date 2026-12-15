# Instance Methods, Static Methods, and Constants in Records

## 1. Records Can Contain Behavior Alongside Data

Records are commonly used to represent data via the components in their headers. However, a record does not consist solely of auto-generated constructors and accessors. A record body can declare **instance methods**, **static methods**, and **static fields**, including shared constants.

Example:

~~~java
public record Money(String currency, long amountInMinorUnits) {
    public boolean isZero() {
        return amountInMinorUnits == 0;
    }

    public static Money zero(String currency) {
        return new Money(currency, 0);
    }

    public static final String DEFAULT_CURRENCY = "VND";
}
~~~

- **isZero()** is an instance method operating on a specific `Money` object.
- **zero(...)** is a static method called via the type name `Money`.
- **DEFAULT_CURRENCY** is a `static final` field shared across the class.

These capabilities are a stable part of records since Java 16 and continue to apply in modern Java. Records retain an important rule: instance state is described by components; you cannot add arbitrary instance fields to store other separate state.

Lesson objectives:

- Write instance methods computing values from components.
- Declare and call static methods in records.
- Organize constants using `static final`.
- Understand the difference between instance context and static context.
- Use factory methods and helper methods to make record APIs convenient to use.
- Recognize record state constraints when designing behavior.

## 2. Instance Methods: Behavior Bound to an Object

An instance method is a method not declared `static`. It is called through an instance and can use that instance's components.

~~~java
record Rectangle(double width, double height) {
    double area() {
        return width * height;
    }

    double perimeter() {
        return 2 * (width + height);
    }
}

Rectangle rectangle = new Rectangle(5, 3);

System.out.println(rectangle.area());      // 15.0
System.out.println(rectangle.perimeter()); // 16.0
~~~

**area()** and **perimeter()** do not need to accept `width` or `height` as parameters because they operate on the `rectangle` object. The components are the data of the current instance.

### Using Accessors in Instance Methods

You can call accessors to make reading components explicit:

~~~java
record OrderLine(String sku, int quantity, long unitPrice) {
    long totalPrice() {
        return quantity() * unitPrice();
    }

    boolean hasSku(String candidate) {
        return sku().equals(candidate);
    }
}
~~~

Inside an instance method, you can access a component by its field name or its corresponding accessor. Using accessors as above often makes clear that the method reads the component API. If an accessor is explicitly declared to normalize or return a copy, calling the accessor also adheres to the designed access behavior.

### Instance Methods Can Accept Parameters and Return Results

Record methods follow standard Java method declaration rules:

~~~java
record Temperature(double celsius) {
    double toFahrenheit() {
        return celsius * 9.0 / 5.0 + 32.0;
    }

    boolean isAbove(double threshold) {
        return celsius > threshold;
    }

    Temperature plus(double delta) {
        return new Temperature(celsius + delta);
    }
}
~~~

Usage example:

~~~java
Temperature room = new Temperature(25);

System.out.println(room.toFahrenheit()); // 77.0
System.out.println(room.isAbove(20));    // true

Temperature warmer = room.plus(2);
System.out.println(warmer.celsius());   // 27.0
System.out.println(room.celsius());     // 25.0
~~~

The `plus()` method returns a new record instead of mutating the current object's component. This fits the value model: computation produces a new value.

### Helper Methods Can Be Declared

Not every method needs to be part of the public API. You can use `private` for internal helper logic:

~~~java
record PersonName(String firstName, String lastName) {
    PersonName {
        firstName = java.util.Objects.requireNonNull(firstName, "firstName").strip();
        lastName = java.util.Objects.requireNonNull(lastName, "lastName").strip();
    }

    PersonName {
        firstName = firstName.strip();
        lastName = lastName.strip();
    }

    public String fullName() {
        return joinNames(firstName, lastName);
    }

    private static String joinNames(String first, String last) {
        return first + " " + last;
    }
}
~~~

`fullName()` is public behavior; `joinNames()` is a private helper. Because the helper does not need instance data beyond the passed arguments, declaring it `static` is appropriate.

## 3. Instance Methods Do Not Create Additional State

Records do not allow declaring extra instance fields outside components. This rule remains in force no matter how many methods the body has.

~~~java
record ShoppingCartSummary(int itemCount, long totalInCents) {
    boolean isEmpty() {
        return itemCount == 0;
    }

    boolean exceedsBudget(long budgetInCents) {
        return totalInCents > budgetInCents;
    }

    // Invalid: records cannot declare additional instance fields.
    // private boolean cached;
}
~~~

Derived values can be computed when methods are called. If a value can be computed directly from components, there is normally no need to store a separate copy in an instance field.

A record also cannot declare an instance initializer block to initialize extra state. Component validation and normalization should be performed in the canonical constructor or compact canonical constructor.

### Methods Do Not Make Components Mutable

~~~java
record CounterValue(int value) {
    CounterValue increment() {
        return new CounterValue(value + 1);
    }
}

CounterValue first = new CounterValue(4);
CounterValue second = first.increment();

System.out.println(first.value());  // 4
System.out.println(second.value()); // 5
~~~

There are no auto-generated setters and component fields cannot be reassigned. If an update-style operation is needed, return a new instance like `increment()`.

Keep in mind that component fields are `final`, yet objects referenced by components may still be mutable. Instance methods can invoke mutating methods on nested objects if the design allows it. Therefore, having no extra instance fields does not by itself guarantee deep immutability.

## 4. Static Methods: Behavior Bound to the Record Type

Static methods belong to the record class rather than to a specific instance. They are called via the record name:

~~~java
record Temperature(double celsius) {
    static Temperature freezingPoint() {
        return new Temperature(0);
    }

    static Temperature boilingPointAtSeaLevel() {
        return new Temperature(100);
    }
}

Temperature freezing = Temperature.freezingPoint();
Temperature boiling = Temperature.boilingPointAtSeaLevel();
~~~

Static methods are well suited for operations that:

- Create instances according to a default value or convention.
- Validate or convert data independent of a specific instance.
- Provide utility functions directly related to the record type.
- Centralize object creation logic so callers do not repeat rules.

### Static Context Has No `this`

Because it is not bound to an instance, a static method has no `this` and cannot read components of a current object without an instance passed in.

~~~java
record User(String name) {
    String normalizedName() {
        return name.strip();
    }

    static String normalize(String value) {
        return value.strip();
    }

    // Invalid: static method has no current instance.
    // static String currentName() {
    //     return name;
    // }
}
~~~

To have a static method work with record data, pass the instance or component as a parameter:

~~~java
record User(String name) {
    static String displayName(User user) {
        return user.name().strip();
    }

    static String normalize(String value) {
        return value.strip();
    }
}
~~~

`displayName()` receives a concrete `User` and reads its component via the accessor. `normalize()` only accepts a string, so it can be reused independently of instances.

### Calling Static Methods via the Type Name

Write:

~~~java
Temperature freezing = Temperature.freezingPoint();
~~~

Avoid calling static methods through an instance variable:

~~~java
Temperature value = new Temperature(25);

// Java syntax allows referencing static members through an expression,
// but this misleads readers into thinking the method depends on value.
Temperature freezing = value.freezingPoint();
~~~

Calling via the type name makes clear that the method belongs to the class and does not depend on any object.

## 5. Static Factory Methods: Named and Meaningful Record Creation

A static factory method can provide a more readable way to create instances than a constructor, or encapsulate defaults and common validation.

~~~java
import java.util.Objects;
import java.util.Locale;

record EmailAddress(String value) {
    EmailAddress {
        value = Objects.requireNonNull(value, "value").strip().toLowerCase(Locale.ROOT);
        if (!value.contains("@")) {
            throw new IllegalArgumentException("Invalid email address");
        }
    }

    static EmailAddress of(String value) {
        return new EmailAddress(value);
    }

    static EmailAddress support() {
        return new EmailAddress("support@example.com");
    }
}
~~~

Usage:

~~~java
EmailAddress customer = EmailAddress.of("An@example.com");
EmailAddress support = EmailAddress.support();

System.out.println(customer.value()); // an@example.com
System.out.println(support.value());  // support@example.com
~~~

Factory methods invoke the constructor, so every rule in the compact canonical constructor still applies. Callers cannot bypass validation by choosing another factory method.

Factory names should express intent:

| Method Name | Common Meaning |
| --- | --- |
| `of(...)` | Creates a value from one or more arguments. |
| `from(...)` | Creates from another source or data type. |
| `parse(...)` | Parses an input string or format. |
| `defaultValue()` | Creates a default value. |
| `empty()` | Creates an empty representation if the model has that concept. |

These are API conventions, not special Java keywords.

## 6. Generic Static Methods in Generic Records

A static method cannot directly use the type parameter of an instance record because a static context is not bound to any specific parameterization.

Generic record example:

~~~java
record Box<T>(T value) {
    static <U> Box<U> of(U value) {
        return new Box<>(value);
    }
}
~~~

`T` is the record's type parameter; `U` is the static method's own type parameter.

~~~java
Box<String> text = Box.of("Java");
Box<Integer> number = Box.of(16);

System.out.println(text.value());   // Java
System.out.println(number.value()); // 16
~~~

Do not write a static method using `T` directly like this:

~~~java
record Box<T>(T value) {
    // Invalid: T is an instance record type parameter;
    // a static method must declare its own type parameter.
    // static Box<T> empty() {
    //     return new Box<>(null);
    // }
}
~~~

If a static method needs to return a `Box<T>` for a specific type, declare a type parameter on the method, or pass `Class<T>` / a `T` value to determine the type.

## 7. Constants in Records: `static final`

A record can declare static fields. A common practice is using `public static final` for shared constants:

~~~java
record HttpStatus(int code, String description) {
    public static final int OK = 200;
    public static final int NOT_FOUND = 404;
    public static final String DEFAULT_DESCRIPTION = "Unknown";
}
~~~

Used via the type name:

~~~java
System.out.println(HttpStatus.OK); // 200
System.out.println(HttpStatus.DEFAULT_DESCRIPTION);
~~~

These fields belong to the `HttpStatus` class, not to any individual instance. You do not need to create an `HttpStatus` to read the constants.

### Distinguishing `static final` from Compile-Time Constants

Not every `static final` field is a compile-time constant as defined by Java.

A compile-time constant variable must typically have a primitive type or `String`, be declared `final`, and be initialized with a constant expression:

~~~java
record Limits(int value) {
    public static final int MAX_RETRIES = 3;
    public static final String DEFAULT_REGION = "ap-southeast-1";
}
~~~

Conversely, a collection object declared `static final` is not a compile-time constant:

~~~java
import java.util.List;

record FeatureFlags(String name) {
    public static final List<String> SUPPORTED =
        List.of("records", "streams");
}
~~~

`SUPPORTED` is a `static final` field, though not a compile-time constant. This is still a useful way to publish a shared collection; `List.of()` creates a structurally unmodifiable list.

### `final` on a Reference Does Not Automatically Make an Object Immutable

~~~java
record Registry(String name) {
    public static final java.util.List<String> TAGS =
        new java.util.ArrayList<>();
}
~~~

The `TAGS` reference cannot be reassigned, yet the `ArrayList` can still change its contents. For collection constants, prefer factories creating unmodifiable collections such as `List.of()`, `Set.of()`, or `Map.of()` when data allows.

Do not use `static final` for arrays or mutable objects and treat them as immutable constants. `final` protects reassignment of the reference variable, not the object's state.

## 8. Combining Instance Methods, Static Methods, and Constants

A record can organize all three member kinds together. Example:

~~~java
import java.util.Objects;
import java.util.Locale;

public record Money(String currency, long minorUnits) {
    public static final String DEFAULT_CURRENCY = "VND";
    public static final Money ZERO_VND = new Money(DEFAULT_CURRENCY, 0);

    public Money {
        currency = Objects.requireNonNull(currency, "currency")
            .strip()
            .toUpperCase(Locale.ROOT);

        if (currency.isEmpty()) {
            throw new IllegalArgumentException("currency is required");
        }
        if (minorUnits < 0) {
            throw new IllegalArgumentException("minorUnits must be non-negative");
        }
    }

    public boolean isZero() {
        return minorUnits == 0;
    }

    public Money plus(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException("Currency mismatch");
        }
        return new Money(currency, Math.addExact(minorUnits, other.minorUnits()));
    }

    public static Money zero(String currency) {
        return new Money(currency, 0);
    }

    public static Money ofVnd(long minorUnits) {
        return new Money(DEFAULT_CURRENCY, minorUnits);
    }
}
~~~

Usage:

~~~java
Money first = Money.ofVnd(50_000);
Money second = Money.zero("VND");
Money total = first.plus(second);

System.out.println(first.isZero()); // false
System.out.println(total.minorUnits()); // 50000
System.out.println(Money.ZERO_VND); // Money[currency=VND, minorUnits=0]
~~~

In this example:

- `currency` and `minorUnits` are components defining per-instance state.
- The compact canonical constructor normalizes and validates data.
- `isZero()` and `plus()` are instance methods because they operate on the current object's values.
- `zero()` and `ofVnd()` are static factory methods because they create instances from parameters.
- `DEFAULT_CURRENCY` is a shared constant.
- `ZERO_VND` is a shared `static final` object. It is not a compile-time constant, yet `Money` is a record and this instance's components cannot be reassigned.

This example assumes the business domain uses smallest currency units and does not handle exchange rates or addition across different currencies.

## 9. Rules and Limitations to Remember

| Member | Can Be Declared? | Can Access Current Components? | Notes |
| --- | --- | --- | --- |
| Instance method | Yes | Yes | Uses `this`, accessors, or component fields. |
| Private instance helper | Yes | Yes | Used to break down internal logic. |
| Static method | Yes | No `this`; needs an instance/parameter to read components. | Can serve as factory or utility. |
| Static generic method | Yes | Cannot directly use record type parameters. | Declare its own type parameters. |
| Static field | Yes | Does not belong to a specific instance. | Can be used for shared data. |
| `static final` constant | Yes | Does not belong to a specific instance. | Only some declarations are compile-time constants. |
| Additional instance field | No | — | Instance state is described solely by components. |
| Instance initializer block | No | — | Use constructors to validate/initialize components. |

Common points of confusion:

1. Instance methods can read components, but cannot reassign components.
2. Static methods have no `this`; to use record data, they must accept an instance or component as a parameter.
3. Static methods are not overridden like instance methods; a static method with the same signature in a regular subtype is method hiding, though records are `final` so they have no subclasses.
4. `static final` fields are not necessarily compile-time constants.
5. A `static final` field referencing a mutable object does not make that object immutable.
6. Do not add instance fields to cache results; compute from components or use an appropriate external caching mechanism if truly needed.

## 10. Practice Exercises

1. Declare `record Rectangle(double width, double height)`. Write instance methods `area()` and `perimeter()`.
2. Declare `record Temperature(double celsius)`. Write static factory methods `freezingPoint()` and `roomTemperature()`.
3. Write `record UserName(String value)` with instance method `normalized()` and static method `of(String raw)`.
4. Declare `record RetryPolicy(int maxAttempts)`. Create constant `DEFAULT_MAX_ATTEMPTS` and write static factory `defaultPolicy()`.
5. Write generic record `Box<T>` with static generic factory method `of(U value)`. Explain why the method uses `U` instead of `T`.
6. Find the error in a static method trying to read a component directly and fix it by accepting an instance or component as a parameter.
7. Explain why `static final List<String>` is not automatically a compile-time constant and why unmodifiable collections should be used for shared constants.
8. Design a value record with an instance method returning a new instance instead of mutating the current object's component.

## Key Takeaways

Records can declare instance methods to compute or provide behavior based on components; static methods to create instances, convert values, or provide type-associated utilities; and `static final` fields for shared constants. Instance methods have access to the current object's data, whereas static methods have no `this` and must receive data via parameters or an instance. Static generic methods require their own type parameters. Records still disallow adding instance fields or instance initializer blocks outside components; therefore, keep behavior grounded in declared data and return new instances when representing changed values. `static final` only prevents reassigning the field; if a field references a mutable object, use an immutable type or protect contents appropriately. These are stable Java record rules since Java 16 and remain useful in modern Java.

**Official references:**

- [OpenJDK JEP 395 – Records](https://openjdk.org/jeps/395)
- [Java Language Specification – Record Classes, Section 8.10](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.10)
- [Java Language Specification – Class Members and Static Contexts, Sections 8.2 and 8.4](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html)
- [Java Language Specification – Constant Variables, Section 4.12.4](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-4.html#jls-4.12.4)
