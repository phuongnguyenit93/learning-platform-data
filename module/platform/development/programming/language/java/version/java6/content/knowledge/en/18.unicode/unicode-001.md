# Normalizing Text with java.text.Normalizer

## 1. Why Does Java Need Unicode Text Normalization?

Two strings that look identical in the UI can contain **different sequences of Unicode code points**. For example, the character `é` can be stored as a single code point `U+00E9`, or as two code points `U+0065` (the letter `e`) and `U+0301` (combining acute accent).

~~~text
"Café"         = U+0043 U+0061 U+0066 U+00E9
"Cafe\u0301"   = U+0043 U+0061 U+0066 U+0065 U+0301

The two strings look similar, but:
    String.equals(...)               -> false
    equals after both are NFC        -> true
~~~

These two forms are **canonically equivalent** according to Unicode; however, `String.equals`, `HashMap`, and exact key comparisons do not automatically perform Unicode normalization.

`java.text.Normalizer` provides a way to transform text into **a well-defined Unicode normalization form**. This API has been available since Java 6 and remains in **current Java SE**. This lesson uses supported APIs and Java **17+** examples, without relying on obsolete tools or external libraries.

### Distinguishing Commonly Confused Tasks

| Task | Is it Unicode normalization? |
| --- | --- |
| Bringing `é` and `e + ◌́` to the same representation | Yes, using NFC or NFD |
| Turning ligature `ﬃ` into `ffi` | Yes, using NFKC/NFKD, **losing compatibility distinction** |
| Converting uppercase to lowercase | No, this is case conversion/folding |
| Stripping accents so searching “cafe” matches “café” | No, it is a secondary transformation that can lose meaning |
| Normalizing misdecoded UTF-8 bytes | No, encoding must be fixed first |
| Defending against Unicode spoofing, SQL injection, path traversal | No, independent security rules are required |

**Rule of thumb:** normalizing makes **Unicode representations** consistent; it does not automatically “sanitize” every data field.

## 2. The Four Normalizer.Form Values

`java.text.Normalizer.Form` has four enum constants according to [Unicode Standard Annex #15](https://www.unicode.org/reports/tr15/):

| Form | Algorithm | Properties |
| --- | --- | --- |
| `NFD` | Canonical Decomposition | Decomposes canonical components, orders combining marks |
| `NFC` | Canonical Decomposition + Composition | Produces canonical composed form when possible |
| `NFKD` | Compatibility Decomposition | Also decomposes compatibility characters |
| `NFKC` | Compatibility Decomposition + Composition | Folds compatibility mappings then composes |

You can use the full names `Normalizer.Form.NFC`, `Normalizer.Form.NFD`, `Normalizer.Form.NFKC`, `Normalizer.Form.NFKD`, or import `Normalizer.Form` and write `Form.NFC`, etc.

### 2.1. Canonical vs. Compatibility Differences

- **Canonical equivalence:** two representations considered by Unicode to have the same textual content. `Café` with `U+00E9` and `Cafe\u0301` with `U+0065 U+0301` belong to this group.
- **Compatibility equivalence:** forms that are similar in one aspect of representation but may differ in layout or symbolic meaning. Examples include the ligature `ﬃ`, circled digit `①`, and full-width `Ａ`.

Examples:

~~~text
NFC("ﬃ")  = "ﬃ"
NFKC("ﬃ") = "ffi"

NFC("①")  = "①"
NFKC("①") = "1"

NFC("Ａ")  = "Ａ"
NFKC("Ａ") = "A"
~~~

NFKC/NFKD are **not universally better versions** of NFC/NFD. They discard compatibility distinctions. That may be appropriate for a search key, but not if the original data needs to preserve glyphs/symbols, trademarks, or scientific notation.

### 2.2. Choosing a Form Based on Requirements

- **General text / text exchange:** NFC is a common choice to preserve canonical equality and compatibility across many systems.
- **Analyzing combining marks:** NFD when working at the base + mark level.
- **Search keys / identifiers with a compatibility policy:** NFKC may be chosen deliberately after accepting collisions.
- **Internal processing requiring compatibility decomposition:** NFKD.
- **Usernames, passwords, digital signatures, or identifier protocols:** must follow the **specific rules of the system/protocol**; do not arbitrarily change forms while already in operation.

Normalization can change the number of code points, but NFC **does not necessarily compose every sequence of marks into a single code point**. Some combinations have no single precomposed form. NFD/NFKD also perform **canonical ordering** for combining marks rather than simply replacing each character using a lookup table.

## 3. Two Standard Methods of Normalizer

~~~java
public static String normalize(CharSequence src, Normalizer.Form form);
public static boolean isNormalized(CharSequence src, Normalizer.Form form);
~~~

These are **API signatures**, not a standalone Java source file.

### 3.1. normalize

~~~java
import java.text.Normalizer;
import java.text.Normalizer.Form;

String canonical = Normalizer.normalize("Cafe\u0301", Form.NFC);
String decomposed = Normalizer.normalize("Caf\u00E9", Form.NFD);
String compatibility = Normalizer.normalize("\uFB03", Form.NFKC);
~~~

This is an **illustrative snippet**. `normalize` accepts a `CharSequence` and returns a `String` converted to the chosen form; it does not mutate the original `String` because `String` is immutable.

### 3.2. isNormalized

~~~java
boolean alreadyNfc = Normalizer.isNormalized("Cafe\u0301", Form.NFC);
~~~

The result for this fixture is `false`. `isNormalized` checks **the exact requested form**; it does not evaluate filename validity, username validity, control characters, or security safety.

In simple code, you can call `normalize` directly without checking `isNormalized` first. Only add the check as an optimization when backed by performance measurements on a real workload.

### 3.3. API Contracts to Remember

- `normalize(null, Form.NFC)`, `isNormalized(null, Form.NFC)`, or passing `null` as the form: **`NullPointerException`**.
- You must normalize **both strings** or ensure data is normalized consistently before `equals`/`hashCode`/indexing.
- All forms are **idempotent**: normalizing again with the same form does not change an already normalized result.
- `Form.NFC` is not equivalent to `Form.NFKC`; switching from one form to the other is **changing the data policy**, not merely changing how code is written.

## 4. Runnable Java 17+ Example: NormalizeDemo.java

This file observes raw equality, NFC/NFD, NFKC compatibility, Vietnamese strings, and the limitations of accent stripping.

~~~java
import java.text.Normalizer;
import java.text.Normalizer.Form;
import java.util.Locale;
import java.util.stream.Collectors;

public final class NormalizeDemo {
    static String nfc(String text) {
        return Normalizer.normalize(text, Form.NFC);
    }

    static String searchKey(String text) {
        return Normalizer.normalize(text, Form.NFKC)
                .toLowerCase(Locale.ROOT);
    }

    static String looseLatinSearch(String text) {
        return Normalizer.normalize(text, Form.NFD)
                .replaceAll("\\p{M}+", "")
                .toLowerCase(Locale.ROOT);
    }

    static String codePoints(String text) {
        return text.codePoints()
                .mapToObj(cp -> String.format("U+%04X", cp))
                .collect(Collectors.joining(" "));
    }

    public static void main(String[] args) {
        String composed = "Caf\u00E9";
        String decomposed = "Cafe\u0301";
        System.out.println("raw-equal=" + composed.equals(decomposed));
        System.out.println("nfc-equal=" + nfc(composed).equals(nfc(decomposed)));
        System.out.println("nfd-equal=" + Normalizer.normalize(composed, Form.NFD)
                .equals(Normalizer.normalize(decomposed, Form.NFD)));
        System.out.println("already-nfc=" + Normalizer.isNormalized(decomposed, Form.NFC));
        System.out.println("nfc-idempotent=" + nfc(nfc(decomposed)).equals(nfc(decomposed)));
        System.out.println("nfd-codepoints=" + codePoints(
                Normalizer.normalize(composed, Form.NFD)));

        String ligature = "\uFB03";
        System.out.println("ligature-nfc-unchanged=" +
                Normalizer.normalize(ligature, Form.NFC).equals(ligature));
        System.out.println("ligature-nfkc=" + Normalizer.normalize(ligature, Form.NFKC));
        System.out.println("circled-nfkc=" + Normalizer.normalize("\u2460", Form.NFKC));
        System.out.println("fullwidth-nfkc=" + Normalizer.normalize("\uFF21", Form.NFKC));
        System.out.println("vietnamese-nfc-equal=" +
                nfc("Vi\u1EC7t").equals(nfc("Vie\u0323\u0302t")));
        System.out.println("search-key-match=" +
                searchKey("\uFF21BC").equals(searchKey("abc")));
        System.out.println("key-collision=" +
                searchKey("o\uFB03ce").equals(searchKey("office")));
        System.out.println("loose-cafe=" + looseLatinSearch("Caf\u00E9"));
        System.out.println("loose-d-stroke=" + looseLatinSearch("\u0111"));
    }
}
~~~

Compile and run from the directory containing the file:

~~~bash
javac -encoding UTF-8 --release 17 NormalizeDemo.java
java NormalizeDemo
~~~

**Exact verified stdout** on OpenJDK 24 with `--release 17`:

~~~text
raw-equal=false
nfc-equal=true
nfd-equal=true
already-nfc=false
nfc-idempotent=true
nfd-codepoints=U+0043 U+0061 U+0066 U+0065 U+0301
ligature-nfc-unchanged=true
ligature-nfkc=ffi
circled-nfkc=1
fullwidth-nfkc=A
vietnamese-nfc-equal=true
search-key-match=true
key-collision=true
loose-cafe=cafe
loose-d-stroke=đ
~~~

### Explaining the Output

**Raw and canonical equality.** `raw-equal=false` because `composed` ends with `U+00E9`, whereas `decomposed` ends with `U+0065 U+0301`. `nfc-equal=true` and `nfd-equal=true` demonstrate that both sides produce the same canonical-normalized result when using **one consistent form**.

**isNormalized.** `already-nfc=false` indicates that the decomposed version is not yet in NFC. It does not mean the text is “invalid Unicode” or invalid Vietnamese.

**Idempotence.** `nfc-idempotent=true` means applying NFC to an NFC result does not change it again. When writing tests for this property, use `String.equals` rather than Java's `==` operator, which checks reference equality.

**Observing code points.** `nfd-codepoints` has `U+0065 U+0301` at the end: the canonical decomposition of `é`. `String.codePoints()` helps debug accurately without relying on terminal glyphs.

**Compatibility mappings.** `ﬃ` is preserved by NFC, but NFKC turns it into `ffi`; `①` becomes `1`, `Ａ` becomes `A`. Evaluate lossiness before applying NFKC to original data.

**Vietnamese.** `vietnamese-nfc-equal=true` because precomposed `ệ` and the sequence `e + dot below + circumflex` are brought to the same form by NFC. This is especially important for input coming from multiple operating systems, keyboards, or files.

**Key collision.** `search-key-match=true` is the expected behavior in the search key example using NFKC + lowercase. `key-collision=true` reminds us that two distinct originals `"oﬃce"` and `"office"` can become the **same key**.

**Incomplete accent stripping.** `loose-cafe=cafe` but `loose-d-stroke=đ`: normalization is not a complete transliteration tool.

## 5. Unit Test for Normalization Policy

Add the file `NormalizerPolicyTest.java`, independent of the demo file:

~~~java
import java.text.Normalizer;
import java.text.Normalizer.Form;
import java.util.Locale;

public final class NormalizerPolicyTest {
    static String canonicalKey(String text) {
        return Normalizer.normalize(text, Form.NFC);
    }

    static String compatibilityKey(String text) {
        return Normalizer.normalize(text, Form.NFKC).toLowerCase(Locale.ROOT);
    }

    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        String composed = "Caf\u00E9", decomposed = "Cafe\u0301";
        check(!composed.equals(decomposed), "fixture should differ");
        check(canonicalKey(composed).equals(canonicalKey(decomposed)),
                "canonical equivalents must share key");
        check(Normalizer.isNormalized(canonicalKey(decomposed), Form.NFC),
                "key must be NFC");
        check(canonicalKey(canonicalKey(decomposed))
                .equals(canonicalKey(decomposed)), "NFC must be idempotent");
        System.out.println("canonical-tests=PASS");

        String ligature = "o\uFB03ce";
        String letters = "office";
        check(!canonicalKey(ligature).equals(canonicalKey(letters)),
                "NFC must not collapse compatibility characters");
        check(compatibilityKey(ligature).equals(compatibilityKey(letters)),
                "NFKC should collapse ligature");
        check(compatibilityKey("\uFF21BC").equals("abc"),
                "NFKC and ROOT lowercase should fold fullwidth A");
        System.out.println("compatibility-tests=PASS");

        check(!Normalizer.normalize("Caf\u00E9", Form.NFC).equals("Cafe"),
                "NFC is not accent removal");
        check(Normalizer.normalize("\u0111", Form.NFD).equals("\u0111"),
                "NFD should not rewrite d with stroke");
        System.out.println("limitations-tests=PASS");
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 --release 17 NormalizerPolicyTest.java
java NormalizerPolicyTest
~~~

**Exact output** (verified on OpenJDK 24):

~~~text
canonical-tests=PASS
compatibility-tests=PASS
limitations-tests=PASS
~~~

The three test groups target three separate contracts: **canonical equality and idempotence**, **policy-based compatibility collapse**, and **what normalization should not do**. A failing assertion throws `AssertionError` rather than pretending to print passing results.

When porting to JUnit, you can replace `check` with `assertTrue`/`assertFalse`/`assertEquals`, while keeping Unicode fixtures written with `\uXXXX` so tests do not depend on fonts or IMEs.

## 6. Using Normalizer with HashMap, Set, and Databases

`String.equals`/`hashCode` are unaware of canonical equivalence. If a `HashMap<String, Integer>` receives the name `Café` in both composed and decomposed forms without normalizing, they can become **two separate keys**.

Example snippet inside an input-handling method (where `nameFromInput` is supplied by the application):

~~~java
java.util.Map<String, Integer> counts = new java.util.HashMap<>();
String key = java.text.Normalizer.normalize(
        nameFromInput, java.text.Normalizer.Form.NFC);
counts.merge(key, 1, Integer::sum);
~~~

This is a **non-standalone snippet**. When two canonically equivalent versions go through NFC, their counts accumulate into the same entry.

### 6.1. Same Policy on Write and Read/Query

A sound pipeline:

~~~text
Input (web/API/import)
    |
    v
Validate input size/null
    |
    v
Normalize per field policy (e.g., NFC)
    |
    v
Validate the actual value to be stored
    |
    +--> displayValue (keep raw if needed for audit)
    +--> canonicalKey
    +--> separate searchKey if broad matching is needed
    |
    v
Database / search index

Queries must also pass through the SAME key normalization policy.
~~~

If you only normalize on write while lookup uses raw input, another representation can still miss the record. If you only normalize queries while legacy data remains unnormalized, lookups can also miss.

### 6.2. Unique Indexes and Compatibility Collisions

Once NFKC is used as a unique key, `"oﬃce"` and `"office"` can collide. In some systems that is desirable; for other data it is a semantics-breaking change.

If migrating from NFC to NFKC: compute the new keys for **all existing data**, check for collisions, define a resolution strategy, reindex, and only then switch the read/write policy. Never silently change the code while ignoring existing data.

Database collations and search analyzers may differ from how Java compares strings; using `Normalizer` does not mean the database automatically uses the same Unicode version or indexing rules. End-to-end testing is required.

### 6.3. Keeping the Original for Display

When an application wants compatibility-insensitive search, it can store **original text for display** alongside a **derived search key**. Do not display the NFKC search key in place of a username if replacing ligatures, full-width characters, or symbols alters meaning.

## 7. Normalizer Is Different from Case Conversion

`Normalizer.normalize` **does not automatically lowercase or case-fold**. The demo uses:

~~~java
static String searchKey(String text) {
    return Normalizer.normalize(text, Normalizer.Form.NFKC)
            .toLowerCase(java.util.Locale.ROOT);
}
~~~

This is an excerpt from `NormalizeDemo`. `Locale.ROOT` is useful for technical keys when you do not want to depend on the machine's default locale.

However, `String.toLowerCase(Locale.ROOT)` **is not full Unicode case folding** for every case. Turkish has distinct rules for the letter `I`; some languages have context-dependent case variants. If the goal is linguistic comparison, consider **locale-aware collation** or an appropriate Unicode/casefold library.

**Do not treat “NFKC + lowercase” as a security sanitizer or a complete equivalent to Unicode `NFKC_Casefold`.** It is simply an example search policy.

## 8. NFD + Regex Accent Stripping Is a *Different* Transformation

The method in the demo:

~~~java
static String looseLatinSearch(String text) {
    return Normalizer.normalize(text, Form.NFD)
            .replaceAll("\\p{M}+", "")
            .toLowerCase(Locale.ROOT);
}
~~~

It has two steps:

1. `NFD` is **Unicode normalization**, decomposing canonical components.
2. `replaceAll("\\p{M}+", "")` actively **deletes all Unicode marks**. That is a **lossy transformation**, not part of `Normalizer` itself.

For `Café`, the result is `cafe`, which can help loose search on some Latin fields. However, Vietnamese tone marks and combining marks in many languages carry meaning, so **you should not modify display text or original data** this way.

The letter `đ` does not canonically decompose into `d` + mark, so `NFD("đ")` remains `đ`. If business logic genuinely wants `đ→d`, it needs a **separate transliteration rule** and separate tests. `NFKD` also does not automatically convert all scripts to ASCII.

For multilingual search, consider a search analyzer or locale-configured `java.text.Collator`. `Collator` manages linguistic comparison/sorting, which is **different** from `Normalizer`.

## 9. A Unicode Code Point Is Not a UTF-16 char or a Grapheme

In Java:

| Measurement | Meaning |
| --- | --- |
| `s.length()` | Number of UTF-16 **code units** |
| `s.codePointCount(0, s.length())` | Number of Unicode **code points** |
| `s.codePoints()` | Iterates Unicode code points |
| Grapheme segmentation (Unicode UAX #29) | **User-perceived characters** |

After normalization, the number of code points or code units can change even though the glyph looks the same. An emoji or a letter with combining marks can be **multiple code points yet one grapheme cluster**. Therefore, `String.length()` is not the number of visible characters.

### 9.1. Do Not Blindly Normalize Independent Chunks

If a string is split:

~~~text
Chunk A = "e"
Chunk B = "\u0301"

NFC(A) + NFC(B) can DIFFER from NFC(A + B).
~~~

A combining mark at the beginning of chunk B may need to compose with a base letter at the end of chunk A. If streaming is required, use an algorithm that respects **Unicode normalization boundaries**; otherwise, normalize after assembling the complete string. When slicing UTF-16, also avoid splitting inside a surrogate pair; when truncating for display, consider grapheme boundaries.

### 9.2. Normalization Does Not Fix Encoding Errors

`java.text.Normalizer` operates on **already-decoded Unicode strings**. If UTF-8 data was read using the wrong charset and turned into mojibake, calling NFC cannot recover the original bytes. Fix the decoder/encoding at the ingestion stage before normalizing.

## 10. Security: Normalization Is Not an Anti-Spoofing Mechanism

Normalization is helpful for reducing inconsistent canonical representations, but it has limits:

- **Unicode confusables/homoglyphs:** Latin and Cyrillic letters can look alike without being canonically or compatibility equivalent. NFKC is not a filter against all spoofing.
- **Invisible/bidirectional/control characters:** normalization does not automatically strip all format characters that can affect UI rendering or naming policies.
- **Path/URL/SQL/HTML:** standard input validation, parameterized SQL, output escaping, path restrictions, and authorization are still required.
- **NFKC collisions:** previously distinct values can collapse into the same key; that is a business and security decision to evaluate.
- **Passwords and digital signatures:** do not silently apply NFC/NFKC to input before hashing/signing unless explicitly specified by the deployed protocol or version.
- **Check one string, use another:** if you validate one variant while authorization or file lookup uses a differently normalized variant, a mismatch can occur. The pipeline must validate **the final value actually used**.

When protecting usernames or identifiers against Unicode spoofing, consult [Unicode Technical Standard #39](https://www.unicode.org/reports/tr39/) and an appropriate security profile; do not just call `Normalizer.normalize(..., NFKC)` and assume it is enough.

## 11. Versioning and Stability

Unicode defines important **normalization stability guarantees** for assigned code points. However, a system spanning multiple JVMs or multiple Unicode data versions needs to evaluate code points that were unassigned in older versions.

Additionally, **case conversion, collation, segmentation, and confusables** are not the same problem as normalization. If an application switches from NFC to NFKC, adds lowercasing, or strips accents, that is a **data policy change** requiring migration and tests for new collisions.

In production projects:

1. Pin an appropriate JDK/toolchain and test critical Unicode fixtures.
2. Define the normalization form per field; do not force one normalization style on all data.
3. Apply the same policy across storage, lookup, and indexing.
4. Check for null, input limits, and length limits on the stored form.
5. Keep the original value when exact audit or display is required.
6. Test heavily accented Vietnamese, compatibility characters, multilingual case conversion, and multi-script inputs.
7. When changing policy, check for collisions then reindex/migrate.
8. Measure real performance before adding caches or `isNormalized` checks on hot paths.

## 12. Common Pitfalls Table

| Symptom | Why? | How to Handle |
| --- | --- | --- |
| Two visually identical texts return `false` for `equals` | Different canonical representations | Normalize both to the same NFC/NFD form |
| NFC keeps Vietnamese accents | NFC is not accent removal | Use a separate search policy if genuinely needed |
| `đ` does not become `d` after NFD | No corresponding canonical decomposition | Domain-specific transliteration |
| Ligature turned into three letters | NFKC/NFKD compatibility folding | Use NFC to preserve the distinction |
| Duplicate usernames after migration | NFKC key caused a collision | Audit/migrate/resolve duplicates |
| `isNormalized` returns true yet odd characters remain | Checks form, not validity | Separate validation/sanitization |
| `NullPointerException` | `src` or `form` is null | Validate null according to contract |
| Case-insensitive key fails for a language | Inappropriate locale/case mapping | Locale-aware handling |
| Database matches differ from JVM | Different collation/normalization policy | End-to-end testing |
| Normalizing chunk by chunk yields different results | Split across combining sequence | Normalize full string / boundary-safe streaming |
| `String.length` misleads | UTF-16 differs from code points/graphemes | Use the right metric |
| Lookalike characters still create two keys | Confusables are not normalization | Use Unicode security checks |
| Garbled encoding text is not fixed | Bytes decoded wrongly | Fix charset on input |

## 13. Review Questions

**1.** Why can `"Café".equals("Cafe\u0301")` return `false`? — Because the two strings contain different code points. They need the same form before comparing for canonical equality.

**2.** How does NFC differ from NFKC? — NFC preserves compatibility distinctions; NFKC can convert `ﬃ→ffi`, `①→1`, `Ａ→A` and discard some visual/form distinctions.

**3.** Does `isNormalized(..., NFC) == true` guarantee a username is safe? — No. It does not check confusables, forbidden characters, authorization, or business rules.

**4.** Does NFD automatically strip accents? — No. `NFD` decomposes canonical components; deleting marks with regex is an additional, typically lossy transformation.

**5.** Why does `đ` not become `d` after NFD? — There is no canonical decomposition `đ → d + combining mark`. Transliteration requires separate rules.

**6.** How do you keep database lookups consistent? — Compute the same normalization key for stored data and search input; also verify database collation and indexes.

**7.** Does NFKC + ROOT lowercase completely prevent Unicode spoofing? — No; full case folding, confusables, and identifier security are separate problems.

**8.** Does normalizing chunk A and chunk B then concatenating always equal normalizing the concatenated string? — No. A combining mark can span the boundary between two chunks.

### Practice Exercises

1. Add `"A\u030A"` and `"\u00C5"`, print code points before/after NFC/NFD, and assert equality.
2. Compare `"①"` with `"1"` under NFC and NFKC; explain why the results differ.
3. Create a `HashMap<String, Integer>` using NFC keys, insert both `"Café"` and `"Cafe\u0301"`; assert there is one key and the total count is 2.
4. Normalize two representations of `"Việt"` and verify idempotence.
5. Design `displayName`, `canonicalName`, and `searchKey` for a system, describing collisions when changing policy.
6. Write a test verifying `Normalizer.normalize(null, Form.NFC)` throws `NullPointerException` instead of silently turning into `""`.

## 14. Current Official References

- [Java SE 26 — java.text.Normalizer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html): `normalize`, `isNormalized`, canonical and compatibility equivalence.
- [Java SE 26 — Normalizer.Form](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.Form.html): NFC, NFD, NFKC, NFKD.
- [Java SE 17 — Normalizer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/Normalizer.html): API for the `--release 17` example.
- [Unicode Standard Annex #15](https://www.unicode.org/reports/tr15/): algorithms and normalization forms.
- [Unicode FAQ — Normalization](https://www.unicode.org/faq/normalization.html): form choice, stability, and compatibility.
- [Java SE 26 — String](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html): `equals` and `codePoints`.
- [Java SE 26 — Pattern](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/regex/Pattern.html): Unicode marks `\p{M}`.
- [Java SE 26 — Collator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Collator.html): locale-aware comparison.
- [Unicode Technical Standard #39](https://www.unicode.org/reports/tr39/): Unicode security and confusables.

**Key takeaway:** `Normalizer` is a tool for standardizing **Unicode representation**. Use NFC when you want canonical equality while preserving compatibility distinctions; use NFKC deliberately when compatibility folding is acceptable. Accent stripping, case folding, locale matching, and security must be designed separately rather than equated with normalization.
