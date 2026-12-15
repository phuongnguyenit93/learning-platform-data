# Combining records with instanceof while still accessing components via accessors

## 1. Records and type patterns solve two different problems

Since Java 16, `record` became an official feature for declaring data classes. A record describes data through *components*; the compiler automatically generates the canonical constructor, accessors for each component, along with `equals`, `hashCode`, and `toString` methods.

Also since Java 16, pattern matching for `instanceof` allows checking a type and declaring a variable in the same expression. The two features combine naturally when a program receives a general value such as `Object`, confirms it is a specific record, and then reads its data through accessors:

~~~java
record Point(int x, int y) {
}

class PointReader {
    static void print(Object value) {
        if (value instanceof Point point) {
            System.out.println("x = " + point.x());
            System.out.println("y = " + point.y());
        }
    }
}
~~~

In the condition `value instanceof Point point`:

1. Java checks whether the object referenced by `value` is a `Point`.
2. If it matches, the pattern variable `point` is declared with static type `Point`.
3. Inside the true branch, the program calls `point.x()` and `point.y()` to read the components.

A record defines the shape of the data; a type pattern helps identify the record type at boundaries where the source type is not yet specific. Accessors are the way to read components provided by the record.

## 2. Accessors are generated from component names

When declaring:

~~~java
public record Customer(String name, int age) {
}
~~~

Java provides public accessors:

- `name()` returns the `name` component with type `String`.
- `age()` returns the `age` component with type `int`.

The record can be used from another type as follows:

~~~java
class CustomerPrinter {
    static void print(Object value) {
        if (value instanceof Customer customer) {
            String name = customer.name();
            int age = customer.age();

            System.out.println(name + ", " + age);
        }
    }
}
~~~

The accessor name matches the component name and has no `get` prefix. For example, component `accountId` has accessor `accountId()`, not `getAccountId()`.

Components are stored in `private final` fields. Code outside the record does not access those fields directly; use the public accessors. Calling `customer.name()` also makes it clear that the program is reading the component through the record's API.

## 3. Moving from manual type checking and casting

Before Java 16, code handling a record from `Object` typically had to check and then cast:

~~~java
record Money(long cents, String currency) {
}

class LegacyStyleReader {
    static void print(Object value) {
        if (value instanceof Money) {
            Money money = (Money) value;
            System.out.println(money.cents());
            System.out.println(money.currency());
        }
    }
}
~~~

With a type pattern, the two steps can be combined:

~~~java
record Money(long cents, String currency) {
}

class PatternReader {
    static void print(Object value) {
        if (value instanceof Money money) {
            System.out.println(money.cents());
            System.out.println(money.currency());
        }
    }
}
~~~

The variable `money` already has type `Money` once the pattern matches. There is no need to declare another variable and cast `(Money) value`. This style reduces type repetition while letting the compiler enforce the variable's scope.

## 4. Using accessors after a guard clause

A pattern variable is scoped based on control flow (*flow scoping*). If a method terminates when the value does not match, the record variable can be used in the remainder of the method:

~~~java
record Point(int x, int y) {
}

class PointValidator {
    static int manhattanDistance(Object value) {
        if (!(value instanceof Point point)) {
            throw new IllegalArgumentException("A Point is required");
        }

        return Math.abs(point.x()) + Math.abs(point.y());
    }
}
~~~

If `value` is `null` or not a `Point`, the pattern fails and the method throws an exception. Every continuing path has matched, so `point` can be used in the `return` statement.

A pattern can also be used in a conditional expression with `&&`:

~~~java
record Point(int x, int y) {
}

class PointChecks {
    static boolean isInFirstQuadrant(Object value) {
        return value instanceof Point point
                && point.x() > 0
                && point.y() > 0;
    }
}
~~~

The right-hand side is evaluated only when the pattern is true. Thus, if `value` is `null` or not a `Point`, the accessors are not called.

## 5. Records can still implement interfaces

A record automatically extends `java.lang.Record` and cannot extend another class; a record can still implement interfaces. When you only care about a behavioral contract, you can check the interface and invoke methods through the pattern variable:

~~~java
interface Identified {
    String id();
}

record UserId(String id) implements Identified {
}

class IdentifierPrinter {
    static void print(Object value) {
        if (value instanceof Identified identified) {
            System.out.println(identified.id());
        }
    }
}
~~~

`UserId` is a record and implements `Identified`. The pattern `Identified identified` accepts a `UserId` as well as any other object implementing this interface. The variable `identified` has static type `Identified`, so the program can call only members declared in the interface.

If you need components specific to the record, check the concrete record type:

~~~java
class UserRecordReader {
    static void print(Object value) {
        if (value instanceof UserId userId) {
            System.out.println(userId.id());
        }
    }
}
~~~

Records are `final` types, so a record cannot have subclasses adding more components. This keeps the record's type boundary clear when used in patterns.

## 6. Nested records: calling accessors level by level

A component of a record can be another record. In Java 16 syntax, first verify the outer record type, then call the accessor to retrieve the nested record and continue checking if needed:

~~~java
record Address(String city, String country) {
}

record Customer(String name, Address address) {
}

class CustomerAddressPrinter {
    static void print(Object value) {
        if (value instanceof Customer customer) {
            System.out.println("Customer: " + customer.name());

            Address address = customer.address();
            if (address != null) {
                System.out.println(address.city());
                System.out.println(address.country());
            }
        }
    }
}
~~~

Here `customer.address()` returns the `Address` component. Because a reference component can be `null` if the constructor does not prevent it, the code checks before calling `city()` and `country()`.

This approach uses a regular type pattern for the outer record and accessors for inner components. This is stable syntax compatible with Java 16.

## 7. Generic records and type erasure

A record can declare type parameters:

~~~java
record Box<T>(T value) {
}
~~~

When receiving a value of unknown type, you can check it using `Box<?>`:

~~~java
record Box<T>(T value) {
}

class BoxReader {
    static void print(Object candidate) {
        if (candidate instanceof Box<?> box) {
            Object component = box.value();

            if (component instanceof String text) {
                System.out.println(text.toUpperCase());
            }
        }
    }
}
~~~

The accessor `box.value()` returns a value with static type `Object` when the pattern variable has type `Box<?>`. To use the component as a `String`, check the component separately.

You cannot check `Box<String>` directly in a type pattern:

~~~java
class InvalidBoxPattern {
    static void inspect(Object candidate) {
        // Compile-time error: Box<String> is not a reifiable type.
        // if (candidate instanceof Box<String> box) {
        //     System.out.println(box.value());
        // }
    }
}
~~~

Because of type erasure, the JVM does not retain type argument information to confirm `Box<String>` rather than `Box<Integer>`. `Box<?>` is the appropriate type to confirm the generic structure at runtime.

## 8. Accessors do not imply a deep copy of components

A record's component fields are `private final`, but that does not automatically make every referenced object immutable. If a component is a mutable collection, the accessor returns a reference to that collection:

~~~java
import java.util.List;

record SearchResult(List<String> items) {
}

class SearchResultReader {
    static void print(Object value) {
        if (value instanceof SearchResult result) {
            for (String item : result.items()) {
                System.out.println(item);
            }
        }
    }
}
~~~

`result.items()` returns the `items` component. If the record was created with an `ArrayList`, external code can still modify that list through the returned reference. `final` only prevents reassigning the component field; it does not lock the internal state of the collection.

If you want an unmodifiable snapshot of the input collection, copy it in the compact constructor:

~~~java
import java.util.List;
import java.util.Objects;

record SearchResult(List<String> items) {
    SearchResult {
        items = List.copyOf(Objects.requireNonNull(items));
    }
}
~~~

This constructor rejects a `null` collection, while `List.copyOf` also rejects `null` elements and stores an unmodifiable copy. `List.copyOf` has been available since Java 10 and remains the current API. This is a shallow copy: if elements are mutable objects, the elements themselves can still change.

When reading via a pattern, the accessor is still called as usual:

~~~java
class SearchResultSize {
    static void print(Object value) {
        if (value instanceof SearchResult result) {
            System.out.println(result.items().size());
        }
    }
}
~~~

Pattern matching does not change component mutability rules; it simply verifies the record type and provides a variable for calling accessors.

## 9. equals, hashCode, and comparing components

Records automatically generate `equals` and `hashCode` based on their components. If two records of the same type have corresponding components equal according to each component's rules, they are considered equal:

~~~java
record Point(int x, int y) {
}

class PointEqualityDemo {
    static void compare() {
        Object first = new Point(3, 4);
        Object second = new Point(3, 4);

        if (first instanceof Point point
                && second instanceof Point other) {
            System.out.println(point.equals(other)); // true
            System.out.println(point.x() == other.x());
            System.out.println(point.y() == other.y());
        }
    }
}
~~~

Here `instanceof` only serves to obtain two variables of type `Point`; value comparison can use the auto-generated `equals` or read each component via accessors. You do not need to write `equals` manually just to compare records by their default components.

If a record contains a collection, the collection's `equals` is used. For `List`, comparison checks element contents and order. If the collection is mutable, the record's `equals` and `hashCode` results can change accordingly; consider defensive copying when the record is used as a value or key.

## 10. Syntax limits to remember when writing Java 16 code

In Java 16, the way to combine these two features is:

~~~java
record Point(int x, int y) {
}

class Java16RecordPatternUsage {
    static void print(Object value) {
        if (value instanceof Point point) {
            int x = point.x();
            int y = point.y();
        }
    }
}
~~~

The pattern variable `point` represents the entire record; components are retrieved using the `x()` and `y()` accessors.

The syntax for deconstructing components directly inside a pattern, such as:

~~~java
// Not Java 16 syntax:
// if (value instanceof Point(int x, int y)) { ... }
~~~

is called a *record pattern* and belongs to a language feature standardized in a later Java version. When compiling with the Java 16 language level, use the type pattern `instanceof Point point` and then call accessors. This remains clear, stable, and continues to be valid in modern Java.

| Need | How to use with Java 16 |
| --- | --- |
| Confirm an `Object` is a `Point` record | `value instanceof Point point` |
| Read a primitive component | `point.x()` or `point.y()` |
| Read a reference component | `customer.name()` or `customer.address()` |
| Read a generic record with unknown type arguments | `candidate instanceof Box<?> box` |
| Check whether a component has a concrete type | Retrieve via accessor, then use `instanceof` on the component |
| Check behavior via an interface | `value instanceof Identified identified` |

**Remember:** In Java 16, a type pattern creates a variable representing the entire record, while accessors such as `point.x()` and `customer.name()` are used to read each component. This combination leverages stable records and pattern matching, maintains type-safe checks, and does not depend on record pattern syntax from later Java versions.
