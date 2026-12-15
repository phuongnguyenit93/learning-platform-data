# Declaring Record Headers, Components, and Component Data Types

## 1. The Big Picture

In Java 16, `record` became an official language feature (JEP 395). It is a class declaration form used to represent a **set of values with a defined and public structure**. This syntax remains a stable part of modern Java and does not require `--enable-preview`.

For example, when an API needs to return a course code, title, and lesson count:

```java
public record CourseSummary(String code, String title, int lessonCount) {}
```

The list `(String code, String title, int lessonCount)` is called the **record header**. Each type-and-name pair in the list is a **record component**. Components define the data structure and participate in the class's API, from constructors to accessors and value-based comparison behavior.

**Lesson objectives:**

- Read and write record header syntax accurately, including records with no components.
- Distinguish components, automatically generated fields, constructor parameters, and accessors.
- Choose appropriate data types for components: primitives, reference types, generics, collections, arrays.
- Understand how component order, names, varargs, and annotations affect the API contract.
- Avoid common mistakes related to mutable data types.

## 2. Structure of a Record Declaration

Basic form:

```java
[modifiers] record RecordName(Type1 component1, Type2 component2, ...) {
    // Constructors, methods, and valid members (if needed)
}
```

Here, `modifiers` are class modifiers appropriate to the declaration scope, such as `public`; `RecordName` is the type name; each component must have a **type and name**. Parentheses are always required, even when there are no components.

Examples:

```java
record Pixel(int red, int green, int blue) {}

record EmptySignal() {}

record Event(String type, java.time.Instant occurredAt) {}
```

| Syntax Part | Meaning | In `record Event(String type, Instant occurredAt)` |
| --- | --- | --- |
| `record` | Declares a record class. | `record` |
| Record name | Identifier of the data type. | `Event` |
| Record header | Component list in a fixed order. | `(String type, Instant occurredAt)` |
| Component type | Specifies the kind of value stored/read. | `String`, `Instant` |
| Component name | Names the data and accessor. | `type`, `occurredAt` |
| Record body | Place to declare additional logic when needed. | `{}` |

If declaring a top-level `public` record, place it in `RecordName.java`. Records can be declared package-private or nested inside a class; the complete example at the end of this lesson uses a nested record to run everything in a single file.

### The Record Header Is Part of the API Contract

Given:

```java
record Book(String isbn, String title, int pageCount) {}
```

Java generates members semantically equivalent to:

| Capability | Derived from Header |
| --- | --- |
| Data storage fields | `private final String isbn`, `private final String title`, `private final int pageCount` |
| Canonical constructor | `Book(String isbn, String title, int pageCount)` |
| Public accessors | `isbn()`, `title()`, `pageCount()` |
| Comparison and description | `equals(Object)`, `hashCode()`, `toString()` based on the components |

This table is an explanation, not Java source code to copy verbatim into the body. The compiler declares the fields and required members automatically. You do not need to write them manually for a basic record.

```java
Book book = new Book("978-01", "Java Records", 240);

System.out.println(book.isbn());       // 978-01
System.out.println(book.title());      // Java Records
System.out.println(book.pageCount());  // 240
```

Note that the default accessor has the **same name as the component**: `title()`, not `getTitle()`. A record is still a **reference type**; instances are created with `new`.

## 3. How Do Components Differ from Fields and Constructor Parameters?

A *record component* is a declaration in the header, not a field written directly by the developer in the body. From a component such as `String email`, the compiler provides:

1. A `private final` field to store the value.
2. A `public String email()` accessor returning the field value.
3. A corresponding parameter in the canonical constructor.

Thus, the same name `email` appears in multiple related roles, but their origin is the **component declaration**.

```java
record Contact(String email) {}

Contact contact = new Contact("student@example.com");
String address = contact.email();
```

Additional instance fields outside the components cannot be declared:

```java
// Invalid: adding instance state outside the header
// record Contact(String email) {
//     private String nickname;
// }
```

Conversely, `static` fields or helper methods are valid because they do not create per-instance state:

```java
record Temperature(double celsius) {
    static final double FREEZING_POINT = 0.0;

    boolean isFreezing() {
        return celsius <= FREEZING_POINT;
    }
}
```

A record is implicitly `final`, has `java.lang.Record` as its direct superclass, and cannot `extends` an arbitrary class; it can still `implements` interfaces.

## 4. Choosing Data Types for Record Components

In principle, a component type is any **valid Java type usable as a value type**, except `void`. Common categories:

| Type Category | Header Example | When Appropriate |
| --- | --- | --- |
| Primitive | `record Size(int width, int height) {}` | Small, clear values; cannot be `null`. |
| `String` and wrappers | `record UserInfo(String name, Integer age) {}` | Text and numbers that may be absent by contract (if `null` is allowed). |
| Standard value types | `record Price(java.math.BigDecimal amount) {}` | Money or decimals requiring exact precision. |
| Date/time API | `record Deadline(java.time.Instant at) {}` | Points in time. |
| Enum | `record Ticket(Status status) {}` | Status restricted to a defined set of values. |
| Another record | `record Segment(Point start, Point end) {}` | Nested structures with value semantics. |
| Generic collection | `record Catalog(java.util.List<String> codes) {}` | Lists of data, requiring control over mutability. |
| Array | `record RawPacket(byte[] bytes) {}` | Acceptable when mutable state and array comparison are handled deliberately. |

Examples of choosing types for business data:

```java
import java.math.BigDecimal;
import java.time.LocalDate;

record InvoiceLine(String sku, int quantity, BigDecimal unitPrice) {}

record Enrollment(String studentId, LocalDate enrolledOn) {}
```

`BigDecimal`, `LocalDate`, and `String` have the helpful property of being immutable; a record itself does not make a mutable reference type immutable.

### Primitive or Wrapper?

```java
record Progress(int percent) {}
record OptionalScore(Integer score) {}
```

`int` always has a numeric value; `Integer` can hold `null`. Only use a wrapper when the data model genuinely needs to represent absence, and clearly specify where `null` is checked. Do not choose wrappers out of a mistaken belief that records require objects: records support primitives directly.

### Generic Types in the Header

A record can declare type parameters just like a class:

```java
record Pair<L, R>(L left, R right) {}

Pair<String, Integer> result = new Pair<>("completed", 200);

System.out.println(result.left());   // completed
System.out.println(result.right());  // 200
```

Generic records can also use type bounds:

```java
record NumberBox<T extends Number>(T value) {}

NumberBox<Integer> one = new NumberBox<>(1);
NumberBox<Double> pi = new NumberBox<>(3.14);
```

Component types can be `List<T>`, `Map<String, T>`, or a nested generic type. Choose public types that are specific enough for callers to understand the structure; avoid raw types like `List`, which lose compile-time type checking.

```java
import java.util.List;
import java.util.Map;

record ResultPage<T>(List<T> items, int total) {}
record Metrics(Map<String, Long> counts) {}
```

The examples above only show syntax; if the input collection can be mutated, add a defensive copy as shown in Section 7.

## 5. How Important Are Component Order and Names?

A record header is **ordered**, not an unordered set of name–type pairs.

```java
record Dimensions(int width, int height) {}

Dimensions value = new Dimensions(1920, 1080);
```

Constructor calls follow the exact `(width, height)` order. If the header is changed to `record Dimensions(int height, int width)`, code calling the constructor with two integers still compiles, but the meaning of the data is swapped. This is the kind of bug that can silently pass compile-time checks.

Component names also generate accessors and appear in structural information accessible via reflection. Therefore, renaming, reordering, changing types, or adding/removing components must be treated as an **API change**, especially for code published to other modules or used as DTOs.

Component names follow Java identifier rules and cannot be duplicated. Java also forbids certain names that clash with parameterless methods of `Object`, such as `toString`, `hashCode`, `getClass`, and `wait`.

```java
// Invalid: duplicate component name
// record Pair(int value, String value) {}

// Invalid: component name conflicts with an Object method
// record DebugValue(String toString) {}

// Invalid: components require an explicit type declaration
// record Invalid(var count) {}

// Invalid: void cannot be a component type
// record InvalidReturn(void result) {}
```

There is no syntax for placing **default values directly in the header**, such as `record Options(int timeout = 30)`. To provide a way to create objects with default values, add a secondary constructor calling `this(...)`:

```java
record Options(int timeoutSeconds, boolean verbose) {
    Options() {
        this(30, false);
    }
}

Options defaults = new Options();
```

## 6. Varargs Components and Empty Records

Java allows at most one *variable arity* (varargs) component, and if present, it **must be in the last position** in the header:

```java
record Tags(String category, String... values) {}

Tags tags = new Tags("java", "records", "generics");
System.out.println(tags.values().length); // 2
```

The `String... values` parameter allows passing multiple trailing arguments; **the actual component type is `String[]`**. The `values()` accessor returns an array, so callers can modify its contents unless defensive copying is designed.

```java
// Invalid: varargs is not last
// record Wrong(String... values, int version) {}
```

In addition, a record with no components is valid:

```java
record RefreshRequested() {}

RefreshRequested signal = new RefreshRequested();
```

An empty record can represent a signal carrying no data, but use it only when the domain meaning is genuinely clear; not every class needs to be turned into a record.

## 7. Mutable Reference Types: The Most Common Component Trap

Record fields are `private final`, but this is only **shallow immutability**. That means a component holding a reference to an `ArrayList` or an array can still observe state changes.

```java
import java.util.ArrayList;
import java.util.List;

record UnsafeTopics(List<String> names) {}

List<String> source = new ArrayList<>(List.of("record"));
UnsafeTopics topics = new UnsafeTopics(source);
source.add("stream");

System.out.println(topics.names()); // [record, stream]
```

To represent a reliable snapshot when a component is a list of immutable `String`s, copy it in the constructor:

```java
import java.util.List;
import java.util.Objects;

record CourseTopics(List<String> names) {
    CourseTopics {
        names = List.copyOf(Objects.requireNonNull(names, "names"));
    }
}
```

`List.copyOf()` creates or reuses a structurally unmodifiable list, preventing modifications to the source list. It **does not deep-copy** elements if they are mutable; therefore, the component types themselves should be chosen with clear business semantics.

### Why Do Arrays Require Extra Care?

```java
record Bytes(byte[] data) {}

Bytes a = new Bytes(new byte[] {1, 2});
Bytes b = new Bytes(new byte[] {1, 2});

System.out.println(a.equals(b)); // false
```

Two distinct arrays containing the same elements are still not equal according to `Object.equals()`. A record's default component comparison does not automatically become `Arrays.equals()`. Moreover, arrays can be modified through the accessor. If domain semantics require content-based comparison, consider designing a dedicated value type or a collection with appropriate value semantics, while protecting data from mutation.

## 8. Annotations and Component Information via Reflection

Record headers can place **annotations** on components. When building schema-inspection tools or reading metadata, Java 16 and later provide `Class.isRecord()` and `Class.getRecordComponents()`.

Example of an annotation targeting only record components:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.RECORD_COMPONENT)
@Retention(RetentionPolicy.RUNTIME)
@interface DisplayName {
    String value();
}

record Customer(@DisplayName("Customer ID") String id, int points) {}
```

When reading it:

```java
import java.lang.reflect.RecordComponent;

for (RecordComponent component : Customer.class.getRecordComponents()) {
    DisplayName displayName = component.getAnnotation(DisplayName.class);
    String label = displayName == null
        ? component.getName()
        : displayName.value();
    System.out.println(component.getName() + " -> " + label);
}
```

In this example, the annotation is available at runtime thanks to `@Retention(RUNTIME)` and applies to `RECORD_COMPONENT`. An annotation in the header can also be propagated by the compiler to the corresponding field, accessor, or constructor parameter **if** the annotation's `@Target` permits that context. Do not assume every annotation on a component is present in all of those locations.

With `getRecordComponents()`, each `RecordComponent` also lets you retrieve its name (`getName()`), type (`getType()`), generic type (`getGenericType()`), and accessor method (`getAccessor()`). This is the official reflection API, suitable when you genuinely need to inspect a record's structure at runtime.

## 9. Complete Example: Designing a Header for Course Data

The following example combines declaring components with a generic type, a standard date/time type, an immutable collection, and reading the header with reflection. Save the whole code to **`Demo.java`**:

```java
import java.lang.reflect.RecordComponent;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class Demo {
    record CourseCard<T>(
        String code,
        T detail,
        List<String> topics,
        LocalDate publishedAt
    ) {
        CourseCard {
            code = Objects.requireNonNull(code, "code").strip();
            detail = Objects.requireNonNull(detail, "detail");
            topics = List.copyOf(Objects.requireNonNull(topics, "topics"));
            publishedAt = Objects.requireNonNull(publishedAt, "publishedAt");

            if (code.isEmpty()) {
                throw new IllegalArgumentException("code must not be blank");
            }
        }

        boolean hasTopic(String topic) {
            return topics.contains(topic);
        }
    }

    public static void main(String[] args) {
        List<String> source = new ArrayList<>(List.of("record", "stream"));

        CourseCard<String> first = new CourseCard<>(
            " JAVA-16 ",
            "Java 16 improvements",
            source,
            LocalDate.of(2021, 3, 1)
        );

        source.add("external-change");

        CourseCard<String> second = new CourseCard<>(
            "JAVA-16",
            "Java 16 improvements",
            List.of("record", "stream"),
            LocalDate.of(2021, 3, 1)
        );

        System.out.println(first.code());        // JAVA-16
        System.out.println(first.topics());      // [record, stream]
        System.out.println(first.equals(second)); // true
        System.out.println(first.hasTopic("record")); // true
        System.out.println(CourseCard.class.isRecord()); // true

        for (RecordComponent component : CourseCard.class.getRecordComponents()) {
            System.out.println(
                component.getName() + " : " + component.getGenericType().getTypeName()
            );
        }
    }
}
```

Compile and run on **JDK 16 or later**:

```bash
javac --release 16 Demo.java
java Demo
```

In this example:

1. The header contains four components in the order `code`, `detail`, `topics`, `publishedAt`. Thus the canonical constructor accepts four corresponding arguments.
2. `T detail` is a generic component; in this instantiation `T` is chosen as `String`.
3. `List<String> topics` requires a defensive copy to keep a stable snapshot.
4. `LocalDate` is an immutable value type from the Java Date/Time API.
5. `getRecordComponents()` lets you inspect components in declaration order and read type information, including generic signatures.

## 10. Common Errors and How to Check Them

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `new Person("Lan", 20)` is rejected | The actual header has a different order or types. | Check the component list against the constructor call. |
| Calling `person.getName()` fails to compile | The default accessor is `name()`. | Use `person.name()` or check integration library APIs. |
| Writing `record R(var value)` fails to compile | Components require an explicit type declaration. | Choose `String`, `int`, `List<String>`, etc. |
| Data inside the record still changes | Component holds a mutable collection/array. | Protect with immutable types or defensive copying. |
| Two records holding arrays with identical contents are not equal | Array `equals()` is reference-based. | Redesign component types/equality semantics as needed. |
| After swapping two components of the same type, results are wrong | Constructor still compiles but argument meanings are swapped. | Treat the header as an API contract; update call sites and test realistic scenarios. |
| Annotation does not appear at runtime | `@Retention` or `@Target` is unsuitable. | Verify `RUNTIME` and `RECORD_COMPONENT` for component metadata. |

## 11. Practice Exercises

1. Declare `record ApiResponse(int statusCode, String message)` and identify the name, type, and order of each component. Create two instances with identical values and check `equals()`.
2. Write `record Pair<A, B>(A first, B second)`. Create a `Pair<String, Long>` and explain the return types of `first()` and `second()`.
3. Declare `record Lesson(String title, List<String> topics)`. Add a constructor with defensive copying and demonstrate that modifying the source list does not affect the data inside the record.
4. Write `record Tags(String category, String... names)`. Explain why `names()` has type `String[]` and the risks of accessing the array directly.
5. Use `getRecordComponents()` to print the names and types of all components in a record of your choice. Try changing the declaration order and observe the output.

## Key Takeaways

**A record header is the data description of a record type**, not merely shorthand for a field list. Each component has an explicit type and name; from there Java derives `private final` fields, accessors, and canonical constructor parameters. Component order and names help define the API, so they must be chosen stably. Records support primitives, reference types, generics, and varargs, but **do not automatically make data inside collections or arrays immutable**. Prefer component types that accurately reflect the value semantics your application intends to convey.

**Official references (stable features still applicable):**

- [OpenJDK JEP 395 – Records (finalized in Java 16)](https://openjdk.org/jeps/395)
- [Java Language Specification – Record Classes, Section 8.10](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.10)
- [Javadoc java.lang.Record](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Record.html)
- [Javadoc java.lang.reflect.RecordComponent](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/RecordComponent.html)
