# Distinguishing Value-Based Classes from Records and Immutability Characteristics

Java has many data types used as values, such as **Integer**, **Optional**, and **LocalDate**. These classes have a *value-based* contract: the program cares about the value an instance represents and must not rely on the identity of individual instances.

Since Java 16, **record** provides concise syntax for declaring data-carrying classes. Records also have **final** component fields and automatically generate **equals()**, **hashCode()**, and **toString()** from their components. Because of these similarities, records are often mistaken for value-based classes. These two concepts are related, yet not identical.

This lesson distinguishes the value-based contract from records, explains shallow immutability and deep immutability, and guides choosing the right data representation in modern Java.

## 1. What Is a Value-Based Class?

A value-based class is a class whose API contract requires programs to work according to the instance's value rather than the object's identity.

Java SE documentation describes the main characteristics:

- All instance fields declared by the class are **final**. These fields may still reference mutable objects.
- **equals()**, **hashCode()**, and **toString()** are computed from the values of the fields and referenced objects, not based on instance identity.
- When two instances are equal according to **equals()**, the class's methods treat them as interchangeable without changing observable behavior.
- The class does not use the instance's monitor for synchronization.
- The API does not promise that each value creation yields a unique identity. Factories may return the same instance for equal values.
- The class is **final** and has an inheritance hierarchy following the value-based contract.

Some familiar examples in the Java library:

- Wrappers such as **Integer**, **Long**, **Boolean**, **Double**.
- **Optional**, **OptionalInt**, **OptionalLong**, **OptionalDouble**.
- Many types in **java.time**, such as **LocalDate**, **LocalDateTime**, **Instant**, **Duration**, and **Period**.

The reliable way to identify one is to read the class's JavaDoc. The documentation usually states explicitly: **This is a value-based class** and links to the value-based contract description.

Do not classify a class merely because it has **final** fields, is a **final class**, is immutable, or overrides **equals()**. Those individual traits are insufficient to conclude that the class has a value-based contract.

## 2. What Is a Record and What Does Java Generate Automatically?

Records were standardized in Java 16 to represent a fixed group of data with less boilerplate code than an ordinary class.

For example:

~~~java
public record Point(int x, int y) {}
~~~

This declaration creates a record class having:

- Two components, **x** and **y**.
- Two corresponding fields of the form **private final**.
- A canonical constructor accepting the two components.
- Two accessors, **x()** and **y()**.
- Implementations of **equals()**, **hashCode()**, and **toString()** provided by the compiler if not declared explicitly.

It can be used as follows:

~~~java
Point first = new Point(3, 5);
Point second = new Point(3, 5);

System.out.println(first.x());              // 3
System.out.println(first.equals(second));   // true
System.out.println(first == second);        // false
System.out.println(first);                  // Point[x=3, y=5]
~~~

The two records have the same components, so they are equal according to **equals()**. However, two calls to **new** create two separate objects. In current Java, a record is still an object with identity: the **==** operator on two references checks whether they refer to the same object.

This is an important point when comparing records with value-based classes. Records provide component-based equality via default implementations, but the **record** keyword itself does not automatically declare a value-based contract for the class.

## 3. Where Do Value-Based Classes and Records Differ?

The two concepts have overlapping traits, yet answer two different questions:

- **Value-based class** describes the usage contract of a class in an API: equal instances are treated as interchangeable and programs should not rely on identity.
- **Record** is a kind of class declaration in the Java language: components are declared in the header, corresponding fields are final, and the compiler provides data members according to record rules.

The following table summarizes the differences:

| Criterion | Value-Based Class | Record in Current Java |
| --- | --- | --- |
| Nature | API contract on how instances are used | Class declaration construct carrying data |
| Instance fields | Declares only final fields per contract | Component fields are declared private final |
| equals() | Must reflect value, not rely on identity | Generated from components by default |
| hashCode() | Must be consistent with value equality | Generated from components by default |
| Identity | Must not rely on instance identity | Instances still have object identity |
| Monitor | Do not synchronize using instance monitor | The language still permits using the monitor, though records are usually not a good choice as locks |
| Immutability | Final fields do not guarantee deep immutability | Shallowly immutable |
| How to identify | JavaDoc explicitly states value-based contract | Look at the record declaration |

Example of a value-based class:

~~~java
import java.time.LocalDate;

LocalDate date1 = LocalDate.of(2026, 11, 27);
LocalDate date2 = LocalDate.of(2026, 11, 27);

System.out.println(date1.equals(date2)); // true
// Do not rely on date1 == date2.
~~~

Example of a record:

~~~java
public record CustomerId(String value) {}

CustomerId id1 = new CustomerId("C-100");
CustomerId id2 = new CustomerId("C-100");

System.out.println(id1.equals(id2)); // true
System.out.println(id1 == id2);      // false
~~~

Both examples have value equality. The difference is that **LocalDate** is declared by the Java API as a value-based class, whereas **CustomerId** is a record with normal identity per Java semantics.

Therefore, do not conclude that every record is a value-based class. Nor should you infer that every value-based class must be written as a record.

## 4. To What Extent Is a Record Immutable?

Java documentation describes records as *shallowly immutable*.

A record's component fields are **final**, so after the constructor initializes them, the program cannot reassign that field's reference or value. However, if a component references a mutable object, the internal state of the referenced object can still change.

For example:

~~~java
import java.util.ArrayList;
import java.util.List;

public record Team(String name, List<String> members) {}

List<String> names = new ArrayList<>();
names.add("An");

Team team = new Team("Backend", names);
names.add("Bình");

System.out.println(team.members()); // [An, Bình]
~~~

The record's **members** field cannot be reassigned to a different list after initialization, but the original list remains mutable. Modifying the list from outside changes the data observed through the record.

This shows that a **final reference** does not mean the referenced object is immutable.

### Defensive Copy with List

If you want the record to hold an unmodifiable snapshot of the input list, copy it in the canonical constructor:

~~~java
import java.util.List;

public record Team(String name, List<String> members) {
    public Team {
        members = List.copyOf(members);
    }
}
~~~

**List.copyOf()** creates an unmodifiable list and decouples the record's state from the mutable list passed in by the caller. If elements inside the list are also mutable objects, they can still be modified; this copy only protects the list structure and element references.

This is a practical way to increase a record's immutability when a component is a collection.

### Array Components Need Special Handling

Java arrays are mutable and do not override **equals()** to compare contents. If a record has an array component, the default equality implementation compares components using **Objects.equals()**; for arrays, this amounts to reference comparison.

For example:

~~~java
public record Payload(byte[] bytes) {}

Payload first = new Payload(new byte[] {1, 2});
Payload second = new Payload(new byte[] {1, 2});

System.out.println(first.equals(second)); // false
~~~

The two arrays contain the same bytes but are two different array objects, so the two records are not equal under the default implementation.

If array data needs protection, you can clone when receiving and when returning the component:

~~~java
public record Payload(byte[] bytes) {
    public Payload {
        bytes = bytes.clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
~~~

The code above prevents callers from mutating the internal array directly. However, if equality by array content is required, you must define **equals()** and **hashCode()** yourself using **Arrays.equals()** and **Arrays.hashCode()**, or choose a different data type with more appropriate content equality.

## 5. Is Value-Based Synonymous with Immutable?

These two terms should not be used interchangeably.

**Immutable** describes modifiability of state: after an object is created, its published state cannot change according to the class's contract. **Value-based** describes how programs are allowed to observe and use an instance: equality is based on value, equal instances are interchangeable, and identity is not part of the contract.

In the Java library, many common value-based classes are also immutable. For example, **LocalDate** does not provide operations to mutate the current date; date addition methods return a new date value. However, do not generalize that merely being immutable makes a class automatically value-based.

Conversely, a record with final fields can still hold references to mutable objects. Thus, a record may only be shallowly immutable.

They can be distinguished with the following questions:

| Question | Characteristic to Inspect |
| --- | --- |
| Can state change after object creation? | Immutability |
| Are equal instances interchangeable per the API contract? | Value-based semantics |
| Can individual instances be distinguished by identity? | Object identity |
| Do final fields point to mutable objects? | Shallow/deep immutability |

To design stable data, consider all three aspects: whether state can change, how equality is defined, and whether identity belongs to the usage contract.

## 6. Choosing a Class, Record, or Value-Based API?

Choose according to data purpose and the contract to be provided.

### Use record for a Data Carrier

Records are suitable when data has a fixed set of components and you want constructor, accessors, **equals()**, **hashCode()**, and **toString()** based on those components.

~~~java
public record OrderLine(String productCode, int quantity, long unitPrice) {
    public OrderLine {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (unitPrice < 0) {
            throw new IllegalArgumentException("unitPrice must not be negative");
        }
    }
}
~~~

The canonical constructor can validate input data or normalize components before assigning them to fields.

### Use a Regular Class When Lifecycle and State Management Are Needed

If an object has mutable state, rich business behavior, important identity, or needs inheritance control, a regular class is usually more suitable.

~~~java
public class ShoppingCart {
    private final String id;
    private int itemCount;

    public ShoppingCart(String id) {
        this.id = id;
    }

    public synchronized void addItem() {
        itemCount++;
    }

    public synchronized int itemCount() {
        return itemCount;
    }
}
~~~

This class has state that changes over time and business operations tied to a specific instance. Records are not the natural choice for every object in an application.

### Use Java's Value-Based Classes When the API Already Provides a Suitable Type

If you need dates, instants, nullable integers, or possibly absent results, prefer standard types with clear contracts:

~~~java
import java.time.LocalDate;
import java.util.Optional;

LocalDate dueDate = LocalDate.now().plusDays(7);
Optional<String> nickname = Optional.of("Minh");
~~~

These classes provide semantics and behavior defined by the Java API. When comparing, use **equals()**; do not rely on instance identity.

## 7. Should a Record Be Used as a synchronized Lock?

Records in current Java still have an object monitor like other classes, so the language permits writing:

~~~java
public record LockKey(String name) {}

LockKey key = new LockKey("inventory");

synchronized (key) {
    // Permitted at the language level
}
~~~

However, you should not choose a record as a synchronization lock in ordinary application design. Records are often exposed publicly as data carriers; other code may hold references to them and synchronize on the same monitor unexpectedly. Component-based equality also does not cause two equal records to share the same monitor.

Use a private lock instead:

~~~java
public class Inventory {
    private final Object lock = new Object();
    private int quantity;

    public void add(int amount) {
        synchronized (lock) {
            quantity += amount;
        }
    }
}
~~~

A point to distinguish: JEP 390 warnings apply to instances of classes recognized as value-based. The **record** keyword by itself does not make a class a value-based class and does not automatically forbid all identity operations on records. Even so, a **private final Object** lock remains a clearer and more controllable choice.

## 8. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| A record is a value-based class | Record is a language construct; value-based is an API contract |
| All records lack identity | Records in current Java are still objects with identity |
| Final fields make an object deeply immutable | Final fields can reference mutable objects |
| Records automatically protect collection components | Defensive copying is needed if you do not want to share mutable collections |
| Two equal records share the same reference | **equals()** can be true while **==** is false |
| Any immutable class is value-based | Check the contract and JavaDoc |
| Value-based instances can be used as monitors if immutable | The value-based contract advises against using the instance's monitor |

## 9. Conclusion

Value-based classes and records both support modeling data by value, yet they are not the same concept. A value-based class is an API contract requiring value-based equality and avoiding identity dependence. A record is a class construct standardized in Java 16 that auto-generates data members and provides shallow immutability.

When designing, use records for data carriers with fixed components, use regular classes for objects with lifecycles or mutable state, and use Java's value-based APIs when they already accurately model the data domain. Always check mutable components, defensive copying, equality, and identity before placing a data type into collections or synchronization mechanisms.

## References

- [JEP 395: Records](https://openjdk.org/jeps/395)
- [Record — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Record.html)
- [JLS 27 — Record Classes (Section 8.10)](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.10)
- [Value-based Classes — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/doc-files/ValueBased.html)
- [List.copyOf() — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection))
- [Arrays.equals() — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Arrays.html#equals(byte[],byte[]))
- [Arrays.hashCode() — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Arrays.html#hashCode(byte[]))
