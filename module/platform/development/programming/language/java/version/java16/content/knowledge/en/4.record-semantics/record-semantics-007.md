# Why Records Remain Objects with Identity and Are Not Automatically Value-Based Classes

**Module:** `JAVA_VERSION_JAVA16`  
**Chapter:** Record Semantics  
**Applies to:** Java 16 and later, including modern Java.

Records were introduced to represent data by value: named components define an object's state, while the compiler supplies default `equals` and `hashCode` based on components. Therefore, two distinct record instances of the same class with the same component values can be equal under `equals`.

However, **a record is still a Java class with object identity**. Each instance retains its own object identity; `==` still checks whether two references point to the same instance. Nor does a record automatically become a *value-based class* in the sense of the Java API/JEP 390. Understanding this distinction prevents confusion when using records with synchronization, collections, caches, and identity-dependent APIs.

## 1. Records Carry Value Semantics Yet Retain Object Identity

Consider two records with the same components:

```java
record Point(int x, int y) {}

Point first = new Point(3, 5);
Point second = new Point(3, 5);
Point alias = first;

System.out.println(first.equals(second)); // true
System.out.println(first == second);      // false

System.out.println(first.equals(alias));  // true
System.out.println(first == alias);       // true
```

`first` and `second` are two distinct instances, yet they are equal by value because they share the `Point` record class and have equal corresponding components. `alias` is another reference pointing to `first`'s instance, so both `equals` and `==` return `true`.

These two questions must be kept separate:

- **Value equality:** do two objects have the same value according to the `equals` contract?
- **Object identity:** do two references point to the exact same object?

Diagram:

```text
first  ─────┐
            ├────> Point instance A (x=3, y=5)
alias  ─────┘

second ──────────> Point instance B (x=3, y=5)

A.equals(B) = true
A == B       = false
```

Records provide convenient value-based comparison; that does not turn two separate instances into a single unique instance.

## 2. Why Are Records Still Objects with Identity?

A record is a special form of class:

- A record class is implicitly `final` and cannot be subclassed.
- A record class extends `java.lang.Record`.
- Fields corresponding to record components are `final`.
- A record instance is still a reference object in Java, assignable to reference variables, passable to methods, and comparable with `==`.
- Record instances still participate in object identity mechanisms such as `System.identityHashCode` and monitors used by `synchronized`.

Example:

```java
record CustomerKey(String customerId) {}

CustomerKey key1 = new CustomerKey("C-100");
CustomerKey key2 = new CustomerKey("C-100");

System.out.println(key1 == key2);       // false
System.out.println(key1.equals(key2));  // true
System.out.println(System.identityHashCode(key1));
System.out.println(System.identityHashCode(key2));
```

`System.identityHashCode` returns the object's identity hash code without invoking the `hashCode()` implementation provided by the record. Two distinct instances can still share the same identity hash because collisions are permitted. Hence, it is neither a unique ID nor a substitute for `==` identity checks.

Do not interpret identity as a physical memory address. The JVM can relocate or optimize object storage while preserving observable behavior per the Java specification. Applications should rely only on the identity operations Java provides, not infer addresses from hash codes or `==` results.

## 3. What Is the Value-Based Class Concept?

The Java API uses the term *value-based class* for classes whose instances are designed to be treated as values interchangeable whenever equal. API documentation for classes in this category advises against relying on instance identity.

Common characteristics include:

- Instances equal under `equals` can be used interchangeably in the application.
- Reference comparison `==` should not be used to check business equality.
- Instances should not be used as synchronization lock monitors (`synchronized`).
- Identity hashes or other identity-sensitive operations should not be relied upon.
- The API may not guarantee that creating an equal value always allocates a new, unique instance.

Familiar examples of classes described in Java documentation with value-based semantics include primitive wrapper classes such as `Integer`, `Long`, `Double`, `Optional`, and many classes in `java.time`. Read each API's documentation for the exact guidance that applies.

```java
Integer a = Integer.valueOf(1000);
Integer b = Integer.valueOf(1000);

System.out.println(a.equals(b)); // true

// Do not use == to check whether two Integer values are equal.
System.out.println(a == b); // Not a value equality check.
```

With value-based classes, applications should rely on the API's value contract, not on whether two creations yield the same reference.

## 4. How Do Records Differ from Value-Based Classes?

Records also encourage comparing data with `equals`, yet a record class is **not automatically a value-based class**. Record semantics preserves object identity under the Java object model.

| Characteristic | Default Record | Value-Based Class |
| --- | --- | --- |
| Design goal | Carrier for data with named components and default value semantics. | Value representation; equal instances are interchangeable. |
| `equals` | Typically compiler-generated from record class and components. | According to the value contract defined by the class. |
| `==` | Checks same instance like regular Java objects. | Should not be used to check value; identity-sensitive behavior is discouraged. |
| Object identity | Present and observable through identity APIs. | Should not be relied upon; API may restrict or warn on identity-sensitive operations. |
| Use as `synchronized` monitor | Permitted by the language, though a dedicated lock is usually better. | Should not synchronize on value-based instances. |
| `IdentityHashMap` | Can be used when an algorithm genuinely needs to distinguish record instances. | Should not be used as value storage under the value-based contract. |

Core point: *value semantics* describes how a type defines equality; *value-based class* is an API concept carrying additional advisories against relying on identity. The two concepts are related but not synonymous.

## 5. Do Not Confuse Records with Value Objects in Application Design

In object-oriented design, *value object* commonly refers to an object modeling a domain value. Records are well suited to implementing many value objects because:

- Components are named and fixed after initialization.
- Default `equals` and `hashCode` are derived from components.
- Boilerplate for common data methods is eliminated.

However, calling something a *value object* in application architecture does not change Java's identity model. A record used as a value object is still an object with identity. If an algorithm needs value comparison, use `equals`; if it needs to recognize the same instance, use `==` or the appropriate identity API.

Example of a value object modeling a date range:

```java
import java.time.LocalDate;

record DateRange(LocalDate start, LocalDate end) {
    DateRange {
        if (start == null || end == null) {
            throw new IllegalArgumentException("Dates are required");
        }
        if (end.isBefore(start)) {
            throw new IllegalArgumentException("End must not precede start");
        }
    }
}

DateRange first = new DateRange(
    LocalDate.of(2026, 1, 1),
    LocalDate.of(2026, 1, 31)
);
DateRange second = new DateRange(
    LocalDate.of(2026, 1, 1),
    LocalDate.of(2026, 1, 31)
);

System.out.println(first.equals(second)); // true
System.out.println(first == second);      // false
```

The two date ranges are equal according to business data, yet are two separate instances. This is normal record usage and does not require eliminating Java identity.

## 6. Identity Still Affects Synchronization

Every object instance has its own monitor. `synchronized` locks the monitor of the exact instance passed in, not according to the result of `equals`.

```java
record LockKey(String name) {}

LockKey first = new LockKey("cache");
LockKey second = new LockKey("cache");

System.out.println(first.equals(second)); // true
System.out.println(first == second);      // false

// The two blocks use two different monitors:
synchronized (first) {
    // Holding the monitor of the first instance.
}

synchronized (second) {
    // Holding the monitor of the second instance.
}
```

If two threads independently create two records with the same components and synchronize on their respective instances, they do not lock a shared monitor. Therefore, do not use data-reconstructed record values as shared locks.

At the language level, records are not forbidden as monitors. However, a cleaner design uses a lock object with explicit lifecycle and ownership:

```java
final class CacheCoordinator {
    private final Object lock = new Object();

    void update() {
        synchronized (lock) {
            // Perform operations requiring synchronization.
        }
    }
}
```

A private lock avoids external code accidentally synchronizing on a record shared as data.

## 7. Use Collections with the Right Semantics

Standard collections use equality according to the element/key contract. With records, `HashSet` and `HashMap` thus merge distinct instances if they are equal under `equals`.

```java
import java.util.HashSet;
import java.util.Set;

record ProductKey(String sku, int revision) {}

ProductKey first = new ProductKey("SKU-7", 1);
ProductKey second = new ProductKey("SKU-7", 1);

Set<ProductKey> keys = new HashSet<>();
keys.add(first);
keys.add(second);

System.out.println(keys.size()); // 1
```

If an algorithm must distinguish individual instances even when components match, Java provides `IdentityHashMap`:

```java
import java.util.IdentityHashMap;
import java.util.Map;

record ProductKey(String sku, int revision) {}

ProductKey first = new ProductKey("SKU-7", 1);
ProductKey second = new ProductKey("SKU-7", 1);

Map<ProductKey, String> values = new IdentityHashMap<>();
values.put(first, "first instance");
values.put(second, "second instance");

System.out.println(first.equals(second)); // true
System.out.println(values.size());        // 2
```

`IdentityHashMap` compares keys using `==` and uses identity hashing. It is a specialized choice for algorithms that need reference tracking, such as detecting visited objects while traversing cyclic graphs or attaching metadata per instance. Do not use it in place of `HashMap` in ordinary business logic just because records have identity.

## 8. Mutable Components Do Not Remove Record Identity

A record's component fields are `final`, but this immutability only fixes the reference. If a component points to a mutable object, the internal state of that object can still change:

```java
import java.util.ArrayList;
import java.util.List;

record SearchCriteria(List<String> tags) {}

List<String> tags = new ArrayList<>(List.of("java"));
SearchCriteria criteria = new SearchCriteria(tags);

tags.add("records");
System.out.println(criteria.tags()); // [java, records]
```

Mutating the list does not create a new record instance, nor does it strip the record of its identity. It can change `equals`/`hashCode` results because the default methods depend on current components.

If a record needs to represent a stable value, copy the data in the canonical constructor, for example using `List.copyOf` when elements are also immutable:

```java
import java.util.List;

record SearchCriteria(List<String> tags) {
    SearchCriteria {
        tags = List.copyOf(tags);
    }
}
```

`List.copyOf` protects the list structure from modification through external references, but does not deep-copy mutable elements. Immutability design must consider the entire component graph.

## 9. Can You Turn a Record into an Identity-Less Type by Overriding `equals`?

No. Overriding `equals` does not remove object identity from Java's model. A record remains a class instance, and `==` still checks references.

Furthermore, the `java.lang.Record` API recommends preserving the copy invariant: if a new record is created by passing the results of the old record's accessors to the canonical constructor, the new record must equal the original record under `equals`. An `equals` that only compares `this == other` fails this invariant for two distinct instances.

If identity semantics is the essence of the entity, consider a regular class with its own ID and lifecycle. If only one algorithm needs to distinguish instances, keep the record with default value equality and use `==`/`IdentityHashMap` right where needed.

## 10. Misconceptions to Avoid

| Statement | True or False? | Explanation |
| --- | --- | --- |
| Records have value-based `equals`, so they have no identity. | **False** | Records are still Java objects with identity. |
| Two records of the same class with equal components can have `equals == true` yet `== false`. | **True** | Value equality and identity are two different checks. |
| Every record is a value-based class in the Java API sense. | **False** | Records are not automatically classified as value-based classes. |
| Value-based classes encourage using `==` to compare values. | **False** | Use the `equals` contract; avoid relying on identity. |
| Two records equal under `equals` share the same monitor. | **False** | Monitors belong to individual instances. |
| `System.identityHashCode` is always different for two distinct instances. | **False** | Identity hashes can collide. |
| `IdentityHashMap` can be used to track individual record instances separately. | **True** | This collection uses identity instead of value equality. |

## 11. Design Selection Checklist

Before using a record in an API or data structure, ask yourself:

1. Does the data need to be compared by value or do individual instances need to be distinguished?
2. Are you confusing architectural value objects with the Java API's value-based class concept?
3. Are you using `==`, `identityHashCode`, or `synchronized` on a record without genuinely needing identity?
4. Does the collection use `equals`/`hashCode` or identity?
5. Are components mutable in a way that could change equality after creation?
6. If entity identity is needed, would a regular class with its own ID express it more clearly?

**Key Takeaway:** Records provide default value semantics via `equals` and `hashCode`, while remaining objects with identity in Java. Do not assume records are value-based classes. Use `equals` for data equality; use identity-sensitive APIs only when the algorithm genuinely needs to distinguish instances.

## Official Documentation

- [Java SE 26 API — `java.lang.Record`, record contract and copy invariant](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Record.html).
- [Java SE 26 API — `java.lang` package, value-based classes](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/package-summary.html).
- [Java SE 26 API — `java.util.IdentityHashMap`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/IdentityHashMap.html).
- [JEP 390 — Warnings for Value-Based Classes](https://openjdk.org/jeps/390).
- [JEP 395 — Records, permanent feature in Java 16](https://openjdk.org/jeps/395).
- [Java Language Specification, Section 8.10 — Record Classes](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10).
