# Value-Based Semantics and Value Comparison With Optional in Java

## 1. Understanding the True Value-Based Nature of `Optional`

`java.util.Optional<T>` is a container type that can either **hold** a non-`null` value or **hold no** value. It helps APIs express "no result found" explicitly without forcing callers to guess the meaning of `null`. `Optional` has existed since Java 8 and remains part of modern Java.

The key takeaway of this lesson: **`Optional` is a value-based class**. When two `Optional` instances are equal according to `equals()`, applications must treat them as **interchangeable by value**, rather than relying on whether they share the same memory address or object identity.

Example:

```java
Optional<String> first = Optional.of(new String("JAVA"));
Optional<String> second = Optional.of(new String("JAVA"));

boolean sameValue = first.equals(second); // true
```

Both calls wrap strings that are equal according to `String.equals`. The result of **`Optional.equals`** is `true`; you do not need and should not check whether `first` and `second` are the exact same object instance.

> **Principle:** With `Optional`, ask "is there a value?" via `isPresent()`/`isEmpty()` and "are two results equal?" via `equals()`. Never ask "do two `Optional` objects share the same identity?".

### 1.1. What Does "Value-Based" Not Mean?

It **does not** mean an `Optional` can contain `null` as a present value. `Optional.of(null)` throws `NullPointerException`; `Optional.ofNullable(null)` creates an empty state.

It **does not** guarantee the compiler/JVM allocates exactly one object per `Optional.of` call, nor does it guarantee sharing a single object for equal values. A runtime may reuse or optimize representations without changing the value contract.

It **does not** make the contained object itself immutable. If an `Optional` holds a mutable `List`, modifying the list's contents can still alter the result of `equals()`/`hashCode()` when comparing related `Optional` instances.

It **does not** mean every type wrapped in `Optional<T>` automatically compares by business content. If `T` uses the default `Object.equals` (identity comparison), `Optional.equals` will use that exact comparison.

## 2. Official Contract of `Optional.equals(Object)`

Two objects are considered equal if:

1. The other object is also an `Optional`; and
2. **Both are empty**, or **both hold values and the two contained values are equal according to `equals()`**.

In other words:

```text
Optional.empty()      ~= Optional.empty()            -> true
Optional.of("a")      ~= Optional.of("a")            -> true
Optional.of("a")      ~= Optional.of("b")            -> false
Optional.of("a")      ~= Optional.empty()            -> false
Optional.of("a")      ~= "a"                         -> false
```

The `~=` symbol here is **only illustrative notation for equality under `equals`**, not a Java operator.

| Java expression | Result | Reason |
| --- | --- | --- |
| `Optional.of("a").equals(Optional.of("a"))` | `true` | Contained strings are equal. |
| `Optional.of("a").equals(Optional.of("b"))` | `false` | Contained values differ. |
| `Optional.empty().equals(Optional.ofNullable(null))` | `true` | Both are empty. |
| `Optional.of("a").equals(Optional.empty())` | `false` | One is present, one is empty. |
| `Optional.of(7).equals(OptionalInt.of(7))` | `false` | `Optional<Integer>` is a different class from `OptionalInt`. |
| `Optional.of("a").equals("a")` | `false` | `Optional` does not directly equal its contained value. |

These expressions use `java.util.Optional` and `java.util.OptionalInt`. All expressions are standalone snippets runnable inside a method once both classes are imported.

### 2.1. Comparing Two `Optional`s With Different Type Parameters

Java generic types `T` are largely handled via type erasure; `equals(Object)` checks the actual runtime object. Two empty `Optional`s can be equal under `equals()` even if the variables have different generic types:

```java
Optional<String> emptyName = Optional.empty();
Optional<Integer> emptyAge = Optional.empty();

boolean bothEmpty = emptyName.equals(emptyAge); // true
```

However, that **does not** mean fields from two distinct business domains are interchangeable in API design. Comparisons must make business sense; `Optional<String>` and `Optional<Integer>` are not mutually assignable types.

### 2.2. The Contained Value Determines the Outcome

`Optional.equals` **delegates comparing present values** to the `equals` method of the inner object. For instance, `String` compares character sequences; a custom DTO that does not override `equals` inherits `Object.equals`, causing two DTOs with identical contents to compare unequal if they are separate instances.

A practical mental model:

```text
Optional<CustomerId>.equals(...)
    |
    +-- do both hold data?
    |       |
    |       +-- yes: invoke equals on the inner CustomerId
    |       +-- no: equal if both are empty
    |
    +-- never compare identity of Optional itself
```

When comparing by customer ID, define proper `equals/hashCode` on a `CustomerId` value class or use an immutable type with a clear comparison contract. `Optional` cannot guess which fields of a DTO ought to participate in equality.

## 3. Why Must You Never Rely on `==` to Compare `Optional`?

The `==` operator on **references** checks **reference equality**, not whether two `Optional`s hold equal data. Just because a current implementation sometimes reuses an instance, an identity comparison might accidentally return `true`; that is not an API guarantee.

**Do not use:**

```java
Optional<String> a = Optional.of("JAVA");
Optional<String> b = Optional.of("JAVA");

// WRONG by design: result depends on wrapper identity.
// if (a == b) { ... }

// WRONG: no guarantee Optional.empty() is a singleton.
// if (a == Optional.<String>empty()) { ... }
```

**Right:**

```java
boolean equalResults = a.equals(b);
boolean absent = !a.isPresent();         // Java 8+
boolean present = b.isPresent();          // Java 8+
```

`Optional.isEmpty()` (if you want to write `a.isEmpty()`) was added in **Java 11** and did not exist in original Java 8. The complete runnable example in Section 7 uses `isPresent()` to maintain Java 8 compatibility.

### 3.1. `Optional.empty()` Has No Singleton Contract

The `Optional.empty()` documentation emphasizes: **do not assume every call returns the exact same instance**. Some JDKs may return the same object for empty Optionals, yet code should rely solely on **the empty state**:

```java
Optional<String> nothing = Optional.empty();
boolean empty = !nothing.isPresent();          // true
boolean sameValue = nothing.equals(
    Optional.<String>empty());                 // true
```

Never test `nothing == Optional.empty()`. Both `equals` and `isPresent` express the proper intent without depending on implementation details.

## 4. Avoid Every Operation Relying on `Optional` Identity

Value-based semantics extend beyond the `==` operator. Per Java's value-based classes documentation, applications must not depend on identity-sensitive operations because behavior can change in future JVM releases.

| Operation | Why it should not be used on `Optional` | Alternative |
| --- | --- | --- |
| `a == b`, `a != b` | Checks reference identity, not content. | `a.equals(b)` or `Objects.equals(a, b)` (when null references truly need handling). |
| `System.identityHashCode(optional)` | Reflects object identity, not the contained value. | `optional.hashCode()` if a value-based hash is needed. |
| `synchronized(optional)` | No reliable monitor ownership on a value-based object. | Use a dedicated lock object with controlled lifecycle and identity. |
| `new IdentityHashMap<Optional<...>, ...>()` | Map compares keys by `==` instead of `equals`. | Usually use `HashMap` with a business key having clear `equals/hashCode`. |
| Inferring from JVM instance allocation or reuse | API promises neither fresh nor shared objects. | Rely only on state and present values. |

For synchronization locks, use a dedicated private object:

```java
private final Object lock = new Object();

// Inside a method coordinated by the lock-owning object:
synchronized (lock) {
    // Operation requiring synchronization.
}
```

This is a **class-structure snippet**, not a standalone Java program. Never use `Optional` as a lock: modern JVMs can warn on synchronizing on value-based classes; the API documentation notes such synchronization behavior may be unstable or fail in future releases.

Note that value-based `equals/hashCode` does not mean `Optional` should be the default key in every map. Using a **real business key** (customer code, ID, SKU) is usually far clearer than `Map<Optional<ID>, ...>`.

## 5. `hashCode()` Contract of `Optional`

`Optional.hashCode()` is defined as the **hash code of the contained value** when present; for an empty Optional, it returns **`0`**.

```java
Optional<String> first = Optional.of("JAVA");
Optional<String> second = Optional.of(new String("JAVA"));
Optional<String> empty = Optional.empty();

boolean sameHash = first.hashCode() == second.hashCode(); // true
boolean emptyHashIsZero = empty.hashCode() == 0;           // true
```

This satisfies Java's general contract: if `a.equals(b)` is `true`, then `a.hashCode() == b.hashCode()` must also be `true`. The converse is **not** required: two objects with equal hash codes are not necessarily equal, due to hash collisions.

### 5.1. `HashSet` Illustrating Value Comparison

```java
Set<Optional<String>> values = new HashSet<>();
values.add(Optional.of("JAVA"));
values.add(Optional.of(new String("JAVA")));
values.add(Optional.empty());
values.add(Optional.<String>empty());

int distinctResults = values.size(); // 2
```

`HashSet` uses `hashCode` and `equals` to identify duplicate elements. Both Optionals holding `"JAVA"` are treated as equal; both empty Optionals are also equal. Hence there are only **two distinct values** from the set's perspective: holding `JAVA` and empty.

This example illustrates the equals/hashCode contract, **not advice to make `Optional` the key type in every model**. Per API docs, `Optional` is primarily intended as a **method return type** to represent the absence of a result.

### 5.2. What If the Contained Object Is Mutable?

`Optional` has no method to change its contained reference, yet it **does not deep-copy** a mutable object. Example:

```java
List<String> mutable = new ArrayList<>();
Optional<List<String>> wrapped = Optional.of(mutable);

int before = wrapped.hashCode();
mutable.add("JAVA");
int after = wrapped.hashCode();

boolean changed = before != after; // true in this example
```

Because `ArrayList.hashCode()` depends on list contents, adding `"JAVA"` changes the Optional's hash code. Never mutate an object used as a key in a `HashMap` or element in a `HashSet` when that mutation affects `equals/hashCode`; hash structures may fail to locate the element as expected.

This is not a flaw of "Optional not being value-based enough", but a property of the **contained value**. When stable keys are needed, use immutable values with deterministic `equals/hashCode`.

## 6. Comparison With `OptionalInt`, `OptionalLong`, and `OptionalDouble`

Java also provides primitive specializations: `OptionalInt`, `OptionalLong`, and `OptionalDouble`. They are distinct value-based classes representing "no value" or "a corresponding primitive".

| Type | Present example | Comparison when present |
| --- | --- | --- |
| `Optional<Integer>` | `Optional.of(7)` | Delegates to `Integer.equals`. |
| `OptionalInt` | `OptionalInt.of(7)` | Compares the two contained `int` values. |
| `OptionalLong` | `OptionalLong.of(7L)` | Compares the two contained `long` values. |
| `OptionalDouble` | `OptionalDouble.of(7.0)` | Based on `Double.compare`. |

**They are not interchangeable under `equals`**: `Optional.of(7).equals(OptionalInt.of(7))` returns `false` because they are different classes.

### 6.1. Two Special Cases of `OptionalDouble`

Per the API specification, `OptionalDouble.equals` uses `Double.compare` rules for present values. Therefore:

```java
boolean nanEqual = OptionalDouble.of(Double.NaN)
    .equals(OptionalDouble.of(Double.NaN)); // true

boolean signedZeroEqual = OptionalDouble.of(-0.0)
    .equals(OptionalDouble.of(+0.0));       // false
```

This **differs** from primitive `double` comparison with `==` in those two cases: `Double.NaN == Double.NaN` is `false`, whereas `-0.0 == +0.0` is `true`. Never use `==` on `OptionalDouble` itself; neither shares the same semantics as `OptionalDouble.equals`.

### 6.2. Avoid Equating the Optional Types

`OptionalInt` is not `Optional<Integer>` merely because both represent an `int` number. `OptionalInt` provides `getAsInt()`, `orElse(int)`, `isPresent()`; `Optional<Integer>` uses `get()` and object-oriented methods. When an API returns primitives, the specialized type reduces boxing overhead in modeling results; when business logic requires generic objects, `Optional<T>` is valid and remains supported.

## 7. Complete Java Program: Verifying Value-Based Equality

The standalone program below demonstrates two `Optional`s holding equal strings, two empty Optionals, `HashSet` deduplication, a custom content type, primitive Optionals, and `NaN`/`signed zero` cases.

Create the file **OptionalValueSemanticsDemo.java**. The code uses only Java 8+ syntax and APIs, avoiding newer methods like `Optional.isEmpty()` (Java 11).

```java
import java.util.HashSet;
import java.util.Objects;
import java.util.Optional;
import java.util.OptionalDouble;
import java.util.OptionalInt;
import java.util.Set;

public class OptionalValueSemanticsDemo {
    static final class CustomerId {
        private final String code;

        CustomerId(String code) {
            this.code = Objects.requireNonNull(code, "code");
        }

        @Override
        public boolean equals(Object other) {
            if (!(other instanceof CustomerId)) {
                return false;
            }
            CustomerId that = (CustomerId) other;
            return code.equals(that.code);
        }

        @Override
        public int hashCode() {
            return code.hashCode();
        }
    }

    public static void main(String[] args) {
        Optional<String> a = Optional.of(new String("JAVA"));
        Optional<String> b = Optional.of(new String("JAVA"));
        Optional<String> missing = Optional.empty();
        Optional<String> nullSource = Optional.ofNullable(null);

        System.out.println("Hai Optional cung gia tri: "
            + a.equals(b));
        System.out.println("HashCode cua hai Optional bang nhau: "
            + (a.hashCode() == b.hashCode()));
        System.out.println("Hai Optional rong: "
            + missing.equals(nullSource));
        System.out.println("Co gia tri khac rong: "
            + a.equals(missing));
        System.out.println("Optional khac gia tri chua: "
            + a.equals("JAVA"));
        System.out.println("Optional rong co hashCode 0: "
            + (missing.hashCode() == 0));

        Set<Optional<String>> set = new HashSet<>();
        set.add(a);
        set.add(b);
        set.add(missing);
        set.add(nullSource);
        System.out.println("So gia tri trong HashSet: " + set.size());

        Optional<CustomerId> id1 = Optional.of(new CustomerId("C-7"));
        Optional<CustomerId> id2 = Optional.of(new CustomerId("C-7"));
        System.out.println("CustomerId co equals theo ma: "
            + id1.equals(id2));

        System.out.println("OfNullable null la rong: "
            + !nullSource.isPresent());
        System.out.println("OptionalInt so 7: "
            + OptionalInt.of(7).equals(OptionalInt.of(7)));
        System.out.println("Optional khac OptionalInt: "
            + Optional.of(7).equals(OptionalInt.of(7)));
        System.out.println("OptionalDouble NaN bang nhau: "
            + OptionalDouble.of(Double.NaN)
                .equals(OptionalDouble.of(Double.NaN)));
        System.out.println("OptionalDouble -0.0 khac +0.0: "
            + !OptionalDouble.of(-0.0)
                .equals(OptionalDouble.of(+0.0)));
    }
}
```

Compile and run from the directory containing the file:

```bash
javac -encoding UTF-8 OptionalValueSemanticsDemo.java
java OptionalValueSemanticsDemo
```

**Exact stdout output:**

```text
Hai Optional cung gia tri: true
HashCode cua hai Optional bang nhau: true
Hai Optional rong: true
Co gia tri khac rong: false
Optional khac gia tri chua: false
Optional rong co hashCode 0: true
So gia tri trong HashSet: 2
CustomerId co equals theo ma: true
OfNullable null la rong: true
OptionalInt so 7: true
Optional khac OptionalInt: false
OptionalDouble NaN bang nhau: true
OptionalDouble -0.0 khac +0.0: true
```

### 7.1. Explaining the Key Results

1. Both `new String("JAVA")` values have identical content. `Optional.equals` relies on `String.equals` and returns `true`, regardless of how the `Optional` wrappers were allocated.
2. With `a.equals(b) == true`, `a.hashCode() == b.hashCode()` also holds per the hash contract; an empty Optional has hash code `0`.
3. `Optional.empty()` and `Optional.ofNullable(null)` both hold no value, so they are equal. Neither equals a present Optional, nor directly equals the contained string.
4. `HashSet` retains two distinct elements because deduplication uses equals/hashCode; it does not compare Optional identity.
5. `CustomerId` defines `equals/hashCode` based on `code`. Therefore two Optionals holding two `CustomerId` instances with the same code compare equal.
6. `OptionalInt.of(7)` equals another `OptionalInt` holding `7`, but does not equal `Optional<Integer>` holding `7`.
7. `OptionalDouble` treats `NaN` values as equal per `Double.compare`, while distinguishing `-0.0` from `+0.0`.

## 8. Starting Right With `of`, `ofNullable`, and `empty`

Three basic factory methods:

```java
Optional<String> hasName = Optional.of("Alice");      // Has value
Optional<String> absent = Optional.empty();           // No value
Optional<String> fromMaybeNull = Optional.ofNullable(
    findNullableName());                              // Present or absent
```

In this snippet, `findNullableName()` is a hypothetical method returning `String` or `null`; it is not defined in the snippet. How to choose:

- `Optional.of(value)`: use when **you know for sure value is non-null**, and want to fail if that assumption is broken.
- `Optional.ofNullable(value)`: use when the input **may be null** and you want to represent null as empty.
- `Optional.empty()`: use when **explicitly returning "no result"**.

Do not declare an `Optional` variable and assign `null` to the variable itself:

```java
Optional<String> result = null; // Poor API design

// Right:
Optional<String> result2 = Optional.empty();
```

Per the `Optional` documentation, a variable of type Optional **should never itself be `null`**. The absent state is `Optional.empty()`.

## 9. Retrieving and Transforming Values: Distinguishing "Equal" From "Has Data"

Two independent questions:

- **Presence:** `optional.isPresent()` (Java 8+) or `optional.isEmpty()` (Java 11+) answers whether a value exists.
- **Equality:** `optionalA.equals(optionalB)` answers whether two Optionals have the same value semantics.

When data is needed, prefer operations with an explicit empty-handling contract rather than calling `get()` by default:

```java
Optional<String> name = Optional.ofNullable(input);

// Choose a fallback value:
String displayed = name.orElse("Unknown");

// Compute the fallback only when Optional is empty:
String lazy = name.orElseGet(() -> expensiveFallback());

// Transform when value is present:
Optional<Integer> length = name.map(String::length);

// Act when data is present:
name.ifPresent(value -> System.out.println(value));
```

This snippet requires variable `input` and method `expensiveFallback()` provided by the application. **`orElse(x)` evaluates argument `x` before calling the method**, whereas `orElseGet(supplier)` runs the supplier only when Optional is empty. Both methods retrieve values; neither is used to test whether two Optionals are equal.

If `map` returns `null`, the result is `Optional.empty()`; with `flatMap`, the mapper must return a **non-null** `Optional`. Do not create `Optional<Optional<T>>` when the pipeline can return a single Optional via `flatMap`. When no data exists, `get()` throws `NoSuchElementException`; provide a fallback policy or throw a meaningful error via `orElseThrow(...)`.

## 10. Optional Equality and Business Equality Are Not Always Identical

`Optional.equals` is well defined, yet business rules sometimes require a comparison different from the inner type's `equals`.

For instance, usernames `"Alice"` and `"alice"` differ under `String.equals`. If business logic requires case-insensitive matching, **extract/normalize the values** intentionally instead of using `==` on Optionals:

```java
Optional<String> firstName = Optional.of("Alice");
Optional<String> secondName = Optional.of("alice");

boolean sameIgnoringCase =
    firstName.isPresent() && secondName.isPresent()
        && firstName.get().equalsIgnoreCase(secondName.get());
// true, because presence was checked before get().
```

This snippet runs inside a method once `Optional` is imported. However, comparing with `equalsIgnoreCase` **does not automatically** alter `Optional.equals`'s contract; if you need a case-insensitive business key, design a normalized key type with consistent `equals/hashCode` instead of scattering ad-hoc rules across call sites.

If the wrapped object is a multi-field DTO, decide **which field establishes business identity**. A `CustomerId` holding only an immutable identifier can serve as a better key than an entire DTO with mutable state.

## 11. Common Mistakes and Fixes

| Mistake | Problem | Fix |
| --- | --- | --- |
| `optA == optB` | Compares references, not content. | `optA.equals(optB)`. |
| `opt == Optional.empty()` | Relies on unpromised singleton. | `!opt.isPresent()` (Java 8) or `opt.isEmpty()` (Java 11+). |
| `synchronized(opt)` | Uses monitor of a value-based instance. | Separate lock with controlled identity. |
| `System.identityHashCode(opt)` | Hashes by identity, not by value. | `opt.hashCode()` when hashing by value. |
| `Optional.of(null)` | Throws `NullPointerException`. | `Optional.ofNullable(possiblyNull)` if null means absent. |
| `Optional<String> opt = null` | Loses absence modeling. | Return `Optional.empty()` when there is no result. |
| Assuming `Optional.of(dtoA).equals(Optional.of(dtoB))` is always `true` for "matching fields" | DTO may not override `equals`. | Implement `equals/hashCode` or compare business properties. |
| Mutating a mutable object used as a hash key | `hashCode` may change; map/set lookup breaks. | Immutable keys, clear ownership. |
| Comparing `OptionalInt` with `Optional<Integer>` | Two distinct object types. | Compare primitive values after presence checks if business logic requires. |
| Calling `get()` just to test empty | Throws exception when absent. | `isPresent/isEmpty` or handle via `map/orElse...`. |
| Using `Optional.isEmpty()` in code requiring Java 8 compatibility | `isEmpty` was introduced in Java 11. | `!isPresent()` for Java 8 code. |

### 11.1. Do Not Misuse "Value-Based" for Premature Optimization

Do not write logic assuming whether `Optional.of(...)` allocates an object on the heap; the Java API makes no allocation promises and JIT optimizations can evolve. If performance matters, measure with a proper benchmark. Do not turn `Optional` into a singleton cache or lock to "save objects". Use `Optional` when expressing **presence or absence of a single result**, and choose another structure when it models the domain better.

### 11.2. Optional Is Primarily for Return Values

`Optional` fits APIs such as:

```java
Optional<CustomerId> findCustomerIdByEmail(String email);
```

This is an illustrative method signature; `CustomerId` is the class from Section 7's example. It expresses that an email may not map to any customer.

Do not turn every field, constructor parameter, or collection into Optional by default. For example, `List<Optional<CustomerId>>` often overcomplicates a model if the data merely means a list of found customers; use it only when each positional slot carries "no value" semantics. `Optional` is a valid API choice, not a mechanical replacement for every nullable field.

## 12. Self-Check Knowledge Quiz

**Question 1.** Are two calls to `Optional.of("x")` guaranteed to return the exact same reference?

**Answer:** there is no guarantee. `equals` returns `true` due to equal string values; `==` is not an appropriate comparison criterion.

**Question 2.** Is `Optional.empty()` always a singleton?

**Answer:** the specification does not guarantee it. Check absence with `isPresent/isEmpty`, and compare results with `equals`.

**Question 3.** If `Optional.of(user1).equals(Optional.of(user2))` returns `false` even though both users share the same ID, what needs fixing?

**Answer:** check `equals` on the `User` type. If business rules require comparing by ID, implement equality properly or compare IDs directly; do not try fixing it by using `==` on Optionals.

**Question 4.** Why is having equal hashCodes for two Optionals insufficient to conclude the two Optionals are equal?

**Answer:** hash codes can collide. You must check `equals`.

**Question 5.** Why should `Optional` not be used as a monitor lock?

**Answer:** it is a value-based class, guaranteeing neither distinct object identity nor stable monitors for synchronization; identity-based behavior can be unpredictable or change across JVM versions.

**Question 6.** What does comparing `OptionalDouble.of(Double.NaN)` to another `OptionalDouble` holding `NaN` with `equals` yield?

**Answer:** `true` due to `Double.compare`. `OptionalDouble.of(-0.0)` compared to `OptionalDouble.of(+0.0)` returns `false`.

**Question 7.** Are two empty Optionals of types `Optional<String>` and `Optional<Integer>` equal under `equals`?

**Answer:** yes, if both are empty. That does not mean they are cross-assignable in Java or equivalent in business meaning.

## 13. Official References

The APIs and contracts in this lesson date from Java 8 or later releases as explicitly noted; they remain supported in modern Java:

- [`Optional<T>` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html): value-based class, `equals/hashCode` contract, `empty` not guaranteed singleton, `isPresent` and `isEmpty`.
- [Value-based classes — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/doc-files/ValueBased.html): identity characteristics and operations to avoid, including identity equality and synchronization.
- [`OptionalInt` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/OptionalInt.html): primitive `int` variant.
- [`OptionalLong` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/OptionalLong.html): primitive `long` variant.
- [`OptionalDouble` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/OptionalDouble.html): equality based on `Double.compare`.
- [`Double` — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Double.html): rules for `NaN`, `-0.0`, `+0.0`, and `Double.compare`.
