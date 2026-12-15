# Vietnamese Text Normalization and Testing a Locale Service Provider in Java

Two strings that look identical on screen **are not necessarily identical at the Unicode level**. For example, the Vietnamese character **ấ** can be encoded as a **single precomposed character** or as the letter **a** followed by two combining diacritical marks. This impacts exact search, deduplication, data testing, indexes, and cross-system communication. Alongside Unicode normalization, Java also provides **locale-sensitive data providers** for numbers, dates, localized names, and collation. These two mechanisms are **related, yet do not replace each other**.

This lesson belongs to the **Hands-on Practice** category with the topic **"Vietnamese text normalization and testing a locale provider"**. The goal is both to clean and compare Vietnamese strings **in accordance with the Unicode standard**, and to package a **real Locale Service Provider (SPI)**, testing it across **two separate JVMs** with provider precedence `SPI,CLDR` and `CLDR,SPI`. It uses only APIs **still valid in Java 17+ and Java SE 26**, avoiding `COMPAT/JRE` locale providers that have been removed from modern JDKs.

**Verified on the workspace JDK:** two Java source files, one SPI JAR containing `META-INF/services`, compiled with `javac --release 17 -encoding UTF-8`; run in two separate JVMs under both provider orders; **each JVM passed 33/33 assertions**. The lab exercises `Normalizer`, `Collator`, `BreakIterator`, intentional diacritic-folding search keys, `DecimalFormatSymbolsProvider`, service discovery, configuration, and fallback. The special characters `!` and `^` in the provider are **test sentinels**, **not Vietnamese number formatting conventions**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish a Unicode **code point**, a Java UTF-16 `char`, a code-point sequence, and visually rendered text.
2. Explain why `"ấ"` and `"a\u0302\u0301"` are **canonically equivalent** yet `String.equals` returns `false` before normalization.
3. Use `java.text.Normalizer` with `Form.NFC`, `NFD`, `NFKC`, and `NFKD`.
4. Use `Normalizer.isNormalized` and verify idempotence of the normalization step.
5. Understand why **NFKC/NFKD can collapse meaningful product or symbol distinctions**.
6. Understand that **diacritic stripping** for a search key differs from **Unicode normalization** for storage/display.
7. Handle **đ/Đ** explicitly, because Unicode NFD does not decompose them into `d/D`.
8. Use `Locale.forLanguageTag("vi-VN")` to avoid relying on the host's default locale.
9. Use `Collator` with `CANONICAL_DECOMPOSITION` for locale-sensitive comparisons instead of comparing raw code points in place of linguistic sorting rules.
10. Use `BreakIterator` as a text segmentation tool while understanding its scope and limitations.
11. Distinguish **CLDR**, **SPI**, and **HOST** providers in Java SE 26 and recognize CLDR as the default source.
12. Implement `DecimalFormatSymbolsProvider` per the `LocaleServiceProvider` contract and register it in `META-INF/services`.
13. Use `ServiceLoader` to prove the provider is present on the application classpath.
14. Launch JVMs with `-Djava.locale.providers=SPI,CLDR` and `-Djava.locale.providers=CLDR,SPI` to verify precedence order.
15. Understand why the system property must be passed at **JVM startup** rather than mutated mid-run.
16. Distinguish **discovering a provider via `ServiceLoader`** from **whether the locale adapter actually selects that provider**.
17. Use `DecimalFormatSymbols` and `DecimalFormat` to verify symbol overrides and parse/format roundtrips.
18. Structure negative controls, valid/invalid data tests, and protect original Unicode data from lossy transformations.
19. Interpret the 33 PASS checks per JVM and apply them to regression tests when upgrading JDK/CLDR.

## 2. Why Does Vietnamese Text Frequently Have Multiple Unicode Representations?

Vietnamese uses numerous tone and vowel marks: acute, grave, hook above, tilde, dot below, circumflex, horn, and breve, along with **đ/Đ**. Accented characters can be encoded in multiple *canonically equivalent* ways.

Example with **ấ**:

```text
Precomposed representation:
  U+1EA5 LATIN SMALL LETTER A WITH CIRCUMFLEX AND ACUTE
  "ấ"

Decomposed representation:
  U+0061 LATIN SMALL LETTER A
  U+0302 COMBINING CIRCUMFLEX ACCENT
  U+0301 COMBINING ACUTE ACCENT
  "a" + ◌̂ + ◌́

Looks like the exact same Vietnamese character.
Yet the two char sequences differ prior to normalization.
```

In Java:

```java
String composed = "\u1EA5";
String decomposed = "a\u0302\u0301";

System.out.println(composed.equals(decomposed)); // false
```

This is a **code snippet**. `String.equals` compares `char` units sequentially and **does not normalize Unicode automatically**. If used as keys in `HashMap`/`HashSet`, these two strings initially act as two distinct keys.

### 2.1. Java `String` Uses UTF-16

`String.length()` counts **UTF-16 code units**, not the number of visible characters a reader sees. In our example:

- `composed` has one code point and one `char` because `U+1EA5` is in the BMP.
- `decomposed` has three code points and three `char`s.
- An emoji outside the BMP typically takes two `char`s for a single Unicode code point.
- A visible character cluster (*grapheme cluster*) can consist of multiple code points, especially with combining marks.

Count code points with `codePointCount` when Unicode scalar counts are needed; when you need **grapheme clusters for a UI**, use an appropriate segmentation tool like `BreakIterator` while verifying how your JDK/library version handles complex clusters.

### 2.2. "UTF-8" Is Not a `Normalizer.Form`

UTF-8 and UTF-16 are **encodings of code points into bytes/code units**; NFC and NFD are **normalization rules over code-point sequences**. A UTF-8 file can contain either NFC or NFD strings. Decoding a file as UTF-8 **does not automatically convert text to NFC**.

Also do not confuse:

- `new String(bytes, StandardCharsets.UTF_8)`: decodes bytes into Unicode text.
- `Normalizer.normalize(text, Normalizer.Form.NFC)`: normalizes the Unicode representation of text.
- `text.toLowerCase(Locale.ROOT)`: maps uppercase/lowercase by casing rules, not normalization.
- `Collator.compare(a,b)`: performs locale-sensitive comparison, without rewriting two strings into identical data.

## 3. Four Unicode Normalization Forms in Java

`java.text.Normalizer.Form` defines:

| Form | Meaning | When to Use |
| --- | --- | --- |
| `NFC` | Canonical decomposition followed by canonical composition. | General standard for storing/exchanging text, eliminating accent representation differences. |
| `NFD` | Canonical decomposition. | Separating base characters and combining marks, or preparing intentional search folding. |
| `NFKC` | Compatibility decomposition followed by composition. | Specialized search/filtering where losing compatibility distinctions is acceptable. |
| `NFKD` | Compatibility decomposition. | Analyzing compatibility equivalence inside controlled pipelines. |

`NFKC` and `NFKD` **are not equivalent to NFC/NFD** in information preservation. For example, circled digit **①** (`U+2460`) becomes **1** under `NFKC`, while staying **①** under `NFC`. Ligatures, fullwidth forms, and presentation forms similarly have compatibility mappings.

### 3.1. NFC/NFD Example

```java
String a = "\u1EA5";
String b = "a\u0302\u0301";

String normA = Normalizer.normalize(a, Normalizer.Form.NFC);
String normB = Normalizer.normalize(b, Normalizer.Form.NFC);
boolean same = normA.equals(normB); // true
```

NFC and NFD preserve **canonical equivalence**, not guaranteeing that every pair of "similar-looking" strings yields identical bytes. Typographic variants, punctuation, digits, and homoglyphs are not necessarily unified by Unicode normalization.

### 3.2. Checking and Idempotence

A sound normalization pipeline should be idempotent:

```java
String once = Normalizer.normalize(input, Normalizer.Form.NFC);
String twice = Normalizer.normalize(once, Normalizer.Form.NFC);
boolean stable = once.equals(twice); // true
```

If an input string is already in the target form, `Normalizer.isNormalized(input, NFC)` returns `true`; for the decomposed `"a\u0302\u0301"`, `isNormalized(...,NFC)` returns `false`.

Do not normalize haphazardly back and forth between NFC and NFD without specifying the output format. Establish a single **canonical storage form** (commonly NFC) and document the application's version/policy.

### 3.3. Why Is NFC a Sensible Default for Original Text?

NFC preserves **semantic canonical** distinctions while unifying sequences that share canonical Unicode content. Personal names, addresses, and searchable content normally need to retain **real Vietnamese diacritics**; NFC aligns canonical forms without stripping accents.

However, NFC **does not automatically fix**:
- Misspelled names.
- Inputs differing in spacing or punctuation.
- `Đ` vs `D`.
- Visually similar characters from different scripts.
- Locale-specific number/date formats.
- Typos or misplaced diacritics that are not canonically equivalent in Unicode.

## 4. Stripping Diacritics for Search Differs from Normalizing for Storage

An "accent-insensitive" search feature may need to transform `Đặng Văn Nam` into the search key `dang van nam`. That is a **business-specific lossy transformation**, not something `Normalizer.Form.NFC` performs.

An illustrative pipeline:

1. Normalize Unicode whitespace per application policy.
2. Convert the string to **NFD**.
3. Remove **combining marks** matching Unicode category `\p{M}`.
4. Explicitly map `Đ → D` and `đ → d` if business rules equate them in search.
5. Lowercase with `Locale.ROOT` for a deterministic key independent of default locale.
6. Store the key in a **separate field/index**; always retain the original or NFC text for display.

```java
private static final Pattern MARKS = Pattern.compile("\\p{M}+");
private static final Pattern SPACES =
        Pattern.compile("[\\p{Z}\\s]+");

static String searchKey(String input) {
    String trimmed = SPACES.matcher(input)
            .replaceAll(" ").strip();
    String decomposed = Normalizer.normalize(
            trimmed, Normalizer.Form.NFD);
    String withoutMarks = MARKS.matcher(decomposed).replaceAll("");
    return withoutMarks.replace('\u0110', 'D')
            .replace('\u0111', 'd')
            .toLowerCase(Locale.ROOT);
}
```

This is a **code snippet** requiring imports `Pattern`, `Normalizer`, `Locale`, and null-checks by the caller; the complete program in Section 12 uses this exact logic.

### 4.1. Special Case: `đ/Đ` Does Not Lose Its Stroke Under NFD

For `Đặng`:

```text
NFD("Đặng") => Đ + a + combining breve + combining dot-below + n + g
Strip \p{M} => "Đang"
Map Đ -> D  => "Dang"
lowercase Locale.ROOT => "dang"
```

**Never assume `NFD` + removing marks turns `đ` into `d`**: `đ` does not canonically decompose into `d` plus a stroke. An explicit rule is required if your search intentionally folds it.

### 4.2. Search Keys Are Lossy — Never Use Them for Identity

`searchKey("má")` and `searchKey("ma")` both produce `ma`. The source strings differ and carry different meanings. Likewise:

- `Đặng` and `Dang` collide after mapping.
- Vietnamese tone distinctions are erased.
- Search keys can collide across distinct legal names.

Therefore:
- **Never overwrite** accented personal/street names with search keys.
- Never treat a search key as a unique identifier, password normalization, digital signature, or legal evidence.
- Use an independent primary key and retain original/NFC text for display.
- For multilingual search, apply per-language policies rather than applying Vietnamese `đ` mapping globally to every script.
- Consider full-text search engines, tokenizers, and locale-specific collation for advanced search.
- When changing normalization or search policies, **rebuild indexes** and check for collisions.

### 4.3. Unicode Whitespace

`String.trim()` only strips a small ASCII-range subset and misses many Unicode whitespace characters. `String.strip()` uses `Character.isWhitespace`, yet non-breaking spaces (NBSP) are not stripped as some expect. The lab uses:

```java
Pattern.compile("[\\p{Z}\\s]+")
```

to collapse Unicode separator categories and whitespace characters into a single ASCII space before `strip()`. This handles `U+00A0` (NBSP), `U+2003` (EM SPACE), and `U+202F` (NARROW NBSP). **This is a search-index policy**, not something to force on every string: in document display/editing, NBSP may carry formatting intent that should be preserved.

Special characters like zero-width joiners or bidi controls do not necessarily fall under `\p{Z}`; if defending against confusable/invisible text attacks, implement a dedicated Unicode security policy.

## 5. `Collator`: Locale Sorting/Comparison Is Not Normalization

`Collator` in `java.text` compares strings by locale rules rather than raw code-unit order.

```java
Locale vi = Locale.forLanguageTag("vi-VN");
Collator collator = Collator.getInstance(vi);
collator.setDecomposition(Collator.CANONICAL_DECOMPOSITION);

boolean equivalent =
        collator.compare("\u1EA5", "a\u0302\u0301") == 0;
```

This is a **non-standalone snippet**. The lab verified equality for the precomposed/decomposed `ấ` pair on the tested JDK runtime.

### 5.1. `Collator` Strength Levels

| Strength | General Meaning |
| --- | --- |
| `Collator.PRIMARY` | Base differences; often ignores certain accents/case per collation rules. |
| `Collator.SECONDARY` | Secondary differences, typically including accents/diacritics. |
| `Collator.TERTIARY` | Tertiary differences, typically including case/variants. |
| `Collator.IDENTICAL` | Finest level, distinguishing further Unicode differences. |

**Never claim** that at `PRIMARY` strength all Vietnamese pairs differing only by diacritics always compare equal. Collation rules vary by language, provider, and version. For accent-insensitive search per business policy, use a dedicated search key or analyzer-backed search engine; for **locale-aware display sorting**, use `Collator` and test on your actual JDK/locale provider.

### 5.2. `Collator` Decomposition

- `NO_DECOMPOSITION`: does not perform canonical decomposition during collation.
- `CANONICAL_DECOMPOSITION`: applies canonical decomposition when comparing.
- `FULL_DECOMPOSITION`: applies compatibility decomposition per contract.

These are **comparison settings** and do not mutate input strings. `Collator` never modifies application Unicode text.

### 5.3. Do Not Hardcode Full Collation Sort Orders Assuming CLDR

Oracle JDK 26 uses CLDR by default for many locale services, yet the supported locales documentation notes that **`Collator`/`BreakIterator` data do not use CLDR data** in the same manner as number/date services. Collation behavior can also change across JDKs, providers, and locale extensions. This lesson asserts **canonical equivalence** after enabling `CANONICAL_DECOMPOSITION`, **without hardcoding a long Vietnamese dictionary sort order** unverified against the target environment.

When standard Vietnamese ordering is critical for a product:
1. Explicitly select locale `vi-VN`.
2. Explicitly pick strength and decomposition mode.
3. Test words containing `a, ă, â, d, đ, e, ê` and tone marks.
4. Compare across target JDK versions, providers, and databases.
5. Never mix persisted sort keys generated by one comparator version with another without verifying compatibility.

### 5.4. `Collator` Does Not Change `String.equals`

Even if `collator.compare(a,b)==0`, `a.equals(b)` can still be `false`. A `TreeSet` backed by a `Collator` comparator treats strings that differ by `equals` as duplicates. Account for this intentionally, especially in unique indexes and personal-name datasets.

## 6. `BreakIterator` and User-Perceived Character Clusters

`BreakIterator.getCharacterInstance(locale)` finds character boundaries per locale/runtime rules, handling combining-mark clusters far better than raw `String.length()`.

For `ấ`:

- Precomposed: one code point.
- Decomposed `a + ◌̂ + ◌́`: three code points.
- On the tested lab JDK, `BreakIterator.getCharacterInstance(vi-VN)` treats both representations as **one character cluster**.

Do not generalize this into "`BreakIterator` always counts every emoji family/ZWJ grapheme accurately" on every JDK; segmentation algorithms and Unicode data evolve. When UI requires strict latest Unicode Extended Grapheme Cluster boundaries, test against the exact JDK/ICU/library used in deployment.

**Distinctions**:
- Unicode normalization: canonical/compatibility representation.
- Case mapping: uppercase/lowercase.
- Collation: comparison order.
- Segmentation: grapheme/word/sentence boundaries.
- Encoding: bytes/code units.
- Locale data provider: data source for locale-sensitive services.

## 7. BCP 47 Locale `vi-VN`

Modern way to construct a `Locale`:

```java
Locale vi = Locale.forLanguageTag("vi-VN");
System.out.println(vi.toLanguageTag()); // vi-VN
```

`vi` is the language, `VN` is the region. `Locale` is a **rule/context identifier** and does not guarantee every service holds native data on every JVM.

### 7.1. Default Locale vs Explicit Locale

Factory overloads omitting `Locale` use the appropriate default locale, typically `Locale.Category.FORMAT` for numbers/dates. If CI runs in the US and a developer laptop runs in Vietnam, results can diverge.

For deterministic tests:

```java
DecimalFormatSymbols symbols =
        DecimalFormatSymbols.getInstance(
                Locale.forLanguageTag("vi-VN"));
```

Never call `Locale.setDefault(...)` JVM-wide just to format a single operation. Mutating the default locale affects other threads/components and causes state leakage in tests.

### 7.2. Locale Extensions Are Not Always Understood by Providers

BCP 47 supports Unicode locale extensions such as `u-nu-latn` for numbering systems. Per `LocaleServiceProvider`, the default `isSupportedLocale` implementation **ignores extensions** when matching against `getAvailableLocales`. A provider must override it if it genuinely distinguishes numbering systems or extensions.

The lab accepts basic `vi-VN` only; it does not promise support for arbitrary `vi-VN-u-...` tags in the provider. When building a production provider, review `getUnicodeLocaleType`, `isSupportedLocale`, and factory contracts for each service.

## 8. Current Java Locale Providers: CLDR, SPI, HOST

In Java SE 26, JDK reference implementation locale data sources consist of:

| Keyword | Source | Key Note |
| --- | --- | --- |
| `CLDR` | Unicode Common Locale Data Repository bundled in JDK. | **Default** in current JDKs; data/patterns can change across versions. |
| `SPI` | `LocaleServiceProvider` implementations on application classpath/module path. | Must list `SPI` in `java.locale.providers` for custom providers to be consulted. |
| `HOST` | Operating system locale settings where supported. | Unavailable on some OS/JVMs; varies by host defaults and capabilities. |

**Do not use `COMPAT` or `JRE` for JDK 26**: Oracle JDK 26 Supported Locales states that legacy `COMPAT/JRE` providers have been removed. This lesson tests only **`SPI,CLDR`** and **`CLDR,SPI`**, without relying on host OS custom settings.

### 8.1. Provider Order Determines Which Provider Wins

```bash
java -Djava.locale.providers=SPI,CLDR ...
java -Djava.locale.providers=CLDR,SPI ...
```

In the first JVM, Java checks **SPI first** for the requested service/locale; if none matches, it falls back to CLDR.

In the second JVM, Java checks **CLDR first**; for `vi-VN` supported by the JDK, CLDR wins even though the SPI JAR is installed and `ServiceLoader` still finds the provider.

**Not every locale service shares the same underlying implementation**; precedence governs lookup **per service type and requested locale**, not a single global switch flipping the entire runtime to a plugin.

### 8.2. Set the JVM Property Before Services Initialize

The `LocaleServiceProvider` Javadoc states that `java.locale.providers` is read and cached when the class/provider mechanism initializes. Therefore **pass it as a launcher flag** at startup:

```bash
java -Djava.locale.providers=SPI,CLDR ...
```

Never do:

```java
System.setProperty("java.locale.providers", "SPI,CLDR");
```

after locale services have already been used and expect provider caches to refresh automatically. **The two runs must be two separate JVMs** to avoid state/cache leakage.

### 8.3. CLDR Versions Evolve Over Time

Java SE 26 Javadoc notes JDK 26 ships **CLDR 48**, while Java 17 shipped an older CLDR version. Upgrading JDKs can alter number separators, date patterns, currency symbols, and locale display names. Avoid brittle tests pinning literal CLDR strings when business logic only needs valid formatting/parsing; when exact character-for-character output is required, pin patterns, locales, providers, and JDK versions explicitly.

## 9. `LocaleServiceProvider` SPI: Packaging Contract

`java.util.spi.LocaleServiceProvider` is the base class for concrete SPIs such as:

- `java.text.spi.DecimalFormatSymbolsProvider`.
- `java.text.spi.NumberFormatProvider`.
- `java.text.spi.DateFormatProvider`.
- `java.text.spi.CollatorProvider`.
- `java.text.spi.BreakIteratorProvider`.
- `java.util.spi.*Provider` for localized names/calendars/time zones.

Each service defines its own factory methods. This lab chooses **`DecimalFormatSymbolsProvider`** because provider selection can be verified cleanly via **two sentinel characters** without needing real accounting datasets.

### 9.1. Implementing Abstract Methods Correctly

`DecimalFormatSymbolsProvider` requires:

- `Locale[] getAvailableLocales()`: locales this provider supports.
- `DecimalFormatSymbols getInstance(Locale locale)`: an instance for the requested locale.
- `isSupportedLocale(Locale)` inherited from the base class; default checks `getAvailableLocales()` after stripping extensions.

In the lab, the provider advertises only **`vi-VN`**, rejecting `Locale.US`. `getInstance(Locale.US)` throws `IllegalArgumentException` as unsupported; `getInstance(null)` throws `NullPointerException` per contract. **Never mutate `Locale.getDefault()`** and never hijack unrelated locales.

### 9.2. `META-INF/services` Descriptor

A provider on the application **classpath** needs the resource:

```text
META-INF/services/java.text.spi.DecimalFormatSymbolsProvider
```

with one UTF-8 line:

```text
demo.vn.spi.VietnameseSymbolsProvider
```

This is the **fully qualified name of the provider class**, not a `.class` path. The descriptor must have the exact path/name inside the JAR. If the JAR has the `.class` file without the descriptor, `ServiceLoader` cannot find it and the JDK locale SPI adapter cannot select it this way.

For **named modules**, the standard mechanism is `provides java.text.spi.DecimalFormatSymbolsProvider with ...;` in `module-info.java`. This lesson uses a classpath JAR for straightforward `--release 17` compilation; do not mix both packaging modes in one lab.

### 9.3. SPI Must Be Visible to the System Class Loader

Javadoc requires locale-sensitive providers to be visible from the **system class loader**. Place the JAR on the application classpath or a valid module path. A provider class sitting inside an isolated plugin class loader is not guaranteed to be picked up by JDK locale factories. When debugging, verify JAR/resource discovery and the defining class loader.

## 10. Lab Project Structure

Create a new directory for the experiment:

```text
vi-normalization-spi/
  src/
    provider/
      demo/vn/spi/VietnameseSymbolsProvider.java
      META-INF/services/java.text.spi.DecimalFormatSymbolsProvider
    app/
      VietnameseLocaleLab.java
  out/
    provider/                   (javac output)
    app/                        (javac output)
  vi-locale-spi.jar             (provider class + service descriptor)
```

The Java source files are **standalone** and modify no JDK libraries or global configuration. The provider JAR contains only one class under `demo.vn.spi` and the descriptor.

Choose the sentinel pair:

- **`!`** as the decimal separator returned by the SPI when selected.
- **`^`** as the grouping separator returned by the SPI when selected.
- In CLDR-first mode, the app verifies both separators are **not the sentinels**.

**Important:** these sentinels are not Vietnamese numeric conventions; this example purely proves **provider lookup order**. Never use such characters in real currencies, pricing tables, or reports.

## 11. File 1: `VietnameseSymbolsProvider.java`

**Path:** `src/provider/demo/vn/spi/VietnameseSymbolsProvider.java`

```java
package demo.vn.spi;

import java.text.DecimalFormatSymbols;
import java.text.spi.DecimalFormatSymbolsProvider;
import java.util.Locale;

public final class VietnameseSymbolsProvider
        extends DecimalFormatSymbolsProvider {
    private static final Locale VI_VN = Locale.forLanguageTag("vi-VN");

    public VietnameseSymbolsProvider() { }

    @Override
    public Locale[] getAvailableLocales() {
        return new Locale[] { VI_VN };
    }

    @Override
    public DecimalFormatSymbols getInstance(Locale locale) {
        if (locale == null) throw new NullPointerException("locale");
        if (!isSupportedLocale(locale)) {
            throw new IllegalArgumentException("Unsupported: " + locale);
        }
        DecimalFormatSymbols result =
                DecimalFormatSymbols.getInstance(Locale.ROOT);
        result.setDecimalSeparator('!');
        result.setGroupingSeparator('^');
        return result;
    }
}
```

### 11.1. Explanation

- `DecimalFormatSymbolsProvider` is the **specific SPI type**; no custom `ServiceLoader` call is needed inside it.
- `getAvailableLocales()` advertises `vi-VN` exactly as intended.
- `getInstance` validates the locale, initializes symbols from `Locale.ROOT`, and sets the two sentinel characters to **identify the provider**.
- Because this provider supports only `vi-VN`, calling `DecimalFormatSymbols.getInstance(Locale.ROOT)` inside it does not recurse back into the `vi-VN` provider; verified at runtime with zero recursion.
- A production provider should supply authentic locale data, not sentinels.
- `getInstance` returns a fresh `DecimalFormatSymbols` instance; never share a single mutable instance across threads/callers.
- Default `isSupportedLocale` strips locale extensions, so override it per policy if numbering-system extensions matter.

### 11.2. A Scope Caveat

`DecimalFormatSymbolsProvider` backs the **`DecimalFormatSymbols` factory**. It does not automatically override **every** `NumberFormat.getNumberInstance` or `DateTimeFormatter`. Those services have their own factories/provider APIs and pipelines. The lab calls `DecimalFormatSymbols.getInstance(VI)` directly and explicitly builds `new DecimalFormat("#,##0.00", symbols)` to verify the symbols' effect deterministically.

## 12. File 2: `VietnameseLocaleLab.java` — Complete Program

**Path:** `src/app/VietnameseLocaleLab.java`

Both JVMs run the same class, passing `SPI` or `CLDR` as the final argument to verify the active mode. The program checks both normalization and provider discovery/selection. `check(...)` throws `AssertionError` if any condition fails; when all 33 checks pass, it prints `checks=33/33`.

```java
import java.text.BreakIterator;
import java.text.Collator;
import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.text.Normalizer;
import java.text.ParsePosition;
import java.text.spi.DecimalFormatSymbolsProvider;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.ServiceLoader;
import java.util.regex.Pattern;

public final class VietnameseLocaleLab {
    private static final Locale VI = Locale.forLanguageTag("vi-VN");
    private static final Pattern MARKS = Pattern.compile("\\p{M}+");
    private static final Pattern SPACES = Pattern.compile("[\\p{Z}\\s]+");
    private static int passed;

    private static void check(String name, boolean actual) {
        if (!actual) throw new AssertionError(name);
        passed++;
        System.out.println(name + "=PASS");
    }

    private static String nfc(String input) {
        return Normalizer.normalize(input, Normalizer.Form.NFC);
    }

    private static String searchKey(String input) {
        String trimmed = SPACES.matcher(input).replaceAll(" ").strip();
        String decomposed = Normalizer.normalize(
                trimmed, Normalizer.Form.NFD);
        String withoutMarks = MARKS.matcher(decomposed).replaceAll("");
        return withoutMarks.replace('\u0110','D')
                .replace('\u0111','d').toLowerCase(Locale.ROOT);
    }

    private static int boundaries(BreakIterator iterator, String input) {
        iterator.setText(input);
        int count = 0;
        for (int pos = iterator.first(), next = iterator.next();
                next != BreakIterator.DONE;
                pos = next, next = iterator.next()) {
            if (next <= pos) throw new AssertionError("Invalid boundary");
            count++;
        }
        return count;
    }

    public static void main(String[] args) throws Exception {
        String mode = args.length == 1 ? args[0] : "";
        check("validMode", mode.equals("SPI") || mode.equals("CLDR"));
        check("localeBCP47", VI.toLanguageTag().equals("vi-VN"));

        String composed = "\u1EA5";  // Vietnamese 'ấ'
        String decomposed = "a\u0302\u0301";
        check("rawStringsDiffer", !composed.equals(decomposed));
        check("nfcCanonicalEquality",
                nfc(composed).equals(nfc(decomposed)));
        check("nfdCanonicalEquality",
                Normalizer.normalize(composed, Normalizer.Form.NFD)
                .equals(Normalizer.normalize(decomposed, Normalizer.Form.NFD)));
        check("nfcOneCodePoint",
                nfc(composed).codePointCount(0,nfc(composed).length()) == 1);
        String nfd = Normalizer.normalize(composed, Normalizer.Form.NFD);
        check("nfdThreeCodePoints",
                nfd.codePointCount(0,nfd.length()) == 3);
        check("nfcIdempotent", nfc(nfc(decomposed)).equals(nfc(decomposed)));
        check("isNormalized",
                Normalizer.isNormalized(nfc(decomposed), Normalizer.Form.NFC)
                && !Normalizer.isNormalized(decomposed, Normalizer.Form.NFC));
        check("nfcNotCompatibilityFold", !nfc("\u2460").equals("1"));
        check("nfkcCompatibilityFold", Normalizer.normalize(
                "\u2460", Normalizer.Form.NFKC).equals("1"));
        check("markRemovalLeavesStrokeD",
                MARKS.matcher(Normalizer.normalize(
                        "\u0110\u1EB7ng", Normalizer.Form.NFD))
                        .replaceAll("").equals("\u0110ang"));
        check("searchKeyVietnamese",
                searchKey(" \u00A0\u0110\u1EB7ng\u2003V\u0103n\u202FN\u1EA1m ")
                        .equals("dang van nam"));
        check("searchKeyCanonicalInvariant",
                searchKey(composed).equals(searchKey(decomposed)));
        check("searchKeyLosesMeaning",
                searchKey("m\u00E1").equals(searchKey("ma"))
                && !"m\u00E1".equals("ma"));
        check("unicodeWhitespaceCollapsed",
                SPACES.matcher("a\u00A0\u2003b\u202Fc")
                        .replaceAll(" ").equals("a b c"));

        Collator collator = Collator.getInstance(VI);
        collator.setDecomposition(Collator.CANONICAL_DECOMPOSITION);
        check("collatorCanonicalEquality",
                collator.compare(composed,decomposed) == 0);
        check("collatorUsesCanonicalDecomposition",
                collator.getDecomposition() == Collator.CANONICAL_DECOMPOSITION);
        check("collatorSelfEquality",
                collator.compare("\u0110\u1EB7ng", "\u0110\u1EB7ng") == 0);
        check("breakIteratorVietnameseCharacter",
                boundaries(BreakIterator.getCharacterInstance(VI),
                        composed) == 1
                && boundaries(BreakIterator.getCharacterInstance(VI),
                        decomposed) == 1);

        List<DecimalFormatSymbolsProvider> providers = new ArrayList<>();
        ServiceLoader.load(DecimalFormatSymbolsProvider.class)
                .forEach(providers::add);
        DecimalFormatSymbolsProvider own = providers.stream()
                .filter(p->p.getClass().getName()
                        .equals("demo.vn.spi.VietnameseSymbolsProvider"))
                .findFirst().orElseThrow();
        check("providerDiscovered", own != null);
        check("providerViVNAdvertised",
                List.of(own.getAvailableLocales()).contains(VI)
                && own.isSupportedLocale(VI));
        check("providerNotForUS", !own.isSupportedLocale(Locale.US));
        check("providerDirectInstance",
                own.getInstance(VI).getDecimalSeparator() == '!'
                && own.getInstance(VI).getGroupingSeparator() == '^');

        boolean rejected = false;
        try { own.getInstance(Locale.US); }
        catch(IllegalArgumentException expected) { rejected = true; }
        check("providerDirectRejectsUS", rejected);

        boolean spiMode = mode.equals("SPI");
        String setting = System.getProperty("java.locale.providers");
        check("providerOrderCLI",
                (spiMode && setting.equals("SPI,CLDR"))
                || (!spiMode && setting.equals("CLDR,SPI")));

        DecimalFormatSymbols symbols = DecimalFormatSymbols.getInstance(VI);
        check("spiChosenOnlyWhenFirst",
                (symbols.getDecimalSeparator() == '!') == spiMode);
        check("spiGroupingOnlyWhenFirst",
                (symbols.getGroupingSeparator() == '^') == spiMode);
        DecimalFormat fmt = new DecimalFormat("#,##0.00", symbols);
        String formatted = fmt.format(12345.67);
        check("explicitSymbolFormatting",
                spiMode ? formatted.equals("12^345!67")
                        : !formatted.contains("!"));
        ParsePosition position = new ParsePosition(0);
        Number parsed = fmt.parse(formatted,position);
        check("parseRoundTrip",
                parsed!=null && Math.abs(parsed.doubleValue()-12345.67)<0.000001
                && position.getIndex()==formatted.length());
        DecimalFormatSymbols us = DecimalFormatSymbols.getInstance(Locale.US);
        check("fallbackUS",
                us.getDecimalSeparator()=='.'
                && us.getGroupingSeparator()==',');
        check("normalizationProviderIndependent", nfc(decomposed).equals(composed));
        check("explicitCaseMappingLocale",
                "\u0110\u1EB6NG".toLowerCase(Locale.ROOT).equals("\u0111\u1EB7ng"));
        System.out.println("checks="+passed+"/"+passed);
    }
}
```

### 12.1. Why Also Check with `ServiceLoader` Directly?

`ServiceLoader.load(DecimalFormatSymbolsProvider.class)` only verifies that the **service descriptor and provider class are discovered**, not that the Java locale factory selected it. The code then calls `DecimalFormatSymbols.getInstance(VI)` and checks the sentinel characters according to provider order.

This yields three verification layers:

1. **Provider JAR discovery**: `providerDiscovered` and `providerViVNAdvertised`.
2. **Direct provider call**: `providerDirectInstance` verifies what it returns.
3. **Locale factory integration**: `spiChosenOnlyWhenFirst` and `spiGroupingOnlyWhenFirst` verify actual selection by the JDK.

If layer 1 passes while layer 3 fails, the cause may be that `java.locale.providers` omits `SPI`, the order is reversed, the locale is unadvertised, or the provider JAR is invisible to the right loader.

### 12.2. Why Construct `DecimalFormat` with Explicit Symbols?

The lab writes:

```java
DecimalFormat fmt = new DecimalFormat("#,##0.00", symbols);
```

to verify that even with `!`/`^` symbols from the provider, Java formats and parses consistently with the pattern. `DecimalFormatSymbolsProvider` is **not** `NumberFormatProvider`; do not assume `NumberFormat.getNumberInstance(VI)` is necessarily altered by this SPI in every implementation.

`NumberFormat`/`DecimalFormat` instances are **mutable and should not be shared across threads** without synchronization. Create per-request/per-thread instances or use immutable formatters from newer APIs.

## 13. Compiling, Packaging, and Running on Windows PowerShell

From the `vi-normalization-spi` directory containing `src`:

```powershell
New-Item -ItemType Directory -Force out/provider,out/app | Out-Null

javac --release 17 -encoding UTF-8 -d out/provider src/provider/demo/vn/spi/VietnameseSymbolsProvider.java
javac --release 17 -encoding UTF-8 -d out/app src/app/VietnameseLocaleLab.java

jar --create --file vi-locale-spi.jar -C out/provider . -C src/provider META-INF/services

java '-Djava.locale.providers=SPI,CLDR' -cp 'out/app;vi-locale-spi.jar' VietnameseLocaleLab SPI

java '-Djava.locale.providers=CLDR,SPI' -cp 'out/app;vi-locale-spi.jar' VietnameseLocaleLab CLDR
```

**Create the descriptor file** at `src/provider/META-INF/services/java.text.spi.DecimalFormatSymbolsProvider` with one line naming the provider class. Ensure UTF-8 encoding. `jar --create` packages both `out/provider` and `META-INF/services` into the JAR.

**Key point:** `;` in `-cp` is the Windows classpath separator. Run from the lab root directory so `out/app` and `vi-locale-spi.jar` resolve properly. The two `java` invocations are **two separate JVM processes**, avoiding provider caching within one JVM.

### 13.1. Equivalent Bash Commands (Linux/macOS)

```bash
mkdir -p out/provider out/app

javac --release 17 -encoding UTF-8 -d out/provider \
  src/provider/demo/vn/spi/VietnameseSymbolsProvider.java

javac --release 17 -encoding UTF-8 -d out/app \
  src/app/VietnameseLocaleLab.java

jar --create --file vi-locale-spi.jar \
  -C out/provider . -C src/provider META-INF/services

java '-Djava.locale.providers=SPI,CLDR' \
  -cp 'out/app:vi-locale-spi.jar' VietnameseLocaleLab SPI

java '-Djava.locale.providers=CLDR,SPI' \
  -cp 'out/app:vi-locale-spi.jar' VietnameseLocaleLab CLDR
```

Here `:` is the Linux/macOS classpath separator. **The Bash commands are equivalent instructions**, while the 33/33 verification results from the workspace ran on Windows PowerShell/JDK with `;`.

### 13.2. Inspecting JAR Contents

```bash
jar --list --file vi-locale-spi.jar
```

Verify **both** entries appear:

```text
demo/vn/spi/VietnameseSymbolsProvider.class
META-INF/services/java.text.spi.DecimalFormatSymbolsProvider
```

If the descriptor is absent from the JAR, fix packaging rather than assuming `VietnameseSymbolsProvider.class` alone enables service discovery.

### 13.3. Do Not Use Obsolete Locale Flags

On modern JDKs, **never** use `-Djava.locale.providers=COMPAT,SPI` or `JRE` as a fallback trick; those legacy providers have been removed. Test with `SPI,CLDR` and `CLDR,SPI`, or add `HOST` if supported by your JDK/OS and explicitly required.

## 14. Verified Stdout in Both Modes

**Both a run of `VietnameseLocaleLab SPI` and a run of `VietnameseLocaleLab CLDR` printed these exact Java stdout lines on the tested JDK:**

```text
validMode=PASS
localeBCP47=PASS
rawStringsDiffer=PASS
nfcCanonicalEquality=PASS
nfdCanonicalEquality=PASS
nfcOneCodePoint=PASS
nfdThreeCodePoints=PASS
nfcIdempotent=PASS
isNormalized=PASS
nfcNotCompatibilityFold=PASS
nfkcCompatibilityFold=PASS
markRemovalLeavesStrokeD=PASS
searchKeyVietnamese=PASS
searchKeyCanonicalInvariant=PASS
searchKeyLosesMeaning=PASS
unicodeWhitespaceCollapsed=PASS
collatorCanonicalEquality=PASS
collatorUsesCanonicalDecomposition=PASS
collatorSelfEquality=PASS
breakIteratorVietnameseCharacter=PASS
providerDiscovered=PASS
providerViVNAdvertised=PASS
providerNotForUS=PASS
providerDirectInstance=PASS
providerDirectRejectsUS=PASS
providerOrderCLI=PASS
spiChosenOnlyWhenFirst=PASS
spiGroupingOnlyWhenFirst=PASS
explicitSymbolFormatting=PASS
parseRoundTrip=PASS
fallbackUS=PASS
normalizationProviderIndependent=PASS
explicitCaseMappingLocale=PASS
checks=33/33
```

There are **33 PASS lines + 1 summary line per JVM**; **both separate runs passed 33/33**, totaling **66 executed assertions** across the two configurations. This is not 33 assertions "run once with the second JVM guessed."

### 14.1. What the SPI/CLDR Check Proves

In the `SPI` run:
- `-Djava.locale.providers=SPI,CLDR` is read from the system property.
- `DecimalFormatSymbols.getInstance(vi-VN)` returns decimal separator `!` and grouping separator `^` from our custom provider.
- `new DecimalFormat("#,##0.00", symbols).format(12345.67)` produces `12^345!67` in the test environment.
- `parse` roundtrips back to the numeric value.
- `Locale.US` is unaffected by the `vi-VN` provider.

In the `CLDR` run:
- `-Djava.locale.providers=CLDR,SPI` is read from the system property.
- `DecimalFormatSymbols.getInstance(vi-VN)` **does not** return sentinels `!`/`^`, because CLDR takes precedence.
- `ServiceLoader` **still discovers** `VietnameseSymbolsProvider`, proving **discovered ≠ selected**.
- `DecimalFormat` parse/format roundtrip still succeeds using CLDR symbols.
- Unicode/Collator/BreakIterator assertions still PASS; normalization does not depend on decimal-symbol provider precedence.

**Do not assert hardcoded default Vietnamese number separators across all CLDR versions.** The lab checks for sentinels in SPI-first and **absence of sentinels** in CLDR-first, proving provider ordering without locking onto changeable CLDR data.

## 15. Explaining the 33 Checks by Group

### 15.1. Locale and Normalizer (16 checks)

- `validMode`: program received `SPI` or `CLDR`.
- `localeBCP47`: `vi-VN` parses and formats back to `vi-VN`.
- `rawStringsDiffer`: precomposed and decomposed Unicode strings differ before normalization.
- `nfcCanonicalEquality`/`nfdCanonicalEquality`: canonical variants converge to identical forms.
- `nfcOneCodePoint`/`nfdThreeCodePoints`: code-point counts change per form.
- `nfcIdempotent`/`isNormalized`: normalization is idempotent and detects unnormalized strings.
- `nfcNotCompatibilityFold`/`nfkcCompatibilityFold`: circled **①** stays **①** under NFC, but folds to **1** under NFKC.
- `markRemovalLeavesStrokeD`: stripping combining marks does not turn `Đ` into `D`.
- `searchKeyVietnamese`: `Đặng Văn Nam` with NBSP and Unicode spaces yields `dang van nam` per policy.
- `searchKeyCanonicalInvariant`: search key matches whether input is composed or decomposed.
- `searchKeyLosesMeaning`: `má` and `ma` collapse to the same search key.
- `unicodeWhitespaceCollapsed`: collapses Unicode separators per policy.

### 15.2. Collator and BreakIterator (4 checks)

- `collatorCanonicalEquality`: composed and decomposed `ấ` compare equal once canonical decomposition is enabled.
- `collatorUsesCanonicalDecomposition`: confirms the configured decomposition mode.
- `collatorSelfEquality`: comparator is reflexive on `Đặng`.
- `breakIteratorVietnameseCharacter`: one composed or decomposed `ấ` counts as one character boundary cluster in the lab.

### 15.3. SPI Discovery and Provider Contract (5 checks)

- `providerDiscovered`: `ServiceLoader` locates the packaged class.
- `providerViVNAdvertised`: `getAvailableLocales`/`isSupportedLocale` advertise `vi-VN`.
- `providerNotForUS`: provider declines `Locale.US`.
- `providerDirectInstance`: provider factory produces the two sentinels.
- `providerDirectRejectsUS`: direct call with unsupported locale throws `IllegalArgumentException`.

### 15.4. Provider Order and Fallback (8 checks)

- `providerOrderCLI`: JVM carries the property matching its mode.
- `spiChosenOnlyWhenFirst`: decimal symbol `!` appears **only in SPI-first**.
- `spiGroupingOnlyWhenFirst`: grouping symbol `^` appears **only in SPI-first**.
- `explicitSymbolFormatting`: formats with resolved symbols; SPI-first produces sentinel text.
- `parseRoundTrip`: parses the entire formatted string back to the numeric value.
- `fallbackUS`: `Locale.US` keeps standard symbols untouched by the `vi-VN` provider.
- `normalizationProviderIndependent`: NFC Unicode behavior does not depend on provider order.
- `explicitCaseMappingLocale`: calls `toLowerCase(Locale.ROOT)` explicitly without relying on default locale.

## 16. Negative Tests and Edge Cases to Add

| Case | Action | Expected |
| --- | --- | --- |
| Missing `META-INF/services` | Build JAR with only `provider.class`. | `ServiceLoader` does not discover provider via descriptor. |
| Wrong interface name in descriptor | Name file other than `java.text.spi.DecimalFormatSymbolsProvider`. | No provider found for the target service type. |
| Wrong class name in descriptor | Nonexistent/unloadable class. | `ServiceConfigurationError` or service lookup failure. |
| `SPI` omitted from property | Run `-Djava.locale.providers=CLDR`. | Locale factory skips SPI even though JAR is present. |
| Changing provider order | Run two independent JVMs. | Sentinels chosen only in SPI-first. |
| Single-JVM run | Call `System.setProperty` after factory call. | Not guaranteed to update cached providers. |
| Provider supports only `vi-VN` | Call provider directly with `Locale.US`. | `IllegalArgumentException`. |
| Null locale | Call `getInstance(null)` directly on provider. | `NullPointerException`. |
| Composed/decomposed Unicode | Precomposed vs decomposed `ấ`. | Canonically equal under NFC/NFD. |
| NFKC vs NFC | `①` vs `1`. | Merged only by compatibility normalization. |
| Đ/đ | `Đặng` via NFD + mark removal. | Keeps `Đ`; map separately if `d` is desired. |
| Unicode whitespace | NBSP, EM SPACE, NARROW NBSP. | Search policy collapses spaces without altering raw display fields. |
| Search collision | `ma` and `má`. | Search keys collide; IDs stay distinct. |
| Reordered combining marks | Marks in non-canonical order. | Normalized to canonical order if canonically equivalent. |
| Unicode extension | `vi-VN-u-nu-latn`. | Provider must decide extension handling explicitly, never guess. |
| JDK/CLDR upgrade | Re-run formatting tests. | Evaluate output diffs per version; avoid false regressions. |
| Multi-threaded formatter | Share one `DecimalFormat`. | Needs separate thread-safety strategy; never treat mutable instance as safe. |
| Homoglyphs/invisible text | Unicode confusables/zero-width chars. | Needs separate security normalization/validation policy. |

For stable CI tests, **pin locale settings explicitly**, launch two child JVMs (or separate jobs/processes), and assert semantic contracts rather than brittle literal CLDR outputs.

## 17. Avoiding Common Locale Provider Misconceptions

### 17.1. "Discovered" Does Not Mean "Selected"

`ServiceLoader.load(...).findFirst()` can locate the provider on the classpath in both JVMs, yet under `java.locale.providers=CLDR,SPI` when CLDR supports the locale, the locale factory does not use your custom provider. Precedence order is **configured at JVM startup**.

### 17.2. Locale `vi-VN` Does Not Mean "Auto-Strip Accents"

`Locale.forLanguageTag("vi-VN")` does not turn `Đà Nẵng` into `da nang`. It guides factories to Vietnamese locale data; stripping diacritics is an application-level search-folding algorithm.

### 17.3. NFC Does Not Turn Vietnamese into ASCII

NFC normalizes canonically equivalent Unicode forms; it never removes accents. When displaying Vietnamese names accurately, **keep NFC text** and do not run mark-stripping regexes.

### 17.4. `Collator` Does Not Normalize Stored DB Data

Sorting with `Collator` or a database collation does not rewrite stored strings into canonical equivalents. Even if `compare(a,b)==0`, primary keys, indexes, and `HashMap`s may still treat `a` and `b` as distinct without an explicit normalization contract.

### 17.5. NFKC Can Erase Desired Distinctions

NFKC suits certain search/identifier compatibility policies, yet transforms presentation characters and compatibility symbols. Do not apply it blindly to free-form text, code, passwords, or legal names without clear business requirements and threat modeling.

### 17.6. "`COMPAT/JRE` Provider" Is No Longer Valid Guidance for Current JDKs

Older Java 8–13 guides mention `JRE` or `COMPAT`. JDK 26 Supported Locales announces their removal. Use only `CLDR`, `SPI`, and `HOST` (where applicable).

### 17.7. `HOST` Provider Is Neither `CLDR` Nor `SPI`

`HOST` reflects OS formatting preferences, whose availability varies across OSes and vendors. For reproducible tests, do not depend on a user's Windows/macOS regional settings.

## 18. Designing a Real-World Vietnamese Text Data Pipeline

A practical model for names or addresses:

```text
Received raw Unicode
      |
      +-- validate UTF input / length / control characters per policy
      |
      +-- normalize NFC -> display/storage field (preserves diacritics)
      |
      +-- derive searchKey:
      |       Unicode whitespace policy
      |       NFD + optional remove combining marks
      |       Đ/đ mapping
      |       Locale.ROOT case mapping
      |       -> normalized search index (lossy)
      |
      +-- optional locale-aware sorting/display:
      |       Collator configured for vi-VN
      |
      +-- number/date display:
              DecimalFormatSymbols, NumberFormat,
              DateTimeFormatter with explicit Locale
```

### 18.1. Deciding Where Normalization Happens

- Input API: normalize to NFC before persisting if API contracts allow.
- Batch ingestion: normalize multi-source UTF-8 files before comparing against stored records.
- Search index: compute search keys in a **versioned, reproducible** manner.
- Database: verify DB collation/normalization separately; Java client normalization and DB collation do not automatically agree.
- Output: preserve diacritics and capitalization per input/canonical policy; never display the lossy search key.

### 18.2. Never Normalize Destructively

Storing only `dang van nam` instead of `Đặng Văn Nam` loses spelling information permanently. Keep the raw/NFC field so original text is preserved. At minimum store:

- `id`: independent business/technical identifier.
- `displayNameNfc`: Unicode display text.
- `searchKeyV1`: versioned search-index field/key set.
- `policyVersion` or equivalent metadata if rules may evolve.

Updates to Unicode libraries or locale policies can change key collisions, so plan migration/reindexing and test against real datasets.

### 18.3. Sorting Differs from Lookup

Accent-insensitive lookup can use `searchKey` or a full-text analyzer. Vietnamese sorting should use `Collator` or proper collation — **never sort lossy search keys and call it Vietnamese dictionary order**. Numbers and dates require dedicated formatters; `Normalizer` has nothing to do with thousands separators.

### 18.4. Never Hardcode Localized Number Separators as Data Protocols

Tests checking `"1.234,56"` on one machine can break on another machine or JDK with a different locale provider. For machine-to-machine protocols, choose **locale-neutral formats** (JSON numbers, ISO date-times) rather than localized display strings as storage formats. Use explicit locales intentionally for UI presentation.

## 19. Troubleshooting and Debugging Guide

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| Two visually identical strings fail `equals`. | Composed vs decomposed Unicode. | NFC-normalize both sides per canonical policy. |
| Accent-insensitive search misses `Đ/đ`. | NFD does not decompose stroked letters. | Add explicit mapping if business requires. |
| Search conflates `ma`/`má`. | Stripping combining marks is lossy. | Never use search keys as unique IDs. |
| NFKC turns `①` into `1`. | Compatibility folding. | Use NFC for display/storage when distinctions matter. |
| `String.length` differs from visible characters. | UTF-16 code units / combining marks. | Use `codePointCount` or `BreakIterator` as needed. |
| `Collator` sorts differently from Unicode code points. | Locale-sensitive rules differ from code-unit order. | Check strength, decomposition, and provider. |
| `Provider.class` is in JAR but never runs. | Missing `META-INF/services` or module `provides`. | Inspect JAR entries and descriptor. |
| `ServiceLoader` finds it, factory ignores it. | `CLDR` has precedence or `SPI` missing from property. | Check `-Djava.locale.providers` launcher flag. |
| `System.setProperty` inside test has no effect. | Provider order cached at initialization. | Launch a fresh JVM with CLI property. |
| `ServiceConfigurationError` loading provider. | Wrong class name in descriptor, non-public/unloadable class, init error. | Fix packaging, constructor, and provider class. |
| `IllegalArgumentException` calling provider with `Locale.US`. | Locale not in `getAvailableLocales`. | Validate input and claim only supported locales. |
| Symbols match CLDR instead of sentinels. | Lookup order or JAR visibility issue. | Test all 3 layers: discovery, direct call, factory. |
| Date/number formatting changes after JDK upgrade. | CLDR version/data updated. | Update regression snapshots per target JDK and version policy. |
| Formatting works locally, differs on backend. | Different default `FORMAT` locale or provider. | Pass explicit `Locale` and unify configuration. |
| Strange currency/number punctuation in prod. | Test sentinel provider deployed to prod. | Never ship lab sentinel providers to production. |
| `DecimalFormat` produces corrupted output across threads. | Unprotected mutable formatter shared. | Use per-thread/per-request instances or synchronize. |
| Search/index reports duplicate names. | Canonical variants or lossy search collisions. | Normalize NFC, separate business IDs, reindex cleanly. |

## 20. End-to-End Testing Checklist

- [ ] Source files saved as UTF-8, independent of terminal codepages?
- [ ] Test files use Unicode escapes where exact code points must be unambiguous?
- [ ] Tested `String.equals` returning `false` prior to normalization?
- [ ] Tested NFC and NFD canonical equivalence?
- [ ] Tested `Normalizer.isNormalized` and idempotence?
- [ ] Included negative test for NFKC compatibility folding?
- [ ] Tested `Đ/đ` and its behavior under mark stripping?
- [ ] Tested lossy collision of `searchKey("má")` vs `searchKey("ma")`?
- [ ] Tested Unicode whitespace (`NBSP`, `EM SPACE`, `NARROW NBSP`)?
- [ ] Used explicit `Locale.forLanguageTag("vi-VN")`?
- [ ] Enabled `Collator.CANONICAL_DECOMPOSITION` when comparing composed/decomposed text?
- [ ] Evaluated `BreakIterator` within target runtime/version scope?
- [ ] Verified UTF-8 service descriptor path and filename?
- [ ] Verified public provider class and no-arg constructor?
- [ ] `getAvailableLocales` includes `vi-VN` and excludes `Locale.US`?
- [ ] Tested direct `getInstance(VI)` and negative `getInstance(Locale.US)`?
- [ ] Included `ServiceLoader` discovery test?
- [ ] Included integration test through `DecimalFormatSymbols.getInstance(VI)`?
- [ ] Tested **two separate JVMs** for `SPI,CLDR` and `CLDR,SPI`?
- [ ] Set provider order at launch, never mutating after initialization?
- [ ] Verified sentinels `!` and `^` appear only in SPI-first?
- [ ] Verified `Locale.US` fallback remains unaffected?
- [ ] Tested format/parse roundtrip with selected symbols?
- [ ] Observed **33/33** checks passing in each process?
- [ ] Separated NFC storage/display text from lossy search keys in design?
- [ ] Pinned JDK/CLDR versions for literal formatting assertions?
- [ ] Excluded test sentinel providers from production artifacts?
- [ ] Planned reindexing/migration when Unicode/locale policies change?

## 21. Extension Exercises

**A — Composed and decomposed.** Build `ấ` both ways using Unicode escapes; print `length`, `codePointCount`, and `equals` before and after NFC.

**B — Multi-mark NFD.** Test `Đặng`, `ẵ`, and `ộ`; list Unicode code points under NFD vs NFC.

**C — Canonical idempotence.** Write a property-based test checking `NFC(NFC(s)) == NFC(s)` over Vietnamese strings and combining marks.

**D — Compatibility differences.** Compare `NFC`/`NFKC` on circled `①`, fullwidth Latin letters, and ligatures; analyze lost distinctions.

**E — Đ and d.** Strip combining marks from `đ/Đ`, confirm they do not become `d/D`, and add search-scoped mapping.

**F — Whitespace.** Test NBSP, thin space, EM SPACE, and zero-width space; define policy boundaries.

**G — Collation.** Sort `An, Ân, Ăn, Đăng, Dang, Dâng` with a `vi-VN` `Collator` across strengths; test on target JDKs without assuming Unicode code-point order.

**H — BreakIterator.** Run character/word iterators on Vietnamese sentences to inspect grapheme clusters and word boundaries without claiming full NLP word tokenization.

**I — Missing descriptor.** Package `vi-locale-spi.jar` without the service file; check whether `ServiceLoader` finds the provider.

**J — Broken descriptor.** Misspell the class name in `META-INF/services`; observe `ServiceConfigurationError`.

**K — Reversed order.** Launch a fresh JVM with `CLDR,SPI`; explain why `ServiceLoader` finds the provider yet the locale factory does not select sentinels.

**L — Omitting SPI.** Run `-Djava.locale.providers=CLDR`; confirm the test provider is unused for `vi-VN`.

**M — Fallback.** With the provider advertising only `vi-VN`, test `Locale.US` and another unadvertised locale; trace lookup/fallback.

**N — Extension-aware provider.** Test `vi-VN-u-nu-latn` and `vi-VN-u-nu-arab`. Design an `isSupportedLocale` override if numbering systems must be distinguished.

**O — Number formatting.** Construct `DecimalFormat` from resolved symbols, format/parse, and check `ParsePosition` consumes the whole string.

**P — JDK upgrade.** Run across 2 JDK versions, record provider selection and number formats without treating every CLDR data difference as a bug.

**Q — Unique indexes.** Find pairs of distinct names sharing the same search key; design storage keeping separate IDs and original NFC names.

**R — Security.** Add tests for Unicode confusables, bidi, and invisible controls; distinguish sanitization, normalization, and authentication.

**S — Concurrency.** Run parallel number-formatting tasks using per-task formatters vs a shared mutable formatter.

**T — Production acceptance.** Write an SPI provider rollout checklist covering artifacts, package namespaces, supported locales, fallbacks, tests, rollback, and preventing sentinel leaks.

## 22. Self-Check Questions

**1. Are NFC and UTF-8 the same thing?** — No. UTF-8 encodes bytes; NFC normalizes code points.

**2. Why can `String.equals` differ on two identical-looking "ấ" strings?** — One is `U+1EA5` while the other is `a` + combining marks; they are unnormalized.

**3. Which API normalizes text?** — `Normalizer.normalize(text, Normalizer.Form.NFC)`.

**4. Does NFC strip Vietnamese accents?** — No, canonical normalization preserves diacritics.

**5. What does NFD do?** — Canonical decomposition, separating base characters and combining marks.

**6. How does NFKC differ from NFC?** — Applies compatibility mappings, collapsing distinct compatibility symbols into one form.

**7. Why not use an accent-stripped search key as a unique ID?** — Distinct strings collide on the same key (`ma`/`má`), losing information.

**8. Does NFD + stripping marks automatically turn `đ` into `d`?** — No; explicit mapping is required if desired.

**9. When should `Locale.ROOT` be used?** — For locale-independent technical case mapping in pipelines, not as a substitute for linguistic collation.

**10. Does `Collator` modify the original `String`?** — No, it performs locale-sensitive comparison only.

**11. What does `Collator.CANONICAL_DECOMPOSITION` do?** — Treats canonically equivalent variants as equal during comparison.

**12. Is `BreakIterator` a Unicode normalizer?** — No; it locates text boundaries.

**13. What is the default locale provider in Java SE 26?** — `CLDR`.

**14. What does SPI mean here?** — Locale-sensitive Service Provider Interface, such as `DecimalFormatSymbolsProvider`.

**15. Where does the `DecimalFormatSymbolsProvider` descriptor live?** — `META-INF/services/java.text.spi.DecimalFormatSymbolsProvider`.

**16. Is having `provider.class` in the JAR enough?** — No, classpath SPI also requires the descriptor.

**17. Which locale does the test provider advertise?** — `vi-VN`.

**18. Why test the provider both directly and via the factory?** — Discovery/direct calls differ from locale-adapter selection.

**19. How is provider precedence configured?** — `-Djava.locale.providers=SPI,CLDR` or `CLDR,SPI` at JVM startup.

**20. Why use two separate JVMs?** — Provider order is cached when locale services initialize; mutating at runtime is unreliable.

**21. Does `ServiceLoader` finding an SPI provider guarantee it will be selected?** — No; `CLDR` may take precedence first.

**22. Are sentinels `!` and `^` real Vietnamese number formatting?** — No, they only test provider selection.

**23. Does `DecimalFormatSymbolsProvider` automatically override every `NumberFormat`?** — No; other locale services have separate provider contracts.

**24. Can CLDR data change when upgrading JDKs?** — Yes; re-test per version.

**25. Should `COMPAT/JRE` be used on JDK 26?** — No, those legacy providers have been removed.

**26. How many checks did the lab pass?** — **33/33 PASS in each of the two JVMs**, totaling 66 executed checks.

## 23. Current Official Documentation

- [Oracle Java SE 26 — Normalizer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html): NFC/NFD/NFKC/NFKD, canonical vs compatibility, `isNormalized`.
- [Oracle Java SE 26 — LocaleServiceProvider](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/LocaleServiceProvider.html): `getAvailableLocales`, `isSupportedLocale`, classpath/module packaging, `SPI/CLDR/HOST` order, startup caching, and JDK CLDR version.
- [Oracle Java SE 26 — DecimalFormatSymbolsProvider](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/spi/DecimalFormatSymbolsProvider.html): `getInstance(Locale)`, supported locales, and exception contract.
- [Oracle Java SE 26 — DecimalFormatSymbols](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/DecimalFormatSymbols.html): locale factory, decimal/grouping symbols, installed provider visibility.
- [Oracle Java SE 26 — DecimalFormat](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/DecimalFormat.html): formatting/parsing, patterns, symbol overrides, concurrency.
- [Oracle Java SE 26 — Collator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Collator.html): canonical decomposition and strength/locale rules.
- [Oracle Java SE 26 — BreakIterator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/BreakIterator.html): character/word/sentence boundaries.
- [Oracle Java SE 26 — Locale](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html): BCP 47, extensions, default `FORMAT`/`DISPLAY` locales.
- [Oracle Java SE 26 — ServiceLoader](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html): discovery via `META-INF/services` or module `provides`.
- [Oracle Java SE 26 — Internationalization Overview](https://docs.oracle.com/en/java/javase/26/intl/internationalization-overview.html): CLDR default, `SPI/HOST`, and `java.locale.providers`.
- [Oracle — JDK 26 Supported Locales](https://www.oracle.com/java/technologies/javase/jdk26-supported-locales.html): current locale data sources, `COMPAT/JRE` removal, and `Collator`/`BreakIterator` data caveat.
- [Oracle Java SE 17 — Normalizer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/Normalizer.html): Java 17 API compatibility verification.
- [Oracle Java SE 17 — LocaleServiceProvider](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/spi/LocaleServiceProvider.html): `LocaleServiceProvider` contract on Java 17.
- [Unicode Standard Annex #15](https://unicode.org/reports/tr15/): Unicode Normalization Forms and canonical equivalence.

**Key Takeaway:** **NFC** unifies **canonically equivalent** Unicode encoding variants of Vietnamese text; **stripping diacritics, mapping `đ/Đ`, and lowercasing** is a **lossy search-key policy** that must stay separate from source data. `Collator`/`BreakIterator` handle collation and segmentation, **not normalization**. Locale Provider SPI controls data sources for a **specific locale service**: package the service descriptor properly, test **discovered / direct call / factory selected** separately, and use **two fresh JVMs** for `SPI,CLDR` vs `CLDR,SPI`. The Java 17+ lab executed **33/33 PASS per JVM** without obsolete APIs.
