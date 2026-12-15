# Writing Concise Type-Checked and Contract-Compliant `equals` with `instanceof`

## 1. The problem and the modern approach

When a class represents a **logical value** (such as a user key, transaction ID, or coordinates), we often want two distinct object references to be considered equal if their significant fields are equal. That is the purpose of `equals(Object)`.

Since Java 16, **pattern matching for `instanceof`** is a standard feature. It lets you **check the type and bind a typed variable in a single expression**:

```java
@Override
public boolean equals(Object obj) {
    if (this == obj) return true;
    if (!(obj instanceof UserKey other)) return false;

    return id == other.id
            && tenant.equals(other.tenant);
}
```

This is an **illustrative method body** meant to be placed in a `UserKey` class having fields `id` and `tenant`. Compared to separating `instanceof` and casting, you no longer need `UserKey other = (UserKey) obj;`. More importantly, the pattern variable `other` is only usable on the path where the type check succeeded.

**Java 14 context:** the `instanceof` pattern appeared in Java 14 as a preview, became standard syntax in Java 16, and **remains in use in modern Java**. The runnable examples in this lesson use **Java 17+** without legacy preview flags.

The lesson is not only about making `equals` shorter: **complying with the contract** is the main goal. Clean syntax alone does not guarantee symmetry, transitivity, hash codes, or data stability.

## 2. Correct signature and meaning of the type check

The signature to override `Object`'s method must be:

```java
@Override
public boolean equals(Object obj) {
    // Return true or false according to the class's value definition.
}
```

**Do not confuse with an overload**:

```java
public boolean equals(UserKey other) {
    // This is an overload, not an override of equals(Object)!
    return other != null && id == other.id;
}
```

The overload snippet above is purely illustrative and belongs inside a corresponding class. If you write `equals(UserKey)` instead of `equals(Object)`, APIs such as `HashSet` and `HashMap` will continue calling `Object.equals(Object)` and produce unexpected results. Putting `@Override` on the method meant to override lets the compiler catch signature mistakes.

### 2.1. What do the first three lines of checking do?

```java
if (this == obj) return true;
if (!(obj instanceof UserKey other)) return false;
// From here, other can be used as a UserKey.
```

- `this == obj`: both references point to the exact same object; we can return `true` immediately without comparing fields. This is an **optional optimization**, not mandatory for every `equals`.
- `obj instanceof UserKey other`: checks that `obj` is non-`null` and has a runtime type compatible with `UserKey`; if true, binds `other` to the checked object.
- `!` inverts the result. When the pattern **does not match**, `return false` exits the method.
- In statements after `if`, the compiler knows that if execution continues then the pattern **matched**, so `other` is in scope (flow scoping).

When `obj == null`, `obj instanceof UserKey other` evaluates to `false` without throwing `NullPointerException`. Therefore, **no separate `obj != null` check is needed** when using the pattern above; `return false` already handles `null`.

You can also write it more compactly without an `if` branch:

```java
@Override
public boolean equals(Object obj) {
    return obj instanceof UserKey other
            && id == other.id
            && tenant.equals(other.tenant);
}
```

The right-hand side of `&&` executes **only if the pattern matched**; `other` is definitely assigned. Both the `if` version and the `&&` version fit a `final class UserKey` whose `tenant` cannot be `null`. Pick whichever is most readable given the number of fields and actual business logic.

## 3. The standard `Object.equals` contract

`equals` must define an **equivalence relation** on non-`null` references. These are the requirements specified by `java.lang.Object`, still applicable in modern Java:

| Rule | Meaning | Guided check |
| --- | --- | --- |
| **Reflexive** | An object is equal to itself | `x.equals(x) == true` |
| **Symmetric** | If `x` equals `y`, then `y` also equals `x` | `x.equals(y) == y.equals(x)` |
| **Transitive** | If `x` equals `y` and `y` equals `z`, then `x` must equal `z` | Test three objects of the same class |
| **Consistent** | While relevant data does not change, repeated calls return the same result | Call `equals` repeatedly |
| **Non-null** | A non-`null` object cannot equal `null` | `x.equals(null) == false` |

In addition to these rules, a class overriding `equals` **must generally override `hashCode` compatibly**:

> If `a.equals(b)` is true, then `a.hashCode() == b.hashCode()` is mandatory.

The converse is not guaranteed: two unequal objects may share a hash code. `HashSet` and `HashMap` rely on both `hashCode` and `equals` to identify values/keys.

Important note: `instanceof` only verifies the **argument's type**; it does not check any of the rules above. Choosing comparison fields, designing types, and maintaining consistent data remain the class author's responsibility.

## 4. Choosing comparison fields and operations by data type

After the type check, `equals` must compare **all attributes that define value identity**.

| Field type | Usually suitable comparison | Notes |
| --- | --- | --- |
| `int`, `long`, `boolean`, `char` | `==` | Direct primitive comparison |
| Non-`null` `String` | `a.equals(b)` | Should guarantee non-`null` in constructor |
| `String` or nullable reference | `Objects.equals(a, b)` | Two `null`s are considered equal without throwing |
| Another value type | Use that type's appropriate `equals` | Verify the component type has a stable contract |
| `float` or `double` | `Float.compare(a, b) == 0` or `Double.compare(a, b) == 0` | Handles `NaN` and `+0.0/-0.0` consistently with wrappers |
| 1D array such as `byte[]` | `Arrays.equals(a, b)` if element-wise comparison is intended | Pair with `Arrays.hashCode`; consider defensive copying |
| Nested arrays | Consider `Arrays.deepEquals` per data kind and requirements | Pair with `Arrays.deepHashCode` when deep equality is needed |

**Two things to avoid:**

1. `a == b` on `String` fields or ordinary reference objects checks **reference identity**, not necessarily value equality.
2. `Objects.equals(byteArrayA, byteArrayB)` does not compare array contents because arrays do not override `Object.equals`. To compare bytes, use `Arrays.equals`.

### 4.1. Floating-point numbers: why not casually use `==`?

`Double.NaN == Double.NaN` is `false`, whereas `Double.compare(Double.NaN, Double.NaN) == 0` is `true`. Conversely, `+0.0 == -0.0` is `true`, whereas `Double.compare(+0.0, -0.0) == 0` is `false`.

If a class has a single `double` field and wants to follow `Double.equals` semantics, use the pair:

```java
@Override
public boolean equals(Object obj) {
    return obj instanceof Measurement other
            && Double.compare(value, other.value) == 0;
}

@Override
public int hashCode() {
    return Double.hashCode(value);
}
```

These are **two illustrative methods** belonging to a `Measurement` class with field `double value`. `Double.hashCode` uses semantics consistent with `Double.compare` in those edge cases.

### 4.2. Mutable data and hash table keys

If a field participating in `equals/hashCode` changes after the object is inserted into a `HashSet` or used as a `HashMap` key, lookups may fail to find the entry. Therefore:

- Prefer `final` fields and **immutable component types**.
- Prevent external code from mutating internal arrays or lists by using **defensive copying** where appropriate.
- Do not mistake the `final` keyword on a reference for proof that the referenced object's contents are immutable.
- For business IDs, clearly define which fields actually constitute identity; do not accidentally omit a field in `equals` or include an unrelated field in `hashCode`.

## 5. Complete Java 17+ example: concise and contract-compliant `equals`

Save the following program to **`EqualsPatternDemo.java`**:

```java
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public class EqualsPatternDemo {

    static final class UserKey {
        private final String tenant;
        private final long id;

        UserKey(String tenant, long id) {
            this.tenant = Objects.requireNonNull(tenant, "tenant");
            this.id = id;
        }

        @Override
        public boolean equals(Object obj) {
            if (this == obj) {
                return true;
            }
            if (!(obj instanceof UserKey other)) {
                return false;
            }
            return id == other.id && tenant.equals(other.tenant);
        }

        @Override
        public int hashCode() {
            return Objects.hash(tenant, id);
        }
    }

    static final class TextTag {
        private final String text;

        TextTag(String text) {
            this.text = text;
        }

        @Override
        public boolean equals(Object obj) {
            return obj instanceof TextTag other
                    && Objects.equals(text, other.text);
        }

        @Override
        public int hashCode() {
            return Objects.hashCode(text);
        }
    }

    static final class Measurement {
        private final double value;

        Measurement(double value) {
            this.value = value;
        }

        @Override
        public boolean equals(Object obj) {
            return obj instanceof Measurement other
                    && Double.compare(value, other.value) == 0;
        }

        @Override
        public int hashCode() {
            return Double.hashCode(value);
        }
    }

    static final class ByteSequence {
        private final byte[] bytes;

        ByteSequence(byte[] bytes) {
            this.bytes = Objects.requireNonNull(bytes).clone();
        }

        byte[] bytes() {
            return bytes.clone();
        }

        @Override
        public boolean equals(Object obj) {
            return obj instanceof ByteSequence other
                    && Arrays.equals(bytes, other.bytes);
        }

        @Override
        public int hashCode() {
            return Arrays.hashCode(bytes);
        }
    }

    record Point(int x, int y) {}

    public static void main(String[] args) {
        UserKey a = new UserKey("acme", 7L);
        UserKey b = new UserKey(new String("acme"), 7L);
        UserKey c = new UserKey("acme", 7L);
        UserKey different = new UserKey("acme", 8L);

        System.out.println("sameReference=" + (a == b));
        System.out.println("equalValues=" + a.equals(b));
        System.out.println("reflexive=" + a.equals(a));
        System.out.println("symmetric=" +
                (a.equals(b) && b.equals(a)));
        System.out.println("transitive=" +
                (a.equals(b) && b.equals(c) && a.equals(c)));
        System.out.println("null=" + a.equals(null));
        System.out.println("differentType=" + a.equals("acme"));
        System.out.println("differentField=" + a.equals(different));
        System.out.println("sameHash=" +
                (a.hashCode() == b.hashCode()));

        Set<UserKey> keys = new HashSet<>(
                List.of(a, b, c, different));
        System.out.println("setSize=" + keys.size());

        System.out.println("nullableNulls=" +
                new TextTag(null).equals(new TextTag(null)));
        System.out.println("nullableDifferent=" +
                new TextTag(null).equals(new TextTag("tag")));

        System.out.println("nanEqual=" +
                new Measurement(Double.NaN)
                        .equals(new Measurement(Double.NaN)));
        System.out.println("signedZeroEqual=" +
                new Measurement(+0.0)
                        .equals(new Measurement(-0.0)));

        byte[] source = {1, 2};
        ByteSequence bytesA = new ByteSequence(source);
        ByteSequence bytesB = new ByteSequence(new byte[] {1, 2});
        source[0] = 9;
        byte[] exposed = bytesA.bytes();
        exposed[1] = 9;

        System.out.println("arrayContentEqual=" +
                bytesA.equals(bytesB));
        System.out.println("arrayHashEqual=" +
                (bytesA.hashCode() == bytesB.hashCode()));

        System.out.println("recordAutoEqual=" +
                new Point(1, 2).equals(new Point(1, 2)));
    }
}
```

Compile and run on JDK 17 or newer; to verify compilation strictly against the Java 17 language level, use `--release 17`:

```bash
javac --release 17 EqualsPatternDemo.java
java EqualsPatternDemo
```

**Exact output:**

```text
sameReference=false
equalValues=true
reflexive=true
symmetric=true
transitive=true
null=false
differentType=false
differentField=false
sameHash=true
setSize=2
nullableNulls=true
nullableDifferent=false
nanEqual=true
signedZeroEqual=false
arrayContentEqual=true
arrayHashEqual=true
recordAutoEqual=true
```

### Output analysis

1. `a == b` is `false` because two separate `UserKey` objects were created. `a.equals(b)` is `true` because `id` matches and `String.equals` compares `tenant` by content.
2. `reflexive`, `symmetric`, and `transitive` all print `true`. They demonstrate **a few contract checks**, not a formal proof over every possible value.
3. `a.equals(null)` returns `false` because the `instanceof` pattern does not match `null`. `a.equals("acme")` is also false because the argument is not a `UserKey`. No `ClassCastException` is thrown.
4. `different` differs only in `id`; since `id` is part of identity, `equals` returns false. The three equal keys `a, b, c` collapse while `different` is distinct, so `HashSet` has **two elements**.
5. The `TextTag` pair shows `Objects.equals` safely handles nullable reference fields.
6. The `Measurement` pair proves `NaN` equals itself and signed zeros `+0.0`/`-0.0` are unequal under `Double.compare`.
7. `ByteSequence` copies both the input array and the returned array. Even though external code modifies `source` and `exposed`, internal data stays intact: the two byte sequences remain equal and share the same hash code.
8. `Point` is a **record**. Since it does not manually override `equals/hashCode`, Java generates component-based comparisons over `x` and `y`, so two `Point(1,2)` values are equal.

## 6. `instanceof` and the risk of breaking symmetry with inheritance

`obj instanceof Parent other` returns `true` not only for `Parent` instances, but also for **subclass** instances of `Parent`. This supports polymorphism, yet can cause bugs if a subclass introduces extra fields into equality.

Consider this contract-violating model (the code below illustrates structure only, not a complete program):

```java
class Parent {
    final int id;

    Parent(int id) {
        this.id = id;
    }

    @Override
    public boolean equals(Object obj) {
        return obj instanceof Parent other && id == other.id;
    }

    @Override
    public int hashCode() {
        return Integer.hashCode(id);
    }
}

class Child extends Parent {
    final String tag;

    Child(int id, String tag) {
        super(id);
        this.tag = tag;
    }

    @Override
    public boolean equals(Object obj) {
        return obj instanceof Child other
                && id == other.id
                && java.util.Objects.equals(tag, other.tag);
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(id, tag);
    }
}
```

With `Parent p = new Parent(3);` and `Child c = new Child(3, "x");`, we get:

- `p.equals(c) == true`, because `c` is also a `Parent` and `id` matches.
- `c.equals(p) == false`, because `p` is not a `Child`.

**Symmetry is violated.** This is an inheritance design flaw, not a flaw in pattern matching itself.

Ways to avoid this in proper designs:

- **Prefer `final class`** for value types that do not need inheritance, like `UserKey` in the runnable program.
- If you want to match **the exact runtime class**, use `getClass() == obj.getClass()` before casting. This treats subclasses as unequal to the superclass, though it must be applied consistently across the hierarchy.
- If polymorphism and cross-subclass equality are required, establish a clear strategy followed by all classes in the hierarchy. Do not arbitrarily combine `instanceof` in a superclass with stricter conditions in a subclass.
- **Records are implicitly `final`** and implement `equals` for the exact record class; when using a record purely as a data carrier, you usually do not need to override `equals`.

Neither `getClass()` nor `instanceof` is the right answer for every hierarchy; the choice must align with **identity semantics** and the symmetry/transitivity contract.

## 7. Comparing fields: complete, consistent, and intentional

When deciding which fields belong in `equals`:

1. Document **what the object represents**. A `UserKey(tenant, id)` should check both `tenant` and `id`; checking `id` alone becomes ambiguous when two tenants share an ID.
2. Use the comparison suited to each type. Compare `String` with `equals` or `Objects.equals`; for arrays, decide between reference equality and content equality according to actual requirements.
3. Keep **`hashCode` using the same data subset**. Never omit a field from `equals` while including it in `hashCode` in a way that gives equal objects different hash codes.
4. Ensure compared fields cannot change unexpectedly if objects are used in hash-based collections.
5. If strings must be normalized (trimmed, case-folded per business rules), prefer normalizing once in the constructor. Never compare “one normalized side against one unnormalized side”, which breaks symmetry or consistency.

### Example of normalizing a value at construction time

```java
final class EmailKey {
    private final String normalized;

    EmailKey(String input) {
        normalized = java.util.Objects.requireNonNull(input)
                .strip()
                .toLowerCase(java.util.Locale.ROOT);
    }

    @Override
    public boolean equals(Object obj) {
        return obj instanceof EmailKey other
                && normalized.equals(other.normalized);
    }

    @Override
    public int hashCode() {
        return normalized.hashCode();
    }
}
```

This is a **standalone Java class** (put in `EmailKey.java`) showing how to keep `equals/hashCode` concise. Note: for **real email addresses**, case-sensitivity and normalization rules can depend on business logic and mail servers; do not apply the lowercasing above automatically unless you have confirmed that is the exact identity rule required. In other domains, normalization may mean something different.

## 8. When do you not need to write `equals` yourself?

Records standardized in Java 16 automatically generate `equals`, `hashCode`, and `toString` from their components:

```java
record Point(int x, int y) {}

boolean equal = new Point(4, 5).equals(new Point(4, 5)); // true
```

If the requirement is “two records of the same class have **all corresponding components equal**”, keep the generated methods. Write a custom `equals` using an `instanceof` pattern in a record only when you genuinely need different semantics, and ensure it remains consistent with `hashCode` and the record's copy invariants.

Still, note that **a record's default `equals` does not deep-compare arrays**. For `record Blob(byte[] data) {}`, two distinct array references with identical bytes are **not equal by default**; design component types accordingly or customize both `equals` and `hashCode` together when content equality is wanted.

## 9. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Writing `equals(UserKey)` instead of `equals(Object)` | Only overloads; does not replace `Object.equals` | Use the exact signature and `@Override` |
| Casting `(UserKey) obj` without checking the type | Can throw `ClassCastException` | Use `obj instanceof UserKey other` |
| Adding `obj != null` even with `instanceof` | Not wrong, just redundant | Remember `null instanceof T` is `false` |
| Using `other` after a failed pattern match | Unassigned / out-of-scope pattern variable | Use `&&` or an early-returning `if` branch |
| Comparing `String` with `==` | Compares references instead of contents | Use `equals` / `Objects.equals` |
| Comparing nullable reference fields with `a.equals(b)` | Can throw `NullPointerException` | Use `Objects.equals(a, b)` |
| Using `Objects.equals` for array content comparison | Still compares array references | Use `Arrays.equals` and `Arrays.hashCode` |
| Overriding `equals` without updating `hashCode` | Breaks `HashMap` and `HashSet` key contracts | Override both consistently |
| Using `instanceof` in a superclass whose subclass customizes equality | Easily breaks symmetry/transitivity | Consider `final`, exact class check, or a unified strategy |
| Using `==` for `double` containing `NaN` or signed zero | May violate expected rules and mismatch hash codes | Use `Double.compare` + `Double.hashCode` |
| Letting fields used in `equals` mutate while used as hash keys | Lookups and deduplication break | Use immutable data / defensive copies |
| Treating tests on three objects as proving the contract in all cases | Edge cases may still fail | Add tests for `null`, other types, edge values, inheritance, and mutability |

## 10. Practice exercises with answers

**Question 1 — `null`:** Given `Object obj = null;`, what does `obj instanceof UserKey other` evaluate to?  
**Answer:** `false`. It does not throw `NullPointerException`, and `other` has no valid value on the failing path.

**Question 2 — Concise:** Write the type check inside `equals` without manual casting.  
**Answer:** `if (!(obj instanceof UserKey other)) return false;` or `return obj instanceof UserKey other && ...;`, where `...` are the field comparisons.

**Question 3 — Comparing strings:** Can two `String` objects with different references but identical contents be equal?  
**Answer:** Yes, when compared with `String.equals`. `==` only tests reference identity.

**Question 4 — Symmetry:** If `Parent.equals(Child)` returns `true` while `Child.equals(Parent)` returns `false`, does it satisfy the contract?  
**Answer:** No. Equality loses symmetry.

**Question 5 — Hash code:** If `x.equals(y)` is true, must `x.hashCode() == y.hashCode()` hold?  
**Answer:** Yes. The reverse is not required.

**Question 6 — Floating-point:** Why should `Double.compare` be considered?  
**Answer:** To define comparison clearly for `NaN` and `+0.0/-0.0` and pair properly with `Double.hashCode`.

**Question 7 — Arrays:** If a class holds two different `byte[]` references with identical contents, is using `Arrays.equals` in `equals` enough?  
**Answer:** No; to form a reliable value type, you also need matching `Arrays.hashCode` and protection against external array mutation.

**Question 8 — Records:** Must `record Point(int x, int y) {}` manually implement `equals` with `instanceof`?  
**Answer:** No. Java generates component-based equality automatically; customize only if requirements truly differ and keep the contract intact.

## 11. Takeaways and official documentation

A good `equals` implementation requires **safe type checking**, **comparing the right fields representing value**, **preserving the equivalence relation contract**, and **staying consistent with `hashCode`**. Pattern matching for `instanceof` eliminates redundant casts and gives clear variable scope, though it does not replace identity design.

- For **`final class`**, `if (!(obj instanceof MyType other)) return false;` is usually very clear.
- For **classes with inheritance**, resolve symmetry and transitivity; do not assume `instanceof` alone suffices.
- For **records**, prefer the generated `equals` when all components define identity.
- For **arrays, floating-point numbers, and nullable references**, choose the matching comparison and hash helper.
- Only put data capable of staying consistent into `HashMap`/`HashSet` keys.

Current reference documentation:

- [Java SE 17 — Pattern Matching for `instanceof`](https://docs.oracle.com/en/java/javase/17/language/pattern-matching-instanceof.html): syntax, pattern variable scope, and short-circuit operators.
- [OpenJDK JEP 394 — Pattern Matching for `instanceof`](https://openjdk.org/jeps/394): feature standardized in Java 16.
- [Java SE 21 — `java.lang.Object.equals` and `hashCode`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Object.html): standard contract for equality and hash codes.
- [Java SE 21 — `Objects.equals` and `Objects.hash`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Objects.html): null-safe comparison and hashing utilities.
- [Oracle Java SE 17 — Record Classes](https://docs.oracle.com/en/java/javase/17/language/records.html): component-based generated `equals/hashCode`.