# Record `equals` Contract by Record Type and Per Component

## 1. Which Components Define a Record's Value?

A record declares the set of data that constitutes its value directly in its header:

```java
record Product(String code, int quantity) {}
```

Here, `code` and `quantity` are two **record components**. Java automatically provides the accessor methods `code()`, `quantity()`, the canonical constructor, and, unless declared explicitly by the developer, the `equals(Object)` method.

Key point: **a record's generated `equals` compares the values of all components**, rather than only comparing references like the default `Object.equals` in an ordinary class. Thus, two independently instantiated records of the same record type with the same contents are considered equal.

```java
Product a = new Product("P01", 3);
Product b = new Product("P01", 3);

boolean sameReference = a == b;      // false
boolean sameValue = a.equals(b);     // true
```

**Version scope:** Records were introduced as a preview feature in Java 14 and became a standard feature in Java 16. This lesson presents the **standardized contract still applicable in Java 17+**, without relying on preview syntax or deprecated behavior.

## 2. General Contract of Record-Generated `equals`

For a record `R` with components `c1, c2, ..., cn`, the result of `a.equals(b)` can be stated as follows:

1. If `b` is `null`, return `false`.
2. If `b` is not an instance of the **exact same runtime record class** as `a`, return `false`.
3. If `a` and `b` belong to the same record class, compare each pair of **corresponding component fields** according to the rule for that component's type.
4. Return `true` only if **all** components are equal.

A record is implicitly `final` in the Java language, so it cannot be subclassed to add extra components that could participate in equality comparisons.

Example with two records having the same structure but different type names:

```java
record ProductId(String value) {}
record CustomerId(String value) {}

ProductId p1 = new ProductId("42");
ProductId p2 = new ProductId("42");
CustomerId c = new CustomerId("42");

boolean a = p1.equals(p2); // true
boolean b = p1.equals(c);  // false: different record classes
boolean d = p1.equals(null); // false
```

Two records with identical component names, types, and data are **not equal** if they are two distinct record classes. This is a useful property for preventing accidental mixing of values from different business domains, such as `ProductId` and `CustomerId`.

A special case: `record Marker() {}` has **no components**. Every object of class `Marker` is considered equal under the default `equals`, because there are no components that could differ to make the result false.

## 3. How Each Component Is Compared by Type

The contract does not require all components to be primitive or immutable types. Java applies different comparison rules depending on the component field's type.

| Component type | Equivalence rule of generated `equals` | Practical consequence |
| --- | --- | --- |
| `byte`, `short`, `int`, `long`, `char`, `boolean` | Result of `compare` on the corresponding primitive wrapper class equals `0` | Equal primitive values are equal |
| `float` | Equivalent to `Float.compare(a, b) == 0` | Two `NaN` values are equal; `+0.0f` differs from `-0.0f` |
| `double` | Equivalent to `Double.compare(a, b) == 0` | Two `NaN` values are equal; `+0.0` differs from `-0.0` |
| `String` | Equivalent to `Objects.equals(a, b)` | Compares string contents, including `null` cases |
| Other reference types, e.g., `List`, nested records | Equivalent to `Objects.equals(a, b)` | Follows the `equals` provided by the component type |
| Arrays such as `int[]`, `String[]` | Equivalent to `Objects.equals(a, b)`, but arrays do not override `Object.equals` | **Compares array references**, does not deep-compare elements |

These are **equivalent semantics** per the specification; do not assume the JDK literally calls each `compare` or `Objects.equals` method in a fixed order. The generated `equals` may use another optimized implementation as long as it yields equivalent results.

### 3.1. Primitive Types and Floating-Point Edge Cases

For integers, characters, and `boolean`, the result matches the intuitive "equal values" meaning. For floating-point numbers, the `==` operator is **not** the equivalence check used by default records:

```java
record Temperature(double value) {}

boolean nanEqual = new Temperature(Double.NaN)
        .equals(new Temperature(Double.NaN)); // true

boolean signedZeroEqual = new Temperature(+0.0)
        .equals(new Temperature(-0.0));       // false
```

Reason:

- Under `double`'s `==` operator, `Double.NaN == Double.NaN` is `false`. Under `Double.compare`, two `NaN` values are treated as equal to preserve the `equals` contract.
- Under `double`'s `==` operator, `+0.0 == -0.0` is `true`. Under `Double.compare`, two differently signed zero representations are **not equal**.
- The same applies to `float` via `Float.compare`.

Therefore, when explicitly overriding `equals` for a record containing `float` or `double`, do not replace it with `==` without evaluating the impact on reflexivity and the `hashCode` contract.

### 3.2. Reference Types and `null`

For reference types, component comparison is equivalent to `Objects.equals(left, right)`:

- Both `null` → equal.
- One `null`, the other non-`null` → not equal.
- Both non-`null` → delegates to the component object's own `equals`, such as `String.equals` or `List.equals`.

Example:

```java
record User(String name, String nickname) {}

User a = new User(new String("Lan"), null);
User b = new User("Lan", null);
User c = new User("Lan", "L");

boolean ab = a.equals(b); // true
boolean ac = a.equals(c); // false
```

`String` values can compare equal by content even when two variables refer to distinct `String` objects. Whether a reference component allows `null` depends on the data constraints you design; records **do not forbid `null` automatically**.

### 3.3. Arrays and Lists: Both Hold Elements, Compared Differently

```java
record ArrayHolder(int[] values) {}
record ListHolder(java.util.List<Integer> values) {}

ArrayHolder a = new ArrayHolder(new int[] {1, 2});
ArrayHolder b = new ArrayHolder(new int[] {1, 2});

ListHolder c = new ListHolder(java.util.List.of(1, 2));
ListHolder d = new ListHolder(java.util.List.of(1, 2));

boolean arraysEqual = a.equals(b); // false
boolean listsEqual = c.equals(d);  // true
```

Two separate `new int[] {1, 2}` arrays have identical elements but **different references**; a default record does not call `Arrays.equals`. Conversely, `List.equals` determines equality by comparing corresponding elements in order, so the two lists above are equal.

If two records hold the **exact same array object**, the array components are considered equal. Distinguish "same reference" from "same contents."

In short, saying "records compare by value" means they **delegate to each reference component's `equals`**, rather than performing automatic deep comparison on arbitrary data structures.

## 4. Complete Java 17+ Program: Verifying the Contract Programmatically

Save as **`RecordEqualityDemo.java`**:

```java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public class RecordEqualityDemo {

    record Product(String code, int quantity, String note) {}
    record OtherProduct(String code, int quantity, String note) {}
    record Temperature(double value) {}
    record ArrayHolder(int[] values) {}
    record ListHolder(List<Integer> values) {}
    record Marker() {}

    public static void main(String[] args) {
        Product p1 = new Product("A01", 2, null);
        Product p2 = new Product(new String("A01"), 2, null);
        Product p3 = new Product("A01", 3, null);

        System.out.println("sameReference=" + (p1 == p2));
        System.out.println("sameRecordValue=" + p1.equals(p2));
        System.out.println("differentComponent=" + p1.equals(p3));
        System.out.println("nullArgument=" + p1.equals(null));
        System.out.println("differentRecordType=" +
                p1.equals(new OtherProduct("A01", 2, null)));

        Product copy = new Product(p1.code(), p1.quantity(), p1.note());
        System.out.println("copyEqual=" + p1.equals(copy));
        System.out.println("hashContract=" +
                (p1.hashCode() == p2.hashCode()));

        Set<Product> products = new HashSet<>(
                List.of(p1, p2, p3));
        System.out.println("setSize=" + products.size());

        ArrayHolder a1 = new ArrayHolder(new int[] {1, 2});
        ArrayHolder a2 = new ArrayHolder(new int[] {1, 2});
        System.out.println("distinctArraysEqual=" + a1.equals(a2));

        int[] shared = {1, 2};
        System.out.println("sharedArrayEqual=" +
                new ArrayHolder(shared).equals(new ArrayHolder(shared)));

        ListHolder l1 = new ListHolder(List.of(1, 2));
        ListHolder l2 = new ListHolder(List.of(1, 2));
        System.out.println("listsEqual=" + l1.equals(l2));

        System.out.println("nanEqual=" +
                new Temperature(Double.NaN)
                        .equals(new Temperature(Double.NaN)));
        System.out.println("signedZeroEqual=" +
                new Temperature(+0.0).equals(new Temperature(-0.0)));
        System.out.println("emptyRecordEqual=" +
                new Marker().equals(new Marker()));
    }
}
```

Compile and run on JDK 17 or newer:

```bash
javac RecordEqualityDemo.java
java RecordEqualityDemo
```

Expected output:

```text
sameReference=false
sameRecordValue=true
differentComponent=false
nullArgument=false
differentRecordType=false
copyEqual=true
hashContract=true
setSize=2
distinctArraysEqual=false
sharedArrayEqual=true
listsEqual=true
nanEqual=true
signedZeroEqual=false
emptyRecordEqual=true
```

Reading the output by group:

1. `p1` and `p2` are distinct instances so `==` returns `false`, yet they share class `Product` and all components are equal (including `note = null`), so `equals` returns `true`.
2. `p3` has `quantity = 3` instead of `quantity = 2`; **one differing component** is enough to make the records unequal.
3. `OtherProduct` has the same header components as `Product`, but is a **different record type**, so `equals` returns `false`.
4. `copy`, reconstructed from `p1`'s accessors, equals `p1`; this is also an important record invariant.
5. `p1` and `p2` must share the same hash code because they are equal; `HashSet` retains two distinct values corresponding to `p1/p2` and `p3`.
6. Two newly created arrays have distinct references and are not equal; two records pointing to `shared` are equal; two immutable `List`s with equal elements are equal.
7. Floating-point components handle `NaN` and signed zero via `Double.compare`; the zero-component record `Marker` considers any two instances of the same class equal.

No line depends on specific numeric `hashCode` values or `toString` formatting, because those details are unnecessary to verify the `equals` contract.

## 5. Two Contracts to Check When Customizing `equals`

A record can still declare an explicit `equals(Object)` method. However, before doing so, you must understand two sets of rules.

### 5.1. General Contract of `Object.equals`

A valid equality relation must preserve:

- **Reflexivity:** `x.equals(x)` is `true` when `x` is non-`null`.
- **Symmetry:** `x.equals(y)` and `y.equals(x)` return the same result.
- **Transitivity:** if `x` equals `y` and `y` equals `z`, then `x` equals `z`.
- **Consistency:** as long as the data used in comparison does not change, repeated calls return consistent results.
- **Non-nullity:** `x.equals(null)` is always `false`.

Default records are designed to satisfy these rules **provided their components implement `equals` properly and their data is not mutated unexpectedly**.

### 5.2. Contract with `hashCode`

If `x.equals(y)` is `true`, then **it is mandatory** that `x.hashCode() == y.hashCode()`. The converse is not required: two unequal objects may share a hash code.

A record's synthesized `hashCode` is derived from **all** components. If you override `equals` to ignore a component while leaving the default `hashCode` combining all components, two records may compare equal yet produce different hash codes. That violates the contract and causes bugs when used as `HashMap` keys or `HashSet` elements.

**Principle:** if you genuinely need a custom equality definition, review and override `hashCode` accordingly; a simpler option is often to restructure the record so its component set matches the exact value to be represented.

### 5.3. Record Copy Invariant

Alongside the general contract, `java.lang.Record` requires a record to respect an invariant: for a record `R` with accessors `c1(), ..., cn()`, when creating:

```java
R copied = new R(original.c1(), original.c2(), /* ... */);
```

`original.equals(copied)` must be `true`, assuming the record type is properly designed and no data mutates between the two operations. The snippet above is **general notation**, not a complete Java class that compiles verbatim.

Avoid writing accessors that return data **different** from the data stored in the field in a way that prevents a record reconstructed from accessors from equaling the original. Bad example (illustrative only):

```java
record Clamped(int value) {
    @Override
    public int value() {
        return Math.min(value, 100);
    }
}
```

With `Clamped original = new Clamped(200)`, `original.value()` returns `100`, while the default `equals` reads the internal field `200`. Thus `new Clamped(original.value())` creates a record storing `100` that **is not equal** to `original` — violating the copy invariant.

If business logic truly requires capping the value at `100`, normalize it right inside the constructor:

```java
record Clamped(int value) {
    Clamped {
        value = Math.min(value, 100);
    }
}
```

Then the stored field is `100` and the default accessor returns `100`; copying through accessors preserves the exact value. This approach is typically clearer and less error-prone than overriding `equals`.

## 6. Shallow Immutability: Component Data Can Still Mutate

Record fields are `final`, so the field references cannot be reassigned, but the objects those fields point to can still be mutated. This directly affects the consistency of `equals` and `hashCode`.

Illustrative snippet inside a method (not a standalone program):

```java
record Team(List<String> members) {}

List<String> names = new java.util.ArrayList<>();
names.add("Lan");

Team team = new Team(names);
Team expected = new Team(List.of("Lan"));

boolean before = team.equals(expected); // true

names.add("Mai");
boolean after = team.equals(expected);  // false
```

Two records can flip from equal to unequal simply because the referenced internal list was mutated, even though the record's `members` field itself is `final`. For records used as keys in `HashMap` or `HashSet`, mutating a component can also change the hash code and break lookups.

For a `List` of immutable elements such as `String`, one approach is defensive copying in the constructor:

```java
record Team(List<String> members) {
    Team {
        members = List.copyOf(members);
    }
}
```

`List.copyOf` creates an unmodifiable list detached from the mutable source list; this is a **shallow copy** and does not automatically protect elements if they are mutable objects. `List.copyOf` also does not accept `null` elements.

### 6.1. What If Equality by Array Contents Is Needed?

By default, `record Bytes(byte[] data) {}` compares arrays by reference. If "same sequence of bytes" is the required value meaning, additional design is needed. The following example copies the array in both constructor and accessor and customizes `equals` consistently with `hashCode`:

```java
import java.util.Arrays;

record Bytes(byte[] data) {
    Bytes {
        data = data.clone();
    }

    @Override
    public byte[] data() {
        return data.clone();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof Bytes b
                && Arrays.equals(data, b.data);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(data);
    }
}
```

This is a **standalone record type** that can be placed in a file `Bytes.java` alongside the `import`. `Arrays.equals(byte[], byte[])` compares element contents; `Arrays.hashCode(byte[])` computes a compatible hash code; two distinct array instances containing the same bytes are considered equal. Copying on input and on read prevents external mutation of the internal array.

If you only override the accessor to return `data.clone()` while keeping the default `equals` based on **array reference**, reconstructing the record from accessors easily breaks the record's copy invariant. When choosing an array as a record component, design **both comparison semantics and mutation boundaries**.

## 7. Common Misconceptions

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| "Two records with the same structure are equal" | `equals` requires the **exact same record class** | Check same type first, then compare components |
| "Records always compare all references with `==`" | `String`, `List`, and nested records use their own `equals` | References use `Objects.equals`-equivalent semantics |
| "Records deep-compare array elements" | Arrays do not override `Object.equals` | Needs `Arrays.equals` or a suitable value type |
| "All floating-point numbers equal under `==` are equal" | `Double.compare` distinguishes `+0.0` / `-0.0` | Check wrapper `compare` rules |
| "Two `NaN` values cannot be equal" | `Double.compare(NaN, NaN) == 0` | Default records treat `NaN` values as equal |
| "You can omit a component in `equals` without touching `hashCode`" | Two equal objects might hash differently | Keep the `equals/hashCode` contract synchronized |
| "A `final` field guarantees everything inside is immutable" | Referenced objects can still be mutable | Control and copy mutable components |
| "Custom accessors are called by default `equals`" | Generated `equals` reads component fields directly, not accessors | Avoid accessors that break the copy invariant |

## 8. Self-Check Exercises

**Exercise 1.** Given `record Code(String text) {}`, compare `new Code(new String("abc"))` with `new Code("abc")` using `equals`. **Result: `true`**, because they share the same record type and `String.equals` compares contents.

**Exercise 2.** Given `record Pair(int x, int y) {}`, compare `new Pair(2, 4)` with `new Pair(2, 5)`. **Result: `false`**, because one differing component is enough.

**Exercise 3.** Given `record A(int value) {}` and `record B(int value) {}`, `new A(1).equals(new B(1))` is **`false`** despite having the same data, due to different record classes.

**Exercise 4.** Given `record Data(int[] values) {}`, compare two `Data` instances containing two newly created `{1, 2}` arrays. **Result: `false`**, because array fields are compared by reference.

**Exercise 5.** Given `record Score(double n) {}`, `new Score(-0.0).equals(new Score(+0.0))` returns **`false`**. `new Score(Double.NaN).equals(new Score(Double.NaN))` returns **`true`**.

**Exercise 6.** A record with a `List` component is used as a `HashMap` key. After adding an element to the original list, is key lookup guaranteed to work as before? **No**. `equals` and `hashCode` can change with the list.

**Exercise 7.** What is the risk of customizing the accessor of `record Limited(int n)` to return a clamped number while the stored field retains the unclamped value? **It can violate the copy invariant** when reconstructing a new record from the old record's accessors.

## 9. Summary and References

For default-generated records, equality depends on **(1) the exact same record class, and (2) all components being equal according to their types**. Primitives, floating-point values, references, `null`, and arrays follow distinct rules. Records provide structural value-based comparison, but **do not automatically deep-compare arrays or make referenced data immutable**.

When customizing, preserve the general `equals` contract, consistency with `hashCode`, and the record's copy invariant. Designing appropriate components or normalizing in the constructor is usually simpler than rewriting equality manually.

Official references (behavior still applicable in modern Java):

- [Java SE 21 — `java.lang.Record`, `equals(Object)` section](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Record.html): same record class and component comparison rules; copy invariant.
- [Java Language Specification Java SE 17 §8.10.3 — Record Members](https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html#jls-8.10.3): generated members, floating-point comparison, and field access.
- [Java SE 17 — Record Classes](https://docs.oracle.com/en/java/javase/17/language/records.html): standardized record declaration syntax and usage examples.
- [Java SE 21 — `Objects.equals`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Objects.html#equals(java.lang.Object,java.lang.Object)): comparison of nullable reference types.