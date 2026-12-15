# Records, Components, and Automatically Generated Members

> Scope: Java 27, chapter “Records and Sealed Hierarchies”. This lesson focuses on `record` syntax, the meaning of record components, the fields/methods/constructors provided by the compiler, and how to customize them in accordance with the contract. Records have been a standard feature since Java 16 (JEP 395) and continue to be supported in Java 27; the examples below do not require enabling preview features.

## 1. What problem do records solve?

In Java, many data types simply need to carry a group of named values: coordinates, time intervals, search results, input requests, or the result of a calculation. With regular classes, developers have to repeat many declarations such as fields, constructors, accessors, `equals`, `hashCode`, and `toString`.

`record` lets you directly describe **the data that constitutes the state** in the header. The compiler generates the necessary members according to a unified contract:

~~~java
public record Point(int x, int y) {}
~~~

Usage:

~~~java
Point first = new Point(3, 5);
Point second = new Point(3, 5);

System.out.println(first.x());        // 3
System.out.println(first.y());        // 5
System.out.println(first.equals(second)); // true
System.out.println(first);            // format like Point[x=3, y=5]
~~~

Two different instances can still be equal based on **the values of their components**. This differs from the default identity-based `equals` behavior of a regular class that does not override this method itself.

A record is suitable when the entire state of the object is publicly described by its components and the object should have value semantics. A record is not a mechanism that automatically makes every object deeply immutable; that aspect will be clarified below.

## 2. Syntax and record components

General syntax of a record:

~~~java
[modifiers] record Name<TypeParameters>(
        ComponentType component1,
        ComponentType component2
) implements SomeInterface {
    // constructors, methods, static members if needed
}
~~~

Example with a practical data model:

~~~java
import java.time.Instant;

public record AuditEvent(
        String eventId,
        Instant occurredAt,
        String actor,
        boolean successful
) {}
~~~

Each declaration inside the parentheses after the record name is a **record component**. A component has:

- **Type**: a primitive such as `int`, `boolean`, or a reference type such as `String`, `Instant`, `List<String>`.
- **Name**: used to determine the corresponding field, accessor name, and parameter name of the canonical constructor.
- **Position**: the declaration order affects the constructor parameter order and the component information exposed via reflection.
- **Annotations**, if any: can be placed on a component and, depending on `@Target`, applied to the field, accessor, constructor parameter, or type use.
- **Varargs** on the last component, if needed; the underlying storage type is still an array.

Examples of a generic record and a record with no components:

~~~java
record Pair<L, R>(L left, R right) {}

record Empty() {}
~~~

A record is allowed to have **0 components**. Only use this form when the business domain genuinely needs a marker value that carries no data.

### 2.1. Components differ from manually declared fields

The declaration `record Point(int x, int y) {}` gives the compiler enough information to generate members analogous to the following table:

| Declaration in the header | Provided member | Usage |
| --- | --- | --- |
| `int x` | Instance field `private final int x` | Read only inside the record |
| `int x` | Accessor `public int x()` | `point.x()` |
| `int y` | Instance field `private final int y` | Read only inside the record |
| `int y` | Accessor `public int y()` | `point.y()` |
| Parameter list `(int x, int y)` | Corresponding canonical constructor | `new Point(3, 5)` |
| All components | `equals`, `hashCode`, `toString` | Comparison, hashing, string representation |

This is an **explanation of members and behavior**, not a suggestion to manually rewrite all the fields inside a record. Component fields are implicitly declared by the compiler; you must not declare duplicates of them in the body.

A record component is neither a user-declared field nor a constructor parameter written in the record body. It is part of the **record descriptor**; from that descriptor, Java derives the related members.

### 2.2. Naming and position rules

Component names must not duplicate one another; certain names that match zero-argument methods of `Object` such as `hashCode`, `toString`, `getClass`, `wait`, `notify` are also invalid.

A varargs component is only permitted in the last position:

~~~java
record Command(String name, String... arguments) {}
~~~

`arguments` has the actual type `String[]`. You can call `new Command("copy", "a.txt", "b.txt")`, but the array is mutable and must be protected if you want the object to be truly immutable.

## 3. Automatically generated canonical constructor

A record always has a **canonical constructor** used to initialize all components. If you do not declare one yourself, the compiler provides a constructor with parameters corresponding **to the exact types and exact order** in the header:

~~~java
public record Point(int x, int y) {}
~~~

In terms of initialization behavior, the implicit constructor is equivalent to:

~~~java
public Point(int x, int y) {
    this.x = x;
    this.y = y;
}
~~~

The second snippet only illustrates the body of the canonical constructor if written explicitly inside `Point`; do not place it as a standalone constructor outside the record.

For a public record, the canonical constructor needs public access; for a top-level record without an access modifier, the generated constructor has package access. If declared explicitly, its access level must be at least as permissive as the record according to JLS rules.

### 3.1. Adding input validation with a compact canonical constructor

When invariants need to be enforced, a **compact constructor** is commonly used:

~~~java
import java.util.Objects;

public record UserProfile(String username, int age) {
    public UserProfile {
        Objects.requireNonNull(username, "username");
        if (username.isBlank()) {
            throw new IllegalArgumentException(
                    "username must not be blank");
        }
        if (age < 0) {
            throw new IllegalArgumentException(
                    "age must not be negative");
        }
    }
}
~~~

In the syntax `public UserProfile { ... }`:

1. Java implicitly provides parameters with the same names and types as the components.
2. You validate or normalize the **parameters** in the body.
3. If the constructor completes normally, the compiler automatically assigns the final value of each parameter to the corresponding field, in component order.

You do not need to write `this.username = username;` in a compact constructor, and you are not allowed to assign directly to a component field inside a compact constructor body.

### 3.2. Normalizing components before assignment

A compact constructor allows reassigning parameter values before storing them:

~~~java
import java.util.Locale;
import java.util.Objects;

public record AccountCode(String value) {
    public AccountCode {
        value = Objects.requireNonNull(value, "value")
                .strip()
                .toUpperCase(Locale.ROOT);
        if (value.isEmpty()) {
            throw new IllegalArgumentException("Empty account code");
        }
    }
}
~~~

With `new AccountCode("  ab-12  ")`, `value()` returns `"AB-12"`. Normalization takes place **before** the data is stored in the field.

The conditions checked must come from the business domain. For example, uppercasing is only appropriate if account codes follow case-insensitive comparison rules; do not apply it to passwords, tokens, or case-sensitive data.

### 3.3. Full canonical constructor

You can also write the full parameter list and field assignments when you need to control the initialization sequence:

~~~java
public record Rectangle(int width, int height) {
    public Rectangle(int width, int height) {
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException(
                    "Dimensions must be positive");
        }
        this.width = width;
        this.height = height;
    }
}
~~~

A full canonical constructor must match the record's descriptor and obey canonical constructor restrictions such as not being generic, having no `throws` clause, and not explicitly invoking another constructor.

There can be only **one** canonical constructor: choose the implicit, compact, or explicit version. Do not declare both a compact constructor and a full constructor with the same signature.

### 3.4. Additional constructors must delegate to the canonical constructor

A record can have overloaded constructors to provide default values:

~~~java
public record RetryPolicy(int maxAttempts, long delayMillis) {
    public RetryPolicy {
        if (maxAttempts < 1 || delayMillis < 0) {
            throw new IllegalArgumentException("Invalid retry policy");
        }
    }

    public RetryPolicy(int maxAttempts) {
        this(maxAttempts, 1_000L);
    }
}
~~~

A non-canonical constructor must invoke another constructor of the same record using `this(...)`, ultimately reaching the canonical constructor. This ensures every initialization path goes through the same contract and validation step.

## 4. Automatically generated accessors

For a component `name` of type `String`, Java generates the accessor `public String name()`; for `active` of type `boolean`, the accessor is `active()`.

~~~java
record Member(String name, boolean active) {}

var member = new Member("Lan", true);
System.out.println(member.name());   // Lan
System.out.println(member.active()); // true
~~~

Records do not automatically generate JavaBeans-style methods such as `getName()` or `isActive()`. If a framework expects JavaBeans conventions, check that framework's support for records or configure the corresponding mapping.

An implicit accessor returns **the value of the component field** without making a defensive copy. For a reference component, it returns the same stored reference. For `String` or `LocalDate`, this is usually fine because those types are immutable. For arrays or mutable collections, further evaluation is needed.

### 4.1. Overriding accessors and equality when data is mutable

Example of a record containing `byte[]`:

~~~java
import java.util.Arrays;
import java.util.Objects;

public record Payload(byte[] bytes) {
    public Payload {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof Payload p
                && Arrays.equals(bytes, p.bytes);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }

    @Override
    public String toString() {
        return "Payload[size=" + bytes.length + "]";
    }
}
~~~

The constructor copies the input; the accessor returns a copy on output. Both steps prevent the caller from mutating state through a shared array. In this example, `equals` and `hashCode` are also explicitly written based on **byte content** to preserve the record's value contract when reconstructing an object from its accessor. `toString` only provides the size without printing all the bytes.

If you omit those two custom comparison methods, a record with an array will use the default `equals`/`hashCode` based on **array identity**: a record reconstructed from `bytes()` will contain a different copied array and will no longer equal the original record. Therefore, defensive copying alone is not enough in this case. Whenever possible, prefer immutable component types that already have suitable value equality so you do not have to rewrite these methods yourself.

### 4.2. Constraints on explicitly written accessors

A manually written accessor must be a `public` instance method with no parameters and a return type matching the component. It must not be a generic method and must not have a `throws` clause.

When writing an accessor explicitly, preserve **the transparency of the record**: the accessor must represent the exact component used to construct the object. Do not silently return a value different from the field, such as clamping thresholds, masking data, or changing the component's meaning. If you need a transformed view, give the method a different name such as `displayName()` or `maskedId()`.

## 5. Component-based generated equals(Object)

If not overridden, the compiler provides `equals(Object)` to compare two instances of **the same record class** by their corresponding components.

~~~java
record ProductKey(String sku, int version) {}

var a = new ProductKey("SKU-01", 2);
var b = new ProductKey("SKU-01", 2);
var c = new ProductKey("SKU-01", 3);

System.out.println(a == b);      // false: two different objects
System.out.println(a.equals(b)); // true: identical components
System.out.println(a.equals(c)); // false
~~~

Conceptual rules:

- For reference components, the corresponding `equals` comparison semantics are used (with null handling).
- For primitives, the comparison semantics of the corresponding wrapper are applied, including for `float` and `double`.
- Comparison uses the **component field** values directly, without calling custom accessors to obtain the values to compare.

### 5.1. Two notable floating-point cases

For `double` and `float`, the generated semantics behave like `Double.compare`/`Float.compare` rather than the `==` operator:

~~~java
record Reading(double value) {}

System.out.println(
        new Reading(Double.NaN).equals(new Reading(Double.NaN))
); // true

System.out.println(
        new Reading(+0.0).equals(new Reading(-0.0))
); // false
~~~

NaN is considered equal to NaN under the `Double.compare` contract; `+0.0` and `-0.0` have distinct representations and therefore are not equal under the default record `equals`. This keeps the `equals`/`hashCode` contract consistent, even though the comparison differs from `doubleValue1 == doubleValue2`.

### 5.2. Arrays are compared by identity

~~~java
record Blob(byte[] data) {}

var one = new Blob(new byte[] {1, 2});
var two = new Blob(new byte[] {1, 2});

System.out.println(one.equals(two)); // false
~~~

Each array is a different object; `byte[]` does not override `Object.equals` to compare contents. Similarly, `hashCode` is based on the array's hash rather than automatically calling `Arrays.hashCode`. If using a record as a key, prefer components that have a value-based `equals`/`hashCode` contract and immutable state.

## 6. Component-based generated hashCode()

The compiler provides `hashCode()` based on the components such that two equal records must have the same hash code. For example:

~~~java
record Coordinate(int x, int y) {}

var p1 = new Coordinate(8, 13);
var p2 = new Coordinate(8, 13);

System.out.println(p1.equals(p2));           // true
System.out.println(p1.hashCode() == p2.hashCode()); // true
~~~

The JLS does not guarantee a **specific hash value** or a fixed hash-combining algorithm for you to persist to a database or transmit over a protocol. Therefore:

- Do not hard-code an expected hash value in tests.
- Do not use `hashCode()` as a long-term identifier or checksum.
- Do not rely on hash codes remaining identical across runs or different JDK versions unless documented as guaranteed.
- Do not mutate mutable objects used in components of a record that is currently serving as a key in a `HashMap`/`HashSet`.

If you override `equals`, you must override `hashCode` according to the same notion of equality; otherwise, keys may behave incorrectly in hash-based data structures.

## 7. Structure-based generated toString()

The default `toString()` includes the record name, component names, and string representations of their values:

~~~java
record Coordinate(int x, int y) {}

System.out.println(new Coordinate(8, 13));
// Typical format: Coordinate[x=8, y=13]
~~~

This representation is convenient for reading logs, debugging, and exploratory tests. **Do not treat the `toString` string format as a serialization protocol**: the specification allows formatting details to change, so do not parse this string to reconstruct data. Use a JSON mapper, binary format, or encoding API with a proper contract when communicating between systems.

If a record carries passwords, access tokens, card numbers, or private data, the default `toString()` may expose component values in logs. In that case, consider using a class with a more suitable data model, or override `toString` yourself to mask or omit sensitive data. The `equals` contract and component structure must still remain consistent.

## 8. Which additional members can be written in a record?

A record is a kind of class with its own rules. Besides the required component-derived members, you can declare:

- Additional instance methods representing computations that **do not mutate** the record.
- `static` methods such as factories, parsers, or validators.
- `static` fields and `static` initializers when genuinely needed.
- Nested types and implementations of appropriate interfaces.
- Canonical constructors / overloaded constructors according to the rules described.
- Custom implementations of `equals`, `hashCode`, `toString`, and accessors when needed, while preserving the record contract.

Example:

~~~java
public record Money(long cents) {
    public Money {
        if (cents < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
    }

    public Money plus(Money other) {
        return new Money(Math.addExact(
                cents, java.util.Objects.requireNonNull(other).cents()
        ));
    }

    public static Money zero() {
        return new Money(0);
    }
}
~~~

`plus` creates a new record without modifying the original instance. `Math.addExact` prevents integer addition from silently overflowing; that matters when money is stored in its smallest unit.

### 8.1. Restrictions to keep in mind

A record:

- Is implicitly `final`; it cannot be subclassed.
- Directly extends `java.lang.Record` and cannot have an `extends` clause to choose another superclass.
- Can `implements` one or more interfaces.
- Cannot declare additional (non-static) instance fields, instance initializers, or `abstract`/`native` methods in its body.
- Cannot be declared `abstract`, `sealed`, or `non-sealed`.
- Has no default setters, and `final` component fields cannot be reassigned after initialization.

Comparison table:

| Purpose | Record | Regular class |
| --- | --- | --- |
| Structured data model with value contract | Very suitable | Possible, but requires writing many members |
| Need many hidden instance fields outside the data contract | Not suitable | Suitable |
| Need class inheritance or frequent state mutation | Not suitable | Suitable |
| Implement interfaces | Yes | Yes |
| Participate in a sealed hierarchy as a leaf branch | Yes, because records are implicitly final | Yes, according to `permits` rules |
| Need to hold mutable state in components | Requires careful consideration | Also requires ownership control |

## 9. Records do not imply deep immutability

Component fields are always `private final`, but if a component's type is an array, a mutable collection, or an object with setters, the underlying data can still change:

~~~java
import java.util.List;

record BadCart(List<String> items) {}

var items = new java.util.ArrayList<String>();
items.add("book");
var cart = new BadCart(items);

items.add("pen");
System.out.println(cart.items()); // [book, pen]
~~~

The solution for a collection containing immutable elements is to copy the structure in the constructor:

~~~java
import java.util.List;
import java.util.Objects;

public record Cart(List<String> items) {
    public Cart {
        items = List.copyOf(
                Objects.requireNonNull(items, "items")
        );
    }
}
~~~

`List.copyOf` creates a snapshot that does not allow structural modification of the list. With `List<String>`, `String` elements are immutable, so the object is sufficiently stable in this case. With `List<MutableItem>`, `List.copyOf` only performs a shallow copy; individual elements must be handled as well.

**Important:** overriding an accessor to return a copy does not change the default `equals`/`hashCode` semantics: they are still based on the original component fields. Design explicitly whether the record has identity-based semantics, content-based semantics, or a more suitable component type.

## 10. The record transparency contract

According to the `java.lang.Record` documentation, a record is a transparent carrier of its observable components. An important invariant is:

~~~java
R copy = new R(original.c1(), original.c2(), /* ... */);
boolean same = original.equals(copy); // must be true
~~~

This is a general formulation; `R`, `c1`, and `c2` are placeholder names, not a standalone compilable Java snippet.

Example of a **flawed design**:

~~~java
record Score(int value) {
    public int value() {
        return Math.min(value, 100);
    }
}

var original = new Score(130);
var copied = new Score(original.value());
System.out.println(original.equals(copied)); // false
~~~

The `value()` accessor silently clamps 130 to 100, breaking the expectation of reconstructing a record from its components. A better approach is to normalize in the constructor if the domain allows it:

~~~java
record Score(int value) {
    Score {
        value = Math.min(Math.max(value, 0), 100);
    }
}
~~~

Or keep the component as-is and provide a `displayValue()` method if you want to display a different value in the UI.

A record is appropriate when the header is genuinely the **public data description** of the type. If you need to hide most of the state, maintain invariants depending on other internal state, or provide identity separate from components, a regular class may be a clearer model.

## 11. Generic, nested, and local records

Records support type parameters:

~~~java
public record ApiResponse<T>(
        int statusCode,
        T body
) {}
~~~

Usage:

~~~java
ApiResponse<String> response = new ApiResponse<>(200, "OK");
System.out.println(response.body()); // OK
~~~

Records can also be member types or local types. Member records and local records are implicitly `static` semantically; they do not hold a reference to an enclosing instance like ordinary inner classes.

~~~java
public final class Geometry {
    public record Point(int x, int y) {}

    public static int distanceSquared(Point a, Point b) {
        int dx = Math.subtractExact(a.x(), b.x());
        int dy = Math.subtractExact(a.y(), b.y());
        return Math.addExact(
                Math.multiplyExact(dx, dx),
                Math.multiplyExact(dy, dy)
        );
    }
}
~~~

In this example, `Point` is a member record. If coordinate magnitudes could exceed `int` limits when squared, the result design needs to be widened; the `Math.*Exact` operations actively report overflow errors instead of returning wrong values.

## 12. Records in sealed hierarchies

A record can implement a sealed interface and become a leaf branch of the hierarchy because it is itself implicitly `final`:

~~~java
sealed interface PaymentResult
        permits Success, Failure {}

record Success(String receiptId) implements PaymentResult {}

record Failure(String reason) implements PaymentResult {}
~~~

In this model:

- `PaymentResult` defines the set of permitted branches.
- `Success` and `Failure` describe the specific data for each case.
- `Success` and `Failure` get the generated record members as usual.
- When adding a new case, review the branches using polymorphism or pattern matching.

A record cannot be declared `sealed` because a record is implicitly final. A sealed hierarchy can contain different kinds of branches, and records are a natural choice for data-carrying cases.

## 13. Annotations on record components

You can attach annotations to components. The applicability target (`@Target`) determines whether an annotation can exist on the component and whether it propagates to the generated field, accessor, or canonical constructor parameter.

Example defining an annotation targeting record components:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.RECORD_COMPONENT)
@interface Label {
    String value();
}

record Profile(@Label("display-name") String name) {}
~~~

The annotation here can be read via `Class.getRecordComponents()` and `RecordComponent.getAnnotation(...)`. It does not automatically become an annotation on the field or accessor merely because they describe the same component: that depends on the target. If the accessor is declared **explicitly**, annotations on the component are also not automatically propagated to the explicit accessor.

This matters when using validation, serialization, or API documentation frameworks: do not assume every framework scans the same annotation location. Check your current framework version and the annotation locations it supports.

## 14. Using reflection to inspect record structure

Java provides a reflection API for records:

- `Class.isRecord()`: determines whether a class is a record.
- `Class.getRecordComponents()`: retrieves the components in declaration order.
- `RecordComponent.getName()`, `getType()`, `getGenericType()`: retrieves metadata about names and types.
- `RecordComponent.getAccessor()`: retrieves the `Method` object corresponding to the accessor.
- `RecordComponent.getAnnotation(...)`: looks up an annotation on the component.

Example reading metadata:

~~~java
import java.lang.reflect.RecordComponent;

public class RecordInspector {
    record Task(String title, int priority) {}

    public static void main(String[] args) {
        Class<?> type = Task.class;
        System.out.println(type.isRecord()); // true

        for (RecordComponent component : type.getRecordComponents()) {
            System.out.printf("%s: %s%n",
                    component.getName(),
                    component.getType().getSimpleName());
        }
        // title: String
        // priority: int
    }
}
~~~

`getRecordComponents()` returns `null` if the class is not a record, so check `isRecord()` first in general-purpose code. Being able to inspect structure via reflection does not mean you should bypass encapsulation to mutate final fields; using the public accessors and constructor according to the contract is the proper approach.

## 15. Records, serialization, and API evolution

A record is a data structure with a **public descriptor**. When you add, rename, or change the type of a component, you are changing the canonical constructor, accessors, and `equals`/`hashCode`/`toString` semantics.

Therefore, a seemingly small change like:

~~~java
record OrderSummary(String id, long totalCents) {}
// Later adding a component:
// record OrderSummary(String id, long totalCents, String currency) {}
~~~

can cause old callers using the two-parameter constructor to fail compilation. If source compatibility needs to be preserved, you can write an overloaded constructor that delegates to the new canonical constructor:

~~~java
record OrderSummary(String id, long totalCents, String currency) {
    OrderSummary {
        java.util.Objects.requireNonNull(id);
        java.util.Objects.requireNonNull(currency);
    }

    OrderSummary(String id, long totalCents) {
        this(id, totalCents, "VND");
    }
}
~~~

Even with an overload, the value contract and serialized structure still need to be reviewed when changing components.

A record only participates in Java Object Serialization when it implements `Serializable`. When using this mechanism, Java treats records differently from ordinary classes and invokes the canonical constructor upon deserialization. For new applications, choose an interchange format with a proper contract, schema, and versioning strategy; do not use `toString()` details as a storage format.

## 16. Common pitfalls

| Misconception | Consequence | Resolution |
| --- | --- | --- |
| Records automatically generate `getX()` getters | Calling the wrong accessor name | Use `x()` or configure a mapper if a framework requires it |
| Records are automatically deeply immutable | Array/collection components can be mutated | Use defensive copying and control mutable elements |
| `final` on a component means object contents are immutable | The reference cannot change, but nested objects are mutable | Choose immutable types or copy appropriately |
| Records can declare arbitrary instance fields | Compilation error | Put the record's state in components; use a class if hidden state is needed |
| Compact constructor assigns `this.x = x` manually | Compilation error | Only validate/normalize parameters; the compiler assigns fields |
| Record accessors are for transforming display data | Violates transparency/reconstruction | Keep accessors reflecting components; create a separate method |
| Record `equals` uses `Arrays.equals` for arrays | Two arrays with equal contents are still unequal | Choose component types with value equality or override per the contract |
| `toString` has a fixed format for parsing | Depends on unguaranteed implementation details | Use a serialization/API format with a well-defined schema |
| Renaming/reordering components without checking callers | Breaks constructors, accessors, equality | Review the record descriptor as public API |
| Using `hashCode` as a stable ID | Hash is not guaranteed to be fixed | Use a business ID or a separately defined digest |

## 17. Checklist for designing and reviewing records

- [ ] The record is genuinely a carrier whose components fully describe its observable state.
- [ ] Component names, types, and order accurately reflect the API contract.
- [ ] `record` is chosen because value semantics and transparency are needed, not merely to reduce lines of code.
- [ ] The generated canonical constructor and when to write a compact constructor are clearly understood.
- [ ] Null checks, value ranges, and relationships between components are validated in the constructor.
- [ ] Every additional constructor delegates to the canonical constructor.
- [ ] Accessors are called by exact component name and do not distort the data.
- [ ] Mutable components are protected; nested collections are evaluated for shallow/deep copying.
- [ ] `equals`/`hashCode` accurately reflect value semantics, especially with arrays and `float`/`double`.
- [ ] `toString` format is not used as a protocol or to log sensitive information.
- [ ] If annotations are used, `@Target` and how the framework reads components have been verified.
- [ ] If reflection is used, records are distinguished from non-records before calling `getRecordComponents()`.
- [ ] Component changes are reviewed like API/serialization schema changes.
- [ ] Record suitability has been checked when combining with a sealed interface or sealed hierarchy.

## 18. Official references

- [JLS 27 — Record Classes, §8.10](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.10) — record definition, components, fields, accessors, constructors, and restrictions.
- [JLS 27 — Record Components, §8.10.1](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.10.1) — syntax, types, names, varargs, and annotations.
- [JLS 27 — Record Members, §8.10.3](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.10.3) — fields, accessors, `equals`, `hashCode`, `toString`.
- [JLS 27 — Record Constructor Declarations, §8.10.4](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.10.4) — canonical constructors and compact constructors.
- [Java SE 27 API — java.lang.Record](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Record.html) — value contract, required members, and transparency.
- [Java SE 27 API — java.lang.reflect.RecordComponent](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/RecordComponent.html) — reflection for components, types, accessors, and annotations.
- [Java SE 27 API — Class](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Class.html) — `isRecord()` and `getRecordComponents()`.
- [JEP 395 — Records](https://openjdk.org/jeps/395) — design rationale and the milestone when records became a standard feature in Java 16.

Records allow Java to model data concisely while preserving a meaningful value contract. The greatest benefit comes from choosing the right components, controlling the immutability of referenced data, and letting the compiler provide members consistent with the record descriptor.
