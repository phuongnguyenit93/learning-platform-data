# Customizing `equals`, `hashCode`, and `toString` Under a Single Contract in Java Records

> **Topic:** Record values – Java 14. `record` was a preview feature in Java 14–15 and **became official and stable in Java 16**. This lesson uses rules and APIs that still apply in modern Java, with examples runnable on JDK 17+; it does not rely on preview syntax. The focus is **consistency of a record's value**, not merely the syntax of writing the three methods.

## 1. Why Must These Three Methods Agree?

For a simple record:

~~~java
record OrderLine(String sku, int quantity) {}
~~~

Java automatically provides a canonical constructor, `sku()`/`quantity()` accessors, and three methods:

- `equals(Object)` determines **whether two records represent the same value**.
- `hashCode()` computes a hash code **consistent with the equality definition**, so `HashSet`, `HashMap`, and hash-based structures behave properly.
- `toString()` provides a **human-readable text representation**, commonly helpful for logging or debugging.

In a default record, value is determined from **all record components**. For reference components, Java evaluates `Objects.equals`-equivalent semantics; for primitives, comparison matches the corresponding wrapper's `compare` method. Consequently, `double`/`float` behave slightly differently from ordinary `==`: for example, `NaN` values are treated as equal under wrapper comparison, while `0.0` and `-0.0` compare unequal under `Double.compare`.

Key point: a record expresses a **structured value** (*shallowly immutable data carrier*). Component fields are `private final`, yet a mutable object referenced by a component can still mutate its contents. When you define `equals`, `hashCode`, or `toString` yourself, you are defining that value's meaning and must preserve consistency.

### One Contract, Three Distinct Purposes

| Method | Question it answers | Key requirement |
| --- | --- | --- |
| `equals` | Do two instances represent the same value? | Stable equivalence relation: reflexive, symmetric, transitive; `false` for `null` |
| `hashCode` | Which "hash bucket" does this value go into? | **Equal values must produce equal hash codes**; converse is not required |
| `toString` | How should this value be presented to readers? | Concise, clear, no sensitive leaks; for `record`, **equal records should normally have equal string representations** |

`toString` is **not a hash function** and does not need to be unique: two unequal records may display the same string if you deliberately summarize or redact fields. Conversely, if `a.equals(b) == true` yet `a.toString()` and `b.toString()` differ because they print fields ignored by equality, that customization conflicts with `java.lang.Record`'s invariant.

## 2. Understanding the Exact Contract of `equals` and `hashCode`

### 2.1. `equals(Object)` Is an Equivalence Relation

For valid instances `x`, `y`, and `z`, preserve:

1. **Reflexive:** `x.equals(x)` is `true`.
2. **Symmetric:** `x.equals(y)` and `y.equals(x)` return the same result.
3. **Transitive:** if `x.equals(y)` and `y.equals(z)`, then `x.equals(z)`.
4. **Consistent:** if comparison data does not mutate, consecutive calls return the same result.
5. **Non-null:** `x.equals(null)` is always `false`.

Records are implicitly `final`; checking `obj instanceof RecordName other` is a concise way to verify the same record class inside an override. Arbitrary subclasses cannot blur the equality relation as happens with inheritable classes.

**Correct override signature:**

~~~java
@Override
public boolean equals(Object obj) {
    // Return true when obj carries a value considered equal to this record.
}
~~~

It must be `public boolean equals(Object)`. A method `equals(RecordName other)` is only an **overload**, not an override of `equals(Object)`; adding `@Override` lets the compiler catch an incorrect signature.

### 2.2. `hashCode()` Follows the Same Equality Rule

If `x.equals(y)`, then **it is mandatory** that `x.hashCode() == y.hashCode()`. If two hash codes match, **never** conclude the objects are equal: hash collisions are normal. Hash results must stay stable whenever the data participating in equality does not change.

~~~java
@Override
public int hashCode() {
    // Must use the exact same information that governs equals().
}
~~~

Do not use `System.identityHashCode(this)`, random numbers, current time, or freely mutating fields when `equals` compares by value. For keys in `HashSet`/`HashMap`, mutating data used by `hashCode` **after inserting the key** makes lookups unreliable.

Java **does not guarantee** that the compiler-generated hash algorithm for records stays identical across JVM versions or runs; never store `hashCode()` as an ID, digital signature, database key, or stable checksum.

### 2.3. Additional Invariants of `java.lang.Record`

The `java.lang.Record` API notes two memorable invariants:

- **Copy invariant:** for a record `R` with components `c1, c2, ...`, a copy `new R(r.c1(), r.c2(), ...)` must satisfy `equals(r)`. If an accessor or canonical constructor normalizes or copies, the result must still preserve value meaning.
- **String invariant:** normally, two equal records should return **equal `toString()` strings**; rare exceptions involve equal components that themselves have distinct string representations. When writing `toString` yourself, proactively uphold this invariant.

This does **not** mean `equals`, `hashCode`, and `toString` share the same algorithm. They must **describe the same value under compatible constraints**, without contradictions.

## 3. When Should You Keep the Three Compiler-Generated Methods?

If components are types whose equality semantics already fit your domain (such as `String`, integers, enums, or an unmodifiable `List`) and no special rules are needed, **keeping the defaults** is usually clearer and safer than writing them manually.

~~~java
record OrderLine(String sku, int quantity) {}
~~~

For two `new OrderLine("A-01", 3)` instances, `equals` is `true`, `hashCode` matches, and default `toString` includes the record name and components. Do not **rely on the exact character format** of default `toString` for parsing or data interchange; its display format is not guaranteed as a stable schema.

Two situations call for closer inspection:

**Case 1 – Component is an array.**

~~~java
record RawBytes(byte[] content) {}
~~~

Two distinct array instances holding `{1, 2, 3}` are **not equal under `Objects.equals`**; Java arrays inherit **identity-based** `equals`. Thus:

~~~java
var left = new RawBytes(new byte[] {1, 2, 3});
var right = new RawBytes(new byte[] {1, 2, 3});
System.out.println(left.equals(right)); // false
~~~

This is an **illustrative snippet** to place inside a method. If "the value of `byte[]`" is meant to be **the byte contents**, define appropriate comparison and hashing, and protect the array from post-construction mutation.

**Case 2 – Component can be mutated.** For instance, `record Group(List<String> members) {}` accepts a mutable `ArrayList`. Even though the `members` reference field is `final`, the source list remains mutable; the record's `equals`/`hashCode` can shift over time. Consider `List.copyOf` in the canonical constructor for an unmodifiable snapshot; if list elements are mutable, that is still a **shallow copy**, not deeply immutable.

## 4. Complete Example: Customizing All Three Methods for a Binary Value

Business requirement: `BinaryKey` records are equal if their **corresponding bytes are equal**, regardless of whether two arrays share the same reference. Equal instances must share the same hash and consistent `toString`. External callers must not be able to mutate contents after initialization.

Save the program as **`RecordValueDemo.java`**:

~~~java
import java.util.Arrays;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

public class RecordValueDemo {

    public record BinaryKey(byte[] data) {

        // Compact canonical constructor: defend on input.
        public BinaryKey {
            Objects.requireNonNull(data, "data");
            data = data.clone();
        }

        // Explicit accessor: prevent callers from mutating the internal array.
        @Override
        public byte[] data() {
            return data.clone();
        }

        @Override
        public boolean equals(Object obj) {
            return this == obj
                    || (obj instanceof BinaryKey other
                        && Arrays.equals(data, other.data));
        }

        @Override
        public int hashCode() {
            return Arrays.hashCode(data);
        }

        @Override
        public String toString() {
            return "BinaryKey[data=" + Arrays.toString(data) + "]";
        }
    }

    public static void main(String[] args) {
        byte[] source = {1, 2, 3};
        BinaryKey first = new BinaryKey(source);
        BinaryKey second = new BinaryKey(new byte[] {1, 2, 3});

        source[0] = 99;          // mutate source array
        byte[] exposed = first.data();
        exposed[1] = 88;        // mutate array returned by accessor

        BinaryKey copy = new BinaryKey(first.data());

        System.out.println(first.equals(second));
        System.out.println(first.hashCode() == second.hashCode());
        System.out.println(first.toString().equals(second.toString()));
        System.out.println(first.equals(copy));
        System.out.println(first);

        Set<BinaryKey> set = new HashSet<>();
        set.add(first);
        set.add(second);
        System.out.println(set.size());

        System.out.println(Arrays.toString(first.data()));
        System.out.println(first.equals(null));
    }
}
~~~

Compile and run with JDK 17+; `--release 17` verifies that no newer language features are required:

~~~bash
javac --release 17 -encoding UTF-8 RecordValueDemo.java
java RecordValueDemo
~~~

**Exact stdout:**

~~~text
true
true
true
true
BinaryKey[data=[1, 2, 3]]
1
[1, 2, 3]
false
~~~

### Why Does This Example Satisfy One Unified Contract?

**1. Constructor and accessor preserve data.** `data = data.clone()` inside the compact constructor copies the input; the compiler assigns `this.data` when the constructor body ends. The `data()` accessor also returns a clone. Consequently, mutating `source` or `exposed` cannot change internal data or alter the `hashCode` used for keys.

**2. `equals` accurately compares content.** `this == obj` is a fast path for the same instance; `instanceof BinaryKey other` verifies exact type; `Arrays.equals(data, other.data)` compares bytes in order. Two arrays with matching contents are equal even with different references.

**3. `hashCode` follows the same rule.** `Arrays.hashCode(data)` computes a hash from the **bytes** in the array, matching `Arrays.equals`. Never use `data.hashCode()`, which is the array's identity hash.

**4. `toString` reflects the same value contents.** `Arrays.toString(data)` formats the bytes in order, so equal `BinaryKey` instances yield identical strings. The example uses non-sensitive data; **never print tokens, cryptographic keys, passwords, or personal data directly** in `toString` in real applications. A shortened or redacted representation is also valid as long as two equal values do not display differently.

**5. Copy invariant holds.** `new BinaryKey(first.data())` still equals `first` even though the accessor returns an array copy. `HashSet` holds only one element after adding `first` and `second` because they are equal and hash consistently.

Production code can avoid mutable array components altogether when a better immutable type exists. When `byte[]` is genuinely needed, this design gives the record proper value semantics.

## 5. A Better Approach When Only Formatting Differs: Normalize Before Storing

Not every "special" equality requirement forces overriding all three methods. For identifiers **defined by the business domain as case-insensitive**, normalize inside the canonical constructor and **keep the record's default `equals`/`hashCode`/`toString`**.

Standalone example, saved as **`NormalizeDemo.java`**:

~~~java
import java.util.Locale;
import java.util.Objects;

public class NormalizeDemo {

    public record Code(String value) {

        public Code {
            value = Objects.requireNonNull(value, "value")
                    .strip()
                    .toUpperCase(Locale.ROOT);

            if (value.isBlank()) {
                throw new IllegalArgumentException("empty code");
            }
        }
    }

    public static void main(String[] args) {
        Code left = new Code(" ab-7 ");
        Code right = new Code("AB-7");

        System.out.println(left.equals(right));
        System.out.println(left.hashCode() == right.hashCode());
        System.out.println(left.value());
    }
}
~~~

~~~bash
javac --release 17 -encoding UTF-8 NormalizeDemo.java
java NormalizeDemo
~~~

~~~text
true
true
AB-7
~~~

**Why is this right?** Two inputs with different formatting are normalized to `"AB-7"` **before storage**, so the three default methods already describe one unified value. `Locale.ROOT` prevents casing rules from depending on the host machine's locale; however, **apply this normalization only when identifier rules permit it**. Human names, text content, and case-sensitive identifiers must not be arbitrarily normalized this way. If normalization rules change later, evaluate the impact on keys and persisted data.

Practical principle: **design canonical data first**; override only when default equality/hashing **truly cannot** express the required value semantics.

## 6. Customization Rules to Remember

### 6.1. Override with Exact Signatures and Visibility

~~~java
record Token(String value) {

    @Override
    public boolean equals(Object other) {
        return other instanceof Token token
                && java.util.Objects.equals(value, token.value);
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hashCode(value);
    }

    @Override
    public String toString() {
        return "Token[value=" + value + "]";
    }
}
~~~

This is a **standalone record declaration** illustrating a valid set of overrides. For `String`, this override adds no real benefit over the three defaults; it simply reinforces the exact return types, access modifiers, and how all three methods must operate on the same value.

Common mistake:

~~~java
// Merely an overload, does NOT replace equals(Object):
public boolean equals(Token other) {
    return other != null && value.equals(other.value);
}
~~~

If declared in `Token`, that method does not replace the compiler-generated `equals(Object)`. Placing `@Override` on a bad overload triggers a compile error, so always use that annotation when intending to override.

### 6.2. Do Not Use Different Comparison Rules on Both Sides

Logic error example: `equals` uses `equalsIgnoreCase` on a `String`, while `hashCode` calls `String.hashCode` on the raw string. `"ABC"` and `"abc"` compare equal yet produce different hashes ⇒ **breaks the contract** and corrupts `HashSet`/`HashMap` behavior. The simpler and more consistent approach is domain-appropriate normalization before storage (Section 5); if you genuinely must override, both equality and hashing must use **the same normalization rules**.

For `BigDecimal`, `equals` **considers scale** (`1.0` differs from `1.00`), while `compareTo` compares numeric value only. If you want them treated as equivalent, explicitly design matching normalization/comparison and hashing. Do not switch one side to `compareTo(...) == 0` while keeping default hashing if differently scaled values can compare equal.

For primitive `double` or `float` components, avoid arbitrarily changing default record equality to `==`; `Double.compare`/`Float.compare` handle `NaN` and signed zero in ways that must stay aligned with hashing.

### 6.3. One-Dimensional vs. Nested Arrays

- **One-dimensional** `byte[]`, `int[]`, or `String[]`: typically use the trio `Arrays.equals`, `Arrays.hashCode`, and `Arrays.toString`.
- **Nested** arrays such as `byte[][]`: to compare **contents recursively across levels**, use `Arrays.deepEquals`, `Arrays.deepHashCode`, and `Arrays.deepToString` for appropriate object arrays. Also handle copying **inner arrays**, because `outer.clone()` only copies the outer layer.
- Do not assume `Objects.equals(a, b)` compares two arrays by contents; it invokes the array's `equals`, which compares identity.
- `Objects.hash(data)` with a single array can also cause varargs confusion and is not a substitute for `Arrays.hashCode(data)` to stay consistent with `Arrays.equals`.

### 6.4. Design `toString` for Humans, Not as Serialization

- Output should be **value-stable** and readable; if two records are considered equal, do not include timestamps, identity hashes, or unstable external state that makes their strings differ.
- Sensitive data can be omitted or redacted; unequal records do not necessarily have to produce distinct `toString` strings.
- If a record carries very large data, avoid building huge strings that waste memory/logs or leak data.
- Never parse default `toString` to deserialize a record; use a proper schema-based serialization format (JSON, binary format, etc.) for interchange or persistence.
- `hashCode` is likewise not a stable storage format, since algorithms can vary across runtimes and collisions exist.

## 7. Common Mistakes and Real-World Consequences

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Overriding `equals` while leaving `hashCode` based on different values | `HashSet` can retain two elements considered equal | Base equality and hash on the exact same data |
| `equals` ignores `label`, while `toString` still prints differing `label`s | Two equal records can yield different strings | Align representation or reconsider the value concept |
| Comparing arrays with `==`/`Objects.equals` | Two equal-content arrays appear unequal | Use `Arrays.equals` or `deepEquals` as appropriate |
| Hashing an array with `data.hashCode()` while `equals` uses `Arrays.equals` | Equal records can produce different hashes | Use `Arrays.hashCode(data)` |
| Cloning array only at creation while accessor returns field directly | Callers mutate internal array, shifting key hash | Copy on both input and output |
| Cloning only in accessor while constructor retains input array | Callers mutate original array, altering record value | Copy inside the constructor |
| Using `List.copyOf` when elements are mutable objects | Deep mutation can still occur via elements | Pick immutable elements or copy appropriately |
| Confusing `equals(T)` with `equals(Object)` | Fails to override the right method | Use `@Override public boolean equals(Object)` |
| Including sensitive data in `toString` | Leaks into logs and error messages | Print only safe, bounded metadata |
| Using `hashCode` as an ID or checksum | Collides and lacks cross-run stability | Use dedicated IDs or specified checksums |

### Example Violating the Record String Invariant

Suppose a record has components `id` and `displayName`. If `equals` compares only `id` while default `toString` prints **both `id` and `displayName`**, two records with the same `id` and different display names will be **equal** yet produce **different strings**. That is why you should not turn a multi-component record into an "ID-compared entity" via a single ad-hoc override.

If your domain requires **entity identity** based on ID while other attributes evolve across a lifecycle, a regular class/entity modeled around identity and lifecycle is clearer than a record value carrier. If you genuinely use a record, establish clear equality, hash, string, and copy contracts.

## 8. How to Test All Three Methods in Real Code

Useful checks include:

1. **Reflexive:** `a.equals(a)`.
2. **Null:** `!a.equals(null)`.
3. **Symmetric:** `a.equals(b) == b.equals(a)`.
4. **Transitive:** for equal-valued `a`, `b`, `c`, if `a.equals(b)` and `b.equals(c)` then `a.equals(c)`.
5. **Equal ⇒ same hash:** `a.equals(b)` implies `a.hashCode() == b.hashCode()`. Do not assert the converse.
6. **Equal ⇒ same string** for records whose components have canonical representations: `a.equals(b)` implies `a.toString().equals(b.toString())`.
7. **Copy invariant:** `a.equals(new R(a.c1(), a.c2(), ...))`.
8. **Defensive copying:** mutate source inputs and accessor outputs; the original record's `equals` and `hashCode` must remain unchanged when immutable value semantics are required.
9. **Hash-based collections:** insert equal instances into a `HashSet`; the set must retain one equivalent entry. Then look up using a newly created equal instance.
10. **Edge inputs:** test `null`, empty arrays, large payloads, instances of a different record class, nested arrays, or mutable elements if part of the domain.

Do not test only one "positive" case: test **unequal** pairs, copies reconstructed from accessors, and mutations at boundaries. In `RecordValueDemo`, the checks for equality, hashing, string output, copy invariant, and `HashSet` demonstrate concrete observable behavior.

## 9. Practice Exercises

1. Run the `RawBytes` snippet from Section 3 and explain why two arrays with different references yet identical bytes are treated as unequal. Try passing **the same array** to both instances to see the difference.
2. Temporarily remove the `equals`, `hashCode`, or `toString` override from `BinaryKey` one at a time. Predict and observe which consistency checks break.
3. Create `record Matrix(int[][] values)` with defensive copying of both outer and inner arrays, then customize `equals`/`hashCode`/`toString` by content. Verify reconstructing from the accessor.
4. Create `record ProductCode(String code)` with non-null/non-blank invariants and case-insensitivity per **business rules**, normalizing in the canonical constructor while keeping the three default methods.
5. Create two records equal by `id` but differing in `description`, then show that if `toString` prints `description`, the string invariant breaks. Propose a better value model.
6. Compare `BigDecimal("1.0")` and `BigDecimal("1.00")`: explain why using `compareTo` for equality while keeping default hashing is wrong.
7. Create a `HashSet<BinaryKey>`, add two equal-content instances, and test `contains(new BinaryKey(...))`. Temporarily remove defensive copying to observe the risk when an array mutates after insertion.

## 10. Official Documentation

- [Oracle Java 25 – Record Classes](https://docs.oracle.com/en/java/javase/25/language/records.html): record structure, compiler-generated members, and explicitly declarable methods.
- [Java SE 21 API – java.lang.Record](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Record.html): `equals`, `hashCode`, `toString` contracts, copy invariant, and string invariant.
- [Java SE 21 JLS §8.10 – Record Classes](https://docs.oracle.com/javase/specs/jls/se21/html/jls-8.html#jls-8.10): Record semantics in the Java language.
- [Java SE 21 API – java.util.Arrays](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Arrays.html): `equals`, `hashCode`, `toString`, and `deep...` variants.

**Bottom line:** Default records already provide component-based value semantics. When customization is needed, decide precisely **what makes two values equal**, compute hashes from the exact same criteria, keep string output consistent, and protect mutable data so results never shift after record creation.