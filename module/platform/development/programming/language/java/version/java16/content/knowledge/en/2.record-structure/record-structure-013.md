# Nested Records and Implicit Static Semantics

## 1. Records Can Be Declared Inside Other Types

A record does not have to be a top-level type. Java allows declaring a record inside a class, interface, or another record. A record declared as a member of an enclosing type is called a *member record*.

~~~java
class Order {
    record Item(String sku, int quantity) {}
}
~~~

The nested type can be used via its qualified name:

~~~java
Order.Item item = new Order.Item("SKU-01", 2);
System.out.println(item.sku());
~~~

The key point is that a member record is **implicitly static**. Therefore, `Item` is not tied to a specific instance of `Order`; you do not need to create an `Order` first before creating an `Item`.

This rule is a stable part of Java records since Java 16. It also applies to records declared inside another record and to local records declared inside a block.

Lesson objectives:

- Identify member records and local records.
- Understand the meaning of implicit static semantics.
- Instantiate and reference nested records via the enclosing type name.
- Understand why nested records cannot directly access instance members of the enclosing type.
- Organize nested generic records without depending on an outer class's type parameters.
- Use nested records inside interfaces and message models.
- Distinguish nested records from a component containing another record.

## 2. Member Records Are Implicitly Static

When declaring a record inside a class:

~~~java
class Customer {
    private String id;

    record Snapshot(String name) {}
}
~~~

Java treats `Snapshot` as a static member type. You can think of it as equivalent in member relationship to:

~~~java
class Customer {
    private String id;

    static record Snapshot(String name) {}
}
~~~

The `static` keyword does not need to be written in a member record declaration because this property is specified implicitly. This has the following consequences:

- `Snapshot` belongs to the `Customer` type, not to a specific `Customer` object.
- There is no automatic `Customer.this` reference inside `Snapshot`.
- You cannot directly read the `id` instance field of an enclosing `Customer` object.
- You can instantiate `Customer.Snapshot` without creating a `Customer`.
- Nested records can access static members of the enclosing type according to Java access rules.

Object creation example:

~~~java
Customer.Snapshot snapshot =
    new Customer.Snapshot("Lan");
~~~

Do not use regular inner-class instantiation syntax:

~~~java
Customer customer = new Customer();

// Invalid: Snapshot is a static member type,
// not an inner class tied to the customer instance.
// Customer.Snapshot snapshot = customer.new Snapshot("Lan");
~~~

This is the practical difference between a member record and a regular non-static inner class.

## 3. Nested Records Have No Enclosing Instance

A regular non-static inner class can access instance members of the enclosing object:

~~~java
class Account {
    private final String accountId;

    Account(String accountId) {
        this.accountId = accountId;
    }

    class View {
        String accountId() {
            return Account.this.accountId;
        }
    }
}
~~~

A member record has no such enclosing instance relationship:

~~~java
class Account {
    private final String accountId;

    Account(String accountId) {
        this.accountId = accountId;
    }

    record View(String label) {
        // Invalid: record View has no Account.this.
        // String id() {
        //     return Account.this.accountId;
        // }
    }
}
~~~

`View` only knows what is declared in its components, method parameters, or accessible static members. This is a consequence of implicit static semantics.

### If Data from an Outer Object Is Needed, Pass It Explicitly

You can pass the enclosing object as a component:

~~~java
class Account {
    private final String accountId;

    Account(String accountId) {
        this.accountId = accountId;
    }

    record View(Account account, String label) {
        String accountId() {
            return account.accountId;
        }
    }
}
~~~

Usage:

~~~java
Account account = new Account("ACC-100");
Account.View view = new Account.View(account, "Primary");

System.out.println(view.accountId()); // ACC-100
~~~

The nested record still does not automatically retain an enclosing instance. Here `Account` is an explicit component, so the reference relationship is visible in the header and can be managed as record data.

Consider that this component holds a reference to an `Account` object that may be mutable. If the goal is a data snapshot, it is usually better to pass the needed values such as `accountId` rather than holding the entire object.

## 4. Nested Records Can Access Static Members of the Outer Type

Member records have no enclosing instance, yet they can use static members of the enclosing type:

~~~java
class Order {
    private static final String PREFIX = "ORD-";

    record Item(String id, int quantity) {
        String fullId() {
            return PREFIX + id;
        }
    }
}
~~~

Usage:

~~~java
Order.Item item = new Order.Item("100", 3);
System.out.println(item.fullId()); // ORD-100
~~~

`PREFIX` belongs to the `Order` class, so the nested record can access it without an `Order` object.

Conversely, instance fields of the outer class cannot be used directly. If instance data is needed by `Item`, pass it as a component or method parameter.

## 5. Nested Records Inside Another Record

A record can also declare a member record inside its body:

~~~java
record Order(String orderId, String customerId) {
    record Customer(String customerId, String name) {}

    record Line(String sku, int quantity, long unitPrice) {}
}
~~~

`Customer` and `Line` are member records of `Order`, and are implicitly static. They can be used independently of any `Order` instance:

~~~java
Order.Customer customer =
    new Order.Customer("C-01", "An");

Order.Line line =
    new Order.Line("SKU-01", 2, 50_000);

Order order = new Order("O-100", customer.customerId());
~~~

Declaring `Order.Line` does not automatically add a `Line` component to `Order`. If `Order` should store a list of line items, you must declare the component explicitly:

~~~java
import java.util.List;

record OrderWithLines(String orderId, List<Order.Line> lines) {}
~~~

Here, `lines` is the component storing data; `Line` is merely a nested type used to describe the structure of a single line item.

### Using Nested Records to Group Related Types

Nested records are useful when a data type only makes sense within the scope of an enclosing API or domain type:

- `Order.Line` represents a line belonging to the order model.
- `Order.Customer` represents customer data used in the order context.
- `HttpResponse.Header` can represent a header of a response.
- `Parser.Token` can represent a token belonging to a parser API.

Placing types near where they are used helps readers recognize relationships and avoids cluttering the package namespace with too many top-level types.

Do not nest records too deeply if the type is widely used across multiple modules. When a type plays an independent role and is reused in many places, a top-level declaration can make the API easier to discover and depend on.

## 6. Nested Records Inside Interfaces

Member types declared inside an interface are inherently `public static`. Because records are also static member types, you can place related record types directly inside an interface:

~~~java
interface PaymentEvent {
    record Authorized(String paymentId, long amount) implements PaymentEvent {}
    record Rejected(String paymentId, String reason) implements PaymentEvent {}
}
~~~

Used via the interface name:

~~~java
PaymentEvent event =
    new PaymentEvent.Authorized("PAY-100", 250_000);
~~~

`PaymentEvent.Authorized` and `PaymentEvent.Rejected` are nested types that can be instantiated without an enclosing instance. Each record implements the same `PaymentEvent` contract, so processing code can accept the common type:

~~~java
class PaymentEventHandler {
    static void handle(PaymentEvent event) {
        System.out.println(event);
    }
}
~~~

This example uses regular interfaces and records, without needing sealed types or switch patterns. It runs on stable features available since Java 16.

## 7. Local Records Are Also Implicitly Static

In addition to member records, Java allows declaring a record locally inside a block, such as inside a method:

~~~java
class CsvParser {
    void parse(String rawLine) {
        record Row(String name, int age) {}

        Row row = new Row("An", 20);
        System.out.println(row.name());
    }
}
~~~

`Row` is a local record. Its name is scoped solely to the declaring block, yet it still has implicit static semantics: it retains no enclosing instance and does not capture local variables from the method.

The following example is invalid:

~~~java
class CsvParser {
    void parse(String prefix, String rawLine) {
        // Local records do not capture the local variable prefix.
        // record Row(String value) {
        //     String prefixed() {
        //         return prefix + value;
        //     }
        // }
    }
}
~~~

If that local data is needed, pass it to the record as a component or pass it to the method:

~~~java
class CsvParser {
    void parse(String prefix, String rawLine) {
        record Row(String prefix, String value) {
            String prefixed() {
                return prefix + value;
            }
        }

        Row row = new Row(prefix, rawLine);
        System.out.println(row.prefixed());
    }
}
~~~

Passing `prefix` to the constructor makes the needed data an explicit part of `Row`'s value. It is no longer an implicitly captured variable from the outer method.

### Local Records in Instance Methods Also Have No Outer `this`

Even when a local record is declared inside an instance method, it still does not automatically have a reference to the instance invoking the method. If a value from the current object is needed, pass that value into the constructor:

~~~java
class ReportService {
    private final String region;

    ReportService(String region) {
        this.region = region;
    }

    void createReport(String title) {
        record Report(String region, String title) {}

        Report report = new Report(region, title);
        System.out.println(report.region() + ": " + report.title());
    }
}
~~~

`region` is read from `this` in the outer method and passed into `Report`. The local record stores only the two passed components.

## 8. Generic Outer Types and Nested Record Type Parameters

Because a member record is implicitly static, it cannot directly use type parameters of an outer generic class. Type parameters for a nested record must be declared separately if needed.

Example:

~~~java
class Container<T> {
    record Snapshot<U>(U value) {}
}
~~~

`Snapshot` cannot refer to `Container`'s `T`, because it is not tied to a specific `Container<T>`. It declares its own type parameter `U`.

Usage:

~~~java
Container.Snapshot<String> text =
    new Container.Snapshot<>("Java");

Container.Snapshot<Integer> number =
    new Container.Snapshot<>(16);
~~~

The type is written `Container.Snapshot<String>`, not `Container<String>.Snapshot<String>`, because `Snapshot` is a static member type.

If you need to combine the outer class's type `T` with nested record data, pass that type as a separate type parameter or as a component. A simple approach is using `Container.Snapshot<T>` from a context where `T` is in scope, or passing a `T` value into the constructor of a record with its own type parameter.

## 9. Nested Records Inside Inner Classes Since Java 16

Before Java 16, non-static inner classes were restricted from declaring static members, except in certain cases such as constant variables. JEP 395 relaxed this rule so inner classes can declare valid static members.

This matters for records because member records are implicitly `static`. Since Java 16, you can declare a record inside an inner class:

~~~java
class Outer {
    class Inner {
        record Snapshot(String value) {}
    }
}
~~~

`Snapshot` is a static member type of `Inner`, not tied to a specific `Inner` or `Outer` object. It can be referenced via the nested name:

~~~java
Outer.Inner.Snapshot snapshot =
    new Outer.Inner.Snapshot("captured value");
~~~

You do not need to create `Outer` and `Inner` to instantiate `Snapshot`. This is a stable change introduced alongside JEP 395, allowing nested records to be organized near related classes even when those classes are inner classes.

Note: this change concerns declaring static members inside an inner class. It does not make the inner class itself static and does not change instantiation rules for `Inner` itself.

## 10. Distinguishing Nested Records, Local Records, and Nested Record Components

The concepts below are related but carry different meanings:

| Concept | Declaration Location | Characteristics |
| --- | --- | --- |
| Member nested record | Inside the body of a class, interface, or record | A member type; implicitly static; used via the enclosing type name. |
| Local record | Inside a block, method, or constructor | Has only local scope; implicitly static; does not capture local variables or enclosing instances. |
| Record component whose type is another record | In the header of an outer record | Actual instance data; accessor returns the record stored in the component. |

Combined example:

~~~java
record Address(String city, String country) {}

record Customer(String id, Address address) {
    record Contact(String email, String phone) {}
}
~~~

- `Customer.Contact` is a member nested record, implicitly static.
- `address` is a component of `Customer`; each `Customer` instance holds a reference to an `Address`.
- `Address` here is a top-level type, not a nested type of `Customer`.

Do not confuse declaring a type inside the body with storing an object of that type in record state. Only components in the header create instance fields.

## 11. Complete Example: Event Model and Nested Result Type

The following example uses an interface containing event records, along with a result record nested in a service class:

~~~java
import java.util.Objects;

interface UserEvent {
    record Registered(String userId, String email) implements UserEvent {}
    record Suspended(String userId, String reason) implements UserEvent {}
}

class UserService {
    private static final String SOURCE = "user-service";

    record Result<T>(T value, String source) {}

    Result<UserEvent> register(String userId, String email) {
        String id = Objects.requireNonNull(userId, "userId").strip();
        String address = Objects.requireNonNull(email, "email").strip();

        if (id.isEmpty() || address.isEmpty()) {
            throw new IllegalArgumentException("userId and email are required");
        }

        UserEvent event = new UserEvent.Registered(id, address);
        return new Result<>(event, SOURCE);
    }
}

public class Demo {
    public static void main(String[] args) {
        UserService service = new UserService();

        UserService.Result<UserEvent> result =
            service.register("U-100", "an@example.com");

        System.out.println(result.source());
        System.out.println(result.value());

        UserEvent suspended =
            new UserEvent.Suspended("U-101", "Policy review");

        System.out.println(suspended);
    }
}
~~~

Compile and run on JDK 16 or later:

~~~bash
javac --release 16 Demo.java
java Demo
~~~

Points to observe:

1. `UserEvent.Registered` and `UserEvent.Suspended` are member records inside an interface, usable without an enclosing instance.
2. `UserService.Result<T>` is an implicitly static member record of `UserService`.
3. `Result<T>` declares its own type parameter, independent of any `UserService` instance.
4. `SOURCE` is a static member of `UserService`, so it can be used in the method to create `Result`.
5. `Result.value` is the actual component storing the `UserEvent` object; the nested type declaration itself does not create instance state.
6. No record needs to hold a hidden reference to a `UserService` or `UserEvent` instance.

## 12. Common Mistakes and Fixes

1. **Instantiating a nested record through an outer instance:** member records are implicitly static; use `Outer.Nested` and `new Outer.Nested(...)`.
2. **Accessing `Outer.this` from a nested record:** records have no enclosing instance. Pass the outer object or needed data as a component/parameter.
3. **Thinking a nested record automatically becomes a component of the outer record:** declaring a nested type does not store data; declare components explicitly.
4. **Using an outer generic class's type parameter:** member records are static, so declare separate type parameters on the nested record.
5. **Capturing method variables in a local record:** local records are implicitly static; pass values via constructor or method parameters.
6. **Confusing a record inside an inner class with an inner record holding an outer instance:** member records remain implicitly static, even when declared inside an inner class.
7. **Nesting types too deeply:** nest only when scope and relationships are genuinely clear; widely reused types may fit top-level declarations better.
8. **Confusing a static nested type with a static field:** a nested record is a member type; it is neither an instance nor a component of the outer type.

## 13. Practice Exercises

1. Declare `class Library` with nested record `Book(String isbn, String title)`. Create a `Library.Book` without creating a `Library` object.
2. Declare record `Order` with nested record `Line`. Add component `List<Line>` to `Order` and distinguish the nested type from component data.
3. Declare interface `Notification` with two nested records `EmailSent` and `SmsSent`, both implementing `Notification`.
4. Write a local record inside a method to represent a CSV row. Pass needed values into the constructor instead of capturing local variables.
5. Declare generic class `Cache<T>` with nested record `Entry<K, V>`. Explain why `Entry` needs its own type parameters.
6. Declare a nested record inside an inner class and explain why it can be instantiated without an instance of the inner class.
7. Write a nested record that needs instance data from an outer class. Pass the outer object as a component and analyze pros/cons compared to passing only the needed values.

## Key Takeaways

Member records declared inside a class, interface, or record are implicitly static. Local records are also implicitly static. Therefore, nested records hold no enclosing instance, cannot use `Outer.this`, and do not capture method local variables. You can instantiate member records via the enclosing type name such as `Outer.Nested`, use static members of the outer type, and declare separate type parameters for nested records. Records nested inside interfaces are useful for grouping message types; local records are useful for temporary data within a block. Since Java 16, inner classes are also permitted to declare static members, supporting placing nested records inside inner classes. Clearly distinguish declaring a nested type from a component that actually stores an object of that type in record state. These rules are a stable part of Java records and continue to apply in modern Java.

**Official references:**

- [OpenJDK JEP 395 – Records](https://openjdk.org/jeps/395)
- [Java Language Specification – Record Classes, Section 8.10](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.10)
- [Java Language Specification – Nested Classes and Inner Classes, Section 8.1.3](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.1.3)
- [Java Language Specification – Local Classes, Section 14.3](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html#jls-14.3)
