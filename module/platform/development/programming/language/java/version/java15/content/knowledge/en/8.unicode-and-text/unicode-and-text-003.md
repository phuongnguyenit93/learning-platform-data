# Normalizer and Equivalent Unicode Representations in Java

> **Scope:** Java 15 and knowledge that still applies on modern JDKs. The `java.text.Normalizer` API and the four Unicode normalization forms are stable mechanisms, not preview features. This lesson distinguishes between **visually similar strings**, **Unicode-equivalent strings**, and **code-unit-identical strings**, then applies those concepts to comparison, storage, lookup, and Vietnamese text processing.

## 1. Visually Identical Letters Can Be Stored Differently

The character **é** can be represented in at least two ways:

- **Precomposed form:** a single code point **U+00E9**, Unicode name `LATIN SMALL LETTER E WITH ACUTE`.
- **Decomposed form:** code point **U+0065** (`e`) followed by **U+0301** (`COMBINING ACUTE ACCENT`).

Both representations usually render identically. To a reader, they contain the same accented letter; however, to a Java program, their UTF-16 code unit sequences **differ**.

~~~java
// Illustrative snippet inside a method:
String composed = "caf\u00E9";    // c a f é
String decomposed = "cafe\u0301"; // c a f e + combining acute accent

System.out.println(composed.equals(decomposed)); // false
System.out.println(composed.length());           // 4
System.out.println(decomposed.length());         // 5
~~~

`String.equals` compares **exact character sequences** code unit by code unit, so it returns `false`. `String.length()` counts **UTF-16 code units**, not the number of "letters a human sees". Because all code points in this example lie in the Basic Multilingual Plane (BMP), the code unit counts are 4 and 5, respectively.

This issue frequently arises when:

- Text is typed via different input methods/IMEs, or copied from different documents, browsers, or devices.
- Data is imported, synchronized, or migrated across systems.
- Applications use strings as **`Map` keys**, `equals` conditions, deduplication criteria, database keys, or search filters.
- Vietnamese text contains accented letters: the same visible word may be stored using one or multiple code points.

**Goal of normalization:** bring representations that **Unicode defines as equivalent** into a standard form for more reliable comparison and storage. It does **not** mean "everything that looks alike will become equal".

## 2. Distinguishing Code Points, UTF-16 Code Units, and Visible Characters

Before using `Normalizer`, distinguish three levels:

| Level | Meaning | API / Check |
| --- | --- | --- |
| **Unicode code point** | A single Unicode value, e.g., `U+00E9` or `U+0301` | `String.codePoints()`, `codePointAt(...)`, `codePointCount(...)` |
| **UTF-16 code unit** | A 16-bit storage unit exposed by `String`/`char`; a code point outside BMP uses **two** code units (surrogate pair) | `String.length()`, `charAt(...)` |
| **Grapheme cluster / user-perceived character** | A display unit that can comprise multiple code points, such as a base letter and combining marks, or an emoji sequence | Requires appropriate Unicode segmentation rules; `length()` and `codePointCount()` do not directly count "visible letters" |

Example with `e` + combining acute accent:

~~~text
U+0065  LATIN SMALL LETTER E
U+0301  COMBINING ACUTE ACCENT
          |
          v
     Renders roughly like "é"
~~~

In this example, **two code points** combine to form **one user-perceived character**. Thus:

~~~java
String s = "e\u0301";
System.out.println(s.length()); // 2
System.out.println(s.codePointCount(0, s.length())); // 2
~~~

Both results are `2` here, yet a user sees one letter `é`. Code point counting and normalization solve **two different problems**: normalization standardizes equivalent representations, whereas counting/grapheme segmentation handles text units.

## 3. Two Unicode Equivalence Relations You Need to Know

### 3.1. Canonical Equivalence

Unicode defines certain distinct code point sequences as having the **same abstract character representation**. For instance, `U+00E9` and `U+0065 U+0301` are **canonically equivalent**.

For two canonically equivalent strings, normalizing both to **NFC** or **NFD** yields **identical sequences for exact comparison**.

This matters because visual appearance alone is insufficient to verify data equality, whereas canonical equivalence is an explicit Unicode rule.

### 3.2. Compatibility Equivalence

Some Unicode characters exist to represent presentation styles, typography, positioning, or legacy data compatibility. Unicode allows collapsing some of these distinctions under **compatibility** normalization.

Examples:

- The character **①** (U+2460, circled digit one) has a compatibility mapping to the digit **1**.
- The ligature **ﬁ** (U+FB01) has a compatibility mapping to the two letters **fi**.
- Certain *fullwidth* letters/digits have compatibility mappings to their corresponding ASCII characters.

Unlike canonical equivalence, compatibility normalization **can discard a distinction that users or business logic consider meaningful**. If the text is a mathematical expression, technical symbol, artistic content, or data requiring verbatim preservation, do not automatically convert everything into a compatibility form.

**Note:** Two visually similar characters do not automatically become canonically or compatibility equivalent. For example, a Latin letter `a` and a similar-looking letter from another alphabet can remain two distinct code points after normalization. Anti-spoofing/homoglyph rules must be handled separately.

## 4. The Four Unicode Normalization Forms

Unicode Standard Annex #15 defines four forms. Java provides them in the `java.text.Normalizer.Form` enum:

| Form | Full name / mechanism | Purpose and effect |
| --- | --- | --- |
| **NFD** | **N**ormalization **F**orm **D**; canonical **decomposition** (canonical decomposition and canonical ordering of combining marks) | Breaks characters with canonical decompositions into their component sequence; useful for component-level processing |
| **NFC** | **N**ormalization **F**orm **C**; canonical decomposition followed by **composition** where allowed | Usually suitable as the standard form for general text; canonically equivalent representations converge to the same result |
| **NFKD** | **N**ormalization **F**orm **K**ompatibility **D**; compatibility decomposition | Also splits characters with compatibility mappings; may erase formatting/presentation distinctions |
| **NFKC** | **N**ormalization **F**orm **K**ompatibility **C**; compatibility decomposition followed by canonical composition | Useful for certain constrained identifier/input matching policies, **but requires clear scope because it is lossy** |

How to read the names: `D` = **decomposed**, `C` = **composed**; `K` denotes **compatibility**. All four forms also normalize the ordering of combining marks according to Unicode rules, rather than merely swapping one character for two.

Examples:

| Original input | NFC | NFD | NFKC | NFKD |
| --- | --- | --- | --- | --- |
| `U+00E9` (precomposed é) | `U+00E9` | `U+0065 U+0301` | `U+00E9` | `U+0065 U+0301` |
| `U+0065 U+0301` (e + acute) | `U+00E9` | `U+0065 U+0301` | `U+00E9` | `U+0065 U+0301` |
| `U+2460` (①) | Remains `U+2460` | Remains `U+2460` | `U+0031` (`1`) | `U+0031` (`1`) |
| `U+FB01` (ﬁ) | Remains `U+FB01` | Remains `U+FB01` | `U+0066 U+0069` (`fi`) | `U+0066 U+0069` (`fi`) |

Do not assume that **NFC always produces a single code point**, or that NFD always makes a string longer. Only eligible combinations compose; many Unicode characters have no precomposed form, and some accented sequences still consist of multiple code points after NFC.

## 5. Official Java API: `java.text.Normalizer`

Two core operations:

~~~java
import java.text.Normalizer;

String normalized = Normalizer.normalize(
        input,
        Normalizer.Form.NFC
);

boolean alreadyNormalized = Normalizer.isNormalized(
        input,
        Normalizer.Form.NFC
);
~~~

This is a **code snippet inside a method**, assuming a `String input`. Two methods to know:

- `Normalizer.normalize(CharSequence src, Normalizer.Form form)` returns a `String` normalized according to the chosen form.
- `Normalizer.isNormalized(CharSequence src, Normalizer.Form form)` checks whether the data is already in the desired form.

There is no "JVM-wide normalization mode" switch. `String`, `equals`, `HashMap`, `Files.readString`, JDBC, and many other APIs **do not automatically call `Normalizer.normalize`** on application data. Developers must decide **when and by what policy** to normalize.

This is a stable Java SE API in the `java.base` module, requiring no external libraries and no `--enable-preview`. It existed prior to Java 15 and continues to be used in modern JDKs.

### Choosing NFC by Default for General Text When Normalization Is Needed

For free-text fields where business rules treat canonically equivalent strings as the same value, **NFC** is usually the practical choice. It preserves the compatibility distinctions that NFKC would discard.

If you want to fold compatible character variants into one search key, **NFKC** can be one step in a **dedicated matching policy**, provided you review what gets merged. Do not overwrite original values with NFKC by default.

## 6. Complete Java Program: Demonstrating Two Representations of the Same Content

Save the full code below as **`NormalizerDemo.java`**:

~~~java
import java.text.Normalizer;

public class NormalizerDemo {
    public static void main(String[] args) {
        String composed = "caf\u00E9";
        String decomposed = "cafe\u0301";

        System.out.println("Raw equals: " + composed.equals(decomposed));
        System.out.println("Raw lengths: "
                + composed.length() + " / " + decomposed.length());

        String a = Normalizer.normalize(
                composed, Normalizer.Form.NFC);
        String b = Normalizer.normalize(
                decomposed, Normalizer.Form.NFC);

        System.out.println("NFC equals: " + a.equals(b));
        System.out.println("NFC lengths: "
                + a.length() + " / " + b.length());
        System.out.println("NFD lengths: "
                + Normalizer.normalize(
                        composed, Normalizer.Form.NFD).length()
                + " / "
                + Normalizer.normalize(
                        decomposed, Normalizer.Form.NFD).length());

        System.out.println("Decomposed already NFC: "
                + Normalizer.isNormalized(
                        decomposed, Normalizer.Form.NFC));
        System.out.println("Decomposed already NFD: "
                + Normalizer.isNormalized(
                        decomposed, Normalizer.Form.NFD));

        String circledOne = "\u2460";
        System.out.println("NFC keeps circled 1: "
                + Normalizer.normalize(
                        circledOne, Normalizer.Form.NFC)
                        .equals(circledOne));
        System.out.println("NFKC becomes digit 1: "
                + Normalizer.normalize(
                        circledOne, Normalizer.Form.NFKC)
                        .equals("1"));

        String vietnameseComposed = "\u1EAF";
        String vietnameseDecomposed = "a\u0306\u0301";
        System.out.println("Vietnamese raw equals: "
                + vietnameseComposed.equals(vietnameseDecomposed));
        System.out.println("Vietnamese NFC equals: "
                + Normalizer.normalize(
                        vietnameseComposed, Normalizer.Form.NFC)
                        .equals(Normalizer.normalize(
                        vietnameseDecomposed, Normalizer.Form.NFC)));

        System.out.println("NFC idempotent: "
                + Normalizer.normalize(a, Normalizer.Form.NFC)
                        .equals(a));
        System.out.println("NFC does not remove accent: "
                + !Normalizer.normalize(
                        "a", Normalizer.Form.NFC)
                        .equals(Normalizer.normalize(
                        "\u00E1", Normalizer.Form.NFC)));
    }
}
~~~

Run with **JDK 17+**:

~~~bash
javac NormalizerDemo.java
java NormalizerDemo
~~~

**Exact stdout:**

~~~text
Raw equals: false
Raw lengths: 4 / 5
NFC equals: true
NFC lengths: 4 / 4
NFD lengths: 5 / 5
Decomposed already NFC: false
Decomposed already NFD: true
NFC keeps circled 1: true
NFKC becomes digit 1: true
Vietnamese raw equals: false
Vietnamese NFC equals: true
NFC idempotent: true
NFC does not remove accent: true
~~~

Explanation:

1. `String.equals` is initially `false` because the two `String`s have different code unit sequences.
2. **NFC** turns `e + U+0301` into `U+00E9`; both strings become four code units long.
3. **NFD** decomposes `U+00E9` into `e + U+0301`; both strings become five code units long.
4. `isNormalized` only checks whether the string is already in the **requested form**; it does not answer "is this semantically/content-wise valid Unicode?".
5. The character **①** is preserved by NFC but converted to the digit **1** by NFKC.
6. The letter **ắ** (U+1EAF) and the sequence `a + U+0306 (breve) + U+0301 (acute)` also become equal after NFC. This is a practical Vietnamese example.
7. Normalization is **idempotent**: normalizing again with the **same form** does not change an already-normalized result.
8. NFC **does not strip Vietnamese accents**: `a` and `á` remain two distinct letters.

You can check source API compatibility at Java 15 level if your current compiler still supports that target:

~~~bash
javac --release 15 NormalizerDemo.java
~~~

This code uses official APIs with no dependency on preview or internal APIs.

## 7. Vietnamese: Same Accented Letter Can Be Encoded Differently

Vietnamese frequently combines a **base letter**, a vowel diacritic, and a tone mark. For example, the letter **ắ** can have two representations:

~~~text
Precomposed form:
  U+1EAF           LATIN SMALL LETTER A WITH BREVE AND ACUTE

Decomposed form:
  U+0061           LATIN SMALL LETTER A
  U+0306           COMBINING BREVE
  U+0301           COMBINING ACUTE
~~~

Both sequences are defined by Unicode as **canonically equivalent**. `Normalizer.normalize(s, NFC)` brings them to a consistent representation.

That does not mean:

- `a` and `á` are the same character in meaning.
- `đ` automatically turns into `d`.
- All tone marks can be stripped without losing Vietnamese meaning.
- Strings containing look-alike characters from other alphabets are equal.

For personal names, addresses, search content, or displayed text, **preserving the exact accents** is usually important. Canonical normalization unifies **how the same letter is stored**, whereas **accent-insensitive search** is a **separate lookup policy** that can match multiple distinct words under one key and must be designed explicitly.

### Why Can Comparisons Fail Even When the UI Looks Identical?

Suppose a system stored a key `"café"` in precomposed form, while imported data sends `"cafe\u0301"`. If used directly:

~~~java
// Illustrative snippet inside a method:
java.util.Set<String> names = new java.util.HashSet<>();
names.add("caf\u00E9");
boolean found = names.contains("cafe\u0301"); // false
~~~

`HashSet` relies on `String`'s `equals` and `hashCode`; it is unaware of canonical equivalence. To match under NFC rules, normalize **both the key when storing and the value when looking up**.

## 8. Applying to Search, Comparison, Maps, and Databases

### 8.1. A Consistent NFC Normalization Helper

~~~java
// Snippet that can be placed in a utility class:
static String nfc(String value) {
    return java.text.Normalizer.normalize(
            value, java.text.Normalizer.Form.NFC);
}
~~~

This assumes the system policy disallows `null` for this field. If `null` is allowed, handle it explicitly according to the application contract; do not arbitrarily convert `null` to an empty string.

### 8.2. HashMap/Set: Normalize on Both Sides

~~~java
java.util.Set<String> keys = new java.util.HashSet<>();
keys.add(nfc("caf\u00E9"));

boolean found = keys.contains(nfc("cafe\u0301"));
// found == true
~~~

**Rule:** normalizing on one side while neglecting the other is a common bug. If NFC is used as an identifier key, every **write, read, search, update, and duplicate check** must follow the same policy.

### 8.3. Databases and Indexes

In real-world systems, a text field may store:

- **Original value:** preserves the exact user input for display, auditing, or recovery.
- **Normalized value:** uses NFC as the search/deduplication key when business rules define canonically equivalent strings as the same value.

Conceptual schema example:

~~~text
display_name = raw user input
name_nfc     = Normalizer.normalize(display_name, NFC)
~~~

When querying, compute `nfc(query)` first and then look up `name_nfc`. If the database has its own collation, unique index, or normalization behavior, **check the database's own policy**. Do not assume Java `String.equals`, SQL `=`, and database collation rules always agree.

For systems with existing data, changing normalization policy can affect unique keys: two previously distinct values may collide after NFC. Inventory collisions and decide how to merge them **according to business rules** before placing a unique constraint on the normalized column.

### 8.4. Hashes and Caches

If strings are used as cache keys, data supplied before normalization and after normalization can produce **two different keys**. Normalizing at entry points and reusing a clear key contract avoids cache misses caused by differing Unicode representations. For identifier keys originating from external systems, adhere to that system's specification before applying any normalization.

## 9. How Do NFC and NFKC Differ in Practice?

**NFC** is usually preferred when you want to preserve normal text content while eliminating canonical representation differences. **NFKC** additionally collapses "compatibility" characters such as ligatures, circled digits, or fullwidth characters.

Example:

~~~java
String circledOne = "\u2460";
String nfc = java.text.Normalizer.normalize(
        circledOne, java.text.Normalizer.Form.NFC);
String nfkc = java.text.Normalizer.normalize(
        circledOne, java.text.Normalizer.Form.NFKC);

System.out.println(nfc.equals(circledOne)); // true
System.out.println(nfkc.equals("1"));       // true
~~~

In **document symbols**, users may care about the difference between **①** and **1**. Overwriting all text in NFKC form can lose presentation semantics.

For **identifiers normalized under a specific policy**, NFKC is sometimes helpful to reduce the ways an identifier can be written; however, NFKC is **not** a complete Unicode security measure, does not catch all confusable characters, and does not replace mixed-script/confusable checks. Any decision must rest on an identifier specification or application-specific ruleset, while accounting for post-normalization collisions.

**Do not blindly apply NFKC to passwords or tokens:** these have strict matching contracts. Any normalization must be part of a **published, uniformly enforced policy**; changing normalization unilaterally can break existing credentials or cause distinct inputs to collapse into the same value.

## 10. Normalization Is Not Other Text Transformations

| Need | Does `Normalizer` solve it alone? | What else is needed |
| --- | --- | --- |
| Two strings with the same **canonically equivalent** content | **Yes**, when both are normalized with the same NFC/NFD | Apply the same policy at all entry points |
| Folding characters with **compatibility mappings** | **Yes**, via NFKC/NFKD, with information loss | Rules aligned with business requirements |
| **Case-insensitive** comparison | **No** | Case mapping/case folding matching locale and contract |
| **Accent-insensitive** search | **No** | Dedicated algorithm / Collator / search index defining what accents mean |
| Linguistic alphabetical sorting | **No** | Collation (e.g., `java.text.Collator` with appropriate locale configuration) |
| Detecting look-alike characters to prevent spoofing | **Incomplete** | Policy-based Unicode security/confusable handling |
| Counting **visible letters** or emoji clusters | **No** | Unicode-compliant grapheme segmentation |
| Converting Unicode to **UTF-8 bytes** | **No** | Charset encoding such as `StandardCharsets.UTF_8` |
| Trimming whitespace or normalizing line endings | **No** | Dedicated whitespace/line-ending handling if required |
| Converting Vietnamese text to unaccented form | **No** | Dedicated transformation/lookup accepting semantic loss |

For example, calling `Normalizer.normalize("Café", NFC)` **does not turn `C` into `c`**, nor does it strip the acute accent from `é`. For case-insensitive search, an extra rule is needed; however, `toLowerCase(Locale.ROOT)` is also **not the complete Unicode case folding algorithm** for every script, so a single lowercase call cannot replace every matching policy.

Similarly, a strategy of "NFD then delete all combining marks" strips accents and can change meaning, especially in Vietnamese; nor does it **automatically handle** characters like `đ`. Only do this when the search feature genuinely permits it, and keep the original text when needed.

## 11. Key Properties of Normalization

### 11.1. Idempotence: Re-Normalizing with the Same Form Changes Nothing

For a given form `F`, normalization is designed to satisfy:

~~~text
normalize(normalize(s, F), F) == normalize(s, F)
~~~

This compares **string content**, not object references with `==`. In Java, use `equals`.

### 11.2. Same Canonical Equivalence, Same NFC/NFD

If two Unicode sequences are **canonically equivalent**, converting both to NFC or NFD under the same compatible version/specification yields the same resulting sequence. This is the foundation for duplicate detection and consistent keys.

Conversely, you **cannot** infer that sequences with visually similar glyphs are canonically equivalent.

### 11.3. Unicode Guarantees Normalization Stability, Yet New Data Still Matters

Unicode defines normalization stability guarantees for characters already assigned in respective standard versions. However, an older runtime may not recognize code points added in a newer Unicode release. Therefore, when exchanging data across multi-version systems, know the **Unicode version supported by your runtime/database**, especially if strict consistency on newer character sets is required.

### 11.4. Normalization Does Not Fix Invalid Data

`Normalizer` operates strictly according to Unicode rules; it does not verify correct spelling, valid Vietnamese, absence of unusual control characters, or safety for HTML/SQL output. **Validation, escaping, charset handling, and business rules** remain independent steps.

## 12. Recommended Implementation Workflow for Text Fields Needing Stable Matching

1. **Define equality semantics:** Does the business logic require byte matching, exact UTF-16, canonical equivalence, compatibility equivalence, case-insensitivity, or locale collation? Never pick a form before defining the requirement.
2. **Choose a policy per field:** Display names typically keep the original and may maintain an NFC key; codes/tokens/passwords follow their own specification; search catalogs may maintain appropriate auxiliary keys.
3. **Normalize at the chosen entry point:** For instance, receive input from an API and produce `Normalizer.normalize(value, NFC)` before storing the key.
4. **Normalize on the query side too:** Apply the same form and additional rules in the **exact same order**; never let different input paths follow different policies.
5. **Preserve the original when needed:** For accurate presentation, error analysis, or collision handling.
6. **Check for collisions before adding unique constraints:** Multiple distinct inputs may map to one key; decide how to handle them based on business rules.
7. **Write tests with Vietnamese text, combining characters, compatibility characters, and emoji:** Test both Unicode data and display/comparison behavior.
8. **Verify database/cache/search integration:** They may enforce their own collations or rules that do not necessarily match `String.equals`.

A helpful helper for NFC keys:

~~~java
// Example method in a Java class; input must be non-null:
static String normalizedKey(String input) {
    return java.text.Normalizer.normalize(
            input, java.text.Normalizer.Form.NFC);
}
~~~

When building a `Map` or checking duplicates, call this helper **both when creating keys and when looking them up**. Never use `==` to compare `String` content.

## 13. Common Mistakes

| Misconception | Why it is wrong | How to fix it |
| --- | --- | --- |
| "If the UI looks the same, `equals` must be true" | Glyphs do not dictate UTF-16 sequences | Compare after applying the same appropriate normalization |
| "NFC strips Vietnamese accents" | NFC preserves canonical equivalence and meaningful marks | Use NFC to unify representations; accent-free search is a separate policy |
| "NFKC is always better than NFC" | NFKC can erase compatibility distinctions | Evaluate information loss and collisions before using |
| "One code point is one user-visible letter" | Combining marks/emoji can form multi-code-point grapheme clusters | Distinguish code points, code units, and graphemes |
| "`String.length()` counts visible characters" | It counts UTF-16 code units | Use Unicode segmentation tools when graphemes are needed |
| "Normalizing on write is enough" | Unnormalized queries may fail to match | Apply the same policy on both sides |
| "Normalizer also handles casing, accents, search, and security" | These are distinct problems | Separate normalization, case mapping, collation, and confusable detection |
| "Once NFKC-normalized, no identifier validation is needed" | NFKC does not eliminate all look-alike characters | Combine character policies, input validation, and security profiles |
| "Use `==` to compare normalized strings" | `==` compares object references | Use `equals` |
| "Normalize and overwrite every text immediately" | Some fields require the original text or external compatibility | Classify fields and store original vs. normalized key as needed |

## 14. Comprehension Exercises

**Question 1.** The two strings `"\u00E9"` and `"e\u0301"` can display identically. Why does `equals` return `false`?

**Answer:** They have different UTF-16 sequences; the first contains one precomposed code point, while the second has `e` plus a combining mark. `String.equals` does not perform Unicode normalization automatically.

**Question 2.** To store Vietnamese names without losing accents while unifying canonically equivalent representations, which form should you consider?

**Answer:** **NFC** is typically appropriate for general text; apply it consistently and retain the original if the product requires it.

**Question 3.** Must `Normalizer.normalize("①", NFKC)` and `Normalizer.normalize("①", NFC)` be equal?

**Answer:** **No**. NFKC converts U+2460 into the digit `1`; NFC preserves the circled digit.

**Question 4.** If an application wants accent-insensitive Vietnamese name search, is calling `Normalizer.normalize(name, NFC)` alone enough?

**Answer:** **No**. NFC preserves accents and only unifies canonically equivalent representations. Accent-insensitive search requires an additional search policy and explicit semantic trade-offs.

**Question 5.** Does putting an unnormalized string into a `HashSet` and querying with an NFC string guarantee finding it?

**Answer:** **No**. `HashSet` compares via `hashCode`/`equals` on the actual stored values. Both writes and reads must use the same normalized form if canonically equivalent strings are to share a key.

**Question 6.** Should you NFKC-normalize every password and token received from users to "increase security"?

**Answer:** Do not do this arbitrarily. Authentication systems and tokens have strict matching specifications; changing rules can cause distinct values to collide or break authentication. Only normalize if the system contract explicitly specifies it and applies it uniformly.

## 15. Official References

- **Java SE 17 — `java.text.Normalizer`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/Normalizer.html
- **Java SE 17 — `Normalizer.Form`:** https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/Normalizer.Form.html
- **Unicode Standard Annex #15 — Unicode Normalization Forms:** https://unicode.org/reports/tr15/
- **Unicode Consortium — Normalization FAQ:** https://unicode.org/faq/normalization.html
- **Unicode Technical Standard #39 — Unicode Security Mechanisms:** https://unicode.org/reports/tr39/

**Conclusion:** `java.text.Normalizer` does not alter visual rendering, does not strip accents by default, and does not collapse every visually similar character into one. It converts text into **one of four well-defined Unicode normalization forms**. When matching canonically equivalent content, choose NFC (or NFD as required), normalize **on both sides**, and check for collisions; use NFKC/NFKD only when the application genuinely permits discarding compatibility distinctions.
