# Distinguishing equals from compareTo in BigDecimal

BigDecimal has two common ways to compare: equals() and compareTo(). They do not answer the same question. equals() checks both numeric value and scale, whereas compareTo() compares numeric value and ignores scale differences.

Therefore, the two objects new BigDecimal("2.0") and new BigDecimal("2.00") have the same numeric value yet equals() returns false, while compareTo() returns 0. This difference directly affects HashSet/HashMap and TreeSet/TreeMap: collections based on equals/hashCode can hold both, while collections sorted by BigDecimal's natural ordering treat them as the same key or element.

When processing business decimals, determine whether "equal" means the same numeric value or the same representation as well. Choose the comparison operation and normalization method matching that meaning to avoid lookup, deduplication, or data-overwriting bugs.

## 1. BigDecimal Stores Numeric Value Along with Scale

You can understand BigDecimal's value through two components:

- Unscaled value: an integer without a decimal point.
- Scale: the number of decimal digits, following the formula value = unscaled value × 10 to the power of negative scale.

Example:

| Construction | Unscaled value | Scale | Numeric value |
| --- | ---: | ---: | ---: |
| `new BigDecimal("2.0")` | 20 | 1 | 2 |
| `new BigDecimal("2.00")` | 200 | 2 | 2 |
| `new BigDecimal("200")` | 200 | 0 | 200 |

The first two values represent the same number with different scales. Scale can carry meaning in some domains: declared decimal places, measurement precision, or currency format. However, in other domains, scale is only a representation detail and two values with the same arithmetic value must be treated as equivalent.

BigDecimal is immutable. Operations return a new BigDecimal, so comparisons do not modify either operand.

## 2. equals(): Comparing Value and Scale

BigDecimal's equals(Object) returns true when two objects have the same numeric value and the same scale. Different scales are not equal under equals, even when compareTo yields 0:

```java
BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");
BigDecimal c = new BigDecimal("2.0");

System.out.println(a.equals(b)); // false
System.out.println(a.equals(c)); // true
```

equals() is appropriate when representation is part of the identity being compared. For example, if an application intentionally distinguishes values recorded with one versus two decimal places, scale is part of the data contract.

With BigDecimal, do not infer that two numbers having the same mathematical value must have equals return true. The class's rule intentionally keeps scale in the equals comparison.

## 3. compareTo(): Comparing Numeric Value

compareTo(BigDecimal) compares arithmetic order. It ignores scale differences if the numeric values are equal:

```java
BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");
BigDecimal c = new BigDecimal("2.01");

System.out.println(a.compareTo(b)); // 0
System.out.println(a.compareTo(c)); // số âm
System.out.println(c.compareTo(a)); // số dương
```

The compareTo result has three meanings:

- Negative number: left value is less than right value.
- 0: the two values are arithmetically equal.
- Positive number: left value is greater than right value.

Do not assume the result is always strictly -1 or 1. Check less than 0, equal to 0, or greater than 0, or use it directly in conditions.

compareTo() is appropriate when needing to check whether monetary amounts are arithmetically equal, compare thresholds, sort, or determine order among decimal values.

## 4. Direct Comparison Examples

| Expression | Result | Reason |
| --- | --- | --- |
| `new BigDecimal("2.0").equals(new BigDecimal("2.00"))` | false | Scale 1 differs from scale 2 |
| `new BigDecimal("2.0").compareTo(new BigDecimal("2.00"))` | 0 | Same numeric value 2 |
| `new BigDecimal("2.00").compareTo(new BigDecimal("2.01"))` | Negative number | 2 is less than 2.01 |
| `new BigDecimal("-2.0").compareTo(new BigDecimal("-2.00"))` | 0 | Same negative value 2 |
| `new BigDecimal("0.0").equals(new BigDecimal("0.00"))` | false | Different scales |
| `new BigDecimal("0.0").compareTo(new BigDecimal("0.00"))` | 0 | Both have numeric value 0 |

Examples with negative numbers also follow standard arithmetic comparison. Different scales do not change sign or arithmetic ordering.

## 5. hashCode() Goes with equals()

The Object.hashCode() contract requires two objects equal under equals() to have the same hash code. BigDecimal fulfills that contract, and its hash code takes scale into account.

Therefore:

```java
BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.equals(b)); // false
System.out.println(a.hashCode() == b.hashCode()); // false với hai giá trị này
```

Do not use hash code to check whether two BigDecimals have the same numeric value. Hash code only serves hash structures; two different objects can still collide on hash code, and two BigDecimals with the same numeric value but different scales can have different hash codes.

If equals returns true then hashCode must be identical. The converse is not guaranteed: identical hash codes do not prove equals is true.

## 6. Impact in HashSet and HashMap

HashSet and HashMap identify keys/elements using the hashCode() and equals() contract. Because BigDecimal's equals distinguishes scale, the two values 2.0 and 2.00 are two different elements/keys:

```java
Set<BigDecimal> values = new HashSet<BigDecimal>();
values.add(new BigDecimal("2.0"));
values.add(new BigDecimal("2.00"));

System.out.println(values.size()); // 2
System.out.println(values.contains(new BigDecimal("2.0"))); // true
System.out.println(values.contains(new BigDecimal("2.000"))); // false
```

The element 2.000 is not found because its equals has a different scale than both 2.0 and 2.00.

Similarly with HashMap:

```java
Map<BigDecimal, String> labels = new HashMap<BigDecimal, String>();
labels.put(new BigDecimal("2.0"), "one decimal");
labels.put(new BigDecimal("2.00"), "two decimals");

System.out.println(labels.size()); // 2
System.out.println(labels.get(new BigDecimal("2.0"))); // one decimal
System.out.println(labels.get(new BigDecimal("2.000"))); // null
```

If business logic treats different scales as the same arithmetic key, using BigDecimal directly as a hash key will not express that rule accurately. Keys must be normalized before inserting into the map, or a dedicated domain key must be designed.

## 7. Impact in TreeSet and TreeMap

TreeSet and TreeMap rely on a comparator or the natural ordering of elements/keys. BigDecimal's natural ordering uses compareTo(). When compareTo returns 0, the sorted collection considers the two values equivalent in order:

```java
Set<BigDecimal> values = new TreeSet<BigDecimal>();
values.add(new BigDecimal("2.0"));
values.add(new BigDecimal("2.00"));

System.out.println(values.size()); // 1
System.out.println(values.contains(new BigDecimal("2.000"))); // true
```

TreeSet keeps only one element in the group where compareTo equals 0. Thus the result differs from HashSet: HashSet keeps both 2.0 and 2.00, while TreeSet treats them as one element under natural ordering.

With TreeMap, putting a new key where compareTo equals 0 updates the value associated with the existing equivalent key:

```java
Map<BigDecimal, String> labels = new TreeMap<BigDecimal, String>();
labels.put(new BigDecimal("2.0"), "first");
labels.put(new BigDecimal("2.00"), "second");

System.out.println(labels.size()); // 1
System.out.println(labels.get(new BigDecimal("2.000"))); // second
```

This is correct behavior per the comparator contract of a sorted map. If the application needs to distinguish scales, TreeMap/TreeSet with BigDecimal's natural ordering is not suitable for representing that distinction.

## 8. BigDecimal Has Natural Ordering Inconsistent with equals

In Java, Comparable recommends that natural ordering be consistent with equals: x.compareTo(y) == 0 should be equivalent to x.equals(y). However, this is a strong recommendation, not a mandatory requirement for every class.

BigDecimal is a case explicitly noted in the API documentation as having natural ordering inconsistent with equals:

- equals distinguishes scale.
- compareTo compares numeric value and ignores scale.

This is not a bug in HashSet or TreeSet. Each collection follows its own comparison contract:

| Collection | Duplicate detection mechanism | BigDecimal 2.0 and 2.00 |
| --- | --- | --- |
| HashSet | hashCode + equals | Two elements |
| HashMap | key hashCode + equals | Two keys |
| Natural TreeSet | compareTo | One element |
| Natural TreeMap | compareTo | One key |
| List | Does not deduplicate on add | Can contain both |

When using a BigDecimal across multiple collection types, keep expectations about equality consistent. If one structure treats two values as one while another treats them as two, data flows can cause surprises.

## 9. Zero and Different Scales

Zero also has scale differences:

```java
BigDecimal zero1 = new BigDecimal("0");
BigDecimal zero2 = new BigDecimal("0.00");

System.out.println(zero1.equals(zero2)); // false
System.out.println(zero1.compareTo(zero2)); // 0
```

This can occur in sum calculations, division results, or data received from multiple sources. If using zero as a key or sentinel check, decide whether scale matters.

BigDecimal does not maintain a separate negative zero value in the arithmetic sense. An input string like "-0.00" still represents the zero value; scale may be preserved in the representation.

## 10. stripTrailingZeros() to Normalize Representation

If business logic treats arithmetically equal values as equivalent and scale is not meaningful, stripTrailingZeros() can produce a normalized representation by dropping unnecessary decimal zeros:

```java
BigDecimal a = new BigDecimal("2.0").stripTrailingZeros();
BigDecimal b = new BigDecimal("2.00").stripTrailingZeros();

System.out.println(a.equals(b)); // true
System.out.println(a); // 2
System.out.println(b); // 2
```

When normalized this way, two values with the same arithmetic value generally become BigDecimals with the same unscaled value and scale, so equals/hashCode are consistent for key purposes.

### 10.1. Note on Negative Scale

stripTrailingZeros() can produce a BigDecimal with negative scale. Example:

```java
BigDecimal value = new BigDecimal("1000");
BigDecimal normalized = value.stripTrailingZeros();

System.out.println(normalized); // 1E+3
System.out.println(normalized.scale()); // -3
System.out.println(normalized.compareTo(value)); // 0
```

The numeric value is still 1000, yet the representation has turned into exponent form with scale -3. Therefore:

- Only use this normalization when scale is not business data that must be kept.
- Do not use the normalized representation directly as display content if a fixed number of decimal places is required.
- If two digits need to be displayed, apply display scale in a separate formatting step.
- If a fixed scale is needed in the domain, normalize using the specified domain scale instead of stripping trailing zeros.

For zero, stripTrailingZeros() returns the canonical zero representation with scale 0. This also means 0.00 does not retain scale 2 after normalization.

## 11. Normalizing to a Fixed Business Scale

Some domains specify every value has the same scale, such as monetary amounts stored to two decimal places. Then values can be normalized to the fixed scale before comparing or keying:

```java
static BigDecimal normalizeMoney(BigDecimal amount) {
    return amount.setScale(2, RoundingMode.UNNECESSARY);
}

BigDecimal a = normalizeMoney(new BigDecimal("2.0"));
BigDecimal b = normalizeMoney(new BigDecimal("2.00"));

System.out.println(a.equals(b)); // true
```

UNNECESSARY ensures that bringing to scale 2 does not have to drop non-zero digits. A value of 2.001 will throw ArithmeticException instead of silently rounding.

If business logic permits rounding, use an explicitly specified RoundingMode. Do not choose an arbitrary rounding mode just to force values to the same scale; normalization may alter the numeric value.

Fixed scale is only suitable when the domain genuinely defines that scale. Do not force every BigDecimal in the system to two digits if there are quantities requiring different precision, such as exchange rates, interest rates, or scientific measurements.

## 12. Choosing Comparison Method by Purpose

| Business question | Appropriate check |
| --- | --- |
| Do two representations have the same value and the same scale? | `a.equals(b)` |
| Do two numbers have the same numeric value, regardless of scale? | `a.compareTo(b) == 0` |
| Is a arithmetically less than b? | `a.compareTo(b) < 0` |
| Is a arithmetically greater than b? | `a.compareTo(b) > 0` |
| Do two values need to serve as an arithmetic hash key? | Normalize to the same representation before using equals/hashCode |
| Need to preserve scale differences as part of data? | Keep scale and use equals/hashCode |
| Need a sorted collection treating arithmetically equal values as one? | TreeSet/TreeMap with natural ordering may be suitable |
| Need a sorted collection that still distinguishes scale? | Use a comparator with a scale tie-breaker or an explicit domain key |

Do not write a helper named isEqual() without documenting whether equality is by representation or by arithmetic value. Names like sameNumericValue() or sameRepresentation() express the contract more accurately.

## 13. Comparator When Ordering Needs to Distinguish Scale

If needing to sort by numeric value while still distinguishing 2.0 and 2.00 in a sorted collection, a comparator can compare arithmetically first, then use scale as a secondary criterion:

```java
Comparator<BigDecimal> numericThenScale =
        new Comparator<BigDecimal>() {
            @Override
            public int compare(BigDecimal left, BigDecimal right) {
                int byValue = left.compareTo(right);
                if (byValue != 0) {
                    return byValue;
                }
                if (left.scale() < right.scale()) {
                    return -1;
                }
                if (left.scale() > right.scale()) {
                    return 1;
                }
                return 0;
            }
        };

Set<BigDecimal> values = new TreeSet<BigDecimal>(numericThenScale);
values.add(new BigDecimal("2.0"));
values.add(new BigDecimal("2.00"));

System.out.println(values.size()); // 2
```

This comparator keeps arithmetic order as the primary criterion and uses scale to distinguish representations when numeric values are equal. For BigDecimal, if compareTo returns 0 and scales are equal then equals also returns true. Therefore this comparator is consistent with equals.

If there are other attributes that must be distinguished, include them in secondary criteria so the comparator accurately reflects key identity. A comparator used for TreeSet/TreeMap must have consistent ordering and transitivity.

## 14. Stream distinct and sorted Since Java 8

When using the Stream API, distinct() deduplicates based on equals/hashCode, whereas sorted() does not automatically remove elements where compareTo equals 0:

```java
List<BigDecimal> values = Arrays.asList(
        new BigDecimal("2.0"),
        new BigDecimal("2.00"));

System.out.println(values.stream().distinct().count()); // 2
System.out.println(values.stream().sorted().count());   // 2
```

distinct() keeps both because equals returns false. sorted() only sorts; it does not turn a List into a Set. If collecting into a TreeSet, TreeSet's compareTo rule then decides whether the two values are kept separately.

The Stream API was introduced in Java 8; the equals/compareTo and collection semantics described above still apply to Java 5 code. With a Java 5 baseline, use corresponding loops and collections instead of Stream.

## 15. Common Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Using equals to compare monetary values | 2.0 and 2.00 are considered different | Use compareTo == 0 if scale does not matter |
| Using compareTo when scale is data that must be distinguished | Two representations with different scales are considered equivalent | Use equals or a domain key |
| Thinking HashSet and TreeSet have the same duplicate rule | Different collection sizes | Understand HashSet uses equals/hashCode, TreeSet uses comparator |
| Using BigDecimal as HashMap key but looking up with different scale | Stored key is not found | Normalize keys using a single rule |
| Thinking identical hashCodes prove two numbers are equal | Hash collisions can occur | Use equals or compareTo according to purpose |
| Calling stripTrailingZeros() forgetting negative scale | Output may become exponent form | Separate key normalization from formatting |
| Normalizing with setScale using arbitrary rounding | May alter business values | Use specified scale and rounding mode |
| Using == for two BigDecimals | Compares reference identity | Use equals or compareTo |
| Thinking a sorted List automatically drops values with compareTo equal to 0 | List still contains both elements | Only Set/Map apply collection uniqueness rules |
| Comparator returning 0 for two keys that must be distinguished | TreeSet/TreeMap merge them | Add secondary criterion like scale or domain ID |

## 16. Practice Exercises

### Exercise 1 — Same Numeric Value

With a = new BigDecimal("5.0") and b = new BigDecimal("5.00"), what are the results of equals and compareTo?

**Answer:** a.equals(b) is false because scales differ; a.compareTo(b) is 0 because numeric values are equal.

### Exercise 2 — HashSet

Add 5.0 and 5.00 to a HashSet. How many elements does the set have?

**Answer:** Two elements, because HashSet uses hashCode/equals and BigDecimal.equals distinguishes scale.

### Exercise 3 — TreeSet

Add 5.0 and 5.00 to a natural-order TreeSet. How many elements does the set have?

**Answer:** One element, because compareTo returns 0 and TreeSet uses natural ordering to determine equivalent elements.

### Exercise 4 — HashMap Lookup

Put key 10.00 into a HashMap then call get with key 10.0. Why might null be returned?

**Answer:** The two keys differ under equals due to different scales; keys must be normalized or looked up with the same representation.

### Exercise 5 — Normalization

When scale is not meaningful and BigDecimal needs to be used as a hash key by numeric value, what approach can be used?

**Answer:** Normalize consistently with stripTrailingZeros() before inserting into HashMap/HashSet. Remember the result may have negative scale and should not be used directly as a display string.

### Exercise 6 — Fixed Scale

The domain requires all values to have scale 2 and rejects any operation requiring rounding. Which API is used?

**Answer:** setScale(2, RoundingMode.UNNECESSARY); a value like 2.001 will throw ArithmeticException.

### Exercise 7 — Sorted Collection Needing to Distinguish Scale

Wanting TreeSet to sort by numeric value while still keeping both 3.0 and 3.00, what needs to be done?

**Answer:** Pass a Comparator comparing with compareTo first, then using scale as a secondary criterion when compareTo returns 0.

## Key Takeaways

- BigDecimal.equals() compares both numeric value and scale; compareTo() only compares numeric value.
- 2.0 and 2.00: equals is false, compareTo is 0.
- hashCode() conforms to equals; do not use hash code to check arithmetic equality.
- HashSet/HashMap use equals/hashCode; natural TreeSet/TreeMap use compareTo and can merge values with different scales.
- BigDecimal's natural ordering is inconsistent with equals; this is documented API behavior.
- stripTrailingZeros() can normalize representation yet create negative scale; separate key normalization from display formatting.
- If the domain specifies a fixed scale, normalize using setScale() and an explicit rounding mode.
- Use compareTo() for arithmetic comparison, equals() when scale is part of identity; do not use == to compare BigDecimal values.
- When using a sorted collection and needing to distinguish scale, add a secondary criterion to the Comparator.
