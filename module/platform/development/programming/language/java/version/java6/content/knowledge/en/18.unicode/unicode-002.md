# NFC, NFD, NFKC, and NFKD: Unicode Normalization in Java

## 1. Why Does Visually Identical Text Compare Differently?

Unicode defines **code points** for characters. Some characters can be stored using different sequences of code points while still being considered equivalent according to Unicode. For instance, the letter `é` has two common representations:

```text
U+00E9             é        (one precomposed code point)
U+0065 U+0301      e + ◌́    (e plus COMBINING ACUTE ACCENT)
```

A screen may display them almost identically, yet in Java:

```java
String a = "\u00E9";
String b = "e\u0301";
System.out.println(a.equals(b)); // false
```

`String.equals` checks the sequence of UTF-16 code units; it does not automatically apply any Unicode equivalence relation. If an application stores nicknames, searches personal names, matches titles, or manages data keys coming from multiple input methods or import sources, this difference can lead to unexpected results.

**Unicode normalization** is the process of converting text into a standard representation according to uniform rules. The current Unicode Standard defines **four normalization forms** — **NFC, NFD, NFKC, and NFKD** — in Unicode Standard Annex #15 (UAX #15). All four are supported by JDK 17+ via `java.text.Normalizer`.

After this lesson, you will be able to:
1. Distinguish **canonical equivalence** from **compatibility equivalence**.
2. Understand the exact differences among the four forms.
3. Use `Normalizer.normalize` and `Normalizer.isNormalized` with Java 17+.
4. Observe examples with Vietnamese accented letters, ligatures, circled numbers, and fullwidth characters.
5. Design normalization rules for storage, comparison, search, and identifiers.
6. Avoid confusing normalization with accent stripping, case conversion, grapheme segmentation, or a complete security solution.

## 2. Two Equivalence Relations in Unicode

### 2.1. Canonical Equivalence

Two **canonically equivalent** strings represent the same abstract character content according to the Unicode Standard, even when they have different code point representations. For example:

```text
U+00E9                    é
U+0065 U+0301             e + acute accent

U+1EAF                    ắ
U+0061 U+0306 U+0301      a + breve + acute accent
```

When both representations of a pair are normalized to **the same form NFC** or **the same form NFD**, the resulting code point sequences will match. Unicode also specifies how **combining marks** are reordered by canonical combining class to achieve a standard order.

Note: NFD is not simply “splitting every letter into an ASCII letter and an accent”; letters and accents can decompose into multiple code points, have specific ordering rules, and not every character has a canonical decomposition.

### 2.2. Compatibility Equivalence

Some Unicode characters exist to distinguish typography, notation, width, or presentation style. They do not necessarily have the same canonical value as the plain letter form, yet they have a **compatibility mapping**. Examples:

| Character | Code point | Compatibility decomposition | Distinction that may be lost |
| --- | --- | --- | --- |
| `ﬃ` | `U+FB03` | `ffi` | Ligature / joined typography |
| `①` | `U+2460` | `1` | Circled number |
| `Ａ` | `U+FF21` | `A` | Fullwidth width |
| `²` | `U+00B2` | `2` | Superscript notation |

**This is a difference that can carry meaning.** In mathematical documents, `x²` and `x2` do not necessarily mean the same thing. Therefore, having NFKC/NFKD fold them may be suitable for **search keys** but unsuitable for **replacing original text**. Never treat compatibility normalization as a harmless transformation for every type of data.

## 3. Comparison Table of NFC, NFD, NFKC, and NFKD

| Form | Name | High-level Algorithm | Equivalence Unified | Consider When |
| --- | --- | --- | --- | --- |
| **NFD** | Normalization Form D | **Canonical decomposition** and mark reordering per Unicode rules | Canonical | Processing/inspecting decomposed strings or combining marks |
| **NFC** | Normalization Form C | Canonical decomposition, then **canonical composition** | Canonical | General text, canonical equality, normalized lookup keys |
| **NFKD** | Normalization Form KD | **Compatibility decomposition**, which also includes canonical decomposition | Compatibility | Analysis/matching pipelines that deliberately discard compatibility distinctions |
| **NFKC** | Normalization Form KC | Compatibility decomposition, then canonical composition | Compatibility | Identifier preparation or broader matching when the contract permits |

How to remember:
- **D** is *decomposition*.
- **C** is *composition* — forming composed characters according to canonical rules.
- **K** denotes *compatibility*, distinguishing it from normalization that only considers canonical equivalence.

The forms are **idempotent**: normalizing a string multiple times with **the same form** produces the same result as normalizing once. However, a form does not necessarily yield the **fewest code points**; the algorithm also involves combining classes, composition exclusions, and other mappings.

### 3.1. Side-by-Side Examples

| Input | NFC | NFD | NFKC | NFKD |
| --- | --- | --- | --- | --- |
| `e + ◌́` | `é` | `e + ◌́` | `é` | `e + ◌́` |
| `é` | `é` | `e + ◌́` | `é` | `e + ◌́` |
| `ﬃ` | `ﬃ` | `ﬃ` | `ffi` | `ffi` |
| `①` | `①` | `①` | `1` | `1` |
| `Ａ` | `Ａ` | `Ａ` | `A` | `A` |
| `ắ` | `ắ` | `a + ◌̆ + ◌́` | `ắ` | `a + ◌̆ + ◌́` |

Without a **compatibility mapping**, adding K typically does not alter a given canonical example. When a compatibility distinction exists (such as `①`), NFC/NFD preserve it whereas NFKC/NFKD can erase it.

## 4. Standard Java API: java.text.Normalizer

JDK 17+ provides these built-in APIs:

```java
import java.text.Normalizer;
import java.text.Normalizer.Form;

String canonicalComposed =
        Normalizer.normalize(input, Form.NFC);
String canonicalDecomposed =
        Normalizer.normalize(input, Form.NFD);
String compatibilityComposed =
        Normalizer.normalize(input, Form.NFKC);
String compatibilityDecomposed =
        Normalizer.normalize(input, Form.NFKD);

boolean alreadyNfc =
        Normalizer.isNormalized(input, Form.NFC);
```

This is a **snippet** inside a method that already has an `input` variable of type `String`.

- `Normalizer.normalize(CharSequence, Normalizer.Form)` takes a character sequence and a form, and **returns a normalized `String`**.
- `Normalizer.isNormalized(CharSequence, Normalizer.Form)` returns a `boolean` indicating whether the string is in that form.
- `Normalizer.Form` is an enum containing `NFC`, `NFD`, `NFKC`, `NFKD`.
- The class belongs to **`java.base`**, requiring no external dependencies.

`String` in Java is immutable; `normalize` **does not mutate the input `String`**. If you want to keep the normalized value, you must use the return value:

```java
String normalized = Normalizer.normalize(original, Form.NFC);
```

Do not assume `original` has been modified. For potentially null inputs, handle `null` according to your application's policy before calling the API; do not rely on any “null becomes empty string” behavior.

## 5. Complete Java 17+ Example with Verified Stdout

In many fonts, combining characters and precomposed characters look identical. We will print **code points in U+XXXX format** to see them accurately.

Create a file named **`UnicodeNormalizationDemo.java`**:

```java
import java.text.Normalizer;
import java.text.Normalizer.Form;
import java.util.Locale;
import java.util.stream.Collectors;

public final class UnicodeNormalizationDemo {

    private static String codePoints(String value) {
        return value.codePoints()
                .mapToObj(cp -> String.format(
                        Locale.ROOT, "U+%04X", cp))
                .collect(Collectors.joining(" "));
    }

    private static void show(String label, String value) {
        System.out.println(label + "=" + codePoints(value));
    }

    public static void main(String[] args) {
        String composed = "\u00E9";
        String decomposed = "e\u0301";

        System.out.println(
                "rawEqual=" + composed.equals(decomposed));
        System.out.println(
                "nfcEqual=" +
                Normalizer.normalize(composed, Form.NFC).equals(
                        Normalizer.normalize(decomposed, Form.NFC)));

        show("NFC(e+acute)",
                Normalizer.normalize(decomposed, Form.NFC));
        show("NFD(e-acute)",
                Normalizer.normalize(composed, Form.NFD));

        show("NFC(ligature)",
                Normalizer.normalize("\uFB03", Form.NFC));
        show("NFKC(ligature)",
                Normalizer.normalize("\uFB03", Form.NFKC));

        show("NFD(circled)",
                Normalizer.normalize("\u2460", Form.NFD));
        show("NFKD(circled)",
                Normalizer.normalize("\u2460", Form.NFKD));

        show("NFKC(fullwidth)",
                Normalizer.normalize("\uFF21", Form.NFKC));
        show("NFD(vietnamese)",
                Normalizer.normalize("\u1EAF", Form.NFD));

        System.out.println(
                "isNFC(Vietnamese)=" +
                Normalizer.isNormalized("\u1EAF", Form.NFC));
        System.out.println(
                "isNFD(Vietnamese)=" +
                Normalizer.isNormalized("\u1EAF", Form.NFD));
    }
}
```

Save the source as UTF-8, compile, and run in a terminal with JDK 17 or later:

```bash
javac -encoding UTF-8 UnicodeNormalizationDemo.java
java UnicodeNormalizationDemo
```

**Exact stdout** of the code above on the tested JDK:

```text
rawEqual=false
nfcEqual=true
NFC(e+acute)=U+00E9
NFD(e-acute)=U+0065 U+0301
NFC(ligature)=U+FB03
NFKC(ligature)=U+0066 U+0066 U+0069
NFD(circled)=U+2460
NFKD(circled)=U+0031
NFKC(fullwidth)=U+0041
NFD(vietnamese)=U+0061 U+0306 U+0301
isNFC(Vietnamese)=true
isNFD(Vietnamese)=false
```

**Explanation:**
1. `rawEqual=false` because the two `é` strings have different code representations.
2. `nfcEqual=true` because both are brought to canonical composed `U+00E9`.
3. NFD turns `é` into `U+0065 U+0301`.
4. NFC preserves the ligature `ﬃ` (`U+FB03`), whereas NFKC turns it into `U+0066 U+0066 U+0069`, i.e., `ffi`.
5. NFD keeps `①`, whereas NFKD turns it into `1`; NFKC turns fullwidth A into ASCII A.
6. NFD of the Vietnamese letter `ắ` (`U+1EAF`) becomes `U+0061 U+0306 U+0301`. This is **accent decomposition**, not **accent removal**.
7. Precomposed `ắ` is already in NFC but not in NFD, so the two `isNormalized` lines return different results.

**Note on Java source:** `\u00E9` and similar sequences are Unicode escapes to express code points explicitly; the program does not depend on whether a keyboard can type the glyph. `String.codePoints()` iterates over Unicode code points rather than individual UTF-16 `char` values; this is important for characters outside the Basic Multilingual Plane.

## 6. Normalizing Vietnamese: Preserving Meaning, Not Stripping Accents

Vietnamese has many characters combining diacritics, such as `ắ`, `ầ`, `ễ`, `ộ`. Some sources store precomposed letters, while others store a base letter and combining marks. For example:

```java
String precomposed = "\u1EAF";   // ắ
String decomposed = "a\u0306\u0301";

boolean rawEqual = precomposed.equals(decomposed);
boolean normalizedEqual =
        Normalizer.normalize(precomposed, Form.NFC)
                .equals(Normalizer.normalize(decomposed, Form.NFC));
```

This snippet imports `java.text.Normalizer` and `Normalizer.Form`. `rawEqual` is `false`, while `normalizedEqual` is `true`.

**NFC** is usually a sensible choice for general text requiring **canonical equality** while preserving accents. However, the specific form must still be determined by the protocol, product, or database. Do not blindly replace all stored text in a legacy system without checking the impact on keys, sort order, and historical data.

### 6.1. NFD Does Not Mean Stripping Accents

NFD turns `ắ` into `a + breve + acute`, not `a`. On the Internet you may encounter stripping combining marks after NFD:

```java
// Do not apply by default to all Vietnamese text:
String stripped = Normalizer.normalize(text, Form.NFD)
        .replaceAll("\\p{M}+", "");
```

This is a snippet with variable `text`. This approach can remove accents that carry linguistic meaning: `ma`, `má`, `mà`, and `mạ` are different words. Moreover, the regex `\\p{M}` only targets the Mark category; it **does not guarantee** converting every Unicode letter/symbol to ASCII or producing linguistically accurate search. If you need accent-insensitive search, create a **secondary search index** with its own policy rather than overwriting the original content.

### 6.2. Canonical Ordering of Marks

Unicode defines a standard order for combining marks based on their **canonical combining class**. When multiple marks are present, reordering into canonical equivalence order can be part of normalization. Therefore:
- Do not manually compose or decompose marks by inspecting individual `char`s in input order.
- Do not assume every sequence can collapse into a single precomposed code point.
- Do not normalize individual marks or arbitrary slices separately and then concatenate them, as this can miss interactions between marks and base characters across slice boundaries.

You should normalize **the complete string** or use a properly designed Unicode streaming algorithm when handling large data streams.

## 7. Normalizing for Comparison and Use as Keys

When business logic wants **canonically equivalent** strings to be treated as equal, normalize **both sides** using the same form:

```java
import java.text.Normalizer;
import java.text.Normalizer.Form;
import java.util.Objects;

static String canonicalKey(String input) {
    Objects.requireNonNull(input, "input");
    return Normalizer.normalize(input, Form.NFC);
}

static boolean sameCanonicalText(String left, String right) {
    return canonicalKey(left).equals(canonicalKey(right));
}
```

These are static methods inside a class, not a standalone program. The `Objects.requireNonNull` policy is deliberate: null is treated as invalid data rather than silently converted to empty.

For `HashMap<String, ...>`, database unique keys, or caches:
- `String.equals` and `hashCode` **do not normalize automatically**.
- If storing `canonicalKey(input)`, you must also normalize `lookupInput` during lookups.
- If data already existed before adding normalization, check for **collisions**: two previously distinct keys might become the same key.
- If the product needs to keep the exact text the user entered, you can store **original text** for the UI and **normalized key** for matching separately.
- Do not use NFKC simply because “the data will be cleaner” if the distinction between `①` and `1` is a valid part of the domain.

**Collision example:** two usernames `"①"` and `"1"` are distinct as raw strings; under NFKC both can become `"1"`. A migration must check for such cases before changing unique indexes or login policies.

## 8. NFKC for Identifiers and Security Risks

NFKC is useful in certain **identifier profiles** that want to fold compatibility-equivalent letter forms. For example:

```java
String prepared = Normalizer.normalize(rawIdentifier, Form.NFKC);
```

This is a snippet. NFKC by itself is **not enough** to form a complete set of identifier rules. A real system must also decide:
- Which code point sets / scripts are allowed?
- Is it case-sensitive or case-insensitive?
- Are mixed-script usernames allowed?
- Are control/formatting characters or length checked?
- When two strings normalize to the same key, how does the application handle it?
- How will legacy data be migrated, checked for duplicates, and audited?

**NFKC is not a Unicode confusable detector.** Latin `a` and Cyrillic `а` can look nearly identical without automatically turning into the same character under NFC/NFKC. Preventing spoofing requires evaluating script policies, confusable detection per Unicode security guidelines, and UI display behavior.

**Do not use normalization in place of input validation or escaping**: NFC/NFKC does not automatically prevent SQL injection, XSS, Unicode spoofing, or encoding errors. Use parameterized queries, output encoding, and context-appropriate validation.

### 8.1. Passwords and Tokens

Do not automatically apply NFKC to passwords already in use in a system if the original authentication policy did not do so. Silently changing normalization can lock users out or cause two distinct inputs to become the same string. If an authentication protocol specifies its own **Unicode preparation**, all parties must use the exact same rules and have a migration plan when making changes.

`Normalizer` only converts text representation; it **does not encrypt, hash, authenticate**, or protect secrets in memory. Password/token lifecycles and verifier systems must be designed separately.

## 9. Normalization vs. Case Folding, Search, and Collation

| Requirement | Does `Normalizer` fully cover it? | Complementary Solution |
| --- | --- | --- |
| Canonical equivalence of `é` | Yes — same NFC or NFD | Compare normalized strings |
| Folding `Ａ` with `A` | Yes — NFKC/NFKD | Compatibility policy |
| Folding `A` and `a` | **No** | Case mapping / case folding or collation as required |
| Searching `ma` to match `má` | **No** | Accent-insensitive search index with explicit rules |
| Locale-based sorting | **No** | `java.text.Collator` or appropriate DB collation |
| Detecting all lookalike spoofed characters | **No** | Script/confusable checks, identifier policy |
| Character segmentation for UI cursor movement | **No** | Appropriate Unicode grapheme segmentation |

`String.equalsIgnoreCase(...)` is also not a complete substitute for Unicode normalization and Unicode case folding across all languages. Do not use a simple “normalize then lowercase” step as a universal linguistic search engine when the product requires clear locale-aware behavior.

## 10. UTF-16 Code Units, Code Points, and Grapheme Clusters

Java `String` stores text in UTF-16. Three ways of counting must be distinguished:

1. **Code units:** `String.length()` counts `char` units (UTF-16), not the number of characters the user sees.
2. **Code points:** `String.codePoints()` / `codePointCount(...)` count code points. A character outside the BMP can occupy two UTF-16 code units.
3. **Grapheme clusters:** user-perceived character units, which can consist of multiple code points such as a letter plus combining marks or an emoji sequence.

For example, precomposed `ắ` is one code point `U+1EAF`; the NFD form consists of three code points `U+0061 U+0306 U+0301`. **Both representations can still render as a single letter cluster**, yet `length()` differs. NFC does not promise that every grapheme consists of a single `char`.

If an application needs to limit the “number of user-visible characters”, handle editor cursor movement, truncate strings, or segment emojis, it must use Unicode segmentation rather than just counting `length()` or calling `Normalizer`.

## 11. Checking Form, Idempotence, and Performance

Check whether a string is already in a normal form:

```java
boolean ready = Normalizer.isNormalized(value, Form.NFC);
```

This is a snippet with `value` of type `String`. `isNormalized` is useful when you want to **validate an invariant** (for instance, an API that only accepts NFC), or when testing input data. If the goal is simply to **obtain the normalized result**, calling `normalize` directly is usually sufficient; you do not always need to scan once with `isNormalized` and then scan again with `normalize`.

Idempotence:

```java
String once = Normalizer.normalize(value, Form.NFC);
String twice = Normalizer.normalize(once, Form.NFC);
boolean unchanged = once.equals(twice);
```

With the same form, `unchanged` is true by the property of normalization. However, avoid calling normalize at every layer if a clear invariant already exists at the ingestion boundary: doing so creates redundant work, adds overhead, and makes policy harder to control.

### 11.1. Do Not Normalize Individual chars Independently

Combining marks interact with neighboring characters. Normalizing individual `char`s or arbitrarily sliced segments and then concatenating the results **does not necessarily equal normalizing the entire string**. For large streaming data, use a standard-compliant incremental/stream-safe algorithm, and never split arbitrarily inside a surrogate pair or between a base character and its marks.

### 11.2. Unicode Version in the JDK

`java.text.Normalizer` uses the Unicode data of the JDK implementation. Do not assume Java 17 contains every code point and mapping from the newest Unicode release. When changing JDK versions, check the Unicode data version, regression cases, and data keys exchanged across systems. Unicode UAX #15 provides **stability** policies for normalized forms, but an older runtime cannot know about characters unassigned at the time it was released.

In large systems, document the normalization policy, form, and compatibility assumptions; test edge cases when upgrading compilers/runtimes or changing Unicode libraries.

## 12. Common Errors

| Error / Symptom | Cause | How to Fix |
| --- | --- | --- |
| Accented names look alike but `equals` is false | Two canonically equivalent representations with different code points | Normalize both to the same NFC/NFD before comparing |
| NFD does not turn `①` into `1` | That is a compatibility mapping | Use NFKC/NFKD when the domain permits |
| NFC does not turn `ﬃ` into `ffi` | Ligature has a compatibility mapping, not a corresponding canonical mapping | Choose NFKC/NFKD deliberately |
| NFKC causes duplicate usernames | Compatibility distinctions were folded | Audit and handle collisions |
| Thought NFD stripped Vietnamese accents | Decomposition keeps combining marks | Do not conflate normalization with accent stripping |
| Normalized, yet uppercase/lowercase still differ | Normalization does not perform case folding | Define case/collation separately |
| `String.length()` gives wrong visible character count | Counts UTF-16 code units | Use proper code point/grapheme logic |
| Lookalike spoofed characters remain after normalization | Confusables are not necessarily Unicode equivalent | Maintain script/confusable policies |
| Splitting text into chunks and normalizing separately | Loses combining mark context or splits surrogate pairs | Normalize the full string or use standard streaming algorithms |
| Imported data has garbled accents despite normalizing | Data was decoded with the wrong charset | Specify UTF-8/proper charset before normalization |
| DB lookup fails to match after migration | Write path and lookup path use different forms | Unify contract across all paths |
| Using a new form for passwords breaks login | Changing normalized input changes credential | Follow authentication protocol and migration |
| Conversion results differ across environments | Different runtime/Unicode dataset or pipeline | Pin/test runtime and policy |

## 13. Self-Check Exercises

**Question 1:** Why is `"\u00E9".equals("e\u0301")` false, yet true after NFC?

**Answer:** Because the raw strings have different code units, but they are canonically equivalent and convert to the same NFC representation.

**Question 2:** Which form turns `ﬃ` into `ffi`?

**Answer:** NFKC or NFKD; NFC/NFD do not perform the corresponding compatibility decomposition.

**Question 3:** Does NFD remove Vietnamese accents?

**Answer:** No. It converts characters into canonical decompositions, still preserving combining marks.

**Question 4:** Why should we not convert every string to NFKC by default before storing?

**Answer:** NFKC can lose valid distinctions such as circled numbers, superscripts, or widths; it can also cause collisions for identifiers.

**Question 5:** Does NFKC completely prevent phishing/homograph attacks?

**Answer:** No. Visually similar characters from different scripts may have no compatibility equivalence relation; separate policies and confusable detection are needed.

**Question 6:** Can we get the number of “user-visible characters” with `Normalizer.normalize(s, NFC).length()`?

**Answer:** No. `String.length()` still counts UTF-16 code units; grapheme clusters require separate segmentation rules.

**Question 7:** When storing NFC keys, what must be done when searching for a key?

**Answer:** Normalize the lookup input using the same policy/form before comparing or querying.

**Question 8:** How do `Normalizer.isNormalized(s, Form.NFC)` and `Normalizer.normalize(s, Form.NFC)` differ?

**Answer:** `isNormalized` returns a boolean checking status; `normalize` returns the normalized text.

## 14. Application Checklist

- **Identify the data domain**: display text, identifier, search key, password, or documents requiring notation preservation.
- **Choose the appropriate form**: NFC/NFD for canonical; NFKC/NFKD when intentionally folding compatibility.
- **Decode with the right charset first**; normalization does not fix decoding errors.
- **Normalize at the boundary**, using the same policy on write and read.
- **Keep original text when needed**; a normalized key is not always the best text to display.
- **Check for collisions and plan migration** before changing forms on existing data.
- **Separate normalization from** case folding, accent stripping, collation, grapheme segmentation, and security checks.
- **Write code-point tests** alongside UI tests to catch strings that look alike but have different codes.
- **Test against the actual JDK/runtime** if stability is required when Unicode data changes.

## 15. Current Official Documentation

- [Java SE 17 — java.text.Normalizer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/Normalizer.html) — `normalize` and `isNormalized`.
- [Java SE 17 — Normalizer.Form](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/Normalizer.Form.html) — the four standard forms.
- [Java SE 25 — Normalizer.Form](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.Form.html) — API still supported in modern JDKs.
- [Unicode Consortium — UAX #15](https://www.unicode.org/reports/tr15/) — definitions of canonical/compatibility equivalence, algorithms, and stability.
- [Unicode FAQ — Normalization](https://www.unicode.org/faq/normalization.html) — choosing forms for different kinds of data.
