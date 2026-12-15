# StringBuilder.compareTo and Limits of Using Mutable Strings as Keys (Java 11+)

## 1. Objectives and context

`StringBuilder` is a **mutable character sequence**: `append`, `insert`, `replace`, and `setCharAt` can all change the content of the same object. Starting in **Java 11**, this class has a `compareTo(StringBuilder)` method and implements `Comparable<StringBuilder>`, allowing lexicographical comparison between two builders.

However, there is a critical difference: **`compareTo` compares content, whereas `StringBuilder`'s `equals` and `hashCode` still use the behavior inherited from `Object`, based on object identity.** Consequently, using a builder as a `Map` key or `Set` element can yield results contrary to the intuition of developers used to `String`. With `TreeMap`/`TreeSet`, mutating content can also break ordering invariants of the data structure.

This lesson clarifies:
- What `StringBuilder.compareTo` does and its compatibility since Java 11.
- Its relation to **UTF-16** Unicode representation: `char`, surrogate pairs, Unicode normalization, and natural language ordering.
- Why `compareTo(a, b) == 0` **does not imply** `a.equals(b)` for `StringBuilder`.
- Differences between `HashMap`/`HashSet` and `TreeMap`/`TreeSet` when using builders as keys or elements.
- How to convert to an immutable `String` for stable keys and content-based comparison.

## 2. How does `StringBuilder.compareTo` work?

Signature in Java 11 and later:

```java
public int compareTo(StringBuilder another)
```

`StringBuilder` implements `Comparable<StringBuilder>`. This method compares two character sequences **in lexicographical order**, following the rules of `CharSequence.compare`:

1. Compare each `char` value at matching positions from left to right.
2. At the first differing position, the sequence with the smaller `char` value comes first.
3. If all shared positions match, the **shorter** sequence comes first.
4. If both sequences have the same length and all `char` values match, the result is `0`.

The result must be interpreted by **sign**, not assumed to always be exactly `-1`, `0`, or `1`:

| `a.compareTo(b)` | Meaning |
| --- | --- |
| Less than `0` | Content of `a` precedes content of `b`. |
| Equal to `0` | Both builders currently contain **the same sequence of `char` values**, though they may be different objects. |
| Greater than `0` | Content of `a` follows content of `b`. |

Illustrative examples (inside a Java method, Java 11+):

```java
new StringBuilder("car").compareTo(new StringBuilder("cat")) < 0  // true
new StringBuilder("cat").compareTo(new StringBuilder("car")) > 0  // true
new StringBuilder("ca").compareTo(new StringBuilder("cat")) < 0   // true
new StringBuilder("cat").compareTo(new StringBuilder("cat")) == 0 // true
```

`compareTo` accepts **`StringBuilder`**, not `String` directly. If you already have an immutable string, you can compare `builder.toString().compareTo(text)` or use the data type suited to your workflow.

`another == null` throws `NullPointerException`. Do not use `compareTo` to check for `null` or to search substrings; it serves only to **compare the ordering of two character sequences**.

## 3. Core difference between `compareTo`, `equals`, and `hashCode`

Consider two objects with the same content:

```java
StringBuilder first  = new StringBuilder("cafe");
StringBuilder second = new StringBuilder("cafe");

System.out.println(first.compareTo(second) == 0);    // true
System.out.println(first.equals(second));            // false
System.out.println(first.toString().equals(second.toString())); // true
```

Explanation:
- `first.compareTo(second) == 0` means **equality of `char` sequences at the moment of comparison**.
- `first.equals(second)` invokes the inherited `Object.equals`, because `StringBuilder` **does not override `equals(Object)`**. Two objects created with two `new` calls have distinct identities.
- `hashCode()` is also `Object`'s behavior, **not** a hash code based on character content. Do not infer that two builders with the same text must have the same `hashCode`. Hash codes of two distinct objects may coincidentally collide, so do not use a specific hash value to prove identity.
- `String` is different: `String.equals`, `hashCode`, and `compareTo` all share contracts based on string content, making it suitable for text-based keys.

Consequence: `StringBuilder`'s natural ordering is **inconsistent with `equals`**. This is explicitly documented in the Java API, not a bug in `compareTo`.

The general `Comparable` convention recommends that `a.compareTo(b) == 0` and `a.equals(b)` yield the same boolean result. `StringBuilder` is a notable case because it violates this recommendation by design.

## 4. `HashMap` and `HashSet`: identity-based keys, not text-based

`HashMap` checks `hashCode` and then `equals` to locate matching keys. Because `StringBuilder` does not define content-based `equals`/`hashCode`:

```java
Map<StringBuilder, Integer> hashed = new HashMap<>();
StringBuilder key = new StringBuilder("id");

hashed.put(key, 7);
System.out.println(hashed.get(new StringBuilder("id"))); // null

key.append("-2");
System.out.println(hashed.get(key));                      // 7
System.out.println(hashed.get(new StringBuilder("id-2"))); // null
```

Three points to understand accurately:

1. `new StringBuilder("id")` is a **different object** from `key`. Despite matching initial text, `HashMap` does not find the key by content.
2. After `key.append("-2")`, `get(key)` **still finds the value** in typical cases, because the key is **that exact object** and its inherited `equals/hashCode` are identity-based. Do not claim that merely editing a builder's content automatically causes `HashMap` to lose the entry.
3. `new StringBuilder("id-2")` remains a different identity and therefore fails to find the entry, even though its text matches the edited content.

`HashSet<StringBuilder>` behaves similarly: two distinct builders with the same content can be stored as two separate elements, because uniqueness checks use `equals/hashCode`, not `compareTo`.

If the requirement is **lookup by text content** (user ID, name, token, path, etc.), `StringBuilder` is an unsuitable key type. Converting to `String` once the key is finalized is clearer and safer.

## 5. `TreeMap` and `TreeSet`: content comparison, yet mutable keys

`TreeMap` and `TreeSet` do not operate like hash tables. When using natural ordering (without passing a `Comparator`), they compare keys/elements via `compareTo`, so **two distinct `StringBuilder` objects with the same content can be treated as the same key**:

```java
TreeMap<StringBuilder, Integer> sorted = new TreeMap<>();
sorted.put(new StringBuilder("cat"), 1);
sorted.put(new StringBuilder("cat"), 2);

System.out.println(sorted.size());                      // 1
System.out.println(sorted.get(new StringBuilder("cat"))); // 2
```

`size() == 1` because the second `put` has `compareTo(...) == 0` against the existing key, updating the value for the comparator-equivalent key. This **does not** mean the two builders are equal under `equals`. `TreeSet` likewise treats two builders with equal content as one element under natural ordering.

### 5.1. Greater risk: mutating a key already inside the tree

The ordering of a `TreeMap` is established during insertion or lookup operations. If a builder's content is modified afterward, its comparison outcome against other keys can change **without the tree structure being re-sorted**.

```java
TreeMap<StringBuilder, Integer> unstable = new TreeMap<>();
StringBuilder middle = new StringBuilder("b");
unstable.put(new StringBuilder("a"), 1);
unstable.put(middle, 2);
unstable.put(new StringBuilder("c"), 3);

// Dangerous: mutating an already inserted key.
middle.replace(0, middle.length(), "z");
```

Lexicographically, the texts are now `a`, `z`, `c`. However, the tree still maintains links based on comparisons made before `b` turned into `z`. On the JDK used to verify the example below, key traversal produces `a,z,c` and `get(new StringBuilder("c"))` returns `null` even though the entry for `c` was inserted.

**Do not rely on the exact failure mode** (`null`, wrong order, or other behavior) when writing logic: the symptom depends on tree state and structure. The rule is **never mutate data that determines a key's ordering while it sits in a `TreeMap` or an element in a `TreeSet`**.

With `TreeMap`, an issue also exists even without mutating keys: equivalence under `compareTo == 0` is inconsistent with `equals`. This makes "same key" mean something different from `HashMap` and can violate `equals`-based `Map` contracts. The same applies to `TreeSet` versus `HashSet`.

## 6. Unicode: `compareTo` compares UTF-16 units

`StringBuilder` is a `CharSequence` holding Java `char` values. Each `char` is a **16-bit UTF-16 code unit**, not necessarily a human-perceived character or a complete Unicode code point.

Consequently, `StringBuilder.compareTo` follows **`char` order** and does not automatically perform:
- Unicode `NFC`/`NFD` normalization.
- Combining surrogate pairs to compare by **numeric code point value**.
- Case-insensitive comparison.
- Correct lexical sorting by language/locale (such as Vietnamese rules).

### 6.1. Same visual appearance does not guarantee the same code sequence

Two representations of “é”:
- `"\u00E9"`: one code point `U+00E9`.
- `"e\u0301"`: letter `e` and combining acute accent `U+0301`.

Both forms may render identically yet have **different `char` sequences**, so:

```java
StringBuilder composed = new StringBuilder("\u00E9");
StringBuilder decomposed = new StringBuilder("e\u0301");

System.out.println(composed.compareTo(decomposed) == 0); // false
```

If business rules require treating these two forms as equivalent under Unicode normalization, use `java.text.Normalizer` to produce a **`String` normalized in a consistent form** before comparing or putting into a map:

```java
String a = Normalizer.normalize(composed.toString(), Normalizer.Form.NFC);
String b = Normalizer.normalize(decomposed.toString(), Normalizer.Form.NFC);

System.out.println(a.equals(b)); // true
```

`Normalizer` resolves Unicode equivalence under the chosen form; it **does not replace** locale-specific lexical sorting algorithms.

### 6.2. UTF-16 order differs from code point order in some cases

A non-BMP character (code point greater than `U+FFFF`) is represented by **two `char`s** (a surrogate pair). For example, `U+10000` corresponds to `"\uD800\uDC00"`, whereas `U+E000` is a single `char`.

```java
StringBuilder bmp = new StringBuilder("\uE000");
StringBuilder supplementary = new StringBuilder("\uD800\uDC00");

System.out.println(Integer.signum(bmp.compareTo(supplementary))); // 1
System.out.println(Integer.compare(
        bmp.codePointAt(0), supplementary.codePointAt(0)));       // -1
```

By the first `char`, `0xE000 > 0xD800`, so `compareTo` returns a **positive** value. Yet by code point, `U+E000 < U+10000`, so `Integer.compare` returns **negative**. There is no contradiction: **these are two different ordering criteria**.

When text sorting must follow linguistic conventions, consider `java.text.Collator` for the appropriate `Locale` and test with real data. If using `Collator` as a `TreeMap` comparator, also define clearly when two strings are treated as *the same key*, because comparator equality `0` can differ from `String.equals` depending on configuration.

## 7. Complete Java 11+ example and actual run output

Save as **`BuilderCompareDemo.java`**. The example includes all imports and `main`, and compiles with `--release 11` on compilers supporting level 11.

```java
import java.text.Normalizer;
import java.util.HashMap;
import java.util.Map;
import java.util.TreeMap;

public class BuilderCompareDemo {
    public static void main(String[] args) {
        StringBuilder first = new StringBuilder("cafe");
        StringBuilder second = new StringBuilder("cafe");
        System.out.println("compareEqual=" + (first.compareTo(second) == 0));
        System.out.println("equalsEqual=" + first.equals(second));
        System.out.println("stringEqual=" + first.toString().equals(second.toString()));
        System.out.println("catVsCar=" +
                Integer.signum(new StringBuilder("cat").compareTo(new StringBuilder("car"))));
        System.out.println("caVsCat=" +
                Integer.signum(new StringBuilder("ca").compareTo(new StringBuilder("cat"))));

        Map<StringBuilder, Integer> hashed = new HashMap<>();
        StringBuilder mutableHashKey = new StringBuilder("id");
        hashed.put(mutableHashKey, 7);
        System.out.println("hashNewSameText=" + hashed.get(new StringBuilder("id")));
        mutableHashKey.append("-2");
        System.out.println("hashSameObjectAfterEdit=" + hashed.get(mutableHashKey));
        System.out.println("hashNewEditedText=" + hashed.get(new StringBuilder("id-2")));

        TreeMap<StringBuilder, Integer> sorted = new TreeMap<>();
        sorted.put(new StringBuilder("cat"), 1);
        sorted.put(new StringBuilder("cat"), 2);
        System.out.println("treeSizeSameText=" + sorted.size());
        System.out.println("treeNewSameText=" + sorted.get(new StringBuilder("cat")));

        TreeMap<StringBuilder, Integer> unstable = new TreeMap<>();
        StringBuilder middle = new StringBuilder("b");
        unstable.put(new StringBuilder("a"), 1);
        unstable.put(middle, 2);
        unstable.put(new StringBuilder("c"), 3);
        middle.replace(0, middle.length(), "z");
        StringBuilder traversal = new StringBuilder();
        for (StringBuilder key : unstable.keySet()) {
            if (traversal.length() > 0) traversal.append(",");
            traversal.append(key);
        }
        System.out.println("treeOrderAfterEdit=" + traversal);
        System.out.println("treeGetC=" + unstable.get(new StringBuilder("c")));

        StringBuilder work = new StringBuilder("id");
        String fixedKey = work.toString();
        Map<String, Integer> safe = new HashMap<>();
        safe.put(fixedKey, 99);
        work.append("-2");
        System.out.println("safeOldKey=" + safe.get("id"));
        System.out.println("safeNewText=" + safe.get("id-2"));

        StringBuilder composed = new StringBuilder("\u00E9");
        StringBuilder decomposed = new StringBuilder("e\u0301");
        System.out.println("unicodeSameUnits=" + (composed.compareTo(decomposed) == 0));
        System.out.println("unicodeSameNFC=" +
                Normalizer.normalize(composed.toString(), Normalizer.Form.NFC)
                .equals(Normalizer.normalize(decomposed.toString(), Normalizer.Form.NFC)));
        StringBuilder bmp = new StringBuilder("\uE000");
        StringBuilder supplementary = new StringBuilder("\uD800\uDC00");
        System.out.println("utf16Ordering=" + Integer.signum(bmp.compareTo(supplementary)));
        System.out.println("codePointOrdering=" +
                Integer.compare(bmp.codePointAt(0), supplementary.codePointAt(0)));
    }
}
```

Compile and run with a JDK supporting Java 11 level (e.g., JDK 17/21/24):

```bash
javac --release 11 BuilderCompareDemo.java
java BuilderCompareDemo
```

**Output verified on JDK 24:**

```text
compareEqual=true
equalsEqual=false
stringEqual=true
catVsCar=1
caVsCat=-1
hashNewSameText=null
hashSameObjectAfterEdit=7
hashNewEditedText=null
treeSizeSameText=1
treeNewSameText=2
treeOrderAfterEdit=a,z,c
treeGetC=null
safeOldKey=99
safeNewText=null
unicodeSameUnits=false
unicodeSameNFC=true
utf16Ordering=1
codePointOrdering=-1
```

How to read the output:
- The first three lines confirm that equality under `compareTo` does not mean equality under `equals` for builders.
- `catVsCar=1` and `caVsCat=-1` are **comparison signs**, normalized via `Integer.signum` for readability.
- `HashMap` looks up by the **same object** `mutableHashKey`, not by a new builder with the same content.
- `TreeMap` treats two builders containing `"cat"` as the same sort key; mutating a builder inside the tree breaks ordering invariants. The two lines `treeOrderAfterEdit`/`treeGetC` are symptoms observed on the tested JDK, **not guaranteed results** across all tree states.
- The `String fixedKey` key does not change when `work.append("-2")` runs.
- The last two Unicode lines confirm the difference between UTF-16 code unit comparison and code point comparison.

## 8. Solution: freeze content into an immutable `String` before using as a key

In most problems requiring lookup by **string content**, use a builder to **construct** the string and use the finalized `String` as the key:

```java
StringBuilder draft = new StringBuilder();
draft.append("customer").append('-').append(42);

String key = draft.toString(); // immutable snapshot of current content
Map<String, Integer> counters = new HashMap<>();
counters.put(key, 1);

draft.append("-edited"); // Does not affect the frozen key
System.out.println(counters.get("customer-42")); // 1
```

The pattern above is an **illustrative code snippet inside a method**; `import java.util.Map;` and `import java.util.HashMap;` are needed when running in a standalone class.

Benefits:
1. `String.equals/hashCode` compare by content; creating another string with the same text still finds the key.
2. Mutating the `StringBuilder` afterward does not alter the stored `String key`.
3. `TreeMap<String, ...>` and `TreeSet<String>` have natural ordering consistent with `String.equals` for `String` instances.
4. If data may have different equivalent Unicode representations, normalize content **before** creating the key; if case-insensitivity or custom concatenation rules are needed, define an explicit normalization rule and apply it consistently on both insertion and lookup.

You may choose a custom immutable key type when a key has multiple components, provided `equals/hashCode` (and `compareTo` if sorting is needed) have clear contracts and key-determining fields do not mutate while inside the collection.

## 9. Common mistakes and proper handling

| Situation | Misconception | Correct handling |
| --- | --- | --- |
| `a.compareTo(b) == 0` yet `a.equals(b)` is `false` | Assuming `compareTo` and `equals` both compare content. | `StringBuilder` inherits `Object.equals`; use `a.toString().equals(b.toString())` if content equality is needed. |
| `HashMap<StringBuilder, V>` misses a new builder with the same text | Assuming the hash map compares text inside builders. | Switch keys to `String`; `HashMap` uses the key's `equals/hashCode`. |
| Appended to a builder and `get(key)` on `HashMap` still works | Assuming mutating keys is never risky. | That happens only because builder identity did not change; it is still wrong when business logic needs content-based keys. |
| `TreeMap` merges two different builders with identical content | Assuming `TreeMap` also follows `Object.equals`. | It uses `compareTo` for ordering/key equivalence; prefer immutable `String`. |
| Mutating a builder already inserted into `TreeMap`/`TreeSet` | Assuming the collection re-sorts itself automatically. | Never mutate ordering-determining keys/elements; build a new `String` and update the collection via proper operations. |
| Two strings look alike yet `compareTo != 0` | Assuming `compareTo` normalizes Unicode automatically. | Consider `Normalizer` per business requirements. |
| Comparison order differs from code point values or Vietnamese order | Assuming `compareTo` is a linguistic sorter. | Understand UTF-16 rules; use code-point comparison or `Collator` when genuinely required. |

**Concurrency note:** `StringBuilder` is not designed for safe unsynchronized concurrent access/mutation across multiple threads. Comparison results depend on content at read time; do not mutate a builder during sorting/comparison operations or while the object participates in order-based data structures.

## 10. Self-check

**Question 1.** Do two objects `new StringBuilder("java")` and `new StringBuilder("java")` have `compareTo == 0`? Do they have `equals == true`?

**Answer:** `compareTo == 0` is **yes**, because they share the same `char` sequence; `equals == true` is **no**, because they are two distinct objects.

**Question 2.** A `HashMap<StringBuilder, Integer>` had `put(key, 1)`, and then `key.append("!")` was called. Can we say for sure the entry is lost due to a hash change?

**Answer:** **No.** `StringBuilder` inherits `Object.hashCode/equals`, so mutating builder content does not automatically alter its identity behavior. `get(key)` with the same reference usually still returns the entry. The problem is that you cannot look it up with another builder holding the same text; custom keys with content-based `equals/hashCode` carry the hash-change risk.

**Question 3.** Why can `TreeMap<StringBuilder,V>` have `size() == 1` after two `put` calls using two different builders containing `"a"`?

**Answer:** Because `TreeMap` uses `compareTo` to decide whether two keys are equivalent; identical content produces `0`.

**Question 4.** After inserting into a `TreeMap`, should you use `replace` to edit the builder acting as a key?

**Answer:** **No.** Editing can change comparison results without re-sorting the tree structure, causing corrupted ordering or failed lookups.

**Question 5.** `"\u00E9"` and `"e\u0301"` look similar. Does `StringBuilder.compareTo` return `0`?

**Answer:** **No.** Their `char` sequences differ; if canonical Unicode equivalence is desired, normalize consistently (e.g., `Normalizer.Form.NFC`) before comparing or creating keys.

**Question 6.** For Unicode strings containing non-BMP code points, can you assume `compareTo` orders by code point?

**Answer:** **No.** `compareTo` is based on individual UTF-16 `char` code units. Use an appropriate comparison algorithm if code-point or linguistic ordering is required.

## 11. Conclusion and references

- `StringBuilder.compareTo(StringBuilder)` was added in **Java 11**, comparing content by UTF-16 `char` values.
- `StringBuilder` **does not override `equals/hashCode`**, so `compareTo == 0` and `equals == true` can disagree.
- `HashMap`/`HashSet` follow the `equals/hashCode` contract, while `TreeMap`/`TreeSet` use ordering comparison when no custom comparator is supplied. `StringBuilder` can expose major differences between these two collection families.
- Keys/elements used for ordering in a tree **must not have their ordering-determining content mutated** while inside the tree.
- For text-based keys, use an immutable `String` produced via `builder.toString()`; add Unicode normalization or locale collation only when business requirements call for it.

Applicable official API documentation:
- [Java SE 11 — StringBuilder (`compareTo`, `equals` note)](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/StringBuilder.html).
- [Java SE 11 — CharSequence.compare](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/CharSequence.html#compare(java.lang.CharSequence,java.lang.CharSequence)).
- [Java SE 25 — Comparable and consistency-with-`equals` contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Comparable.html).
- [Java SE 25 — TreeMap and ordering requirements](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeMap.html).
- [Java SE 25 — Normalizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html).