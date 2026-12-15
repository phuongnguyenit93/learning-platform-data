# Normalizing Text with `Normalizer`

Two Unicode strings can look identical while containing different sequences of code points. For example, the Vietnamese letter `ắ` can be represented by a single precomposed code point or by the letter `a` together with combining marks. `String.equals()` compares exact UTF-16 code units, so the two strings are not equal if unnormalized.

`java.text.Normalizer` converts text into one of four Unicode normalization forms: NFC, NFD, NFKC, or NFKD. For general text, NFC is usually the appropriate choice for storage, interchange, and comparison of canonically equivalent strings. NFKC/NFKD additionally discard certain compatibility differences and can alter meaning or presentation; use them only when the data domain's rules require it.

`Normalizer` has been an official Java SE API since Java 6, not a new or preview feature of Java 26. What matters when upgrading is the Unicode data supported by the runtime: JDK 26 and JDK 27 use Unicode 17.0. Unicode 18.0 was released in September 2026, though one should not assume JDK 27 already incorporates that version.

## Learning Objectives

After this lesson, you can:

- Explain why two visually identical strings can differ when compared with `String.equals()`.
- Distinguish between canonical equivalence and compatibility equivalence.
- Choose the right form among NFC, NFD, NFKC, or NFKD for the intended purpose.
- Use `Normalizer.normalize()` and `Normalizer.isNormalized()` in Java.
- Normalize data before comparing, generating search keys, or storing with a consistent rule.
- Understand why normalization is not synonymous with case folding, diacritic stripping, transliteration, or homoglyph detection.
- Properly handle risks when using NFKC with identifiers, passwords, and multilingual content.
- Recognize the impact of the JDK's Unicode version on new code points.

## 1. Why Is Unicode Normalization Needed?

Unicode represents text using code points; one displayed grapheme can consist of one or more code points. Some letters can be represented by multiple equivalent sequences of code points. For instance, the letter `ắ` can use:

- Precomposed form: U+1EAF `LATIN SMALL LETTER A WITH BREVE AND ACUTE`.
- Decomposed form: U+0061 `LATIN SMALL LETTER A`, U+0306 `COMBINING BREVE`, U+0301 `COMBINING ACUTE ACCENT`.

Both representations have the same textual meaning and are considered canonically equivalent by Unicode. However, Java `String.equals()` compares UTF-16 code unit sequences, so the result before normalization is `false`:

```java
String composed = "\u1EAF";
String decomposed = "a\u0306\u0301";

System.out.println(composed.equals(decomposed)); // false
```

This can cause bugs when:

- Searching for a Vietnamese name stored in precomposed form while the user enters it in decomposed form.
- Checking duplicate usernames or display names.
- Creating `Map` keys, unique database keys, or cache keys from text.
- Comparing data received from multiple operating systems, keyboards, APIs, or storage systems.
- Exchanging data with a system that uses a different Unicode normalization form.

Normalization converts equivalent strings into the same chosen form. After NFC normalization, the example above can be compared using `String.equals()`.

## 2. The Four Forms: NFC, NFD, NFKC, and NFKD

Unicode Standard Annex #15 defines four normalization forms. There are two independent choices: whether decomposition preserves compatibility differences, and whether composition is reapplied to produce precomposed characters.

| Form | Name | Rule | Common purpose |
|---|---|---|---|
| NFC | Canonical Decomposition, followed by Canonical Composition | Canonical decomposition then recompose where possible | Common standard form for text interchange and storage |
| NFD | Canonical Decomposition | Canonical decomposition without recomposition | Internal processing, analyzing combining marks |
| NFKC | Compatibility Decomposition, followed by Canonical Composition | Decompose compatibility forms as well, then recompose where possible | Identifiers or comparison keys with an explicit compatibility rule |
| NFKD | Compatibility Decomposition | Canonical and compatibility decomposition without recomposition | Internal processing when decomposed components must be inspected |

**Canonical equivalence** preserves character meaning differences and only unifies representations defined by Unicode as canonically equivalent. NFC and NFD represent the same canonical equivalence class, one composed and one decomposed.

**Compatibility equivalence** also folds certain characters that have different visual appearances or presentation styles but are defined as equivalent in certain contexts. NFKC and NFKD can transform characters such as ligatures, full-width letters, circled digits, or superscripts. These transformations can lose distinctions that the original content intended to preserve.

### Canonical example: Vietnamese letters

```java
import java.text.Normalizer;
import java.text.Normalizer.Form;

String composed = "\u1EAF";       // precomposed ắ
String decomposed = "a\u0306\u0301"; // a + breve + acute

String nfc = Normalizer.normalize(decomposed, Form.NFC);
String nfd = Normalizer.normalize(composed, Form.NFD);

System.out.println(nfc.equals(composed)); // true
System.out.println(nfd.equals(decomposed)); // true
```

NFC combines components into precomposed characters when Unicode defines an appropriate composition. NFD does the reverse by decomposing precomposed characters into canonical components.

### Compatibility example: full-width and ligatures

```java
String fullWidth = "\uFF21\uFF22\uFF23"; // ＡＢＣ
String ligature = "\uFB03";               // ﬃ

System.out.println(Normalizer.normalize(fullWidth, Form.NFC));
// ＡＢＣ: NFC preserves compatibility differences

System.out.println(Normalizer.normalize(fullWidth, Form.NFKC));
// ABC

System.out.println(Normalizer.normalize(ligature, Form.NFKC));
// ffi
```

NFKC can be useful when an identifier domain wants to treat full-width letters as equivalent to ASCII letters or fold ligatures into their corresponding letter sequences. However, if text must preserve presentation, typography, or symbol semantics, NFKC can lose information.

## 3. Using `Normalizer.normalize()` and `isNormalized()`

`Normalizer` is in the `java.text` package. Its two primary methods are:

```java
public static String normalize(CharSequence src, Normalizer.Form form)
public static boolean isNormalized(CharSequence src, Normalizer.Form form)
```

`normalize()` returns a `String` in the requested normalization form. `isNormalized()` checks whether the string is already in that form; this method does not allocate a normalized copy. Both throw `NullPointerException` if the source argument or form is `null`.

Example of creating a shared NFC normalization helper:

```java
import java.text.Normalizer;
import java.util.Objects;

static String normalizeForStorage(String input) {
    Objects.requireNonNull(input, "input");
    return Normalizer.normalize(input, Normalizer.Form.NFC);
}
```

You can check before normalizing:

```java
String input = "a\u0306\u0301";

if (!Normalizer.isNormalized(input, Normalizer.Form.NFC)) {
    input = Normalizer.normalize(input, Normalizer.Form.NFC);
}
```

Calling `isNormalized()` before every `normalize()` is not required. If an application always normalizes at the ingestion boundary, it can normalize directly and avoid a separate check pass. `isNormalized()` is useful when validating that input is already normalized or when auditing/inspecting stored data.

Normalization is an idempotent transformation: normalizing a string that is already in that form again does not change the result.

```java
String once = Normalizer.normalize(input, Normalizer.Form.NFC);
String twice = Normalizer.normalize(once, Normalizer.Form.NFC);

System.out.println(once.equals(twice)); // true
```

## 4. Choosing NFC for General Text

For personal names, addresses, article content, product names, and multilingual text, NFC is usually the practical choice to unify canonical representations without collapsing compatibility differences. NFC also interoperates well with data converted from legacy encodings, which commonly used precomposed characters.

An ingestion pipeline can follow these steps:

1. Decode bytes into text using the charset specified by the protocol, usually UTF-8.
2. Validate data according to the application's input rules.
3. Normalize the string to NFC.
4. Store or build comparison keys from the normalized string.
5. When querying, apply the same NFC rule before searching or comparing.

Example of using NFC for a display name key:

```java
import java.text.Normalizer;
import java.util.HashMap;
import java.util.Map;

static String displayNameKey(String input) {
    return Normalizer.normalize(input, Normalizer.Form.NFC);
}

Map<String, String> displayNames = new HashMap<>();

displayNames.put(displayNameKey("\u1EAF"), "Registered name");

String query = "a\u0306\u0301";
System.out.println(displayNames.get(displayNameKey(query)));
// Registered name
```

In production systems, specify clearly whether the data stored in the database is normalized or whether only a normalized comparison key is stored. If you keep the original text for display/audit, store the display field and the comparison key separately. Unique indexes must enforce the same normalization policy as the application layer so the two layers do not treat data differently.

## 5. NFC/NFD Is Not Diacritic Removal

NFD decomposes accented letters into base letters and combining marks. It does not delete accents. For example:

```java
String text = "Tiếng Việt";
String decomposed = Normalizer.normalize(text, Normalizer.Form.NFD);

System.out.println(decomposed);
// Accented letters are represented by base letters and combining marks.
```

If you want accent-insensitive searching, that is a separate transformation, often called accent-insensitive search. You can build a search key by decomposing to NFD and stripping Unicode marks, but this operation is lossy and language-dependent.

Narrow illustrative example for a Vietnamese/Latin search index:

```java
import java.text.Normalizer;
import java.util.Locale;

static String latinSearchKey(String input) {
    String decomposed = Normalizer.normalize(
            input, Normalizer.Form.NFD);

    StringBuilder result = new StringBuilder();
    decomposed.codePoints()
            .filter(cp -> {
                int type = Character.getType(cp);
                return type != Character.NON_SPACING_MARK
                        && type != Character.COMBINING_SPACING_MARK
                        && type != Character.ENCLOSING_MARK;
            })
            .forEach(result::appendCodePoint);

    return result.toString().toLowerCase(Locale.ROOT);
}
```

This is only an example for generating an auxiliary search key in a defined domain. Do not use it to overwrite original text or for official identity comparisons. In Vietnamese, stripping accents merges distinct words such as `ma`, `má`, `mà`, `mả`, `mã`, `mạ`. In many other scripts, combining marks are essential components of vowels or consonants; stripping them can corrupt text.

If fuzzy or accent-insensitive search is required, preserve the original value, generate a separate search key, and explicitly document which distinctions are allowed to be collapsed. For linguistic search, `Collator` or a multilingual search library may be more suitable than global mark stripping.

## 6. NFKC/NFKD Can Lose Distinctions

Compatibility decomposition is designed to fold presentation forms that a particular application wishes to treat as equivalent. Some examples:

| Input character | NFC | NFKC | Change |
|---|---|---|---|
| `Ａ` (full-width A) | `Ａ` | `A` | Folds full-width with ASCII |
| `ﬃ` (ligature ffi) | `ﬃ` | `ffi` | Folds ligature with letter sequence |
| `①` (circled digit one) | `①` | `1` | Strips decorative/circled form |
| `²` (superscript two) | `²` | `2` | Strips superscript presentation |

These changes can be helpful for identifier keys or search data with an explicit profile. They are unsuitable as a default for display content, scientific or mathematical text, documents with special typography, or data users expect to remain verbatim.

For example, NFKC turns `²` into `2`; if the content is the formula `m²`, the result may no longer convey the exponent notation the author intended to keep. Similarly, `①` may be a decorative ordinal marker with layout meaning rather than the digit `1` in every context.

NFKC is not transliteration and does not turn all visually similar characters into one. For example, Latin `a` and Cyrillic `а` are two distinct code points; NFKC does not automatically turn them into the same letter.

## 7. Normalization, Case Handling, and Locale Comparison Are Different Tasks

`Normalizer` does not perform case folding. NFC of `Java` still differs from NFC of `java`. If business logic requires case-insensitive comparison, appropriate casing rules must be added.

```java
import java.text.Normalizer;
import java.util.Locale;

static String caseInsensitiveKey(String input) {
    String normalized = Normalizer.normalize(
            input, Normalizer.Form.NFC);
    return normalized.toLowerCase(Locale.ROOT);
}
```

`Locale.ROOT` avoids depending on the machine's default locale, yet `toLowerCase(Locale.ROOT)` is still not full Unicode case folding. Some letters have special case mapping rules or map to multiple characters; if you need Unicode case-insensitive identifier matching, use specified case-folding rules instead of assuming lowercase is equivalent.

If you need sorting or comparison according to linguistic rules, use `java.text.Collator` with an appropriate locale. String normalization does not replace collation: NFC unifies representation, while Collator determines ordering and sensitivity levels per language.

## 8. Identifiers and Unicode Security

Normalization can reduce some different representations of the same identifier, but `Normalizer` alone is not enough to build a safe username policy.

For identifiers, define at least:

- Which normalization form is used: NFC or an NFKC-based profile.
- Whether it is case-sensitive; if not, use simple/full case folding per specification.
- Which scripts, characters, combining marks, default-ignorable code points, and control characters are allowed.
- Whether identifiers mixing multiple scripts are permitted.
- How to detect identifiers that look alike yet use different code points.
- Which Unicode version and security data are used when generating comparison keys.

Unicode Standard Annex #31 describes identifier profiles, including `toNFKC_Casefold`. This transformation combines compatibility normalization, case folding, and removal of certain default-ignorable code points. Java `Normalizer` provides only NFC, NFD, NFKC, and NFKD; it does not directly provide `toNFKC_Casefold` or full case folding. If you need that profile, use a dedicated Unicode library such as ICU4J and follow the chosen Unicode data version.

Unicode Technical Standard #39 describes mechanisms for detecting confusables and mixed-script text. For example, an identifier can mix Latin letters with visually similar Cyrillic letters. NFC/NFKC does not automatically detect or remove this kind of spoofing. Systems managing accounts, domains, organization names, and public identifiers should add appropriate script-restriction policies, confusable detection, warning displays, and duplicate checks.

### Do not automatically normalize all passwords

Passwords are authentication credentials, so do not blindly apply NFKC or strip accents just to "clean" the string. Transforming them can cause two different user-entered strings to become the same credential or prevent users from logging in if registration and authentication flows apply different policies.

Normalize passwords only when the protocol standard or product authentication policy explicitly specifies it. If such a rule exists, apply it consistently across registration, password change, and authentication; version the rule so upgrades can be performed without locking users out.

## 9. Normalization Is Not Closed Under Concatenation

An easily overlooked property of Unicode normalization is that two individually normalized strings are not guaranteed to produce a normalized string when concatenated. For example:

```java
String left = Normalizer.normalize("a", Normalizer.Form.NFC);
String right = Normalizer.normalize("\u0302", Normalizer.Form.NFC);

String joined = left + right;

System.out.println(Normalizer.isNormalized(
        joined, Normalizer.Form.NFC)); // false

String normalizedJoined = Normalizer.normalize(
        joined, Normalizer.Form.NFC);
System.out.println(normalizedJoined); // â
```

`left` and `right` are both in NFC, yet when `a` and combining circumflex are joined, they can compose into `â`. Therefore, if an application concatenates independent text fragments, re-normalize the result at the concatenation boundary when the entire output string must be guaranteed to be in NFC.

According to UAX #15, normalization forms are closed under taking substrings, but not closed under general concatenation. Do not check each field or fragment before joining and assume the final result is already normalized.

## 10. How the Runtime's Unicode Version Affects New Code Points

`Normalizer` relies on the Unicode data of the running JDK. Distinguish the Java version from the bundled Unicode version:

| Runtime | Confirmed Unicode version | Notes |
|---|---|---|
| JDK 25 | Unicode 16.0 | May not recognize code points added from Unicode 17 onward |
| JDK 26 | Unicode 17.0 | Release notes confirm `Normalizer` supports Unicode 17.0 UAX #15 |
| JDK 27 | Unicode 17.0 | JDK 27 `Character` API still documents Unicode 17.0 |
| Current Unicode Standard as of 27-11-2026 | Unicode 18.0 | Released by the Unicode Consortium on 16-09-2026; does not imply JDK 27 has updated to this version |

Unicode has a strong normalization stability policy: for characters already assigned in both an older and newer Unicode version, NFC/NFD/NFKC/NFKD results do not change across versions. However, a code point unassigned in the Unicode version supported by the runtime may be assigned a meaning or decomposition in a later Unicode version. Therefore, a string containing characters newer than the runtime might not be normalized according to a newer runtime.

This matters when multiple services use JDKs with different Unicode versions to compute username keys, unique keys, or data signatures. Standardize runtime versions or use a Unicode library with explicitly managed data versions. For protocols requiring stable results across versions, define a specific profile and Unicode version; UAX #15 describes a Normalization Process for Stabilized Strings (NPSS), in which strings containing code points unassigned in the chosen version must be rejected. `java.text.Normalizer` does not provide a dedicated NPSS mode.

## 11. Storing and Comparing Normalized Data

A system can choose one of two approaches:

**Approach A — normalize content before storing:** all input data is converted to NFC and the primary field stores the NFC value. This enables direct queries and avoids multiple canonically equivalent forms in the database. Migration is needed for legacy data along with consistent rules across services.

**Approach B — keep original content, store a separate comparison key:** the display field preserves the user-entered string, while a normalized key column is generated according to the profile. Unique constraints and lookups use the normalized key; the UI can display either the original or the NFC version per product requirements.

Model example:

```java
record PersonName(String displayText, String comparisonKey) {
    static PersonName fromInput(String input) {
        String nfc = Normalizer.normalize(
                input, Normalizer.Form.NFC);
        return new PersonName(input, nfc);
    }
}
```

If the comparison key also applies case folding, NFKC, or diacritic stripping, name the field to reflect the specific policy and version the rule when needed. Do not use a generic column named `cleaned_text` for different transformations.

When changing a normalization policy or upgrading the Unicode version, do not silently regenerate keys for all data without checking for collisions. Two previously distinct identifiers might map to the same key after the new profile changes. Run a dry-run migration, detect collisions, define conflict resolution, and ensure unique constraints are not violated.

## 12. Testing Normalization with JUnit

Tests should verify canonical equivalence, compatibility mapping, idempotence, `isNormalized()` behavior, and string concatenation cases:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.text.Normalizer;
import java.text.Normalizer.Form;

import org.junit.jupiter.api.Test;

class NormalizerTest {
    @Test
    void canonicalFormsProduceEquivalentText() {
        String composed = "\u1EAF";
        String decomposed = "a\u0306\u0301";

        assertFalse(composed.equals(decomposed));
        assertEquals(composed,
                Normalizer.normalize(decomposed, Form.NFC));
        assertEquals(decomposed,
                Normalizer.normalize(composed, Form.NFD));
    }

    @Test
    void compatibilityFormFoldsPresentationDifferences() {
        assertEquals("ABC", Normalizer.normalize(
                "\uFF21\uFF22\uFF23", Form.NFKC));
        assertEquals("ffi", Normalizer.normalize("\uFB03", Form.NFKC));
    }

    @Test
    void normalizationIsIdempotent() {
        String once = Normalizer.normalize(
                "a\u0306\u0301", Form.NFC);
        String twice = Normalizer.normalize(once, Form.NFC);

        assertEquals(once, twice);
        assertTrue(Normalizer.isNormalized(once, Form.NFC));
    }

    @Test
    void concatenationCanRequireRenormalization() {
        String joined = "a" + "\u0302";

        assertFalse(Normalizer.isNormalized(joined, Form.NFC));
        assertEquals("\u00E2", Normalizer.normalize(joined, Form.NFC));
    }
}
```

Tests use code point escapes so readers can identify the exact input data without depending on whether the editor renders combining marks properly. When writing Unicode tests, include precomposed code points, decomposed sequences, multiple combining marks, supplementary characters, and data from the scripts the application actually supports.

## 13. Common Mistakes

| Mistake | Why it is wrong | How to handle |
|---|---|---|
| Using `String.equals()` directly on unnormalized Unicode data | Two canonically equivalent strings can have different code units | Normalize both to the same form before comparing |
| Choosing NFKC for all text | Compatibility normalization can fold ligatures, full-width forms, superscripts, and presentation differences | Use NFC for general text; choose NFKC only under a specific profile |
| Thinking NFD automatically strips accents | NFD only decomposes, retaining combining marks | If accent-insensitive search is needed, build a separate lossy search key scoped by language |
| Using `toLowerCase()` instead of Unicode case folding | Lowercase and full case folding are not equivalent | Define a casing policy; use a Unicode library if full case folding is required |
| Using normalization to prevent homoglyphs | Visually similar Latin/Cyrillic characters can still differ after NFKC | Use identifier profiles and confusable detection per UTS #39 |
| Normalizing fragments then concatenating without rechecking | Normalization forms are not closed under concatenation | Normalize the string after concatenation when the form must be guaranteed |
| Automatically normalizing passwords | Can alter credentials and cause login inconsistencies | Only do so per an explicitly defined authentication standard/policy |
| Assuming every JDK uses the same Unicode data | Unicode version varies by JDK | Check the runtime's Unicode version and standardize profiles across services |

## 14. API Status and Compatibility

| Component | Status |
|---|---|
| `java.text.Normalizer` | Official Java SE API since Java 6 |
| `Normalizer.Form.NFC`, `NFD`, `NFKC`, `NFKD` | Official API; requires no `--enable-preview` |
| `Normalizer.normalize()` and `isNormalized()` | Official API; available in JDK 26/27 |
| JDK 26 Unicode data | Unicode 17.0 |
| JDK 27 Unicode data | Unicode 17.0 per `Character` API |
| Unicode 18.0 | Released by Unicode Consortium; not yet confirmed as JDK 27's Unicode data |

`java.text` belongs to the `java.base` module; no extra modules or dependencies are required to use `Normalizer`. If full case folding, NFKC_Casefold, identifier profiles, or confusable detection are required, the `Normalizer` API does not cover everything; choose a dedicated Unicode library and manage its data version.

## 15. Hands-on Exercise

A system stores Vietnamese user names and needs to search names entered by users across multiple devices. The data may contain precomposed characters or combining sequences. The system also has case-insensitive usernames and must avoid accidentally merging identifiers containing visually similar characters.

**Requirements:**

1. Create two strings representing `ắ`: U+1EAF and `a` + U+0306 + U+0301.
2. Compare the two strings before and after NFC normalization.
3. Try NFD and inspect the code points of the result.
4. Try NFKC with full-width Latin, ligature `ﬃ`, circled digit `①`, and superscript `²`; note the differences that were folded.
5. Build a function to generate an NFC display key and test lookup using a canonically equivalent string.
6. Generate an accent-stripped search key for a sample Vietnamese dataset; demonstrate why the search key must not be used as an official identity or unique key.
7. Explain why `toLowerCase(Locale.ROOT)` is not full Unicode case folding and why NFKC does not detect Latin/Cyrillic confusables.
8. Propose an identifier profile using UAX #31 and a confusable detection mechanism per UTS #39.
9. Check the Unicode version data of JDK 26/27 and describe how to upgrade when a newer Unicode version is supported.

**Expected outcomes:**

- The two `ắ` strings may differ before normalization but become equal after NFC.
- NFD decomposes characters without removing combining marks.
- NFKC folds certain compatibility differences and can lose presentation information.
- The application uses the same normalization form for both stored data and query data.
- The accent-stripped search key is separated from original data and identity keys.
- Learners distinguish normalization, case folding, collation, and confusable detection.
- Do not treat `Normalizer` as a Java 26 preview API; only the runtime's Unicode data is a factor to monitor during upgrades.

## References

- [Normalizer — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html): `normalize`, `isNormalized`, and the four normalization forms.
- [JDK 26 Release Notes — Support for Unicode 17.0](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): Unicode version and `Normalizer` support for Unicode 17.0 UAX #15.
- [Character — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Character.html): confirms JDK 27 uses Unicode 17.0.
- [Unicode Standard Annex #15: Unicode Normalization Forms](https://www.unicode.org/reports/tr15/): definitions of NFC, NFD, NFKC, NFKD, normalization stability, and concatenation.
- [Unicode FAQ — Normalization](https://www.unicode.org/faq/normalization.html): guidance on choosing NFC/NFD for text and NFKC/NFKD for domains requiring compatibility matching.
- [Unicode Character Encoding Stability Policy](https://www.unicode.org/policies/stability_policy.html): normalization stability commitment for assigned characters.
- [Unicode Standard Annex #31: Unicode Identifiers and Syntax](https://www.unicode.org/reports/tr31/): identifier profiles, normalization, case folding, and `toNFKC_Casefold`.
- [Unicode Technical Standard #39: Unicode Security Mechanisms](https://www.unicode.org/reports/tr39/): confusable detection, mixed-script handling, and identifier protection mechanisms.
- [Unicode 18.0.0](https://www.unicode.org/versions/Unicode18.0.0/): Unicode version released on 16-09-2026.
