# `java.util.Objects` — Shared Utilities for Object Contracts in Java

## 1. What is `Objects` used for?

In Java, objects participate in several important contracts: **equality comparison**, **hash codes consistent with equality**, **string representation**, **accepting or rejecting `null`**, and **validating valid arguments**. Manually repeating these checks across many classes can introduce errors.

The **`java.util.Objects`** utility class, introduced in **Java 7**, provides `static` methods to express these common operations:

```java
import java.util.Objects;

boolean same = Objects.equals("A", "A");    // true
int hash = Objects.hash("A", 7);             // composite hash code
String name = Objects.toString(null, "?");   // "?"
String value = Objects.requireNonNull("ok"); // "ok"
```

These are **illustrative statements** placed within a corresponding method or context. In modern Java, `Objects` remains a useful utility and is not a legacy API. However, **not all methods of the class appeared at the same time in Java 7**: `isNull`/`nonNull` were added in Java 8; `requireNonNullElse`, `requireNonNullElseGet`, and the range-checking methods `checkIndex`/`checkFrom...` have been available since Java 9. The complete runnable examples in this lesson use **Java 17+**, with version compatibility noted alongside.

> `Objects` helps make the implementation and usage of object contracts **clearer**, rather than proving on its own that overriding `equals`, `hashCode`, or object immutability is correct. The class author remains responsible for the consistency of the contract.

## 2. `Objects.equals(a, b)` — null-safe equality comparison

### 2.1. Why not always call `a.equals(b)` directly?

Statement:

```java
String a = null;
String b = "hello";

// a.equals(b); // Throws NullPointerException.
boolean same = Objects.equals(a, b); // false
```

`Objects.equals(a, b)` handles `null` on both sides:

| `a` | `b` | Result of `Objects.equals(a, b)` |
| --- | --- | --- |
| `null` | `null` | `true` |
| `null` | non-`null` object | `false` |
| non-`null` object | `null` | `false` |
| Both reference the same object | Same reference | `true` |
| Two different objects | Both non-`null` | According to `a.equals(b)` |

Semantically, the calculation is close to:

```java
boolean same = (a == b) || (a != null && a.equals(b));
```

In the snippet above, `a` and `b` are variables already declared in the method context. **`Objects.equals` is not synonymous with `==`**: `==` on references checks whether two variables point to the same object, whereas `equals` can compare **logical values** defined by the class.

```java
String a = new String("same");
String b = new String("same");

System.out.println(a == b);              // false
System.out.println(Objects.equals(a, b)); // true
```

Here `new String(...)` is used intentionally to create two distinct objects for illustration; this is not how `String` should be created for general use.

### 2.2. `Objects.equals` cannot fix a broken `equals` implementation

If a class implements `equals` itself in a way that breaks **symmetry**, **transitivity**, or **consistency**, `Objects.equals(a,b)` still uses that implementation. In the case of two different references, the comparison calls `a.equals(b)` — meaning the result also depends on the **left-hand side**.

Therefore, do not conclude that replacing every `a.equals(b)` with `Objects.equals(a,b)` will automatically fix object contract bugs. It primarily solves **null-safety** and provides a consistent way to write the comparison.

## 3. The `equals` and `hashCode` contract: an inseparable pair

When a class has the concept of "two objects being equal by value", the two methods `equals` and `hashCode` must be compatible:

1. `equals` must satisfy **reflexivity**, **symmetry**, **transitivity**, and **consistency**; for any non-`null` object, `x.equals(null)` must be `false`.
2. **If `a.equals(b) == true`, then `a.hashCode() == b.hashCode()` must hold.**
3. Two objects **having the same hash code are not necessarily equal**; hash collisions are valid.
4. Values used for `equals`/`hashCode` should remain stable while the object is used as a key in a `HashMap` or an element in a `HashSet`. An object changing state after being added to a hash structure can cause lookup operations to behave erroneously.

`Objects` provides two distinct utilities:

```java
int one = Objects.hashCode(sku);
int many = Objects.hash(sku, label);
```

In the example, `sku` and `label` are two previously declared reference variables.

- **`Objects.hashCode(obj)`**: if `obj == null`, returns `0`; if non-`null`, returns `obj.hashCode()`.
- **`Objects.hash(values...)`**: generates **a composite hash code from multiple values**, based on hashing the array of passed arguments. It is suitable when `equals` examines multiple fields.

**Do not equate** `Objects.hashCode(x)` with `Objects.hash(x)`. The second method accepts **varargs**, so the way it combines values is not necessarily the same as `x.hashCode()`, even when only a single value is passed.

### 3.1. Template class implementing the contract properly

```java
import java.util.Objects;

final class Product {
    private final String sku;
    private final String label;

    Product(String sku, String label) {
        this.sku = Objects.requireNonNull(sku, "sku");
        this.label = label; // Allows null per class contract.
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Product p)) return false;
        return sku.equals(p.sku)
                && Objects.equals(label, p.label);
    }

    @Override
    public int hashCode() {
        return Objects.hash(sku, label);
    }
}
```

This is an **illustrative class** written for Java 17+ because it uses the `instanceof Product p` syntax. This approach ensures that `equals` and `hashCode` examine **the same set of fields**, `sku` and `label`.

- `sku` is guaranteed non-`null` thanks to `requireNonNull`, so `sku.equals(p.sku)` can be used.
- `label` is allowed to be `null`, so `Objects.equals(label,p.label)` avoids `NullPointerException`.
- `hashCode` uses `Objects.hash(sku,label)` matching the exact fields used for equality comparison.
- The `final` fields keep the references unchanged after initialization; `String` is also immutable, giving this object a stable hash key.

**Design note:** not every `Product` class should compare both `sku` and `label`. If business logic defines two products with the same `sku` as equal regardless of label, then **both `equals` and `hashCode`** need to use `sku` alone. What matters is **the same contract**, not a fixed set of fields for every class.

### 3.2. `record` classes and `Objects` utilities

With Java 16+, a `record` automatically generates `equals`, `hashCode`, and `toString` methods corresponding to the record components:

```java
record Point(int x, int y) {}
```

If you only need a simple data-holding value type, a record can reduce boilerplate code and avoid overriding mistakes. Even so, `Objects.requireNonNull` remains useful in a constructor or compact constructor when a record needs data constraints:

```java
record Customer(String id, String name) {
    Customer {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(name, "name");
    }
}
```

The record snippets above are **Java 17+** examples and are not part of Java 7 syntax. A record **does not automatically prevent** a reference field from pointing to a mutable object; deep immutability design still requires separate control.

## 4. `Objects.deepEquals(a, b)`: how is it different from `Objects.equals`?

Java arrays by default do not compare contents using the `equals` method inherited from `Object`; two newly created arrays with the same elements are still not equal according to `Objects.equals` if they are not the same reference.

```java
int[] x = {1, 2};
int[] y = {1, 2};

System.out.println(Objects.equals(x, y));     // false
System.out.println(Objects.deepEquals(x, y)); // true
```

`Objects.deepEquals` is used to compare array contents, including nested array levels (and comparing the appropriate primitive array types). If the two objects are not arrays, it uses value comparison equivalent to `equals`.

Example of a nested array with multiple types:

```java
Object[] left  = {new int[] {1, 2}, new String[] {"A", "B"}};
Object[] right = {new int[] {1, 2}, new String[] {"A", "B"}};

boolean shallow = Objects.equals(left, right);     // false
boolean deep = Objects.deepEquals(left, right);    // true
```

**Three points to remember:**

- `deepEquals` does not mean comparing "an entire object graph" across all properties. It handles **arrays** recursively; non-array element objects remain subject to the `equals` contract of their respective classes.
- If the data is a collection such as `List<String>`, `List.equals` already compares elements according to the collection's contract; `Objects.equals(listA,listB)` is usually sufficient.
- If a class uses **array contents** in `equals`, then `hashCode` must also hash accordingly **by contents**, for example `Arrays.hashCode(int[])` or `Arrays.deepHashCode(Object[])`, rather than using the identity hash of the array itself.

### The array pitfall with `Objects.hash`

`Objects.hash(Object... values)` uses the varargs mechanism. When passing **an array**, casting, overload resolution, and whether the array is treated as **a single object** or **multiple varargs arguments** will affect the result. Do not assume `Objects.hash(array)` is always a "deep hash" of the array.

Example when inspecting the contents of an `int[]` array:

```java
int[] numbers = {1, 2, 3};

int byContent = java.util.Arrays.hashCode(numbers);
int byIdentity = Objects.hashCode(numbers); // Based on the array's hashCode().
```

The two variables above **do not express the same hashing contract**. When implementing `equals` based on array contents, use the appropriate `Arrays.hashCode` or `Arrays.deepHashCode` methods. They are important complementary tools alongside `java.util.Objects`.

## 5. `requireNonNull`: checking input contracts and failing fast

In a constructor or API that does not accept a `null` parameter, the explicit check is:

```java
this.id = Objects.requireNonNull(id, "id");
```

If `id != null`, it returns **the `id` reference itself**; if `id == null`, it throws `NullPointerException` with the message `"id"`. This method makes input contract violations surface **right at the API boundary**, instead of throwing an error at a more distant location.

Common overloads:

| Method | Behavior when object is `null` | Since version |
| --- | --- | --- |
| `requireNonNull(obj)` | Throws `NullPointerException` | Java 7 |
| `requireNonNull(obj, "id")` | Throws `NullPointerException` with message | Java 7 |
| `requireNonNull(obj, () -> expensiveMessage())` | Generates message via `Supplier<String>` when needed | Java 8 |

Example with a *lazy message*:

```java
String value = Objects.requireNonNull(input,
        () -> "Missing input for request " + requestId);
```

This is an illustrative snippet inside a method with appropriate `input` and `requestId` variables. The supplier only needs to be evaluated when the object is `null`; thus it is useful when building the message is expensive. Do not construct messages containing tokens, passwords, or sensitive information just for debugging.

**When should you not use `requireNonNull`?** If `null` is a valid value according to the contract, do not throw `NullPointerException` just to "keep code clean". If input data is technically valid but violates a business rule (for example, negative age), an `IllegalArgumentException` or a specialized error type usually expresses the issue more clearly. `requireNonNull` **does not replace** all kinds of validation.

## 6. Default values on `null`: Java 9+

Java 9 added two convenience methods:

```java
String title = Objects.requireNonNullElse(inputTitle, "untitled");

String generated = Objects.requireNonNullElseGet(
        inputTitle,
        () -> loadDefaultTitle()
);
```

These are illustrative statements; `inputTitle` and `loadDefaultTitle()` need to be declared in the application.

- `requireNonNullElse(obj, fallback)`: if `obj` is non-`null`, returns it; if `obj` is `null`, returns `fallback`. **The returned value must not be `null`**; if the fallback needs to be used and is itself `null`, a `NullPointerException` is thrown.
- `requireNonNullElseGet(obj, supplier)`: if `obj` is non-`null`, returns it **without invoking the supplier**; if `obj == null`, calls `Supplier.get()` to obtain the fallback. The supplier used must be valid and must not return `null` when a value is needed.
- These two methods **establish a non-`null` result contract**; they are not exception-handling functions nor do they automatically check string semantics (an empty string is still non-`null`).

Comparison:

```java
String name = Objects.requireNonNullElse(null, "guest"); // "guest"
String lazy = Objects.requireNonNullElseGet(
        null, () -> "generated");                         // "generated"
```

**Minor performance pitfall:** in `requireNonNullElse(obj, computeFallback())`, Java evaluates **method arguments** before calling the method, so `computeFallback()` still runs even when `obj` is non-`null`. When the fallback value is expensive and should only be computed when needed, use `requireNonNullElseGet(obj, () -> computeFallback())`.

If you want to allow the fallback to be `null` per the contract, you can use the appropriate conditional operator:

```java
String result = inputTitle != null ? inputTitle : nullableDefault;
```

`Objects.requireNonNullElse` is **unsuitable** when the result is allowed to be `null`, because it requires the chosen value to exist.

## 7. `Objects.toString`: representing values when `null` is present

Two important overloads:

```java
String a = Objects.toString(null);            // "null"
String b = Objects.toString(null, "(missing)"); // "(missing)"
```

- `Objects.toString(obj)` returns the string `"null"` when `obj == null`; otherwise it uses `obj.toString()`.
- `Objects.toString(obj, nullDefault)` returns `nullDefault` if `obj == null`; otherwise it uses `obj.toString()`.
- Unlike `requireNonNullElse`, `nullDefault` in `Objects.toString(obj, nullDefault)` can be `null`; thus the result can also be `null`.

A common use is building messages:

```java
String displayed = Objects.toString(nickname, "(no nickname)");
```

This is an illustrative snippet with the variable `nickname`. **Do not treat `toString` as standard serialization**, a JSON encoder, or an automatic sensitive-data sanitization mechanism. A class's `toString()` implementation may change format, contain data that should not be logged, or even have bugs. When logging, include only permitted fields and keep messages understandable.

### Should `toString` be overridden alongside `equals` and `hashCode`?

The three methods serve different roles:

- `equals`: defines value-based equality.
- `hashCode`: maintains consistency with `equals` in hash tables.
- `toString`: creates a human-readable representation; it is **not required** to contain the exact same fields used in `equals`.

`Objects.toString` helps handle `null`, but **does not auto-generate** a complete `toString` implementation for your class. When writing `toString`, prioritize fields needed for diagnostics without exposing private information.

## 8. `Objects.compare(a, b, comparator)`: controlled order comparison

The method:

```java
int order = Objects.compare(a, b, comparator);
```

returns a negative number, 0, or a positive number according to the ordering relation. `comparator` must express an appropriate comparison rule for **pairs of objects with different references**; if `a == b` (including when both are `null`), `Objects.compare` returns `0` without calling `Comparator.compare`.

Java 17+ example:

```java
import java.util.Comparator;
import java.util.Objects;

boolean firstComesEarlier =
        Objects.compare("An", "Binh", Comparator.naturalOrder()) < 0;
```

This is an illustrative snippet inside a method. `firstComesEarlier` is `true` due to the lexicographical order of the two strings. You should not rely on the **absolute value** of the `compare` result; typically only the negative/0/positive sign is examined.

**Important note about `null`:** `Objects.compare` **does not automatically place `null` first or last**. If one reference is `null` and the other is not, the comparator is called and must handle this situation. For example:

```java
Comparator<String> nullableNames =
        Comparator.nullsFirst(Comparator.naturalOrder());

int result = Objects.compare(null, "An", nullableNames); // < 0
```

If the comparator does not support `null`, comparing with one side `null` may throw an exception. `Objects.compare` is useful when combining controlled comparison logic, but it does not replace the `Comparator` contract. The comparator should also be consistent with `equals` when used in structures requiring a compatible equality relation (such as `TreeSet`/`TreeMap`), unless otherwise intended.

## 9. `Objects.isNull` and `Objects.nonNull`: Java 8+

The methods:

```java
Objects.isNull(value);   // equivalent to checking value == null
Objects.nonNull(value);  // equivalent to checking value != null
```

perform no other "deep check". For direct checks, `value == null` is usually easier to read; these methods are especially suited as **method references** in functional APIs:

```java
import java.util.List;
import java.util.Objects;

List<String> raw = java.util.Arrays.asList("An", null, "Binh");

List<String> names = raw.stream()
        .filter(Objects::nonNull)
        .toList(); // Java 16+
```

This is an illustrative Java 17+ snippet. `names` contains `["An", "Binh"]`. `Stream.toList()` returns a list that does not support structural modification operations; it was added in Java 16. If the program needs a mutable `ArrayList`, it can use `collect(java.util.stream.Collectors.toCollection(java.util.ArrayList::new))`.

**Do not use `Objects::nonNull` in place of business validation.** It only filters out `null` values; empty strings, whitespace-only strings, invalid IDs, or malformed data can still pass through the filter.

## 10. Index and range checking: Java 9+

The following methods were added in Java 9 and are useful when writing APIs that manipulate arrays, buffers, or subranges of data structures:

| Method | Valid condition | Result if valid |
| --- | --- | --- |
| `Objects.checkIndex(index, length)` | `0 <= index < length` | Returns `index` |
| `Objects.checkFromToIndex(from, to, length)` | `0 <= from <= to <= length` | Returns `from` |
| `Objects.checkFromIndexSize(from, size, length)` | `from >= 0`, `size >= 0`, and `from + size <= length` (without integer overflow when evaluating the contract) | Returns `from` |

If invalid, they throw `IndexOutOfBoundsException`. The index `to` is an **exclusive upper bound** in `checkFromToIndex`, matching many Java APIs. An empty range (for example `from == to`) can still be valid.

```java
int valid = Objects.checkIndex(1, 3);         // 1
int from = Objects.checkFromToIndex(1, 3, 3); // 1
int start = Objects.checkFromIndexSize(1, 2, 3); // 1
```

These are illustrative statements inside a method. Use them when implementing range-checking logic yourself; if calling `list.get(i)` or `arraycopy` via standard APIs, those APIs usually have their own checks already. There is no need to add redundant `checkIndex` calls everywhere.

Index conditions do not inspect **element contents** and cannot validate IDs or business data lengths. Distinguish index checks from `null` checks and `equals`/`hashCode` contracts.

## 11. Standalone Java 17+ example: checking multiple contracts in one program

This example uses `Objects` where it provides clear value: enforcing `null` constraints upon object creation, value comparison, consistent hash codes, string representation, array handling, default values, ordering, and indices.

Create the file **`ObjectsContractDemo.java`**:

```java
import java.util.Comparator;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

public final class ObjectsContractDemo {
    static final class Product {
        private final String sku;
        private final String label;

        Product(String sku, String label) {
            this.sku = Objects.requireNonNull(sku, "sku");
            this.label = label;
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof Product p)) return false;
            return sku.equals(p.sku) && Objects.equals(label, p.label);
        }

        @Override
        public int hashCode() {
            return Objects.hash(sku, label);
        }

        @Override
        public String toString() {
            return "Product[sku=" + sku + ", label="
                    + Objects.toString(label, "(none)") + "]";
        }
    }

    public static void main(String[] args) {
        String a = new String("same");
        String b = new String("same");
        System.out.println("strings equal = " + Objects.equals(a, b));
        System.out.println("same reference = " + (a == b));
        System.out.println("nulls equal = " + Objects.equals(null, null));

        Object[] left = {new int[] {1, 2}, new String[] {"A", "B"}};
        Object[] right = {new int[] {1, 2}, new String[] {"A", "B"}};
        System.out.println("shallow arrays equal = "
                + Objects.equals(left, right));
        System.out.println("deep arrays equal = "
                + Objects.deepEquals(left, right));

        Product first = new Product("SKU-1", null);
        Product second = new Product("SKU-1", null);
        Set<Product> unique = new HashSet<>();
        unique.add(first);
        unique.add(second);

        System.out.println("products equal = " + first.equals(second));
        System.out.println("hash consistent = "
                + (first.hashCode() == second.hashCode()));
        System.out.println("set size = " + unique.size());
        System.out.println("display = " + first);

        System.out.println("default = "
                + Objects.requireNonNullElse(null, "untitled"));
        System.out.println("lazy = "
                + Objects.requireNonNullElseGet(null, () -> "generated"));
        System.out.println("compare less = "
                + (Objects.compare("An", "Binh",
                        Comparator.naturalOrder()) < 0));
        System.out.println("valid index = " + Objects.checkIndex(1, 3));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 -Xlint:all -Werror -encoding UTF-8 ObjectsContractDemo.java
java ObjectsContractDemo
```

**Exact stdout:**

```text
strings equal = true
same reference = false
nulls equal = true
shallow arrays equal = false
deep arrays equal = true
products equal = true
hash consistent = true
set size = 1
display = Product[sku=SKU-1, label=(none)]
default = untitled
lazy = generated
compare less = true
valid index = 1
```

**Reading the output:**

1. Two newly created `String` objects have equal values according to `equals` despite having different references.
2. `Objects.equals(null,null)` is `true`; this does not mean `null` is an object.
3. The two outer arrays are distinct, so `Objects.equals(left,right)` is `false`, whereas `deepEquals` compares the nested array contents and returns `true`.
4. Two products with the same `sku` and `label` are considered equal; `hashCode` is consistent so `HashSet` retains one element.
5. `Objects.toString(label,"(none)")` creates a safe message when `label == null`.
6. Both Java 9+ default-value calls return the expected result when the input is `null`; the second only runs the supplier when needed.
7. `Objects.compare` uses the comparator to determine order, while `checkIndex(1,3)` verifies the index lies within `[0,3)`.

Although the example uses `Java 17+` (with pattern matching `instanceof`), the core utilities of `Objects` such as `equals`, `deepEquals`, `hash`, `hashCode`, `compare`, `toString`, and `requireNonNull` have existed since Java 7. Only port snippets using newer APIs to older JDKs when the version actually supports them.

## 12. Choosing the right utility by intent

| You want to | Method to consider | Note |
| --- | --- | --- |
| Compare two potentially `null` references by value | `Objects.equals(a,b)` | Still depends on the class's `equals` contract |
| Compare arrays by content / nested structure | `Objects.deepEquals(a,b)` | Combine with compatible hashing when overriding |
| Get the hash of a potentially `null` object | `Objects.hashCode(obj)` | `null` gives `0` |
| Create a hash from multiple fields | `Objects.hash(a,b,c)` | Avoid confusing its semantics with array content hashing |
| Reject `null` at API boundaries | `Objects.requireNonNull(obj, "field")` | Throws `NullPointerException` |
| Provide a non-`null` default when input is `null` | `Objects.requireNonNullElse` / `ElseGet` | Java 9+; `ElseGet` supports lazy evaluation |
| Print a potentially `null` object | `Objects.toString(obj, "(missing)")` | Does not automatically sanitize sensitive content |
| Compare ordering via a comparator | `Objects.compare(a,b,cmp)` | Handle `null` with an appropriate comparator |
| Filter `null` elements in a Stream | `Objects::nonNull` | Java 8+ |
| Check index/range before access | `checkIndex`, `checkFromToIndex`, `checkFromIndexSize` | Java 9+; throws `IndexOutOfBoundsException` |

## 13. Common mistakes

| Mistake | Why it is wrong/dangerous | Right approach |
| --- | --- | --- |
| Treating `Objects.equals(a,b)` as `a == b` | Value comparison can differ from reference comparison | Use according to intent: value or identity |
| Thinking `Objects.equals` fixes a broken `equals` class | It still uses the class's implementation | Verify reflexivity, symmetry, transitivity, consistency |
| Overriding `equals` but forgetting `hashCode` | `HashSet`/`HashMap` can exhibit wrong lookup behavior | Keep the same field set and hashing contract |
| Assuming equal hash codes mean equal objects | Hash collisions are normal | Call `equals` to confirm |
| Mutating key fields after adding object to `HashMap` | Key can move to a different logical bucket | Prefer immutable keys |
| Calling `Objects.equals` on two distinct arrays with same content | Arrays compare by reference by default | Use `Objects.deepEquals` or corresponding `Arrays.equals` |
| Using `Objects.hashCode(array)` to hash array contents | Usually hashes based on the array object itself | Use `Arrays.hashCode`/`deepHashCode` |
| Confusing `Objects.hash(x)` with `Objects.hashCode(x)` | `hash` aggregates varargs, not necessarily equal to single-object hash | Choose the right method |
| Calling `requireNonNull` on a field where `null` is allowed | Silently alters the data contract | Only reject `null` when required |
| Thinking `requireNonNullElseGet` always calls the supplier | Supplier only runs when fallback is needed | Use for lazy default computation |
| Thinking `Objects.compare` handles `null` on two different sides automatically | Comparator is invoked when references differ | Choose `Comparator.nullsFirst/nullsLast` |
| Treating `Objects.toString` as safe serialization | Depends on the object's `toString` | Use an appropriate encoder/serializer and protect data |
| Using `Objects::nonNull` for business data validation | Only removes `null` | Combine with contract-based validation |
| Using `checkIndex` with an inclusive upper bound | Valid indices are `[0,length)` | Mind the half-open interval |
| Using Java 9 methods or Java 17 syntax on JDK 7 | Version incompatibility | Document the project's Java baseline clearly |

## 14. Exercises and answers

### Exercise 1 — Comparing `null`

Suppose `String a = null; String b = null;`. What does `Objects.equals(a,b)` return? Is `a.equals(b)` safe?

**Answer:** `Objects.equals(a,b)` is `true`. `a.equals(b)` throws `NullPointerException` because `a` is `null`.

### Exercise 2 — Hash contract

An `Order` class has `equals` based on `orderId` and `customerId`, while `hashCode` is based only on `orderId`. Is this necessarily wrong? When should it be changed?

**Answer:** It does not necessarily **violate the contract**: two equal objects will have the same `orderId`, so their hash codes are also the same. However, omitting `customerId` can increase collisions; using `Objects.hash(orderId,customerId)` distributes better in many situations. What matters is *mandatory consistency*, not that the hash must use every exact field of `equals`. Conversely, if `hashCode` depended on a field that could differ between two objects `equals` treats as equal, that would be a violation.

### Exercise 3 — Array comparison

```java
String[] a = {"A", "B"};
String[] b = {"A", "B"};
```

**Question:** What do `Objects.equals(a,b)` and `Objects.deepEquals(a,b)` return?

**Answer:** `false` and `true`, because the two arrays are separate objects, whereas `deepEquals` inspects contents.

### Exercise 4 — Distinguishing the two hash methods

Are `Objects.hashCode(null)` and `Objects.hash((Object) null)` always equal?

**Answer:** No. `Objects.hashCode(null)` is `0`; `Objects.hash((Object) null)` passes **a single `null` element into varargs** to hash the argument array, yielding `31` via the `Arrays.hashCode(Object[])` mechanism. This is a concrete example of why the two methods are not interchangeable.

### Exercise 5 — Index checking

Is `Objects.checkIndex(3,3)` valid? What about `Objects.checkFromToIndex(1,3,3)`?

**Answer:** `checkIndex(3,3)` throws `IndexOutOfBoundsException` because the maximum valid index is `2`; `checkFromToIndex(1,3,3)` is valid because the `to` bound is exclusive and is allowed to equal `length`.

### Exercise 6 — Lazy default

Does `Objects.requireNonNullElseGet("ready", () -> costlyCall())` call `costlyCall()`?

**Answer:** No, because the first value is non-`null`; the supplier does not need to run. This differs from passing the pre-evaluated result of `costlyCall()` into `requireNonNullElse`.

### Exercise 7 — Comparator and `null`

Is `Objects.compare(null, "An", Comparator.naturalOrder())` guaranteed to be safe?

**Answer:** No. The two references differ so the comparator is called; `naturalOrder` does not accept `null` in that way. To allow `null`, you can use `Comparator.nullsFirst(Comparator.naturalOrder())`.

### Exercise 8 — `Objects` or `Arrays`?

You need to write `equals` and `hashCode` for a class containing an `int[] data` field and want to compare **array contents**. Which pair of methods should you use?

**Answer:** `Arrays.equals(data, other.data)` paired with `Arrays.hashCode(data)` (handling `null` per the class contract). If there are multi-level object arrays needing deep comparison, consider `Arrays.deepEquals` and `Arrays.deepHashCode`. Do not use `Objects.hashCode(data)` to hash `int[]` contents.

## 15. Conclusion

`java.util.Objects` is a shared toolkit for **expressing object contracts concisely and consistently**: `equals` for null-safe comparison; `deepEquals` for arrays; `hashCode` and `hash` for hash codes; `requireNonNull` and default options for specifying inputs; `toString` for presentation; `compare` for using comparators; and `isNull`/`nonNull` plus range checks to support modern scenarios.

Choose **the right method for the right contract**, especially at the boundaries of **reference vs. value**, **array identity vs. array content**, **`hashCode` vs. `hash`**, and **valid `null` vs. rejected `null`**. Java 7 introduced the `Objects` class; the utilities added in Java 8/9 remain in active use in Java 17+ and modern Java releases.