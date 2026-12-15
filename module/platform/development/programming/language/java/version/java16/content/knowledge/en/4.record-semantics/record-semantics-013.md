# Customizing `equals` and `hashCode` Consistently When Business Rules Require It

**Module:** `JAVA_VERSION_JAVA16`  
**Chapter:** Record Semantics  
**Applies to:** Java 16 and later, including modern Java.

Records automatically generate `equals(Object)` and `hashCode()` from their components. For most records serving as value objects or data keys, the default pair is already suitable and should be kept untouched. However, some business domains define two values as equivalent according to custom rules that differ from a component type's `equals`.

In those cases, both `equals` and `hashCode` can be explicitly declared in the record. Crucially, both methods must express **the exact same equality rule**, obey the `Object` contract, and preserve the record copy invariant. This lesson uses `BigDecimal` as an example: there are business cases that treat `1.0` and `1.00` as the same numeric value, even though `BigDecimal.equals` considers them unequal due to differing scales.

## 1. When Should You Keep the Default `equals` and `hashCode`?

Given the declaration:

```java
record UserKey(String tenantId, String username) {}
```

The record auto-generates equality from the record class and its components. Two instances of the same class with equal components are treated as equal:

```java
UserKey first = new UserKey("acme", "linh");
UserKey second = new UserKey("acme", "linh");

System.out.println(first == second);      // false: two instances
System.out.println(first.equals(second)); // true: same value
```

This is the right choice when the business meaning literally is: every component participates in defining the value, and each component's default comparison is already accurate.

Do not override methods merely to alter printing, optimize performance based on intuition, or make results look more convenient. Custom equality changes how a record behaves in `Map`, `Set`, and every `equals`-based API; only implement it when there is a specific business rule to express.

## 2. Business Example: Comparing `BigDecimal` Ignoring Scale

`BigDecimal` represents a decimal number with an unscaled integer value (*unscaled value*) together with a scale. `equals` requires both the numeric value and the scale to match, whereas `compareTo` compares numeric value and can return `0` for two numbers with different scales:

```java
import java.math.BigDecimal;

BigDecimal oneDecimal = new BigDecimal("1.0");
BigDecimal twoDecimals = new BigDecimal("1.00");

System.out.println(oneDecimal.equals(twoDecimals)); // false
System.out.println(oneDecimal.compareTo(twoDecimals) == 0); // true
```

Suppose a business domain defines `DecimalValue` as a numeric value that does not treat scale as part of identity. Then two `BigDecimal` components can be considered equal if `compareTo` returns `0`.

Apply this rule only when scale truly carries no business meaning. For currency, precision, decimal-place counts, and rounding rules may matter; do not ignore scale automatically if the data contract requires distinguishing them.

## 3. Implementing Both `equals` and `hashCode`

Example:

```java
import java.math.BigDecimal;
import java.util.Objects;

record DecimalValue(BigDecimal value) {
    DecimalValue {
        value = Objects.requireNonNull(value, "value");
    }

    @Override
    public boolean equals(Object other) {
        return this == other
            || (other instanceof DecimalValue that
                && value.compareTo(that.value) == 0);
    }

    @Override
    public int hashCode() {
        return value.stripTrailingZeros().hashCode();
    }
}
```

Both methods apply the same rule:

- `equals` treats two `BigDecimal` values as equal when `compareTo` returns `0`, meaning the same numeric value despite different scales.
- `hashCode` normalizes scale via `stripTrailingZeros()` before hashing. Numbers equal under `compareTo` therefore share the same hash code.

Verification:

```java
DecimalValue first = new DecimalValue(new BigDecimal("1.0"));
DecimalValue second = new DecimalValue(new BigDecimal("1.00"));
DecimalValue third = new DecimalValue(new BigDecimal("1.000"));

System.out.println(first.equals(second)); // true
System.out.println(second.equals(third)); // true
System.out.println(first.equals(third));  // true

System.out.println(first.hashCode() == second.hashCode()); // true
System.out.println(second.hashCode() == third.hashCode()); // true
```

`BigDecimal` is immutable, so the component does not mutate after record creation. This also keeps `hashCode` stable when the record is used as a key.

## 4. Mandatory `equals` Contract

When overriding `equals(Object)`, the implementation must uphold the properties of the `Object.equals` contract:

| Property | Requirement |
| --- | --- |
| Reflexive | For any non-`null` reference, `x.equals(x)` must be `true`. |
| Symmetric | `x.equals(y)` is `true` if and only if `y.equals(x)` is `true`. |
| Transitive | If `x.equals(y)` and `y.equals(z)` are `true`, then `x.equals(z)` must also be `true`. |
| Consistent | If comparison information does not change, repeated calls to `equals` must yield the same result. |
| Non-nullity | For any non-null `x`, `x.equals(null)` must be `false`. |

The `DecimalValue` example preserves these properties because `BigDecimal.compareTo` defines an equivalence relation on numeric values. The initial `this == other` check handles comparing an instance to itself.

A record class is implicitly `final`, so no subclass can extend a record to introduce equality asymmetry through inheritance. Even so, you must still check the exact type and avoid arbitrarily comparing against objects of other classes.

## 5. Mandatory `hashCode` Contract

`hashCode` must be consistent with `equals`:

- If `a.equals(b)` is `true`, then `a.hashCode()` and `b.hashCode()` must be equal.
- Two objects with the same hash are not required to be equal. Hash collisions are valid.
- When information participating in equality does not change, the hash code must remain stable within the same execution.

In the `DecimalValue` example, overriding only `equals` while leaving the record-generated `hashCode` would break the contract. Default `hashCode` relies on `BigDecimal.hashCode`, which distinguishes scales; then `1.0` and `1.00` could be equal under custom `equals` while producing different hashes.

Do not use an arbitrary hash just to force two values to match. For instance, returning a constant for every object satisfies the contract yet severely degrades hash collection performance. The best practice is computing the hash from the canonicalized form of the data participating in equality.

## 6. Why Must the Record Copy Invariant Be Preserved?

Beyond the `Object` contract, records also have the copy invariant: creating a new record by passing values obtained from the original record's accessors to the canonical constructor must yield a record equal to the original under `equals`.

With `DecimalValue`:

```java
DecimalValue original =
    new DecimalValue(new BigDecimal("12.500"));

DecimalValue copy = new DecimalValue(original.value());

System.out.println(original == copy);      // false
System.out.println(original.equals(copy)); // true
System.out.println(original.hashCode() == copy.hashCode()); // true
```

The `value()` accessor returns the stored `BigDecimal` component. The constructor creates a new instance with the same component value; custom `equals` and `hashCode` remain consistent, so the copy invariant is preserved.

Do not write accessors that transform data in a way that prevents the copy from equaling the original record. If you want to normalize data before storing, do so in the canonical or compact constructor. If an accessor returns a defensive copy, ensure custom equality treats the copy as the same value when contents are equivalent.

## 7. Impact on `HashMap` and `HashSet`

Once equality is defined according to business rules, hash collections use that rule:

```java
import java.math.BigDecimal;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

DecimalValue first = new DecimalValue(new BigDecimal("1.0"));
DecimalValue second = new DecimalValue(new BigDecimal("1.00"));

Set<DecimalValue> values = new HashSet<>();
values.add(first);
values.add(second);

System.out.println(values.size()); // 1

Map<DecimalValue, String> labels = new HashMap<>();
labels.put(first, "one");
labels.put(second, "one point zero");

System.out.println(labels.size()); // 1
System.out.println(labels.get(first)); // one point zero
```

The two records are equal under custom `equals` and share the same hash, so `HashSet` retains only one equivalent value; the second `put` in `HashMap` updates that key's value.

This is an intentional behavior change. Before customizing equality, confirm that the system genuinely intends to collapse values with different scales. If scale must be preserved for display, input fidelity, or exact calculations, store scale in another data type or keep default equality.

## 8. When Constructor Normalization Suffices, Consider Keeping the Default Implementation

Custom `equals`/`hashCode` is not always the first choice. If the business rule can be expressed via a single canonical form of the component, normalizing on record construction is often simpler:

```java
import java.math.BigDecimal;
import java.util.Objects;

record NormalizedDecimal(BigDecimal value) {
    NormalizedDecimal {
        value = Objects.requireNonNull(value, "value")
            .stripTrailingZeros();
    }
}

NormalizedDecimal first =
    new NormalizedDecimal(new BigDecimal("1.0"));
NormalizedDecimal second =
    new NormalizedDecimal(new BigDecimal("1.00"));

System.out.println(first.equals(second)); // true with default equals/hashCode
```

After normalization, both records store equivalent canonical components. The compiler can generate default `equals`/`hashCode` without any custom logic.

Choose between the two approaches according to need:

- **Constructor normalization:** fits when a canonical storage form is part of the data contract and preserving the original input representation is unnecessary.
- **Custom `equals`/`hashCode`:** fits when original components must be preserved while equality follows another business rule, or when equivalence cannot simply be expressed by normalizing components.

Do not normalize if doing so discards needed information, such as input scale that matters for reporting or accounting workflows.

## 9. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Overriding only `equals`, keeping default `hashCode` | Two equal records can have different hashes. | Override both using the same rule. |
| `equals` uses rule A while `hashCode` normalizes using rule B | Violates hash contract. | Use the same canonical form or equivalence rule. |
| One-sided comparison or checking only an arbitrary component | Can break symmetry or transitivity. | Account for all fields participating in equality. |
| Ignoring the object's runtime type | Can mistakenly compare types with different meanings. | Check exact record type before reading components. |
| Using mutable components as the basis for equality/hash | Hash can change while record is used as a key. | Use immutable components or snapshot data. |
| Returning a constant hash for all instances | Hash collections can suffer severe performance degradation. | Compute hash from canonicalized data participating in equality. |
| Using `toString()` as equality or hash data | Depends on display format, not data contract. | Compare components using APIs with clear semantics. |
| Ignoring the copy invariant | A copy built from accessors may not equal the original record. | Test reconstruction through the canonical constructor. |

## 10. Testing Custom Equality

A test suite should cover `equals` properties, relationship with `hashCode`, and the copy invariant. Direct check example:

```java
import java.math.BigDecimal;

DecimalValue a = new DecimalValue(new BigDecimal("1.0"));
DecimalValue b = new DecimalValue(new BigDecimal("1.00"));
DecimalValue c = new DecimalValue(new BigDecimal("1.000"));

// Reflexive
if (!a.equals(a)) {
    throw new AssertionError("equals must be reflexive");
}

// Symmetric
if (a.equals(b) != b.equals(a)) {
    throw new AssertionError("equals must be symmetric");
}

// Transitive
if (a.equals(b) && b.equals(c) && !a.equals(c)) {
    throw new AssertionError("equals must be transitive");
}

// Equal objects must have equal hash codes.
if (a.equals(b) && a.hashCode() != b.hashCode()) {
    throw new AssertionError("equal values must have equal hash codes");
}

// Null and unrelated types.
if (a.equals(null) || a.equals("1.0")) {
    throw new AssertionError("unexpected equality");
}

// Record copy invariant.
DecimalValue copy = new DecimalValue(a.value());
if (!a.equals(copy)) {
    throw new AssertionError("copy invariant violated");
}
```

In real projects, place these cases into unit tests for the value type. Add domain boundary cases: negative numbers, zero, exponents, negative scales, very large values, and `null` data if allowed by the constructor. Do not assert that two distinct objects must always have different hashes, since hash collisions are valid.

## 11. Distinguishing `Map`/`Set` Equality by Collection Kind

A record's custom `equals`/`hashCode` affects collections that rely on standard equality:

| Collection | How equivalent keys/elements are determined |
| --- | --- |
| `HashMap`, `HashSet` | `hashCode()` combined with `equals()`. |
| `LinkedHashMap`, `LinkedHashSet` | Same equality semantics as corresponding hash collections. |
| `TreeMap`, `TreeSet` | Comparator or `compareTo()` returns `0`. |
| `IdentityHashMap` | Reference comparison using `==`. |

`TreeMap` and `TreeSet` use a comparator to determine whether two elements are equivalent. If the comparator is inconsistent with the record's `equals`, the collection may treat two objects as the same element even though `equals` returns `false`, or vice versa. Design comparators to be consistent with equality when full compliance with `Set`/`Map` contracts is needed.

`IdentityHashMap` intentionally ignores custom `equals` and `hashCode` because it uses key identity. Choose this collection only when the algorithm needs to distinguish specific instances.

## 12. When Should You Not Customize?

Keep the default implementation if:

- All components participate in the record's value according to their standard semantics.
- There is no special business equivalence rule.
- Input can be normalized in the constructor without losing information.
- Custom logic would make it harder for readers to understand why two records are equal.

If an entity has its own business identity, lifecycle, and mutable state, consider a regular class with a dedicated ID rather than forcing a record to model an entity. Records work best when value-based equality is what the system desires.

## 13. Checklist Before Overriding `equals`/`hashCode`

1. Is there a specific business rule that makes default equality unsuitable?
2. Which components truly determine the same value?
3. Is the `equals` rule reflexive, symmetric, transitive, consistent, and handling `null` properly?
4. Does every equal pair have the same `hashCode`?
5. Is the hash computed from the same rule or canonicalized form as `equals`?
6. Is the data participating in equality/hash immutable while used as a key?
7. Does a new record created from the original record's accessors equal the original record?
8. Could constructor normalization express the rule so the simpler default implementation can be kept?
9. Does the collection use equality, a comparator, or identity?
10. Do unit tests verify all properties and edge cases?

**Key Takeaway:** Customize `equals`/`hashCode` only when a specific business equality rule requires it. Both methods must share the same semantics, satisfy the `Object` contract, uphold the record copy invariant, and compute stable hashes from data participating in equality. If constructor normalization already expresses the rule, prefer it to keep the default implementation simple.

## Official Documentation

- [Java SE 26 API — `java.lang.Record`, equality and copy invariant contracts](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Record.html).
- [Java SE 26 API — `java.lang.Object`, `equals` and `hashCode` contracts](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Object.html).
- [Java SE 26 API — `java.math.BigDecimal`, `equals`, `compareTo`, and `stripTrailingZeros`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigDecimal.html).
- [Java Language Specification, Section 8.10 — Record Classes](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.10).
- [JEP 395 — Records, permanent feature in Java 16](https://openjdk.org/jeps/395).
