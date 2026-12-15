# Testing Vietnamese, Supplementary Characters, and Different Locales in Java

## 1. Objectives

A multilingual application must preserve data accurately across input, storage, transmission, search, sorting, and display. Vietnamese has many accented characters and multiple equivalent Unicode representations. Emoji, extended Han characters, and characters outside the Basic Multilingual Plane (BMP) can occupy two UTF-16 code units. When changing locales, casing rules, digits, grouping/decimal separators, dates, and sorting order can also change.

This lesson guides testing those scenarios in Java, focusing on knowledge and APIs **still applicable in modern applications**. Examples use **Java 17+** and can run on newer JDKs; they do not rely on legacy date/time formatting APIs or default charsets.

After this lesson, you will be able to:
- Distinguish **UTF-8 byte**, **UTF-16 code unit**, **Unicode code point**, and **grapheme cluster**.
- Test Vietnamese data in NFC/NFD forms, letters `đ`/ `Đ`, combining marks, and diacritic-stripping bugs.
- Cover ZWJ-joined emoji, non-BMP characters, surrogate pairs, and malformed surrogate strings.
- Test `Locale` for casing, numbers, dates, and language collation.
- Write durable assertions when upgrading JDK, Unicode, or CLDR data.

## 2. Easily Confused Units

| Concept | Unit | Example / testing implication |
| --- | --- | --- |
| UTF-8 byte | Byte in storage/transmission | One code point requires 1–4 bytes; charset must be specified at data boundaries. |
| UTF-16 code unit | One 16-bit `char` | `String.length()` counts code units; not the number of characters the user sees. |
| Unicode code point | Unicode code U+XXXX or U+XXXXX | A non-BMP character occupies two code units, called a surrogate pair. |
| Grapheme cluster | Display cluster per Unicode rules | Can comprise multiple code points: base letter + combining marks, ZWJ emoji, flags. |
| Locale | Language/region per BCP 47 | Adjusts linguistic behavior; does not automatically select UTF-8 or a time zone. |

Cases to distinguish:

- `"😀"`: `length() == 2`, code point count is 1, typically one grapheme cluster.
- `"a\u0301"`: letter `a` plus acute accent U+0301 has 2 code points, typically rendered as one cluster; NFC can produce `"á"`.
- `"ắ"`: has a precomposed representation; corresponding NFD is `a + U+0306 + U+0301`.
- `"👩‍💻"`: woman emoji + U+200D joiner (ZWJ) + laptop; multiple code points but typically one visual cluster.
- `"🇻🇳"`: two regional indicator code points, typically rendered as one flag icon.
- `"𠀀"` (U+20000): one non-BMP code point, two UTF-16 code units.

Use `String.codePoints()`, `codePointAt()`, `codePointCount()`, and `offsetByCodePoints()` to work at the code-point level. Java `Pattern` supports `\\X` for extended grapheme clusters. When the UI requires deleting one user-perceived character, check grapheme boundaries; when a protocol enforces a byte limit, measure bytes in the actual encoding. Grapheme count does not equal pixel width or the number of glyphs drawn by a font.

**Unpaired surrogates:** a `String` can contain an unpaired high or low surrogate, even though such a string does not represent valid Unicode scalar values. `String.codePointCount()` still counts unpaired surrogates; if valid data is required, check explicitly or encode with a strict encoder configured to report errors.

## 3. Test Data Matrix

Create fixtures that reflect real data instead of testing only ASCII.

| Group | Sample data | Expectations to verify |
| --- | --- | --- |
| Vietnamese diacritics | `Tiếng Việt`, `Trường học`, `Đà Nẵng`, `thủy điện` | Preserve all accents, casing, and code-point order after round-trip. |
| Distinct letters | `d`, `đ`, `D`, `Đ` | NFC/NFD must not turn `đ` into `d` or strip marks. |
| Equivalent Unicode forms | `"ế"` and `"e\u0302\u0301"`; `"ắ"` and `"a\u0306\u0301"` | NFC normalization yields the same canonical string. |
| Combining marks | `"a\u0301"`, letter + multiple combining marks | Do not split diacritics during grapheme-level operations. |
| Supplementary characters | `"😀"`, `"𠀀"` | Correct code points; do not slice mid-surrogate pair. |
| Joined emoji | `"👩‍💻"`, `"🇻🇳"`, skin-tone modified emoji | Do not treat each code point as a single display unit. |
| Malformed encodings | Invalid UTF-8 `C3 28`, unpaired high surrogate | Strict decoder/encoder reports errors instead of silently corrupting data. |
| Locale-sensitive casing | `I/i/İ/ı` in `tr-TR`, `ß` in `de-DE` | Casing rules depend on language; string length can change. |
| Numbers, dates, currency | `1234.5`, date 2026-11-05; supported locales | Format then parse back with the same locale, preserving semantics and precision. |
| String sorting | `Đà`, `đỏ`, `Dũng`, `Dung`, `résumé` | Test collation rules, antisymmetry, and business ordering. |
| Multiple scripts | `東京`, `مرحبا`, RTL text mixed with digits | Verify logical data; verify bidi/font separately at the UI layer. |

For Vietnamese, cover at least **ă, â, ê, ô, ơ, ư, đ**, uppercase forms, all tones (**sắc, huyền, hỏi, ngã, nặng**), and stacked diacritic combinations. In particular, `đ` is not a normalization form of `d`: Unicode normalization does not mean accent stripping.

For locales, test at least `vi-VN`, `en-US`, `tr-TR`, `de-DE`, `fr-FR`, `ja-JP`, `ar-EG` if the software supports them. Do not assume one separator style or date layout applies to every region.

## 4. Standalone Test Program

Save the entire snippet below to file **`UnicodeLocaleChecks.java`**. This is a complete Java 17+ program using only the standard library. Any failed check throws `AssertionError`; when all pass, the summary is printed at the end.

~~~java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Collator;
import java.text.Normalizer;
import java.text.NumberFormat;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.FormatStyle;
import java.util.Locale;
import java.util.regex.Pattern;

public class UnicodeLocaleChecks {
    private static int passed = 0;

    @FunctionalInterface
    interface Check {
        void execute() throws Exception;
    }

    private static void run(String label, Check check) throws Exception {
        check.execute();
        passed++;
        System.out.println("PASS " + label);
    }

    private static void require(boolean condition, String detail) {
        if (!condition) {
            throw new AssertionError(detail);
        }
    }

    private static void vietnameseNfcNfd() {
        String composed = "Tiếng Việt, Đà Nẵng";
        String decomposed = Normalizer.normalize(composed, Normalizer.Form.NFD);
        require(!composed.equals(decomposed), "Fixture must contain accents");
        require(
            Normalizer.normalize(composed, Normalizer.Form.NFC).equals(
                Normalizer.normalize(decomposed, Normalizer.Form.NFC)),
            "Canonical equivalents must normalize to the same NFC value"
        );
        require(
            !Normalizer.normalize("đ", Normalizer.Form.NFC).equals(
                Normalizer.normalize("d", Normalizer.Form.NFC)),
            "NFC must not erase the Vietnamese letter đ"
        );
    }

    private static void supplementaryCodePoint() {
        String smile = "😀";
        require(smile.length() == 2, "Emoji occupies two UTF-16 units");
        require(smile.codePointCount(0, smile.length()) == 1,
                "Emoji is one code point");
        require(smile.codePointAt(0) == 0x1F600, "Wrong code point");
        require(smile.offsetByCodePoints(0, 1) == 2,
                "Code-point offset must skip both surrogate units");
    }

    private static void graphemeClusters() {
        String combining = "a\u0301";
        String joinedEmoji = "👩‍💻";
        Pattern grapheme = Pattern.compile("\\X");
        require(combining.codePointCount(0, combining.length()) == 2,
                "Combining fixture should have two code points");
        require(grapheme.matcher(combining).results().count() == 1,
                "Base letter and combining accent form one cluster");
        require(joinedEmoji.codePointCount(0, joinedEmoji.length()) == 3,
                "Joined emoji contains three code points");
        require(grapheme.matcher(joinedEmoji).results().count() == 1,
                "ZWJ emoji should form one extended cluster");
    }

    private static void utf8RoundTrip() {
        String original = "Hà Nội, tiếng Việt 😀 𠀀";
        byte[] encoded = original.getBytes(StandardCharsets.UTF_8);
        String decoded = new String(encoded, StandardCharsets.UTF_8);
        require(original.equals(decoded), "UTF-8 round trip changed text");
    }

    private static void strictCodec() {
        boolean decoderRejected = false;
        try {
            StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(new byte[] {(byte) 0xC3, 0x28}));
        } catch (CharacterCodingException expected) {
            decoderRejected = true;
        }
        require(decoderRejected, "Malformed UTF-8 bytes should be rejected");

        boolean encoderRejected = false;
        try {
            StandardCharsets.UTF_8.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .encode(CharBuffer.wrap("\uD83D"));
        } catch (CharacterCodingException expected) {
            encoderRejected = true;
        }
        require(encoderRejected, "Unpaired high surrogate should be rejected");
    }

    private static void localeSensitiveCase() {
        Locale turkish = Locale.forLanguageTag("tr-TR");
        require("I".toLowerCase(turkish).equals("ı"), "Turkish dotted-I rule");
        require("i".toUpperCase(turkish).equals("İ"), "Turkish uppercase rule");
        require("I".toLowerCase(Locale.ROOT).equals("i"),
                "Root casing must not depend on system locale");
    }

    private static void numberAndDateRoundTrip() throws Exception {
        LocalDate expectedDate = LocalDate.of(2026, 11, 5);
        for (String tag : new String[] {
                "vi-VN", "en-US", "de-DE", "fr-FR", "ja-JP", "ar-EG"
        }) {
            Locale locale = Locale.forLanguageTag(tag);
            NumberFormat numbers = NumberFormat.getNumberInstance(locale);
            numbers.setMinimumFractionDigits(1);
            numbers.setMaximumFractionDigits(1);
            String formattedNumber = numbers.format(1234.5);
            double parsedNumber = numbers.parse(formattedNumber).doubleValue();
            require(Math.abs(parsedNumber - 1234.5) < 0.000001,
                    "Number round trip failed for " + tag);

            DateTimeFormatter dates =
                DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG)
                    .withLocale(locale);
            String formattedDate = expectedDate.format(dates);
            require(LocalDate.parse(formattedDate, dates).equals(expectedDate),
                    "Date round trip failed for " + tag);
        }
    }

    private static void vietnameseCollation() {
        Collator collation =
            Collator.getInstance(Locale.forLanguageTag("vi-VN"));
        collation.setDecomposition(Collator.CANONICAL_DECOMPOSITION);
        require(collation.compare("ế", "e\u0302\u0301") == 0,
                "Canonical variants should compare equally");

        int forward = Integer.signum(collation.compare("Đà", "đỏ"));
        int reverse = Integer.signum(collation.compare("đỏ", "Đà"));
        require(forward == -reverse, "Comparator must be antisymmetric");
    }

    public static void main(String[] args) throws Exception {
        run("Vietnamese-NFC-NFD", UnicodeLocaleChecks::vietnameseNfcNfd);
        run("Supplementary-code-point", UnicodeLocaleChecks::supplementaryCodePoint);
        run("Grapheme-clusters", UnicodeLocaleChecks::graphemeClusters);
        run("UTF8-round-trip", UnicodeLocaleChecks::utf8RoundTrip);
        run("Strict-encoding", UnicodeLocaleChecks::strictCodec);
        run("Locale-case", UnicodeLocaleChecks::localeSensitiveCase);
        run("Locale-number-date", UnicodeLocaleChecks::numberAndDateRoundTrip);
        run("Locale-collation", UnicodeLocaleChecks::vietnameseCollation);
        System.out.println("ALL PASS (" + passed + "/8)");
    }
}
~~~

Run from the directory containing the file:

~~~bash
javac -encoding UTF-8 UnicodeLocaleChecks.java
java UnicodeLocaleChecks
~~~

Expected stdout (PASS labels do not depend on the machine's default language):

~~~text
PASS Vietnamese-NFC-NFD
PASS Supplementary-code-point
PASS Grapheme-clusters
PASS UTF8-round-trip
PASS Strict-encoding
PASS Locale-case
PASS Locale-number-date
PASS Locale-collation
ALL PASS (8/8)
~~~

**Why are these assertions reliable?**

1. **NFC/NFD:** `String.equals()` compares code units, so two visually identical strings can still differ in bytes/code points. `Normalizer.normalize(text, Normalizer.Form.NFC)` verifies canonical equivalence when that is the system policy.
2. **Code point:** a non-BMP emoji having `length() == 2` is proper UTF-16 behavior. Iterating and processing code points requires the corresponding APIs.
3. **Grapheme:** `Pattern.compile("\\X")` recognizes extended grapheme cluster boundaries, including base letters + marks and many ZWJ emoji sequences; Unicode rules may be updated in newer JDK releases.
4. **UTF-8:** verifies round-trip content preservation. Testing invalid bytes and unpaired surrogates requires `CodingErrorAction.REPORT` when silent data replacement is disallowed.
5. **Locale:** Turkish `I/i` rules demonstrate there is no single case mapping valid for all languages. Machine keys often require `Locale.ROOT`; user-facing text may require the user's locale.
6. **Number/date:** with the same formatter, locale, and precision, parsing back must yield the same value. Avoid pinning a specific JDK's display text in foundational logic tests.
7. **Collator:** language-aware comparison using canonical decomposition when requested. `compare(a,b)==0` does not imply `a.equals(b)` in every case.

## 5. Writing Durable Assertions for Unicode and Locales

### 5.1. Test Properties, Not Just Character Snapshots

**At storage/transport boundaries:** verify `decode(encode(text)) == text` on valid strings. Include accented data, combining sequences, emoji, non-BMP CJK, newlines, and real user text. If the system intentionally normalizes on input, assert against the specified normalized form rather than blindly comparing with raw input.

**At the normalization layer:** test idempotency `NFC(NFC(s)) == NFC(s)`; verify that NFC of an NFD string equals the NFC string. Use NFC to stabilize representation, not as accent removal or a substitute for identifier validation. NFKC/NFKD are compatibility normalizations that can transform additional characters; use them only when business rules explicitly call for them.

**At the slicing/counting layer:** clarify whether the requirement is in bytes, code points, graphemes, or pixel-constrained display characters. For instance, deleting a character in the UI must avoid leaving orphaned ZWJ/combining marks; slicing by code point only handles surrogate pairs and is insufficient for all graphemes.

**At the language layer:** pass `Locale.forLanguageTag("vi-VN")`, `Locale.forLanguageTag("tr-TR")`, etc. instead of implicitly using `Locale.getDefault()`. Use `String.toLowerCase(locale)`/`toUpperCase(locale)` according to intent. Do not assume casing is a 1-to-1 `char` mapping because some case conversions change the code-point count.

**At the sorting layer:** `String.compareTo()` sorts in UTF-16 order and does not understand language alphabets. Use `Collator.getInstance(locale)`; configure `setStrength()` and `setDecomposition()` per business specs. Verify antisymmetry, transitivity, and consistency; for specific sort order expectations, validate against a product-approved dataset. Do not use collation equality as a hash map key or identity equality.

**At the formatting layer:** `NumberFormat`, `Currency`, and `DateTimeFormatter` need an explicit locale. For decimals/money requiring precision, use an appropriate numeric representation and rounding policy such as `BigDecimal`, and test with that same policy; do not assume the whole world uses only dots or commas. Do not force tests to match exact U+0020/U+00A0/U+202F space characters across CLDR versions unless required by contract.

### 5.2. Locale Is Not Encoding or Time Zone

Three separate concepts:
- `Locale.forLanguageTag("vi-VN")`: selects localization rules.
- `StandardCharsets.UTF_8`: selects byte encoding when reading/writing data.
- `ZoneId.of("Asia/Ho_Chi_Minh")`: selects the time zone when converting instants.

For `LocalDate`, calendar dates carry no time or time zone. For `Instant` or scheduled appointments, test time zone/DST and locale formatting independently. For repeatable test results, pass locale/time zone into the processing objects; avoid mutating `Locale.setDefault()` across parallel tests.

### 5.3. Locale Data Can Change Across JDK/CLDR Versions

A newer JDK or runtime image may ship updated Unicode/CLDR data. Even with the same `Locale`, legitimate updates can occur in separators, symbols, date phrasing, or display rules. Therefore divide tests into:

1. **Core invariants:** UTF-8 round-trip, canonical equivalence, code-point counting, format/parse round-trip with the same locale and precision.
2. **Linguistic contracts:** e.g., `tr-TR` casing rules, `đ`/`d` distinction, Vietnamese name ordering per product requirements.
3. **Mandatory UI/format snapshots:** pin exact display strings only when actually required by contract; record JDK/CLDR versions, time zone, numbering system, and locale provider, and review diffs upon upgrades.

In particular, the collation data used by the JDK may not match the collation engine of a database or search index identically. If Vietnamese sort order must agree across Java, DB, and search index, write cross-system contract tests and align collation algorithms/data instead of assuming they match by default.

### 5.4. ResourceBundle, Messages, and UI

With `ResourceBundle`, verify:
- The locale selects the right file/resource; fallback to the default language when translations are missing is intentional.
- Required keys exist, Vietnamese diacritics are intact, and placeholders/parameters match in type and count.
- Resource files are packaged as UTF-8 in line with modern build pipelines rather than relying on manual escape conversions.
- Long text, right-to-left scripts, font fallback, line breaking, IME, copy/paste, accessibility, and emoji are verified in the actual UI.

Java unit tests can verify logical content, yet **cannot prove** that text will render as a single glyph, have proper bidi direction, or fit desired pixel dimensions across every font and browser.

## 6. Adding Parameterized Tests to a Project

If the project uses **JUnit Jupiter**, you can run the same contract across multiple locales. Below is a **test method snippet** that must be placed inside a test class with JUnit Jupiter and appropriate imports; it is not a standalone program:

~~~java
@ParameterizedTest
@ValueSource(strings = {
    "vi-VN", "en-US", "de-DE", "fr-FR", "ja-JP", "ar-EG"
})
void numberRoundTripForSupportedLocales(String languageTag)
        throws java.text.ParseException {
    Locale locale = Locale.forLanguageTag(languageTag);
    NumberFormat format = NumberFormat.getNumberInstance(locale);
    format.setMinimumFractionDigits(1);
    format.setMaximumFractionDigits(1);

    String displayed = format.format(1234.5);
    double parsed = format.parse(displayed).doubleValue();

    org.junit.jupiter.api.Assertions.assertEquals(1234.5, parsed, 0.000001);
}
~~~

Imports used include `org.junit.jupiter.params.ParameterizedTest`, `org.junit.jupiter.params.provider.ValueSource`, `java.util.Locale`, and `java.text.NumberFormat`. If a specific locale has distinct rules that must be tested, add targeted cases per spec. Create separate formatter/collator instances per run or synchronize access properly; do not share mutable instances across parallel tests.

In CI, run against the product's supported JDKs, under different default locales, and with the production runtime image. A check command independent of the system locale:

~~~bash
java -Duser.language=tr -Duser.country=TR UnicodeLocaleChecks
~~~

The sample program must still output `ALL PASS (8/8)` because every language-dependent operation passes the locale explicitly.

When failures occur, log the **locale tag**, JDK version, escaped string or U+... codes, code unit/code point/grapheme counts, normalization form, and (when relevant) UTF-8 hex bytes. Two strings can look identical while differing in code points; logging these units separately exposes bugs invisible to the naked eye.

## 7. Common Errors

| Error | Cause | Testing and resolution |
| --- | --- | --- |
| `substring(0, 1)` on an emoji | Can return an unpaired high surrogate | Slice at code-point or grapheme boundaries per business rules. |
| Treating `String.length()` as visible character count | Combining marks, ZWJ emoji have multiple code units | Compare code point count and grapheme count in fixtures. |
| Comparing NFC and NFD directly | Code units differ despite canonical equivalence | Normalize intentionally before comparing; test round-trip. |
| Stripping all Vietnamese accents for identity comparison | Merges distinct names/words | Keep fuzzy search separate from raw data and identity keys. |
| Calling `toLowerCase()` without a locale | Result depends on machine/CI configuration | Pass user locale or `Locale.ROOT` as appropriate. |
| Using `String.compareTo()` to sort people's names | UTF-16 order does not represent linguistic order | Use `Collator`, verifying against product rules. |
| Hardcoding dots/commas in numbers | Differ by locale and CLDR | Format/parse with the proper locale and precision config. |
| Using default charset when reading/writing files or APIs | Can lose characters across environments | Specify UTF-8 at data boundaries; test strict codecs. |
| Testing via screenshots and concluding data matches | NFC/NFD look visually identical | Check code points, bytes, and normalization. |
| Assuming locale determines time zone or text direction | Independent dimensions | Test time zone, bidi, and font fallback separately. |

## 8. Acceptance Checklist

- [ ] Vietnamese fixtures cover all vowels, tones, uppercase, `đ/Đ`, NFC, and NFD.
- [ ] Fixtures cover emoji, ZWJ, flags, non-BMP characters, and invalid surrogates.
- [ ] APIs/files/DB preserve valid text through UTF-8 round-trips or documented normalization.
- [ ] Truncation/deletion/length-limit operations use the right unit (byte/code point/grapheme/pixel).
- [ ] Casing, collation, and number/date formatting always receive the required locale.
- [ ] Tests cover all supported locales, JDK/Unicode/CLDR configurations, and the production runtime image.
- [ ] UI tests cover accented text, IME, joined emoji, font fallback, RTL text, and accessibility.
- [ ] On JDK upgrades, legitimate localization data updates are distinguished from real logic bugs.

## Current References

- [Java String: code points, offsets, and UTF-16 (JDK 21)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html)
- [Java Pattern: `\\X` Unicode extended grapheme cluster (JDK 21)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/regex/Pattern.html)
- [Java Normalizer: NFC, NFD, NFKC, NFKD (JDK 21)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/Normalizer.html)
- [Java Collator: locale-sensitive comparison (JDK 21)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/Collator.html)
- [Oracle Java Internationalization Overview (JDK 24)](https://docs.oracle.com/en/java/javase/24/intl/internationalization-overview.html)

**Principle:** check **bytes** at storage/transport boundaries, **code points** when processing Unicode, **graphemes** for operations on user-perceived characters, and **locale** when behavior depends on language/region.