# CharSequence.compare and Lexicographical Order in Java 11+

## 1. Objective: what order are strings compared in?

In Java, `String`, `StringBuilder`, `StringBuffer`, and several other types all represent character sequences through the `CharSequence` interface. When you need to order or determine which of two character sequences comes before/after the other, starting in **Java 11** there is a static method:

```java
int result = CharSequence.compare(first, second);
```

The `CharSequence.compare(CharSequence cs1, CharSequence cs2)` method compares **in lexicographical order** based on individual `char` values. The method remains in modern Java and can be used when compiling for Java 11 and later.

**Crucial point in the Unicode topic:** this is a comparison of **the numeric code values of UTF-16 units**, not word sorting according to Vietnamese or another natural language. To sort personal names, accented words, or text by linguistic rules, choose another solution such as `java.text.Collator`.

## 2. Data types, syntax, and return value

```java
public static int compare(CharSequence cs1, CharSequence cs2)
```

Both arguments are `CharSequence`, so you can mix objects of different classes:

```java
CharSequence left = "Java";
CharSequence right = new StringBuilder("Java");

int result = CharSequence.compare(left, right); // 0
```

Meaning of the result:

| Result | Meaning |
| --- | --- |
| `< 0` | `cs1` comes **before** `cs2` |
| `== 0` | Both sequences have **the same length and the same `char` units** |
| `> 0` | `cs1` comes **after** `cs2` |

Do not rely on an assumption that the result is always `-1`, `0`, or `1`. The API contract only guarantees **negative sign / zero / positive sign**. If you need to normalize to three values, use `Integer.signum(CharSequence.compare(a, b))`.

Unlike `String.compareTo(String)` (which accepts only `String`), `CharSequence.compare` can compare content across `String`, `StringBuilder`, `StringBuffer`, or other classes implementing `CharSequence`. This is why it is useful when handling multiple text data sources.

## 3. Lexicographical comparison mechanism

Suppose there are two sequences `a` and `b`. Java compares position by position from left to right:

1. Find the first index `k` where `a.charAt(k)` and `b.charAt(k)` differ.
2. Whichever `char` has the **smaller numeric value**, its containing sequence comes first.
3. If all `char`s in the common prefix match, the **shorter sequence comes first**; if lengths are equal, the result is `0`.

Example rules, looking at result sign:

| Comparison | Sign | Explanation |
| --- | --- | --- |
| `compare("abc", "abd")` | Negative | `'c' < 'd'` at the first differing character |
| `compare("cat", "catalog")` | Negative | `"cat"` is a prefix of `"catalog"` |
| `compare("catalog", "cat")` | Positive | Same prefix, but longer |
| `compare("Java", new StringBuilder("Java"))` | `0` | Exact same `char` content despite different classes |
| `compare("Z", "a")` | Negative | `'Z'` (90) is less than `'a'` (97) |
| `compare("file10", "file2")` | Negative | At the first differing character, `'1' < '2'` |

This ordering relies on `char` codes and does not automatically handle natural numeric order: `"file10"` can come before `"file2"`. It is also **case-sensitive** and does not strip accents or normalize Unicode.

## 4. Complete runnable Java example

Create the file **`CharSequenceCompareDemo.java`** with the following code. The program needs no libraries outside the JDK:

```java
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.List;

public class CharSequenceCompareDemo {
    private static String sign(CharSequence left, CharSequence right) {
        return Integer.toString(Integer.signum(CharSequence.compare(left, right)));
    }

    public static void main(String[] args) {
        CharSequence a = "Java";
        CharSequence b = new StringBuilder("Java");
        System.out.println("same content: " + (CharSequence.compare(a, b) == 0));
        System.out.println("equals objects: " + a.equals(b));
        System.out.println("abc vs abd: " + sign("abc", "abd"));
        System.out.println("cat vs catalog: " + sign("cat", "catalog"));
        System.out.println("Z vs a: " + sign("Z", "a"));
        System.out.println("file10 vs file2: " + sign("file10", "file2"));

        String composed = "\u00E9";
        String decomposed = "e\u0301";
        System.out.println("raw same: " + (CharSequence.compare(composed, decomposed) == 0));
        System.out.println("NFC same: " + (CharSequence.compare(
                Normalizer.normalize(composed, Normalizer.Form.NFC),
                Normalizer.normalize(decomposed, Normalizer.Form.NFC)) == 0));

        List<CharSequence> words = new ArrayList<>();
        words.add(new StringBuilder("Beta"));
        words.add("Alpha");
        words.add(new StringBuffer("Alpine"));
        words.sort(CharSequence::compare);
        System.out.println("sorted: " + words);

        String emoji = new String(Character.toChars(0x1F600));
        String privateUse = "\uE000";
        System.out.println("emoji UTF16 < U+E000: " + (CharSequence.compare(emoji, privateUse) < 0));
        System.out.println("emoji codePoint > U+E000: " + (emoji.codePointAt(0) > privateUse.codePointAt(0)));
    }
}
```

Compile and run with JDK 11 or later (the code above is Java 11 compatible):

```bash
javac --release 11 CharSequenceCompareDemo.java
java CharSequenceCompareDemo
```

**Verified output:**

```text
same content: true
equals objects: false
abc vs abd: -1
cat vs catalog: -1
Z vs a: -1
file10 vs file2: -1
raw same: false
NFC same: true
sorted: [Alpha, Alpine, Beta]
emoji UTF16 < U+E000: true
emoji codePoint > U+E000: true
```

Note that `sign(...)` **explicitly converts the result to `-1/0/1`** via `Integer.signum`; this is not guaranteed by `CharSequence.compare` itself. The program uses `List<CharSequence>` to demonstrate sorting different `CharSequence` implementations using the method reference `CharSequence::compare`.

## 5. How does `CharSequence.compare` differ from `equals`?

`CharSequence` **does not specify a common `equals` contract** across all implementing classes. For example:

```java
CharSequence a = "Java";
CharSequence b = new StringBuilder("Java");

System.out.println(CharSequence.compare(a, b) == 0); // true
System.out.println(a.equals(b));                      // false
```

`compare(a, b) == 0` means **the `char`-based contents have the same order and length**, whereas `a.equals(b)` may differ due to how each class defines `equals`. For `String`, `equals` requires the argument to be another `String` with the same content; `StringBuilder` does not follow `String`'s content-comparison rule.

When you only need to check whether a `String` has the same character sequence as a `CharSequence`, you can also use:

```java
String s = "Java";
CharSequence builder = new StringBuilder("Java");
boolean sameText = s.contentEquals(builder); // true
```

**Practical consequence:** do not use `CharSequence::compare` as the comparator for a `TreeSet<CharSequence>` or `TreeMap<CharSequence, ...>` if the application needs to distinguish objects with the same content whose `equals` differ. Ordered collections can treat two elements as the same key when the comparator returns `0`, even if their `equals` returns `false`.

## 6. Unicode: UTF-16 order is not code point order

In Java, `CharSequence.length()` measures the number of **16-bit `char` units**, not necessarily user-perceived characters or Unicode code points.

A character outside the **Basic Multilingual Plane (BMP)** is represented by a **surrogate pair**, i.e., two UTF-16 `char` units. The `CharSequence.compare` method operates on those two `char` units sequentially, and **does not combine surrogate pairs into one code point before comparing**.

Example in the program:

- `emoji` is built from Unicode code point **U+1F600**; in UTF-16 it begins with high surrogate `\uD83D`.
- `privateUse` holds code point **U+E000**; this is a private-use character in the BMP, used only as a numeric comparison example.
- Compared by **UTF-16 units**: `\uD83D < \uE000`, so `CharSequence.compare(emoji, privateUse) < 0` is `true`.
- Compared by **code point value**: `0x1F600 > 0xE000`, so `emoji.codePointAt(0) > privateUse.codePointAt(0)` is also `true`.

There is no contradiction: the two expressions use **two different ordering rules**. If a system requires code point order, build a comparator that reads `codePoints()` and compares code points one by one; do not assume `CharSequence.compare` does that.

In addition, a **grapheme cluster** (user-perceived character) can consist of multiple code points, such as a base letter + combining mark. Ordering by `char`, by code point, and by linguistic rules are three separate problems.

## 7. Unicode normalization: looking alike can still differ

Some Unicode characters can be represented by multiple equivalent code sequences. For example, the letter `é` can be:

- `"\u00E9"`: one code point U+00E9 (precomposed character).
- `"e\u0301"`: letter `e` + combining acute accent U+0301 (two code points).

These two representations may look identical yet have **different `char` sequences**, so `CharSequence.compare` does not return `0` when compared directly.

If the problem needs canonically equivalent Unicode forms to be treated as equal, **normalize both sides to the same form** such as NFC before comparing:

```java
import java.text.Normalizer;

String left = "\u00E9";
String right = "e\u0301";

String n1 = Normalizer.normalize(left, Normalizer.Form.NFC);
String n2 = Normalizer.normalize(right, Normalizer.Form.NFC);

boolean sameAfterNfc = CharSequence.compare(n1, n2) == 0; // true
```

`Normalizer` is a standard Java API and remains useful when data arrives from different sources. **Normalization is not synonymous with stripping accents, changing case, or sorting linguistically**. Choose NFC/NFD/NFKC/NFKD based on requirements; avoid arbitrarily using compatibility forms NFKC/NFKD for identifiers before establishing a data policy.

## 8. When Vietnamese or natural-language ordering is needed

`CharSequence.compare` does not understand Vietnamese sorting rules: it takes no `Locale` argument, does not follow local alphabetical order, and does not handle accents or case by linguistic context.

If you want to **sort words/names by locale**, you can use `java.text.Collator`:

```java
import java.text.Collator;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

Collator vietnamese = Collator.getInstance(Locale.forLanguageTag("vi-VN"));

List<String> names = new ArrayList<>(List.of("An", "Ánh", "Ân"));
names.sort(vietnamese);
```

This is an **illustrative snippet used inside a method**, not a standalone `main` program. `Collator` applies locale-based comparison rules supported by the Java environment's locale data provider; verify results on the actual JDK and configuration when sorting is part of business requirements.

You can configure `Collator`'s comparison strength with `setStrength(...)` (such as `PRIMARY`, `SECONDARY`, `TERTIARY`), though the right choice must depend on whether accents and case need to be distinguished. Do not substitute `String.compareToIgnoreCase` when true linguistic ordering is required.

Summary of choices:

| Need | API/approach |
| --- | --- |
| Compare `char` code order across `CharSequence` types | `CharSequence.compare(a, b)` |
| Compare `char` code order between two `String`s | `a.compareTo(b)` |
| Check whether two `CharSequence`s have identical `char` content | `CharSequence.compare(a, b) == 0`, or `String.contentEquals(...)` when a `String` is involved |
| Normalize equivalent Unicode representations | `Normalizer.normalize(...)` on both strings |
| Sort by language/locale | `Collator.getInstance(locale).compare(...)` |
| Compare by code point or numbered-filename rules | Custom comparator matching requirements |

## 9. Safe usage when processing lists

With stable data, `CharSequence::compare` is a concise comparator:

```java
List<CharSequence> values = new ArrayList<>();
values.add("apple");
values.add(new StringBuilder("apricot"));
values.add("banana");

values.sort(CharSequence::compare);
```

When data mutates during or after sorting, comparison outcomes can become unstable. For example, a `StringBuilder` can be modified after being placed in an ordered set or map; comparator-based lookups may then behave unexpectedly. For keys and data that must keep stable ordering, prefer **immutable `String`** or take a `toString()` copy before sorting.

If an argument may be `null`, do not invoke comparison directly without defining a rule: a `null` argument can result in `NullPointerException`. Validate inputs or use a null-safe comparator:

```java
import java.util.Comparator;

Comparator<CharSequence> nullsLast =
        Comparator.nullsLast(CharSequence::compare);
```

The snippet places `null` last when using the comparator, without changing the behavior of `CharSequence.compare` itself.

## 10. Common misconceptions

1. **Assuming lexicographical order is linguistic order.** `compare("Z", "a") < 0` reflects UTF-16 codes, not rules for sorting personal names. Use `Collator` for locale-sensitive text.
2. **Assuming Unicode is always one `char` per character.** Non-BMP characters use surrogate pairs; accented letters with combining marks can also consist of multiple code points. `charAt` and `compare` operate on UTF-16 units.
3. **Forgetting normalization when equivalent identity is needed.** `"\u00E9"` and `"e\u0301"` do not have the same `char` sequence. Normalize before comparing if business rules treat them as equivalent.
4. **Assuming `compare(...) == 0` is equivalent to `equals` for all objects.** `String` and `StringBuilder` can have identical content yet differ under `equals`.
5. **Relying on exact `-1` or `1` return values.** Check only negative, `0`, or positive; use `Integer.signum` if three fixed values are needed.
6. **Sorting mutable sequences without control.** Mutated `StringBuilder` or `StringBuffer` instances alter comparator outcomes; consider converting to immutable `String`.
7. **Assuming natural numeric ordering.** `file10` and `file2` are compared character by character from left to right; a custom comparator is required if `file2` should precede `file10`.

## 11. Self-check

**Exercise 1.** Predict the sign of `CharSequence.compare("ab", "aba")`. Answer: **negative**, because `"ab"` is a shorter prefix.

**Exercise 2.** Should you write `CharSequence.compare("An", new StringBuilder("An")) == 0` to check for matching **content**? **Yes**, because the `char` units match. Should you conclude `"An".equals(new StringBuilder("An"))` is `true`? **No**, because `equals` has no shared contract across all `CharSequence`s.

**Exercise 3.** Why should `CharSequence.compare` not be used to sort a list of Vietnamese names for users? Because the API does not consider `Locale` or Vietnamese sorting rules; use `Collator` and test in the target deployment environment.

**Exercise 4.** A non-BMP Unicode symbol precedes a BMP character under `CharSequence.compare` even though it has a larger code point. Can that happen? **Yes**, because `compare` compares **UTF-16 `char` units**, not full code points.

## 12. Takeaways

`CharSequence.compare` was added in **Java 11** and remains the direct way to compare **lexicographical order of `char` sequences** across different `CharSequence` types. It finds the first differing `char` position, compares numeric values, and then compares lengths when one is a prefix; results need only be interpreted by **negative sign, `0`, or positive sign**. This order **does not handle locale, Unicode normalization, code points, or natural numbers automatically**. When Vietnamese linguistic sorting is needed, use `Collator` with the appropriate locale; when recognizing equivalent Unicode forms, normalize with `Normalizer` before comparing.

### Official documentation

- [Java SE API — CharSequence, compare method (Since: 11)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/CharSequence.html)
- [Java SE API — String, compareTo and contentEquals](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html)
- [Java SE API — Collator, locale-sensitive text comparison](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Collator.html)
- [Java SE API — Normalizer, Unicode normalization](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html)
- [Unicode Consortium — Normalization FAQ](https://www.unicode.org/faq/normalization.html)