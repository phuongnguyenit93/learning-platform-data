# Members Automatically Generated from the Record Header

## 1. What Does the Record Header Generate?

Since Java 16, `record` has been an official feature for declaring a data-carrier class whose structure is expressed directly in the header. The header is not merely a constructor parameter list: it defines the record's components and serves as the basis for Java to implicitly declare the corresponding members.

Example:

```java
public record Point(int x, int y) {}
```

With just a single line of declaration, the `Point` type already has:

- Two component fields `private final int x` and `private final int y`.
- A canonical constructor accepting `x` and `y` in exact header order.
- Two public accessors `x()` and `y()`.
- `equals(Object)`, `hashCode()`, and `toString()` methods based on the components.

These are **implicitly declared** members according to the rules of the language. The compiler generates the necessary implementation in bytecode. If the developer explicitly declares a customizable corresponding member, that implicit member will not be declared a second time.

Lesson objectives:

- Accurately identify the fields, constructors, accessors, and methods derived from the header.
- Understand the default behavior of `equals()`, `hashCode()`, and `toString()`.
- Know when you can explicitly declare members to change how they work.
- Inspect record structure using reflection when building general-purpose tools.
- Avoid confusing implicit record members with JavaBean-style getters/setters.

## 2. Map of Implicitly Declared Members

Consider the record:

```java
record Employee(String id, String name, int level) {}
```

The following table summarizes the members Java provides:

| Member | Equivalent Form | Purpose |
| --- | --- | --- |
| Component fields | `private final String id`, `private final String name`, `private final int level` | Store the value of each component. |
| Canonical constructor | `Employee(String id, String name, int level)` | Initialize all components in header order. |
| Accessors | `public String id()`, `public String name()`, `public int level()` | Read component values. |
| `equals(Object)` | `public boolean equals(Object other)` | Compare component values between two records. |
| `hashCode()` | `public int hashCode()` | Produce a hash code consistent with `equals()`. |
| `toString()` | `public String toString()` | Provide a textual representation of the record and components. |

This is a description of signatures and roles to learn how the language works, not code to copy into the body. For a basic record, Java already provides these members. There is no need to rewrite constructors, fields, accessors, or the three `Object` methods just to get default behavior.

### Implicit Members vs. Explicitly Declared Members

| Member | If Not Written in the Body | If Explicitly Declared |
| --- | --- | --- |
| Component fields | Java declares a `private final` field corresponding to each component. | No other instance fields may be declared to replace or add to record state. |
| Canonical constructor | Java declares the implicit canonical constructor. | Can write a compact canonical constructor or a full canonical constructor. |
| Component accessors | Java declares public accessors with the same names as components. | Can write explicit accessors, provided they follow accessor rules. |
| `equals()`, `hashCode()`, `toString()` | Java provides component-based implementations. | Can declare the corresponding methods to customize behavior. |

If a record already declares a canonical constructor, Java does not generate an extra implicit canonical constructor. Similarly, when a corresponding accessor or `Object` method is explicitly declared, the corresponding implicit implementation is not generated twice.

## 3. Component Fields: `private final`

Each component in the header corresponds to an instance field with the corresponding name and type. This field has two important characteristics:

- `private`: code outside the record cannot access the field directly.
- `final`: after initialization, the field cannot be reassigned to another value.

Example:

```java
record Account(String accountId, long balanceInCents) {}

Account account = new Account("A-100", 125_000);
System.out.println(account.accountId());
System.out.println(account.balanceInCents());
```

External code cannot write `account.accountId` to read the field because the field is `private`; nor can it assign `account.accountId = "A-200"` because the field is `final` and not directly accessible. The public way to read it is by calling the accessor `account.accountId()`.

No additional instance fields may be declared in the record body:

```java
// Invalid: records do not allow adding instance state outside components.
// record User(String name) {
//     private String cachedLabel;
// }
```

This rule keeps instance state completely described by the header. A record can still declare `static` constants, instance methods, `static` methods, nested types, and valid constructors:

```java
record Temperature(double celsius) {
    static final double ABSOLUTE_ZERO_C = -273.15;

    boolean isBelowFreezing() {
        return celsius < 0;
    }

    static Temperature absoluteZero() {
        return new Temperature(ABSOLUTE_ZERO_C);
    }
}
```

A field being `final` does not mean the referenced data inside is deeply immutable. If a component is a `List`, array, or mutable object, that object can still change. Consider component types and defensive copying when a stable snapshot is needed.

## 4. The Canonical Constructor Provided from the Header

The header:

```java
record Coordinate(int x, int y) {}
```

produces a canonical constructor accepting both components in order:

```java
Coordinate(int x, int y)
```

When no constructor is declared, the implicit canonical constructor initializes the fields from the corresponding parameters:

```java
Coordinate origin = new Coordinate(0, 0);
Coordinate point = new Coordinate(15, 25);
```

The canonical constructor has the same parameter list as the components in name, type, and order. The access level of the implicit canonical constructor matches the access level of the record. For example, a `public` record has a `public` implicit canonical constructor.

### When Data Validation Is Needed

You can replace the implicit canonical constructor with a compact canonical constructor:

```java
import java.util.Objects;

public record UserId(String value) {
    public UserId {
        value = Objects.requireNonNull(value, "value").strip();
        if (value.isEmpty()) {
            throw new IllegalArgumentException("value must not be blank");
        }
    }
}
```

A compact constructor is still the record's canonical constructor. Java assigns the parameters automatically after the constructor body completes normally; therefore, do not write `this.value = value` in the compact form. If declaring a full canonical constructor, the developer must assign all component fields manually.

Secondary constructors can also exist, but they must delegate to another constructor of the same record via `this(...)`. That way, initialization rules in the canonical constructor still apply to every way of creating an instance.

## 5. Automatically Generated Accessors

Given:

```java
record Student(String studentCode, String fullName, int score) {}
```

Java provides three public accessors:

```java
studentCode()
fullName()
score()
```

Accessors have names **exactly matching the component names**, without automatically adding a `get` prefix:

```java
Student student = new Student("S-01", "Lan", 90);

String code = student.studentCode();
String name = student.fullName();
int score = student.score();
```

An accessor takes no parameters and returns the type corresponding to the component. For primitive components, it returns the primitive value; for reference-type components, it returns the reference stored in the field.

### Can You Declare an Accessor Explicitly?

Yes. A record can declare an explicit accessor to add behavior such as defensive copying. An explicit accessor must be a `public`, parameterless method with a return type matching the component type. Example:

```java
import java.util.Objects;

record Packet(byte[] bytes) {
    Packet {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    public byte[] bytes() {
        return bytes.clone();
    }
}
```

The constructor copies the input array; the accessor copies the output array. Thus, callers cannot directly modify the internal array via either the input reference or the returned reference. The explicit accessor replaces the implicit accessor for the `bytes` component.

You do not need and should not put `@Override` on this accessor: a component accessor does not override a method declared in `java.lang.Record` or `Object`.

Note: the example above only protects array access. The record's default `equals()` and `hashCode()` still use Java array equality semantics—namely, comparing array references, not element-by-element contents. If content-based equality is required, you must design consistent `equals()` and `hashCode()` methods or choose a different component type.

## 6. `equals()` Generated from Components

If `equals(Object)` is not explicitly declared, a record has a default implementation that compares by **component values**. Two instances of the same record type are considered equal when their corresponding components are equal according to the semantics of each component's type.

```java
record Point(int x, int y) {}

Point first = new Point(3, 7);
Point second = new Point(3, 7);
Point third = new Point(3, 8);

System.out.println(first == second);       // false
System.out.println(first.equals(second));  // true
System.out.println(first.equals(third));   // false
```

`==` checks whether two variables reference the same object. The `equals()` provided by the record checks value equality of the record. The two instances `first` and `second` are different objects but equal by value.

For reference-type components, comparison is based on the component's `equals()` semantics. This means `String` normally compares by content, whereas arrays use the default array `equals()` and therefore compare by reference.

```java
record Tags(String[] values) {}

Tags a = new Tags(new String[] {"java", "record"});
Tags b = new Tags(new String[] {"java", "record"});

System.out.println(a.equals(b)); // false: two arrays with different references
```

Do not assume a record automatically turns every component into a type with content-based equality. A component's equality semantics still depend on that component's own type.

### Can You Write `equals()` Yourself?

Yes, because `equals(Object)` is a method of `Object` and a record can declare its own implementation. However, when customizing it, the developer is responsible for preserving the `equals()` contract:

- Reflexivity: `x.equals(x)` must be `true`.
- Symmetry and transitivity.
- Consistency when the state used for comparison does not change.
- `x.equals(null)` must be `false`.
- If two objects are equal, their `hashCode()` values must be equal.

Example of a username record wanting case-insensitive comparison:

```java
import java.util.Locale;
import java.util.Objects;

record UserName(String value) {
    UserName {
        value = Objects.requireNonNull(value, "value").strip();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof UserName that
            && value.equalsIgnoreCase(that.value);
    }

    @Override
    public int hashCode() {
        return value.toLowerCase(Locale.ROOT).hashCode();
    }
}
```

Because `equals()` changed the equality rule, `hashCode()` must also change according to the same rule. Do not override `equals()` while leaving the default `hashCode()` if doing so violates the contract. For most simple DTOs and value objects, keep the default component-based implementation.

## 7. `hashCode()` Generated from Components

When not explicitly declared, `hashCode()` is generated based on the components. Java's most important rule still applies: two objects that are equal according to `equals()` must have the same `hashCode()`.

```java
record CustomerKey(String tenant, long customerId) {}

CustomerKey key1 = new CustomerKey("north", 101);
CustomerKey key2 = new CustomerKey("north", 101);

System.out.println(key1.equals(key2));        // true
System.out.println(key1.hashCode() == key2.hashCode()); // true
```

This makes records convenient to use as keys in a `HashMap` or elements in a `HashSet`:

```java
import java.util.HashMap;
import java.util.Map;

record ProductKey(String sku, String region) {}

Map<ProductKey, String> products = new HashMap<>();
products.put(new ProductKey("SKU-01", "VN"), "Keyboard");

String name = products.get(new ProductKey("SKU-01", "VN"));
System.out.println(name); // Keyboard
```

The lookup succeeds because the new key equals the stored key according to `equals()` and has the same hash code. Do not rely on a specific `hashCode()` number: Java does not guarantee a fixed hash code value across runs or implementation versions. Hash codes serve data structures, not unique identifiers or checksums.

If a mutable component is modified after the object is used as a key, lookup results may no longer behave as expected. Therefore, key records should contain components with stable value semantics—immutable or defensively protected.

## 8. `toString()` Generated from Components

When not explicitly declared, `toString()` produces a textual representation containing the record name along with component names and values. Typical example:

```java
record Range(int start, int end) {}

Range range = new Range(10, 20);
System.out.println(range);
// Typically displays: Range[start=10, end=20]
```

The exact format of the string is not a data protocol. Do not parse the `toString()` string to reconstruct objects, persist them, or exchange data with other systems. If JSON, XML, or an API format is needed, use an appropriate serializer and schema.

### Customizing the Representation When Needed

You can explicitly declare `toString()` to format according to application needs:

```java
record Money(String currency, long minorUnits) {
    @Override
    public String toString() {
        return currency + " " + minorUnits;
    }
}
```

A practical reason to customize it is to prevent sensitive data from appearing in logs:

```java
record AccessToken(String value) {
    @Override
    public String toString() {
        return "AccessToken[redacted]";
    }
}
```

The default `toString()` may display component values, so do not inadvertently log passwords, tokens, secret keys, or sensitive personal data. Logging must comply with the application's data policies.

## 9. Inspecting Components with Reflection

When building general-purpose tools—such as displaying DTO structures, generating documentation, or mapping data—Java provides a reflection API for records. Starting in Java 16, you can use `Class.isRecord()` and `Class.getRecordComponents()`.

```java
import java.lang.reflect.RecordComponent;

record Course(String code, String title, int lessonCount) {}

Class<?> type = Course.class;

if (type.isRecord()) {
    for (RecordComponent component : type.getRecordComponents()) {
        System.out.println("Name: " + component.getName());
        System.out.println("Type: " + component.getType().getTypeName());
        System.out.println("Accessor: " + component.getAccessor().getName());
    }
}
```

`getRecordComponents()` returns component metadata in header order. Each `RecordComponent` allows querying:

| API | Information |
| --- | --- |
| `getName()` | Component name. |
| `getType()` | `Class` object representing the component type after applying runtime type rules. |
| `getGenericType()` | General declared type, useful when the component uses generics. |
| `getAccessor()` | Accessor method of the component. |
| `getAnnotatedType()` | Component type along with type annotation information. |

This example only reads the type structure; it neither creates instances nor reads component values of a specific instance. To get a value from an object, call the corresponding accessor or call `RecordComponent.getAccessor().invoke(instance)` when dynamic reflection is truly needed. When using dynamic reflection, handle exceptions declared by the API and mind access permissions.

## 10. Comprehensive Example: A Record for a Course

The following example shows the implicit members working together. Save to **`Demo.java`**:

```java
import java.lang.reflect.RecordComponent;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class Demo {
    record Course(String code, String title, int lessonCount) {
        Course {
            code = Objects.requireNonNull(code, "code").strip();
            title = Objects.requireNonNull(title, "title").strip();

            if (code.isEmpty() || title.isEmpty()) {
                throw new IllegalArgumentException("code and title are required");
            }
            if (lessonCount < 0) {
                throw new IllegalArgumentException("lessonCount must be non-negative");
            }
        }
    }

    public static void main(String[] args) {
        Course java = new Course(" JAVA-16 ", "Records", 8);
        Course same = new Course("JAVA-16", "Records", 8);

        // Accessors derived from components.
        System.out.println(java.code());
        System.out.println(java.title());
        System.out.println(java.lessonCount());

        // Default equals/hashCode based on components.
        System.out.println(java == same);       // false
        System.out.println(java.equals(same));  // true

        Map<Course, String> descriptions = new HashMap<>();
        descriptions.put(java, "Data carrier");
        System.out.println(descriptions.get(same)); // Data carrier

        // Default toString provides the record representation.
        System.out.println(java);

        // Reflection reads component structure in header order.
        for (RecordComponent component : Course.class.getRecordComponents()) {
            System.out.println(
                component.getName() + " : " + component.getType().getTypeName()
            );
        }
    }
}
```

Compile and run on JDK 16 or later:

```bash
javac --release 16 Demo.java
java Demo
```

In this example:

1. `Course` has a compact canonical constructor to normalize and validate data. The implicit canonical constructor is not generated because a compact constructor was declared.
2. Component fields and accessors are still implicitly declared from the header.
3. `equals()`, `hashCode()`, and `toString()` are still provided because the body does not declare these methods itself.
4. `same` is a different object from `java`, but equal by components so it can look up the same key in `HashMap`.
5. Reflection shows the names and types of components in declaration order.

## 11. When to Keep Defaults, When to Customize?

| Need | Appropriate Choice |
| --- | --- |
| DTO with clear components and natural value equality | Keep default accessors, `equals()`, `hashCode()`, and `toString()`. |
| Component requiring validation or normalization at creation | Write a compact canonical constructor or full canonical constructor. |
| Component is a collection/array whose contents need protection | Defensive copy in constructor; optionally declare an explicit accessor returning a copy. |
| Need special business-defined equality rules | Declare `equals()` and `hashCode()` consistently; verify the full Java contract. |
| Need custom log representation or hiding sensitive data | Declare `toString()` explicitly and check other logging paths. |
| Need a general tool to inspect record structure | Use `Class.isRecord()` and `Class.getRecordComponents()`. |

Common mistakes:

1. Thinking records auto-generate a `getName()` getter: the accessor is `name()`.
2. Thinking you can add instance fields to cache data: a record's instance state is restricted to its components.
3. Thinking `final` makes collections or arrays immutable: mutable data must be protected.
4. Overriding `equals()` while forgetting `hashCode()`: this can break `HashMap` and `HashSet` behavior.
5. Using the `toString()` string as a storage format: this format is not a protocol.
6. Logging records containing tokens or sensitive data: default `toString()` may display component values.

## Key Takeaways

The record header is the source describing the components. From the header, Java implicitly declares `private final` fields, the canonical constructor, accessors with the same names as components, and the three methods `equals()`, `hashCode()`, `toString()` if you do not explicitly declare the corresponding members. Default `equals()` and `hashCode()` are based on component values; `toString()` provides a readable representation but is not a data-exchange format. You can customize accessors, constructors, and `Object` methods when there is a clear requirement, while maintaining Java's contracts. Reflection provides a way to read component metadata in header order. These capabilities are stable parts of Java records since Java 16 and continue to apply in modern Java.

**Official references:**

- [OpenJDK JEP 395 – Records](https://openjdk.org/jeps/395)
- [Java Language Specification – Record Classes, Section 8.10](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.10)
- [Java API – java.lang.Record](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Record.html)
- [Java API – java.lang.reflect.RecordComponent](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/RecordComponent.html)
