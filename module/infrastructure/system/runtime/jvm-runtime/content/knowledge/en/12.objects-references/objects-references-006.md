# Comparing `==`, `equals()`, and `identityHashCode()` from a Runtime Perspective

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish value comparison for primitives from identity comparison for references using `==`.
- Explain how `equals()` is dispatched and why equality semantics depend on class implementation.
- State the contract between `equals()` and `hashCode()` when objects are used in `HashMap`, `HashSet`, and hash-based collections.
- Explain how `System.identityHashCode()` differs from `hashCode()`, even when a class overrides `hashCode()`.
- Understand that an identity hash code is not a memory address and is not guaranteed unique.
- Recognize the effects of String interning, boxing, arrays, records, and mutable objects on comparison outcomes.
- Choose the appropriate comparison or collection based on requirements: identity comparison versus content/value comparison.

## 1. An object has identity and can have equality

In the JVM, every object has an **identity**: it is a concrete entity created at runtime. Two references may point to the same object, or point to two different objects even if their contents are identical.

Besides identity, a class can define a notion of **equality**: two objects are considered equivalent by data or business rules. For instance, two `String` objects with the same character sequence are considered equal under `String.equals()`, even though they may be two distinct objects.

Three tools serve different roles:

- `==` on references checks whether two references point to the same object or both are `null`.
- `equals()` checks equality according to the contract defined by the class. The default `Object.equals()` implementation uses identity, while many classes override it to compare values.
- `System.identityHashCode()` returns the object's identity-based hash code, regardless of whether the class overrides `hashCode()`.

```mermaid
flowchart TD
    A[Two references a and b] --> B{Use == ?}
    B -->|Same object or both null| C[Same identity]
    B -->|Different objects| D[Different identity]
    C --> E[equals may be true by identity or contract]
    D --> F[equals can still be true if class compares values]
    A --> G[identityHashCode]
    G --> H[Identity-based hash, not an address and not unique]
```

Do not use identity hash code as a substitute for `==`. Hash codes can collide between two different objects; the exact identity check is `==`.

## 2. `==`: primitive values and reference identity

### 2.1. For primitives, `==` compares values

When both operands are primitives, `==` compares values after applying Java's numeric conversion rules:

```java
int left = 10;
int right = 10;

System.out.println(left == right); // true
```

Neither variable is an object and there is no object identity to compare. The JVM performs the comparison on primitive values.

For different numeric types, Java can perform binary numeric promotion before comparing:

```java
int count = 5;
long total = 5L;

System.out.println(count == total); // true
```

For `boolean`, comparison applies only between two boolean values. For `char`, values are handled as 16-bit unsigned integer values in appropriate operations.

### 2.2. For references, `==` compares identity

When both operands are references, `==` returns `true` if both reference the same object or both are `null`:

```java
String first = new String("JVM");
String second = new String("JVM");
String alias = first;

System.out.println(first == second); // false
System.out.println(first == alias);  // true
System.out.println(first == null);   // false
System.out.println(null == null);    // true
```

`first` and `second` have identical content yet are two separate objects. `alias` is simply another reference pointing to the same object that `first` points to.

This does not depend on whether the object overrides `equals()` or `hashCode()`. `==` on references always checks identity.

### 2.3. `==` does not invoke `equals()`

The `==` operator is a Java language operator, not a method call. The JVM has reference comparison instructions such as `if_acmpeq` and `if_acmpne` in bytecode; the compiler can emit corresponding instructions to control branching.

`equals()` is an ordinary method call. When executing `a.equals(b)`, the JVM dispatches the method based on the runtime type of the receiver, unless the invoked method follows special rules such as static/final/private. Therefore, the two comparisons can yield different results.

## 3. `equals()`: class-defined equality

### 3.1. Default implementation of `Object.equals()`

If a class does not override `equals()`, it inherits the implementation from `java.lang.Object`. The default implementation returns `true` only when `this` and the argument are the same object, equivalent to an identity comparison.

```java
class Ticket {
    final String code;

    Ticket(String code) {
        this.code = code;
    }
}

Ticket one = new Ticket("T-100");
Ticket two = new Ticket("T-100");

System.out.println(one == two);      // false
System.out.println(one.equals(two)); // false: equals not overridden
```

The two tickets have the same `code` yet are not equal under the current implementation, because the class has not defined equality by `code`.

### 3.2. Overriding `equals()` to compare values

If two tickets with the same code are considered the same business value, the class can override `equals()`:

```java
import java.util.Objects;

final class Ticket {
    private final String code;

    Ticket(String code) {
        this.code = code;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof Ticket ticket)) {
            return false;
        }
        return Objects.equals(code, ticket.code);
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(code);
    }
}
```

Now:

```java
Ticket one = new Ticket("T-100");
Ticket two = new Ticket("T-100");

System.out.println(one == two);      // false
System.out.println(one.equals(two)); // true
```

`==` still indicates two distinct objects. `equals()` indicates they are equivalent according to `Ticket`'s rules.

### 3.3. `equals()` uses dynamic dispatch

When calling `left.equals(right)`, the method selected depends on the actual runtime class of `left`, not the actual class of `right`. This matters when classes participate in inheritance.

An asymmetric equality implementation can violate the contract:

```java
class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof Point p)) return false;
        return x == p.x && y == p.y;
    }
}

class ColoredPoint extends Point {
    final String color;

    ColoredPoint(int x, int y, String color) {
        super(x, y);
        this.color = color;
    }

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof ColoredPoint p)) return false;
        return super.equals(p) && color.equals(p.color);
    }
}
```

With a `Point(1, 2)` and a `ColoredPoint(1, 2, "red")`, it can happen that `point.equals(coloredPoint) == true` while `coloredPoint.equals(point) == false`. This is a symmetry violation. It can make equality-based collections behave unpredictably.

When designing equality in a hierarchy, choose clear semantics: use final/value types for closed equality, use `getClass()` if two objects must share the exact concrete class, or design hierarchy equality under a consistent contract. Do not use `instanceof` mechanically if a subclass adds state affecting equality.

## 4. The `equals()` contract

A valid `equals()` implementation must satisfy these properties:

1. **Reflexive:** `x.equals(x)` must be `true` for non-null `x`.
2. **Symmetric:** if `x.equals(y)` is `true`, then `y.equals(x)` must also be `true`.
3. **Transitive:** if `x.equals(y)` and `y.equals(z)` are `true`, then `x.equals(z)` must also be `true`.
4. **Consistent:** repeated calls must return the same result as long as information used in equality does not change.
5. **Non-nullity:** `x.equals(null)` must return `false`.

Example of a basic value-object implementation:

```java
@Override
public boolean equals(Object other) {
    if (this == other) return true;
    if (other == null || getClass() != other.getClass()) return false;

    CustomerId that = (CustomerId) other;
    return value.equals(that.value);
}
```

Checking `this == other` is a fast path and ensures the same-identity case returns true. Checking null and type before casting keeps the implementation safe.

There is no requirement that `equals()` compare every field. It must compare the exact attributes that define equality for the class. For example, two `Money` objects with the same numeric amount but different currencies usually should not be equal; two entities might be considered equal by identifier rather than entire state.

## 5. `hashCode()` and its contract with `equals()`

### 5.1. Mandatory rule

If two objects are equal according to `equals()`, they must have the same `hashCode()`:

```text
x.equals(y) == true  =>  x.hashCode() == y.hashCode()
```

The converse is not required. Two unequal objects may still have the same hash code. This is called a hash collision.

A hash code must remain consistent within the same execution if the information used in `equals()` does not change. Hash code values are not guaranteed to be identical across different JVM executions.

### 5.2. Why do collections need both hash and equality?

`HashMap` and `HashSet` use the hash code to pick a bucket or search region first, and then use equality to distinguish keys/elements inside that region. The hash code narrows the search; it does not replace equality comparison.

Conceptual lookup flow:

1. Compute hash from `key.hashCode()`.
2. Select bucket based on the hash.
3. Compare hashes of entries in the bucket.
4. If hashes match, use identity or `equals()` per collection logic to determine if the key matches.

Therefore, if you override `equals()` without overriding `hashCode()`, two equal objects may fall into different buckets and `HashMap` will fail to locate the key as expected.

### 5.3. Bug example when forgetting to override `hashCode()`

```java
import java.util.HashMap;
import java.util.Map;

final class UserKey {
    final String email;

    UserKey(String email) {
        this.email = email;
    }

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof UserKey key)) return false;
        return email.equals(key.email);
    }
}

Map<UserKey, String> users = new HashMap<>();
users.put(new UserKey("a@example.com"), "Alice");

System.out.println(users.get(new UserKey("a@example.com"))); // may be null
```

`UserKey` overrides equality by email yet still inherits `Object.hashCode()`, which knows nothing about this email rule. Two equal objects can have different hashes. Fix it by overriding `hashCode()` using the same information used in `equals()`.

## 6. What is `System.identityHashCode()`?

### 6.1. Does not invoke overridden `hashCode()`

`System.identityHashCode(object)` returns the hash code of the object as if the default `Object.hashCode()` implementation were used, even when the class overrides `hashCode()`.

```java
final class Account {
    final String id;

    Account(String id) {
        this.id = id;
    }

    @Override
    public int hashCode() {
        return 7;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof Account account && id.equals(account.id);
    }
}

Account account = new Account("A-1");

System.out.println(account.hashCode());
System.out.println(System.identityHashCode(account));
```

The first line invokes `Account.hashCode()` and returns `7`. The next line requests the JVM-provided identity hash code without calling `Account`'s override.

If the argument is `null`, `System.identityHashCode(null)` returns `0`.

### 6.2. Identity hash code is not an object address

You must not interpret `identityHashCode` as the object's memory address. The garbage collector can relocate objects in the heap; addresses can change while the object's identity stays the same. The JVM makes no commitment that the identity hash code encodes an address, heap offset, or pointer.

In HotSpot, the identity hash may be generated on demand and stored or managed via runtime structures related to the object header/monitor depending on version, GC, and configuration. Storage details are an implementation detail; the Java API guarantees only hash code behavior and does not publish internal encodings.

Requesting an identity hash code may require the JVM to establish hash state for the object. That can interact with how the runtime manages object headers and locking. This is one reason not to call `identityHashCode()` indiscriminately as a supposedly harmless way to label every object when there is no actual need.

### 6.3. Identity hash code is not unique

An identity hash code is a 32-bit integer. Because the value space is finite, two different objects can receive the same identity hash code.

```java
Object first = new Object();
Object second = new Object();

int firstId = System.identityHashCode(first);
int secondId = System.identityHashCode(second);

// firstId == secondId does not prove first == second.
```

If two identity hash codes are equal, that only indicates a collision. To determine whether two references refer to the same object, you must use `==`.

Identity hash code is useful for logging or diagnostics when you need a hash value unaffected by `hashCode()` overrides. It is not a unique ID to store in a database, send over the network, or use as a business key.

## 7. Distinguishing the three views with an example

```java
String a = new String("runtime");
String b = new String("runtime");
String c = a;

System.out.println(a == b); // false
System.out.println(a.equals(b)); // true

System.out.println(a == c); // true
System.out.println(a.equals(c)); // true

System.out.println(System.identityHashCode(a));
System.out.println(System.identityHashCode(b));
System.out.println(System.identityHashCode(c));
```

`a` and `b` are two String objects with the same content. `c` is an alias of `a`. Therefore:

| Pair | `==` | `equals()` | Meaning |
|---|---:|---:|---|
| `a`, `b` | false | true | Two distinct objects that are equal by content |
| `a`, `c` | true | true | Two references pointing to the same object |
| `b`, `c` | false | true | Two distinct objects that are equal by content |

The identity hash codes of `a` and `c` must reflect the same object and therefore have the same identity hash code. `b` usually has a different value, though there is no guarantee against collisions.

## 8. String interning and String comparison

String literals are interned according to Java rules. Literals with the same content can share references to a canonical String in the string pool:

```java
String first = "JVM";
String second = "JVM";

System.out.println(first == second); // true in this literal case
System.out.println(first.equals(second)); // true
```

However, creating a new String with a constructor creates a separate object:

```java
String third = new String("JVM");

System.out.println(first == third); // false
System.out.println(first.equals(third)); // true
```

`intern()` returns the corresponding canonical reference in the string pool:

```java
String canonical = third.intern();
System.out.println(first == canonical); // true
```

Do not rely on `==` to compare String contents. Having two variables currently point to the same literal might make `==` return true, yet String data coming from input, files, networks, or `new String()` does not necessarily share the same object.

Interning also does not mean every String in an application is automatically merged into one object. Only Strings that are interned or created under the relevant rules share canonical references.

## 9. Boxing, unboxing, and the `==` trap

### 9.1. Wrapper objects are references

`Integer`, `Long`, `Boolean`, and other wrappers are objects. When comparing two wrappers with `==`, Java compares identity, not numeric value:

```java
Integer a = new Integer(1000); // this constructor is deprecated
Integer b = new Integer(1000);

System.out.println(a == b);      // false
System.out.println(a.equals(b)); // true
```

In new code, do not use the deprecated wrapper constructor; the example is only meant to illustrate two independent objects. Use `Integer.valueOf()` or autoboxing in real code.

### 9.2. Wrapper cache makes `==` results appear surprising

Some wrapper factories/autoboxing use a cache for a range of values. For `Integer`, Java guarantees identity caching for a small range of values per the JLS; implementations may cache additional values.

```java
Integer smallA = 100;
Integer smallB = 100;

Integer largeA = 1000;
Integer largeB = 1000;

System.out.println(smallA == smallB); // true per mandatory cache
System.out.println(largeA == largeB); // do not rely on identity
```

Results for values outside the guaranteed cache range must not be relied upon to compare values. Use `equals()` or unbox to primitives when comparing numbers.

### 9.3. Unboxing can switch `==` to primitive comparison

If one operand is primitive and the other is a wrapper, Java can unbox the wrapper and compare values:

```java
Integer wrapped = 1000;
int primitive = 1000;

System.out.println(wrapped == primitive); // true: unbox and compare int
```

This differs from `wrapped == Integer.valueOf(1000)`, where both operands are references and the comparison is identity.

If the wrapper is `null`, unboxing throws `NullPointerException`:

```java
Integer missing = null;
int value = 0;

// missing == value will throw NullPointerException due to unboxing.
```

## 10. Special equality cases

### 10.1. Arrays do not override `equals()` by content

Arrays in Java are objects, yet arrays do not provide content-based `equals()` like `String`. Two arrays with identical elements are still not equal under default `equals()`:

```java
int[] first = {1, 2, 3};
int[] second = {1, 2, 3};

System.out.println(first == second);      // false
System.out.println(first.equals(second)); // false
System.out.println(java.util.Arrays.equals(first, second)); // true
```

For multidimensional or nested arrays, use `Arrays.deepEquals()` when recursive content comparison is needed. `Arrays.equals()` on object arrays compares elements using each element's equality.

### 10.2. `BigDecimal.equals()` and `compareTo()`

`BigDecimal` is an example showing that equality is semantics defined by the class:

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.equals(b));       // false
System.out.println(a.compareTo(b));   // 0
```

`equals()` considers both value and scale. `compareTo()` checks whether two numeric values have the same magnitude. If business logic treats `2.0` and `2.00` as the same numeric value, choose normalization or use `compareTo() == 0` in the right context; never assume `equals()` always means "same numeric value".

### 10.3. Floating-point and special values

Primitive floating-point types have their own comparison rules:

```java
double nan = Double.NaN;
System.out.println(nan == nan); // false

double positiveZero = 0.0;
double negativeZero = -0.0;
System.out.println(positiveZero == negativeZero); // true
```

`Double.equals()` has different semantics from the primitive `==` operator: NaN values are considered equal under wrapper equality, whereas `+0.0` and `-0.0` are distinguished. Choose the API matching arithmetic or collection requirements.

### 10.4. Records and value-based classes

Records automatically generate `equals()` and `hashCode()` based on their components:

```java
record Coordinate(int x, int y) {}

Coordinate p1 = new Coordinate(3, 4);
Coordinate p2 = new Coordinate(3, 4);

System.out.println(p1 == p2);      // false: two separate instances
System.out.println(p1.equals(p2)); // true: equal components
```

Records suit data with component-based equality. However, if a component is an array, array equality still follows array semantics; a record does not automatically turn an array into deep value equality.

Several classes in the Java API are documented as value-based classes. For these classes, the API advises against relying on identity, using them as monitors, or expecting `==` to have stable meaning. Read the contract of the specific class; value-based equality is usually the intended usage.

## 11. Identity-based collection: `IdentityHashMap`

`HashMap` uses `equals()` and `hashCode()` per the key's contract. When a problem requires distinguishing individual object instances even if objects have equal values, use `IdentityHashMap`:

```java
import java.util.Map;

Map<Object, String> labels = new java.util.IdentityHashMap<>();

String first = new String("node");
String second = new String("node");

labels.put(first, "first object");
labels.put(second, "second object");

System.out.println(labels.size()); // 2
System.out.println(labels.get(first));
System.out.println(labels.get(second));
```

`IdentityHashMap` compares keys using `==` and uses identity hash codes rather than invoking overridden `equals()`/`hashCode()` on keys. It still handles collisions; two objects with the same identity hash code are not treated as the same key if their references differ.

Appropriate use cases:

- Tracking an object graph when nodes must be distinguished by identity.
- Storing metadata external to an object without depending on the object's equality.
- Detecting cycles while traversing object structures.
- Use in certain internal frameworks requiring identity semantics.

Do not replace every `HashMap` with `IdentityHashMap`. If domain keys are defined by value, an identity collection will produce results contrary to business expectations.

## 12. `identityHashCode()` and object headers from HotSpot's perspective

### 12.1. Object headers are runtime details

Objects in HotSpot typically have headers containing runtime information such as locking state, identity hash code, or class/GC-related data depending on configuration and version. Exact layout varies by architecture, compressed class pointers, compact object headers, collector, and JVM options.

When `System.identityHashCode(obj)` is called, HotSpot may need to generate an identity hash code if the object does not yet have one. The value may be stored in the header or managed via an associated runtime structure if the header is currently used for another state. This is a conceptual description; do not write code relying on bit layouts or assuming the hash sits at a fixed offset.

### 12.2. Identity hash and locking

The object header also participates in managing locking in HotSpot. Generating an identity hash code can interact with locking optimizations or monitor state transitions. These details depend on HotSpot version and enabled locking mechanisms.

What matters for applications:

- Do not use identity hash codes as synchronization locks.
- Do not assume object headers have a stable layout across JDK releases.
- Do not deduce object addresses from hash codes.
- Do not rely on calling `identityHashCode()` to force GC to keep an object at a specific address.

Synchronization must use monitors or concurrency primitives with clear contracts, such as `synchronized`, `Lock`, semaphores, or atomic variables.

## 13. Choosing comparison by program intent

| Requirement | Appropriate approach | Reason |
|---|---|---|
| Comparing two primitive numbers | `==` | Compares primitive values |
| Checking if two references point to the same object | `a == b` | Exact identity comparison |
| Comparing String content | `a.equals(b)` or `Objects.equals(a, b)` | String defines content-based equality |
| Comparing value objects | Override `equals()` and `hashCode()` or use a record | Equality based on value attributes |
| Comparing arrays by content | `Arrays.equals()`/`Arrays.deepEquals()` | Arrays lack default content-based equals |
| Collection keys by value | `HashMap`/`HashSet` with proper equals/hashCode | Collection uses equality semantics |
| Collection keys by identity | `IdentityHashMap` | Keys are distinguished using `==` |
| Logging an identity hash for diagnostics | `System.identityHashCode(obj)` | Unaffected by `hashCode()` overrides |
| Needing a persistent unique ID | UUID or separately managed business ID | Identity hash code is neither unique nor persistent across runs |

## 14. Diagnostic workflow when equality causes bugs

When a collection cannot find a key, two supposedly equal objects differ under `==`, or identity logs cause confusion, check in order:

1. **Clarify the comparison goal:** do you need the same object or the same business value?
2. **Check runtime types:** print `getClass()` and check whether subclasses/proxies are involved.
3. **Check `==` and `equals()` separately:** record each result; never infer one from the other.
4. **Check `hashCode()`:** if using hash collections, verify two equal objects have identical hash codes.
5. **Check mutable data:** were fields used in equals/hashCode mutated after inserting the key into a map/set?
6. **Check nulls and boxing:** see if null unboxing or unintended wrapper identity comparison occurred.
7. **Check arrays/records/BigDecimal:** identify the equality semantics of each component type.
8. **Use `identityHashCode` strictly as auxiliary info:** never conclude two objects have the same identity just because their hash codes match.
9. **Write contract tests:** verify reflexivity, symmetry, transitivity, consistency, and hashCode alignment.

Example log capturing all three pieces of information:

```java
static void describe(String label, Object value) {
    System.out.printf(
        "%s: class=%s, identityHash=%d, hashCode=%d%n",
        label,
        value == null ? "null" : value.getClass().getName(),
        System.identityHashCode(value),
        value == null ? 0 : value.hashCode()
    );
}
```

`identityHashCode` and `hashCode` are logged separately to detect whether the class overrides hash code. This log line is strictly diagnostic; two matching hashes do not prove two objects are identical.

## 15. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| `==` always compares values | For primitives it compares values; for references it compares identity |
| `equals()` always compares content | `Object.equals()` defaults to identity; subclasses define semantics |
| `a.equals(b)` and `b.equals(a)` are always the same | True only if implementations uphold symmetry |
| If `equals()` is true, identity must match | Two distinct objects can still be equal by value |
| If hash codes are equal, objects are equal | Hash collisions are valid; equals or `==` is needed per semantics |
| `System.identityHashCode()` calls overridden `hashCode()` | It bypasses overrides and returns an identity-based hash code |
| Identity hash code is the object address | Java API makes no such guarantee; GC can move objects |
| Identity hash code is unique | Collisions can occur; do not use as a unique ID |
| Array.equals compares elements | Arrays use identity equality; use `Arrays.equals()` for content |
| Wrapper `==` always compares numbers | Two wrappers are references; unboxing happens only in matching type contexts |
| `IdentityHashMap` behaves like `HashMap` | It uses `==` and identity hash semantics for keys |

## 16. Post-lesson self-check

1. Two reference variables `a` and `b` point to two Strings with identical content. How do the results of `a == b` and `a.equals(b)` differ?
2. Why is the default implementation of `Object.equals()` equivalent to an identity comparison?
3. State the five properties in the `equals()` contract.
4. Why can overriding `equals()` without overriding `hashCode()` cause `HashMap.get()` to miss a key?
5. How does `System.identityHashCode(obj)` differ from `obj.hashCode()` when a class overrides hash code?
6. Why can two different objects have the same identity hash code?
7. Why must identity hash code not be used as an object address or unique ID?
8. Why can comparing two `Integer` objects with `==` behave differently inside versus outside the cache range?
9. Why is `Arrays.equals()` necessary when comparing arrays by content?
10. When is `IdentityHashMap` more appropriate than `HashMap`?

## Takeaways

`==` on primitives compares values, whereas `==` on references compares identity. `equals()` is a method that can be overridden to define value equality; implementations must satisfy reflexivity, symmetry, transitivity, consistency, and null comparison. `hashCode()` must be consistent with `equals()` for hash collections to work properly. `System.identityHashCode()` bypasses `hashCode()` overrides and returns an identity-based hash, yet this value is not an object address, is not unique, and does not replace `==`. Choose `HashMap` when keys have value equality, `IdentityHashMap` when keys must be distinguished by concrete object instance, and always check type semantics rather than relying on incidental effects of interning or boxing caches.
