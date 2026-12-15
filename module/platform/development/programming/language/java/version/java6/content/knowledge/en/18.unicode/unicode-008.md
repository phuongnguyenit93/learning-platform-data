# Testing Multiple Representations of the Same Content in Unicode with Java

## 1. The Problem: Looking Alike Does Not Necessarily Mean the Same String

In Java applications, Unicode data coming from browsers, keyboards, APIs, databases, or files can **display identically** while containing **different sequences of code points**. For example, the letter **é** in “café” can be represented by:

- `U+00E9` — LATIN SMALL LETTER E WITH ACUTE (a single precomposed code point).
- `U+0065 U+0301` — lowercase `e` followed by COMBINING ACUTE ACCENT (two code points).

The two strings are defined by Unicode as having **canonical equivalence**, yet Java's `String.equals` compares `char` sequences and therefore returns `false` if one side holds the precomposed form and the other holds the decomposed form.

The same occurs with Vietnamese words like **“Việt”**, combining marks stored in different orders, Hangul syllables, accented letters typed with different input methods, or data imported/exported across multiple systems. Tests that only compare text *as seen on screen* will miss these bugs.

The goal of **“Testing Multiple Representations of the Same Content”** in the **Unicode** section is to establish an **explicit equivalence contract** and test it across **bytes – UTF-16 code units – Unicode code points – grapheme clusters – normalization – linguistic comparison**.

After this lesson, you will be able to:

1. Build test fixtures where two `String`s look nearly identical yet differ in raw `equals` and UTF-8 bytes.
2. Use `java.text.Normalizer` for NFC/NFD/NFKC/NFKD, distinguishing **canonical** from **compatibility**.
3. Verify normalization consistency across input, persistence, HashMap, search, and serialization.
4. Distinguish `String.length()`, `codePointCount(...)`, and **grapheme clusters** using regex `\\X`.
5. Prove what **should not automatically be considered equal**: uppercase/lowercase, visually similar characters in other scripts, invisible characters, or business-significant distinctions.
6. Write a Java 17+ program with **21 executable assertions**, along with a checklist of positive/negative tests for CI.

**Special Note:** All APIs presented here remain applicable in modern Java. Examples target Java 17 and newer, compiled with `javac --release 17` and executed successfully on OpenJDK 24; theoretical concepts align with Java SE 26 Javadoc and current Unicode Standard Annex #15.

## 2. First Define What “Same Content” Means

“Same” has multiple levels. You cannot use a single `equalsIgnoreCase` call or one normalization rule for everything.

| Relation | Example | Should they be treated as the same string? | Verification Mechanism |
| --- | --- | --- | --- |
| **Exact by code units** | Two strings with identical UTF-16 `char` sequences | Yes per `String.equals` | `a.equals(b)` |
| **Canonical equivalence** | `é` (`U+00E9`) and `e + ◌́` | Usually **yes** when business treats them as the same text | Normalize **both** to NFC or NFD then raw-compare |
| **Compatibility equivalence** | `ﬃ` and `ffi`; `Ａ` and `A` | **Domain-dependent**; may lose meaningful distinctions | NFKC/NFKD per policy |
| **Case-insensitive** | `A` and `a`; `İ` and `i` | Depends on locale, identifier/search policy | Explicitly specified case handling |
| **Linguistic comparison** | `cafe` and `café` | Depends on locale, collation strength | `Collator` or suitable search mechanism |
| **Visually similar** | Latin `a` and Cyrillic `а` | **Not by default**: different code point/script | Dedicated Unicode confusable analysis |
| **Sequences forming one display cluster** | `e + ◌́`, emoji ZWJ family | Can be **one grapheme**, not necessarily one code point | Unicode segmentation rules / `Pattern "\\X"` |
| **Same business meaning** | `"1"` and `"①"`, certain different whitespaces | Defined by **product schema** | Designed and tested transformation chain |

There are at least three distinct questions:

- **Storage equality:** Is it the exact same sequence of code units/bytes? Used for digital signatures, hashes, verbatim change checks, and certain exact keys.
- **Text equivalence:** Do they belong to the same Unicode canonical equivalence class? NFC/NFD help select a unified representation.
- **User-facing match:** Do users consider them the same word, name, or search result? Requires locale, intent, business rules, and possibly a search engine.

**Never conclude** “visually identical content is safe to merge into one identifier”. Cross-script characters enable spoofing, and NFKC can erase formatting distinctions that must be retained.

## 3. Three Length Layers: UTF-16, Code Point, and Grapheme

Java `String` is modeled as a sequence of **UTF-16 code units** (each `char` is 16 bits). Internal memory representation may be optimized by the JVM, yet the `String.length()` contract still counts `char` units.

### 3.1. UTF-16 Code Units and Unicode Code Points

Example:

```java
String smile = "\uD83D\uDE42";  // 🙂 U+1F642, surrogate pair
System.out.println(smile.length());                            // 2
System.out.println(smile.codePointCount(0, smile.length()));  // 1
```

This is an **illustrative snippet runnable inside `main`**, not a complete Java file. `length() == 2` because the supplementary character uses **two UTF-16 code units**; `codePointCount(...) == 1` because it is **one Unicode code point**.

Conversely, for `e` followed by a combining mark:

```java
String decomposedE = "e\u0301";

System.out.println(decomposedE.length());             // 2
System.out.println(decomposedE.codePointCount(
        0, decomposedE.length()));                     // 2
```

This string has **two code points**, even though many renderers display them as **one character on screen**.

### 3.2. Grapheme Cluster Is Another Layer

An **extended grapheme cluster** models a display/user-perceived character unit according to Unicode segmentation rules (UAX #29). It is not identical to a code point.

Java regex supports `\\X` to match **one Unicode extended grapheme cluster**:

```java
import java.util.regex.Pattern;

String text = "e\u0301";
long graphemes = Pattern.compile("\\X")
        .matcher(text)
        .results()
        .count();

System.out.println(graphemes); // 1
```

These are **illustrative lines**; imports belong at the top of a file when placed in a class. The regex source `"\\X"` uses **two backslashes** in a Java string literal to produce the actual `\X` pattern.

A family emoji joined by `U+200D ZERO WIDTH JOINER` can contain **many code points** yet form **one grapheme cluster** under current rules. The program in section 8 checks an example with seven code points and one grapheme cluster.

### 3.3. Why Test All Three?

If an application enforces **“maximum 20 characters”**, it must define explicitly whether that means:

- 20 UTF-16 code units (simple via `String.length`, yet can split surrogate pairs).
- 20 Unicode code points (avoids splitting surrogate pairs when handled properly, yet can separate combining marks from base letters).
- 20 Unicode grapheme clusters (closer to what users see, though segmentation rules can evolve across Unicode versions).

A chat app entering names or an editor may care about grapheme clusters; a protocol specifying UTF-8 byte length must measure **bytes**, using none of the counts above. **Never slice Unicode text using `substring(0, n)` directly by `char` without checking boundaries.**

## 4. Canonical Equivalence: NFC and NFD

Unicode allows a text content to have multiple code point representations belonging to the same **canonical** equivalence class.

### 4.1. NFC: Canonical Decomposition Followed by Composition

`Normalizer.Form.NFC` normalizes text to composed form when appropriate.

```java
import java.text.Normalizer;

String composed = "caf\u00E9";
String decomposed = "cafe\u0301";

System.out.println(composed.equals(decomposed));  // false

String left = Normalizer.normalize(composed, Normalizer.Form.NFC);
String right = Normalizer.normalize(decomposed, Normalizer.Form.NFC);

System.out.println(left.equals(right));            // true
```

NFC **is not defined as** “always the fewest code points”. Some sequences have no corresponding precomposed code point or are subject to composition exclusions; the normalization standard defines exact rules for decomposition, canonical ordering, and composition. Use `Normalizer`; **never write your own accent-replacement table**.

### 4.2. NFD: Canonical Decomposition

`Normalizer.Form.NFD` converts components with canonical decompositions into decomposed sequences and orders combining marks by canonical combining class.

```java
String a = Normalizer.normalize("caf\u00E9",
        Normalizer.Form.NFD);
String b = Normalizer.normalize("cafe\u0301",
        Normalizer.Form.NFD);

System.out.println(a.equals(b)); // true
```

If business logic requires storing decomposed forms, choose NFD consistently. However, in many general text applications, **NFC is the common practical choice** because the Unicode Standard recommends it for general text interchange and processing; the final choice must follow the protocol/schema.

### 4.3. Normalize Both Sides, Using the Same Form

Define a method checking canonical equivalence:

```java
static boolean canonicallyEquivalent(String a, String b) {
    return Normalizer.normalize(a, Normalizer.Form.NFC)
            .equals(Normalizer.normalize(b, Normalizer.Form.NFC));
}
```

This is an illustrative method inside a class importing `Normalizer`. **Do not normalize only the left side** and compare against raw right, unless the system guarantees the right side is already in the same form.

`Normalizer.isNormalized(text, Form.NFC)` checks whether data is **already** in NFC:

```java
boolean validNfc =
        Normalizer.isNormalized(text, Normalizer.Form.NFC);
```

Do not confuse `isNormalized` with comparing two strings. It checks whether **one** string conforms to the selected form.

### 4.4. Idempotence Is Important for Testing

Proper normalization satisfies:

```text
NFC(NFC(s)) = NFC(s)
NFD(NFD(s)) = NFD(s)
NFKC(NFKC(s)) = NFKC(s)
NFKD(NFKD(s)) = NFKD(s)
```

These are **automatically testable invariants**. If a normalization pipeline runs twice and data changes the second time, you may have mixed in non-idempotent transforms or mishandled boundaries.

For two *truly* canonically equivalent strings, both `NFC(a).equals(NFC(b))` and `NFD(a).equals(NFD(b))` must hold.

## 5. Vietnamese Examples and Combining Mark Ordering

Vietnamese has many letters carrying both vowel-shaping diacritics and tone marks. A letter can take a precomposed form or a combination of a base letter and combining marks.

### 5.1. “Việt” with Two Representations

In Java:

```java
String precomposed = "Vi\u1EC7t";
String decomposed = "Vie\u0323\u0302t";

System.out.println(precomposed.equals(decomposed)); // false
System.out.println(Normalizer.normalize(
        precomposed, Normalizer.Form.NFC).equals(
        Normalizer.normalize(
                decomposed, Normalizer.Form.NFC)));  // true
```

Meaning:

- `U+1EC7` is **LATIN SMALL LETTER E WITH CIRCUMFLEX AND DOT BELOW** (ệ).
- `U+0065 U+0323 U+0302` is `e + COMBINING DOT BELOW + COMBINING CIRCUMFLEX ACCENT`.
- Both are representations of the word “Việt” in the same canonical equivalence class.

**Why include Vietnamese in testing?** Because input methods, keyboards across OSes, font/text editors, copy-paste, and imported data can produce different combining mark sequences. Testing only unaccented Latin characters will miss real bugs experienced by Vietnamese users.

### 5.2. Combining Mark Ordering Also Has Rules

Two strings:

```java
String marks1 = "a\u0301\u0323";
String marks2 = "a\u0323\u0301";

boolean rawEqual = marks1.equals(marks2);
boolean nfcEqual = Normalizer.normalize(
        marks1, Normalizer.Form.NFC).equals(
        Normalizer.normalize(marks2, Normalizer.Form.NFC));
```

Here raw equality is **false**, whereas NFC equality is **true** due to canonical ordering. Acute accent `U+0301` and dot below `U+0323` have **different canonical combining classes**, so the standard defines their ordering rule.

Do not manually “sort combining marks by code point”, because canonical ordering relies on Unicode properties, not arbitrary numeric order. Marks sharing the same combining class cannot be arbitrarily reordered and still remain canonically equivalent.

### 5.3. Essential Vietnamese Tests

| Fixture | Data | Assertion to Verify |
| --- | --- | --- |
| Precomposed vs. decomposed character | `Vi\u1EC7t` / `Vie\u0323\u0302t` | Raw differs, NFC matches |
| Valid mark orders | `a\u0301\u0323` / `a\u0323\u0301` | NFC matches |
| Missing accents | `Viet` / `Việt` | NFC **does not** make them equal |
| Different tone marks | `má` / `mà` | NFC **does not** merge them into one word |
| Uppercase/lowercase | `Á` / `á` | NFC **does not** case-fold automatically |
| Standalone combining mark | `\u0301` | Do not treat as an intact letter just because it renders with a mark |
| Code unit split | Split between `e` and `\u0301` | Can break display rendering |

Unicode normalization **is not a Vietnamese accent-stripping tool**. Accent-insensitive search, transliteration, or typing-method conversion are separate requirements that must be designed independently.

## 6. Compatibility Equivalence: NFKC and NFKD Can Lose Distinctions

The two forms with `K`:

- `Normalizer.Form.NFKC`: compatibility decomposition followed by canonical composition.
- `Normalizer.Form.NFKD`: compatibility decomposition.

They apply **more mappings than NFC/NFD**, not just folding canonical combining accent forms.

| Example Pair | Raw/NFC | After NFKC | Consequence |
| --- | --- | --- | --- |
| Ligature `ﬃ` (`U+FB03`) and `ffi` | Different | Equal | Ligature typographic distinction is lost |
| Fullwidth `Ａ` (`U+FF21`) and ASCII `A` | Different | Equal | Presentation width distinction lost |
| Circled digit `①` (`U+2460`) and `1` | Different | Equal | Circled numbering style lost |
| `é` and `e + ◌́` | Raw differs, NFC matches | Equal | Preserves canonical equivalence |
| Latin `a` and Cyrillic `а` | Different | **Still different** | Not all lookalike characters are NFKC-equivalent |

Code example:

```java
String ligature = "\uFB03"; // ﬃ
String letters = "ffi";

boolean nfcEqual = Normalizer.normalize(
        ligature, Normalizer.Form.NFC).equals(
        Normalizer.normalize(letters, Normalizer.Form.NFC));

boolean nfkcEqual = Normalizer.normalize(
        ligature, Normalizer.Form.NFKC).equals(
        Normalizer.normalize(letters, Normalizer.Form.NFKC));

// nfcEqual == false
// nfkcEqual == true
```

**Never unconditionally replace NFC with NFKC.** Compatibility normalization intentionally removes distinctions that may carry meaning in text, scientific notation, legal documents, art, product codes, or serials. Compatibility equivalence is a **broader relation**, not a “safe cleanup for every string”.

### Choosing a Form by Goal

- **General text storage/interchange:** NFC is a good choice when unifying canonical equivalents while preserving compatibility distinctions.
- **Internal processing requiring decomposition:** NFD can fit when the algorithm processes combining marks and the form is explicitly specified.
- **Specialized identifier/search normalization:** NFKC can be useful if **domain policy** intentionally treats fullwidth, ligatures, or circled digits as identical. Must test collisions and user impact.
- **Not a replacement for Unicode identifier controls:** NFKC alone does not detect homoglyphs, mixed scripts, or spoofing tactics.

**A proper test suite must include both pairs that should fold and pairs that must not fold**. With positive tests only, an overly lossy transform could “pass” while causing business bugs.

## 7. UTF-8 Bytes Differ Even When Screens Look Nearly Identical

UTF-8 is an encoding of **Unicode code points into bytes**, whereas Java `String` logically represents UTF-16 code units. Canonically equivalent strings do not necessarily share the same UTF-8 bytes before normalization.

For “café”:

```text
Composed:    c  a  f  é
Code points: U+0063 U+0061 U+0066 U+00E9
UTF-8 hex:   63 61 66 C3 A9

Decomposed:  c  a  f  e  ◌́
Code points: U+0063 U+0061 U+0066 U+0065 U+0301
UTF-8 hex:   63 61 66 65 CC 81
```

Measured with Java 17+:

```java
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

byte[] raw = "caf\u00E9".getBytes(StandardCharsets.UTF_8);
System.out.println(HexFormat.of().formatHex(raw));
// 636166c3a9
```

**Implications for testing:**

- `String.equals` and `Arrays.equals(bytesA, bytesB)` check exactness at different layers.
- `Normalizer.normalize(..., NFC)` changes code points when needed; **only afterward** does encoding with the same charset yield identical UTF-8 bytes for canonically equivalent strings.
- A UTF-8 round-trip `new String(s.getBytes(UTF_8), UTF_8)` usually returns the same `String` when text consists of valid Unicode scalar values. For malformed input bytes or unpaired UTF-16 surrogates, define an error policy rather than viewing round-tripping as magical “unicode repair”.
- Never use the platform default charset in byte-level tests; pass `StandardCharsets.UTF_8` explicitly.

### When Byte-Level Equality Is Mandatory

Some workflows require exact bytes:

- Digital signatures / HMAC / hashing or caches keyed by bytes.
- Wire protocols specifying a canonical serialized payload.
- File checksum verification, binary diffs.
- Cross-platform synchronization requiring byte-for-byte equality.

If the system **wants** two canonically equivalent representations treated identically, define **when normalization occurs before encoding and hashing**. If the protocol mandates preserving raw input data, never alter bytes after signing. Business goals dictate which layer defines “equal”.

## 8. Complete Java 17+ Example: 21 Unicode Checks

The program below uses strictly **Java SE APIs** with no external dependencies. Cases cover canonical normalization, Vietnamese Unicode, combining marks, compatibility mappings, homoglyphs, UTF-16/code points/graphemes, hash keys, locale, and strict UTF-8 decoding.

### 8.1. Save as `UnicodeEquivalenceDemo.java`

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.text.Normalizer.Form;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.Locale;
import java.util.Map;
import java.util.HashMap;
import java.util.regex.Pattern;

public final class UnicodeEquivalenceDemo {
    private static int passed;

    private static void check(String name, boolean condition) {
        if (!condition) {
            throw new AssertionError("FAIL: " + name);
        }
        System.out.println("PASS " + name);
        passed++;
    }

    private static String nfc(String s) {
        return Normalizer.normalize(s, Form.NFC);
    }

    private static String nfkc(String s) {
        return Normalizer.normalize(s, Form.NFKC);
    }

    private static long graphemes(String s) {
        return Pattern.compile("\\X")
                .matcher(s).results().count();
    }

    public static void main(String[] args) throws Exception {
        String precomposed = "caf\u00E9";
        String decomposed = "cafe\u0301";

        check("raw-different",
                !precomposed.equals(decomposed));
        check("nfc-equal",
                nfc(precomposed).equals(nfc(decomposed)));
        check("nfd-equal",
                Normalizer.normalize(precomposed, Form.NFD).equals(
                        Normalizer.normalize(decomposed, Form.NFD)));
        check("nfc-idempotent",
                nfc(nfc(decomposed)).equals(nfc(decomposed)));
        check("is-nfc",
                Normalizer.isNormalized(
                        nfc(decomposed), Form.NFC));

        check("utf8-different", !Arrays.equals(
                precomposed.getBytes(StandardCharsets.UTF_8),
                decomposed.getBytes(StandardCharsets.UTF_8)));
        System.out.println("utf8-pre="
                + HexFormat.of().formatHex(
                        precomposed.getBytes(StandardCharsets.UTF_8)));
        System.out.println("utf8-decomp="
                + HexFormat.of().formatHex(
                        decomposed.getBytes(StandardCharsets.UTF_8)));
        check("utf8-after-nfc", Arrays.equals(
                nfc(precomposed).getBytes(StandardCharsets.UTF_8),
                nfc(decomposed).getBytes(StandardCharsets.UTF_8)));

        String vietnamese1 = "Vi\u1EC7t";
        String vietnamese2 = "Vie\u0323\u0302t";
        check("vietnamese", !vietnamese1.equals(vietnamese2)
                && nfc(vietnamese1).equals(nfc(vietnamese2)));

        String ordered1 = "a\u0301\u0323";
        String ordered2 = "a\u0323\u0301";
        check("combining-order",
                nfc(ordered1).equals(nfc(ordered2)));

        check("compat-ligature",
                !nfc("\uFB03").equals(nfc("ffi"))
                && nfkc("\uFB03").equals(nfkc("ffi")));
        check("compat-fullwidth",
                !nfc("\uFF21").equals(nfc("A"))
                && nfkc("\uFF21").equals(nfkc("A")));
        check("compat-circled",
                nfkc("\u2460").equals(nfkc("1")));

        check("lookalike-distinct",
                !nfkc("a").equals(nfkc("\u0430")));
        check("not-case-folding",
                !nfc("A").equals(nfc("a")));

        check("utf16-vs-codepoints",
                "\uD83D\uDE42".length() == 2
                && "\uD83D\uDE42".codePointCount(0, 2) == 1);

        check("grapheme-vs-codepoints",
                decomposed.substring(3).codePointCount(
                        0, decomposed.substring(3).length()) == 2
                && graphemes(decomposed.substring(3)) == 1);

        String family =
                "\uD83D\uDC68\u200D\uD83D\uDC69\u200D"
                + "\uD83D\uDC67\u200D\uD83D\uDC66";
        check("grapheme-family",
                family.codePointCount(0, family.length()) == 7
                && graphemes(family) == 1);

        Map<String, Integer> cache = new HashMap<>();
        cache.put(nfc(precomposed), 42);
        check("canonical-map-lookup",
                Integer.valueOf(42).equals(
                        cache.get(nfc(decomposed)))
                && cache.get(decomposed) == null);

        check("utf8-roundtrip",
                decomposed.equals(new String(
                        decomposed.getBytes(StandardCharsets.UTF_8),
                        StandardCharsets.UTF_8)));

        check("locale-is-not-normalization",
                !"\u0130".toLowerCase(Locale.ROOT).equals(
                        "\u0130".toLowerCase(
                                Locale.forLanguageTag("tr"))));

        boolean rejected = false;
        try {
            StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(
                            new byte[] {(byte) 0xC3, 0x28}));
        } catch (CharacterCodingException expected) {
            rejected = true;
        }
        check("invalid-utf8-rejected", rejected);

        System.out.println("passed=" + passed);
    }
}
```

**Design choices in the example:**

- `"\u00E9"` and `"e\u0301"` are written using Unicode escapes so **readers of the source can see each representation**. Do not rely on text editors not silently normalizing literal characters.
- `HexFormat` is supported from Java 17, matching `--release 17`.
- `Normalizer` supports all four forms; the `nfc`/`nfkc` helpers are used consistently.
- `Pattern.compile("\\X")` checks an **extended grapheme cluster**, avoiding confusion with `String.length`.
- `HashMap` demonstrates normalizing **on both put and get**, because `String.equals/hashCode` themselves do not understand canonical equivalence.
- `Locale.ROOT` and `Locale.forLanguageTag("tr")` show that case mapping is independent of normalization.
- `CharsetDecoder` configured with `REPORT` checks malformed UTF-8. Do not silently replace invalid bytes with replacement characters when the protocol demands valid data.

### 8.2. Compile and Run Commands

Open a terminal in the directory containing `UnicodeEquivalenceDemo.java`:

```bash
javac --release 17 UnicodeEquivalenceDemo.java
java UnicodeEquivalenceDemo
```

Identical commands work in PowerShell when `javac` and `java` from JDK 17+ are on `PATH`. Both filename and class must be named `UnicodeEquivalenceDemo`.

### 8.3. Verified Exact Stdout

```text
PASS raw-different
PASS nfc-equal
PASS nfd-equal
PASS nfc-idempotent
PASS is-nfc
PASS utf8-different
utf8-pre=636166c3a9
utf8-decomp=63616665cc81
PASS utf8-after-nfc
PASS vietnamese
PASS combining-order
PASS compat-ligature
PASS compat-fullwidth
PASS compat-circled
PASS lookalike-distinct
PASS not-case-folding
PASS utf16-vs-codepoints
PASS grapheme-vs-codepoints
PASS grapheme-family
PASS canonical-map-lookup
PASS utf8-roundtrip
PASS locale-is-not-normalization
PASS invalid-utf8-rejected
passed=21
```

This test suite was **compiled successfully with `javac --release 17`** and run on OpenJDK 24; all **21 assertions PASS**. If any assertion fails, the program throws `AssertionError("FAIL: ...")`, skips printing `passed=21`, and exits with failure.

### 8.4. Assertion Group Breakdown

| Group | Assertion Name | What Is Verified |
| --- | --- | --- |
| Canonical | `raw-different` / `nfc-equal` / `nfd-equal` | Two representations have different raw bytes/code units yet share a canonical class |
| Stability | `nfc-idempotent` / `is-nfc` | Second normalization does not alter result; form can be verified |
| Encoding | `utf8-different` / `utf8-after-nfc` | UTF-8 bytes differ before NFC and match after NFC |
| Vietnamese | `vietnamese` | Precomposed and decomposed forms of `ệ` unify under NFC |
| Combining marks | `combining-order` | Canonical ordering yields the same result |
| Compatibility | `compat-ligature` / `compat-fullwidth` / `compat-circled` | NFKC intentionally folds certain pairs NFC keeps distinct |
| Negative | `lookalike-distinct` / `not-case-folding` | NFKC does not fold cross-script homoglyphs; NFC does not lowercase |
| Character units | `utf16-vs-codepoints` / `grapheme-vs-codepoints` / `grapheme-family` | Code unit, code point, and grapheme counts differ |
| Storage keys | `canonical-map-lookup` | HashMap finds data after both put and get keys are NFC |
| Round-trip | `utf8-roundtrip` | Valid string survives UTF-8 encode/decode unchanged |
| Locale | `locale-is-not-normalization` | Case conversion depends on locale |
| Input validation | `invalid-utf8-rejected` | Strict decoder detects invalid UTF-8 bytes |

Note that `"passed=21"` is the **number of checks**, not the number of characters or input test cases. Visual examples in tables can generate multiple assertions per group.

## 9. Testing Canonical Text with HashMap, Set, and Stored Data

### 9.1. HashMap Does Not Normalize Strings Automatically

`String.equals` compares by `char` sequence, and `String.hashCode` matches that equality definition; neither automatically converts NFC/NFD. Thus:

```java
Map<String, String> names = new HashMap<>();

names.put("caf\u00E9", "record");
System.out.println(names.get("cafe\u0301"));  // null
```

This is an illustrative snippet requiring `Map` and `HashMap` imports. If the domain defines canonical equivalents as the same key, canonicalize **before writing and before querying**:

```java
static String canonicalKey(String s) {
    return Normalizer.normalize(s, Normalizer.Form.NFC);
}

Map<String, String> names = new HashMap<>();
names.put(canonicalKey("caf\u00E9"), "record");
System.out.println(names.get(canonicalKey("cafe\u0301")));
// record
```

This snippet needs placement inside an appropriate class/method, not as a standalone file. **Key invariant:** `key(x) == key(y)` by `String.equals` for values the domain considers equivalent.

### 9.2. Whether Strings Mean “Same Name” Depends on Data Policy

For users storing Vietnamese names, you can store **two fields**:

- `displayName`: text the user entered or processed for display, preserving necessary details.
- `normalizedSearchKey`: text normalized according to a documented search/matching policy.

However, **do not** automatically merge logins, usernames, or account identifiers just because NFKC maps them to the same value. Design a **collision policy**: if two previously distinct records collide on canonical key during migration, decide whether to merge, report error, or maintain aliases; never silently overwrite.

### 9.3. Unicode Normalization Is Not Database Collation

A database may have its own collation for comparisons and unique indexes. Java `Normalizer.Form.NFC` only produces canonical code point forms; it does not determine the DB's case-insensitive or accent-insensitive rules.

Integration tests should feed **two canonically equivalent inputs** through real write/query paths, then verify:

1. Does the DB store the same normalized key?
2. Does the unique constraint catch conflicts if the domain requires it?
3. Does querying with an NFD form find a record stored in NFC?
4. Does the search index apply **the exact** same transform?
5. When returning from APIs, does the system preserve display text or follow published policy?

Do not test only the `Normalizer` helper and assume the entire system is consistent. Bugs commonly emerge at **unnormalized boundaries**: CSV imports, background jobs, webhooks, message queues, cache lookups, or migrations.

## 10. Search and Collator: Near-Equal Does Not Mean Identical

`java.text.Collator` compares text **by language and the level of distinction of interest**. It suits sorting and many locale-sensitive search needs.

```java
import java.text.Collator;
import java.util.Locale;

Collator collator = Collator.getInstance(Locale.FRENCH);
collator.setDecomposition(Collator.CANONICAL_DECOMPOSITION);
collator.setStrength(Collator.TERTIARY);

int cmp = collator.compare("caf\u00E9", "cafe\u0301");
```

This is a non-standalone snippet; `cmp == 0` is expected for two canonically equivalent forms in a locale environment with suitable collation data. `CANONICAL_DECOMPOSITION` requests canonical decomposition during comparison, and `TERTIARY` considers more linguistic distinctions than `PRIMARY`.

Do not use `Collator.PRIMARY` to define **the same raw String** or a global identifier key: in some locales, primary-strength collation ignores case and accent differences. That is helpful for search yet **differs** from Unicode canonical equivalence.

### Why Test Collator Across Locales and Versions?

- Collation rules can depend on `Locale` and JDK provider data.
- `Collator.getInstance()` without a locale uses the system's default locale; CI on two machines could compare differently.
- `PRIMARY`, `SECONDARY`, `TERTIARY`, and `IDENTICAL` levels carry linguistic semantics, not the four Unicode normalization forms.
- `CANONICAL_DECOMPOSITION` corresponds to canonical decomposition during comparison; `FULL_DECOMPOSITION` includes compatibility decomposition. Do not turn a Collator into your product's global normalization pipeline by default.
- If testing sort order with golden output, pin locale and provider settings; when cross-JDK determinism is required, avoid asserting details that may shift when collation data updates.

**Clear boundary:** `Normalizer` produces **a new String in the chosen form**; `Collator` performs **linguistic comparison**, without creating a universal canonical key understood across all systems.

## 11. Case Mapping, Case-Insensitive Comparison, and Vietnamese

Unicode normalization **does not automatically convert case**:

```java
String upper = Normalizer.normalize(
        "A", Normalizer.Form.NFC);
String lower = Normalizer.normalize(
        "a", Normalizer.Form.NFC);

System.out.println(upper.equals(lower)); // false
```

If an application needs case-insensitive search, it must specify an explicit case-mapping or case-folding rule.

### 11.1. Locale Is Part of Behavior

Example: **LATIN CAPITAL LETTER I WITH DOT ABOVE**, `U+0130`:

```java
String source = "\u0130";

String root = source.toLowerCase(Locale.ROOT);
String turkish = source.toLowerCase(
        Locale.forLanguageTag("tr"));

System.out.println(root.equals(turkish)); // false
```

This case is verified in the section 8 program. The ROOT locale can produce `i` with a combining dot above, whereas the Turkish locale applies its linguistic mapping. Do not replace `toLowerCase(Locale.ROOT)` with `toLowerCase()` when results must remain stable across machines with differing default locales.

### 11.2. Lowercase Does Not Mean “Full Case Folding”

`String.toLowerCase(Locale.ROOT)` is **locale-based lowercasing**, not a complete specification of every Unicode case-folding policy every ID/search system should use. `equalsIgnoreCase` also does not replace domain-specific canonicalization or collation design.

If an application needs Unicode **NFKC_Casefold** for identifiers, use an implementation and process with an explicit contract, such as Unicode/ICU APIs aligned with product policy and the deployed Unicode version. Do not stitch `toLowerCase` + `NFKC` together and claim it matches `NFKC_Casefold` in all cases.

### 11.3. Transformation Order Matters

A pipeline might do:

```text
Input
  → validate encoding / parse per schema
  → canonical normalize (NFC)
  → case transform if domain requires
  → re-normalize if transform creates combining sequences
  → validate allowed characters/script policy
  → compare/store/search
```

This is an **illustrative design diagram**, not a universal rule. For security-sensitive identifiers, use a defined standard identifier profile rather than assembling these steps ad hoc.

A proper test must check **the final output** after all transforms, not only individual steps. If changing step order alters keys, write regression tests documenting why.

## 12. Visual Confusables, Whitespace, and Invisible Characters

### 12.1. Latin a and Cyrillic а

These two strings look nearly identical yet **do not share the same code point**:

```java
String latin = "a";         // U+0061 LATIN SMALL LETTER A
String cyrillic = "\u0430";  // U+0430 CYRILLIC SMALL LETTER A

boolean same = Normalizer.normalize(
        latin, Normalizer.Form.NFKC).equals(
        Normalizer.normalize(
                cyrillic, Normalizer.Form.NFKC));

// same == false
```

This is an important negative test. A **false** result is expected: Unicode normalization does not try to erase all visual similarities across scripts.

### 12.2. Zero-Width and Format Controls

A string can contain:

- `U+200B ZERO WIDTH SPACE`.
- `U+200C ZERO WIDTH NON-JOINER`.
- `U+200D ZERO WIDTH JOINER`.
- `U+FE0F VARIATION SELECTOR-16`.
- Certain Unicode bidi controls.

They can make text render differently or nearly identically, yet should not necessarily be deleted. For example, `U+200D` is essential for many emoji sequences; deleting it can break one grapheme into multiple separate emojis. Bidi controls can alter rendering order even when storage order stays unchanged.

**Do not build a sanitizer that “strips all invisible code points”.** Define allowed code points and rules per schema/data type, and test supported emojis and languages.

### 12.3. Whitespace and Line Endings

`"a b"` with U+0020 SPACE differs from `"a\u00A0b"` with U+00A0 NO-BREAK SPACE. NFKC can map some compatibility spaces, yet not all whitespace is equivalent in every domain.

Similarly:

- `"\n"` is LF.
- `"\r\n"` is CRLF.
- `"\r"` is CR.

Unicode normalization is not line-ending normalization. For files/protocols requiring LF, create **a separate line-ending transform** with tests. Never accidentally modify bytes of signed payloads or verbatim logs.

### 12.4. Confusable Detection Is a Specialized Problem

If public identifiers, domain names, or usernames face spoofing risks, consult **Unicode Security Mechanisms (UTS #39)**, mixed-script policies, and allowed-alphabet controls. Canonical equivalence NFC does not detect confusables. Conversely, **looking similar in one font** does not define equal identity across all fonts and locales.

## 13. UTF-8 Encoding/Decoding and Invalid Data Errors

### 13.1. Round-Trip for Valid Text

`StandardCharsets.UTF_8` is mandatorily supported by Java SE:

```java
byte[] encoded = text.getBytes(StandardCharsets.UTF_8);
String decoded = new String(encoded, StandardCharsets.UTF_8);
```

For text containing valid Unicode scalar values, this round-trip preserves the string. However, it **does not normalize automatically**: if `text` is NFD before encoding, `decoded` can remain NFD after decoding.

### 13.2. Default Decoders May Replace Malformed Bytes

If input contains malformed UTF-8 bytes, convenience decoding APIs may **substitute replacement characters for invalid sequences** by default, causing text comparison tests to miss corrupted source data.

When a protocol requires valid UTF-8, use a strict decoder:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

String data = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(ByteBuffer.wrap(bytes))
        .toString();
```

This is an illustrative snippet assuming `byte[] bytes` and handling `CharacterCodingException`. With bytes `C3 28`, the section 8 fixture verifies the strict decoder **throws an exception** and `invalid-utf8-rejected` PASSes.

### 13.3. Do Not Confuse UTF-8 BOM with Normalization

A file with or without a UTF-8 BOM is a **byte/file-protocol difference**, not two Unicode normalization forms. A Java `String` may begin with `U+FEFF` depending on the decoder/reader; do not assume Normalizer NFC will “strip BOM” properly for every input.

If BOM support is needed, define the policy in the file-reading layer: permit, reject, or handle strictly at position zero of the file, and test at the byte level. Do not lump BOM handling into a `normalizeText` helper.

### 13.4. Java Strings Can Contain Unpaired Surrogates

Although `String` follows UTF-16 semantics, a Java string can hold **unpaired high/low surrogates** due to bad data or slicing code units with substring. Code point APIs have rules for handling them, yet they are **not valid Unicode scalar values** for normal UTF-8 encoding as characters.

When implementing strict protocols, test surrogate errors and define a reject/replace policy. Never treat `String.length()` or `Normalizer.isNormalized(...)` alone as full Unicode data validation.

## 14. Designing Clear, Inspectable Test Fixtures

### 14.1. Use Escapes Instead of Relying on Glyphs

For a visually identical pair, writing both glyphs literally in test source makes it hard for reviewers to see the difference. Define explicitly:

```java
String composed = "\u00E9";
String decomposed = "e\u0301";
```

Then debug with **code points**:

```java
import java.util.stream.Collectors;

static String codePoints(String s) {
    return s.codePoints()
            .mapToObj(cp -> String.format("U+%04X", cp))
            .collect(Collectors.joining(" "));
}

// codePoints(composed)   -> U+00E9
// codePoints(decomposed) -> U+0065 U+0301
```

This is an illustrative helper to place in a Java class with `Collectors` imported. `String.format` here formats **hex digits of an integer**, independent of case transformations.

**Warning on Java source escapes:** Java processes `\uXXXX` escapes early during source lexing. Do not insert something like a Unicode escape for a newline into comments or strings in a way that breaks syntax unintentionally. Use `"\n"` for line breaks in ordinary Java strings and verify the source compiles cleanly.

### 14.2. Debug Layer by Layer

When two visually identical strings fail to compare equal, log a minimal diagnostic report:

| Field | Reveals |
| --- | --- |
| Code points as `U+...` | What characters are actually present |
| `String.length()` | How many UTF-16 code units |
| `codePointCount` | How many code points |
| Grapheme count | How many clusters users may see |
| `Normalizer.isNormalized(s, NFC)` | Whether the string is already in the required form |
| UTF-8 hex or checksum | Whether bytes differ at transport/storage layers |
| Locale/collation settings | Whether search/sort rules depend on environment |
| Java/Unicode algorithm version | Helps reproduce rare upgrade-related bugs |

**Do not log raw secrets** if the text is a password, token, PII, or sensitive payload. In those cases use synthetic test fixtures or log only permitted, bounded, redacted diagnostics.

### 14.3. Positive Tests Must Have Symmetric Negative Tests

If you only test:

```java
check("canon", nfc("\u00E9").equals(nfc("e\u0301")));
```

then a function deleting all accents or non-ASCII characters would also pass while causing data loss. Add:

```java
check("accent-distinct",
        !nfc("cafe").equals(nfc("caf\u00E9")));
check("case-distinct",
        !nfc("A").equals(nfc("a")));
check("script-distinct",
        !nfc("a").equals(nfc("\u0430")));
```

These are illustrative test lines using the already-defined `check` and `nfc`. Negative assertions prevent a “normalizer” from accidentally turning into accent stripping, case folding, or script merging.

## 15. Recommended Test Matrix for a Java Project

| Group | Input A / B | Expectation |
| --- | --- | --- |
| Canonical Latin | `café` precomposed / decomposed | Raw differs; NFC and NFD match |
| Canonical Vietnamese | `Vi\u1EC7t` / `Vie\u0323\u0302t` | NFC matches |
| Reordered combining marks | `a\u0301\u0323` / `a\u0323\u0301` | NFC matches via canonical ordering |
| Hangul syllable | `가` / `가` | NFC/NFD unify into the same representation per form |
| NFKC ligature | `ﬃ` / `ffi` | NFC differs; NFKC matches |
| NFKC fullwidth | `Ａ` / `A` | NFC differs; NFKC matches |
| NFKC circled digit | `①` / `1` | NFKC matches |
| Script homoglyphs | Latin `a` / Cyrillic `а` | NFKC **still differs** |
| Meaningful accents | `ma` / `má` | NFC differs |
| Case | `A` / `a` | NFC differs; separate case matching |
| Locale | Turkish dotted I with `Locale.ROOT` / `tr` | Case transforms can differ |
| Vietnamese grapheme | Precomposed / combining marks | Code point counts can differ; grapheme count reflects cluster |
| Supplementary emoji | `🙂` | `length=2`, code points=1 |
| Emoji ZWJ family | Multiple code points joined by ZWJ | One grapheme in fixture |
| Storage key | Put NFC, get NFC | Matches; lookup with raw NFD does not match automatically |
| UTF-8 encoding | Two unnormalized canonical variants | Raw UTF-8 bytes differ |
| UTF-8 normalized | NFC both then UTF-8 | Bytes match |
| UTF-8 malformed | Bytes `C3 28` | Strict decoder rejects |
| Unpaired surrogate | Invalid UTF-16 sequence | Handled per policy; not a valid scalar value |
| Whitespace | U+0020 vs. NBSP U+00A0 | Fold only if policy intends |
| Line endings | LF vs. CRLF | Handle independently; NFC alone does not suffice |
| Invisible controls | ZWJ/ZWNJ/bidi controls | Do not bulk-delete; test allowed-set |
| Database/API integration | Input NFD, read NFC | Data and keys consistent across boundaries |
| Migration collision | Two records with different raw forms yet same canonical key | Collisions detected/resolved explicitly |
| Search/collation | Specific locale, accent/case policy | Results match policy; do not infer from NFC alone |

Every test should state **which equivalence relation it verifies**. Avoid vague expectations like “visually identical letters”, because that is not a reliably computable definition.

## 16. Property-Based and Metamorphic Testing for Unicode

Beyond fixed examples, you can generate many valid strings and verify **invariants**. You do not need to know every exact normalized output beforehand to test key properties.

### 16.1. Fundamental Invariants

For every valid Unicode string `s`:

```text
NFC(NFC(s)) == NFC(s)
NFD(NFD(s)) == NFD(s)
NFKC(NFKC(s)) == NFKC(s)
NFKD(NFKD(s)) == NFKD(s)
```

For every pair `a` and `b` known to be canonically equivalent:

```text
NFC(a) == NFC(b)
NFD(a) == NFD(b)
```

With random strings, **do not** assume two variants generated by adding/removing marks are canonically equivalent. Use valid transformations to form pairs, such as `s` and `NFD(s)`, or use Unicode's official `NormalizationTest.txt` dataset.

### 16.2. Property Test Example

```java
import java.text.Normalizer;
import java.util.List;

List<String> samples = List.of(
        "caf\u00E9", "cafe\u0301",
        "Vi\u1EC7t", "Vie\u0323\u0302t",
        "\uFB03", "\uFF21", "\u2460",
        "\uD83D\uDE42"
);

for (String s : samples) {
    String nfc = Normalizer.normalize(
            s, Normalizer.Form.NFC);
    if (!nfc.equals(Normalizer.normalize(
            nfc, Normalizer.Form.NFC))) {
        throw new AssertionError("NFC not idempotent");
    }

    String nfd = Normalizer.normalize(
            s, Normalizer.Form.NFD);
    if (!nfc.equals(Normalizer.normalize(
            nfd, Normalizer.Form.NFC))) {
        throw new AssertionError(
                "NFC after NFD differs from NFC");
    }
}
```

This is an **illustrative snippet inside a method**; not a standalone Java program. It checks two invariants over sample strings without asserting all sample pairs are equivalent.

### 16.3. Official Unicode Conformance Data

The Unicode Consortium publishes normalization conformance data (such as **`NormalizationTest.txt`**) listing input columns and expected forms. A rigorous test suite can load the exact file for a **defined Unicode version** and verify implementation outputs against UAX #15 test rules.

Notes:

- The JDK and Unicode Standard may support **different Unicode versions at a given time**. Do not pair a dataset containing newer characters with an older JDK and assume all code points have the newer mappings.
- Unicode guarantees normalization stability for code points already assigned in the relevant versions, yet **code points unassigned in an older JDK** can behave differently once assigned in a newer release.
- When upgrading the JDK, re-run normalization conformance tests with the matching dataset; pin the Unicode data version of any external library if business logic depends on it.
- Do not replace the entire conformance suite with a few hand-crafted Vietnamese accent examples; combining sequences, composition exclusions, Hangul, and edge cases all matter.

## 17. Optimization and Processing Scope

### 17.1. Normalize at System Boundaries

If every comparison calls `Normalizer.normalize` repeatedly, the application can waste CPU and allocations. A common design:

```text
Receive input → strict decode → validate → NFC → store/index
                                                   │
Query request → decode/validate → NFC ─────────────┘
                                  │
                                  ▼
                           String.equals / index lookup
```

In caches/DBs, store the **normalized key** per schema; keep display text separately if required. However, **never** re-normalize signed data, binary payloads, or identifiers governed by different format rules without adhering to the protocol.

### 17.2. Length and Input Limits

Unicode normalization can alter code point and UTF-16 unit lengths. `NFKC` in particular can expand one code point into multiple characters, such as ligature `ﬃ` into `ffi`.

Therefore, when accepting untrusted input:

1. Cap **byte size** before decoding to reject oversized payloads.
2. Use a strict decoder if the protocol requires valid UTF-8.
3. Normalize to the defined form.
4. Check **post-normalization length** against normalized key / DB schema limits.
5. Verify script, allowed characters, and collisions per policy.
6. Bound expensive regex/collation work on long inputs; avoid unbounded normalized copies in loops.

Do not treat `Normalizer` as a standalone DoS defense; it performs the necessary transformation, not resource limiting.

### 17.3. Regex `CANON_EQ` Can Be Resource-Intensive

Java `Pattern.CANON_EQ` enables canonical-equivalence regex matching, yet current JDK documentation warns of **performance and memory overhead risks**, including inputs with excessive combining marks.

Illustrative example:

```java
import java.util.regex.Pattern;

boolean match = Pattern.compile(
        "a\u030A", Pattern.CANON_EQ)
        .matcher("\u00E5")
        .matches();
// true
```

If your goal is simply comparing or searching over text with a defined form, **normalizing both data and pattern under the same policy beforehand** is usually easier to control and test than enabling `CANON_EQ` on arbitrary user regexes. Do not treat `CANON_EQ` as a substitute for input validation or length limits.

## 18. Troubleshooting Real Bugs by Symptom

### 18.1. “Looks Identical on Screen, Yet HashMap.get Returns null”

Inspect hex code points of keys on both `put` and `get` sides. If one side has `U+00E9` and the other has `U+0065 U+0301`, define a canonical NFC key on **both paths**. Write a regression test using real API input and stored data; never fix only one side.

### 18.2. “Vietnamese Name Typed on Mobile Cannot Be Found”

Do not rush to `replaceAll("\\p{M}", "")` to wipe all accents: that can destroy Vietnamese word meaning. First try **NFC on input and search key**, check DB collation, UTF-8 decoding, and whitespace preprocessing. If the product truly needs accent-free search, design **a secondary index** with an explicit contract and false-positive tests.

### 18.3. “Emoji Character Count Is Wrong”

`String.length()` is UTF-16 unit count, not glyph count. Use `codePointCount` when the business rule counts code points, or grapheme segmentation when the rule counts user-perceived clusters. Test supplementary emojis and ZWJ sequences, not just ASCII.

### 18.4. “NFKC Merged Two Distinct Account Names”

This is a **policy-induced collision**, not a Normalizer bug. Re-evaluate whether the domain truly needs compatibility folding. For migrations, never overwrite data: detect collisions, decide owner/alias/rename per product workflow, and keep proper audit trails.

### 18.5. “Changing JVM Locale Broke Tests”

Check for parameterless `String.toLowerCase()` or `Collator.getInstance()` calls. Pin `Locale` per product requirements. Separate normalization tests (typically deterministic on known code points) from locale-specific collation tests.

### 18.6. “UTF-8 Looks Right, Yet Hash Differs”

Hex-dump the bytes. Inputs may differ in canonical form, BOM, line endings, or serialization. Different byte `hash`es **do not prove a cryptography bug**; first establish exact canonical payload bytes per protocol.

### 18.7. “A Few Unicode Tests Failed After Upgrading JDK”

Record `java.version`, Unicode data version (if exposed via build/implementation metadata), normal form, input code points, and expected dataset version. Check for characters newly assigned since the older JDK, grapheme segmentation rule updates, or locale data changes. Never change expected values merely to make tests green if the business contract stayed the same.

## 19. Common Mistakes to Avoid

**1. Comparing Unicode by looking at glyphs on screen.**  
Rendering depends on fonts, platforms, and input methods; tests must inspect code points and bytes.

**2. Assuming `String.equals` understands canonical equivalence.**  
It compares code unit sequences. Normalize to **the same form** if the domain requires canonical equivalence.

**3. Using NFC as an accent stripper or case converter.**  
NFC is neither accent-stripping nor case-folding; those operations change comparison semantics.

**4. Using NFKC for all text just because it feels “stronger”.**  
NFKC loses compatibility distinctions like ligatures, fullwidth, and circled digits; use only when policy warrants it.

**5. Treating all homoglyphs as the same character.**  
Latin `a` and Cyrillic `а` remain distinct after NFKC. Use a confusable-aware policy when spoofing risks exist.

**6. Manually sorting combining marks by code point.**  
Canonical reordering relies on combining classes and Unicode rules, not arbitrary numeric sort.

**7. Treating `String.length` as visible character count.**  
One emoji can take two UTF-16 code units; one grapheme can contain multiple code points.

**8. Slicing strings inside a surrogate pair or combining sequence.**  
Can produce invalid text or corrupt display. Choose code-point or grapheme boundaries as required.

**9. Calling `getBytes()` without specifying a charset in byte-level tests.**  
Can depend on the environment's default charset. Use `StandardCharsets.UTF_8` and assert exact bytes.

**10. Assuming UTF-8 round-tripping normalizes automatically.**  
Valid encode/decode preserves content; it does not turn NFD into NFC unless you normalize explicitly.

**11. Not validating malformed UTF-8 when protocols require valid data.**  
Set `CodingErrorAction.REPORT` to catch errors rather than silently inserting replacement characters.

**12. Normalizing on insert while forgetting to normalize on lookup.**  
HashMap, DB, caches, and search indexes will yield inconsistent results.

**13. Relying implicitly on default locale in tests.**  
Case mapping and collation can vary across systems. Specify `Locale` explicitly when needed.

**14. Using `Collator.PRIMARY` as a universal key equality definition.**  
Collator is linguistic comparison and can ignore more distinctions than canonical equivalence.

**15. Treating passing positive tests as proof a sanitizer is correct.**  
Add negative tests: different accents, different case, different scripts, invisible characters, and collisions.

**16. Bulk-deleting ZWJ/ZWNJ.**  
Can break emojis, scripts needing joiners, or language rules. Filter only via a tested allowed-set.

**17. Running regex `CANON_EQ` on unbounded input.**  
Javadoc warns of memory and performance risks. Enforce resource limits and prefer normalizing before matching.

**18. Conflating normalization with byte-order marks or line-ending conversion.**  
BOM and newlines follow separate rules requiring dedicated processing and tests.

**19. Changing normalization on signed/hashed data without updating the contract.**  
Byte-based signatures/checksums will change. Define canonicalization **before signing** when the protocol allows.

**20. Ignoring the Unicode version of conformance data.**  
Unicode and JDK evolve; when testing new code points, check version support and stability rules.

## 20. Self-Check Questions

**Question 1.** Are `"\u00E9"` and `"e\u0301"` equal under `String.equals`?  
**No.** Yet their NFC or NFD forms are equal because they are canonically equivalent.

**Question 2.** If two NFC strings are equal, are their UTF-8 bytes after NFC encoding equal?  
**Yes**, given the same UTF-8 encoder and valid input, because their normalized code point sequences are identical.

**Question 3.** Does NFKC fold `ﬃ` with `ffi`?  
**Yes.** NFC does not; this is compatibility equivalence requiring a business policy.

**Question 4.** Does NFKC fold Latin `a` with Cyrillic `а`?  
**No.** Visual confusability does not imply Unicode compatibility equivalence.

**Question 5.** What is `String.length` of `🙂`?  
**2** UTF-16 code units; `codePointCount` is **1**.

**Question 6.** Is `"e\u0301"` one or two code points?  
**2 code points**, though typically **1 extended grapheme cluster**.

**Question 7.** Why can `HashMap.get(decomposed)` return `null` when `put(composed)` stored the same visible letter?  
Because raw key equality differs. Normalize keys to the same form in both operations.

**Question 8.** Should all user-generated text be normalized with NFKC to be “safe”?  
**Not by default.** NFKC can erase meaningful distinctions; security also needs confusable and script policies.

**Question 9.** How do `Normalizer.isNormalized(s, NFC)` and `Normalizer.normalize(s, NFC)` differ?  
The first **returns a boolean check**; the second **returns the normalized String**.

**Question 10.** Does `Collator` replace `Normalizer` when building canonical storage keys?  
**No.** Collator serves locale-based comparison; normalized keys require their own consistent rule.

**Question 11.** When UTF-8 input is malformed, how do you raise an error instead of getting a replacement char?  
Use `CharsetDecoder` with `onMalformedInput(CodingErrorAction.REPORT)`.

**Question 12.** What groups should a solid Unicode test suite cover?  
Canonical positive pairs, **policy-scoped** compatibility pairs, negative pairs that must not collapse, length/graphemes, byte round-trip/invalid bytes, locale, storage/search integration, and collision regression.

## Official and Actively Maintained References

- [Oracle Java SE 26 — `java.text.Normalizer`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html): the four forms NFC/NFD/NFKC/NFKD, `normalize`, `isNormalized`.
- [Oracle Java SE 26 — `java.lang.String`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html): UTF-16 semantics, `length`, `codePointCount`, `codePoints`, equality, and case mapping.
- [Oracle Java SE 26 — `java.util.regex.Pattern`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/regex/Pattern.html): `\\X` extended grapheme cluster, `CANON_EQ`, and performance/memory warnings.
- [Oracle Java SE 26 — `java.text.Collator`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Collator.html): locale-sensitive comparison, decomposition modes, and comparison strengths.
- [Oracle Java SE 26 — `java.nio.charset.CharsetDecoder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetDecoder.html), [`CodingErrorAction`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CodingErrorAction.html), and [`StandardCharsets`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/StandardCharsets.html): strict UTF-8 decoding and explicit charsets.
- [Unicode 18.0 — UAX #15 Unicode Normalization Forms](https://www.unicode.org/reports/tr15/): specification of canonical/compatibility equivalence and normalization stability.
- [Unicode — Normalization FAQ](https://www.unicode.org/faq/normalization.html): explains goals, use cases, and differences between NFC/NFD and NFKC/NFKD.
- [Unicode — UAX #29 Text Segmentation](https://www.unicode.org/reports/tr29/): rules for determining grapheme cluster boundaries.
- [Unicode — UTS #39 Unicode Security Mechanisms](https://www.unicode.org/reports/tr39/): confusables and Unicode identifier controls when security is required.

**Key takeaway:** “Same content” must be defined as **a testable relation**. For canonically equivalent text, use Java's NFC/NFD to bring multiple representations to the same form. For compatibility, case/locale, visual confusables, graphemes, or bytes, each layer has its own rules. A good test suite not only proves what **must be equal**, but also protects the distinctions that **must remain preserved**.
