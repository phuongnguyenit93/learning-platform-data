# Relationship Between Records, `java.lang.Record`, and Final Classes

## 1. A Record Is a Special Kind of Java Class

Since Java 16, `record` has been an official feature for declaring data-carrier classes whose structure is expressed in the record header. A record is still **a class in the Java type system**: it is a reference type, creates instances with `new`, has constructors, can declare methods, and can implement interfaces.

Example:

```java
record Point(int x, int y) {}

Point point = new Point(10, 20);
System.out.println(point.x()); // 10
```

What makes a record special lies in the language rules attached to it:

- Every record is **implicitly final**: no subclass can extend that record.
- Every record has `java.lang.Record` as its direct superclass.
- A record cannot extend another arbitrary class, but it can `implements` one or more interfaces.
- Components in the header describe instance state; Java provides the corresponding fields, canonical constructor, accessors, and value methods.

Therefore, when learning records, you must distinguish three related but non-synonymous concepts: **record**, **the base class `java.lang.Record`**, and **a class declared with `final`**.

Lesson objectives:

- Understand the inheritance relationship between records and `java.lang.Record`.
- Understand why records are final and cannot be used as superclasses.
- Distinguish a record from a regular `final class`.
- Know that records can implement interfaces and be used via the `Record` type.
- Use stable reflection APIs to identify records.

## 2. `java.lang.Record` Is the Common Superclass of Every Record

Java provides the abstract class `java.lang.Record` in the `java.lang` package. This is the **common direct superclass of all record classes**.

Given the declaration:

```java
record Customer(String id, String name) {}
```

The inheritance relationship can be visualized as follows:

```mermaid
classDiagram
    Object <|-- Record
    Record <|-- Customer
    class Object
    class Record {
        <<abstract>>
        +equals(Object) boolean*
        +hashCode() int*
        +toString() String*
    }
    class Customer {
        -String id
        -String name
        +Customer(String id, String name)
        +id() String
        +name() String
    }
```

`Customer` does not declare `extends Record` in source code. The compiler sets `java.lang.Record` as its direct superclass according to language rules. When inspecting a record type via reflection or class metadata, you will see this relationship.

### Methods of the `Record` Base Class

`java.lang.Record` is an abstract class. It declares abstract methods:

| Method | Role |
| --- | --- |
| `equals(Object obj)` | Determines whether two objects are equal according to the type's semantics. |
| `hashCode()` | Provides a hash code consistent with `equals()`. |
| `toString()` | Provides a textual representation of the object. |

Every record must have concrete implementations for these three methods. If the author does not declare them explicitly, Java generates implementations based on the components in the header. If needed, a record can override those methods to enforce custom business rules, while preserving Java's contracts for `equals()` and `hashCode()`.

The `Record` class is not a type you instantiate directly, because it is abstract. It serves as the common base class in the type system and a common reference point when working with records of different concrete types.

### You Cannot Manually Write a Regular Class That Extends `Record`

```java
// Invalid: a regular class cannot extends java.lang.Record.
// class CustomData extends Record {
// }
```

`Record` is the base class reserved for record classes. You cannot use it as an arbitrary superclass for a regular class. To declare a record, you must use the `record` syntax. There is no way to turn a regular class into a record merely by extending `java.lang.Record`.

## 3. Why Are Records Implicitly Final?

A record class is **implicitly final**. That means:

- Another class cannot be declared to `extends` that record.
- That record cannot be declared `abstract`.
- `sealed` or `non-sealed` cannot be used to open up a set of subclasses for a record.
- There is no need to add the `final` keyword to the declaration to prevent inheritance; this property is already built in.

Example:

```java
record UserId(String value) {}

// Invalid: UserId is already implicitly final.
// class AdminUserId extends UserId {
// }
```

### Why Does `final` Fit the Record Model?

A record describes the state of a value via its component list. If subclasses were allowed to add state or alter comparison semantics, the same record type could be extended in ways that make its data contract unpredictable.

Being final keeps the type's structure fixed at its declaration site:

1. The header states the record's components.
2. Component fields are the stored instance state.
3. Constructors initialize the components.
4. Accessors read the components.
5. `equals()`, `hashCode()`, and `toString()` are based on component structure, unless explicitly customized.

There are no subclasses to add instance state or alter the semantics of the record type. This is a suitable design choice for value carriers and value objects.

**Distinction to keep in mind:** `final` here refers to inheritability of the *class*. It does not automatically guarantee that every object referenced by a component is deeply immutable. For example, a record containing a `List` still needs defensive copying if you want to keep an unchanging snapshot.

## 4. Records Cannot Extend Arbitrary Classes, but Can Implement Interfaces

In Java, a regular class can inherit from another class with `extends` and implement interfaces with `implements`. A record has a special relationship with the `Record` base class: it already has a fixed direct superclass and cannot extend another class.

```java
// Invalid: records cannot have an arbitrary extends clause.
// class BaseEntity {}
// record Customer(String id) extends BaseEntity {}
```

However, a record can still implement interfaces. This is how you combine the record data model with behavioral contracts:

```java
interface Identified {
    String id();
}

interface Describable {
    String description();
}

record Product(String id, String name) implements Identified, Describable {
    @Override
    public String description() {
        return id + " - " + name;
    }
}
```

The `Product` record has an `id()` accessor provided from the `id` component, so it satisfies the `id()` method in the `Identified` interface. The `description()` method is explicitly implemented behavior.

An interface can provide default methods, and a record can inherit those methods just like other classes. A record can also implement multiple interfaces, though it cannot extend a business class as a superclass.

### When Existing Architecture Requires Class Inheritance

If a data type must inherit from a specific base class to share state or behavior, a record does not fit that requirement. You can consider:

- Using a regular class (potentially a `final class` if no subclasses are needed).
- Turning the shared contract into an interface if it is essentially behavioral.
- Using composition: the record holds a component referencing an object that provides the necessary functionality or data.

Do not force an artificial inheritance hierarchy just to convert an existing class into a record. Choose the model based on the domain's data and behavioral relationships.

## 5. Distinguishing Records from Regular Final Classes

A regular `final class` also cannot be subclassed, but it does not automatically possess a record's data rules.

| Characteristic | `record` | Regular `final class` |
| --- | --- | --- |
| Is a class/reference type? | Yes. | Yes. |
| Inheritability | No; implicitly final. | No; due to `final` declaration. |
| Direct superclass | Always `java.lang.Record`. | As declared in `extends`; otherwise `Object`. |
| Can `extends` another class? | No. | Yes, if the superclass permits. |
| Can `implements` interfaces? | Yes. | Yes. |
| Instance state | Described by record components; component fields are `private final`. | Can have mutable fields, final fields, or arbitrary internal state by design. |
| Constructors | Has a canonical constructor from the header and optional secondary constructors. | Designed by the developer; no auto-generated canonical constructor. |
| Accessors | Auto-generates public accessors matching component names unless explicitly declared. | Designed manually as getters/accessor methods. |
| `equals()`, `hashCode()` | Has default component-based implementations unless explicitly declared. | Inherits from `Object` by default unless overridden or inherited. |
| `toString()` | Has a component-based representation unless explicitly declared. | Inherits `Object.toString()` by default unless overridden. |
| Reflection identification | `Class.isRecord()` returns `true`. | `Class.isRecord()` returns `false`. |

### Example: Two Ways to Describe the Same Data

Using a record:

```java
record Color(int red, int green, int blue) {}

Color color = new Color(20, 100, 200);
System.out.println(color.red());
System.out.println(color);
```

Using a final class:

```java
final class ColorClass {
    private final int red;
    private final int green;
    private final int blue;

    ColorClass(int red, int green, int blue) {
        this.red = red;
        this.green = green;
        this.blue = blue;
    }

    public int red() { return red; }
    public int green() { return green; }
    public int blue() { return blue; }
}
```

`ColorClass` does not automatically have value-based equality. If two instances with the same RGB values need to be considered equal, the author must implement `equals()` and `hashCode()` manually. A record already provides this default rule based on its components.

A final class can be designed to be immutable with full `equals`/`hashCode`/`toString`, but those behaviors are the result of manual class design and implementation. A record directly expresses data-carrier intent and applies the corresponding language constraints.

## 6. Records Are Still Objects: Identity and Equality

Being final and having value-based equality do not turn a record into a primitive or a type without identity. A record is still a Java object created with `new`:

```java
record Money(String currency, long minorUnits) {}

Money first = new Money("VND", 50_000);
Money second = new Money("VND", 50_000);

System.out.println(first == second);       // false
System.out.println(first.equals(second));  // true
```

The two variables reference two different instances, so `==` is `false`. The record's default `equals()` implementation compares components, so `equals()` is `true` when corresponding component values are equal.

Being final only prevents subclassing. It does not mean:

- Two constructor calls will return the same object.
- Reference-type components cannot hold `null`.
- All reference components are deeply immutable.
- Records are automatically thread-safe in all situations.

Example with a list component:

```java
import java.util.List;

record Team(List<String> members) {}
```

The `members` reference field is final, but if the passed-in list is mutable, the list's contents can still change. You can protect it with `List.copyOf()` in the constructor when the model requires a snapshot:

```java
import java.util.List;
import java.util.Objects;

record TeamSnapshot(List<String> members) {
    TeamSnapshot {
        members = List.copyOf(Objects.requireNonNull(members, "members"));
    }
}
```

This provides shallow immutability with respect to elements; if elements inside are also mutable, additional protection must be considered.

## 7. Using `java.lang.Record` as a Common Reference Type

Because all records directly extend `java.lang.Record`, you can use `Record` as a reference type when you want to accept any record without knowing its concrete type:

```java
record Person(String name, int age) {}
record Order(String code, long total) {}

static void printRecord(Record value) {
    System.out.println(value);
}

printRecord(new Person("An", 20));
printRecord(new Order("OD-01", 150_000));
```

The `Record` parameter type accepts instances of `Person`, `Order`, and other record classes. This differs from accepting a specific interface: every record shares this common base class even when they do not implement a common business interface.

However, `Record` only provides the base class's common contract, not generic accessors for arbitrary components. There is no method like `value.componentAt(0)`. Each record has its own header, component names, and component types. If you need to read structure generically, use reflection; if you need strongly typed business processing, prefer an interface implemented by those records.

### Pattern Matching with `instanceof`

Pattern matching for `instanceof` is an official feature as of Java 16 (JEP 394). You can combine it with `Record` to check whether an object is a record and bind a variable of type `Record`:

```java
static void inspect(Object value) {
    if (value instanceof Record recordValue) {
        System.out.println("A record: " + recordValue);
    } else {
        System.out.println("Not a record");
    }
}
```

The code above uses pattern matching syntax finalized in Java 16, requiring no preview flags. It only identifies objects belonging to the record family and invokes the common `toString()` behavior. To access specific components, you need to know the concrete record type or use reflection.

Do not confuse pattern matching `instanceof` with pattern matching for `switch`: `switch` patterns had a preview history and were finalized in a later Java version. This lesson only uses `instanceof`, which has been stable since Java 16.

## 8. Identifying Records via Reflection

The reflection API provides a way to determine whether a class is a record and read its component list:

```java
Class<?> type = Customer.class;

System.out.println(type.isRecord()); // true
```

`Class.isRecord()` returns `true` if the `Class` object represents a record class. For regular classes, including a `final class`, the result is `false`.

You can read components in declaration order:

```java
import java.lang.reflect.RecordComponent;

record Customer(String id, String name) {}

for (RecordComponent component : Customer.class.getRecordComponents()) {
    System.out.println(component.getName());
    System.out.println(component.getType().getTypeName());
    System.out.println(component.getAccessor().getName());
}
```

`getRecordComponents()` returns an array of `RecordComponent` metadata in header order; for non-record classes, the method returns `null`. Therefore, check `isRecord()` before iterating over the result.

Reflection is useful for frameworks, mappers, or documentation tools. In regular business code, strongly typed accessors or interfaces are usually more readable and type-safe.

## 9. Complete Example: Records Implementing Interfaces and Handled via `Record`

The following example combines the main points. Save to **`Demo.java`**:

```java
import java.lang.reflect.RecordComponent;

public class Demo {
    interface Identified {
        String id();
    }

    record Customer(String id, String name) implements Identified {}
    record Invoice(String id, long total) implements Identified {}

    static void printCommon(Record value) {
        System.out.println(value);
    }

    static void printId(Identified value) {
        System.out.println("ID: " + value.id());
    }

    static void inspect(Object value) {
        if (value instanceof Record recordValue) {
            System.out.println("Record class: " + value.getClass().getName());
            for (RecordComponent component : value.getClass().getRecordComponents()) {
                System.out.println(
                    component.getName() + " : " + component.getType().getTypeName()
                );
            }
        }
    }

    public static void main(String[] args) {
        Customer customer = new Customer("C-01", "An");
        Invoice invoice = new Invoice("I-01", 250_000);

        printCommon(customer);
        printCommon(invoice);

        printId(customer);
        printId(invoice);

        inspect(customer);
        inspect(invoice);

        System.out.println(Customer.class.getSuperclass() == Record.class); // true
        System.out.println(Customer.class.isRecord()); // true
        System.out.println(Demo.class.isRecord());     // false
    }
}
```

Compile and run on JDK 16 or later:

```bash
javac --release 16 Demo.java
java Demo
```

In this example:

1. `Customer` and `Invoice` are two distinct record types sharing the direct superclass `Record`.
2. Both implement the `Identified` interface, so they can be used via the interface type when calling `id()`.
3. `printCommon(Record value)` accepts any record through the common base class.
4. `inspect(Object value)` uses pattern matching `instanceof Record` and reflection to read component metadata.
5. `Customer.class.getSuperclass()` returns `Record.class`; `Customer.class.isRecord()` returns `true`.
6. `Demo.class.isRecord()` returns `false` regardless of whether `Demo` is declared as a final or non-final class.

## 10. Choosing a Record or a Final Class?

| Scenario | Recommended Choice |
| --- | --- |
| Data type with a fixed set of components needing value equality | `record`. |
| DTO, query result, response model, or value object | `record` if frameworks and API contracts support it. |
| Need to inherit from an existing base class | Regular class, because records cannot extend other classes. |
| Need a class with no subclasses but arbitrary internal state | `final class`. |
| Need getters/setters, lifecycle, and mutable state | A regular class is usually more suitable. |
| Multiple data types need to share behavior | Consider an interface; records can implement interfaces. |
| Need to process any record in a generic API | Use `java.lang.Record` or reflection depending on the level of access needed. |

Common mistakes:

1. Thinking a record is just shorthand syntax for a `final class`: records have `Record` as their superclass and distinct component rules.
2. Thinking a record can extend a business class: records only have `java.lang.Record` as their direct superclass.
3. Thinking records cannot implement interfaces: records support `implements` just like classes.
4. Thinking final classes and records both automatically get value-based equality: final classes do not automatically generate field-based `equals()`/`hashCode()`.
5. Thinking final classes or records are automatically deeply immutable: referenced mutable objects must still be accounted for.
6. Thinking `Record` has generic accessors for all components: components must be read via concrete types or reflection.

## Key Takeaways

Every record class directly extends the abstract class `java.lang.Record` and is implicitly `final`. Because of this, a record cannot serve as a superclass for other types and cannot extend a business class; in return, it can still implement interfaces. `Record` declares the common contract for `equals()`, `hashCode()`, and `toString()`, while a concrete record provides component-based implementations or explicit implementations written by the developer. A regular `final class` only has the property of being non-inheritable; it does not automatically have component structure, a canonical constructor, or value-based equality. Choose a record when the data model has a fixed structure and suitable value semantics; choose a regular class when class inheritance, arbitrary instance state, or a mutable lifecycle is required. These rules and APIs are stable features since Java 16 and continue to apply in modern Java.

**Official references:**

- [OpenJDK JEP 395 – Records](https://openjdk.org/jeps/395)
- [Java Language Specification – Record Classes, Section 8.10](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.10)
- [Java API – java.lang.Record](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Record.html)
- [Java API – java.lang.Class, isRecord/getRecordComponents](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Class.html)
