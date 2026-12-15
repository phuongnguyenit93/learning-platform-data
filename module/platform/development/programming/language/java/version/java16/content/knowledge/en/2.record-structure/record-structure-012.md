# Restrictions on Additional Instance Fields and Instance Initializers

## 1. A Record's Instance State Is Described in the Header

A record uses the record header to publicly declare all components that make up its instance state. Each component corresponds to a `private final` instance field implicitly declared by Java. Therefore, a record does not allow declaring additional instance fields in the body and also does not allow declaring instance initializer blocks.

Valid example:

~~~java
record Product(String code, int quantity) {
    long totalUnits() {
        return quantity;
    }
}
~~~

`code` and `quantity` are the only two components forming the instance state of `Product`. The `totalUnits()` method can compute from components, but cannot add an instance field like `cachedTotal` to store hidden state.

These restrictions are official language rules for records since Java 16, continuing to apply in modern Java. They ensure a record's data structure, constructor, accessors, and value methods are all grounded in one explicit list of components.

Lesson objectives:

- Understand why records cannot declare additional instance fields.
- Recognize that instance initializer blocks are invalid in records.
- Distinguish instance fields from local variables, methods, and static members.
- Place validation and normalization logic in the canonical constructor.
- Choose approaches when derived values, caching, or mutable state are needed.
- Avoid confusing a record's state restriction with deep object immutability.

## 2. No Instance Fields Outside Components May Be Declared

In a regular class, developers can declare many instance fields:

~~~java
class ProductClass {
    private final String code;
    private int quantity;
    private long cachedTotal;
}
~~~

Records follow a different rule. Components in the header already define the instance fields the record owns. No other instance field may be added, even if that field is `private`, `final`, `transient`, or only used for caching.

The following declaration is invalid:

~~~java
record Product(String code, int quantity) {
    // Invalid: additional instance field.
    // private long cachedTotal;
}
~~~

Nor can you declare a field with the same name as a component to manually rewrite the record-generated field:

~~~java
record User(String name) {
    // Invalid: field name is already implicitly declared from the component.
    // private final String name;
}
~~~

Java declares component fields corresponding to the header automatically. You neither need to nor are allowed to redeclare those fields in the body.

### Why Do Records Restrict Instance Fields?

Records are designed so that instance state can be understood directly from the header:

1. The header lists components.
2. Java declares the corresponding component fields.
3. The canonical constructor initializes those fields.
4. Accessors provide ways to read components.
5. Default `equals()`, `hashCode()`, and `toString()` are based on the components.

If records were allowed hidden instance fields, two objects could have the same components yet differ in extra state not reflected by the record API. That would make value-based equality and public structure unpredictable.

This rule does not forbid records from having behavior. Records can still have many instance methods, static methods, constructors, nested types, and valid static members.

## 3. Instance Initializer Blocks Are Also Forbidden

Regular classes can declare instance initializer blocks. These blocks run whenever an instance is created, before the constructor body:

~~~java
class UserClass {
    private final String name;

    {
        System.out.println("Initializing an instance");
    }

    UserClass(String name) {
        this.name = name;
    }
}
~~~

Records cannot declare instance initializer blocks:

~~~java
record User(String name) {
    // Invalid: instance initializer block.
    // {
    //     System.out.println("Initializing an instance");
    // }
}
~~~

The reason follows the same principle: records have no hidden instance state needing initialization outside components. Logic tied to receiving and setting up components must be placed in the canonical constructor.

### Distinguishing Instance Initializers from Static Initializers

Records are permitted to have static initializer blocks because those blocks initialize state belonging to the class, not each instance:

~~~java
record StatusCode(int value) {
    static final String CATEGORY;

    static {
        CATEGORY = "HTTP";
    }
}
~~~

A `static initializer` runs when the class is initialized according to Java class initialization rules. It does not run once per object and cannot use `this` or read components of an instance that has not been passed in.

| Initializer Block | Allowed in Records? | Scope |
| --- | --- | --- |
| Instance initializer `{ ... }` | No | Tied to each instance. |
| Static initializer `static { ... }` | Yes | Tied to class initialization. |
| Compact canonical constructor | Yes | Validates and normalizes components at instance creation. |
| Full canonical constructor | Yes | Manually assigns component fields under record rules. |

## 4. Place Component Initialization Logic in the Canonical Constructor

If input data needs validation or normalization, use a compact canonical constructor or a full canonical constructor.

A compact canonical constructor is usually more concise because it avoids repeating the parameter list and manually assigning component fields:

~~~java
import java.util.Objects;

record UserName(String value) {
    UserName {
        value = Objects.requireNonNull(value, "value").strip();

        if (value.isEmpty()) {
            throw new IllegalArgumentException("value must not be blank");
        }
    }
}
~~~

In a compact constructor:

- `value` is the parameter corresponding to the `value` component.
- You can validate or reassign the parameter to normalize data.
- When the constructor completes normally, Java automatically assigns the parameter's final value to the component field.
- Do not write `this.value = value` inside a compact constructor.

Usage example:

~~~java
UserName user = new UserName("  Nguyen An  ");
System.out.println(user.value()); // Nguyen An
~~~

Every creation of `UserName` goes through the canonical constructor, so whitespace trimming and blank-string rejection apply consistently.

### Full Canonical Constructor

When direct control over assignments is needed, you can declare a full canonical constructor:

~~~java
import java.util.Objects;

record ProductCode(String value) {
    ProductCode(String value) {
        String normalized = Objects.requireNonNull(value, "value").strip();

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("value is required");
        }

        this.value = normalized;
    }
}
~~~

With the full form, the developer must assign every component field exactly once. Unlike a compact constructor, there is no automatic field assignment step at the end of the body.

Do not move initialization logic into an instance initializer block. Keep component validation and setup in the canonical constructor so all instantiation paths share the same invariants.

## 5. Instance Methods Are Allowed and Can Use Local Variables

Having no extra instance fields does not mean a record cannot declare variables during computation. Instance methods can use local variables, method parameters, and expressions normally.

~~~java
record Rectangle(double width, double height) {
    double area() {
        double result = width * height;
        return result;
    }

    boolean isLargerThan(double minimumArea) {
        double currentArea = area();
        return currentArea > minimumArea;
    }
}
~~~

`result` and `currentArea` are local variables. They exist only during the method invocation and do not become instance state of the record.

You can use helper methods to break down logic:

~~~java
record PersonName(String firstName, String lastName) {
    String fullName() {
        return join(firstName, lastName);
    }

    private static String join(String first, String last) {
        return first + " " + last;
    }
}
~~~

Methods do not add instance fields. They only compute from components or passed-in parameters.

### Derived Values Should Be Computed from Components

If a value can be computed directly from components, consider providing a method:

~~~java
record OrderLine(int quantity, long unitPrice) {
    long totalPrice() {
        return Math.multiplyExact(quantity, unitPrice);
    }
}
~~~

`totalPrice()` does not need a `cachedTotal` field. On each call, it computes the result from current component data. `Math.multiplyExact` detects integer overflow and throws `ArithmeticException` instead of returning a wrapped-around value.

## 6. Static Members Are Still Allowed

A record cannot add instance state, yet it can still declare static members:

```java
record RetryPolicy(int maxAttempts) {
    static final int DEFAULT_MAX_ATTEMPTS = 3;

    static RetryPolicy defaultPolicy() {
        return new RetryPolicy(DEFAULT_MAX_ATTEMPTS);
    }
}
```

`DEFAULT_MAX_ATTEMPTS` is a `static final` field belonging to the class. `defaultPolicy()` is a static factory method creating a new instance.

A record can also declare a static initializer:

```java
record Region(String code) {
    static final java.util.Set<String> SUPPORTED;

    static {
        SUPPORTED = java.util.Set.of("VN", "SG", "JP");
    }
}
```

These static members are not hidden instance fields. They are shared at the class level and do not alter each object's component list.

### Static State Is Not Instance State

Java permits declaring mutable static fields in a record, though that does not mean it is always good design:

```java
record Request(String id) {
    // Valid at the language level, but this is shared state.
    static int createdCount = 0;
}
```

If `createdCount` is updated from multiple threads, synchronization or a suitable construct like `AtomicInteger` is required. A mutable static field creates shared state, execution-order dependencies, and testing difficulties. Use it only when a genuine class-level requirement exists; do not use a static field to simulate a per-instance cache field.

## 7. What Should You Do When Results Need Caching?

Some computations are expensive and may be called repeatedly. In a regular class, you might consider caching in an instance field. Records forbid that approach because extra instance fields cannot be added.

There are several design directions:

### Compute on Demand

If the computation is cheap enough, compute it from components in a method:

```java
record Circle(double radius) {
    double area() {
        return Math.PI * radius * radius;
    }
}
```

This is simple, has no cache state to synchronize, and carries no risk of the cache falling out of sync with components.

### Make Precomputed Data a Component When It Is Part of the Value

If the precomputed value is genuinely part of the data being exchanged or stored, you can declare it as a component:

```java
record ReportSummary(String title, long rowCount, long totalAmount) {}
```

However, weigh the risk of inconsistent duplicate data. If `totalAmount` is always derived from detail rows, it may be more appropriate to compute it from the data source or construct a snapshot via a controlled factory.

### Use an External Cache with an Explicit Policy

If computation is expensive and caching is needed, place the cache in a separate service or component outside the record:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

record DocumentKey(String id, int version) {}

class DocumentPreviewCache {
    private final ConcurrentMap<DocumentKey, String> cache =
        new ConcurrentHashMap<>();

    String getOrCreate(DocumentKey key) {
        return cache.computeIfAbsent(key, this::renderPreview);
    }

    private String renderPreview(DocumentKey key) {
        return "Preview " + key.id() + " v" + key.version();
    }
}
```

In this example, `DocumentKey` remains a value record without a hidden instance cache. `DocumentPreviewCache` is a regular class responsible for cache lifecycle, eviction policies, and concurrent access.

`ConcurrentHashMap` only addresses part of concurrency requirements; the application must still consider capacity limits, invalidation, and entry lifetimes.

### When an Object Truly Needs Independent Mutable State

If an object needs internal caches, mutable counters, lifecycle state, or instance fields that cannot reasonably be described as components, a regular class is usually the better choice.

Do not try to work around record rules with a global static map or a mutable holder component just to store a hidden cache. Choose the data type that matches the object's semantics and lifecycle.

## 8. Distinguish Having No Extra Fields from Deep Immutability

A record only guarantees that component fields cannot be reassigned after initialization. It does not automatically guarantee that objects referenced by components are immutable.

```java
import java.util.ArrayList;
import java.util.List;

record Team(List<String> members) {}

List<String> source = new ArrayList<>(List.of("An"));
Team team = new Team(source);

source.add("Binh");
System.out.println(team.members()); // [An, Binh]
```

The record has no extra instance fields, yet the `members` component references a mutable `ArrayList`. List contents can still change via the external reference or the default accessor.

If you want a structural list snapshot, defensively copy in the constructor:

```java
import java.util.List;
import java.util.Objects;

record TeamSnapshot(List<String> members) {
    TeamSnapshot {
        members = List.copyOf(Objects.requireNonNull(members, "members"));
    }
}
```

`List.copyOf` protects collection structure without deep-copying element objects. If elements are also mutable, design deep copying or use suitable immutable types.

These are two separate issues:

- **Record field restriction:** no additional instance state outside components may be declared.
- **Object graph immutability:** mutable objects referenced by components must be controlled explicitly.

## 9. Summary Table of Allowed and Disallowed Members

| Member in Record Body | Allowed? | Role |
| --- | --- | --- |
| Component fields from header | Yes, implicitly declared by Java | Official instance state of the record. |
| Additional instance fields | No | Hidden instance state cannot be added. |
| Instance initializer blocks | No | Per-instance initialization steps outside constructors cannot be added. |
| Compact canonical constructor | Yes | Validates and normalizes component parameters. |
| Full canonical constructor | Yes | Assigns all component fields manually. |
| Secondary constructor | Yes | Must delegate via `this(...)` to another constructor of the record. |
| Instance method | Yes | Computes and provides behavior based on components. |
| Local variable in method | Yes | Temporary data during method execution. |
| Static method | Yes | Class-level factory or utility. |
| Static field | Yes | Class-level shared data. |
| Static initializer block | Yes | Initializes static members of the class. |
| Nested type | Yes | Declares nested types under Java rules. |

## 10. Common Mistakes

1. **Adding a `private final` field for caching:** the field is still an extra instance field and therefore invalid. Compute from components or place the cache externally.
2. **Using an instance initializer block to normalize data:** records forbid this block. Use a compact canonical constructor.
3. **Thinking records cannot have instance methods:** records can declare many methods and helpers.
4. **Confusing local variables with instance fields:** local variables inside methods are allowed because they do not become persistent object state.
5. **Using a mutable static field to simulate a per-instance cache:** static fields are shared across instances and do not have per-object lifecycles.
6. **Thinking no extra fields means deep immutability:** components can still reference mutable collections or objects.
7. **Assigning `this.component` inside a compact constructor:** normalize the parameter; Java assigns fields automatically after the compact constructor completes normally.
8. **Putting derived data into components without control:** this can create inconsistent duplicate state; only do so when that value genuinely belongs to the data contract.

## 11. Practice Exercises

1. Declare `record Rectangle(double width, double height)`. Write an `area()` method without using a cache field.
2. Try declaring an instance field `private double cachedArea` in a record and explain the compile error.
3. Try adding an instance initializer block to a record. Move the necessary logic into a compact canonical constructor.
4. Declare a `static final` constant and a static initializer block in a record. Explain why they are not per-instance state.
5. Write `record UserName(String value)` to normalize the string in a compact canonical constructor.
6. Build an external cache class using a record as key. Explain why the cache belongs to the service class rather than an instance field of the record.
7. Compare a record holding a `List<String>` directly with a record using `List.copyOf()` in its constructor. Try mutating the source collection and observe the results.
8. Propose when a record should be converted into a regular class because the object needs mutable state or internal caching.

## Key Takeaways

A record's instance state is completely described by the components in its header. Java declares `private final` component fields from the header, so records cannot add other instance fields and cannot declare instance initializer blocks. Validation or normalization logic belongs in the canonical constructor; computational behavior belongs in instance methods; temporary variables belong in method scope; shared data belongs in static members. When derived values are needed, compute them from components; when caching is needed, consider an external service with lifecycle and concurrency policies; when an object needs independently changing instance state, a regular class may be more suitable. Finally, do not confuse record field restrictions with deep immutability: components can still reference mutable objects and require separate protection. These are stable Java record rules since Java 16, continuing to apply in modern Java.

**Official references:**

- [OpenJDK JEP 395 – Records](https://openjdk.org/jeps/395)
- [Java Language Specification – Record Classes, Section 8.10](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.10)
- [Java Language Specification – Class Members, Section 8.2](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.2)
- [Java Language Specification – Instance Initializers, Section 8.6](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.6)
- [Java API – List.copyOf](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection))
