# Unicode: Checking isNormalized and Performing normalize in Java

## Learning Objectives

After this lesson, you will be able to:

- Understand why two visually identical `String` values can have different sequences of Unicode code points and cause `String.equals(...)` to return `false`.
- Correctly use the two current APIs of `java.text.Normalizer`: `isNormalized(CharSequence, Normalizer.Form)` and `normalize(CharSequence, Normalizer.Form)`.
- Distinguish the four Unicode normalization forms **NFC, NFD, NFKC, NFKD**, and choose the form matching storage, comparison, and search requirements.
- Write Java 17+ code to check before normalizing, compare two strings after normalization, verify **idempotence**, and observe differences via Unicode code points.
- Recognize what **normalization does not do**: it does not automatically strip Vietnamese accents, change uppercase/lowercase, unify visually similar characters across scripts, or create a security barrier against Unicode spoofing.
- Properly handle real-world pitfalls such as **concatenating two NFC segments producing a non-NFC string**, choosing the wrong compatibility form, and inconsistent normalization across system layers.

**Scope:** Java Unicode text normalization in the standard `java.base` module. `java.text.Normalizer` and the four `Normalizer.Form` values are **current APIs**, documented in Oracle Java SE 26. This lesson uses techniques still applicable today and does not teach obsolete APIs or solutions.

## 1. The Problem: “Looking Alike” Does Not Mean “Same Character Sequence”

In Unicode, the same accented letter can exist in different encoded forms.

For example, the letter **é**:

- **Precomposed form:** `U+00E9` — LATIN SMALL LETTER E WITH ACUTE.
- **Decomposed form:** `U+0065` (LATIN SMALL LETTER E) followed by `U+0301` (COMBINING ACUTE ACCENT).

When rendered with an appropriate font, the two sequences usually appear as the exact same letter. Yet in Java:

```java
String composed = "caf\u00E9";
String decomposed = "cafe\u0301";

System.out.println(composed.equals(decomposed)); // false
```

This is an **illustrative snippet**, not a standalone `main` program. `\u00E9` and `\u0301` are Unicode escapes in Java source. Remember that the `false` result comes from the two `String` objects holding different character sequences, not from an encoding error.

```text
composed:
U+0063 U+0061 U+0066 U+00E9
   c      a      f      é

decomposed:
U+0063 U+0061 U+0066 U+0065 U+0301
   c      a      f      e     ◌́
```

Simple comparisons, data key matching, or exact searches may treat them as two different values even when users expect them to match.

**Unicode normalization** converts a string into one of the **normal forms** defined in *Unicode Standard Annex #15 (UAX #15)*. When two sequences are **canonical equivalents** and are normalized to **the same form**, they have identical normalized forms.

```text
"caf\u00E9" ─────┐
                 ├── Normalizer.normalize(..., NFC) ──> "caf\u00E9"
"cafe\u0301" ────┘
```

This enables comparison according to a chosen rule, but it does not turn every similar-looking character into the same character.

## 2. Two Core Methods of `java.text.Normalizer`

Current API:

```java
public static boolean isNormalized(
        CharSequence src, Normalizer.Form form);

public static String normalize(
        CharSequence src, Normalizer.Form form);
```

These are **abbreviated signatures for learning the API**, not code to declare yourself. `Normalizer` belongs to the `java.text` package in the `java.base` module, so typical Java applications need no external dependencies.

| Method | Question / Action | Result |
| --- | --- | --- |
| `isNormalized(src, form)` | Is the string **already in this normal form**? | `true` or `false` |
| `normalize(src, form)` | Produces a string in the **selected normal form**. | Normalized `String` |

Direct example:

```java
import java.text.Normalizer;

String input = "cafe\u0301";

boolean alreadyNfc =
        Normalizer.isNormalized(input, Normalizer.Form.NFC); // false

String normalized =
        Normalizer.normalize(input, Normalizer.Form.NFC);

boolean nowNfc =
        Normalizer.isNormalized(normalized, Normalizer.Form.NFC); // true
```

This is a **code snippet placed inside a method** and requires a valid Java code context; see the standalone program in section 6 to run end-to-end.

### Input Contract

Both methods accept `CharSequence`, so you can pass a `String`, `StringBuilder`, or other suitable implementation; `normalize(...)` returns a `String`. The `form` parameter must be one of the four defined `Normalizer.Form` values.

According to Java SE 26 Javadoc:

- `src == null` or `form == null` throws `NullPointerException`.
- `isNormalized` reports status **according to the exact form passed**. A string may already be NFC while not NFD; there is no “normalized” answer completely independent of form.
- `normalize` returns a string in the requested form. It **does not modify** the original `String`; `String` in Java is immutable.
- Do not assume `normalize` always allocates a new object or always returns the exact input object. In business logic, compare **contents** rather than using `==` to verify.

### How to Read and Order of the API

```java
Normalizer.isNormalized(value, Form.NFC);
Normalizer.normalize(value, Form.NFC);
```

Both take **content first, form second**. There is no instance method `value.normalize()` in `java.lang.String`; Unicode normalization resides in `java.text.Normalizer`.

## 3. Four Normal Forms: NFC, NFD, NFKC, NFKD

`Normalizer.Form` contains four constants:

| Form | Name | High-level Algorithm | Suitable When |
| --- | --- | --- | --- |
| `NFC` | Normalization Form C | **Canonical decomposition**, canonical ordering of combining marks, then **canonical composition** when possible | General text data, canonical comparison, stored fields wanting compact form |
| `NFD` | Normalization Form D | **Canonical decomposition** and canonical ordering | Analyzing code points or specific deliberate diacritic-processing steps |
| `NFKC` | Normalization Form KC | **Compatibility decomposition** followed by canonical composition | Certain search keys or business rules intentionally folding compatibility characters |
| `NFKD` | Normalization Form KD | **Compatibility decomposition** and canonical ordering | Deliberate analysis/transformation requiring compatibility decomposition |

C and D correspond to **composed** and **decomposed**; the letter **K** emphasizes **compatibility**. Because they include compatibility mappings, NFKC/NFKD can lose character distinctions that NFC/NFD intentionally preserve.

### 3.1. Canonical Normalization

For `e + COMBINING ACUTE` and `é`, Unicode defines them as canonically equivalent. Thus:

```java
String a = "\u00E9";
String b = "e\u0301";

boolean sameNfc =
        Normalizer.normalize(a, Normalizer.Form.NFC)
        .equals(Normalizer.normalize(b, Normalizer.Form.NFC)); // true

boolean sameNfd =
        Normalizer.normalize(a, Normalizer.Form.NFD)
        .equals(Normalizer.normalize(b, Normalizer.Form.NFD)); // true
```

Both `sameNfc` and `sameNfd` are `true`. Both comparisons use **the same form on both sides**.

NFC generally produces `U+00E9` when a suitable precomposed character exists; NFD produces `U+0065 U+0301`. Not every base + combining mark combination has a single precomposed code point: the letter C does not mean “every combination must become a single code point”.

### 3.2. Compatibility Normalization

The ligature character **ﬃ** (`U+FB03` LATIN SMALL LIGATURE FFI) has a compatibility decomposition into the three letters `f`, `f`, `i`.

```java
String ligature = "\uFB03";

boolean equalWithNFC =
        Normalizer.normalize(ligature, Normalizer.Form.NFC)
                .equals("ffi"); // false

boolean equalWithNFKC =
        Normalizer.normalize(ligature, Normalizer.Form.NFKC)
                .equals("ffi"); // true
```

NFC **preserves** the distinction between the ligature `ﬃ` and the three characters `ffi`; NFKC **folds** them into the same compatibility form. NFKD also yields `ffi` in this example.

Compatibility forms can change distinctions related to presentation or meaning in some contexts. **Do not reflexively apply NFKC/NFKD to all data**. Be especially careful with legal documents, product codes, protocol-defined identifiers, data requiring exact preservation, or content users expect to store verbatim.

### 3.3. Quick-Reference Code Point Table

| Input String | NFC | NFD | NFKC | NFKD |
| --- | --- | --- | --- | --- |
| `"\u00E9"` (precomposed é) | `U+00E9` | `U+0065 U+0301` | `U+00E9` | `U+0065 U+0301` |
| `"e\u0301"` (e + acute accent) | `U+00E9` | `U+0065 U+0301` | `U+00E9` | `U+0065 U+0301` |
| `"\uFB03"` (ligature ﬃ) | `U+FB03` | `U+FB03` | `U+0066 U+0066 U+0069` | `U+0066 U+0066 U+0069` |

The values in the table use code points to avoid depending on how fonts/terminals render them. For a sequence of multiple combining marks, normalization also includes a **canonical ordering** step; do not define NFD simply as “splitting one accent” and stop there.

## 4. When to Use `isNormalized` vs. Calling `normalize`

The most direct, readable approach:

```java
String canonical = Normalizer.normalize(input, Normalizer.Form.NFC);
```

You do not necessarily need to call `isNormalized` first. If the goal is always to obtain the normalized value, calling `normalize` once is enough.

If you have a reason to avoid running conversion on values already in the right form, you can write:

```java
static String nfcIfNeeded(String input) {
    return Normalizer.isNormalized(input, Normalizer.Form.NFC)
            ? input
            : Normalizer.normalize(input, Normalizer.Form.NFC);
}
```

This is a **helper method**, not a standalone program. It uses `isNormalized` as a conditional branch; because `String` is immutable, returning `input` when it is already NFC is reasonable.

**Do not assume checking first is always faster.** `isNormalized` also has to inspect the content. If most inputs actually need conversion, you pay the cost of checking and then pay the cost of normalizing. Measure on a real workload before concluding which branch is optimal. Do not use `isNormalized` merely because the method name sounds like it saves work.

A breakdown by use case:

- **Need to validate contract compliance:** if an API only accepts NFC, call `isNormalized(..., NFC)` to determine whether input complies; then **reject or normalize** according to the published policy.
- **Need to canonicalize before storage/comparison:** call `normalize(..., NFC)` consistently on all inputs.
- **Need canonical decomposition for subsequent analysis:** use `normalize(..., NFD)`, while understanding it may increase the code point count.
- **Need compatibility folding by business design:** consider NFKC/NFKD, clearly documenting which data may be folded.

## 5. Relationship to `String.equals`, Code Points, and UTF-16

A Java `String` is a sequence of `char`s (UTF-16 code units), not “an array of user-visible characters”. Concepts commonly conflated:

| Concept | Purpose |
| --- | --- |
| **UTF-16 code unit** | One Java `char`; `String.length()` counts the number of code units. |
| **Unicode code point** | A Unicode scalar/code value, which can occupy one or two UTF-16 code units. |
| **Grapheme cluster** | A character cluster a user perceives as a single display unit, which can consist of multiple code points. |
| **Normalization form** | Rules for transforming code point sequences according to canonical/compatibility equivalence. |

With `e + COMBINING ACUTE`, we have **two code points** yet may see **one grapheme**. Normalizing to NFC typically converts it into precomposed `é`, whereas NFD keeps the decomposed form. Thus `String.length()` **can change** upon normalization and does not directly represent the number of “characters the user sees”.

To inspect code points systematically in Java 17+, use:

```java
static String codePoints(String s) {
    return s.codePoints()
            .mapToObj(cp -> String.format(
                    Locale.ROOT, "U+%04X", cp))
            .collect(Collectors.joining(" "));
}
```

This is a helper used in the complete example below and requires importing `java.util.Locale` and `java.util.stream.Collectors`.

**Do not use `for (char c : s.toCharArray())` to reason about all Unicode code points.** A code point outside the Basic Multilingual Plane uses a surrogate pair in UTF-16. `String.codePoints()` handles code point units properly; handling grapheme clusters requires a separate segmentation strategy.

## 6. Complete, Compilable, Runnable Java 17+ Example

The following exercise verifies:

1. `String.equals` on two canonically equivalent strings can still return `false` before normalization.
2. `isNormalized` returns the right value for NFC/NFD.
3. `normalize` brings them to the same NFC form while yielding exact code points.
4. NFKC/NFKD fold the compatibility ligature `U+FB03` into the three letters `ffi`, whereas NFC does not.
5. Normalization is **idempotent** for a given form.
6. The source string is not mutated.
7. **Concatenating two segments that are each already NFC** can produce a string that is **not NFC**.

Create a file named **`NormalizationDemo.java`** with the full code:

```java
import java.text.Normalizer;
import java.text.Normalizer.Form;
import java.util.Locale;
import java.util.stream.Collectors;

public class NormalizationDemo {
    private static String codePoints(String s) {
        return s.codePoints()
                .mapToObj(cp -> String.format(Locale.ROOT, "U+%04X", cp))
                .collect(Collectors.joining(" "));
    }

    private static void check(String name, boolean condition) {
        if (!condition) {
            throw new AssertionError(name);
        }
        System.out.println(name + "=true");
    }

    private static String nfcIfNeeded(String input) {
        return Normalizer.isNormalized(input, Form.NFC)
                ? input
                : Normalizer.normalize(input, Form.NFC);
    }

    public static void main(String[] args) {
        String composed = "caf\u00E9";
        String decomposed = "cafe\u0301";

        check("rawDifferent", !composed.equals(decomposed));
        check("decomposedNotNFC", !Normalizer.isNormalized(decomposed, Form.NFC));
        check("composedIsNFC", Normalizer.isNormalized(composed, Form.NFC));

        String canonical = Normalizer.normalize(decomposed, Form.NFC);
        check("equalAfterNFC", canonical.equals(Normalizer.normalize(composed, Form.NFC)));
        System.out.println("NFC.codePoints=" + codePoints(canonical));

        String expanded = Normalizer.normalize(composed, Form.NFD);
        check("decomposedIsNFD", Normalizer.isNormalized(decomposed, Form.NFD));
        check("composedNotNFD", !Normalizer.isNormalized(composed, Form.NFD));
        System.out.println("NFD.codePoints=" + codePoints(expanded));

        String ligature = "\uFB03";
        check("ligatureNFCisNotLetters",
                !Normalizer.normalize(ligature, Form.NFC).equals("ffi"));
        check("ligatureNFKCequalsLetters",
                Normalizer.normalize(ligature, Form.NFKC).equals("ffi"));
        check("ligatureNFKDequalsLetters",
                Normalizer.normalize(ligature, Form.NFKD).equals("ffi"));
        System.out.println("NFKC.codePoints=" +
                codePoints(Normalizer.normalize(ligature, Form.NFKC)));

        check("nfcIdempotent",
                canonical.equals(Normalizer.normalize(canonical, Form.NFC)));
        check("nfcIfNeeded", nfcIfNeeded(decomposed).equals(composed));
        check("sourceUnchanged", decomposed.equals("cafe\u0301"));

        String left = "e";
        String right = "\u0301";
        check("eachPartIsNFC",
                Normalizer.isNormalized(left, Form.NFC)
                && Normalizer.isNormalized(right, Form.NFC));
        check("concatenationNotNFC",
                !Normalizer.isNormalized(left + right, Form.NFC));
        check("renormalizeAfterConcat",
                Normalizer.normalize(left + right, Form.NFC).equals("\u00E9"));
    }
}
```

### Compile and Run

From the directory containing `NormalizationDemo.java`, using **JDK 17 or later**:

```bash
javac --release 17 NormalizationDemo.java
java NormalizationDemo
```

No third-party libraries or module path are required. `Normalizer` resides in `java.base`, built into Java SE.

### Verified Actual Output

The program was compiled and run on **OpenJDK 21** using `javac --release 17`. Exact output:

```text
rawDifferent=true
decomposedNotNFC=true
composedIsNFC=true
equalAfterNFC=true
NFC.codePoints=U+0063 U+0061 U+0066 U+00E9
decomposedIsNFD=true
composedNotNFD=true
NFD.codePoints=U+0063 U+0061 U+0066 U+0065 U+0301
ligatureNFCisNotLetters=true
ligatureNFKCequalsLetters=true
ligatureNFKDequalsLetters=true
NFKC.codePoints=U+0066 U+0066 U+0069
nfcIdempotent=true
nfcIfNeeded=true
sourceUnchanged=true
eachPartIsNFC=true
concatenationNotNFC=true
renormalizeAfterConcat=true
```

Each `...=true` line in the code is printed only if the corresponding condition holds; otherwise the `check` helper throws `AssertionError`. Thus the program acts as both an illustration and an executable test suite, not just printing hand-written expected values.

**Why print code points instead of direct characters?** Because combining marks and fonts/terminals can make two sequences look alike or render differently. The `U+...` strings verify the exact Unicode transformation without relying on visual rendering.

## 7. Explaining Each Group of Checks

### 7.1. Initially Different Canonical Forms

`composed.equals(decomposed)` is `false` because the first string ends with `U+00E9` while the second ends with `U+0065 U+0301`. `String.equals` does not normalize automatically.

`isNormalized(decomposed, NFC)` is `false`; `isNormalized(composed, NFC)` is `true`. When we apply `normalize(..., NFC)` to both, they compare with `equals` and evaluate to `true`.

### 7.2. NFD Expands Precomposed Characters

The string `"caf\u00E9"` under NFD contains code points `U+0063 U+0061 U+0066 U+0065 U+0301`. In this example the code point count increases from four to five; this is **not** accent removal, as `U+0301` is still present.

### 7.3. Ligatures and Compatibility Forms

`NFC` of `U+FB03` still differs from the three letters `ffi`; `NFKC`/`NFKD` replace it with `U+0066 U+0066 U+0069`. This is **compatibility equivalence**, which is broader than canonical equivalence.

This helps in some search scenarios, but may be inappropriate if the difference between a special character and a plain sequence of letters must be preserved.

### 7.4. Idempotence

Once `canonical` is already NFC:

```java
Normalizer.normalize(canonical, Form.NFC).equals(canonical) // true
```

This property is called **idempotence**: repeatedly normalizing with **the same form** causes no further changes. This is a key invariant for ingestion pipelines or normalizing data before storage. Do not overgeneralize this to “any string normalized under **two different forms in arbitrary order** stays unchanged”.

### 7.5. Original String Is Unchanged

`String` in Java is immutable. `Normalizer.normalize(...)` returns a new result in terms of logical content without overwriting `decomposed`. To keep the normalized value:

```java
String normalized = Normalizer.normalize(original, Form.NFC);
```

Do not just call `Normalizer.normalize(original, Form.NFC);`, discard the return value, and assume `original` was updated.

### 7.6. Concatenating Two NFC Strings Can Break NFC

This is a subtle trap:

```java
String left = "e";
String right = "\u0301";

boolean eachAlreadyNfc =
        Normalizer.isNormalized(left, Form.NFC)
        && Normalizer.isNormalized(right, Form.NFC); // true

String combined = left + right;
boolean combinedAlreadyNfc =
        Normalizer.isNormalized(combined, Form.NFC); // false

String fixed = Normalizer.normalize(combined, Form.NFC);
```

Both parts are independently NFC, yet when `e` and the acute accent are joined, the new string forms a pair that can compose into `é`. **The set of NFC strings is not closed under arbitrary concatenation.**

Therefore, when building a value from multiple user-supplied fragments, **re-normalize the final result** at the data boundary. Similarly, do not arbitrarily split a string into pieces, normalize each piece separately, and concatenate them assuming the entire string is guaranteed to be normalized.

## 8. Unicode Normalization in Vietnamese Data

Vietnamese uses many tone marks and diacritics. A character may exist as a precomposed character or a sequence of base letter + combining marks; some cases require **multiple combining marks**. Unicode normalization orders combining marks and composes them into appropriate code points when a canonical mapping exists.

Conceptual example:

```java
String decomposed = "a\u0306\u0301"; // a + breve + acute accent
String canonical = Normalizer.normalize(decomposed, Normalizer.Form.NFC);
```

The snippet above is **illustrative**; to verify exact code points for production data, use `codePoints(...)` as in the main example rather than relying on visual inspection. For systems accepting text from multiple keyboards, devices, or copy/paste sources, normalizing to a single form reduces the risk of canonically equivalent strings being treated as different.

However:

- **NFC does not delete tone marks.** `á` does not automatically become `a`; it remains an accented letter in NFC form.
- **NFD does not automatically strip accents.** It may convert accents into combining marks, but the marks remain.
- **NFKC does not convert all Vietnamese letters to ASCII.** Letters like `đ` are not canonical or compatibility variants of `d`.
- Unicode normalization **does not auto-correct spelling**, recognize Vietnamese words, or fix IME errors.
- In many contexts, Vietnamese accents distinguish words and identities; stripping accents can cause collisions or corrupt data.

If business logic needs **accent-insensitive search**, build a separate search strategy. It may involve an NFD step followed by handling combining marks, but that is a **lossy transformation** and is not equivalent to normalizing. Never overwrite original data with an accent-stripped version just to support search.

## 9. Normalization Is Not Case Folding, Collation, or Anti-Spoofing

These topics relate to Unicode, yet answer different questions:

| Need | Does Normalizer fully solve it? | Considerations |
| --- | --- | --- |
| Two canonically equivalent sequences | **Yes**, when normalized to the same form. | Consistent NFC/NFD |
| Two compatibility equivalents | Only with **NFKC/NFKD**, depending on mappings. | Risk of collapsing distinctions |
| `"A"` and `"a"` | **No**. | Case mapping/case folding, locale, and business rules |
| Linguistic sorting | **No**. | `Collator` and appropriate locale/strength configuration |
| Accent-insensitive search | **No automatically**. | Search index/analysis with explicit rules |
| Latin `a` vs. lookalike letter `a` from another script | **Not guaranteed**. | Independent Unicode confusables/spoofing protection |
| Grapheme clusters, emoji sequences | **Not** a display segmentation algorithm. | Grapheme breaking and UI handling |
| String validation for identifiers/passwords | **Incomplete**. | Schema validation, security, separate normalization policy |

For instance, `Normalizer.normalize("ABC", Form.NFC)` does not convert to `"abc"`. Similarly, NFKC is not a filter against all lookalike characters. Visually similar letters from different scripts can remain distinct code points under every normalization form.

**For security-sensitive identifiers:** normalization is one part of protocol design, not a “make more secure” button. Different systems may establish different rules for NFKC, case mapping, allowed characters, and confusable warnings. Normalize only according to the form defined and tested by the protocol/application; do not silently merge accounts or alter secret semantics after the system is live.

## 10. Designing a Consistent Storage and Comparison Pipeline

A text data flow typically has these steps:

```text
Bytes from client/file/network
         |
         v
Decode charset (e.g., UTF-8)
         |
         v
Validate input policy and handle null/size
         |
         v
Normalizer.normalize(text, Form.NFC)
         |
         +--> store canonical value (if contract permits)
         |
         +--> use comparison/search key under the same policy
```

**Order must be designed carefully.** If length limits count code points or UTF-16 units, normalization can change the count. Thus, if an application limits raw input size for performance, check raw size first; if limiting validity of the **stored value**, check after normalization as well.

### 10.1. Choosing One Clear Form

For general text where canonical equivalence is the requirement, **NFC is usually a suitable default**. When a system has specific identifier, search, or compatibility rules, explicitly document why NFKC or another form is used.

Do not store NFC in one place while the lookup side uses NFD and compares with `String.equals`. All places issuing or checking the same key must follow **the same policy**.

### 10.2. Comparing After Normalizing Both Sides

```java
static boolean canonicallyEqual(String left, String right) {
    return Normalizer.normalize(left, Normalizer.Form.NFC)
            .equals(Normalizer.normalize(right, Normalizer.Form.NFC));
}
```

This is an **illustrative helper**, assuming `left` and `right` are non-null. It checks equality **after NFC canonical normalization**. It does not imply case-insensitive, accent-insensitive, locale, or compatibility equality.

For large datasets, decide to store the canonical key and cache at the appropriate layer instead of repeatedly normalizing on every comparison; at the same time ensure **actual keys are generated and queried through the same pipeline**.

### 10.3. Store the Original or the Normalized Version?

It depends on requirements. If verbatim input must be preserved (audits, documents, data signatures, original user entry), store **raw text** separately and derive an additional **normalized comparison key**. If the contract specifies canonicalization before writing, storing only the normalized value is fine, provided it is clearly communicated to partners/clients.

**Do not modify signed or hashed data and expect the signature/hash to still match.** Normalization changes the code unit/byte sequence for inputs requiring conversion; if the system signs/hashes bytes, either normalize per protocol **before** that step or never modify data after signing.

### 10.4. Database Indexes and Migration

If the application has a uniqueness key based on a normalized form, apply the same function on the write path, uniqueness check path, and query path. When migrating legacy data to NFC/NFKC, **collisions** can emerge because previously distinct strings now become the same key. Generate a collision report and resolve according to business rules before enabling unique constraints; never silently overwrite records.

Do not assume database collation, Java Normalizer, and search analyzers always produce equivalent results. Those engines may have their own rules for locale, case, and accents.

## 11. Notes on Unicode Version and Operating Systems

The Unicode Standard releases new versions. Different JDKs may bundle Unicode data at different levels; Java SE 26 documents newer Unicode data than older JDKs. When testing unusual strings or recently added characters, know the **JDK/Unicode version** of your environment.

However, **do not write logic assuming “running a newer JDK will automatically change previously stable NFC strings”**. Unicode normalization has long-standing stability policies. For a system requiring byte-for-byte deterministic keys across services, still test uniformly across the runtimes actually deployed and document the normalization policy.

You do not need to pick different algorithms for Windows/Linux/macOS just because of Unicode: `java.text.Normalizer` is a standard Java API. However, byte input/decoding steps, display fonts, keyboard input methods, database collations, and other libraries can differ; do not confuse those differences with normalization itself.

## 12. Edge Cases to Test

### 12.1. Empty String

The empty string is already normalized in every normal form; normalizing an empty string yields an empty string.

```java
boolean ok = Normalizer.isNormalized("", Normalizer.Form.NFC); // true
String result = Normalizer.normalize("", Normalizer.Form.NFC);  // ""
```

This is an illustrative snippet. For an application, disallowing empty names is schema validation, not a Unicode normalization issue.

### 12.2. Null Input

```java
// Normalizer.normalize(null, Normalizer.Form.NFC);
// => NullPointerException per Javadoc.
```

Similarly, passing `null` for `form` is invalid. If an internal API is designed for nullable inputs, handle null explicitly before calling Normalizer; do not assume `null` means an empty string.

### 12.3. Mutable `CharSequence` Data

`StringBuilder` is also a `CharSequence`. If one thread mutates its contents while another calls normalization, the result may not behave as a stable snapshot. In multithreaded systems, freeze input into an immutable `String` before processing.

### 12.4. Malformed UTF-16 Strings

A Java `String` can contain unpaired surrogates from abnormal string construction. `Normalizer` normalizes text; it **is not an API for validating all UTF-16, UTF-8, or Unicode security profile rules**. If data must be valid under a strict encoding standard, validate at the input and decoding stages rather than expecting `isNormalized` to catch every issue.

### 12.5. Combining Marks at Concatenation Boundaries

`isNormalized(partA, NFC) && isNormalized(partB, NFC)` **does not guarantee** `isNormalized(partA + partB, NFC)`. The demo proves this with `"e" + "\u0301"`. Normalize the full string after concatenation or use a boundary-aware streaming normalization algorithm.

### 12.6. Long Strings and Performance

For large inputs, normalization must process code point sequences and may produce content of a different length. Apply length limits and allocation bounds according to system requirements. Do not choose between “check then normalize” and “normalize directly” by speed intuition; benchmark with your actual input distribution.

### 12.7. Normal Form vs. Business Validity

A string can be in NFC yet not NFD (and vice versa). `isNormalized` does not prove a string is valid as a username, email, domain name, or path. Each identifier type has **its own specification**; Unicode normalization is only one component when that specification permits it.

## 13. Common Errors

| Symptom | Cause | How to Fix |
| --- | --- | --- |
| Two visually identical strings return `false` for `equals` | Different composed and decomposed forms. | Normalize **both** to the same form, typically NFC when appropriate. |
| Called `normalize(...)` and saw original variable unchanged | `String` is immutable; return value ignored. | Assign result to a new variable or deliberately replace reference. |
| `isNormalized(text, NFD) == false` even though text is NFC | Checking a **different form**. | Determine form policy and check that exact form. |
| NFKC makes two previously different keys identical | Compatibility mappings are broader than canonical. | Re-evaluate policy, handle collisions and source data. |
| Normalized parts individually, yet concatenated string is not NFC | Normalization is not closed under arbitrary concatenation. | Normalize the complete value after joining. |
| Expected NFD to produce an accent-stripped string | NFD keeps combining marks. | Design an accent-insensitive search pipeline separately; do not call it normalization. |
| Expected NFC or NFKC to lowercase automatically | Normalization is not case folding. | Separate case handling and locale-sensitive behavior. |
| Thought normalizing solves spoofing/confusables | Many lookalike code points are neither canonically nor compatibility equivalent. | Add appropriate security profiles/identifier validation. |
| Used `s.length()` as visible character count | Java counts UTF-16 code units, not grapheme clusters. | Use the right counting method per requirement; `codePoints()` only counts code points. |
| `NullPointerException` when normalizing | `src` or `form` is null. | Validate null and specify form explicitly. |
| Normalized on write layer but not read layer | Inconsistent policy. | Normalize both queries/keys and stored data, or store canonical key. |
| Comparing Unicode with `==` | `==` compares object identity, not content value. | Use `String.equals` on two strings normalized to the same form. |

## 14. Self-Check Questions

**Question 1.** `"caf\u00E9"` and `"cafe\u0301"` look identical. Why is `equals` `false`?

**Answer:** The two strings have different code point sequences (`U+00E9` vs. `U+0065 U+0301`). `String.equals` does not normalize automatically.

**Question 2.** To check if a string is already in NFC, what do you call?

**Answer:** `Normalizer.isNormalized(text, Normalizer.Form.NFC)`. It returns a boolean; it does not transform the value.

**Question 3.** To convert to NFC, what do you call? Does the original string change?

**Answer:** `String result = Normalizer.normalize(text, Normalizer.Form.NFC)`. The original `String` is not modified; you must use the return value.

**Question 4.** Does NFD of precomposed `é` remove the acute accent?

**Answer:** No. It converts to `e + COMBINING ACUTE`; the accent remains present.

**Question 5.** Why can NFKC turn `ﬃ` into `ffi` while NFC does not?

**Answer:** NFKC permits **compatibility decomposition**, whereas NFC handles **canonical equivalence** and preserves this compatibility distinction.

**Question 6.** Two strings both have `isNormalized(..., NFC) == true`. Is their concatenation guaranteed to be NFC?

**Answer:** No. `"e"` and `"\u0301"` are individually NFC, yet their concatenation can compose into `é`, so the joined string is not NFC. Re-normalize after concatenating.

**Question 7.** Can `normalize(text, NFKC)` be used directly as a solution against Unicode spoofing and for normalizing passwords?

**Answer:** No. It does not replace identifier/credential policies and does not cover confusables. Sensitive data must follow protocol standards, preserve necessary distinctions, and check collision risks.

**Question 8.** Why not always call `isNormalized` before `normalize` for speed?

**Answer:** `isNormalized` also incurs inspection cost. If most data needs conversion, you may pay twice. Choose based on measurements and intent (validate vs. transform).

**Question 9.** Does converting to NFC make `String.length()` reflect the number of grapheme clusters?

**Answer:** No. NFC may reduce code points/UTF-16 units in some cases, but grapheme segmentation is a separate problem.

**Question 10.** When a system uses normalized keys for lookups, what must be agreed upon?

**Answer:** Normalization form, case/compatibility handling if any, version/policy for special data, normalization boundaries, and collision-handling rules. Both write and lookup paths must apply them consistently.

## 15. Suggested Practice Exercises

### Exercise 1 — Normalize Before Exact Search

Create two `String`s from the same accented letter, one precomposed and one combining. Verify:

1. Initial `equals` returns `false`.
2. Both strings after `Normalizer.normalize(..., NFC)` have `equals == true`.
3. `isNormalized(..., NFC)` returns `true` for both new results.

Do not add lowercasing or accent stripping, because the requirement is strictly **canonical equivalence**.

### Exercise 2 — Verify Idempotence

Take 4–5 strings including ASCII, Vietnamese, combining marks, ligatures, and emoji. For each form `F`, check:

```java
String once = Normalizer.normalize(text, F);
String twice = Normalizer.normalize(once, F);

if (!once.equals(twice)) {
    throw new AssertionError("Normalization must be idempotent");
}
```

This is a **snippet inside a test loop** with `text` and `F` defined beforehand; not a standalone file. Do not assume NFC and NFKC outputs for every test string are equal.

### Exercise 3 — Check Concatenation Boundaries

Create `left = "e"`, `right = "\u0301"`. Prove each part separately is NFC, while `left + right` is not NFC. Then normalize the concatenated string and print code points.

### Exercise 4 — Evaluate a Search Policy

Given original display data `ﬃ`, `ffi`, and two representations of `é`. Generate two keys:

- `canonicalKey = normalize(text, NFC)`;
- `compatibilityKey = normalize(text, NFKC)`.

Identify which groups of data collapse in each key, then discuss when a key may be placed in a unique index. Do not alter original data if users need exact preservation.

## Current Official References

- [Oracle Java SE 26 — `java.text.Normalizer`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html): `normalize`, `isNormalized`, `Normalizer.Form`, input/null contracts, and precomposed/decomposed examples.
- [Oracle Java SE 26 — `Normalizer.Form`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.Form.html): `NFC`, `NFD`, `NFKC`, `NFKD`.
- [Unicode Standard Annex #15 — Unicode Normalization Forms](https://www.unicode.org/reports/tr15/): canonical/compatibility decomposition, composition, ordering, stability, and essential normalization rules.
- [Oracle Java SE 26 — `String`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html): UTF-16, `equals`, `codePoints`, `length`.
- [Oracle Java SE 26 — `Character`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Character.html): code points, surrogate pairs, and the Unicode data version supported by Java.

**Key takeaway:** `isNormalized(text, form)` **checks** whether text already follows a normal form; `normalize(text, form)` **converts** text to that form and returns a `String`. NFC/NFD handle canonical equivalence; NFKC/NFKD extend to compatibility mappings. Always unify the form per product rules, re-normalize after concatenating potentially interacting fragments, and do not confuse Unicode normalization with accent stripping, lowercasing, collation, or Unicode security.
