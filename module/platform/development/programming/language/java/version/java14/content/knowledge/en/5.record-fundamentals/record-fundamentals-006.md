# Records: Generated `equals`, `hashCode`, and `toString` Methods

## 1. Objectives and Context

A record is used to describe **a named group of data**, where its components (*record components*) are declared directly in the header:

```java
record Product(String code, int quantity) {}
```

From this declaration alone, the compiler provides the canonical constructor, `private final` component fields, accessor methods `code()` and `quantity()`, along with three crucial methods:

- `equals(Object)`: checks that two record objects belong to the **same class** and have **all corresponding components equal**.
- `hashCode()`: computes a hash code from the components and maintains the “equal objects have the same hash code” contract.
- `toString()`: creates a human-readable string showing the record name, component names, and component values.

The difference compared to an ordinary class that does not override `equals` is: `Object.equals` defaults to checking **reference equality**, whereas a record's generated `equals` checks **the values of its constituent data**. Two independent `new Product("A01", 3)` objects can be equal.

Records were introduced in Java 14 as a preview feature and became a **standard feature in Java 16**. This lesson focuses on semantics **still applicable in Java 17+**, without needing preview flags or obsolete mechanisms.

## 2. Scope of Compiler-Provided Methods

Consider `record Point(int x, int y) {}`. One conceptual model for understanding its structure is a class with two immutable integer fields, a constructor accepting `x, y`, two accessors, and three methods using the data for comparison and display. **Do not treat this model as the literal Java source the compiler necessarily generates**: the exact bytecode and specific algorithms are determined by the compiler and JDK.

| Method | Signature Used | Data the Default Relies On |
| --- | --- | --- |
| `equals` | `public boolean equals(Object obj)` | Record type and **all component fields** |
| `hashCode` | `public int hashCode()` | **All component fields** |
| `toString` | `public String toString()` | Record name, names and representations of **all component fields** |

A record may declare one or more of the above methods explicitly; in that case, the compiler does not generate a default implementation for the explicitly declared method. `static` members and other helper methods **do not become components** and do not directly participate in the default algorithms.

Even though a record provides accessors such as `x()` and `y()`, **the generated methods read the component field values directly** for comparison, hashing, and formatting. They do not call overridden accessors. This matters if an accessor is customized to return a transformed value.

## 3. `equals(Object)`: Matching Exact Class and Component Values

### 3.1. General Conditions

For two objects `a` and `b`, the generated `equals` returns `true` when:

1. `b` belongs to **the exact same record class** as `a` (not merely the same data shape).
2. Each corresponding component has an equal value according to the rules of **that component's type**.

Example:

```java
record Point(int x, int y) {}
record Position(int x, int y) {}

Point p1 = new Point(1, 2);
Point p2 = new Point(1, 2);
Point p3 = new Point(1, 3);

boolean a = p1 == p2;                      // false: different references
boolean b = p1.equals(p2);                 // true: same values
boolean c = p1.equals(p3);                 // false: y differs
boolean d = p1.equals(new Position(1, 2)); // false: different record class
boolean e = p1.equals(null);               // false
```

Records are implicitly `final`, so no subclass can add components to alter default comparison. If a record has **no components**, every instance of that same empty record class is equal under the generated `equals`.

### 3.2. Primitives, References, and Floating-Point Numbers

| Component Type | How Equality Is Checked | Notes |
| --- | --- | --- |
| `int`, `long`, `boolean`, `char`, other primitives | Equivalent to comparing via the corresponding wrapper class's `compare` method | Equal if same value |
| `float`, `double` | According to `Float.compare` or `Double.compare` | Two `NaN` values are equal; `+0.0` and `-0.0` are not equal |
| `String`, `List`, another record, or references in general | Equivalent to `Objects.equals(a, b)` | Two `null`s are equal; otherwise delegates to the reference type's `equals` |
| Arrays `int[]`, `String[]`, … | Uses the array's default `equals`, i.e., **array reference equality** | Two distinct arrays with identical elements are still not equal |

Example with floating-point numbers:

```java
record Measurement(double value) {}

boolean sameNaN = new Measurement(Double.NaN)
        .equals(new Measurement(Double.NaN)); // true
boolean sameZeros = new Measurement(+0.0)
        .equals(new Measurement(-0.0));       // false
```

Do not replace floating-point rules by writing `a.value() == b.value()`: for `NaN` and signed zeros, the `==` operator produces different results from a record's default `equals`.

With `record Customer(String name) {}`, two objects holding `null` in `name` can still be equal. The constructor does not reject `null` automatically, so to enforce a valid name you must validate input. For `String`, `equals` compares **character contents**, without requiring the two fields to point to the same `String` object.

**Arrays are the easiest pitfall.** Records do not automatically use `Arrays.equals` or `Arrays.deepEquals` to compare array elements. By contrast, a `List` component uses `List.equals`, which compares elements in order. Thus, a record's “by value” behavior still depends on how each component defines `equals`.

## 4. `hashCode()` and Its Relationship with `equals`

The generated `hashCode` combines hash information from the components. Key contract:

> If `a.equals(b)` returns `true`, then `a.hashCode() == b.hashCode()` must return `true`.

The converse is **not guaranteed**: two unequal objects may still share the same hash code. `HashMap` and `HashSet` use hash codes to locate lookup buckets and then use `equals` to determine equal keys/elements.

Things you **must not assume**:

- No single fixed formula such as `Objects.hash(component1, component2)` is guaranteed across all JDKs.
- Do not assert a specific hardcoded hash code value for a record and expect it to remain invariant across versions or runs.
- `hashCode` is not a persistent identifier, a checksum for network transmission, or a cryptographic hash function.
- If data affecting `equals/hashCode` mutates after an object has been placed in a `HashSet` or used as a `HashMap` key, lookups may fail unexpectedly.

If you manually override `equals` to ignore a component while keeping the default `hashCode` based on **all** components, you can break the contract. If you change equality semantics, you must evaluate and implement a matching hash code.

## 5. `toString()`: Convenient for Debugging, Not a Serialization Format

Given:

```java
record Point(int x, int y) {}
System.out.println(new Point(4, 7));
```

A common output is:

```text
Point[x=4, y=7]
```

When printing an object, Java invokes `toString()`. The default implementation includes the record class name and each component's name and representation, making state easier to read than `Object`'s generic reference string.

**Important limitation:** the specification defines what information is represented, **not an exact syntax guarantee**, separator characters, or whitespace in the string. Do not parse `toString` strings to extract values, and do not use them as JSON/CSV or an inter-service contract. For data exchange, use a dedicated, tested format.

`toString` uses each component's representation. An array may render as `[I@...` because an array's `toString` is inherited from `Object` and does not list elements automatically. If components contain secrets or personal data, printing the record can leak them into logs; choose data structures carefully or override `toString` when needed.

## 6. Standalone Runnable Example on Java 17+

Save **`RecordGeneratedMethodsDemo.java`** with the complete contents below:

```java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public class RecordGeneratedMethodsDemo {
    record Product(String code, int quantity) {}
    record Numbers(int[] values) {}
    record Measurement(double value) {}

    public static void main(String[] args) {
        Product first = new Product("A01", 3);
        Product second = new Product(new String("A01"), 3);
        Product changed = new Product("A01", 5);

        System.out.println("sameReference=" + (first == second));
        System.out.println("sameComponents=" + first.equals(second));
        System.out.println("differentQuantity=" + first.equals(changed));
        System.out.println("equalHash=" +
                (first.hashCode() == second.hashCode()));

        Set<Product> distinct = new HashSet<>(
                List.of(first, second, changed));
        System.out.println("uniqueProducts=" + distinct.size());

        String description = first.toString();
        System.out.println("toStringContainsComponents=" +
                (description.contains("code") &&
                 description.contains("A01") &&
                 description.contains("quantity")));

        Numbers arrayA = new Numbers(new int[] {1, 2});
        Numbers arrayB = new Numbers(new int[] {1, 2});
        System.out.println("separateArraysEqual=" +
                arrayA.equals(arrayB));

        System.out.println("nanEqual=" +
                new Measurement(Double.NaN)
                        .equals(new Measurement(Double.NaN)));
        System.out.println("signedZeroEqual=" +
                new Measurement(+0.0)
                        .equals(new Measurement(-0.0)));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac RecordGeneratedMethodsDemo.java
java RecordGeneratedMethodsDemo
```

Output:

```text
sameReference=false
sameComponents=true
differentQuantity=false
equalHash=true
uniqueProducts=2
toStringContainsComponents=true
separateArraysEqual=false
nanEqual=true
signedZeroEqual=false
```

The output lines verify properties guaranteed by the language contract, without printing a specific hash number or assuming the full `toString` format. Explanation:

1. `first == second` is false because the two objects have different references; `equals` is true because code and quantity match.
2. `new String("A01")` creates a separate string object whose contents equal `"A01"`; the record's default uses content comparison appropriately.
3. `changed` differs in `quantity` so it does not equal `first`. `HashSet` holds two distinct elements.
4. Two equal records have the same hash code; the `toString` string contains component names and values.
5. Two separate `int[]` arrays contain the same `{1, 2}`, yet `Numbers.equals` defaults to `false`.
6. `NaN` is considered equal in floating-point components; `+0.0` and `-0.0` are unequal under record semantics.

## 7. Shallow Immutability: Reference Components Can Still Mutate

A record's component fields are `final`, yet a reference value can point to a **mutable object**. Illustrative snippet (not a complete program):

```java
record Cart(String owner, List<String> items) {}

List<String> source = new java.util.ArrayList<>();
source.add("book");
Cart cart = new Cart("Lan", source);

int before = cart.hashCode();
source.add("pen");
int after = cart.hashCode();
```

`Cart` keeps the same `items` reference while the `List` contents change. Because `List.hashCode` depends on its elements, modifying contents can alter `Cart`'s hash code. If `Cart` is used as a `HashMap` key, lookups may no longer behave as expected.

For `List<String>`, a practical approach is creating an **unmodifiable copy** right inside the compact constructor:

```java
record Cart(String owner, List<String> items) {
    Cart {
        items = List.copyOf(items);
    }
}
```

`List.copyOf` isolates the stored list from the mutable source list. Note: this is only a shallow copy at the list level; mutable reference elements inside still need domain-specific handling. `List.copyOf` also rejects `null` elements.

### Why Do Arrays Need Special Handling?

Declaring `record Numbers(int[] values) {}` **does not** copy the array, deeply compare elements, or pretty-print the array. If the requirement is “equal values when holding the same sequence of numbers,” design a type that truly represents that value. Below is a standalone record declaration (save in a file with `import java.util.Arrays;`):

```java
import java.util.Arrays;

record IntVector(int[] values) {
    IntVector {
        values = values.clone();
    }

    @Override
    public int[] values() {
        return values.clone();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof IntVector vector
                && Arrays.equals(values, vector.values);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(values);
    }

    @Override
    public String toString() {
        return "IntVector[values=" + Arrays.toString(values) + "]";
    }
}
```

- The constructor clones the input array so callers cannot mutate the internally stored state.
- The accessor returns a clone, avoiding handing out write access to the internal array.
- `Arrays.equals` and `Arrays.hashCode` both operate on `int[]` elements, preserving contract compatibility.
- `Arrays.toString` provides a clear element representation. This snippet applies to **one-dimensional `int[]` arrays**; nested arrays require deliberate semantic choices.

This customization is necessary only when you genuinely want an array to have **value semantics**. In many problems, immutable components or an immutable `List` require less code and are safer.

## 8. When to Keep Defaults vs. Customize?

### 8.1. Prefer Keeping Generated Methods

If **all components** belong to the value being compared, and the components have suitable `equals/hashCode`, the defaults are usually the best choice:

```java
record Coordinate(int x, int y) {}
record OrderKey(String storeId, String orderId) {}
```

For stable data, records are good candidates for values passed between methods and keys in collections.

### 8.2. Normalize Before Storing Values in a Record

If business rules require trimming leading/trailing whitespace on a code, normalize in the constructor so you don't have to rewrite the three methods:

```java
record ProductCode(String value) {
    ProductCode {
        value = java.util.Objects.requireNonNull(value).trim();
    }
}
```

`new ProductCode(" A01 ")` and `new ProductCode("A01")` become equal objects because their stored component is identical. Normalize only when business rules call for it; do not arbitrarily strip spaces or change case when they are significant.

### 8.3. Override `toString` to Avoid Printing Sensitive Data

```java
record LoginContext(String username, String accessToken) {
    @Override
    public String toString() {
        return "LoginContext[username=" + username
                + ", accessToken=***]";
    }
}
```

`toString` is customized so it does not print the token. Without overriding `equals` or `hashCode`, the other two methods are still generated from **both `username` and `accessToken`**. This example only addresses string representation; other data-leakage vectors still need proper management.

### 8.4. Customizing `equals/hashCode` Must Preserve Contracts

If you want to change how value identity works, consider all of the following together:

- `equals` must be reflexive, symmetric, transitive, consistent, and return `false` for `null`.
- If `a.equals(b)` is true, both hash codes **must be equal**. Customizing equality without customizing hashing accordingly easily breaks the contract.
- Record-specific invariant: creating a copy using `r`'s accessors, i.e., `new R(r.c1(), r.c2(), ...)`, must satisfy `r.equals(copy)`. Writing an accessor that returns data different from the stored value can violate this invariant.
- A custom `toString` should be meaningful to humans, but do not use this string as a stable API format.

In most cases, **changing component types, normalizing, or defensive copying** is easier to reason about than rewriting equality logic manually.

## 9. Common Mistakes

| Misconception or Mistake | Cause | How to Handle |
| --- | --- | --- |
| Using `==` to compare two separate records | `==` compares references | Use `equals` when comparing values |
| Thinking records deeply compare all array elements | Arrays use `Object.equals` (reference equality) | Choose an appropriate value type or use consistent `Arrays.equals/hashCode` |
| Putting a record containing a mutable `List` into a `HashSet` and then modifying the list | Hash code and equality can change | Defensively copy; keep component state stable |
| Overriding `equals` while keeping an incompatible default hash code | Breaks the `hashCode` contract | Align both or redesign the record structure |
| Asserting a hash code equals a hardcoded number | Hash algorithms are not fixed by specification | Test only guaranteed relationships |
| Reading values by parsing `toString` | String format has no stability guarantee | Use accessors or an explicit data-exchange format |
| Logging records containing secrets | `toString` may print all components | Redact data before logging or customize `toString` |
| Assuming a custom accessor drives default `equals` | Generated defaults read component fields directly | Keep accessors and the copy invariant consistent |

## 10. Self-Check

1. Are two independent `new Point(1, 2)` objects equal? **Yes**, when `Point` is the same record declared `(int x, int y)` and you call `equals`. They are not the same reference under `==`.
2. Can two different objects have the same `hashCode`? **Yes**; equal hash codes are not proof that two objects are equal.
3. Does `record Tag(String[] values) {}` compare each string inside the array? **No**. Arrays default to reference equality; a different solution is required to compare elements.
4. Why might `record Holder(List<String> v) {}` not be immutable? Because the reference `v` cannot be reassigned, yet the contents of the source list can still be modified.
5. Can `toString` be used to extract data by splitting on commas? **You should not**; the representation is not guaranteed to be a stable machine-readable format.
6. Should you write a custom `equals` ignoring `quantity` while keeping the default `hashCode` of `record Product(String code, int quantity)`? **No**: the default hash code still depends on `quantity`, which can violate the new equality definition.

## 11. Summary and Reference Sources

**Key Takeaway:** the three generated methods express **a record's value identity in terms of its components**. `equals` checks the class and components; `hashCode` upholds the contract with `equals`; `toString` provides convenient data inspection. Choose components carefully, control mutability of reference data, and watch out for arrays and sensitive information.

Official sources:

- [Java SE 17 — Record Classes](https://docs.oracle.com/en/java/javase/17/language/records.html): auto-generated members and explicit declarations.
- [Java Language Specification `8.10.3 — Record Members`](https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html#jls-8.10.3): exact rules for `equals`, `hashCode`, `toString`.
- [Java SE 17 `java.lang.Record` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Record.html): contract and implementation detail limitations.
- [OpenJDK JEP 395 — Records](https://openjdk.org/jeps/395): records finalized in Java 16.