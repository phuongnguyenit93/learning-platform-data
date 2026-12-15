# Distinguishing Value Equality from Record Instance Identity

**Module:** `JAVA_VERSION_JAVA16`  
**Chapter:** Record Semantics  
**Applies to:** Java 16 and later, including modern Java.

Records are designed to represent data via named components and automatically generate `equals(Object)`, `hashCode()`, and `toString()`. Under the default `equals`, two records of the same class with equal components are considered equal by **value**. However, a record is still a Java object: each instance still has its own **identity**, and the `==` operator still checks whether two references point to the exact same object.

Distinguishing these two concepts helps choose the right comparison method, avoid bugs when using records in collections, and understand APIs that intentionally operate on identity such as `IdentityHashMap` or `System.identityHashCode`.

## 1. What Are Value Equality and Object Identity?

The two concepts answer two different questions:

- **Value equality:** do two objects represent the same data according to the `equals` rule?
- **Object identity:** do two reference variables point to the exact same specific instance?

Example:

```java
record Point(int x, int y) {}

Point first = new Point(3, 5);
Point second = new Point(3, 5);
Point alias = first;

System.out.println(first == second);      // false
System.out.println(first.equals(second)); // true

System.out.println(first == alias);       // true
System.out.println(first.equals(alias));  // true
```

`first` and `second` are two independently created instances. They are not identical because the two references differ, yet they are equal by value because they share the record class `Point` and equal `x`, `y` components. `alias` is simply another reference pointing to `first`'s instance, so both identity and value equality are true.

This can be visualized as follows:

```text
first  ─────┐
            ├────> Point instance A (x=3, y=5)
alias  ─────┘

second ──────────> Point instance B (x=3, y=5)

A == B          : false
A.equals(B)     : true
```

Two objects having the same content does not mean they are the same object.

## 2. `==` and `equals` Have Different Roles

For reference types:

- `a == b` checks whether two references point to the exact same object.
- `a.equals(b)` calls the `equals` method of the left-hand object to check equality under that class's contract.

For a record that does not override `equals`, the compiler provides an implementation comparing the record class and components. Hence records default to value-based comparison:

```java
record UserId(String value) {}

UserId idFromRequest = new UserId("u-100");
UserId idFromDatabase = new UserId("u-100");

if (idFromRequest.equals(idFromDatabase)) {
    System.out.println("Same user ID");
}

if (idFromRequest == idFromDatabase) {
    System.out.println("Same instance");
} else {
    System.out.println("Two separate instances");
}
```

In business applications, two IDs created from different sources usually need to be compared by value. Using `==` in that scenario produces the wrong result for checking identifiers.

Do not use `==` instead of `equals` just because a record has `final` components or is used as a value object. `final` prevents reassigning field values after initialization; it does not merge two instances into the same identity.

## 3. Two Records with Equal Values but Different Classes Are Still Not Equal

A record's default `equals` requires the right-hand object to belong to the exact same record class at runtime. Identical components are not enough to make two distinct record types equal:

```java
record CustomerId(String value) {}
record OrderId(String value) {}

CustomerId customer = new CustomerId("42");
OrderId order = new OrderId("42");

System.out.println(customer.value().equals(order.value())); // true
System.out.println(customer.equals(order));                  // false
```

This is helpful in domain design: a customer ID and an order ID might both be represented as strings yet carry different meanings. Records preserve type boundaries; value comparison will not accidentally conflate two domain concepts.

A record can also implement an interface. Two instances of two different records implementing the same interface are still not automatically equal under the default `equals`. The variable's declared type does not change the object's runtime class.

## 4. Records Still Have Identity Like Any Java Object

A record is a special kind of class, not a primitive type. Therefore identity checks still make sense:

```java
record Coordinate(int x, int y) {}

Coordinate a = new Coordinate(1, 2);
Coordinate b = new Coordinate(1, 2);

System.out.println(a == b); // false
System.out.println(a.equals(b)); // true

System.out.println(System.identityHashCode(a));
System.out.println(System.identityHashCode(b));
```

`System.identityHashCode` returns an object's identity hash code, independent of any `hashCode()` implementation overridden by the class. Two different instances can receive the same identity hash code because collisions can still occur. Thus, an identity hash code is not a unique ID and does not replace `==`.

If two variables point to the same instance, calling `System.identityHashCode` on that object within the same run returns the same value. There is no guarantee that two distinct instances always have distinct values.

### Identity Is Not a Memory Address

Do not interpret identity as a physical memory address that can be read or persisted. The JVM may manage, move, or optimize object storage. Java provides identity operations at the language and API level; applications should not infer memory addresses from `==` or `identityHashCode`.

## 5. Which Collections Compare by Value and Which by Identity?

Standard collections such as `HashMap` and `HashSet` use the `equals`/`hashCode` contract. Consequently, two distinct record instances that are value-equal are treated as the same key or element.

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

record ProductKey(String sku, int revision) {}

ProductKey first = new ProductKey("SKU-7", 1);
ProductKey second = new ProductKey("SKU-7", 1);

Set<ProductKey> set = new HashSet<>();
set.add(first);
set.add(second);
System.out.println(set.size()); // 1

Map<ProductKey, String> map = new HashMap<>();
map.put(first, "Product A");
map.put(second, "Updated label");
System.out.println(map.size()); // 1
System.out.println(map.get(first)); // Updated label
```

The two `ProductKey` keys are value-equal. The second `put` updates the mapped value for the equivalent key, so `HashMap` still has one entry.

`IdentityHashMap` is an intentional exception: it compares keys by identity (`==`), not using `equals` to decide whether two keys match.

```java
import java.util.IdentityHashMap;
import java.util.Map;

record ProductKey(String sku, int revision) {}

ProductKey first = new ProductKey("SKU-7", 1);
ProductKey second = new ProductKey("SKU-7", 1);

Map<ProductKey, String> byIdentity = new IdentityHashMap<>();
byIdentity.put(first, "First instance");
byIdentity.put(second, "Second instance");

System.out.println(first.equals(second)); // true
System.out.println(first == second);      // false
System.out.println(byIdentity.size());    // 2
System.out.println(byIdentity.get(first));  // First instance
System.out.println(byIdentity.get(second)); // Second instance
```

This is an intentional API difference:

| Collection | How duplicate keys/elements are determined | Two distinct record instances where `equals` is `true` |
| --- | --- | --- |
| `HashMap`, `HashSet` | `hashCode()` combined with `equals()` | Treated as the same key/element. |
| `LinkedHashMap`, `LinkedHashSet` | Same equality contract as corresponding hash collections | Treated as the same key/element. |
| `TreeMap`, `TreeSet` | Order defined by `Comparator` or `Comparable` | Treated as the same key/element if comparison returns `0`. |
| `IdentityHashMap` | Reference comparison using `==` | Treated as two different keys. |

With ordered collections like `TreeMap`/`TreeSet`, the duplicate criterion is a comparison result of `0`; this criterion should be consistent with `equals` if the collection is to fully uphold the `Set`/`Map` contract.

## 6. When Should You Care About Identity?

In most data models, records are used to express values. Comparing with `equals` is the natural choice when checking whether two data items have the same contents.

Identity is useful when a problem genuinely needs to distinguish individual instances, for example:

- Tracking individual nodes/objects in a graph that may contain multiple nodes with the same data.
- Recording exactly which instances have been visited when traversing cyclic object structures.
- Maintaining metadata attached to the lifecycle of a specific object.
- Using `IdentityHashMap` in frameworks, object graph mappers, or copying/serialization mechanisms that need reference tracking.

Example: two nodes with the same label are still two separate nodes in a graph:

```java
record NodeLabel(String value) {}

NodeLabel leftNode = new NodeLabel("shared");
NodeLabel rightNode = new NodeLabel("shared");

System.out.println(leftNode.equals(rightNode)); // true
System.out.println(leftNode == rightNode);      // false
```

If the problem only needs a set of unique labels, `HashSet` fits. If the problem needs to record which node instances were visited, use `IdentityHashMap` or an appropriate identity-based structure. Choose based on the meaning of the data, not because an API seems convenient.

Usually there is no need to use a record as a node with its own identity. If an entity's identity is central to the domain (such as a session, connection, process, or lifecycle-managed entity), a regular class with its own ID may express that meaning more clearly.

## 7. Identity in Synchronization and Locking

Every Java object has its own monitor; `synchronized(object)` locks the monitor attached to that **specific instance**. Two records being equal under `equals` does not make them share a monitor:

```java
record LockKey(String name) {}

LockKey first = new LockKey("cache");
LockKey second = new LockKey("cache");

System.out.println(first.equals(second)); // true
System.out.println(first == second);      // false

// synchronized(first) and synchronized(second) use two different monitors.
```

Do not use newly constructed records in different places as synchronization locks just because they share the same components. Two threads could lock two different monitors and fail to protect the same region of data.

If synchronization is needed, use a dedicated lock object with clear lifecycle and ownership, such as a `private final Object lock = new Object()` field in the managing object. Do not lock on a record value reconstructed from contents.

## 8. Can You Customize `equals` to Switch from Value Equality to Identity?

Java allows explicitly declaring `equals(Object)` and `hashCode()` in a record, yet customization must preserve the `Object` contract and the record copy invariant: if a new record is created by passing the results of the old record's accessors to the canonical constructor, the new record must equal the old record under `equals`. An `equals` that only checks `this == other` violates this invariant because the copy is a different instance. Therefore, you cannot turn a record into a pure identity-equality type by overriding `equals`.

Records are designed so that components determine the represented value. If an application needs identity equality as its primary semantics, consider using a regular class inheriting `Object.equals`/`Object.hashCode` behavior or using an identity-based collection where needed. If only one specific algorithm needs to distinguish instances, keep the record as normal and use `==` or `IdentityHashMap` at that exact spot.

Separate the two needs clearly:

- Want two objects with the same data treated as one value: keep the record's default `equals`/`hashCode`.
- Want to distinguish two specific instances despite identical contents: use `==`, `IdentityHashMap`, or a class with appropriate identity semantics.

## 9. Misconceptions to Avoid

| Statement | True or False? | Explanation |
| --- | --- | --- |
| Two records with the same components make `==` return `true`. | **False** | `==` checks same instance, not component equality. |
| Two records of the same class with equal components can have default `equals` return `true` even if different instances. | **True** | This is value equality. |
| Records have no identity because they are designed as value objects. | **False** | Records are still Java objects and still have identity. |
| `System.identityHashCode` is a unique ID of an instance. | **False** | Identity hashes can collide. |
| `HashMap` and `IdentityHashMap` treat two records as equal in the same way. | **False** | `HashMap` uses `equals`/`hashCode`; `IdentityHashMap` uses `==`. |
| Two records equal under `equals` share the same `synchronized` monitor. | **False** | Monitors are attached to individual instances. |
| If identity is needed in an algorithm, `IdentityHashMap` can be used. | **True** | It is a collection specialized for reference comparison. |

## 10. Equality Selection Checklist

Before choosing how to compare records, determine:

1. Is the problem asking whether two pieces of data have the same value or whether two variables hold the same reference?
2. Do distinct instances with equal components need to be merged in a `Set` or `Map`?
3. Do distinct nodes/objects need to be distinguished even when their data matches?
4. Is the collection using ordinary equality, a comparator, or identity?
5. Is a record being used as a synchronization monitor or identity key? If so, is the instance lifecycle stable?
6. Do components have `equals` matching the business meaning?

**Key Takeaway:** Records provide value equality by default via `equals`, without erasing object identity. `==` checks same instance; `equals` checks equality by component values. `HashMap`/`HashSet` use ordinary equality, whereas `IdentityHashMap` uses identity. Choose the mechanism that matches the question your algorithm actually needs to answer.

## Official Documentation

- [Java SE 26 API — `java.lang.Record`, `equals` and `hashCode` contracts](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Record.html).
- [Java SE 26 API — `java.util.IdentityHashMap`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/IdentityHashMap.html).
- [Java SE 26 API — `java.lang.System.identityHashCode`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html#identityHashCode(java.lang.Object)).
- [Java Language Specification, §8.10 — Record Classes](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10).
- [JEP 395 — Records, permanent feature in Java 16](https://openjdk.org/jeps/395).
