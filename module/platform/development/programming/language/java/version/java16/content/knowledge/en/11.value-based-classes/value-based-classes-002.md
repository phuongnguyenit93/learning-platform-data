# Recognizing Value-Based Classes via the API Contracts of Wrappers, Optional, and java.time

In modern Java, many library classes are designed to represent **values** rather than an entity that needs to be identified by object identity. Familiar examples include wrapper classes such as **Integer**, the **Optional** classes, and date/time types in **java.time**. These classes are called *value-based classes*.

What needs to be learned is not just memorizing class names. Developers need to know how to read API contracts to determine whether a class is value-based, understand why two equal instances are interchangeable, and choose the appropriate comparison operation. This lesson focuses on the contract maintained in modern Java, using the Java SE 27 documentation as a reference baseline.

## 1. How to Recognize a Value-Based Class in the Java API

The most reliable method is to read the API documentation of the class itself. In the class description, JavaDoc typically states clearly:

> This is a value-based class.

Immediately following that, the documentation reminds readers that instances equal according to **equals()** should be treated as interchangeable; they should not be used for synchronization, and **equals()** should be used for comparison. The *value-based* link in JavaDoc leads to the document explaining the general contract of this group of classes.

According to the Java SE Value-based Classes document, the contract has the following key characteristics:

- The class declares only **final** instance fields. These fields may still reference mutable objects, so it cannot be inferred that every value-based class is deeply immutable.
- **equals()**, **hashCode()**, and **toString()** are computed from the values of the fields and the objects they reference, not based on instance identity.
- When two instances are equal according to **equals()**, the class's methods treat them as interchangeable without changing observable behavior.
- The class does not use the instance's intrinsic monitor for synchronization.
- The class makes no guarantee that each invocation of an instance creation mechanism will yield a unique identity. Factory methods may return the same reference for creations that produce equal values.
- The class is **final** and has an inheritance hierarchy consistent with the value-based contract.

These characteristics help explain the nature of this group of classes, but they should not be used as a speculative self-test. A class with **final** fields, an **equals()** method, or immutability is not necessarily declared value-based. Look for an explicit statement in the class's JavaDoc or official API documentation.

## 2. Recognizing Wrapper Classes in java.lang

The eight wrapper classes corresponding to the eight primitive value types are:

| Primitive Type | Wrapper Class |
| --- | --- |
| **byte** | **Byte** |
| **short** | **Short** |
| **int** | **Integer** |
| **long** | **Long** |
| **float** | **Float** |
| **double** | **Double** |
| **char** | **Character** |
| **boolean** | **Boolean** |

Current Java SE documentation marks these wrapper classes as value-based. For example, the **Integer** JavaDoc describes it as a wrapper for the **int** type, then explicitly states that it is a value-based class and instructs treating equal instances as interchangeable. **Byte**, **Long**, **Double**, **Boolean**, and the remaining wrappers share the same principle in their API contracts.

This has practical implications when comparing:

~~~java
Integer first = Integer.valueOf(1000);
Integer second = Integer.valueOf(1000);

System.out.println(first.equals(second)); // true
System.out.println(first == second);      // Do not rely on this result
~~~

The two variables represent the same numeric value, so **equals()** is the appropriate comparison. The result of **==** with two references reflects whether they point to the same object. The value-based contract does not guarantee that a factory must return a new instance or reuse an old one.

It is necessary to distinguish reference comparison from primitive comparison. When one operand is a primitive, Java may unbox the wrapper before performing the comparison:

~~~java
Integer first = Integer.valueOf(1000);
Integer second = Integer.valueOf(1000);

boolean sameReference = first == second;
boolean sameNumber = first.intValue() == second.intValue();
boolean sameValue = first.equals(second);
~~~

- **sameReference** checks the identity of the two references and is unsuitable for checking the value of a value-based class.
- **sameNumber** compares two primitive values after unboxing.
- **sameValue** compares according to the wrapper's **equals()** contract.

In ordinary code, prefer primitive types when you only need to store and compute numeric values; use wrappers when you need to represent an absent value, work with generics, or use APIs that require objects.

### Creating Wrappers the Modern Way

Do not use constructors such as **new Integer(42)** or **new Boolean(true)**. Direct instance-creation constructors for wrappers are deprecated and are no longer the recommended way to create objects. Use autoboxing, **valueOf()**, or the appropriate parse method:

~~~java
Integer count = 42;                   // Autoboxing
Integer parsed = Integer.valueOf("42");
int primitive = Integer.parseInt("42");
~~~

This style aligns with current APIs and avoids making assumptions about wrapper identity.

## 3. Recognizing Optional and Primitive Optional Classes

**Optional<T>** is a container that may hold a non-null value or represent the absence of a result. The class's JavaDoc explicitly states that it is a value-based class. This contract also applies to the specialized classes:

- **OptionalInt** holds an **int** value or an empty state.
- **OptionalLong** holds a **long** value or an empty state.
- **OptionalDouble** holds a **double** value or an empty state.

The JavaDoc for all three specialized Optional classes also clearly states that they are value-based classes. Therefore, do not use the identity of these containers to decide whether they represent the same result.

For example:

~~~java
Optional<String> first = Optional.of("Java");
Optional<String> second = Optional.of(new String("Java"));

System.out.println(first.equals(second)); // true
~~~

The two Optionals are equal because both contain a **String** value that is equal according to **String.equals()**. Whether an Optional is empty or holds a value is also part of the container's value state:

~~~java
Optional<String> noName1 = Optional.empty();
Optional<String> noName2 = Optional.empty();

System.out.println(noName1.equals(noName2)); // true
~~~

Do not test two Optionals with **==**, even when they are created with **empty()**. The API makes no promise regarding the identity of factory results.

Some commonly used current methods:

~~~java
import java.util.Optional;
import java.util.OptionalInt;

String rawName = null;
Optional<String> name = Optional.ofNullable(rawName);

String displayName = name.orElse("Guest");
name.ifPresent(System.out::println);

Optional<Integer> age = Optional.of(20);
OptionalInt count = OptionalInt.of(3);
~~~

**Optional** is primarily designed as a method return type when there is a clear need to represent the case of no result. A variable of type Optional should always reference an Optional object; do not assign the variable itself to **null**. Inside an Optional, the contained value may be another object; the value-based nature of the container does not automatically make the contained object immutable.

## 4. Recognizing Value Types in java.time

The **java.time** API provides types representing dates, times, instants, and durations. Many core classes in this package are declared as value-based classes by JavaDoc. They can be recognized through the following common examples:

| Class | Value Represented | Notes |
| --- | --- | --- |
| **LocalDate** | Date in the ISO calendar, without time or time zone | Suitable for representing birth dates or business dates |
| **LocalTime** | Local time, without date or time zone | Represents only the time portion |
| **LocalDateTime** | Local date and time, without time zone | Does not identify an instant without an offset or zone |
| **Instant** | A point on the timeline | Often used as a timestamp |
| **OffsetDateTime** | Date and time with a UTC offset | Can identify an instant |
| **ZonedDateTime** | Date and time with a time zone | Carries ZoneId rules |
| **Duration** | Time-based amount in seconds and nanoseconds | Suitable for measuring duration |
| **Period** | Date-based amount in years, months, and days | Suitable for calendar-based calculations |

These are representative examples, not a rule that every class in **java.time** is automatically value-based. When working with another type in this package, check the JavaDoc of that specific class.

For instance, the JavaDoc for **LocalDate**, **LocalDateTime**, **Instant**, **Duration**, **Period**, **OffsetDateTime**, and **ZonedDateTime** all include a value-based declaration. These classes are also described as immutable and thread-safe. Because their state represents dates, times, or intervals, instances with the same value are interchangeable in calculations according to the API contract.

~~~java
import java.time.LocalDate;

LocalDate fromFactory = LocalDate.of(2026, 11, 27);
LocalDate fromText = LocalDate.parse("2026-11-27");

System.out.println(fromFactory.equals(fromText)); // true
~~~

The two ways of creation produce the same calendar date. Use **equals()** to compare dates. Do not use **==** to determine whether they represent the same date.

### Choosing the Right Date/Time Type for the Data Meaning

Recognizing value-based classes also helps interpret data models properly:

- Use **LocalDate** for a calendar date, such as a birth date or invoice date.
- Use **LocalDateTime** for a local date and time when the context already determines the time zone elsewhere.
- Use **Instant** to store an absolute point in time, such as when an event was recorded.
- Use **OffsetDateTime** when you need to store a date and time along with a UTC offset.
- Use **ZonedDateTime** when time zone rules such as **Asia/Ho_Chi_Minh** or **Europe/Paris** need to be applied.
- Use **Duration** for a time amount measured in seconds and nanoseconds; use **Period** for a time amount measured in years, months, and days.

The following example illustrates the difference between an instant and a local date-time:

~~~java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;

Instant eventTime = Instant.parse("2026-11-27T03:00:00Z");

LocalDateTime localTime = LocalDateTime.ofInstant(
    eventTime,
    ZoneId.of("Asia/Ho_Chi_Minh")
);
~~~

**Instant** represents a point on the timeline; **LocalDateTime** represents the date and time reading on a local clock. Both are value-based types, but they carry different business meanings. Choose the type based on the data to be represented, then compare according to that type's value contract.

## 5. Process for Checking Whether a Class Is Value-Based

When encountering an unfamiliar library class, you can check using the following process:

1. Open the class's JavaDoc for the exact Java version the project uses.
2. Read the class description and look for the statement **This is a value-based class** or a link to the Value-based Classes document.
3. Read the descriptions of **equals()** and **hashCode()** to understand what state determines whether two instances are equal.
4. Check whether the instance-creation API guarantees a unique identity. For a value-based class, never assume a factory always creates a new object.
5. Check the advisories regarding synchronization and identity-sensitive operations.
6. Choose usage based on the value the class represents: compare using **equals()**, use **hashCode()** according to contract, and avoid identity-dependent logic.

Do not classify a class merely because it is **final**, immutable, or has factory methods. Those are common traits in value-based design, but the declaration in the API documentation is the basis that must be checked.

## 6. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| Every immutable class is a value-based class | Immutable and value-based are two different characteristics; check the JavaDoc |
| Calling a factory twice is guaranteed to return two different objects | A value-based class factory does not guarantee unique identity |
| Calling a factory twice is guaranteed to return the same object | The API also does not guarantee reusing the same instance |
| Optional has only one value-based class | Optional, OptionalInt, OptionalLong, and OptionalDouble all have value-based contracts |
| Every class in java.time is automatically value-based | Check the declaration in each class's JavaDoc |
| Immutable instances can be safely used as monitors | Immutability does not guarantee exclusive monitor ownership; do not synchronize on value-based instances |

## 7. Conclusion

To recognize value-based classes, read the declaration and contract in the class's JavaDoc. Primitive wrapper classes, **Optional** along with its primitive Optional variants, and many core types in **java.time** are examples clearly declared by Java SE.

This contract allows a program to work based on values and treat equal instances as interchangeable. Therefore, use **equals()** for comparisons, **hashCode()** according to the value contract, choose the right data type for the business meaning, and avoid depending on instance identity.

## References

- [Value-based Classes — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/doc-files/ValueBased.html)
- [Integer — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Integer.html)
- [Optional — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Optional.html)
- [OptionalInt — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/OptionalInt.html)
- [OptionalLong — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/OptionalLong.html)
- [OptionalDouble — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/OptionalDouble.html)
- [LocalDate — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/LocalDate.html)
- [LocalTime — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/LocalTime.html)
- [LocalDateTime — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/LocalDateTime.html)
- [Instant — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Instant.html)
- [Duration — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Duration.html)
- [Period — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Period.html)
- [OffsetDateTime — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/OffsetDateTime.html)
- [ZonedDateTime — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/ZonedDateTime.html)
