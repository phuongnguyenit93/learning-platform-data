# Java 7 — Locale and Unicode: User-Friendly Name Strings with getDisplay Methods

## 1. The Problem: Stable Codes, Understandable Labels

A multilingual application often needs to display the name of a language, country/region, script, or variant to users. For instance, configuration data stores the code `de-DE`, yet the UI may need to show **German (Germany)** to English readers, or an appropriate Vietnamese translation when the reader selects Vietnamese.

Java provides the `java.util.Locale.getDisplay*` API family to turn **locale codes** into **user-presentable strings**, according to a chosen display language. These have existed since earlier Java versions and **remain supported in Java 17+**. For scripts and Unicode language tags, Java 7 added key components; the examples in this lesson use current Java 17+ APIs.

Core points:

- **Locale being described**: e.g. `Locale.forLanguageTag("de-DE")`, meaning German in Germany.
- **Locale of the UI viewer**: e.g. `Locale.ENGLISH` or `Locale.forLanguageTag("vi-VN")`.
- **Code for storage/exchange**: `toLanguageTag()`, or individual codes `getLanguage()`, `getCountry()`, `getScript()`, `getVariant()`.
- **Label for display**: `getDisplayName(viewerLocale)`, `getDisplayLanguage(viewerLocale)`, `getDisplayCountry(viewerLocale)`, `getDisplayScript(viewerLocale)`, `getDisplayVariant(viewerLocale)`.

**Never replace BCP 47 codes with display strings when storing in a database, using as IDs, or checking access permissions.** Display names can change across user languages, JDK versions, CLDR updates, or providers; a single name may also fail to distinguish two locales. Language tag codes are the proper choice for identification and configuration.

### 1.1. Two Locales in One Expression

```java
Locale subject = Locale.forLanguageTag("de-DE");
Locale viewer  = Locale.forLanguageTag("vi-VN");
String label   = subject.getDisplayName(viewer);
```

This is a **snippet inside a method**, with `import java.util.Locale;`. Read it in order:

1. `subject` is the object being named.
2. `viewer` specifies **the language/presentation** the application wants to use.
3. `label` is a displayable name for a user choosing Vietnamese, **not** the code `de-DE`.

The exact value of `label` depends on the runtime's localization data. Do not hardcode a Vietnamese translation string and treat it as required output on every JVM.

### 1.2. Learning Objectives

After this lesson, you will be able to:

- Distinguish methods returning **codes** from methods returning **display names**.
- Use overloads taking `Locale inLocale` properly, avoiding accidental dependence on the process-wide default locale.
- Understand how language, region, script, variant, and Unicode extensions contribute to display names.
- Build a locale-selection UI with stable keys and localized labels.
- Understand how `Locale.Category.DISPLAY` differs from `Locale.Category.FORMAT`.
- Handle empty components, missing translations, and fallbacks to English/ISO codes.
- Respect Unicode, RTL script names, and sorting with `Collator` rather than by byte order.
- Extend usage to `Currency.getDisplayName(Locale)` and `ZoneId.getDisplayName(TextStyle,Locale)`.
- Write proper tests: assert stable invariants instead of pinning entire translated strings across JDK versions.

## 2. What Is Locale? Do Not Confuse Language with Region

`java.util.Locale` describes language/localization choices. Main components:

| Component | Example | Code getter | Meaning |
| --- | --- | --- | --- |
| Language | `de`, `vi`, `zh` | `getLanguage()` | Language code, usually ISO 639 |
| Script | `Latn`, `Hant`, `Cyrl` | `getScript()` | Writing system, ISO 15924 |
| Region | `DE`, `VN`, `TW` | `getCountry()` | Country/region per BCP 47 region code |
| Variant | `POSIX` | `getVariant()` | Variant per conventions/tags |
| Unicode extension | `u-nu-thai` | `getUnicodeLocaleType("nu")` | A localization behavior attribute |
| Full language tag | `zh-Hant-TW` | `toLanguageTag()` | BCP 47 representation for data exchange |

**Note:** `getCountry()` returns a region code, not a translated country/region name. For locale `zh-Hant-TW`:

```java
Locale locale = Locale.forLanguageTag("zh-Hant-TW");
String languageCode = locale.getLanguage(); // "zh"
String scriptCode   = locale.getScript();   // "Hant"
String regionCode   = locale.getCountry();  // "TW"
String tag          = locale.toLanguageTag();// "zh-Hant-TW"
```

The comments show structured codes that are semantically stable for the constructed locale. To get **presentable strings** such as the name of Chinese, Traditional script, or Taiwan region, call `getDisplay*` methods with the target viewer locale.

### 2.1. BCP 47 and Locale.forLanguageTag

In Java 17:

```java
Locale vietnamese = Locale.forLanguageTag("vi-VN");
Locale englishUS  = Locale.forLanguageTag("en-US");
Locale chineseTW  = Locale.forLanguageTag("zh-Hant-TW");
```

This is a Java 17+ snippet needing no external libraries. `Locale.forLanguageTag` is clear when input is a **BCP 47 language tag**; use hyphens `-` between subtags rather than substituting underscores from the legacy `en_US` format.

For untrusted input, note that `forLanguageTag` handles non-well-formed subtags leniently: it may discard an invalid subtag and everything following it. If the application requires **strictly valid syntax**, use `new Locale.Builder().setLanguageTag(tag).build()` and handle `IllformedLocaleException` instead of silently accepting a truncated tag.

### 2.2. Locale.Builder Is Useful for Scripts, Variants, and Extensions

```java
Locale locale = new Locale.Builder()
        .setLanguage("en")
        .setRegion("US")
        .setVariant("POSIX")
        .build();
```

This is a snippet inside a method. Builder validates component structure against syntax requirements; it **does not verify that every subtag exists and has translations in CLDR/IANA**. `toLanguageTag()` in this example yields `en-US-POSIX`.

### 2.3. Locale Does Not Contain Translations for Every Language in the World

A locale can represent a valid tag, yet the current JDK does not necessarily contain localized name data for every language/region/variant/script. The getDisplay methods apply **fallbacks**; do not assume complete Vietnamese translations always exist merely because the caller passed `vi-VN`.

### 2.4. ROOT and "und"

`Locale.ROOT` is the locale carrying no specific language/region/script/variant. `Locale.ROOT.toLanguageTag()` returns `und` (*undetermined*). `Locale.ROOT.getDisplayName(Locale.ENGLISH)` returns an empty string when there are no components to display. When building a dropdown, handle this case explicitly instead of rendering an empty unclickable option.

## 3. Table of Locale's getDisplay Methods

| API | Meaning of label | When component is absent |
| --- | --- | --- |
| `getDisplayLanguage(inLocale)` | Language name in `inLocale` | Empty string if language code is missing |
| `getDisplayCountry(inLocale)` | Region/country name in `inLocale` | Empty string if region code is missing |
| `getDisplayScript(inLocale)` | Script name in `inLocale` | Empty string if script code is missing |
| `getDisplayVariant(inLocale)` | Variant name in `inLocale` | Empty string if variant code is missing |
| `getDisplayName(inLocale)` | Composite locale name, potentially including optional Unicode extensions | Empty string if no displayable components exist |
| `getDisplayLanguage()` and no-arg overloads | Uses the default locale of category `DISPLAY` | Depends on JVM configuration |

**The `inLocale` parameter specifies the language of the label**; it does not alter the locale being named.

### 3.1. getDisplayLanguage(Locale)

```java
Locale target = Locale.forLanguageTag("de-DE");
String englishLanguage = target.getDisplayLanguage(Locale.ENGLISH);
```

In the Windows/JDK 24 test environment, `englishLanguage` is `"German"`. However, labels can be updated across JDK/CLDR data releases; do not put them into persistent keys.

### 3.2. getDisplayCountry(Locale)

```java
String englishCountry = target.getDisplayCountry(Locale.ENGLISH);
```

For `de-DE`, the test environment returns `"Germany"`. Country/region names can vary with the viewer locale, orthographic conventions, and language data updates.

### 3.3. getDisplayScript(Locale)

```java
Locale chineseTraditional = Locale.forLanguageTag("zh-Hant-TW");
String scriptLabel = chineseTraditional.getDisplayScript(Locale.ENGLISH);
```

The locale must carry a **script subtag** (here `Hant`) for display script to be meaningful. If the locale declares no script, the API returns an empty string; it **does not** infer a default script from language or region.

### 3.4. getDisplayVariant(Locale)

```java
Locale variant = new Locale.Builder()
        .setLanguage("en").setRegion("US")
        .setVariant("POSIX").build();
String variantLabel = variant.getDisplayVariant(Locale.ENGLISH);
```

This is a snippet inside a method. The variant name may be a translated string or fall back to a JDK-known code/label. If the locale has no variant, the result is empty.

### 3.5. getDisplayName(Locale)

```java
String full = target.getDisplayName(Locale.ENGLISH);
```

This retrieves the **full display name**, combining components such as language, script, region, variant, and **optional Unicode extensions**. Parentheses, commas, extension name translations, and ordering follow Javadoc-described rules and can be localized.

In testing, `de-DE` in `Locale.ENGLISH` returns `"German (Germany)"`. Do not manually build `language + " (" + country + ")"` for all languages, as structure, spacing, and punctuation vary; prefer `getDisplayName(viewerLocale)`.

## 4. Key Property: One Subject, Multiple Display Names

Suppose the subject is `Locale.forLanguageTag("de-DE")`. Users select English and Vietnamese:

```java
Locale target = Locale.forLanguageTag("de-DE");
Locale englishUI = Locale.ENGLISH;
Locale vietnameseUI = Locale.forLanguageTag("vi-VN");

String englishLabel = target.getDisplayName(englishUI);
String vietnameseLabel = target.getDisplayName(vietnameseUI);
String stableValue = target.toLanguageTag();
```

This is a Java 17+ snippet. The two labels can differ, while `stableValue` remains `de-DE`. A language-picker form should structure data as:

```text
Option:
  value = de-DE                    // machine-readable / API / database
  label = getDisplayName(userUI)   // human-readable

Never invert roles:
  value = translated name
  label = technical code as primary name for all users
```

### 4.1. UI Locale Is the Viewer's Preference, Not Necessarily the Server's

If the server's default locale is English while a logged-in user chooses Vietnamese, you must pass `vi-VN` **explicitly** for the label. Do not rely on server configuration:

```java
String label = requestedLocale.getDisplayName(userUiLocale);
```

In multi-tenant/multi-user applications, this is crucial because each request may need a different UI language.

### 4.2. ISO Codes Differ from Display Names

- `target.getLanguage()` returns `de` — suited when reading a code.
- `target.getCountry()` returns `DE` — region code.
- `target.toLanguageTag()` returns `de-DE` — complete locale tag.
- `target.getDisplayName(Locale.ENGLISH)` returns the English display name.

If your UI prints `"de"` thinking it is "the German name," users will not know what it stands for. Conversely, passing `"German"` into an API expecting a BCP 47 tag is also a bug.

### 4.3. Endonyms and Translated Names

In multilingual UIs, displaying two labels is sometimes helpful:

- **Endonym**: the language named in itself, e.g., `target.getDisplayLanguage(target)`.
- **Exonym/translated label**: the language named in the viewer's language, e.g., `target.getDisplayLanguage(uiLocale)`.

Both approaches make sense. In a language-selection dropdown, showing **both labels** helps users find their language even when currently viewing an unfamiliar UI. Never concatenate strings into storage keys; keep `toLanguageTag()`.

### 4.4. Do Not Use getDisplayName to Choose Content Locale

Labels are descriptive output, not a negotiation algorithm. Use user preferences, profile settings, `Accept-Language` negotiation, or a supported locale allowlist to select content locale, then use `getDisplayName` for display. Never take a translated string and try to reverse-parse it into a locale.

## 5. Runnable Program 1: DisplayNameBasicsDemo

**File: `DisplayNameBasicsDemo.java`**

This program distinguishes locale codes from English and Vietnamese names. It intentionally prints only a **boolean** for the Vietnamese name so expected output does not depend on specific CLDR phrasing.

```java
import java.util.Locale;

public class DisplayNameBasicsDemo {
    public static void main(String[] args) {
        Locale target = Locale.forLanguageTag("de-DE");
        Locale ui = Locale.forLanguageTag("vi-VN");
        Locale english = Locale.ENGLISH;
        String englishName = target.getDisplayName(english);
        String vietnameseName = target.getDisplayName(ui);

        System.out.println("language tag = " + target.toLanguageTag());
        System.out.println("language code = " + target.getLanguage());
        System.out.println("region code = " + target.getCountry());
        System.out.println("English language = " +
                target.getDisplayLanguage(english));
        System.out.println("English country = " +
                target.getDisplayCountry(english));
        System.out.println("English full name = " + englishName);
        System.out.println("Vietnamese full name present = " +
                !vietnameseName.isBlank());
        System.out.println("language code unchanged = " +
                target.getLanguage().equals("de"));
        System.out.println("UI locale used explicitly = " +
                ui.toLanguageTag().equals("vi-VN"));
    }
}
```

Run with Java 17 or later:

```bash
javac --release 17 DisplayNameBasicsDemo.java
java DisplayNameBasicsDemo
```

**Verified stdout on Windows/JDK 24:**

```text
language tag = de-DE
language code = de
region code = DE
English language = German
English country = Germany
English full name = German (Germany)
Vietnamese full name present = true
language code unchanged = true
UI locale used explicitly = true
```

### 5.1. Why Does the Code Use `forLanguageTag`?

Because this lesson works with hyphenated BCP 47 language tags. `Locale.forLanguageTag("de-DE")` cleanly represents the language-region pair in the standard API/web syntax.

### 5.2. Why Print the English Name but Not the Vietnamese Translation?

The English string for `de-DE` is well-established; the demo confirms it on the running JDK. Still, both English and Vietnamese names are **localized data** and can vary on other JDK versions/providers. Stronger test suites verify:
- `getDisplayName(ui)` is non-blank for a common locale.
- The tag code remains `de-DE`.
- `getLanguage()` and `getCountry()` do not change with the viewer locale.
- The UI passes `ui` explicitly instead of accidentally using the default.

### 5.3. Why Can Names Differ While Codes Stay the Same?

Because locale data describes the **identity of the language tag**, whereas the display name is a **translation of that description**. A multilingual app must separate these two layers so CLDR wording updates never trigger key migrations.

### 5.4. Can `Locale.GERMANY` Be Used?

`Locale.GERMANY` is a locale constant representing German in Germany. Use constants where suitable. When input comes from configuration or dynamic APIs, `Locale.forLanguageTag("de-DE")` is convenient and consistent. Do not manually construct locale names via string concatenation.

## 6. Script, Region, Variant, and Optional Unicode Extensions

A language tag can be richer than `language-region`. For example:

```text
zh-Hant-TW
│  │    └── region = TW
│  └─────── script = Hant
└────────── language = zh

en-US-POSIX
│  │  └──── variant = POSIX
│  └─────── region = US
└────────── language = en

en-US-u-nu-thai
│  │  │ │  └── Unicode locale type = thai
│  │  │ └──── Unicode locale key = nu (numbering system)
│  └──└────── extension section
└──────────── language = en
```

This is a diagram, not a source file. For `zh-Hant-TW`, the `Hant` script matters because the same language code can use two writing systems. If the UI shows only language name without script/region, users may pick the wrong option.

### 6.1. getDisplayScript Does Not Infer a Missing Script

If target is `en-US` with no declared script, `getDisplayScript(Locale.ENGLISH)` returns empty. It **does not** automatically return "Latin" merely because English typically uses Latin script. Do not force the UI to display an absent script when using `getDisplayScript`.

### 6.2. getDisplayVariant May Fall Back

Variants are less common; custom codes may lack translations. The API returns a localized name if available, falling back if not. If the subject has no variant, the result is empty—that is normal, not an error or missing data defect.

### 6.3. Unicode Locale Extensions Affect Formatting, Not Tag-to-Label Conversion

`en-US-u-nu-thai` contains Unicode locale keyword `nu=thai`. In Java:

```java
Locale locale = Locale.forLanguageTag("en-US-u-nu-thai");
String numbering = locale.getUnicodeLocaleType("nu"); // "thai"
String tag = locale.toLanguageTag(); // "en-US-u-nu-thai"
```

Per Java SE 17, `getDisplayName(Locale)` can incorporate **optional Unicode extensions** when constructing the full name. However, extension naming and localization support depend on runtime data. If you need to **recover the extension accurately**, use `getUnicodeLocaleType("nu")` or `toLanguageTag()`, **never parse the `getDisplayName` string**.

### 6.4. Do Not Confuse Variants with Unicode Extensions

BCP 47 defines distinct syntax for variants and extensions. Preferences for numbering systems, calendars, or collation are represented via Unicode locale extensions rather than variants. Never attach arbitrary suffixes expecting `Locale`, `NumberFormat`, and CLDR to share the same semantics.

## 7. Runnable Program 2: DisplayComponentsDemo

**File: `DisplayComponentsDemo.java`**

The goal is to exercise `getDisplayScript`, `getDisplayVariant`, `getDisplayName`; inspect language/script/region codes; and read the Unicode numbering extension via the dedicated API.

```java
import java.util.Locale;

public class DisplayComponentsDemo {
    public static void main(String[] args) {
        Locale written = Locale.forLanguageTag("zh-Hant-TW");
        Locale variant = new Locale.Builder()
                .setLanguage("en").setRegion("US")
                .setVariant("POSIX").build();
        Locale extension = Locale.forLanguageTag("en-US-u-nu-thai");
        Locale plain = Locale.forLanguageTag("en-US");
        Locale ui = Locale.ENGLISH;

        System.out.println("script tag = " + written.toLanguageTag());
        System.out.println("language code = " + written.getLanguage());
        System.out.println("script code = " + written.getScript());
        System.out.println("region code = " + written.getCountry());
        System.out.println("display script present = " +
                !written.getDisplayScript(ui).isBlank());
        System.out.println("display full name present = " +
                !written.getDisplayName(ui).isBlank());
        System.out.println("variant tag = " + variant.toLanguageTag());
        System.out.println("variant code = " + variant.getVariant());
        System.out.println("display variant present = " +
                !variant.getDisplayVariant(ui).isBlank());
        System.out.println("unicode numbering = " +
                extension.getUnicodeLocaleType("nu"));
        System.out.println("extension retained in tag = " +
                extension.toLanguageTag().contains("-u-nu-thai"));
        System.out.println("plain script display empty = " +
                plain.getDisplayScript(ui).isEmpty());
        System.out.println("plain variant display empty = " +
                plain.getDisplayVariant(ui).isEmpty());
    }
}
```

Run:

```bash
javac --release 17 DisplayComponentsDemo.java
java DisplayComponentsDemo
```

**Verified stdout on Windows/JDK 24:**

```text
script tag = zh-Hant-TW
language code = zh
script code = Hant
region code = TW
display script present = true
display full name present = true
variant tag = en-US-POSIX
variant code = POSIX
display variant present = true
unicode numbering = thai
extension retained in tag = true
plain script display empty = true
plain variant display empty = true
```

### 7.1. Why Not Assert Exact Wording for Hant?

CLDR, JDK locale data, and phrasing within any language can change. Even though JDKs typically have an English label for `Hant`, a solid **API behavior** test verifies the component exists and the method returns a non-blank label, while exact wording is checked in UI snapshots with pinned data versions.

### 7.2. Why Is `getDisplayScript` Empty When a Tag Has No Script?

Locale `en-US` declares only language and region. Without a script field, the method returns empty per contract. If the UI needs a script list in a specialized setting, obtain scripts from real data rather than implicitly inferring and attaching them to the locale.

### 7.3. POSIX and BCP 47

`Locale.Builder` checks variant syntax; `POSIX` is represented cleanly in `en-US-POSIX`. That does not guarantee every Java provider has a separate user-friendly translation for the variant. For UI labels, you can fall back to the variant code when no translated name exists.

### 7.4. Optional Extensions and Full Names

A name from `getDisplayName(ui)` may include some extension labels if data supports it. Whenever the backend needs exact identity, always retain `toLanguageTag()`. Display output is not a serialization format.

## 8. Two Default Categories: DISPLAY and FORMAT

`Locale.getDefault()` returns the JVM's general default locale. Java also provides:

```java
Locale defaultForLabels =
        Locale.getDefault(Locale.Category.DISPLAY);
Locale defaultForFormatting =
        Locale.getDefault(Locale.Category.FORMAT);
```

These are two **different** categories:

- **DISPLAY:** for display names, language labels, currency names, and UI-oriented text.
- **FORMAT:** for formatting numbers, dates, currencies, and rule-governed value representations.

When calling `target.getDisplayName()` **with no arguments**, the API uses the **default locale of category DISPLAY**. When calling `target.getDisplayName(uiLocale)`, it uses the **explicit parameter**, independent of the server's default.

### 8.1. Why Should You Not Rely on Default Locales for Every Request?

In a multi-tenant web service, request A may need Vietnamese while request B needs French. `Locale.setDefault(...)` mutates **JVM-wide** state, not a request-specific thread-local. Changing defaults mid-flight can cause another response to render in the wrong language. Safer approach:

```java
Locale requested = Locale.forLanguageTag("fr-CA");
Locale userUi = Locale.forLanguageTag("vi-VN");
String visibleLabel = requested.getDisplayName(userUi);
```

**Never call `Locale.setDefault` inside a request handler** to switch languages for individual users.

### 8.2. When Is the No-Arg Overload Appropriate?

Single-user desktop/CLI applications with a fixed default DISPLAY locale can use `getDisplayName()` for convenience. Still, prefer explicit overloads if code lives in a library, multi-user UI, or unit tests requiring deterministic behavior.

### 8.3. Do Not Equate DISPLAY with FORMAT

If a user wants Vietnamese UI labels alongside `en-US` number formatting, the application can use two distinct locales. Never assume `getDefault(Category.FORMAT)` always equals `getDefault(Category.DISPLAY)`. Pass the proper locale to each API.

### 8.4. Can Category DISPLAY Be Set Independently?

Java provides `Locale.setDefault(Locale.Category.DISPLAY, someLocale)`. Still, this is global JVM state, unsuitable for per-request language switching. In tests/unit code, if you must use it, save and restore the default in `finally`, and avoid running tests that mutate global state in parallel.

## 9. Untranslated Labels and Fallbacks

`getDisplayLanguage/Country/Script/Variant` prioritize localized names matching `inLocale`. When data lacks a translation, Java documentation describes falling back—for example to English names and ultimately to ISO codes/identifiers. When a component is absent from the locale, the API returns an **empty string**.

Important consequences:

- Never promise 100% of languages/regions have full translations.
- Do not treat a returned code as an exception; in many cases it is a valid fallback.
- Do not manually split strings on `(` or `,` to extract language/region.
- Do not assert `getDisplayName().equals("German (Germany)")` in regression tests across multiple JDK versions and treat any wording change as a code bug.
- In UIs, consider clear labels, secondary BCP 47 codes, and friendly fallbacks.
- Each option has one **stable value**, whereas the label can be re-translated whenever the user switches UI languages.

### 9.1. A Simple Fallback Pattern

```java
static String safeLabel(Locale target, Locale userUi) {
    String label = target.getDisplayName(userUi);
    return label.isBlank() ? target.toLanguageTag() : label;
}
```

This is a Java 17+ method importing `java.util.Locale`. For `Locale.ROOT`, `getDisplayName` is empty, so it falls back to `und`. If `und` is not meaningful in your UI, actively exclude it from supported locales instead of trying to translate an unknown language.

### 9.2. Do Not Treat Empty Strings as Errors in All Cases

`getDisplayScript(Locale.ENGLISH)` returns empty for `en-US` because the tag **declares no script**. That differs from "the JDK lacks translation resources for Hant." UIs must distinguish "absent component" from "present component with code fallback."

### 9.3. Informing Users When Data Is Incomplete

In a picker containing a rare language tag, you can show the runtime label alongside a secondary code such as `"xx-YY"` to aid recognition. Do not invent native names without reliable data; use authoritative product-managed locale data/translation resources if UX demands higher polish.

## 10. Designing a Language/Region Dropdown Properly

A good option needs two distinct fields:

```text
Option {
    tag:   "vi-VN",                 // stable machine-readable value
    label: getDisplayName(uiLocale) // user-facing localized text
}
```

When a user picks an option, the backend persists **tag**, not **label**. When the UI locale changes, re-compute labels with `getDisplayName(newUiLocale)` without migrating IDs.

### 10.1. Why Not Use Labels as Keys?

- Names change across translations into different languages.
- CLDR/JDK updates can revise names.
- Two locales may share names or become ambiguous without region/script.
- Display names vary in punctuation, casing, and Unicode across providers.
- UI labels are not guaranteed to be parseable back into language tags.

The durable key is an application-controlled, appropriately canonicalized BCP 47 language tag.

### 10.2. Sorting in the User's Language

A list displayed in Vietnamese should not default to `String.compareTo` (UTF-16 code unit order) when natural alphabetical order is intended. Use:

```java
Collator collator = Collator.getInstance(userUiLocale);
options.sort(Comparator.comparing(Option::label, collator));
```

This is a Java 17+ snippet requiring `java.text.Collator` and `java.util.Comparator`, with `Option.label()` returning a `String`. Do not share a mutable `Collator` across threads without proper thread-safety design; create or provide an instance per request/function lifecycle.

### 10.3. Script Names Help Disambiguate

If a product supports `zh-Hans` and `zh-Hant` or `sr-Cyrl` and `sr-Latn`, do not use `getDisplayLanguage` alone; use `getDisplayName` or include script/region labels so users understand which choice they are selecting.

### 10.4. Do Not Put Every JVM-Known Locale into the UI Automatically

`Locale.getAvailableLocales()` reflects locales supported by runtime providers, not the languages your product has **actually translated and thoroughly tested**. Maintain an allowlist of product-supported locales, then call `getDisplayName` to present them.

### 10.5. Combining Endonyms and Translated Labels

One option:

```java
String translated = target.getDisplayName(userUi);
String nativeName = target.getDisplayName(target);
String label = translated.equals(nativeName)
        ? translated
        : translated + " — " + nativeName;
```

This is an illustrative snippet for a dual-label UI. Production code should handle blank/fallback cases, duplicates, RTL, and length. Do not assume dash concatenation is complete localization for every language; separate primary and secondary label layout slots are better.

## 11. Runnable Program 3: LocalePickerDemo

**File: `LocalePickerDemo.java`**

This program builds four options from a supported locale list, fetches display names in a Vietnamese UI, preserves stable BCP 47 tags, sorts via `Collator`, and handles ROOT fallback. It prints only stable conditions rather than a specific CLDR translation.

```java
import java.text.Collator;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

public class LocalePickerDemo {
    record Option(String tag, String label) {}

    static Option option(Locale target, Locale ui) {
        String display = target.getDisplayName(ui);
        String tag = target.toLanguageTag();
        return new Option(tag, display.isBlank() ? tag : display);
    }

    public static void main(String[] args) {
        Locale viewer = Locale.forLanguageTag("vi-VN");
        List<Locale> available = List.of(
                Locale.forLanguageTag("en-US"),
                Locale.forLanguageTag("vi-VN"),
                Locale.forLanguageTag("fr-FR"),
                Locale.forLanguageTag("zh-Hant-TW"));
        List<Option> options = new ArrayList<>();
        for (Locale target : available) {
            options.add(option(target, viewer));
        }
        Collator collator = Collator.getInstance(viewer);
        options.sort(Comparator.comparing(Option::label, collator));

        Set<String> keys = new HashSet<>();
        boolean labelsPresent = true;
        boolean sorted = true;
        for (int i = 0; i < options.size(); i++) {
            Option current = options.get(i);
            keys.add(current.tag());
            labelsPresent &= !current.label().isBlank();
            if (i > 0) {
                sorted &= collator.compare(
                        options.get(i - 1).label(), current.label()) <= 0;
            }
        }

        System.out.println("options = " + options.size());
        System.out.println("distinct stable tags = " +
                (keys.size() == options.size()));
        System.out.println("display labels nonblank = " + labelsPresent);
        System.out.println("collator sorted = " + sorted);
        System.out.println("script tag retained = " +
                keys.contains("zh-Hant-TW"));
        System.out.println("missing label falls back to tag = " +
                option(Locale.ROOT, viewer).label().equals("und"));
    }
}
```

Run:

```bash
javac --release 17 LocalePickerDemo.java
java LocalePickerDemo
```

**Verified stdout on Windows/JDK 24:**

```text
options = 4
distinct stable tags = true
display labels nonblank = true
collator sorted = true
script tag retained = true
missing label falls back to tag = true
```

### 11.1. Why Is Option a Record?

Java 17 supports records, and `record Option(String tag,String label)` concisely represents an immutable stable-ID/display-label pair with `String` fields. There is no need for a mutable bean just for two values.

### 11.2. Why Construct an ArrayList from the List?

`List.of(...)` is unmodifiable; `stream().toList()` is also unsuitable for in-place sorting. The demo creates `new ArrayList<>()` so `options.sort(...)` works. If the UI framework sorts on its own, there is no need to mutate the list in the service.

### 11.3. Why Does Collator Depend on Viewer?

User-language alphabetical order can differ from code-point order. `Collator.getInstance(viewer)` creates a collator for the UI locale, matching reading expectations. When two entries have equal collator sort keys, add a deterministic tie-breaker on `tag` if design requires repeatable ordering across runs.

### 11.4. Why Maintain a Set of Tags?

`HashSet` verifies uniqueness of tags; relying on machine-readable tags avoids collisions between potentially identical labels. If two distinct tags yield similar labels, the dropdown should display disambiguating region/script/tag info.

### 11.5. Why Fall Back to `und`?

With `Locale.ROOT`, there is no language/region to display, so `getDisplayName` is empty. `toLanguageTag()` returns `und`, providing a non-empty text fallback. In production, if `und` has no meaning for users, exclude it from supported options or display a translated message from the product's `ResourceBundle`.

## 12. Currency and java.time: Related Display-Name APIs

The getDisplay topic does not stop at `Locale`. Java has display-name APIs for other data types taking the viewer's `Locale`.

### 12.1. Currency.getDisplayName(Locale)

`java.util.Currency` models an ISO 4217 currency. Example:

```java
Currency eur = Currency.getInstance("EUR");
String code = eur.getCurrencyCode();         // "EUR"
String name = eur.getDisplayName(userUi);    // Currency name in UI locale.
String symbol = eur.getSymbol(userUi);       // Currency symbol.
```

This snippet imports `java.util.Currency` and assumes `Locale userUi` is already declared. **Name**, **code**, and **symbol** serve different roles. Never store the display name as the unique database representation of a currency.

When no translated name exists, `Currency.getDisplayName(userUi)` falls back to the currency code. Do not assume the name is always translated or always contains the `€` symbol.

### 12.2. ZoneId.getDisplayName(TextStyle, Locale)

In Java 17+, use the modern `java.time.ZoneId` API for time zones:

```java
ZoneId paris = ZoneId.of("Europe/Paris");
String id = paris.getId(); // "Europe/Paris"
String display = paris.getDisplayName(TextStyle.FULL, userUi);
```

This snippet requires `import java.time.ZoneId;` and `import java.time.format.TextStyle;`. If the runtime finds no localized name, the API returns the full ID. **The time zone ID** is still used for storage/exchange; the display name is strictly for the UI.

Do not conflate **time zone** with **locale**: a `vi-VN` locale does not mean the user's time zone must be `Asia/Ho_Chi_Minh`, or vice versa.

### 12.3. Month and DayOfWeek.getDisplayName

`java.time.Month` and `DayOfWeek` also offer `getDisplayName(TextStyle,Locale)`. Example:

```java
String weekday = java.time.DayOfWeek.MONDAY
        .getDisplayName(TextStyle.FULL, userUi);
```

This snippet uses `TextStyle` and `userUi` as above. Prefer these display names instead of hardcoding an English array and translating manually for every language.

### 12.4. getDisplayName Does Not Format Money or Dates

To format monetary or date **values** in a locale, use `NumberFormat`, `DateTimeFormatter`, etc. The display name of `Currency` or `ZoneId` does not replace full formatting rules. For example, `Currency.getDisplayName` returns a name, while symbol placement before/after digits and decimal separators are handled by `NumberFormat`.

## 13. Runnable Program 4: DISPLAY vs FORMAT, Currency, and ZoneId

**File: `DisplayCategoryDemo.java`**

This demo does not mutate the JVM default locale. It only reads `Locale.Category.DISPLAY/FORMAT` and proves that no-arg overloads match overloads passed the DISPLAY default for `Locale` names. It also demonstrates `Currency.getDisplayName(Locale)` and `ZoneId.getDisplayName(TextStyle,Locale)`.

```java
import java.time.ZoneId;
import java.time.format.TextStyle;
import java.util.Currency;
import java.util.Locale;

public class DisplayCategoryDemo {
    public static void main(String[] args) {
        Locale target = Locale.forLanguageTag("fr-CA");
        Locale displayDefault = Locale.getDefault(Locale.Category.DISPLAY);
        Locale formatDefault = Locale.getDefault(Locale.Category.FORMAT);
        Locale ui = Locale.forLanguageTag("vi-VN");
        Currency eur = Currency.getInstance("EUR");
        ZoneId paris = ZoneId.of("Europe/Paris");

        System.out.println("target tag = " + target.toLanguageTag());
        System.out.println("no-arg uses DISPLAY default = " +
                target.getDisplayName().equals(
                        target.getDisplayName(displayDefault)));
        System.out.println("no-arg language uses DISPLAY default = " +
                target.getDisplayLanguage().equals(
                        target.getDisplayLanguage(displayDefault)));
        System.out.println("no-arg country uses DISPLAY default = " +
                target.getDisplayCountry().equals(
                        target.getDisplayCountry(displayDefault)));
        System.out.println("FORMAT category exists = " +
                (formatDefault != null));
        System.out.println("currency code = " + eur.getCurrencyCode());
        System.out.println("currency display name present = " +
                !eur.getDisplayName(ui).isBlank());
        System.out.println("zone ID = " + paris.getId());
        System.out.println("zone display name present = " +
                !paris.getDisplayName(TextStyle.FULL, ui).isBlank());
    }
}
```

Run:

```bash
javac --release 17 DisplayCategoryDemo.java
java DisplayCategoryDemo
```

**Verified stdout on Windows/JDK 24:**

```text
target tag = fr-CA
no-arg uses DISPLAY default = true
no-arg language uses DISPLAY default = true
no-arg country uses DISPLAY default = true
FORMAT category exists = true
currency code = EUR
currency display name present = true
zone ID = Europe/Paris
zone display name present = true
```

### 13.1. Why Is the Output Stable?

The demo does not directly print region, currency, or time zone names that can vary across JDK providers; it prints codes and invariants backed by the API contract. Translated names are still **actually invoked** and verified to be non-blank.

### 13.2. DISPLAY vs FORMAT Need Not Match

The two categories cover different facets of i18n. A profile might have display language `vi-VN` and formatting locale `en-US`. In web applications, passing an explicit locale avoids races and surprises when the JVM default differs from user preferences.

### 13.3. One Code EUR Does Not Imply One Fixed Display Symbol

`Currency.getCurrencyCode()` returns `EUR`. `getSymbol(ui)` and `getDisplayName(ui)` depend on the viewer locale and can vary. When users need to distinguish currencies with similar symbols, `EUR` is the reliable identifier in the database.

### 13.4. ZoneId ID and Localized Zone Name Are Different Data

`Europe/Paris` is a time zone identifier. `getDisplayName(TextStyle.FULL,ui)` returns a presentable name or ID fallback. Display names can be ambiguous or change with time zone data updates; scheduling systems should persist `ZoneId`, never reverse-parse a display string into an ID.

## 14. Default Locale.Category.DISPLAY and JVM-Wide Management

An application calls:

```java
Locale.getDefault(Locale.Category.DISPLAY)
```

to inspect the default display locale. This is useful in single-user environments, yet in multi-tenant systems it must be decoupled from per-request context.

### 14.1. Avoid Mutating Locale.setDefault per Request

Concurrency anti-pattern:

```java
Locale.setDefault(Locale.Category.DISPLAY,
        Locale.forLanguageTag("vi-VN"));
String label = target.getDisplayName();
```

This snippet is an **anti-pattern in web requests**: the default changes JVM-wide, so another request can overwrite it immediately afterward. There is no guarantee each thread sees its own user's default.

Better:

```java
Locale uiLocale = Locale.forLanguageTag("vi-VN");
String label = target.getDisplayName(uiLocale);
```

When code runs in a shared service, pass an explicit UI locale via method parameters or a thread-safe request context.

### 14.2. If a Test Must Mutate the Default

In isolated tests:

```java
Locale old = Locale.getDefault(Locale.Category.DISPLAY);
try {
    Locale.setDefault(Locale.Category.DISPLAY, Locale.FRENCH);
    // Test default DISPLAY behavior in an isolated environment.
} finally {
    Locale.setDefault(Locale.Category.DISPLAY, old);
}
```

In this **snippet**, avoid running in parallel with other tests or requests because it mutates global state. Prefer writing tests with explicit overloads that require no default mutation.

### 14.3. Do Not Rely on the Container's Default Locale

A developer machine may default to `en-US`, staging to `en-GB`, and production to `vi-VN`. Calling `getDisplayName()` inside a service without explicitly passing a locale can produce different text across environments. For public APIs returning labels, pass `userUiLocale` explicitly or supply a fixed locale matching product requirements.

## 15. Unicode: Display Names Are Not ASCII

Localized display names can contain Vietnamese diacritics, Han characters, Cyrillic, Arabic, combining marks, and non-ASCII characters. Mistakes to avoid:

- Converting bytes with the platform default charset instead of standardizing on UTF-8 across APIs/files.
- Truncating strings by byte length, corrupting Unicode sequences.
- Changing case via `toUpperCase()` without a locale when the operation is linguistic.
- Using `String.compareTo()` to sort text by user alphabet rules.
- Searching with `[A-Za-z]` assuming it covers all letters.
- Modifying Unicode combining marks without understanding normalization.
- Forgetting bidi/RTL handling when displaying right-to-left language names.

### 15.1. String.length Measures UTF-16 Units, Not Grapheme Count

In Java, `String.length()` returns **UTF-16 code units**. A visually perceived character on screen may consist of multiple code points, combining marks, or emoji sequences. If the UI needs to truncate a display label by visible character count, do not blindly call `label.substring(0,10)` assuming it keeps 10 user-perceived characters intact.

Use the UI framework's typography/layout capabilities or Unicode-aware segmentation per product requirements. That is a **presentation** concern, not the responsibility of `Locale.getDisplayName`.

### 15.2. Use Normalizer for User-Authored Text, Do Not Corrupt CLDR Labels

`java.text.Normalizer` supports NFC/NFD normalization when comparing or storing user-entered Unicode strings. However, **do not** normalize/casefold a display label to turn it into an ID. Locale identity should use an appropriately normalized BCP 47 tag.

### 15.3. Collator for Sorting

`Collator.getInstance(userUiLocale)` sorts in the reader's language order. Do not use `Collator.compare(a,b)==0` as a unique distinction key: Collator may treat certain differences as insignificant depending on strength/collation settings.

When deterministic, totally ordered output is required, add a tie-breaker on `toLanguageTag()` after comparing display labels.

### 15.4. RTL and Unicode BiDi

For native names like Arabic or Hebrew, the UI may need direction/bidi isolation at the component level. Do not manually inject unusual bidi control characters into stored codes to "fix" display; use UI components supporting Unicode BiDi and keep underlying data clean.

### 15.5. Security: Translated Labels Are Data, Not HTML

When a web UI renders localized labels, use proper text nodes or escaping rather than injecting raw strings into unescaped HTML. This is especially critical when lists include user-defined or remote names, not just JDK labels. `getDisplayName` is not an HTML escaping mechanism.

## 16. Accepting External Language Tags: Validate and Allowlist

An application might receive `"vi-VN"` from a profile, request parameter, or HTTP header. A sensible processing pipeline:

1. Read the tag as a string with a length bound.
2. Check **BCP 47 syntax** per policy.
3. Convert into a `Locale`.
4. Check whether the locale belongs to the product's **supported locales**.
5. Determine fallback content locale and UI locale if unsupported.
6. Only then call `getDisplayName(userUiLocale)` for display.

### 16.1. Locale.forLanguageTag and Locale.Builder Differ

`Locale.forLanguageTag(tag)` is convenient yet **lenient** on some malformed inputs: it can discard invalid portions. `new Locale.Builder().setLanguageTag(tag).build()` catches non-well-formed inputs with `IllformedLocaleException`.

Validation helper example:

```java
static Locale validatedLocale(String tag) {
    if (tag == null || tag.isBlank() || tag.length() > 100) {
        throw new IllegalArgumentException("Invalid language tag");
    }
    try {
        return new Locale.Builder().setLanguageTag(tag).build();
    } catch (java.util.IllformedLocaleException e) {
        throw new IllegalArgumentException("Malformed BCP 47 tag", e);
    }
}
```

This is a Java 17+ method with `import java.util.Locale;`. Valid syntax **does not mean the product has translations**; an allowlist is still necessary.

### 16.2. Do Not Use getDisplayName to Parse Tags

A translated name does not uniquely identify a language tag. Never accept `"German (Germany)"` and write a parser splitting on parentheses to recover `de-DE`. Names vary by language, punctuation, and ordering; BCP 47 tags are the accurate exchange form.

### 16.3. Accept-Language Is a Priority List

HTTP `Accept-Language` can contain multiple weighted ranges, such as `vi-VN,vi;q=0.9,en;q=0.7`. Never pass the raw header to `Locale.forLanguageTag(...)` expecting a single Locale. Use a proper negotiation parser such as `Locale.LanguageRange.parse` and `Locale.lookup` where appropriate, or a tested framework locale resolver.

Do not let a client header select a locale for which the product has no translated content; intersect with supported locales and define a clear fallback.

### 16.4. Locale Data Can Be Updated

The tag format itself has standards and APIs, yet country/language names can change with CLDR, geopolitical/orthographic updates, and JDK releases. If a product requires legally or brand-approved fixed wording, manage those labels in **versioned translation resources** instead of assuming JDK APIs provide unchanging copywriting.

## 17. Proper Testing for getDisplay

### 17.1. What to Assert

- `toLanguageTag()` returns the expected code when building a valid Locale.
- `getLanguage/getCountry/getScript/getVariant` return the declared components.
- `getDisplayName(uiLocale)` is non-blank for a common locale.
- Component absent from Locale → corresponding `getDisplay*` method returns empty.
- Null `inLocale` argument → API throws `NullPointerException` per Javadoc.
- No-arg display method matches overload passed `Locale.getDefault(Locale.Category.DISPLAY)` in the same default state.
- Option value stays constant when viewer locale changes.
- Dropdown does not use label as key.
- Fallback for ROOT/und is explicit.
- List is sorted with `Collator` and tie-breaker if needed.
- Malformed/unsupported language tags are handled per policy.

### 17.2. What Not to Hardcode Without Pinning JDK Data

- That a Vietnamese/French translated string **must** match one exact phrase across all JDKs.
- That commas and parentheses in `getDisplayName` are always ASCII.
- That every locale has a translated name.
- That two distinct locales always produce distinct labels.
- That region/country names will never change in the future.
- That a local provider with Unicode extensions always renders full extensions with identical wording.
- That every JVM shares the exact same `getAvailableLocales` list.

### 17.3. Snapshot/UI Tests Require Environment Control

If a product requires exact pixel or text snapshot testing, pin:
- JDK version/vendor and locale providers.
- CLDR/locale data version if the environment permits.
- Explicit UI locale.
- Fonts and UI rendering environment if they affect snapshots.
- Product-managed test fixtures and translation resources.

This controls UI regression separately from unit tests verifying **Java API contracts**.

### 17.4. Never Test a JVM-Wide Default in a Parallel Suite

`Locale.setDefault` mutates global state and causes flaky cross-thread test failures. Prefer explicit overloads in the service layer and isolate default-category tests if truly needed.

## 18. Performance, Caching, and Lifecycle

Most UIs call `getDisplay` for only a few options; performance is rarely a bottleneck. In an API rendering many locale labels across many requests, consider caching:

```text
Cache key:
  (targetLanguageTag, viewerLanguageTag, JDK/translation-data version)
Cache value:
  displayLabel
```

**Crucial point:** Cache keys must include **both target and viewer locales**, not just target. If the key were only `de-DE`, a Vietnamese request could receive an English label cached by an earlier request.

### 18.1. Should You Cache Codes Instead of Locales?

`Locale` is immutable and value-like in API semantics and can be shared; there is no need to re-parse tags repeatedly once the pipeline holds `Locale` objects. Still, label caches must account for UI language changes and JDK data updates.

### 18.2. Never Cache Labels Permanently in a Database

When labels come from CLDR, use a TTL/version cache strategy or generate them at render time. Do not materialize `getDisplayName` into a `"localeName"` column and treat it as immutable canonical data.

### 18.3. Do You Need Benchmarks?

With a list of a few dozen locales, UI rendering or network latency typically dominates. Benchmark only when profiling shows `getDisplay`/`Collator` on a hot path. Benchmarks must control JIT warmup, providers, cache hit ratios, and label counts.

### 18.4. When Is ResourceBundle Useful?

`ResourceBundle` is suited for **translations of your own product's content**, buttons, help text, and domain terminology. It does not replace `getDisplay` completely; you can combine:
- `getDisplayName(uiLocale)` for general locale names.
- `ResourceBundle` for product names/labels requiring fixed wording.
- A product-approved mapping if language names require branding or spelling adjustments.

## 19. Common Mistakes

**1. "getLanguage returns a user-friendly language name."** Wrong: it returns a code.

**2. "getCountry returns the country/region name in Vietnamese."** Wrong: it returns the region code.

**3. "Locale.toString is the standard way to store BCP 47 tags."** Do not: use `toLanguageTag()` for BCP 47.

**4. "en_US is standard BCP 47 notation."** Wrong: use `en-US`.

**5. "Calling getDisplayName() automatically uses the web user's language."** Wrong: it uses JVM default DISPLAY, not necessarily the user locale.

**6. "getDisplayName(ui) mutates target locale into ui."** Wrong: it only uses `ui` to **translate target's name**.

**7. "getDisplayName can serve as a database primary key."** Wrong: translated labels can change and collide.

**8. "Every locale has a 100% translated display name."** Wrong: fallbacks to English/codes occur.

**9. "Current translated names will never change in future JDKs."** Wrong: locale data updates can revise them.

**10. "getDisplayScript always infers the script from the language."** Wrong: absent script component → empty string.

**11. "getDisplayVariant always returns a variant name, even without a variant."** Wrong: empty when absent.

**12. "getDisplayName only combines language and country."** Wrong: it can include script, variant, and optional Unicode extensions.

**13. "You can reverse-parse getDisplayName back into a language tag."** Unsafe: translations and punctuation vary.

**14. "Locale.forLanguageTag verifies all tags against IANA/CLDR support."** Wrong: it parses syntax/normalization without verifying full translation support.

**15. "Locale.Builder verifies subtags are legally registered in the registry."** No: Builder primarily checks well-formed syntax.

**16. "Locale.ROOT.getDisplayName always generates a user-friendly name."** No: with no components, it can return empty.

**17. "Locale.ROOT.toLanguageTag is an empty string."** Wrong: it returns `und`.

**18. "Having code Hant always prints one fixed Vietnamese string."** Wrong: runtime data/providers decide the exact localization.

**19. "Unicode extensions can be read by splitting getDisplayName."** Wrong: use `getUnicodeLocaleType` or `toLanguageTag`.

**20. "A POSIX variant must translate identically across all JDKs."** Not guaranteed.

**21. "Default DISPLAY and FORMAT are always equal."** Not guaranteed.

**22. "Locale.setDefault changes language only for the current request."** Wrong: it is global JVM state.

**23. "Collator.compare(a,b) needs no viewer locale."** Sorting without it may violate the user's alphabet order.

**24. "String.compareTo always matches alphabetical order in every language."** Wrong: it compares UTF-16 code units, not locale collation.

**25. "Collator.compare==0 means two language tags are identical."** Wrong: label comparison does not define locale identity.

**26. "Every JVM has the exact same Locale.getAvailableLocales."** Not necessarily: providers and versions differ.

**27. "getAvailableLocales is the list of fully translated product languages."** Wrong: maintain a product allowlist.

**28. "Choosing a language needs only getDisplayLanguage, never script/region."** Not always: omitting them can confuse two options.

**29. "Using label as a cache key is sufficient."** Wrong: labels can collide and depend on viewer locale.

**30. "Caching by target tag alone is enough for multilingual labels."** Wrong: viewer locale must be part of the key.

**31. "Every Unicode display string is 1 byte/char ASCII."** Wrong: Unicode includes many scripts and code points.

**32. "String.length is the exact number of user-perceived graphemes."** Wrong: it counts UTF-16 code units.

**33. "You can slice Unicode strings by raw bytes without corrupting text."** Wrong: encoding/segmentation must be respected.

**34. "Currency.getCurrencyCode equals Currency.getDisplayName."** Wrong: code vs. display name.

**35. "ZoneId.getDisplayName is the canonical time zone ID for storage."** Wrong: `getId()` is the identifier.

**36. "Locale vi-VN automatically implies time zone Asia/Ho_Chi_Minh."** Wrong: locale does not identify a time zone.

**37. "A localized region display name can parse/resolve any country."** Wrong: localizations can be ambiguous and change.

**38. "getDisplayName automatically escapes HTML."** No: safe text rendering is the UI framework's job.

**39. "Asserting an exact CLDR label across all JVMs is a stable unit test."** No: it can flake when data updates.

**40. "To build a UI in the user's locale, call getDisplay*(userUiLocale)."** Correct: explicit and controllable.

## 20. Product Application Checklist

- [ ] Have you separated the **named** locale from the **viewer's** locale?
- [ ] Are Locales created from valid BCP 47 tags via `Locale.forLanguageTag` or `Locale.Builder`?
- [ ] For untrusted input, are syntax and length limits validated?
- [ ] Do you enforce a supported locale allowlist instead of exposing every JVM locale as a UI option?
- [ ] Are stable option values taken from `toLanguageTag()`?
- [ ] Have you avoided storing `getDisplayName` as an identifier key?
- [ ] Is an explicit `userUiLocale` passed to `getDisplayName(userUiLocale)`?
- [ ] Have you avoided no-arg `getDisplayName` in multi-user environments unless defaults are understood?
- [ ] Do you distinguish default category DISPLAY from FORMAT?
- [ ] Do you avoid mutating `Locale.setDefault` per request?
- [ ] Do you use `getDisplayLanguage` when only the language name is needed?
- [ ] Do you use `getDisplayCountry` when the region name is needed?
- [ ] Do you use `getDisplayScript` when a locale declares a script?
- [ ] Do you use `getDisplayVariant` when a locale has a variant?
- [ ] Do you use `getDisplayName` when a composite name is needed?
- [ ] Do you distinguish Unicode extensions from variants/scripts?
- [ ] When reading extensions, do you use `getUnicodeLocaleType` or the tag?
- [ ] Do you avoid guessing a script when Locale has no script field?
- [ ] Are empty results handled for missing components and ROOT?
- [ ] Is there a fallback when the JDK lacks a translation?
- [ ] Do you avoid parsing parentheses/commas out of display names?
- [ ] Has the UI been tested across at least two viewer locales?
- [ ] Have duplicate/ambiguous labels been addressed with secondary code/script/region info?
- [ ] Is `Collator` with the user's locale used when sorting labels?
- [ ] If deterministic order is required, is there a tag tie-breaker?
- [ ] Have you avoided `String.compareTo` as linguistic collation?
- [ ] Are Unicode and UTF-8 supported across APIs, files, and text transport?
- [ ] Are RTL/bidi and UI typography considered?
- [ ] Have you avoided using `String.length` as an exact grapheme count?
- [ ] Is HTML escaping/safe text rendering applied on the web?
- [ ] When displaying currencies, is `Currency.getDisplayName(ui)` used?
- [ ] When displaying time zones, is `ZoneId.getDisplayName(TextStyle,ui)` used?
- [ ] Do you avoid confusing display names with currency codes or time zone IDs?
- [ ] When caching labels, do keys include both target and viewer?
- [ ] Is there a cache refresh policy when JDK/CLDR updates?
- [ ] Do unit tests verify API contracts without hardcoding arbitrary localized text?
- [ ] Are product-specific wording translations tested via your own resources when fixed text is required?
- [ ] Are current Java 17+ APIs used instead of outdated ones?

## 21. Self-Check Questions

**1.** What does `Locale.getLanguage()` return? — A language code, e.g. `de`.

**2.** What does `Locale.getDisplayLanguage(Locale.ENGLISH)` return? — The language name in English if data is available, e.g. `German`.

**3.** How does `getCountry()` differ from `getDisplayCountry(ui)`? — Region code vs. localized region name.

**4.** What is `toLanguageTag()` used for? — Representing a Locale in BCP 47 format for storage/exchange.

**5.** What is `getDisplayName(Locale)` used for? — Generating a user-friendly locale name in the selected display locale.

**6.** In `target.getDisplayName(viewer)`, which is the subject? — `target`.

**7.** In that expression, does `viewer` modify the target locale? — No; it only chooses the language/style used to translate the label.

**8.** Why shouldn't labels serve as database keys? — They can change by viewer/JDK and collide.

**9.** What data does `getDisplayScript` need? — A script subtag, e.g. `Hant`.

**10.** What does `getDisplayScript` return for a locale without a script? — Empty string.

**11.** What does `getDisplayVariant` return for a locale without a variant? — Empty string.

**12.** Which components can `getDisplayName` include? — Language, script, region, variant, and optional Unicode extensions.

**13.** Can `getDisplayName` be safely reverse-parsed into a tag? — Not safely.

**14.** What is the language of `Locale.forLanguageTag("zh-Hant-TW")`? — `zh`.

**15.** What is the script of that tag? — `Hant`.

**16.** What is the region of that tag? — `TW`.

**17.** What is `getUnicodeLocaleType("nu")` on `en-US-u-nu-thai`? — `thai`.

**18.** Which character separates subtags in BCP 47? — Hyphen (`-`).

**19.** What is `Locale.Builder`'s role? — Building a Locale and validating component syntax.

**20.** Does Builder guarantee CLDR translates every subtag? — No.

**21.** Which default does no-arg `getDisplayName()` use? — `Locale.Category.DISPLAY`.

**22.** How does FORMAT locale differ from DISPLAY? — Value formatting vs. name display.

**23.** Should `Locale.setDefault` be called on every HTTP request? — No; it affects the entire JVM.

**24.** What is `Locale.ROOT`'s language tag? — `und`.

**25.** Can `Locale.ROOT.getDisplayName` return empty? — Yes, when there are no components to display.

**26.** What should be done when `getDisplayName` returns empty? — Use a product-policy fallback, such as the tag or hiding the option.

**27.** Can a JDK lack a translation for a region? — Yes; the API falls back.

**28.** Can CLDR translations change on a JDK upgrade? — Yes.

**29.** What is used to sort labels in the user's language? — `Collator.getInstance(userUiLocale)`.

**30.** Does `String.compareTo` sort Vietnamese accurately like `Collator`? — Not guaranteed.

**31.** How does `Currency.getDisplayName(ui)` differ from `getCurrencyCode()`? — Display name vs. ISO code.

**32.** What does `ZoneId.getDisplayName(TextStyle.FULL,ui)` return? — Display text for the zone; not a guaranteed storage ID.

**33.** What should be used when storing a time zone? — `ZoneId.getId()`.

**34.** Does Locale automatically determine time zone? — No.

**35.** Does `String.length()` accurately measure graphemes? — No; it measures UTF-16 code units.

**36.** Should display names be compared to distinguish two locales? — No; compare tags.

**37.** What does a display-label cache key require? — Both target locale and viewer locale, plus version/policy if needed.

**38.** If a user sends `Accept-Language` with a priority list, can the raw string be passed directly to `forLanguageTag`? — No; parse/negotiate it instead.

**39.** Why shouldn't display strings be hardcoded in cross-JDK unit tests? — Locale data can change.

**40.** What is the single rule to remember longest? — **Store BCP 47 tags, display via `getDisplay*(viewerLocale)`, and never invert the two data layers.**

## 22. Official Java SE 17 Documentation

- [Locale — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.html): `getDisplayLanguage/Country/Script/Variant/Name`, `getLanguage/getCountry/getScript/getVariant`, `forLanguageTag`, `toLanguageTag`, `Category.DISPLAY`, Unicode extensions.
- [Locale.Builder — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.Builder.html): creating locales and validating BCP 47 component syntax.
- [Currency — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Currency.html): `getDisplayName(Locale)`, `getCurrencyCode()`, and `getSymbol(Locale)`.
- [ZoneId — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/ZoneId.html): `getDisplayName(TextStyle,Locale)` and `getId()`.
- [Collator — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/Collator.html): sorting localized text.
- [Locale.LanguageRange — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Locale.LanguageRange.html): language priority list parser for negotiation.
- [Normalizer — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/Normalizer.html): Unicode normalization when processing user-authored strings.
- [DayOfWeek — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/DayOfWeek.html): `getDisplayName(TextStyle,Locale)` for days of the week.
- [JDK Locale Service Provider](https://docs.oracle.com/en/java/javase/17/intl/locale.html): background on locale data and providers.

**Key takeaway:** Separate **locale codes** from **user display names**. Store/exchange via `toLanguageTag()` and component codes, and display via `getDisplayName(userUiLocale)` or `getDisplayLanguage/Country/Script/Variant(userUiLocale)`. Avoid no-arg overloads in multi-user services where `Locale.Category.DISPLAY` defaults would apply. Missing translations can fall back to English/codes; missing components return empty strings. For dropdowns, keep a stable tag value, localized label, and sort via `Collator` in the UI locale. Translated names are not database keys, cannot be reliably reverse-parsed, and may change across JDK/CLDR releases.